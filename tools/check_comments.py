# -*- coding: utf-8 -*-
"""注释规范体检：源码注释是否还留着版本叙事、是否写得过长、标题格式是否统一。

判据四条：
① 版本叙事：注释行首带「v4.x：」这类版本号标记、行内出现「v4.x 起」这类版本措辞，
   或出现 PAST_WORDS 里那类改写史措辞；
② 篇幅超标：块注释超过 6 行、单行超过 90 字、连续行注释超过 3 行；
③ 区块标题不统一：标题里的等号串超过 5 个（写法应统一成 /* ===== 名称 ===== */）；
④ 机器解析的注释豁免：注释里写 `no-comment-check` 即跳过整个文件。

Python 的模块 / 函数 / 类 docstring 一并纳入（它们是同一份说明文字）。
YAML（工作流）只查①——那里的注释天生是长段说明，篇幅与标题格式不适用。

规范全文见 DESIGN.md §2.1。要点：注释只写「为什么」，不写版本历史。

只扫源码注释：assets/** 的 js/css、index.html、sw.js、tools/*.py、CI 工作流、
requirements.txt。data.js 是生成文件（格式由 tools/data_format.py 统一），不扫。

用法：
    python tools/check_comments.py            # 体检，有问题退出码 1
    python tools/check_comments.py --selftest # 自测：证明每条判据真的能报
"""
import ast
import io
import re
import sys
import tempfile
import tokenize
from pathlib import Path

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent

# 扫哪些文件：相对 ROOT 的路径
SCAN_GLOBS = ["assets/js/*.js", "assets/css/*.css", "tools/*.py"]
SCAN_FILES = ["index.html", "sw.js", ".github/workflows/ci.yml", "requirements.txt"]

MAX_BLOCK_LINES = 6      # 块注释最多几行
MAX_LINE_CHARS = 90      # 单行注释最多几个字
MAX_CONSECUTIVE = 3      # 连续行注释最多几行

# 版本叙事：版本号出现在注释行的开头（行首可带 -、•、⚠、* 等前缀）
VERSION_HEAD = re.compile(r"^\s*[-–—•*⚠️✓]?\s*v\d+\.\d+")
# 版本叙事（行内）：版本号 + 「起 / 之后 / 之前 / ：」这类讲版本的措辞。
# 只认讲版本的搭配——技术文档里举例用的版本号（缓存名长什么样、某个正则长什么样）
# 不带这些措辞，不该误报。

# 两支：一支带小数点（v4.x 起），一支只有主版本号（v3.x 起）——
# 后者漏过一次（sw.js 的 PRECACHE 清单里写着「v3.x 起样式与脚本拆分」），
# 所以两支都留。

# ⚠ 左边界用 (?<![A-Za-z0-9]) 而不是 \b：Python 的 \w 认**汉字**，
#   「自v4.x起」里 v 前面是汉字 → \b 不成立 → 整条版本叙事**报不出来**。
#   而中文技术写作里版本号紧跟汉字是常态（这一仓的注释也是这个写法）。

#   改成「前一个字符不是 ASCII 字母数字」：汉字、空格、标点都放行，
#   但 "v1.2.3" 这种嵌在英文单词里的仍不误报。

# （本文件自己的注释里举例一律写 v4.x / v3.x：写成真版本号会被上面这几条
#   判据当成版本叙事报出来——检查脚本也得守自己的规矩。）
VERSION_MENTION = re.compile(
    r"(?<![A-Za-z0-9])v\d+\.\d+(?:\.\d+)?\s*(?:起|开始|之后|之前|以后|：|:|版)")
VERSION_MENTION_BARE = re.compile(
    r"(?<![A-Za-z0-9])v\d+(?![.\d])\s*(?:起|开始|之后|之前|以后)")
# 版本叙事的词：改写史。保守取词，宁可漏报不可误报。
PAST_WORDS = ("原先", "此前", "曾经", "早先", "旧实现", "原实现", "老坑", "已删", "旧版", "已撤下")
# 区块标题里的长等号串
LONG_EQ = re.compile(r"={6,}")

EXEMPT = "no-comment-check"

# 允许**整份豁免**的文件（白名单）。豁免标记只对登记过的文件生效——一行注释
# 就能让整个文件从检查里消失，必须留个显式的账；真需要时往这里加一行。
EXEMPT_ALLOW = set()


def problem(text):
    """收一条问题。"""
    problems.append(text)


problems = []


