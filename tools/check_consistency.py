#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""版本号 / 文档计数 / 离线资源清单的一致性核对。

运行：python tools/check_consistency.py

为什么要有这个脚本
------------------
这个仓库里「同一件事有好几处副本」的地方特别多，而各处副本之间**没有一个人守**：

1. **版本号**：index.html 的 ``<meta name="app-version">``、sw.js 的 ``CACHE_VERSION``、
   README 的「当前版本」——三处必须写同一个版本。
   少改一处，于是「这版到底叫什么」没有唯一答案（其中一处还停在别的版本号上，
   是最常见的一种）。
2. **数据计数**：README / DESIGN.md 里写着的「123 组色板 / 226 条色阶 / 1623 种单色」
   是从 data.js 里数出来的。data.js 一改（合并重名色板、补色阶），文档里的数字就过期；
   而文档的数字不会自己报错——读者只会照着过期数字找东西。
3. **离线资源清单**：sw.js 的 PRECACHE 列表必须与磁盘上的文件一一对应。
   少一个 → 离线打开时那个文件 404；多一个 → 安装时白白请求一次必然失败的 URL。
4. **守门脚本的 CI 接线**：tools/ 下每个「跑一遍就出结论」的脚本都必须被 CI 调用；
   反过来，CI 里调用的脚本必须**既在磁盘上、也已进版本库**——
   「在磁盘上但没 git add」这一种最阴：本地跑检查全绿（文件就在硬盘上），
   推上去远端 checkout 里根本没有它，作业直接红。
5. **端到端脚本的失败退出码**：断言助手只把失败收进清单，退出码由各脚本自己决定——
   少一句 ``sys.exit(1)``，那一整份测试在 CI 上永远绿（断言照样在跑、报告照样在打）。

这五类都属于「错了不会报错、只会让某处悄悄不对」的问题，
所以合成一个脚本一次查完：**任何一条对不上，退出码就是 1**。

