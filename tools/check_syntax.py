#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""语法体检：站点的一个 JS 文件语法错了 = 整页脚本停摆。

为什么要有这个：assets/js/*.js 是**经典脚本**（非 ES Module），
十个文件按编号顺序共享同一个全局词法环境——
任何一个文件里有一个语法错误，浏览器会在解析那个文件时就把**后面所有文件**
一起停下（`let` 与 `var` 同名直接 SyntaxError、括号没配对、字符串没闭合……
都不报错给用户看，只在控制台留一行）。

后果是「整页只剩一条工具栏，下面全空」。这类错误肉眼很难发现：
页面看着是加载了（HTML 是好的），只是不工作。
`tools/smoke_test*.py` 那几个端到端测试能抓到这里的大部分情况
（它们真跑浏览器、真点页面），但它们**装的是浏览器不是解析器**——
第一步「脚本有没有被解析」这件事反倒没人专门守。
这里补上这一层：静态、秒级、不需要浏览器。

检查三件事：
  ① 每个 .js 文件能被 node 解析（node --check 只做语法分析，不执行）
  ② 全部脚本**按加载顺序拼成一个整包**后能被 node 解析
  ③ 每个 .py 文件能被 Python 解析（py_compile）

② 为什么必需：①是**逐文件**解析，node --check 把每个文件当成独立脚本，
看不见「它们共享同一个全局词法环境」这件事。而那个环境里最致命的一种
错误是**跨文件重名**：两个文件各自 `const FOO = …`，
逐文件解析都通过，浏览器里却直接 SyntaxError（Identifier 'FOO' has
already been declared），**整页只剩一条工具栏**——恰好是这个脚本的
docstring 里写的那个后果，却恰恰是它守不住的那一种。
同理，`let` 与 `var` 同名、跨文件的重复函数声明，也只在整包里才暴露。
拼包时还要把 index.html 里的**内联脚本**一起放进去——它写错了，
主题判定就废了，页面在浅色系统上闪白。

node 缺了怎么办：与 check_hue_families.py 的 --strict 一个口径——
**缺 node 即视为不通过**（否则「JS 语法检查」在 CI 里变成永远绿灯的空跑）。
本机没装 node 时可以加 --allow-no-node 放行，但 CI 里不许用这个开关。
"""
import argparse
import os
import re
import py_compile
import subprocess
import sys
import tempfile
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JS_DIR = ROOT / "assets" / "js"
TOOLS_DIR = ROOT / "tools"

# Windows 控制台默认 GBK，输出 ✓/✗ 会抛 UnicodeEncodeError
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


def js_files():
    """站点会加载的全部脚本：data.js + assets/js/*.js。
    顺序无关——这里只做静态语法分析，不关心谁先加载。"""
    out = [ROOT / "data.js"]
    out += sorted(JS_DIR.glob("*.js"))
    return out


def inline_scripts():
    """index.html 里**没有 src 的** <script> 块（也就是内联的那几段）。

    没有任何工具解析过它们：写错了不报任何错，
    只是主题判定那一步悄悄失效（页面在浅色系统上闪白、
    或者地址栏颜色对不上）。把它们一起拼进整包检查里。

    ⚠ 必须先把 HTML 注释剥掉再找 <script>：index.html 的资产加载顺序注释里
    写着「经典 <script>（非 module）：……」——注释里那个字面量 <script>
    会被正则当成一个真的脚本标签，于是「脚本正文」一路匹配到下一个 </script>，
    把一大段 HTML 注释当成了 JS 塞进整包——整包检查立刻报「语法错误」，
    而站点其实一点问题都没有。"""
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    html = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    out = []
    for m in re.finditer(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.S):
        body = m.group(1).strip()
        if body:
            out.append(body)
    return out


def check_bundle():
    """把全部脚本按**页面里的加载顺序**拼成一个文件，再解析一次。

    这一层专治「逐文件解析看不见、整包里才炸」的两类错误：
      · 跨文件重复声明（const / let / function 同名）→ 整页脚本停摆
      · let 与 var 同名                            → 整页脚本停摆
    浏览器把经典脚本逐个当 Script 顶层脚本求值，
    共享同一个全局词法环境——所以这正是浏览器会遇到的。
    """
    parts = []
    data_js = ROOT / "data.js"
    if data_js.exists():
        parts.append(("data.js", data_js.read_text(encoding="utf-8")))
    for f in sorted(JS_DIR.glob("*.js")):
        parts.append((str(f.relative_to(ROOT)), f.read_text(encoding="utf-8")))
    for i, body in enumerate(inline_scripts(), 1):
        parts.append(("index.html 内联脚本 #%d" % i, body))
    if not parts:
        print("✗ 找不到任何可拼包的脚本")
        return 1
    # 拼包里的**文件数**要有下限：整包解析的价值在于「跨文件重名」这类错误——
    # assets/js/*.js 全没了，整包里只剩 data.js 与内联脚本，那道闸就守着空气。
    n_js = sum(1 for name, _ in parts if name.endswith(".js") and name != "data.js")
    n_inline = sum(1 for name, _ in parts if name.startswith("index.html 内联脚本"))
    if n_js < 10:
        print("✗ 只拼进了 %d 个站点脚本（assets/js/*.js）——下限 10，"
              "整包解析守着的是**跨文件**重名，少于这个数这道闸等于没开" % n_js)
        return 1
    if n_inline < 1:
        print("✗ index.html 的内联脚本一段都没解析到——"
              "首帧主题判定那段脚本没人守")
        return 1
    tmpdir = tempfile.mkdtemp(prefix="cg-bundle-")
    bundle = os.path.join(tmpdir, "bundle.js")
    with open(bundle, "w", encoding="utf-8") as fh:
        for name, body in parts:
            fh.write("/* ==== %s ==== */\n" % name)
            fh.write(body)
            fh.write("\n")
    try:
        r = subprocess.run(["node", "--check", bundle], capture_output=True, text=True, encoding="utf-8", errors="replace")
    finally:
        try:
            os.remove(bundle)
            os.rmdir(tmpdir)
        except OSError:
            pass
    if r.returncode != 0:
        print("✗ 整包脚本解析失败（%d 个文件拼在一起）——"
              "跨文件重名 / let-var 同名这类错误只有整包里才暴露：" % len(parts))
        for line in (r.stderr or "").strip().splitlines()[:8]:
            print("   ", line)
        return 1
    print("✓ 整包脚本解析通过（%d 个文件按加载顺序拼在一起，含 index.html 内联脚本）" % len(parts))
    return 0