def _strip_js_comment(text):
    """去掉注释定界符，留下正文。"""
    t = text.strip()
    if t.startswith("/*"):
        t = t[2:]
    elif t.startswith("//"):
        t = t[2:]
    elif t.startswith("<!--"):
        t = t[4:]
    elif t.startswith("#"):
        t = t[1:]
    if t.endswith("*/"):
        t = t[:-2]
    elif t.endswith("-->"):
        t = t[:-3]
    return t.strip()


def is_exempt_comment(raw: str, kind: str) -> bool:
    """这条注释是不是「本文件整份豁免」的标记。

    判据是**整条注释只有这一个词**——而不是「注释里出现这个词」。
    按「出现即豁免」判的话，任何在**说明文字**里提到这个标记的文件
    都会整份从检查里消失：本文件自己的 docstring 里就写着它，
    于是这个检查脚本给自己发了免检卡，全文无人看守。
    docstring 一律不算豁免载体（说明文字不是给机器读的标记）。
    YAML / requirements.txt 的整行注释也不算载体——工作流文件的注释天生
    是长段说明，版本叙事该改写而不是豁免掉。
    """
    if kind != "comment":
        return False
    return _strip_js_comment(raw) == EXEMPT


def docstrings_of(text):
    """抽出 Python 的 docstring [(行号, 文本)]：模块 / 函数 / 类。"""
    out = []
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return out
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Module, ast.FunctionDef,
                                 ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        d = ast.get_docstring(node, clean=False)
        if not d:
            continue
        line = 1 if isinstance(node, ast.Module) else node.lineno
        out.append((line, d))
    return out


def comments_of(path, text):
    """抽出文件里的注释 [(行号, 注释文本)]。"""
    out = []
    rel = str(path).replace("\\", "/")
    if rel.endswith(".py"):
        # 用 tokenize 找真正的注释 token：字符串里的 # 不算，行尾的 # 也不算
        try:
            for tok in tokenize.generate_tokens(io.StringIO(text).readline):
                if tok.type == tokenize.COMMENT:
                    out.append((tok.start[0], tok.string, "comment"))
        except (tokenize.TokenError, IndentationError):
            out = []
        # docstring 也是说明文字，一并纳入（只查叙事，篇幅不查——
        # 脚本头部 docstring 是这一仓刻意保留的文档形式）
        out += [(ln, raw, "doc") for ln, raw in docstrings_of(text)]
        return out
    if rel.endswith(".html"):
        for m in re.finditer(r"<!--.*?-->", text, re.S):
            out.append((text[:m.start()].count("\n") + 1, m.group(0), "comment"))
        return out
    if rel.endswith(".yml") or rel.endswith(".yaml") or rel.endswith(".txt"):
        # YAML / requirements.txt 只有一种注释：整行 # 开头（行内 # 不是注释，是字符串的一部分）
        for i, ln in enumerate(text.split("\n"), 1):
            if ln.lstrip().startswith("#"):
                out.append((i, ln.strip(), "yaml"))
        return out
    # js / css：块注释 + 行注释（行注释避开 URL 里的 "://"）
    for m in re.finditer(r"/\*.*?\*/", text, re.S):
        out.append((text[:m.start()].count("\n") + 1, m.group(0), "comment"))
    for m in re.finditer(r"(?<!:)//[^\n]*", text):
        out.append((text[:m.start()].count("\n") + 1, m.group(0), "comment"))
    return out