本脚本刻意不接受「查不到就跳过」：正则匹配不上、文件缺失、版本号对不上，
统统算问题。宁可红，不可假绿。
"""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

import data_format  # noqa: E402
import js_text  # noqa: E402

problems = []

# --workflow：改查别的工作流文件（默认是仓库里那份）。
# 自测脚本靠它把「破坏过的副本」喂进来，见 tools/check_wiring_selftest.py。
WORKFLOW_PATH = None


def bad(msg):
    problems.append(msg)


def read(rel):
    p = ROOT / rel
    if not p.exists():
        bad(f"缺少文件：{rel}")
        return ""
    return p.read_text(encoding="utf-8")


# ---------------------------------------------------------------- 版本号
# 版本号实际核对的地方（check_version 跑完填上）：文档里写的「版本号 N 处」
# 要与它一致——少核一处而文档里的「四处」不跟着改，读者会以为还有人守着。
VERSION_PLACES = []


def check_version():
    """版本号必须处处一致。"""
    html = read("index.html")
    sw = read("sw.js")
    rdm = read("README.md")

    m = re.search(r'<meta\s+name="app-version"\s+content="([^"]+)"', html)
    v_html = m.group(1) if m else None
    if not v_html:
        bad("index.html 里找不到 <meta name=\"app-version\">")

    m = re.search(r"const\s+CACHE_VERSION\s*=\s*'([^']+)'", sw)
    v_sw = m.group(1) if m else None
    if not v_sw:
        bad("sw.js 里找不到 CACHE_VERSION")

    # README：把**所有**「当前版本 **vX.Y.Z**」都收上来——只取第一处的话，
    # 前面再写一处别的版本说明，比的就不是当前版本了。
    rdm_vers = re.findall(r"当前版本\s*\*\*(v[\d.]+)\*\*", rdm)
    v_readme = rdm_vers[0] if rdm_vers else None
    if not v_readme:
        bad("README.md 里找不到「当前版本 **vX.Y.Z**」")
    elif len(set(rdm_vers)) > 1:
        bad("README.md 里出现了多个不同的「当前版本」：" + "、".join(sorted(set(rdm_vers))))

    found = {"index.html": v_html, "sw.js": v_sw, "README.md": v_readme}
    VERSION_PLACES[:] = sorted(found)
    missing = [k for k, v in found.items() if not v]
    if missing:
        bad("版本号没找齐（下列位置取不到）：" + "、".join(missing))
        return
    uniq = set(found.values())
    if len(uniq) > 1:
        for k, v in found.items():
            print(f"  {k:12s} {v}")
        bad("版本号不一致：" + "、".join(f"{k}={v}" for k, v in found.items()))
    else:
        print(f"✓ 版本号 {len(VERSION_PLACES)} 处一致：{v_html}")


# ---------------------------------------------------------------- 文档链接
# 文档里的本地链接必须指向**磁盘上存在的文件**。删掉一个文件而文档里的链接
# 没跟着改，读者点过去是 404——CI 一路绿灯，没人会发现。
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]*)\)")


def _link_target(raw):
    """从 markdown 链接的括号内容里取出路径部分。

    三种写法都要认：`(a.md)`、`(a.md "标题")`、`<带空格的 a.md>`。
    """
    s = raw.strip()
    if s.startswith("<"):
        end = s.find(">")
        return s[1:end].strip() if end > 0 else s[1:].strip()
    parts = s.split()
    return parts[0] if parts else ""


def _md_files():
    """仓库里的 Markdown 文档：根目录的 + docs/ 下的。"""
    out = sorted(ROOT.glob("*.md"))
    out += sorted((ROOT / "docs").glob("*.md"))
    return [p for p in out if p.exists()]


def check_doc_links():
    """文档里的本地链接必须指向存在的文件。"""
    n_before = len(problems)
    seen = 0
    files = _md_files()
    if not files:
        bad("仓库里一份 Markdown 文档都没找到——这条核对没在看它")
        return
    for p in files:
        rel = p.relative_to(ROOT).as_posix()
        text = p.read_text(encoding="utf-8", errors="replace")
        for m in LINK_RE.finditer(text):
            target = _link_target(m.group(1))
            if not target or target.startswith("#"):
                continue
            if "://" in target or target.lower().startswith("mailto:"):
                continue
            target = target.split("#", 1)[0].split("?", 1)[0]
            if not target:
                continue
            seen += 1
            if not (p.parent / target).exists():
                bad("%s 里的链接指向不存在的文件：%s" % (rel, target))
    if not seen:
        bad("文档里一处本地链接都没扫到——这条核对没在看它")
    elif len(problems) == n_before:
        print("✓ 文档里的本地链接都指向存在的文件（%d 处）" % seen)


# ---------------------------------------------------------------- 计数
# 文档里写「版本号 N 处」的地方（README / DESIGN / CONTRIBUTING / docs/tooling /
# CI 工作流），N 必须等于**实际核对**的地方数——少核一处而文档不跟着改就没人守。
CN_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6,
          "七": 7, "八": 8, "九": 9, "十": 10}
VERSION_COUNT_RE = re.compile(
    r"版本号(?:\*\*)?\s*(?:共|在)?\s*[:：]?\s*([0-9一二三四五六七八九十])\s*处")
VERSION_COUNT_DOCS = ("README.md", "DESIGN.md", "CONTRIBUTING.md",
                      "docs/tooling.md", ".github/workflows/ci.yml")


def check_version_place_count():
    """文档里的「版本号 N 处」要与实际核对的地方数一致。"""
    n_before = len(problems)
    want = len(VERSION_PLACES)
    if not want:
        bad("版本号实际核对了几处没数出来——这条核对没在看它")
        return
    hits = 0
    for rel in VERSION_COUNT_DOCS:
        text = read(rel)
        for m in VERSION_COUNT_RE.finditer(text):
            hits += 1
            raw = m.group(1)
            got = CN_NUM.get(raw, None)
            if got is None:
                got = int(raw)
            if got != want:
                bad("%s 里写「%s」，实际核对的只有 %d 处（%s）——"
                    "文档说的处数与守门脚本核对的地方对不上"
                    % (rel, m.group(0), want, "、".join(VERSION_PLACES)))
    if not hits:
        bad("文档里一处「版本号 N 处」都没找到——这条核对没在看它")
    elif len(problems) == n_before:
        print("✓ 文档里的「版本号 N 处」与实际核对的地方数一致（%d 处）" % want)


def counts_from_data():
    """从 data.js 实测各段条数（口径与站点前端一致）。"""
    text = read("data.js")
    if not text:
        return None
    try:
        data, _ = data_format.load(text)
    except ValueError as e:
        bad(f"data.js 解析失败：{e}")
        return None

    def sum_len(d):
        if not isinstance(d, dict):
            return 0
        return sum(len(v) for v in d.values() if isinstance(v, (list, dict)))

    curated = len(data.get("curated") or [])
    std = sum_len(data.get("pals"))                       # 标准色板库
    flatui = len((data.get("ds") or {}).get("flatui") or {})  # 长尾里的 Flat UI
    tail = flatui + len(data.get("fun") or {}) + len(data.get("comfy") or {})
    palettes = curated + std + tail

    cmaps = sum_len(data.get("cmaps"))
    # 色阶的**色标总数**（一条色阶 11 档 × 187 条 ≈ 2057）——文档与 CI 注释里
    # 都写着这个数，它一漂就没人知道（实测 ci.yml 里写的是 2013）。
    cmap_stops = 0
    for _grp, _items in (data.get("cmaps") or {}).items():
        for _pair in _items:
            if isinstance(_pair, (list, tuple)) and len(_pair) == 2 \
                    and isinstance(_pair[1], (list, tuple)):
                cmap_stops += len(_pair[1])
    ds_ramps = sum(len(v) for k, v in (data.get("ds") or {}).items()
                   if k != "flatui" and isinstance(v, dict))
    ramps = cmaps + ds_ramps

    solids = (sum_len(data.get("zhongguose")) + len(data.get("css") or [])
              + sum_len(data.get("xkcd")))
    return {
        "curated": curated, "std": std, "tail": tail, "palettes": palettes,
        "cmaps": cmaps, "ds_ramps": ds_ramps, "ramps": ramps, "solids": solids,
        # 单色的三个分库各是多少（README 那一格把三个数并排写着）——
        # 只核总和的话，三个分库中任何一个写错都看不出来（总数仍对得上）。
        "zhongguose": sum_len(data.get("zhongguose")),
        "css_named": len(data.get("css") or []),
        "xkcd_named": sum_len(data.get("xkcd")),
        "cmapTypes": len(data.get("cmapTypes") or {}),
        "cmap_stops": cmap_stops,
        # 类型分档也实测：文档里写「顺序 N / 发散 N …」的那一组数没人核。
        "cmap_type_breakdown": _cmap_type_breakdown(data),
        "scenes": len(data.get("schemes") or []),
        # 场景方案引用到多少张色板（场景轴只覆盖被引用过的那些）；
        # 源码注释里写着这句数字，须一并核对。
        "scene_pals": len({
            p for sc in (data.get("schemes") or [])
            for p in (sc.get("pals") or [])
        }),
        # matplotlib 侧的 colormap 条数：真值是 build_data.py 的 CMAP_GROUPS。
        # 这里数「名单里且 data.js 里真有」的条数——两处对不上说明数据没重建。
        "mpl_cmaps": _mpl_cmap_count(data),
        # 来源库（不含策展区）有多少张：STYLE_OF_GROUP 那张「来源分区 → 风格」
        # 表只管这一部分，策展区的 29 张另走 data.js 的 style 字段。
        "src_lib": palettes - curated,
        # 顺序型色阶有多少条（DATA.cmapTypes 里 type == 'seq' 的条数）——
        # 源码注释里写着「搜『顺序』得能拿到全部 N 条」。
        "cmap_seq": (_cmap_type_breakdown(data)).get("seq", 0),
    }


def _mpl_cmap_count(data):
    """matplotlib 侧的 colormap 条数（= build_data.py 的 CMAP_GROUPS 名单）。"""
    import ast
    src = read("tools/build_data.py")
    if not src:
        return 0
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return 0
    groups = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 \
                and getattr(node.targets[0], "id", "") == "CMAP_GROUPS":
            try:
                groups = ast.literal_eval(node.value)
            except ValueError:
                groups = None
    if not isinstance(groups, dict):
        return 0
    cmaps = data.get("cmaps") or {}
    n = 0
    for gname, names in groups.items():
        have = {e[0] for e in (cmaps.get(gname) or []) if isinstance(e, list) and e}
        n += sum(1 for x in names if x in have)
    return n


def _cmap_type_breakdown(data):
    """DATA.cmapTypes 的分档计数：{'seq': 104, 'div': 36, …}。"""
    out = {}
    for t in (data.get("cmapTypes") or {}).values():
        out[t] = out.get(t, 0) + 1
    return out


def expect(doc_name, text, pattern, label, want, group):
    """在文档里取一个数字，与实测值比。取不到 → 算问题（不跳过）。

    **所有**匹配处都要等于实测值：只取第一处的话，同一句话在文档里出现两次
    （一处对一处错）时，核的是先出现的那一处——后一处错了没人知道。
    """
    got_all = []
    for m in re.finditer(pattern, text):
        try:
            got_all.append(int(m.group(group)))
        except (IndexError, ValueError):
            bad(f"{doc_name}：取「{label}」的数字时正则分组不对（group {group} 取不到）")
            return
    if not got_all:
        bad(f"{doc_name}：找不到「{label}」这一处（正则匹配不上，可能改写时把数字删了）")
        return
    if any(g != want for g in got_all):
        bad(f"{doc_name}：{label} 写的是 {sorted(set(got_all))}，实际是 {want}")


def check_counts():
    c = counts_from_data()
    if not c:
        return
    rdm = read("README.md")
    dsg = read("DESIGN.md")
    n_before = len(problems)

    # README 首屏的三行总表
    expect("README.md", rdm,
           r"\|\s*\*\*多色组合\*\*\s*\|[^|]*\|\s*(\d+)\s*组\s*\|",
           "多色组合总表行", c["palettes"], 1)
    expect("README.md", rdm,
           r"\|\s*\*\*色阶\*\*\s*\|[^|]*\|\s*(\d+)\s*条\s*\|",
           "色阶总表行", c["ramps"], 1)
    expect("README.md", rdm,
           r"\|\s*\*\*单色\*\*\s*\|[^|]*\|\s*(\d+)\s*种\s*\|",
           "单色总表行", c["solids"], 1)
    # 单色那一格里的**三个分库条数**也要逐个核：总表行只核了总和 1623，
    # 三个分库中任何一个写错（526 / 148 / 949）都看不出来——总数仍对得上。
    # README 与 DESIGN.md 各写了一份，两份都要核（DESIGN 里那句还多了「含拼音」）。
    solid_pat = (r"中国传统色\s*(\d+)(?:\s*含拼音)?\s*\+\s*CSS 命名色\s*(\d+)"
                 r"\s*\+\s*xkcd 命名色\s*(\d+)")
    for rel, text in (("README.md", rdm), ("DESIGN.md", read("DESIGN.md"))):
        hits = re.findall(solid_pat, text)
        if not hits:
            bad("%s 里找不到「中国传统色 N + CSS 命名色 N + xkcd 命名色 N」那一处" % rel)
            continue
        for got in hits:
            for g, want, label in ((got[0], c["zhongguose"], "中国传统色"),
                                   (got[1], c["css_named"], "CSS 命名色"),
                                   (got[2], c["xkcd_named"], "xkcd 命名色")):
                if int(g) != want:
                    bad("%s 里%s写的是 %s，实测 %d" % (rel, label, g, want))

    # README「页面结构」表里的分段写法
    expect("README.md", rdm,
           r"\*\*(\d+)\s*组\*\*色板扁平铺成一张网格：策展的\s*(\d+)\s*组\s*\+\s*"
           r"标准色板库\s*(\d+)\s*套\s*\+\s*主题影视/舒适护眼等长尾\s*(\d+)\s*组",
           "色板分段说明", c["palettes"], 1)
    expect("README.md", rdm, r"策展的\s*(\d+)\s*组\s*\+\s*标准色板库",
           "策展组数", c["curated"], 1)
    expect("README.md", rdm, r"标准色板库\s*(\d+)\s*套",
           "标准色板库套数", c["std"], 1)
    expect("README.md", rdm, r"长尾\s*(\d+)\s*组",
           "长尾组数", c["tail"], 1)
    expect("README.md", rdm,
           r"\*\*(\d+)\s*条\*\*：(\d+)\s*条 colormap", "色阶总条数", c["ramps"], 1)
    expect("README.md", rdm, r"\*\*\d+\s*条\*\*：(\d+)\s*条 colormap",
           "colormap 条数", c["cmaps"], 1)
    expect("README.md", rdm, r"\+\s*(\d+)\s*条设计系统色阶",
           "设计系统色阶条数", c["ds_ramps"], 1)
    # 色阶类型分档：README 的色阶页把各档条数写在正文里，须逐档核对。
    for zh, key in (("顺序", "seq"), ("发散", "div"), ("定性", "qual"),
                    ("循环", "cyc"), ("彩虹型", "other")):
        expect("README.md", rdm, re.escape(zh) + r"\s*(\d+)\s*/",
               "色阶类型 %s" % zh, c["cmap_type_breakdown"].get(key, 0), 1)

    # DESIGN.md 的三区分解
    expect("DESIGN.md", dsg,
           r"\| 多色组合（`pal`） \| (\d+) 组色板（策展 (\d+) \+ 标准库 (\d+) \+ 长尾 (\d+)）",
           "色板三区分解", c["palettes"], 1)
    expect("DESIGN.md", dsg, r"\| 多色组合（`pal`） \| \d+ 组色板（策展 (\d+)",
           "策展组数", c["curated"], 1)
    expect("DESIGN.md", dsg, r"\| 多色组合（`pal`） \| \d+ 组色板（策展 \d+ \+ 标准库 (\d+)",
           "标准库组数", c["std"], 1)
    expect("DESIGN.md", dsg, r"\| 多色组合（`pal`） \| \d+ 组色板（策展 \d+ \+ 标准库 \d+ \+ 长尾 (\d+)",
           "长尾组数", c["tail"], 1)

    # 只看这一段自己的问题：版本号段的失败不该吞掉计数段的「✓」
    # （两段是独立的事实，读者要一眼看出哪一段有问题）。
    if len(problems) == n_before:
        print(f"✓ 文档里的条数与 data.js 实测一致："
              f"色板 {c['palettes']}（策展 {c['curated']} + 标准库 {c['std']} + 长尾 {c['tail']}）"
              f" · 色阶 {c['ramps']}（colormap {c['cmaps']} + 设计系统 {c['ds_ramps']}）"
              f" · 单色 {c['solids']}")


# ---------------------------------------------------------------- 面板按钮的文字
def _html_axis_buttons(html, container_id):
    """从 index.html 里取出某个筛选轴容器的按钮：[(data-v, 按钮文字)]。

    容器是 `<div class="fgroup" id="xxx">…</div>`，按钮是它的直接子节点；
    这里按 div 深度找容器的结束位置，不靠正则猜嵌套。
    """
    m = re.search(r'id="' + re.escape(container_id) + r'"', html)
    if not m:
        return None
    start = html.rfind("<div", 0, m.start())
    if start < 0:
        return None
    depth = 0
    i = start
    end = len(html)
    while i < len(html):
        nxt_div = html.find("<div", i + 1)
        nxt_end = html.find("</div>", i + 1)
        if nxt_end < 0:
            end = len(html)
            break
        if 0 <= nxt_div < nxt_end:
            depth += 1
            i = nxt_div
            continue
        if depth == 0:
            end = nxt_end
            break
        depth -= 1
        i = nxt_end
    block = html[start:end]
    out = []
    for bm in re.finditer(r'<button\b[^>]*\bdata-v="([^"]+)"[^>]*>(.*?)</button>', block, re.S):
        text = re.sub(r"<[^>]+>", "", bm.group(2))
        out.append((bm.group(1), re.sub(r"\s+", " ", text).strip()))
    return out


def _js_label_table(js_text, name):
    """从 JS 里取一张 `const NAME = {k:'v', …};` 形式的 label 表。"""
    m = re.search(r"const\s+" + re.escape(name) + r"\s*=\s*\{(.*?)\}\s*;", js_text, re.S)
    if not m:
        return None
    return dict(re.findall(r"([A-Za-z0-9_\-]+)\s*:\s*'([^']*)'", m.group(1)))


def check_facet_labels():
    """筛选面板按钮上的文字必须与 JS 的 label 表一致。

    按钮文字在 index.html 与 JS 的 label 表是两处独立维护——
    改了一处忘了另一处，条件条上的 chip 名与按钮上写的就对不上。
    现在 JS 的表是真值（07-collections.js 的 syncFacetLabels 会按表落一遍），
    HTML 里那份只当首帧占位；两者不一致时首帧与落定后的文字会闪一下，
    所以这里守着它。
    """
    html = read("index.html")
    js = "".join(read("assets/js/%s" % f) for f in
                 ("01-color-science.js", "06-palettes.js", "07-collections.js"))
    # 容器 id → (表名, 表在哪个文件里)
    axes = [
        ("#curTone", "TONE_ZH"),
        ("#curCount", "COUNT_LABEL"),
        ("#colSrc", "COL_SRC_LABEL"),
        ("#colLight", "LIGHT_ZH"),
        ("#colChroma", "CHROMA_ZH"),
    ]
    n_before = len(problems)
    for sel, table_name in axes:
        cid = sel.lstrip("#")
        buttons = _html_axis_buttons(html, cid)
        if buttons is None:
            bad(f"index.html 里找不到筛选轴容器 {cid}")
            continue
        # 注意：找不到按钮时返回的是空列表（不是 None），下面那个 for 一次都不跑，
        # 这根轴一个字都没比对却照样报「✓」。语料下限：每根轴至少要有几个按钮可比。
        if not buttons:
            bad(f"index.html 的筛选轴 {cid} 里一个按钮都没解析到——"
                f"这一轴的文字一个字都没比对（多半是 data-v 改名了）")
            continue
        table = _js_label_table(js, table_name)
        if not table and table_name == "COUNT_LABEL":
            # COUNT_LABEL 是由 COUNT_BUCKETS 派生的空壳，直接读那张源表
            table = dict(re.findall(r"\{\s*v\s*:\s*'([^']+)'\s*,\s*label\s*:\s*'([^']+)'", js))
        if not table:
            bad(f"JS 里找不到 label 表 {table_name}（正则没匹配上）")
            continue
        for v, text in buttons:
            if v == "all":
                continue        # 「全部」复位按钮不在任何表里
            want = table.get(v)
            if want is None:
                bad(f"{cid} 的按钮 data-v=\"{v}\" 在 label 表 {table_name} 里没有对应条目")
                continue
            if text != want:
                bad(f"{cid} 的按钮 data-v=\"{v}\"：HTML 里写「{text}」，"
                    f"label 表 {table_name} 里是「{want}」")
    if len(problems) == n_before:
        print(f"✓ 筛选面板按钮的文字与 JS 的 label 表一致（{len(axes)} 根轴）")


# ---------------------------------------------------------------- 排序档的逐档说明
# 三页的排序下拉都是「选项文字 + option 的 title」两件套（两张表）。
# 新加一档时只加 label 忘了加 title，页面上看不出异样——那一档没有一句话说明。

# 这条检查盯两件事：
#   ① label 表里的每一个键都要在 title 表里有条目（非空）；
#   ② 两张表的键集合必须完全一致（title 表多出来的键 = 有人加了档又删了 label）。
SORT_TABLES = [
    ("多色组合", "SORT_LABEL", "SORT_TITLE", "assets/js/06-palettes.js"),
    ("单色", "COLOR_SORT_LABEL", "COLOR_SORT_TITLE", "assets/js/07-collections.js"),
    ("色阶", "RAMP_SORT_LABEL", "RAMP_SORT_TITLE", "assets/js/07-collections.js"),
]


def check_sort_titles():
    """三页的每个排序档都要有一句话说明（option 的 title），且两表键集合一致。"""
    n_before = len(problems)
    for page, label_name, title_name, path in SORT_TABLES:
        full = ROOT / path
        if not full.exists():
            bad(f"找不到 {path}——{page}的排序档说明无处可查")
            continue
        js = full.read_text(encoding="utf-8")
        labels = _js_label_table(js, label_name)
        titles = _js_label_table(js, title_name)
        if not labels:
            bad(f"{path} 里找不到 label 表 {label_name}（正则没匹配上）")
            continue
        if not titles:
            bad(f"{path} 里找不到 title 表 {title_name}（正则没匹配上）")
            continue
        # ① 每个档都要有非空的说明
        for k in sorted(labels):
            t = titles.get(k)
            if t is None:
                bad(f"{page}的排序档「{k}」没有说明——{title_name} 里缺这一项"
                    "（下拉里那一档的 option 没有 title，页面上看不出异样）")
            elif not t.strip():
                bad(f"{page}的排序档「{k}」的说明是空字符串——"
                    f"{title_name} 里这一项没写")
        # ② 两表键集合一致
        only_label = sorted(set(labels) - set(titles))
        only_title = sorted(set(titles) - set(labels))
        if only_label:
            bad(f"{page}：{label_name} 里有档没有对应说明：{' / '.join(only_label)}")
        if only_title:
            bad(f"{page}：{title_name} 里有说明但没有对应的档：{' / '.join(only_title)}"
                "（这一档界面上根本不存在）")
    if len(problems) == n_before:
        print(f"✓ 三页的排序档都有一句话说明（{len(SORT_TABLES)} 张表）")


# ---------------------------------------------------------------- 源码注释里的计数
# 文档里的数字由 check_counts 守着；源码注释里的数字没人管，库一变就会悄悄过期。

# 口径：只认「数字 + 量词」明确搭配的写法，对不上就报；认不出来的写法一律放过
# ——宁可漏报，不可误报（一个天天误报的检查等于没有检查）。

# 只扫注释：代码里的数字是算出来的，本来就跟着数据走。
# 豁免：要写历史数字就别用下表的量词搭配，或在该处加一行**只写着** `# no-count-check`
# 的注释（整条只有这个标记才算——说明文字里提到它不算，否则那条计数核对会被顺带免掉）。
COUNT_PHRASES = [
    (r"(\d+)\s*组色板", "palettes", "组色板"),
    (r"(\d+)\s*套策展色板", "curated", "套策展色板"),
    (r"(\d+)\s*套标准色板", "std", "套标准色板"),
    (r"(\d+)\s*条色阶", "ramps", "条色阶"),
    (r"(\d+)\s*个单色", "solids", "个单色"),
    (r"色阶页上会有\s*(\d+)\s*组", "ramps", "色阶页上会有 N 组"),
    # print.css 里同一句话的另一半（「单色页上会有 N 组 ★ / ⧉」）——先前没进名单，
    # 那一处写错也没人报（它跟「色阶页上会有 N 组」在同一段注释里）。
    (r"单色页上会有\s*(\d+)\s*组", "solids", "单色页上会有 N 组"),
    # 「全部 N 张色板」「全库 N 个命名色」必须带限定词才认：
    # 「张色板」也用来写估算、「个命名色」同样两义，不加限定词会误报。
    # 宁可漏报，不可误报：认不出来的搭配一律放过。
    (r"全部\s*(\d+)\s*张色板", "palettes", "全部 N 张色板"),
    (r"全库\s*(\d+)\s*个命名色", "solids", "全库 N 个命名色"),
    # 「明明有 N 张卡」「分类表，N/N 覆盖」「N 张色板里只有 M 张被方案引用过」：
    # 这三种搭配实测漂过，所以加进来盯；最后一条两个数都要对。
    # 认不出来的搭配照样放过：宁可漏报，不可误报（告警一旦有假就没人敢信了）。
    (r"明明有\s*(\d+)\s*张卡", "palettes", "明明有 N 张卡"),
    # colormap 的条数有两种口径，各按**实际写法**认：
    #   · 全库 colormap 数（DATA.cmaps）——05-preview.js 写「分类表，N/N 覆盖」；
    #   · matplotlib 侧那部分（build_data.py 的 CMAP_GROUPS 名单）——

    #     07-collections.js 写「全部 N 条 matplotlib 色阶」。

    # 先前那条「N 条 colormap」在源码里一次也没匹配上，是一条从不执行的
    # 判据（§7.0 第 1 条）——按实际写法写，判据才真的在看东西。
    (r"分类表，\s*(\d+)\s*/\s*\d+\s*覆盖", "cmaps", "分类表，N/N 覆盖"),
    (r"全部\s*(\d+)\s*条\s*matplotlib\s*色阶", "mpl_cmaps", "全部 N 条 matplotlib 色阶"),
    # 「N 张卡片只占一个 Tab 停靠点」写的是**当前规模**，量词太自由，只能按整句认。
    (r"(\d+)\s*张卡片只占一个 Tab 停靠点", "palettes", "N 张卡片只占一个 Tab 停靠点"),
    # 再补两条（这两处的数都随库规模变，没有任何别的地方核）：
    #   · 「来源库那 N 张」——STYLE_OF_GROUP 那张表只管来源库（不含策展区）；
    #   · 「全部 N 条顺序色阶」——顺序型色阶的条数（DATA.cmapTypes 里 type=='seq'）。
    (r"来源库那\s*(\d+)\s*张", "src_lib", "来源库那 N 张"),
    (r"全部\s*(\d+)\s*条\s*顺序色阶", "cmap_seq", "全部 N 条顺序色阶"),
]


def _comments(path, text):
    """抽出文件里的注释文本 [(行号, 注释内容)]。"""
    out = []
    if path.endswith(".js"):
        # /* … */ 与 // …（行注释）。行注释要避开 URL 里的 "://"，
        # 否则 "https://…" 之后的那半行会被当成注释（里面有数字就会误报）。
        for m in re.finditer(r"/\*.*?\*/", text, re.S):
            out.append((text[:m.start()].count("\n") + 1, m.group(0)))
        for m in re.finditer(r"(?<!:)//[^\n]*", text):
            out.append((text[:m.start()].count("\n") + 1, m.group(0)))
    elif path.endswith(".css"):
        for m in re.finditer(r"/\*.*?\*/", text, re.S):
            out.append((text[:m.start()].count("\n") + 1, m.group(0)))
    elif path.endswith(".html"):
        for m in re.finditer(r"<!--.*?-->", text, re.S):
            out.append((text[:m.start()].count("\n") + 1, m.group(0)))
    return out


def check_inline_counts():
    """源码注释里写着的库条数必须与 data.js 实测一致。"""
    c = counts_from_data()
    if not c:
        return
    n_before = len(problems)
    files = []
    for p in sorted((ROOT / "assets").rglob("*")):
        if p.is_file() and p.suffix in (".js", ".css"):
            files.append(p)
    files.append(ROOT / "index.html")
    # sw.js 的注释里同样写着库条数（离线清单的条数），它不在 assets/ 下，要单独加进来。
    files.append(ROOT / "sw.js")
    # CI 工作流的注释里也写着库条数（「1623 色的三方比对」这类）——它同样不在 assets/ 下。
    # CI 注释最容易漂：它既不在源文件里，也没有「源文件里的条数」那种天然对照。
    files.append(ROOT / ".github" / "workflows" / "ci.yml")
    hits = 0
    per_pattern = {label: 0 for _, _, label in COUNT_PHRASES}
    for p in files:
        rel = str(p.relative_to(ROOT)).replace("\\", "/")
        text = p.read_text(encoding="utf-8", errors="replace")
        for line, comment in _comments(rel, text):
            # 豁免标记必须是**整条注释只有这一个词**——按「注释里出现这个词」
            # 判的话，任何在说明文字里提到它的注释都会顺带免掉这条计数核对。
            if comment.strip().strip("#/*<> ").strip() == "no-count-check":
                continue
            for pat, key, label in COUNT_PHRASES:
                for m in re.finditer(pat, comment):
                    got = int(m.group(1))
                    want = c[key]
                    hits += 1
                    per_pattern[label] += 1
                    if got != want:
                        bad("%s:%d 注释里写「%s」是 %d，实测 %d"
                            % (rel, line, label, got, want))
    # 命中数**要有下限**：把各处注释里的条数写法全改掉时，
    # 这一段会打印「✓ …（核对了 0 处）」——扫到 0 个等于没扫。
    # 下限写法见本仓的语料下限惯例（DESIGN §7.0）。
    if hits < 3:
        bad(f"源码注释里的库条数只核对了 {hits} 处（下限 3）——"
            f"多半是注释的写法全变了，这条核对等于没跑")
    # 总数够、某一类却一条没命中，同样是「没在看它」：把「明明有 N 张卡」
    # 全改成别的写法，总数照样够，这条判据却已经没人守了。
    # 所以每种搭配各自也要有下限（这里各留 1 处即可——判据是「有没有在看」）。
    for label, n in sorted(per_pattern.items()):
        if n < 1:
            bad(f"注释计数判据「{label}」一处都没命中——多半是写法变了，这条核对没在看它")
    if len(problems) == n_before:
        print(f"✓ 源码注释里的库条数与 data.js 实测一致（核对了 {hits} 处）")


# ---------------------------------------------------------------- CI 接线
# tools/ 里每个「守门脚本」都必须被 CI 调用——**一个没人跑的检查等于没有检查**。
# 反过来，CI 里跑着的脚本也必须真的存在于 tools/（路径写错就是静默跳过）。

# 判定口径：文件名匹配 check_*.py / audit_*.py / smoke_test*.py，
# 或是 count_asserts.py / css_comment_scan.py / sync_hue_groups.py。

# build_*.py 的 --check 形态**也是守门脚本**（删掉它本检查一条都不报），
# 所以另列一份名单；shot_*.py / data_format.py 不在名单里。
BUILD_GATES = [
    # 这些是**整条命令**：文件名口径下把 --check-cmaps 删掉（--check-values
    # 那行还在）或把 --check 改成 --check-disabled，本检查一条都不报。
    # 接线要回答的是「这一条命令跑不跑」，不是「这个文件名出现过没有」。
    "python tools/build_data.py --check --strict",
    "python tools/build_palettes.py --check",
    # build_pinyin.py --check 也是守门脚本（拼音核对），删掉作业照样绿灯。
    "python tools/build_pinyin.py --check",
    # --check-cmaps 是**另一条**核对（色阶库与官方库逐条重采比对）。
    "python tools/build_palettes.py --check-cmaps",
    "python tools/build_icons.py --check",
]
# 必须带 --strict 运行的调用：--strict 的作用是「缺依赖 / 取不到实现 = 不通过」，
# 少了它，那些「取不到就静默跳过」的段落会重新变成空跑而作业照样绿灯。
# 这里盯的是**确切的调用串**——只查文件名的话，把 --strict 删掉没人会发现。
STRICT_CALLS = [
    "python tools/check_vision.py --strict",
    "python tools/check_taxonomy.py --strict",
    "python tools/check_hue_families.py --strict",
    "python tools/check_codegen.py --strict",
    "python tools/audit_names.py --strict",
    "python tools/build_data.py --check --strict",
    "python tools/build_palettes.py --verify-types --strict",
]
# ⚠ 另有一类调用，**既不带 --strict、也不在 BUILD_GATES 的判定范围内**：
# 它们是 CI 独有的「只此一处」调用，删掉工作流里那一行 → 对应的核对没人跑，
# 而上面两条规则都发现不了。这里盯**确切的调用串**，少一个字符都算掉线。
REQUIRED_CALLS = [
    "python tools/build_pinyin.py --check",
    "python tools/build_palettes.py --check-values",
    "python tools/build_data.py --sync-matplotlib",
]

# CI 里调用 tools/ 脚本的写法：python 与 python3 都认（工作流跑在 ubuntu 上，
# 两种写法都可能出现）。下面两处判据共用这一个正则——口径不统一的话，
# 改成 python3 之后「同一作业里重复调用」的检测会整个失效。
PY_CALL_RE = r"python3?\s+tools/[A-Za-z0-9_.-]+\.py(?: --[a-z-]+)*"

# tools/ 下的脚本分三类：**守门脚本**（必须被 CI 调用）、**库**（被别的脚本
# import，自己不跑）、**生成器 / 手工工具**（要本地跑，CI 只跑它的 --check 形态）。
# 分类**显式列出**，而不是按文件名前缀猜：前缀猜法（check_ / audit_ / smoke_test）

# 漏掉的写法——verify_*.py、lint_*.py、guard_*.py——会让新守门脚本静默逃出
# CI 的账目：它在 CI 上从没跑过，却没有人发现（§7.0 第 1 条）。
TOOL_LIBS = {
    "assert_util.py", "color_math.py", "data_format.py", "js_text.py",
}
TOOL_MANUAL = {
    # 生成器：CI 只跑 --check 形态（见 BUILD_GATES），其余形态要本地跑
    "build_data.py", "build_icons.py", "build_palettes.py", "build_pinyin.py",
    "refresh_framework_palettes.py",
    # 手工工具：各断点截图存档用，不在 CI
    "shot_responsive.py",
}


def _imported_modules(path):
    """这个文件真正 import 的模块名（AST 取语句，不看字符串里的字样）。

    解析不了时返回 None——**不是空集**：空集与「确实没 import 任何东西」
    混同起来，就会在文件本身有语法错误时报出假问题。
    """
    import ast
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except (SyntaxError, OSError, ValueError):
        return None
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            if not node.level and node.module:
                out.add(node.module.split(".")[0])
    return out


def check_tool_libs_are_imported():
    """列进 TOOL_LIBS 的模块必须真的被别的脚本 import。

    分类名单是「哪个脚本必须进 CI」的唯一依据：名单里的就不查接线。
    于是一个**守门脚本**只要被误写进 TOOL_LIBS，就此从 CI 的账目里消失——
    它在 CI 上从没跑过，却没有人发现（§7.0 第 2 条：缺依赖不许静默跳过，
    这里同理：不许静默不跑）。
    所以反过来验它的**性质**：库里是被人 import 的；没人 import 它的，
    就是被错放了位置的守门脚本。
    """
    n_before = len(problems)
    mods = {}
    for p in sorted((ROOT / "tools").glob("*.py")):
        imported = _imported_modules(p)
        if imported is None:
            bad("tools/%s 解析不了，import 关系不完整——这条核对没在看它" % p.name)
        mods[p.name] = imported
    for name in sorted(TOOL_LIBS):
        stem = name[:-3] if name.endswith(".py") else name
        users = [f for f, imported in mods.items()
                 if f != name and imported and stem in imported]
        if not users:
            bad("tools/%s 被列进 TOOL_LIBS（不进 CI），却没有任何脚本 import 它——"
                "它其实是守门脚本，必须接进 CI；要么从 TOOL_LIBS 里去掉" % name)
    if len(problems) == n_before:
        print("✓ TOOL_LIBS 里的 %d 个模块都真的被别的脚本 import（列进「库」逃不掉 CI 接线）"
              % len(TOOL_LIBS))


# 「N 步核对」的口径：**在 tools/ 下跑脚本的步**算一步核对（装依赖、checkout 不算）。
# 全仓库只认这一个口径——两个口径各数各的，README 里那个数就永远对不上：CI 加一步
# **不跑检查**的步，一个口径 +1、另一个 +0，两条判据互相打架。
def _ci_check_steps(wf_text):
    """每个作业里「跑 tools/ 下脚本」的步数；工作流读不出作业时返回空字典。"""
    try:
        import yaml
        doc = yaml.safe_load(wf_text)
    except Exception:
        doc = None
    if isinstance(doc, dict) and doc.get("jobs"):
        out = {}
        for jname, job in doc["jobs"].items():
            n = 0
            for step in (job.get("steps") or []):
                run = step.get("run")
                if isinstance(run, str) and re.search(r"tools/[A-Za-z0-9_.-]+\.py", run):
                    n += 1
            out[jname] = n
        return out
    # 没有 PyYAML 时按文本数：按 `- name:` 切成步，取该步里 `run:` 之后的部分。
    out = {}
    for m in re.finditer(r"^  ([a-z0-9_-]+):\s*$([\s\S]*?)(?=^  [a-z0-9_-]+:\s*$|\Z)",
                         wf_text, re.M):
        jname, body = m.group(1), m.group(2)
        n = 0
        for chunk in re.split(r"^\s*- name: .+$", body, flags=re.M)[1:]:
            idx = chunk.find("run:")
            if idx >= 0 and re.search(r"tools/[A-Za-z0-9_.-]+\.py", chunk[idx:]):
                n += 1
        out[jname] = n
    return out


def check_ci_wiring():
    """守门脚本必须都被 CI 调用；CI 里调用的脚本必须都存在、且已入版本库。"""
    wf_rel = ".github/workflows/ci.yml"
    wf_file = ROOT / wf_rel
    if WORKFLOW_PATH is not None:
        # --workflow：查别的工作流文件（tools/check_wiring_selftest.py 靠它
        # 把「破坏过的副本」喂进来，证明这些判据真的会报——否则它们自己就是假绿）。
        wf_file = Path(WORKFLOW_PATH)
        wf_rel = str(WORKFLOW_PATH)
    if not wf_file.exists():
        bad(f"缺少 CI 工作流 {wf_rel}")
        return
    wf = wf_file.read_text(encoding="utf-8")
    # 注意：接线判断不能被**注释掉的行**满足——ci.yml 里写一行
    # `# run: python tools/check_x.py` 就能让「接进了 CI」与「带 --strict」都过。
    # 办法：① 剔掉整行注释再匹配；② 能装 PyYAML 时按 YAML 解析出的真实 run: 核一遍。
    wf_code = "\n".join(l for l in wf.splitlines() if not l.lstrip().startswith("#"))
    # 精确匹配要按**行**比，所以备一条逐行清单：去空白与注释行，只留整行命令。
    wf_code_lines = set()
    for l in wf_code.splitlines():
        l = l.strip()
        if l and not l.startswith("#"):
            wf_code_lines.add(l)
    wf_runs = None
    wf_jobs = None
    try:
        import yaml
        doc = yaml.safe_load(wf)
        wf_jobs = doc.get("jobs") or {}
        wf_runs = set()
        for job in wf_jobs.values():
            for step in (job.get("steps") or []):
                run = step.get("run")
                if isinstance(run, str):
                    for line in run.splitlines():
                        line = line.strip()
                        if line and not line.startswith("#"):
                            wf_runs.add(line)
    except Exception:  # noqa: BLE001 —— 没有 PyYAML 就退回剔注释后的子串匹配
        wf_runs = None

    def called(needle):
        """这个调用串在 CI 里真的跑着吗（注释行不算）。

        判据是**整条命令精确匹配**，不是子串匹配——
        子串口径下下面两处判据形同虚设：
          · `python tools/check_hue_families.py --strict-disabled`
            照样满足 STRICT_CALLS 里的「…--strict」——--strict 没了没人发现；
          · 删掉 `python tools/build_palettes.py --check-cmaps`，
            BUILD_GATES 里的「tools/build_palettes.py」仍被 `--check-values`
            那行命中 → 一条都不报。
        接线要回答的是「**这一条命令**跑不跑」，所以按整行比对。
        """
        if wf_runs is not None:
            return needle in wf_runs
        return needle in wf_code_lines

    def calls_script(name):
        """CI 里有没有**以这个脚本为主命令**地调用它。

        不能用子串：`tools/check_dupes.py` 不是 `tools/check_dupes_selftest.py`
        的子串（这点没问题），但 `tools/build_palettes.py` **是**
        `tools/build_palettes.py --check-cmaps` 的子串——按「命令开头是这条脚本」
        匹配才对。
        """
        pat = re.compile(r'^python3?\s+tools/%s(\s|$)' % re.escape(name))
        if wf_runs is not None:
            return any(pat.match(r) for r in wf_runs)
        return any(pat.match(l) for l in wf_code_lines)

    n_before = len(problems)
    on_disk = sorted(p.name for p in (ROOT / "tools").glob("*.py"))
    # 分类名单里的名字必须都还在——名单过期（文件被删/改名）会让「必须进 CI」
    # 的集合悄悄变形，而没人知道它少了几条。
    for name in sorted(TOOL_LIBS | TOOL_MANUAL):
        if name not in on_disk:
            bad(f"tools/ 下的 {name} 不存在了——分类名单过期了：要么补回文件，"
                f"要么把它从名单里去掉（别让「必须进 CI」的集合无声变形）")
    gates = [n for n in on_disk if n not in TOOL_LIBS and n not in TOOL_MANUAL]
    if not gates:
        bad("tools/ 下没找到任何守门脚本——判定规则是不是失效了")
        return
    for n in gates:
        if not calls_script(n):
            bad(f"{wf_rel} 里没有调用 tools/{n}——这个检查在 CI 上从来没跑过")
    for n in BUILD_GATES:
        if not called(n):
            bad(f"{wf_rel} 里没有「{n}」—— 它的 --check 形态是守门脚本，"
                f"从工作流里删掉不会有人发现")
    # --strict 的确切调用串：少一个「--strict」就是重新打开一个假绿口子
    for call in STRICT_CALLS:
        if not called(call):
            bad(f"{wf_rel} 里没有「{call}」—— --strict 被去掉后，"
                f"缺依赖 / 取不到实现的那几段会被静默跳过，作业照样绿灯")
    # 「只此一处」的调用：既不在 STRICT_CALLS 里，也不是任何脚本的 --check 形态，
    # 上面的规则都发现不了它们被摘掉。
    for call in REQUIRED_CALLS:
        if not called(call):
            bad(f"{wf_rel} 里没有「{call}」—— 这条核对在 CI 上从来没跑过，"
                f"而删掉它不会有任何检查发现")
    # 同一个调用串在**同一个作业里**出现两次 = 有一步是白跑的。
    # 重复不致命，但会让「CI 跑了哪些检查」这份账目对不上，也会掩盖真正的
    # 重复原因（同一件事用两套口径跑）。分作业统计：不同作业各跑一次是合理的。
    job_name = "(工作流整体)"
    per_job = {}
    for line in wf_code.splitlines():
        m = re.match(r"^  ([A-Za-z0-9_-]+):\s*$", line)
        if m:
            job_name = m.group(1)
        for c in re.finditer(PY_CALL_RE, line):
            per_job.setdefault(job_name, {})
            per_job[job_name][c.group(0)] = per_job[job_name].get(c.group(0), 0) + 1
    for job, calls in sorted(per_job.items()):
        for call, n in sorted(calls.items()):
            if n > 1:
                bad(f"{wf_rel} 的作业「{job}」里「{call}」出现了 {n} 次——"
                    f"有一步是重复的（白跑一遍，也让「CI 跑了哪些检查」这份账目对不上）")
    # README 里写着两段 CI 各有几步核对（「static（N 步静态核对）/ e2e（M 步端到端测试）」）——
    # 这两个数没人核：CI 加一步而 README 不改，账目就与实情不符；
    # 删一步更糟（那条检查从此没人跑，README 还写着它跑过）。口径见下。
    steps_by_job = _ci_check_steps(wf)
    if not steps_by_job:
        bad("CI 工作流里一个作业都没解析出来——「README 写的 CI 步数」这条判据没跑")
    else:
        rdm_steps = read("README.md")
        for jname, label in (("static", "静态核对"), ("e2e", "端到端测试")):
            m = re.search(r"`%s`（(\d+) 步%s" % (jname, label), rdm_steps)
            if not m:
                bad(f"README.md 里找不到「`{jname}`（N 步{label}）」这一处")
                continue
            want = int(m.group(1))
            got = steps_by_job.get(jname)
            if got is None:
                bad(f"CI 工作流里没有作业「{jname}」——README 写的「{want} 步{label}」无从核对")
                continue
            if got != want:
                bad(f"README.md 里写的「`{jname}` {want} 步{label}」与 CI 工作流实际的 "
                    f"{got} 步对不上——CI 改了步数，README 没跟上")
    # 「本地检查」清单要跟 tools/ 对得上：全文摊在 docs/tooling.md、README 只留常用条目，
    # 两份拼起来扫，任一处提到即算。判定按「整行里真的提到这个脚本」——按子串认的话
    # `tools/check_dupes.py` 是 `tools/check_dupes_selftest.py` 的**子串**，会误算成已登记。
    rdm = read("README.md") + read("docs/tooling.md")
    # BUILD_GATES 是整条命令，落到清单里要取脚本名那一段。
    gate_names = list(gates) + [re.search(r'tools/([A-Za-z0-9_.-]+\.py)', c).group(1)
                                for c in BUILD_GATES if re.search(r'tools/([A-Za-z0-9_.-]+\.py)', c)]
    for n in gate_names:
        pat = r'(?m)^[^\n]*?tools/%s(?![A-Za-z0-9_.-])' % re.escape(n)
        if not re.search(pat, rdm):
            bad(f"README.md / docs/tooling.md 的检查清单里没有 tools/{n}——本地没人知道怎么跑它")
    # 反向：CI 里写了 tools/xxx.py，但磁盘上没有这个文件 → 作业必红（不是静默跳过）
    refs = sorted(set(re.findall(r"tools/([A-Za-z0-9_.-]+\.py)", wf)))
    if not refs:
        bad(f"{wf_rel} 里一个 tools/*.py 都没引用——判定规则是不是失效了")
    for ref in refs:
        if not (ROOT / "tools" / ref).exists():
            bad(f"{wf_rel} 调用了 tools/{ref}，但磁盘上没有这个文件")
    # 再往前一步：**文件在磁盘上 ≠ 已经进了版本库**。
    # 这一条守的是「本地全绿、推上去 CI 必红」——忘了 git add，提交里就没有它，
    # 远端 checkout 根本没有。本地跑时**一条都不会报**（文件就在硬盘上）。
    _check_ci_refs_tracked(refs)
    if len(problems) == n_before:
        print(f"✓ {len(gates)} 个守门脚本都接进了 CI")


def _git_tracked_paths():
    """git 索引里已跟踪的路径集合；不是 git 仓库 / 没有 git → None（判不了，不算错）。"""
    try:
        r = subprocess.run(
            # -c safe.directory=*：容器 / CI 里仓库目录的属主常与运行用户不一致，
            # git 会以「dubious ownership」直接拒绝（退出码 128）——
            # 那一来不是「没跟踪」，而是「查不动」，两者不该混为一谈。
            ["git", "-c", "safe.directory=*", "ls-files", "-z"],
            cwd=str(ROOT), capture_output=True, timeout=60,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    out = r.stdout.decode("utf-8", "replace")
    return {p for p in out.split("\0") if p}


def _check_ci_refs_tracked(refs):
    """CI 引用的每个 tools/ 脚本都必须已进入版本库（git ls-files 查得到）。"""
    tracked = _git_tracked_paths()
    if tracked is None:
        # 拿不到 git（不是仓库 / 没装 git）——判不了，但这里**算问题**而不是跳过：
        # 本脚本的规矩是「刻意不接受『查不到就跳过』：宁可红，不可假绿」。
        # CI 里 git 一定在（actions/checkout），跑不到只可能是环境坏了。
        bad("拿不到 git（不在 git 仓库里 / 没装 git）：无法核对"
            "「CI 引用的脚本是否已进版本库」——这一项没执行")
        return
    # **阳性对照**：这个脚本自己一定是已跟踪的。对照不成立 = git 查询本身有问题，
    # 那么「未跟踪」的判定就是拿坏尺子量东西——必须报出来，
    # 否则这一项成了「扫不到东西就报通过」的假绿。
    CONTROL = "tools/check_consistency.py"
    if CONTROL not in tracked:
        bad(f"阳性对照失败：{CONTROL} 明明是已跟踪的，却查不到——"
            f"git 查询本身不可靠，「CI 引用的脚本是否已进版本库」这一项没做成")
        return
    missing = [r for r in refs if ("tools/" + r) not in tracked]
    for r in missing:
        bad(f"ci.yml 调用了 tools/{r}，但它还没进版本库（git ls-files 查不到）——"
            f"本地能跑、推上去 CI 必红（记得 git add）")
    if not missing:
        print(f"  ✓ CI 引用的 {len(refs)} 个脚本都已进版本库（git ls-files 逐个查过）")


# ---------------------------------------------------------------- 离线资源
def _precache_entries(sw_text):
    """sw.js 的 PRECACHE 清单条目（只认**真在数组里**的那些）。

    整份文件扫 `'./xxx'` 会把注释里的例子也算进来：sw.js 里写着
    「'./index.html' 已在清单里」这类说明，扫全文时它算一条——
    于是「某条被注释掉了」这件事看不出来（它仍在扫描结果里），
    清单条数也会多算。这条判据守的正是「离线打开不 404」，
    认错了地方就等于没守。
    """
    code = js_text.strip_js_comments(sw_text)
    m = re.search(r"const\s+PRECACHE\s*=\s*\[(.*?)\]", code, re.S)
    if not m:
        return None
    return re.findall(r"'\./([^']+)'", m.group(1))


def check_offline():
    """sw.js 的 PRECACHE 清单必须与磁盘一一对应；manifest 的图标必须存在。"""
    sw = read("sw.js")
    n_before = len(problems)
    listed = _precache_entries(sw)
    if not listed:
        bad("sw.js 里没解析到 PRECACHE 清单（正则失效或清单被清空）")
        return
    for rel in listed:
        if not (ROOT / rel).exists():
            bad(f"sw.js 的 PRECACHE 列了 {rel}，但磁盘上没有这个文件")

    on_disk = [str(p.relative_to(ROOT)).replace("\\", "/")
               for p in list((ROOT / "assets").rglob("*")) + list((ROOT / "icons").rglob("*"))
               if p.is_file()]
    for rel in sorted(on_disk):
        if rel not in listed:
            bad(f"{rel} 在磁盘上但不在 sw.js 的 PRECACHE 里（离线打开时它会 404）")

    mf_txt = read("manifest.webmanifest")
    try:
        mf = json.loads(mf_txt)
    except Exception as e:  # noqa: BLE001
        bad(f"manifest.webmanifest 不是合法 JSON：{e}")
        return
    for ic in mf.get("icons", []):
        src = ic.get("src", "")
        if not (ROOT / src).exists():
            bad(f"manifest.webmanifest 引用了不存在的图标 {src}")
    # index.html 里引用的本地资源
    html = read("index.html")
    for rel in set(re.findall(r'(?:src|href)="(?!https?:|//|data:|#|mailto:)([^"]+)"', html)):
        rel = rel.split("?")[0].split("#")[0]
        if not rel:
            continue
        if not (ROOT / rel).exists():
            bad(f"index.html 引用了不存在的本地文件 {rel}")
        # 存在还不够——**必须进 PRECACHE**：上面那条只扫 assets/ 与 icons/，
        # 根目录下被 index.html 引用的文件不在扫描范围内，离线打开时它 404。
        # 判据：**被 index.html 引用的本地文件，必须在 PRECACHE 里**。
        elif rel not in listed and (ROOT / rel).is_file():
            bad(f"index.html 引用了 {rel}，但它不在 sw.js 的 PRECACHE 里"
                f"（离线打开时它会 404，而上面的清单核对扫不到根目录的文件）")
    # 用本段自己的快照：写成 `if not problems` 的话，前面任何一段失败都会
    # 让这里连「✓」都不打——读者会以为它没跑，而不是知道它也被判红了。
    if len(problems) == n_before:
        print(f"✓ 离线资源清单与磁盘一致（{len(listed)} 项）")


def check_scope_cats():
    """「用途」分类的**份数与名字**必须与代码一致（README 与 DESIGN.md 各一份）。

    为什么单列一条：多色组合页那根「用途」轴是全站最主要的一根筛选轴，
    它的分类表在 README（一行流水账）与 DESIGN.md §3.1d（一张表）里各写了一份，
    而代码的真值在 assets/js/06-palettes.js 的 SCOPE_CATS。
    实测这份表**漂过两次**：
      · 代码拆了「现代与影视主题」成三格，文档还写着 10 个分类；
      · 文档里的成员数与代码差着几十（「统计与通用图表」84 vs 53）。
    漂了没人发现——文档里的条数与数据不一致，读者只会照着过期数字找东西。

    这里只核**份数与名字**（从源码里直接解析 SCOPE_CATS，不跑浏览器）：
    成员数要真算得把整站跑起来（分类成员表是运行时算的），成本高；
    而「分类叫什么、有几格」是文档里最常被改坏、也最该当场报出来的那部分。
    """
    js = read("assets/js/06-palettes.js")
    m = re.search(r"const\s+SCOPE_CATS\s*=\s*\[(.*?)\n\];", js, re.S)
    if not m:
        bad("assets/js/06-palettes.js 里解析不到 SCOPE_CATS——这条核对没在看它")
        return
    cats = re.findall(r"key:'([^']+)'\s*,\s*label:'([^']+)'", m.group(1))
    if not cats:
        bad("SCOPE_CATS 里一个分类也没解析出来（写法变了？）——这条核对等于没跑")
        return
    labels = [lb for _, lb in cats]
    n = len(cats)

    rdm = read("README.md")
    dsg = read("DESIGN.md")

    # README：一行流水账里的「**N 个分类**」
    mr = re.search(r"\*\*(\d+)\s*个分类\*\*", rdm)
    if not mr:
        bad("README.md 里找不到「N 个分类」这一处（分类表可能被改写时删掉了）")
    elif int(mr.group(1)) != n:
        bad("README.md 写「%s 个分类」，代码里是 %d 个" % (mr.group(1), n))

    # README：流水账里逐个列出的分类名 + 成员数
    for key, label in cats:
        if label not in rdm:
            bad("README.md 的分类清单里没有「%s」这一格（代码里是 %s 个分类）" % (label, n))

    # DESIGN.md §3.1d：一张「| 分类 | 成员数 | 收编了什么 |」的表。
    # 只认**这张表**——DESIGN.md 里还有别的带数字的表（来源分区表、色系表…），
    # 不圈定范围的话它们也会被当成「多出来的分类」。
    tab = {}
    in_tab = False
    for line in dsg.splitlines():
        if not line.startswith("|"):
            in_tab = False
            continue
        if "| 分类 |" in line and "成员数" in line:
            in_tab = True
            continue
        if in_tab:
            mm = re.match(r"^\|\s*([^|\n]+?)\s*\|\s*(\d+)\s*\|", line)
            if mm:
                tab[mm.group(1)] = int(mm.group(2))
    missing = [lb for lb in labels if lb not in tab]
    if missing:
        bad("DESIGN.md §3.1d 的分类表里没有：%s（代码里共 %d 个分类）"
            % ("、".join(missing[:4]), n))
    extra = [a for a in tab if a not in labels and a not in ("分类", "---")]
    if extra:
        bad("DESIGN.md §3.1d 的分类表里有代码里没有的分类：%s" % "、".join(extra[:4]))


# ---------------------------------------------------------------- 投稿规范条数
# 「投稿配色规范 10 条」这句话在四处出现（docs/rules.md 的标题、README 两处、DESIGN.md 的信息架构段）。
# 规则是**编号列表**——加一条规则那四处都得改，漏改的后果很隐蔽：读者按「10 条」去数，页面底部却是 11 条。
RULES_DOC_PLACES = [
    ("docs/rules.md", r"（(\d+) 条硬规则）"),
    ("README.md", r"投稿配色规范 (\d+) 条全文"),
    ("README.md", r"\| 投稿配色规范 (\d+) 条与依据 \|"),
    ("DESIGN.md", r"投稿规范 (\d+) 条钉结果区后"),
]


def check_rules_count():
    """投稿规范的实际条数要与各处写的「N 条」一致。"""
    rules = read("docs/rules.md")
    n = len(re.findall(r"^\d+\.\s+\*\*", rules, re.M))
    if n == 0:
        bad("docs/rules.md 里一条编号规则都没解析到——这条核对等于没跑")
        return
    for rel, pat in RULES_DOC_PLACES:
        text = read(rel)
        m = re.search(pat, text)
        if not m:
            bad("%s 里找不到「投稿规范 N 条」那一处（可能改写时把数字删了）" % rel)
        elif int(m.group(1)) != n:
            bad("%s 写 %s 条投稿规范，docs/rules.md 实有 %d 条" % (rel, m.group(1), n))


# ---------------------------------------------------------------- 基础色带条数
# DESIGN.md §3.1c 写着「`COLOR_BASE` 38 个 CSS 标准色名提最前」——名单在 07-collections.js 里，
# 条数一改文档里的 38 就过期；过期不影响功能（色带照常按名单排），所以在这里实算。
def _js_array_count(rel, name):
    """数一个 JS 顶层数组字面量里的元素个数；取不到返回 None。"""
    text = read(rel)
    i = text.find("const %s = [" % name)
    if i < 0:
        return None
    j = text.find("[", i)
    depth = 0
    quote = None
    for k in range(j, len(text)):
        c = text[k]
        if quote:
            if c == "\\":
                continue
            if c == quote:
                quote = None
            continue
        if c in "\"'`":
            quote = c
            continue
        if c == "[":
            depth += 1
        elif c == "]":
            depth -= 1
            if depth == 0:
                return len(re.findall(r"'[^']*'", text[j + 1:k]))
    return None


def check_color_base_count():
    """DESIGN.md 写的 COLOR_BASE 条数要与 07-collections.js 的名单一致。"""
    n = _js_array_count("assets/js/07-collections.js", "COLOR_BASE")
    if n is None:
        bad("assets/js/07-collections.js 里取不到 COLOR_BASE 名单——这条核对没在看它")
        return
    dsg = read("DESIGN.md")
    m = re.search(r"`COLOR_BASE` (\d+) 个", dsg)
    if not m:
        bad("DESIGN.md 里找不到「COLOR_BASE N 个」那一处")
    elif int(m.group(1)) != n:
        bad("DESIGN.md 写 COLOR_BASE %s 个，07-collections.js 的名单实有 %d 个"
            % (m.group(1), n))


def check_data_newline():
    """data.js 的行尾必须仍是 CRLF（仓库里唯一一个 CRLF 文件）。

    为什么单列一条：.gitattributes 给 data.js 标了 `-text`——git 不对它做任何
    行尾规范化，所以**行尾是文件自己的属性**，一次普通编辑（编辑器、脚本、
    手工的 str.replace + write_text）就能把它整体翻成 LF。
    翻了之后的代价不是「多了几个字符」，而是整个文件变成一次改动：
    git diff 显示一万多行全变，真正的内容改动（改了几个色）被淹没在里面——
    data_format.py 写 data.js 时逐条目一行守的就是同一个噪声问题。

    判定：文件里必须**只有 CRLF**（不能有裸 LF），且 CRLF 行数与总行数一致。
    """
    p = ROOT / "data.js"
    if not p.exists():
        bad("data.js 不在了——这一条没法核对")
        return
    raw = p.read_bytes()
    if not raw:
        bad("data.js 是空文件")
        return
    crlf = raw.count(b"\r\n")
    bare_lf = raw.count(b"\n") - crlf
    if bare_lf:
        bad(f"data.js 里有 {bare_lf} 个裸 LF（行尾被翻成 LF 了）——"
            f"它必须是 CRLF（.gitattributes 里 data.js 是 -text，git 不做规范化，"
            f"行尾被改就会让整个文件显示成一次改动）。"
            f"修法：把 LF 换成 CRLF 再提交。")
    else:
        print(f"✓ data.js 行尾仍是 CRLF（{crlf} 行）")


def check_doc_counts():
    """文档里那些**手写**的数字：页面结构示意、CI 流水线规模、用途分类份数。

    check_counts 核的是「数据表」里那几个数（README 的分区表、DESIGN.md §三区分解），
    这一条核的是**不在表里**、散在正文与示意图里的字面量：
      · README 的页面结构示意「[多色组合 N] [色阶 N]」——与同文件上方的表必须同数，
        否则文档自相矛盾；
      · README 的「static（N 项静态核对）/ e2e（N 个端到端测试）」——与 ci.yml 实测步数一致；
      · DESIGN.md 的「SCOPE_CATS（N 个分类）」——与代码里的分类数一致。
    这三处没人核就会库一变 / CI 一改就悄悄过期。
    """
    c = counts_from_data()
    if not c:
        return
    rdm = read("README.md")
    dsg = read("DESIGN.md")
    if not rdm or not dsg:
        return

    # ① README 的页面结构示意
    m = re.search(r"\[多色组合\s*(\d+)\]\s*\[色阶\s*(\d+)\]\s*\[单色\s*(\d+)\]", rdm)
    if not m:
        bad("README.md 的页面结构示意图里找不到「[多色组合 N] [色阶 N] [单色 N]」这一行")
    else:
        for got, want, label in ((m.group(1), c["palettes"], "多色组合"),
                                 (m.group(2), c["ramps"], "色阶"),
                                 (m.group(3), c["solids"], "单色")):
            if int(got) != want:
                bad("README.md 的页面结构示意图里「%s」写 %s，实测 %d" % (label, got, want))

    # ② CI 流水线规模（数 ci.yml 里两个 job 的步骤数，减去装依赖那一步）
    ci = read(".github/workflows/ci.yml")
    if ci:
        # 口径与「README 写的 CI 步数」那一条**共用**（_ci_check_steps）：
        # 两个口径各数各的，README 那个数就永远对不上。
        step_counts = _ci_check_steps(ci)
        for job, label in (("static", "static"), ("e2e", "e2e")):
            n = step_counts.get(job)
            if n is None:
                bad("ci.yml 里找不到 %s job（步骤数核对没在看它）" % job)
                continue
            # 「项」与「步」两种量词都认（文档里两种都出现过）
            pat = (r"`%s`（(\d+)\s*[项步]静态核对" % label) if job == "static" \
                else (r"`%s`（(\d+)\s*[项步]端到端测试" % label)
            mm = re.search(pat, rdm)
            if not mm:
                bad("README.md 里找不到「%s（…项/步…）」这一处（CI 规模核对没在看它）" % label)
            elif int(mm.group(1)) != n:
                bad("README.md 写 %s job %s 步，实测 ci.yml 里 %d 步"
                    % (label, mm.group(1), n))

    # ③ DESIGN.md 的「SCOPE_CATS（N 个分类）」
    js = read("assets/js/06-palettes.js")
    mm2 = re.search(r"const\s+SCOPE_CATS\s*=\s*\[(.*?)\n\];", js or "", re.S)
    if mm2:
        ncat = len(re.findall(r"key:'[^']+'\s*,\s*label:'[^']+'", mm2.group(1)))
        m3 = re.search(r"SCOPE_CATS`?（(\d+)\s*个分类）", dsg)
        if not m3:
            bad("DESIGN.md 里找不到「SCOPE_CATS（N 个分类）」这一处")
        elif int(m3.group(1)) != ncat:
            bad("DESIGN.md 写 SCOPE_CATS %s 个分类，代码里是 %d 个" % (m3.group(1), ncat))

    # ④ 「N 张色板里只有 M 张被方案引用过」——两个数都要对
    for rel in ("assets/js/06-palettes.js",):
        txt = read(rel)
        if not txt:
            continue
        # 在**去掉所有空白**的文本上找：注释一旦被折行（「被方案」与「引用过」
        # 分到两行），按原样的正则就找不到这句话了——而折行与这条数字的对错
        # 毫无关系。实测真发生过：注释重排一次，核对立刻误报。
        flat = re.sub(r"\s+", "", txt)
        m4 = re.search(r"(\d+)张色板里只有(\d+)张被方案引用过", flat)
        if not m4:
            bad("%s 里找不到「N 张色板里只有 M 张被方案引用过」这一处" % rel)
            continue
        if int(m4.group(1)) != c["palettes"]:
            bad("%s：色板总数写 %s，实测 %d" % (rel, m4.group(1), c["palettes"]))
        if int(m4.group(2)) != c["scene_pals"]:
            bad("%s：被场景引用过的色板数写 %s，实测 %d" % (rel, m4.group(2), c["scene_pals"]))

    # ⑤ 「N 张卡片只占一个 Tab 停靠点」这一句也由 check_inline_counts 盯着
    #    （走 COUNT_PHRASES 那条统一机制，见上），此处不重复实现。


def check_doc_narrative():
    """文档里不许写版本叙事——文档描述**当前**这一版，不复述改写史。

    注释那份规矩由 check_comments.py 守着，文档这份没人守：
    文档里一旦写起改写史就会越攒越多，读的人要自己判断哪句还作数。
    """
    # 版本叙事的措辞：版本号 + 「起 / 之后 / 之前 / ：」
    ver = re.compile(r"\bv\d+\.\d+(?:\.\d+)?\s*(?:起|之后|之前|以后|：|:|版)")
    # 改写史措辞：保守取词，宁可漏报不可误报。
    past = ("原先", "此前", "曾经", "早先", "旧实现", "老坑", "已删", "旧版", "已撤下")
    docs = ["README.md", "DESIGN.md", "CONTRIBUTING.md"]
    docs += sorted("docs/" + p.name for p in (ROOT / "docs").glob("*.md"))
    for rel in docs:
        p = ROOT / rel
        if not p.exists():
            continue
        for i, ln in enumerate(p.read_text(encoding="utf-8").split("\n"), 1):
            m = ver.search(ln)
            if m:
                bad("%s:%d 文档里写着版本叙事（%s）——文档只描述当前这一版"
                    % (rel, i, m.group(0).strip()))
            for w in past:
                if w in ln:
                    bad("%s:%d 文档里写着改写史（%s）——文档只描述当前这一版"
                        % (rel, i, w))


def _e2e_entry_exit(path):
    """这个端到端脚本的**入口函数**里，「失败清单非空 → 非零退出」这条路径在不在。

    用 AST 而不是「扫源码找 `if fails:`」：扫源码会被**诱饵**满足——文件里任何
    地方放一段 `if fails: sys.exit(1)`（哪怕在从不调用的函数里），判据就绿了，
    而真正的失败路径照样以 0 退出（CI 上这份测试永远绿）。

    还要看 `return 1` 有没有真的变成退出码：`if __name__ == "__main__": main()`
    把 main() 的返回值丢掉了 → 断言失败仍然以 0 退出（扫源码看不出来这一种）。
    """
    import ast
    src = path.read_text(encoding="utf-8")
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return False
    funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    entry_name, exit_propagates = None, False
    for n in tree.body:
        if not isinstance(n, ast.If):
            continue
        seg = ast.get_source_segment(src, n.test) or ""
        if "__name__" not in seg:
            continue
        for sub in ast.walk(n):
            if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name):
                entry_name = sub.func.id
            if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute) \
                    and sub.func.attr == "exit":
                exit_propagates = True
    if entry_name is None:
        entry_name = "main" if "main" in funcs else None
    fn = funcs.get(entry_name)
    if fn is None:
        return False
    for stmt in fn.body:
        if not isinstance(stmt, ast.If):
            continue
        test = stmt.test
        names = []
        if isinstance(test, ast.Name):
            names = [test.id]
        elif isinstance(test, ast.Compare) and isinstance(test.left, ast.Name):
            names = [test.left.id]
        if not any(x in ("fails", "failed", "problems") for x in names):
            continue
        has_exit, has_return1 = False, False
        for sub in ast.walk(stmt):
            if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute) \
                    and sub.func.attr == "exit" and sub.args \
                    and isinstance(sub.args[0], ast.Constant) \
                    and sub.args[0].value == 1:
                has_exit = True
            if isinstance(sub, ast.Return) and sub.value is not None \
                    and isinstance(sub.value, ast.Constant) and sub.value.value == 1:
                has_return1 = True
        if has_exit or (has_return1 and exit_propagates):
            return True
    return False


def check_e2e_exit_codes():
    """端到端脚本：断言失败必须以**非零退出码**收场。

    断言助手（assert_util）只负责把失败收进清单，**退出码由各脚本自己决定**——
    少一句 sys.exit(1)，那一整份测试在 CI 上就永远绿：断言照样在跑、
    报告照样在打印，只是没人看退出码（§7.0 第 1 条）。
    端到端脚本没有逐个的变异自测（check_guards_selftest.py 只覆盖静态那批），
    这条静态核对先兜住最要命的一环：失败 → 退出码这条线断没断。
    """
    n_before = len(problems)
    scripts = sorted((ROOT / "tools").glob("smoke_test*.py"))
    scripts += [ROOT / "tools" / "audit_names.py", ROOT / "tools" / "audit_responsive.py"]
    for p in scripts:
        if not p.exists():
            bad(f"{p.name} 不存在——端到端脚本清单与磁盘对不上")
            continue
        if not _e2e_entry_exit(p):
            bad(f"{p.name}：入口函数里找不到「失败清单非空 → 非零退出」的路径——"
                f"断言失败时它会以 0 退出，CI 上这份测试永远绿")
    if len(problems) == n_before:
        print(f"✓ {len(scripts)} 个端到端脚本都把断言失败接到非零退出码上")


def check_cmap_stop_count():
    """文档与 CI 注释里写的「N 条色阶的 M 个色标」要与 data.js 实测一致。

    这两个数各写在一处，谁都没核过——ci.yml 里那句「2013 个采样色值」就是这么
    错的（实测 2057）。CI 注释里的数字最容易漂：它既不在源文件里，也没有
    「源文件里的条数」那种天然对照。
    """
    n_before = len(problems)
    c = counts_from_data()
    if not c:
        bad("data.js 实测失败——「色阶色标数」这条核对没在看它")
        return
    want_ramps, want_stops = c["cmaps"], c["cmap_stops"]
    # 每条正则标出它指的是哪个数：「both」= 条数 + 色标数，「stops」= 只有色标数。
    pats = [
        ("docs/tooling.md", r"(\d+) 条色阶的 (\d+) 个色标", "both"),
        (".github/workflows/ci.yml", r"色阶的 \*\*(\d+)\*\* 个采样色值", "stops"),
        (".github/workflows/ci.yml", r"(\d+) 个采样色值", "stops"),
    ]
    hits = 0
    for rel, pat, kind in pats:
        text = read(rel)
        for m in re.finditer(pat, text):
            hits += 1
            got = [int(x) for x in m.groups()]
            if kind == "both":
                if got[0] != want_ramps:
                    bad("%s 里写「%d 条色阶」，实测 %d 条" % (rel, got[0], want_ramps))
                if got[1] != want_stops:
                    bad("%s 里写「%d 个色标」，实测 %d 个" % (rel, got[1], want_stops))
            elif got[0] != want_stops:
                bad("%s 里写「%d 个采样色值」，实测 %d 个色标" % (rel, got[0], want_stops))
    if not hits:
        bad("文档与 CI 注释里一处「色阶色标数」都没找到——这条核对没在看它")
    elif len(problems) == n_before:
        print("✓ 文档与 CI 注释里的色阶条数 / 色标总数与实测一致（%d 条 / %d 个色标）"
              % (want_ramps, want_stops))


# ---------------------------------------------------------------- 格式数 / 来源库数
# 「29 种格式」「十个来源库」是**用户可见的能力描述**，写死在好几处文档里；
# 表（CODE_FORMATS / 来源清单）一改它们就过期——文档说支持 29 种、实际只有 28 种。
CN_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
          "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def _cn_int(txt):
    """「十」「9」「十二」都读成整数；读不出来返回 -1。"""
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


def check_format_and_source_counts():
    """文档里写的「N 种格式」「N 个来源库」要与两张表对得上。"""
    n_before = len(problems)
    # ① 代码导出格式数：assets/js/04-codegen.js 的 CODE_FORMATS
    n_fmt = None
    js = read("assets/js/04-codegen.js")
    if js:
        i = js.find("const CODE_FORMATS = [")
        j = js.find("\n];", i)
        if i >= 0 and j > i:
            n_fmt = len(re.findall(r"\{ id:'", js[i:j]))
    if not n_fmt:
        bad("assets/js/04-codegen.js 里取不到 CODE_FORMATS 的格式数——这条核对没在看它")
    else:
        for rel in ("README.md", "DESIGN.md", "docs/features.md", "docs/tooling.md"):
            text = read(rel)
            for got in re.findall(r"([0-9一二三四五六七八九十]+)\s*种格式", text):
                g = _cn_int(got)
                if g != n_fmt:
                    bad("%s 里写「%s 种格式」，代码里是 %d 种" % (rel, got, n_fmt))
            for got in re.findall(r"([0-9一二三四五六七八九十]+)\s*格式", text):
                g = _cn_int(got)
                if g != n_fmt and g >= 0:
                    bad("%s 里写「%s 格式」，代码里是 %d 种" % (rel, got, n_fmt))
    # ② 来源库数：docs/data-sources.md 的「来源清单」表有几行
    n_src = None
    dsd = read("docs/data-sources.md")
    if dsd:
        sec = dsd.split("## 来源清单与逐库核对方式", 1)[-1].split("\n## ", 1)[0]
        rows = [ln for ln in sec.splitlines()
                if ln.startswith("|") and "---" not in ln and "来源 |" not in ln]
        n_src = len(rows)
    if not n_src:
        bad("docs/data-sources.md 里取不到来源库的条数——这条核对没在看它")
    else:
        for rel in ("README.md", "docs/data-sources.md"):
            text = read(rel)
            for got in re.findall(r"([0-9一二三四五六七八九十]+)\s*个来源库", text):
                g = _cn_int(got)
                if g != n_src:
                    bad("%s 里写「%s 个来源库」，表里实有 %d 个" % (rel, got, n_src))


def main():
    global WORKFLOW_PATH
    if "--workflow" in sys.argv:
        i = sys.argv.index("--workflow")
        if i + 1 < len(sys.argv):
            WORKFLOW_PATH = sys.argv[i + 1]
    check_version()
    check_version_place_count()
    check_cmap_stop_count()
    check_format_and_source_counts()
    check_counts()
    check_facet_labels()
    check_sort_titles()
    check_inline_counts()
    check_ci_wiring()
    check_tool_libs_are_imported()
    check_e2e_exit_codes()
    check_offline()
    check_scope_cats()
    check_doc_counts()
    check_rules_count()
    check_color_base_count()
    check_doc_narrative()
    check_doc_links()
    check_data_newline()
    if problems:
        print(f"\n发现 {len(problems)} 个问题：")
        for p in problems:
            print("  ✗", p)
        return 1
    # 收尾清单：把**实际跑过的**每一项都列出来。
    # 不写「N 者一致」这种数——加一条核对就得改这个数，忘了改就与实情不符
    # （文档里的数是活的这条规矩，对脚本自己的收尾输出同样适用）。
    print("\n全部通过：版本号（处数与文档一致） / 文档链接 / 文档计数 / 面板按钮文字 / "
          "排序档说明 / 注释计数 / CI 接线 / 工具分类 / 端到端退出码 / 离线资源清单 / "
          "用途分类 / 投稿规范条数 / 基础色带条数 / 手写数字 / 文档叙事 / data.js 行尾 —— 各项一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