def check_js(allow_no_node):
    files = js_files()
    if not files:
        print("✗ 找不到任何 .js 文件")
        return 1
    try:
        subprocess.run(["node", "--version"], capture_output=True, check=True)
    except (FileNotFoundError, subprocess.CalledProcessError):
        if allow_no_node:
            print("· 本机没有 node，跳过 JS 语法检查（--allow-no-node）")
            return 0
        print("✗ 缺 node：JS 语法检查跑不了（判定为不通过）。")
        print("  装一个 node，或加 --allow-no-node 放行（CI 里不许）。")
        return 1
    bad = 0
    for f in files:
        r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            bad += 1
            print(f"✗ {f.relative_to(ROOT)} 语法错误：")
            for line in (r.stderr or "").strip().splitlines()[:6]:
                print("   ", line)
    if bad:
        print(f"✗ {len(files)} 个 JS 文件里 {bad} 个有语法错误")
        return 1
    print(f"✓ {len(files)} 个 JS 文件语法全部通过（node --check）")
    return check_bundle()


def check_py():
    files = sorted(TOOLS_DIR.glob("*.py"))
    bad = 0
    tmp = tempfile.mkdtemp(prefix="cg-pycompile-")
    for f in files:
        try:
            # SyntaxWarning 升级成错误：Python 3.12 起，
            # 字符串里的无效转义（"\(" 这种）会先警告、将来直接变成 SyntaxError——
            # 那时工具链就再也跑不了了。警告必须现在当错误看。
            with warnings.catch_warnings():
                warnings.simplefilter("error", SyntaxWarning)
                py_compile.compile(str(f), cfile=os.path.join(tmp, f.stem + ".pyc"),
                                   doraise=True)
        except py_compile.PyCompileError as e:
            bad += 1
            print(f"✗ {f.relative_to(ROOT)} 语法错误：")
            print("   ", str(e).strip().splitlines()[-1] if str(e).strip() else e)
        except SyntaxWarning as e:
            bad += 1
            print(f"✗ {f.relative_to(ROOT)} 无效转义序列（将来会是 SyntaxError）：")
            print("   ", e)
    try:
        os.remove(tmp)
        os.rmdir(tmp)
    except OSError:
        pass
    if bad:
        print(f"✗ {len(files)} 个 Python 文件里 {bad} 个有语法错误")
        return 1
    # 文件数下限——扫到 0 个 .py 时照样打「✓ 0 个 Python 文件语法全部通过」。
    if len(files) < 20:
        print(f"✗ 只扫到 {len(files)} 个 Python 文件（下限 20）——"
              f"扫不到东西的检查等于没有检查")
        return 1
    print(f"✓ {len(files)} 个 Python 文件语法全部通过（py_compile）")
    return 0


def main():
    ap = argparse.ArgumentParser(description="站点 JS / 工具链 Python 的语法体检")
    ap.add_argument("--allow-no-node", action="store_true",
                    help="本机没装 node 时放行（CI 里不许用这个开关）")
    args = ap.parse_args()

    rc = check_js(args.allow_no_node)
    rc |= check_py()
    if rc:
        print()
        print("语法体检未通过。")
        sys.exit(1)
    print()
    print("全部通过：站点脚本与工具链都能被解析")


if __name__ == "__main__":
    main()