def check_file(path, rel):
    """检查一个文件里的注释。"""
    text = path.read_text(encoding="utf-8", errors="replace")
    cs = comments_of(path, text)
    if not cs:
        return 0
    # 豁免是**按文件**的：某文件的注释里**单独一行**写了 no-comment-check，整个文件跳过
    # （机器解析的注释——例如 tokens.css 的 oklch 行——没法按行豁免）。
    # 必须是「整条注释只有这个标记」——见 is_exempt_comment 的说明。
    if any(is_exempt_comment(raw, kind) for _, raw, kind in cs):
        if rel not in EXEMPT_ALLOW:
            problem("%s：带了整份豁免标记，但没登记在 check_comments.py 的 "
                    "EXEMPT_ALLOW 里——豁免要留个显式的账（否则一行注释就能让"
                    "这个文件整份无人看守）" % rel)
        return 0
    n = 0
    for line, raw, kind in cs:
        n += 1
        body = _strip_js_comment(raw)
        if not body:
            continue
        # ① 版本叙事
        for ln in body.split("\n"):
            s = ln.strip().lstrip("/*").strip()
            if VERSION_HEAD.match(s):
                problem("%s:%d 注释里带版本号标记（%s）——版本历史属 git 提交记录，"
                        "注释只写当前代码" % (rel, line, s[:24]))
                break
        m = VERSION_MENTION.search(body) or VERSION_MENTION_BARE.search(body)
        if m:
            problem("%s:%d 注释里带版本叙事（%s）——版本历史属 git 提交记录，"
                    "注释只写当前代码" % (rel, line, m.group(0).strip()))
        for w in PAST_WORDS:
            if w in body:
                problem("%s:%d 注释里写着改写史（%s）——历史属 git 提交记录，"
                        "注释只写当前代码" % (rel, line, w))
        # ② 篇幅（docstring 不查：脚本头部文档是这一仓刻意保留的形式；
        #    YAML 只查叙事——工作流里的注释天然写成长段说明）
        if kind == "doc" or kind == "yaml":
            continue
        is_block = raw.lstrip().startswith("/*")
        if is_block and not raw.lstrip().startswith("/**"):
            n_lines = body.count("\n") + 1
            if n_lines > MAX_BLOCK_LINES:
                problem("%s:%d 块注释 %d 行（上限 %d）——压成结论句，"
                        "细节写进 DESIGN.md" % (rel, line, n_lines, MAX_BLOCK_LINES))
        for ln in body.split("\n"):
            if len(ln.strip()) > MAX_LINE_CHARS:
                problem("%s:%d 单行注释 %d 字（上限 %d）"
                        % (rel, line, len(ln.strip()), MAX_LINE_CHARS))
                break
        # ③ 区块标题的等号串
        m = LONG_EQ.search(raw)
        if m and raw.count("\n") == 0:
            problem("%s:%d 区块标题的等号串过长（%d 个）——统一写成 "
                    "/* ===== 名称 ===== */" % (rel, line, len(m.group(0))))
    # 连续行注释（同一文件里上下相邻的 // 注释）
    lines = text.split("\n")
    run = 0
    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        is_line_comment = (s.startswith("//") and not s.startswith("///")) or \
                          (s.startswith("#") and rel.endswith(".py"))
        if is_line_comment:
            run += 1
            if run > MAX_CONSECUTIVE:
                problem("%s:%d 连续行注释超过 %d 行——合并成一块注释"
                        % (rel, i, MAX_CONSECUTIVE))
                run = 0
        else:
            run = 0
    return n


def scan(root=None):
    """扫一遍源文件，返回问题条数与扫过的注释数。"""
    global problems
    problems = []
    root = Path(root) if root else ROOT
    files = []
    for g in SCAN_GLOBS:
        files += sorted(root.glob(g))
    for f in SCAN_FILES:
        p = root / f
        if p.exists():
            files.append(p)
    total = 0
    for p in files:
        rel = str(p.relative_to(root)).replace("\\", "/")
        total += check_file(p, rel)
    return len(problems), total


