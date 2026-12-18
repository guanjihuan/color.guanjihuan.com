#!/usr/bin/env python3
"""代码生成体检：29 格式输出必须「粘上就能跑」。

项目铁律（DESIGN.md §4.4）：`buildCode` 输出必须是可直接粘贴运行的代码——
绘图类自带示例数据（引用未定义对象会第一步撞 NameError），
MATLAB 矩阵行间必须有分号（否则得到 1×3n 行向量而不是 n×3 矩阵）。

本脚本逐族校验：
  Python 族（matplotlib / seaborn / plotly 类）→ Python 编译器 compile()
  JSON                              → json.loads
  YAML                              → 结构检查（本机无 PyYAML 时退化为正则）
  MATLAB                            → 每行以分号结尾（否则不是矩阵）
  TikZ                              → 花括号配平（有 pdflatex 时顺带真编译一次）
  ggplot2 / R / Origin              → 结构检查（括号配平 + 关键片段齐全）
  CSS / SCSS / Tailwind / JS / TS   → 结构检查 + 关键片段齐全
  其余语言（Swift / Kotlin / Go …）  → 结构检查（括号配平 + 色值齐全）
  全部格式                          → 色值齐全（按各语言的实际写法判定）

运行：python3 tools/check_codegen.py（需 playwright + chromium）
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
URL = (ROOT / "index.html").as_uri()
# 格式 id 由页面里的 CODE_FORMATS 提供（单一真值，避免本脚本与实现漂移）
# 顺序 = 下拉顺序：按常用程度分组，组内也按常用程度排
FORMATS = [
    "json", "yaml", "toml",
    "matplotlib", "seaborn", "ggplot", "r", "matlab", "tikz", "origin",
    "css", "javascript", "typescript", "scss", "tailwind", "svg",
    "python", "go", "bash", "cpp", "rust", "php", "ruby", "lua",
    "swift", "kotlin", "dart", "java", "csharp",
]
GROUPS = ["数据与配置", "绘图与科研", "网页与前端", "后端与脚本", "移动与桌面"]

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

skipped = []          # 因缺外部工具而**没有执行**的断言（不等于通过）
STRICT = "--strict" in sys.argv

# 断言助手与九个冒烟脚本共用一份（tools/assert_util.py）。
# 注意：不要在本文件再抄一份 check()——逐字相同的抄件散落全仓时，
# 改一处输出格式，其余几处不会跟着改。
from assert_util import FAILS as fails, check  # noqa: E402


def skipped_check(tool, what, strict_fail=True):
    """缺外部工具 → 这一条断言**没有执行**。

    CI 的 ubuntu runner 没有 pdflatex，于是「tikz 片段能被 pdflatex 编译」
    这条断言在 CI 里**从来执行不到**——跳过的事实被记进 skipped，
    末尾的总结里必须写出来；
    --strict 下（node / bash / PyYAML 这些 CI 里本来就装了的）直接算不通过。
    strict_fail=False 的例外：pdflatex（texlive 太重，CI 装不起），
    只在总结里写明「未执行」，不因此让作业变红。
    """
    print("· 跳过 %s（本机无 %s）" % (what, tool))
    skipped.append("%s（缺 %s）" % (what, tool))
    if STRICT and strict_fail:
        fails.append("%s：缺 %s，这条断言未执行" % (what, tool))


def balanced(src, opens="([{", closes=")]}"):
    """忽略字符串与注释的括号配平检查

    注释必须**先于字符串**识别：色板名是外部输入（导入收藏的单色名可以是
    任意字符），它出现在首行注释里，而名字本身可能带引号——
    先认字符串的话，名字里那个 `"` 会把后面整段代码当成字符串吞掉，
    于是「代码括号不配平」的结论是假的。
    同理，注释里的括号不参与配平：名字里带 `)` / `(` 在 C 家族那批格式里
    完全安全（整行都是 `//` 注释），却会被算成「括号不配平」。
    """
    out, i, n = [], 0, len(src)
    while i < n:
        c = src[i]
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            # 行注释（//）：C / C# / Go / Java / Rust 的首行就是它
            i += 2
            while i < n and src[i] != "\n":
                i += 1
        elif c == "/" and i + 1 < n and src[i + 1] == "*":
            # 块注释（/* */）：CSS / SVG 的色板名写在这里。
            # 名字里的 `*/` 已被 codeHead 转义成 `*\/`，所以 find 到的
            # 是真正的闭合符。
            j = src.find("*/", i + 2)
            i = n if j < 0 else j + 2
        elif c in ("'", '"'):
            q = c
            i += 1
            while i < n:
                if src[i] == "\\":
                    i += 2
                    continue
                if src[i] == q:
                    break
                i += 1
        elif c == "#" and not out:
            while i < n and src[i] != "\n":
                i += 1
        else:
            if c in opens:
                out.append(c)
            elif c in closes:
                if not out or opens.index(out.pop()) != closes.index(c):
                    return False
        i += 1
    return not out


def find_bash():
    """找一个真能跑脚本的 bash。

    Windows 上 shutil.which("bash") 常命中 WSL 转发器（system32\\bash.exe），
    本机 WSL 未装好时它 exec 直接失败，且不认 C:\\ 路径——拿它当真 bash 会把体检拖成假报错。
    优先 Git for Windows 自带的 bash（git 同仓 ../usr/bin/bash.exe），
    逐个用 `echo $((3+4))` 真跑一次才采信；都不行返回 None，调用方跳过即可。"""
    cands = []
    gp = shutil.which("git")
    if gp:
        g = Path(gp).resolve()
        cands.append(g.parent.parent / "usr" / "bin" / "bash.exe")
    w = shutil.which("bash")
    if w:
        cands.append(Path(w))
    for c in cands:
        if not c or not c.exists():
            continue
        try:
            r = subprocess.run([str(c), "-c", "echo $((3+4))"],
                               capture_output=True, text=True, timeout=15)
            if r.returncode == 0 and r.stdout.strip() == "7":
                return str(c)
        except Exception:
            continue
    return None


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        page.goto(URL)
        page.wait_for_timeout(600)
        # 从页面拿格式表与实现，避免脚本里再写一份 id 列表
        ids = page.evaluate("CODE_FORMATS.map(f => f.id)")
        groups = page.evaluate("CODE_FMT_GROUP")
        codes = page.evaluate(
            """(fmts) => {
                const colors = ['#1F77B4', '#FF7F0E', '#2CA02C', '#D62728'];
                const out = {};
                fmts.forEach(f => { out[f] = buildCode(f, colors, '经典科研四色'); });
                return out;
            }""", ids)
        # 边界输入：单色板（图片取色可能只提出 1 色）+ 名字自带注释终止符
        extras = page.evaluate("""() => {
            /* 给**没有解析器可用**的那批格式也来一份「敌意名字」样本——
               名字里带注释终止符、引号、反斜杠、括号。
               这些格式 CI 里没有编译器可验，唯一的防线就是「生成物仍然结构完整」：
               名字要么被折进注释/字符串里，要么原样出现在注释里，
               但绝不能把代码本身拼坏（少一个引号、提前闭合一段注释、
               多出一个右括号……）。 */
            const Q = String.fromCharCode(34), A = String.fromCharCode(39), B = String.fromCharCode(92);
            const HN = '坏名 */ ' + Q + 'quote' + A + ' ) ( --' + B;
            const ids = ['swift','kotlin','dart','java','csharp','go','rust','cpp','ruby','php','lua',
                         'python','javascript','typescript','css','scss','svg','json','yaml','toml',
                         'r','ggplot','bash','matlab','tikz','origin'];
            const specs = {};
            CODE_FORMATS.forEach(f => { specs[f.id] = { cm: f.cm || null, cmb: f.cmb || null }; });
            const hostile = {}, benign = {};
            ids.forEach(f => {
                hostile[f] = buildCode(f, ['#1F77B4', '#FF7F0E'], HN);
                benign[f] = buildCode(f, ['#1F77B4', '#FF7F0E'], '常规名字');
            });
            return {
                gg1: buildCode('ggplot', ['#1F77B4'], '单色'),
                r1: buildCode('r', ['#1F77B4'], '单色'),
                cssBad: buildCode('css', ['#1F77B4', '#FF7F0E'], 'a*/b'),
                svgBad: buildCode('svg', ['#1F77B4', '#FF7F0E'], 'a--b'),
                hostile: hostile,
                benign: benign,
                specs: specs,
            };
        }""")
        browser.close()

    check("页面格式表与本脚本清单一致", ids == FORMATS,
          "页面=%s 脚本=%s" % (ids, FORMATS))
    # 下拉分组顺序按常用程度：最常用的「数据与配置」在最前
    check("分组顺序按常用程度（数据与配置 在最前）", groups == GROUPS,
          "实际=%s 期望=%s" % (groups, GROUPS))

    for f in FORMATS:
        check("%s 有输出" % f, bool(codes.get(f)), str(len(codes.get(f) or "")))

    # ---- Python 两格式：必须能被 Python 解析器接受 ----
    for f in ("matplotlib", "seaborn"):
        src = codes[f]
        try:
            compile(src, f, "exec")
            ok, err = True, ""
        except SyntaxError as e:
            ok, err = False, str(e)
        check("%s 是合法 Python（可直接粘贴运行）" % f, ok, err)
        # 未定义变量：x / y / df 必须在代码里有定义
        if f == "matplotlib":
            for var in ("x", "y"):
                defined = re.search(r"^\s*%s\s*=" % re.escape(var), src, re.M)
                check("%s 里 %s 有定义（否则运行即 NameError）" % (f, var), bool(defined))
        else:
            check("%s 里 df 有定义（否则运行即 NameError）" % f,
                  re.search(r"^df\s*=\s*pd\.DataFrame", src, re.M) is not None)
            # 引号不拘（单双引号都是合法 Python）：只看列名在不在
            check("%s 的 df 含 kind / y 两列（画图引用的列都在）" % f,
                  re.search(r"['\"]kind['\"]", src) and re.search(r"['\"]y['\"]", src))
        check("%s 含完整色值表" % f, src.count("#") >= 4, str(src.count("#")))

    # ---- 纯常量型 Python：也应能被 Python 解析器接受 ----
    try:
        compile(codes["python"], "python", "exec")
        ok, err = True, ""
    except SyntaxError as e:
        ok, err = False, str(e)
    check("python 是合法 Python", ok, err)

    # ---- JSON ----
    try:
        obj = json.loads(codes["json"])
        ok = obj.get("colors") and len(obj["colors"]) == 4 and \
            all(re.fullmatch(r"#[0-9A-F]{6}", c) for c in obj["colors"])
        err = str(obj)
    except Exception as e:
        ok, err = False, str(e)
    check("json 是合法 JSON 且色值规范", ok, err)

    # ---- YAML / TOML：结构检查（本机无 PyYAML / tomli 时退化为正则） ----
    y = codes["yaml"]
    check("yaml 每行一个色值（4 行）", len(re.findall(r'^\s*-\s+"#[0-9A-F]{6}"', y, re.M)) == 4,
          str(re.findall(r'^\s*-\s+.*$', y, re.M)))
    check("yaml 含 colors 键", re.search(r"^colors:", y, re.M) is not None)
    try:
        import yaml  # noqa: F401
        parsed = yaml.safe_load(y)
        check("yaml 能被 PyYAML 解析", len(parsed["colors"]) == 4, str(parsed))
    except ImportError:
        skipped_check("PyYAML", "YAML 真解析")

    t = codes["toml"]
    check("toml 含 colors 数组", re.search(r"^colors\s*=\s*\[", t, re.M) is not None)
    check("toml 色值齐全（4 个）", len(re.findall(r'"#[0-9A-F]{6}"', t)) == 4,
          str(re.findall(r'"#[0-9A-F]{6}"', t)))

    # ---- MATLAB：行分隔必须有分号，否则不是矩阵 ----
    m = codes["matlab"]
    rows = [l.strip() for l in m.split("\n")
            if re.fullmatch(r"\s*\d+ \d+ \d+\s*;?", l)]
    check("matlab 矩阵行数 = 色数", len(rows) == 4, str(len(rows)))
    check("matlab 行之间有分号（否则是 1×3n 行向量而非 n×3 矩阵）",
          all(r.endswith(";") for r in rows[:-1]) and not rows[-1].endswith(";"),
          str(rows))
    check("matlab 注释说明与矩阵形状一致", "n×3" in m)

    # ---- TikZ：花括号配平（+ 有 pdflatex 就真编译一次）----
    t = codes["tikz"]
    check("tikz 花括号配平", balanced(t))
    check("tikz 每个色都有 definecolor",
          len(re.findall(r"\\definecolor\{c\d+\}\{HTML\}\{[0-9A-F]{6}\}", t)) == 4)
    check("tikz cycle list 完整", t.count("{c") >= 4)
    if shutil.which("pdflatex"):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            (td / "body.tex").write_text(t, encoding="utf-8")
            (td / "doc.tex").write_text(
                "\\documentclass{article}\n\\usepackage{xcolor}\n\\usepackage{pgfplots}\n"
                "\\pgfplotsset{compat=1.18}\n\\begin{document}\n\\input{body.tex}\n"
                "colour \\color{c1} ok.\n\\end{document}\n", encoding="utf-8")
            r = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "doc.tex"],
                               cwd=td, capture_output=True, text=True, timeout=180)
            check("tikz 片段能被 pdflatex 编译", r.returncode == 0,
                  (r.stdout or "")[-300:])
    else:
        # pdflatex 不在 CI 的依赖里（texlive 太重），所以这一条**不**在 --strict 下判失败，
        # 但「未执行」这件事必须写进总结，不能让人以为它验过了。
        skipped_check("pdflatex", "TikZ 真编译", strict_fail=False)

    # ---- ggplot2 / R / Origin：结构检查 ----
    g = codes["ggplot"]
    check("ggplot 括号配平", balanced(g))
    for frag in ("library(ggplot2)", "values <- c(", "scale_colour_manual", "scale_fill_manual"):
        check("ggplot 含 %s" % frag, frag in g)
    check("ggplot 定义了 df（否则运行即 object not found）",
          re.search(r"df\s*<-\s*data\.frame", g) is not None)
    check("ggplot 的 colors 数量与色数一致",
          len(re.findall(r'"#[0-9A-F]{6}"', g)) == 4,
          str(len(re.findall(r'"#[0-9A-F]{6}"', g))))

    r = codes["r"]
    check("R 括号配平", balanced(r))
    check("R 含 colors <- c(", "colors <- c(" in r)
    check("R 的色值齐全（4 个）", len(re.findall(r'"#[0-9A-F]{6}"', r)) == 4)

    o = codes["origin"]
    check("origin 逐色给出 RGB（4 行）", len(re.findall(r"R=\d+\s+G=\d+\s+B=\d+", o)) == 4)

    # ---- CSS / SCSS / Tailwind / JS / TS ----
    css = codes["css"]
    check("css 括号配平", balanced(css))
    check("css 含 :root", ":root" in css)
    check("css 每个色一个自定义属性（4 条）",
          len(re.findall(r"--c\d+:\s*#[0-9A-F]{6};", css)) == 4,
          str(re.findall(r"--c\d+:\s*#[0-9A-F]{6};", css)))

    scss = codes["scss"]
    check("scss 每个色一个变量（4 条）",
          len(re.findall(r"\$c\d+:\s*#[0-9A-F]{6};", scss)) == 4,
          str(re.findall(r"\$c\d+:\s*#[0-9A-F]{6};", scss)))

    tw = codes["tailwind"]
    check("tailwind 括号配平", balanced(tw))
    check("tailwind 是可运行的 config 片段",
          "module.exports" in tw and "colors" in tw and "theme" in tw)
    check("tailwind 色值齐全（4 个）", len(re.findall(r"'#[0-9A-F]{6}'", tw)) == 4)

    js = codes["javascript"]
    check("javascript 括号配平", balanced(js))
    check("javascript 含 const colors", "const colors" in js)
    check("javascript 色值齐全（4 个）", len(re.findall(r"'#[0-9A-F]{6}'", js)) == 4)
    # 有 node 就真跑一遍语法检查
    if shutil.which("node"):
        with tempfile.TemporaryDirectory() as td:
            f_js = Path(td) / "c.js"
            f_js.write_text(js, encoding="utf-8")
            r = subprocess.run(["node", "--check", str(f_js)],
                               capture_output=True, text=True, timeout=60)
            check("javascript 能被 node --check 通过", r.returncode == 0, (r.stderr or "")[-300:])
    else:
        skipped_check("node", "javascript 真语法检查")

    ts = codes["typescript"]
    check("typescript 含 as const", "as const" in ts)
    check("typescript 色值齐全（4 个）", len(re.findall(r"'#[0-9A-F]{6}'", ts)) == 4)

    # ---- SVG ----
    svg = codes["svg"]
    check("svg 标签配平", svg.count("<svg") == svg.count("</svg>") == 1)
    check("svg 每个色一个 rect（4 个）",
          len(re.findall(r'<rect[^>]*fill="#[0-9A-F]{6}"', svg)) == 4,
          str(re.findall(r'<rect[^>]*fill="#[0-9A-F]{6}"', svg)))
    check("svg 带 xmlns", 'xmlns="http://www.w3.org/2000/svg"' in svg)

    # ---- 移动与桌面族：括号配平 + 各语言惯用写法 ----
    for f, pat, desc in [
        ("swift", r"Color\(hex: 0x[0-9A-F]{6}\)", "Color(hex: 0x…)"),
        ("kotlin", r"Color\(0xFF[0-9A-F]{6}\)", "Color(0xFF…)"),
        ("dart", r"Color\(0xFF[0-9A-F]{6}\)", "Color(0xFF…)"),
        ("java", r'"#[0-9A-F]{6}"', "String 数组"),
        ("csharp", r'"#[0-9A-F]{6}"', "string 数组"),
    ]:
        src = codes[f]
        check("%s 括号配平" % f, balanced(src))
        check("%s 含 %s（4 个）" % (f, desc), len(re.findall(pat, src)) == 4,
              str(len(re.findall(pat, src))))

    check("swift 导入 SwiftUI", "import SwiftUI" in codes["swift"])
    check("kotlin 导入 Compose Color",
          "androidx.compose.ui.graphics.Color" in codes["kotlin"])
    check("dart 导入 material", "package:flutter/material.dart" in codes["dart"])
    check("java 是可编译的类", "class Palette" in codes["java"])
    check("csharp 是可编译的类", "class Palette" in codes["csharp"])

    # ---- 后端与脚本族 ----
    for f in ("go", "rust", "cpp", "ruby", "php", "bash", "lua", "python"):
        check("%s 括号配平" % f, balanced(codes[f]))
    check("go 是可运行的 main 包",
          "package main" in codes["go"] and "func main()" in codes["go"])
    check("go 色值齐全（4 个）", len(re.findall(r'"#[0-9A-F]{6}"', codes["go"])) == 4)
    check("rust 数组长度与色数一致",
          re.search(r"COLORS: \[&str; 4\]", codes["rust"]) is not None)
    check("rust 有 fn main", "fn main()" in codes["rust"])
    check("cpp 色值齐全（4 个）", len(re.findall(r'"#[0-9A-F]{6}"', codes["cpp"])) == 4)
    check("ruby 定义了 COLORS 常量", re.search(r"^COLORS\s*=", codes["ruby"], re.M) is not None)
    check("php 有 <?php 头", codes["php"].startswith("<?php"))
    check("php 色值齐全（4 个）", len(re.findall(r"'#[0-9A-F]{6}'", codes["php"])) == 4)
    check("bash 是数组字面量", re.search(r"^colors=\($", codes["bash"], re.M) is not None)
    # bash 数组以空白分隔——逗号会被算进值里（colors[0] == "#1F77B4,"）。
    bash_vals = [l for l in codes["bash"].split("\n") if l.strip().startswith("'#")]
    check("bash 元素行无逗号（每行恰好一个引号包住的色值）",
          len(bash_vals) == 4 and all(re.fullmatch(r"\s*'#[0-9A-F]{6}'", l) for l in bash_vals),
          str(bash_vals))
    bash_exe = find_bash()
    if bash_exe:
        # 脚本从 stdin 喂（-s）：绕开 WSL 不认 C:\ 路径、Git Bash 要转 /c/ 的坑
        r = subprocess.run([bash_exe, "-s"],
                           input=codes["bash"] + '\necho "${#colors[@]}|${colors[0]}"\n',
                           capture_output=True, text=True, timeout=60)
        check("bash 片段真跑一遍：4 个元素且首元素无逗号",
              r.stdout.strip() == "4|#1F77B4", (r.stdout or r.stderr).strip()[-200:])
    else:
        skipped_check("bash", "bash 真运行")
    # 单色板（图片取色可能只提出 1 色）——ggplot 示例的因子组数必须跟着色数走
    check("ggplot 单色板组数取自色数（min(2, length(values))）",
          'min(2, length(values))' in extras["gg1"], extras["gg1"][:160])
    # R c() 用 codeListNoTrail：单元素时也不该留尾逗号（R 会当成缺参报错）
    check("R 单色板 c() 无尾逗号", not re.search(r'"#[0-9A-F]{6}",\s*\n\)', extras["r1"]),
          extras["r1"])
    # 色板名里带注释终止符（导入收藏的单色名是任意 ≤80 字）
    # 不得提前闭合注释——否则 CSS 块注释后拼出垃圾 token、SVG 注释直接非法。
    css_head = extras["cssBad"].split("\n")[0]
    check("css 首行注释不被名字里的星斜杠提前闭合",
          css_head.count("*/") == 1 and css_head.rstrip().endswith("*/"), css_head)
    svg_head = extras["svgBad"].split("\n")[0]
    svg_inner = svg_head[4:-3] if svg_head.startswith("<!--") and svg_head.endswith("-->") else svg_head
    check("svg 注释体内不含连续横杠（XML 注释禁止 --）",
          svg_head.startswith("<!--") and svg_head.endswith("-->") and "--" not in svg_inner,
          svg_head)
    check("lua 定义了 local colors", "local colors" in codes["lua"])
    check("python 色值齐全（4 个）", len(re.findall(r"'#[0-9A-F]{6}'", codes["python"])) == 4)

    # ---- 全格式：色值齐全（按各语言的实际写法判定）----
    def count_colors(f, src):
        if f == "matlab":
            return len(re.findall(r"^\s*\d+ \d+ \d+;?$", src, re.M))
        if f == "origin":
            return len(re.findall(r"R=\d+", src))
        if f == "tikz":
            return len(re.findall(r"\\definecolor", src))
        if f == "swift":
            return len(re.findall(r"Color\(hex: 0x", src))
        if f in ("kotlin", "dart"):
            return len(re.findall(r"Color\(0x", src))
        # 其余全部写成 #RRGGBB 字面量
        return len(re.findall(r"#(?:[0-9A-F]{6})", src))

    for f in FORMATS:
        n = count_colors(f, codes[f])
        check("%s 色值齐全（4 个）" % f, n == 4, "got %d" % n)

    # ---- 首行注释不得吞掉后续代码 ----
    # origin 例外：Origin 没有代码接口，本格式就是一份「照着填」的数值清单，
    # 全文都是注释是设计如此，不是注释把正文吞了。
    for f in FORMATS:
        if f == "origin":
            continue
        lines = codes[f].split("\n")
        head = lines[0].strip()
        body = [l for l in lines[1:] if l.strip()]
        check("%s 首行是注释且未吞掉正文" % f,
              # 正文必须非空，且至少有一行不是注释行——正文整个被首行注释吞掉时
              # body 为空，`not body` 为真会让这条判据反而「通过」。
              # 注意方向：要守的是「正文**没被**注释吞掉」，即正文里**存在**非注释行。
              bool(body) and any(not l.strip().startswith(head[:2]) for l in body),
              head)

    # ---- 色值的**取值**也要核对 ----
    # 「4 个」不等于「是这 4 个」：生成器若把某个色值写错（大小写、串位、
    # 少一位多一位），个数照样是 4，而粘出去的是坏色值。
    INPUT_COLORS = {"#1F77B4", "#FF7F0E", "#2CA02C", "#D62728"}

    def colours_in(f, src):
        """抽出该格式里出现的色值（统一成大写 #RRGGBB）。"""
        out = set()
        if f == "matlab":
            for r, g, b in re.findall(r"^\s*(\d+)\s+(\d+)\s+(\d+);?$", src, re.M):
                out.add("#%02X%02X%02X" % (int(r), int(g), int(b)))
            return out
        if f == "origin":
            for r, g, b in re.findall(r"R=(\d+)\s+G=(\d+)\s+B=(\d+)", src):
                out.add("#%02X%02X%02X" % (int(r), int(g), int(b)))
            return out
        if f == "tikz":
            for h in re.findall(r"\\definecolor\{[^}]*\}\{HTML\}\{([0-9A-Fa-f]{6})\}", src):
                out.add("#" + h.upper())
            return out
        if f == "swift":
            for h in re.findall(r"Color\(hex: 0x([0-9A-Fa-f]{6})\)", src):
                out.add("#" + h.upper())
            return out
        if f in ("kotlin", "dart"):
            for h in re.findall(r"Color\(0xFF([0-9A-Fa-f]{6})\)", src):
                out.add("#" + h.upper())
            return out
        for h in re.findall(r"#([0-9A-Fa-f]{6})", src):
            out.add("#" + h.upper())
        return out

    for f in FORMATS:
        got = colours_in(f, codes[f])
        check("%s 的色值**取值**与输入一致（不只个数）" % f, got == INPUT_COLORS,
              "got %s" % sorted(got))

    # ---- 敌意名字不能让生成物结构坏掉 ----
    # 这批格式 CI 里没有编译器可验，「名字只影响注释、不影响代码」就是唯一的防线。
    # 判据用**逐字比对**而不是数括号：名字里本来就可以有括号（它落在注释里）。

    # 真正要守的是：**去掉首行注释之后，敌意名字版与普通名字版的代码一字不差**——
    # 名字没能钻进代码里、也没能把代码截断。
    # 敌意名字从页面取（extras.hostile），这里只留普通名字那份作对照。
    BENIGN = "常规名字"
    for f, src in sorted(extras.get("hostile", {}).items()):
        benign = extras.get("benign", {}).get(f, "")
        if f == "json":
            # json 里名字是**数据**（JSON.stringify 负责转义），不是注释——
            # 「名字只影响注释」这条判据对它不适用；它的正确性由
            # 「json 是合法 JSON」那条守（转义坏了就解析不过去）。
            continue
        # 把**写着名字的那一行**从两边各去掉，剩下的代码必须逐字相同：
        # 说明这个名字只出现在它该出现的地方（注释里），没把代码截断、
        # 没提前闭合注释、没多出引号。
        def without_name(text, marker):
            # 不能简单地「把名字字符串换回去」——块注释族（CSS）会把名字里的 */
            # 改成 *\/、XML 族（SVG）会把 -- 改成 -，换不回去；
            # 也不能只比第一行之后——php 的首行是 <?php，注释在第二行。
            return "\n".join(l for l in text.split("\n") if marker not in l)
        h_body = without_name(src, "坏名")
        b_body = without_name(benign, BENIGN)
        check("%s：色板名带注释终止符/引号时，去掉名字那行后代码逐字相同" % f,
              h_body == b_body,
              "敌意版=%r 普通版=%r" % (h_body[:140], b_body[:140]))
        check("%s：色板名带注释终止符/引号时行数不变（名字没被换行撑开）" % f,
              src.count("\n") == benign.count("\n"),
              "%d vs %d" % (src.count("\n"), benign.count("\n")))
        got = colours_in(f, src)
        check("%s：色板名带注释终止符/引号时色值仍完整" % f,
              got == {"#1F77B4", "#FF7F0E"}, "got %s" % sorted(got))
        # 注释头本身必须**只被闭合一次**：块注释（CSS / SCSS…）首行只能有一个 */
        # 且它在行尾；XML 注释（SVG）首行只能有一个 --> 且行内不能出现 --。
        # 上面那条「去掉名字那行再比对」看不见它——闭合与破坏都发生在同一行里。

        # 首行注释的形态由 **cm** 决定（cmb 是该语言的块注释语法，给高亮器用的，
        # 与首行用哪种注释不是一回事——swift 的 cm 是 // 而 cmb 是 ['/*','*/']）。
        spec = extras.get("specs", {}).get(f, {})
        head = src.split("\n", 1)[0]
        if spec.get("cm") == "/*":
            check("%s：块注释首行只有一个 */ 且在行尾（名字没提前闭合注释）" % f,
                  head.count("*/") == 1 and head.rstrip().endswith("*/"), head)
        elif spec.get("cm") == "<!--":
            # 只看注释**内部**（去掉开头的 <!-- 与结尾的 -->）：
            # 开头的 <!-- 本身就含两个横杠，不去掉会把「注释本身」当成违规。
            inner = head[4:-3] if head.startswith("<!--") and head.endswith("-->") else head
            check("%s：XML 注释首行只有一个 --> 且注释体内无 --（名字没提前闭合注释）" % f,
                  head.count("-->") == 1 and head.rstrip().endswith("-->")
                  and "--" not in inner, head)

    print()
    if fails:
        print("失败 %d 项：" % len(fails) + "；".join(fails))
        sys.exit(1)
    if skipped:
        print("（%d 项断言**未执行**（缺外部工具）：%s）" % (len(skipped), "；".join(skipped)))
    # 收尾的话要说实话：真正被解析器验过语法的只有 8 个格式，其余 21 个
    # 只过了结构校验——说得含糊等于让人以为「每一段都跑过编译器」。
    print("全部通过：8 个格式经真解析器验证语法，其余 21 个经结构校验"
          "（括号配平 / 关键写法 / 色值取值 / 敌意名字），29 个格式的色值与输入逐条一致")


if __name__ == "__main__":
    main()
