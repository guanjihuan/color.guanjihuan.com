#!/usr/bin/env python3
"""统计各测试文件的断言数（DESIGN.md「7. 测试」表的数据来源）。

断言数靠手改容易漏，本脚本把它变成可执行的事实：
  python3 tools/count_asserts.py            # 打印各文件的断言数
  python3 tools/count_asserts.py --check    # 与 DESIGN.md 表格核对，不一致则退出码 1

口径：**源码里的断言点数**（check( / ok( 调用处），静态、可复现。
不用「运行时打印的 ✓ 条数」——那个数会漂移：断言写在条件分支里
（如 `if namerec: check(...)`）时不一定会执行，循环里的断言也会按迭代次数展开，
同一份代码两次运行能差出好几条（实测 smoke_test.py 在 134~142 之间跳）。

不跑浏览器，纯静态解析，因此秒级返回。
"""
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

# 顺序与 DESIGN.md 表格一致
FILES = [
    "tools/smoke_test.py",
    "tools/smoke_test_filter.py",
    "tools/smoke_test_interact.py",
    "tools/smoke_test_urlstate.py",
    "tools/smoke_test_a11y.py",
    # check_codegen.py 也在扫描范围里，--check 才会核到 DESIGN.md 那一行。
    "tools/check_codegen.py",
    # 回归专项——守的是「局部故障被放大成整页坏掉」的那类问题
    # （被污染的 localStorage、带名色值、深色主题的高对比度偏好……）。
    # 这类问题不会在日常改版里自然暴露，不写进断言表就等于没人守。
    "tools/smoke_test_regression.py",
    # 名讳校正层 + 单色页新增的两维筛选 + 色相环排序——单独一个文件，
    # 与筛选专项互不覆盖。
    "tools/smoke_test_hue_facet.py",
    # 色阶排序专项——守的是「色阶页有排序下拉」这件事本身
    # （面板控件 / 六档排序 / 排序算条件 / URL 往返 / 搜索相关度）。
    # 筛选专项管的是多色组合与单色两页的排序。
    "tools/smoke_test_ramp_sort.py",
    # 筛选轴契约 + 三页对齐专项——守两件事：
    # ① 界面上看得见的分面名都要能搜到（色系族名漏过一次，搜「橙棕」0 命中）；
    # ② 三页的同类机制要一致（细则见 DESIGN §7）。
    "tools/smoke_test_facet_axes.py",
]

DESIGN = os.path.join(ROOT, "DESIGN.md")

# 断言函数名：各测试文件统一用 check(name, cond, extra)
# 注意：加了负向前查（不能紧跟在字母/数字/下划线之后），否则裸 `ok` 会命中
# look( / took( / hook( 之类的前缀，凭空多出一个断言点，表里的数字从此不可信。
ASSERT_FN = r"(?<![\w])(?:check|ok|assertTrue|expect)\s*\("


def strip_py_comments(src):
    """把注释内容抹成空格（行数不变）。

    为什么：断言点是**代码里的调用**，注释里写一句「断言助手 check()」不该算一条——
    不剥注释直接按行数正则，表里的数字会与断言的真实条数对不上。
    tokenize 认得真注释：字符串里的 # 不算，行尾的 # 也只抹掉注释那一段。"""
    import tokenize
    lines = src.split("\n")
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
    except (tokenize.TokenError, IndentationError):
        return src
    for tok in toks:
        if tok.type != tokenize.COMMENT:
            continue
        (r, c), (_, c2) = tok.start, tok.end
        lines[r - 1] = lines[r - 1][:c] + " " * max(0, c2 - c)
    return "\n".join(lines)


def count_of(path):
    """数源码里的断言点数（排除断言函数自身的定义行）。"""
    full = os.path.join(ROOT, path)
    if not os.path.exists(full):
        return None
    src = strip_py_comments(io.open(full, encoding="utf-8").read())
    n = 0
    for line in src.split("\n"):
        stripped = line.strip()
        # 跳过 def check(...) 这类定义行
        if stripped.startswith("def "):
            continue
        n += len(re.findall(ASSERT_FN, line))
    return n


CN_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
          "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def _cn_num(txt):
    """「十」「9」「十二」都能读成整数。"""
    t = str(txt).strip()
    if t.isdigit():
        return int(t)
    if t in CN_NUM:
        return CN_NUM[t]
    if len(t) == 2 and t[0] == "十":
        return 10 + CN_NUM.get(t[1], 0)
    if len(t) == 2 and t[1] == "十":
        return CN_NUM.get(t[0], 0) * 10
    if len(t) == 3 and t[1] == "十":
        return CN_NUM.get(t[0], 0) * 10 + CN_NUM.get(t[2], 0)
    return -1