def selftest():
    """自测：每条判据都要能被造出来的样本触发（否则这条判据形同虚设）。"""
    bad = """// v4.39：这行带版本号标记
// 原先这里写的是另一套
const a = 1;
/* ================= 旧式标题 ================= */
/* %s
   %s
   %s
   %s
   %s
   %s
   %s */
""" % ("x" * 95, "行" * 60, "行" * 60, "行" * 60, "行" * 60, "行" * 60, "行" * 60)
    long_line = "// " + "字" * 120 + "\n"
    many = "\n".join("// 连续行注释 %d" % i for i in range(5)) + "\n"
    inline = "// 口径在 v4.41 起按桶筛\nconst b = 2;\n"
    inline_bare = "// v3 起样式与脚本拆分为多文件\nconst c = 3;\n"
    # 版本号**紧跟汉字**（中文技术写作的常态）：左边界不能用 \b——
    # Python 的 \w 认汉字，「自v4.x起」里的 \b 不成立，整条叙事就漏了。
    inline_cjk = "// 自v4.40起撤下这个分类\nconst d = 4;\n"
    inline_cjk_bare = "// 从v3开始拆成多文件\nconst e = 5;\n"
    yaml = "# 这条从 v4.40 起就有的\nrun: echo hi\n"
    cases = [
        ("版本号标记", bad, "版本号标记"),
        ("改写史", bad, "改写史"),
        ("旧式标题", bad, "等号串过长"),
        ("块注释过长", bad, "块注释"),
        ("单行过长", long_line, "单行注释"),
        ("连续行注释", many, "连续行注释"),
        ("行内版本叙事", inline, "版本叙事"),
        ("行内版本叙事（只有主版本号）", inline_bare, "版本叙事"),
        ("行内版本叙事（版本号紧跟汉字）", inline_cjk, "版本叙事"),
        ("行内版本叙事（主版本号紧跟汉字）", inline_cjk_bare, "版本叙事"),
    ]
    # 豁免标记的两条：登记过的文件整份跳过（一条问题都没有）；
    # 没登记的 → 版本叙事照旧不报，但**「豁免没登记」这条要报出来**
    # （否则一行注释就能让整个文件无人看守）。
    exempt_src = "// no-comment-check\n// v4.39：不该被报\n"
    failures = []
    with tempfile.TemporaryDirectory() as td:
        d = Path(td) / "assets" / "js"
        d.mkdir(parents=True)
        for name, src, expect in cases:
            p = d / "case.js"
            p.write_text(src, encoding="utf-8")
            n, total = scan(td)
            hit = any(expect in msg for msg in problems) if expect else not problems
            if not hit:
                failures.append("%s：判据没报出来（扫了 %d 条注释，报了 %d 条）"
                                % (name, total, n))
        # 上一轮留下的 case.js 带版本叙事（行内版本措辞那条用例），
        # 先把它清掉——不然豁免那两例读到的是**它**报出来的问题。
        (d / "case.js").unlink(missing_ok=True)
        # 豁免：先试没登记的 → 只报「没登记」这一条，版本叙事不该被报出来
        d2 = d / "exempt.js"
        d2.write_text(exempt_src, encoding="utf-8")
        n, total = scan(td)
        if not any("EXEMPT_ALLOW" in msg for msg in problems):
            failures.append("豁免标记没登记：判据没报出来（扫了 %d 条注释，报了 %d 条）"
                            % (total, n))
        if any("版本叙事" in msg for msg in problems):
            failures.append("豁免标记生效了：版本叙事不该被报出来")
        # 再试登记过的 → 一条问题都没有
        EXEMPT_ALLOW.add("assets/js/exempt.js")
        try:
            n, total = scan(td)
            if problems:
                failures.append("登记过的豁免文件不该报出问题：%s" % (problems[:1],))
        finally:
            EXEMPT_ALLOW.discard("assets/js/exempt.js")
            d2.unlink()
        # requirements.txt 也要被扫到：它整份是说明文字，漏过一次版本叙事。
        # 用「改写史」当标记——此刻仓里只有这一份文件带着那个词，
        # 判据报的必然是它自己（不是别处顺带命中的）。
        rq = Path(td) / "requirements.txt"
        rq.write_text("# 旧实现写在这里\nplaywright>=1.40\n", encoding="utf-8")
        n, total = scan(td)
        if not any("改写史" in msg and "requirements.txt" in msg for msg in problems):
            failures.append("requirements.txt 里的改写史：判据没报出来"
                            "（扫了 %d 条注释，报了 %d 条）" % (total, n))
        rq.unlink()
        # YAML 注释单独喂一份：工作流文件在 .github/workflows/ 下
        y = Path(td) / ".github" / "workflows"
        y.mkdir(parents=True)
        (y / "ci.yml").write_text(yaml, encoding="utf-8")
        n, total = scan(td)
        if not any("版本叙事" in msg for msg in problems):
            failures.append("YAML 注释里的版本叙事：判据没报出来（扫了 %d 条注释，报了 %d 条）"
                            % (total, n))
    if failures:
        print("注释体检自测失败：")
        for f in failures:
            print("  ✗ " + f)
        return 1
    print("✓ 注释体检自测通过：版本叙事 / 篇幅 / 标题格式 / 豁免 四类判据都真的能报")
    return 0


def main():
    if "--selftest" in sys.argv:
        return selftest()
    n, total = scan()
    if not total:
        print("✗ 一条注释都没扫到——这条检查等于没跑")
        return 1
    if problems:
        print("注释规范体检未通过（%d 条）：" % len(problems))
        for p in problems:
            print("  ✗ " + p)
        print("\n规范见 DESIGN.md §2.1：只写「为什么」，不写版本历史；"
              "一条注释 1–2 行；区块标题统一 /* ===== 名称 ===== */。")
        return 1
    print("✓ 注释规范体检通过（扫了 %d 条注释：无版本叙事 / 篇幅达标 / 标题统一）" % total)
    return 0


if __name__ == "__main__":
    sys.exit(main())