def main():
    check = "--check" in sys.argv
    counts = {}
    print("各测试文件的断言点数（源码口径，静态统计）：")
    for f in FILES:
        n = count_of(f)
        counts[f] = n
        print(f"  {f:34s} {n if n is not None else '（文件不存在）'}")

    if not check:
        print("\n把这个数字填进 DESIGN.md「7. 测试」表的「断言数」列。")
        return 0

    # 注意：名单是**手写**清单，新写的 smoke_test_*.py 忘了加进来，
    # DESIGN.md 的断言数表就悄悄少了一行，而它看上去仍是完整的。
    # 这里盯住：磁盘上每个 smoke_test*.py 都必须在名单里。
    on_disk = sorted("tools/" + n for n in os.listdir(os.path.join(ROOT, "tools"))
                     if n.startswith("smoke_test") and n.endswith(".py"))
    missing = [f for f in on_disk if f not in FILES]
    if missing:
        print("\n这些测试文件没进统计名单（DESIGN.md 的断言数表因此漏了它们）：")
        for f in missing:
            print("  ✗ " + f)
        return 1

    # 与 DESIGN.md 表格核对
    if not os.path.exists(DESIGN):
        # 注意：找不到 DESIGN.md 时这条核对不能跳过——
        # 表格的价值全靠这条核对撑着，核对自己消失 = 没人看守。
        print("✗ 找不到 DESIGN.md：断言数表格无从核对（这一项不能跳过）")
        return 1
    md = io.open(DESIGN, encoding="utf-8").read()
    bad = []
    for f, n in counts.items():
        if n is None:
            # 测试文件不存在 → 表格里那一行的断言数不再被核对，算问题。
            bad.append("%s: 文件不存在，DESIGN.md 那一行无从核对" % f)
            continue
        m = re.search(r"\|\s*`" + re.escape(f) + r"`\s*\|\s*(\d+)\s*\|", md)
        if not m:
            bad.append(f"{f}: DESIGN.md 表里找不到该行")
            continue
        if int(m.group(1)) != n:
            bad.append(f"{f}: 表里写 {m.group(1)}，实际 {n}")
        # 注意：行内不能多出未转义的 `|`——断言表只有 3 列（文件 / 断言数 / 覆盖），
        # 多一根竖线就把后半段说明挤进**不存在的第 4 列**，
        # GFM 渲染时超出表头列数的单元格会被丢弃，那段说明在渲染后整段消失。
        ls = md.rfind("\n", 0, m.start()) + 1
        le = md.find("\n", m.end())
        line = md[ls: le if le >= 0 else len(md)]
        pipes = line.replace("\\|", "").count("|")
        want_pipes = 4 if line.rstrip().endswith("|") else 3
        if pipes != want_pipes:
            bad.append(f"{f}: 表格行有 {pipes} 根竖线（应为 {want_pipes}）——"
                       "多出的 `|` 会把后半段说明挤进不存在的第 4 列，"
                       "渲染时被整段丢弃")
    # 表里**多出来**的行也要报：名单外的文件写在表里，说明两处名单已经漂开
    # （表里那一行的断言数没人核——名单里没有它，count_of 从来没数过它）。
    rows = re.findall(r"\|\s*`(tools/[^`]+)`\s*\|", md)
    extra = [f for f in rows if f not in counts]
    if extra:
        bad.append("DESIGN.md 表里有统计名单之外的文件：%s（它们的断言数没人核）"
                   % "、".join(extra[:4]))

    # §7 开头那句散文里的数也要跟着名单走：加了第 10 个冒烟脚本，断言数表会自动
    # 多一行（上面那条盯着），但「9 个 chromium 冒烟」没人看——文档两处自相矛盾，
    # 读者该信哪个？（这类数没有任何功能后果，正是最先被忘掉的那类。）
    n_smoke = len([f for f in on_disk if "/smoke_test" in f])
    m = re.search(r"（(\d+) 个 chromium 冒烟", md)
    if not m:
        bad.append("DESIGN.md §7 里找不到「N 个 chromium 冒烟」那一处")
    elif int(m.group(1)) != n_smoke:
        bad.append(f"DESIGN.md §7 写 {m.group(1)} 个 chromium 冒烟，磁盘上实有 {n_smoke} 个")
    # 同一句里的**总数**（「十个独立脚本（9 个 chromium 冒烟 + 1 个代码生成核对）」）：
    # 前半截是冒烟脚本数，后半截是代码生成核对——加一个别处的脚本，总数也该跟着变。
    n_total = n_smoke + (1 if os.path.exists(os.path.join(ROOT, "tools", "check_codegen.py")) else 0)
    m2 = re.search(r"([0-9一二三四五六七八九十]+)\s*个独立脚本", md)
    if not m2:
        bad.append("DESIGN.md §7 里找不到「N 个独立脚本」那一处")
    elif _cn_num(m2.group(1)) != n_total:
        bad.append(f"DESIGN.md §7 写 {m2.group(1)} 个独立脚本，磁盘上实有 {n_total} 个"
                   f"（{n_smoke} 个冒烟 + 1 个代码生成核对）")
    if bad:
        print("\nDESIGN.md 的断言数与实际不符：")
        for b in bad:
            print("  ✗ " + b)
        return 1
    print("\n✓ DESIGN.md 的断言数与实际一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
