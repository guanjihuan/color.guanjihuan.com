#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""来源分区注册表核对：DATA.pals 的每个分区都必须在站点的前端表里登记齐。

为什么要有这条：
新增一个来源库色板（例如「MATLAB 默认色」）要同时登记在**六处**前端表里——
显示名 PAL_SEC_LABEL、搜索别名 SEC_SEARCH_ALIAS、悬停说明 SEC_SEARCH_TITLE、
粗组 SOURCE_GROUPS（来源下拉那一根轴）、分区顺序 PAL_SEC_ORDER、风格 STYLE_OF_GROUP。
漏登记**不会报错**：显示名回落成 key、搜索搜不到、风格回落 academic、
顺序排到末尾——页面照常渲染，只有浏览器控制台留一行 warn。
CI 里没人看控制台，于是「新增一个来源库」这件事就只剩人记性在守，
这正是本仓库反复强调的「没人看守 = 迟早掉分」。

怎么查：
用 Node 载入站点**真实**的脚本（data.js + 01-color-science.js + 02-store.js +
06-palettes.js），把 DATA.pals 的分区名与那几张表逐一对照，
并把站点自检打出的 console.warn 全部收上来。少登记一处 / 冒出一条 warn = 不通过。

用法：
    python3 tools/check_registry.py            # 核对
    python3 tools/check_registry.py --strict   # 缺 node 也算不通过（CI 用）
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Windows 控制台默认 GBK，✗ / ✓ / 中文输出会崩
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

# 站点脚本在 Node 里跑需要这几样全局物（浏览器里是现成的）：
#   document.createElement('canvas').getContext() —— 颜色解析用的画布
#   document.querySelector / querySelectorAll、window / localStorage —— 事件绑定与收藏存储
NODE_SNIPPET = r"""
const fs = require('fs');
const vm = require('vm');
const path = require('path');
const root = process.argv[2];
const noop = () => {};
/* 假 DOM：够 04/05 在 load 时跑完（它们只做事件绑定与建下拉） */
const fakeEl = () => ({
  getContext: () => ({}),
  addEventListener: noop, appendChild: noop, removeChild: noop,
  setAttribute: noop, removeAttribute: noop, remove: noop,
  classList: { add: noop, remove: noop, toggle: noop, contains: () => false },
  style: {}, value: '', innerHTML: '', textContent: '', children: [],
  querySelectorAll: () => [], querySelector: () => null, closest: () => null,
});
global.document = {
  createElement: () => fakeEl(),
  createElementNS: () => fakeEl(),
  querySelector: () => fakeEl(),
  querySelectorAll: () => [],
  addEventListener: noop,
  createTextNode: () => ({}),
  body: fakeEl(),
  documentElement: fakeEl(),
};
global.window = global;
global.localStorage = { getItem: () => null, setItem: noop, removeItem: noop };
const warns = [];
const origWarn = console.warn;
console.warn = (...a) => { warns.push(a.map(x => String(x)).join(' ')); };
/* 05-preview.js 也要加载：色觉审计 cvdAudit() 住在那里，
   「带色盲安全 ✓ 徽标的有多少张」这个数就是它算出来的。
   （它 load 时只做事件绑定，bindOn 在假 DOM 下不报错。） */
const files = ['data.js', 'assets/js/01-color-science.js', 'assets/js/02-store.js',
               'assets/js/04-codegen.js', 'assets/js/05-preview.js', 'assets/js/06-palettes.js'];
for (const f of files) {
  const p = path.join(root, f);
  vm.runInThisContext(fs.readFileSync(p, 'utf8'), { filename: f });
}
console.warn = origWarn;
const groups = Object.keys(DATA.pals || {});
const inTable = (tbl, g) => Object.prototype.hasOwnProperty.call(tbl, g);
const out = {
  groups: groups.map(g => ({
    g: g,
    /* 显示名表是**可选**的：ColorBrewer / Paul Tol / seaborn 三个分区刻意不配
       （色板名前缀就是工具名，配了反而对不上卡片），secLabel() 回落原 key。
       所以这里查的是「有效显示名非空」，不是「表里有这一行」。 */
    label: !!secLabel(g),
    alias: inTable(SEC_SEARCH_ALIAS, g),
    title: inTable(SEC_SEARCH_TITLE, g),
    coarse: !!SOURCE_GROUP_OF[g],
    order: PAL_SEC_ORDER.indexOf(g) >= 0,
    style: !!STYLE_OF_GROUP[g],
  })),
  warns: warns,
  /* 分区里的色板有没有落进某个「用途」分类（分类轴是唯一能整批筛掉色板的轴）。
     只看在用分类（SCOPE_CATS）：退役分类与两个 legacy 折算项是并集，
     拿它们兜底会让这条核对恒真——真漏了也报不出来。 */
  uncategorized: (() => {
    const miss = [];
    const active = SCOPE_CATS.map(c => CAT_MEMBERS[c.key] || new Set());
    for (const [g, items] of Object.entries(DATA.pals || {})) {
      for (const name of Object.keys(items)) {
        let ok = false;
        for (const c of active) if (c.has(name)) { ok = true; break; }
        if (!ok) miss.push(g + ' / ' + name);
      }
    }
    return miss;
  })(),
  /* 风格分档的**实测条数**：站点自己的 PAL_INDEX（buildPaletteIndex() 建出来的）
     按 style 字段一数就出来——这是「学术 / 国风 / 现代」各多少张的真值。
     文档里写着同一个数（DESIGN / README 各有几处），
     两边必须一致：色板库一改（新增一个来源库、挪走几张），风格分档跟着变，
     文档里的数字不会自己报错——读者只会照着过期数字找东西。 */
  styleCounts: (() => {
    const c = {};
    for (const p of PAL_INDEX) c[p.style] = (c[p.style] || 0) + 1;
    return c;
  })(),
  /* 带「色盲安全 ✓」徽标的色板数：徽标是按 cvdAudit() 判的——
     两两任意两色（顺序盘按非相邻档位），三种色盲下都 ≥ ΔE 5 才算通过。
     README 与 DESIGN 都写着这个数，
     徽标规则一改（阈值 / 判据 / 顺序盘名单）它就跟着变，文档里的数不会自己报错。 */
  cvdBadgeCount: (() => {
    let n = 0;
    const seen = new Set();
    for (const [p] of palPool()) {
      if (seen.has(p.name)) continue;
      seen.add(p.name);
      if (cvdAudit(p.colors, isSeqPalette(p.name)).pass) n++;
    }
    return n;
  })(),
  /* 色调分档的**实测条数**：站点自己的 toneOf()（01-color-science.js）
     按整组色判一档，判不出来的算「无档」。
     这组数写在源码注释里（01-color-science.js 的 TONE_T 段）与 DESIGN.md 里，
     两处都写着一份 —— 库一变（新增来源库）或判据一调（阈值）它就跟着变，
     写死的地方不会自己报错（写死的旧数就是这样悄悄过期的）。 */
  toneCounts: (() => {
    const c = {};
    for (const p of PAL_INDEX) {
      const t = toneOf(p.colors) || 'none';
      c[t] = (c[t] || 0) + 1;
    }
    return c;
  })(),
  /* 用途分类之间的**重叠数**：一张色板可以同时属于多个分类，
     README 与 DESIGN.md 都写着「N 张色板同时属于两类及以上」。
     这个数分类成员一变它就跟着变——分类轴是唯一能整批筛掉色板的轴，
     成员表一改，这个数就没人核了。真值取站点自己的成员表。
     ⚠ 口径必须只数**在用分类**（SCOPE_CATS）：CAT_MEMBERS 里还有退役分类与
     两个 legacy 折算项（并集几乎覆盖全库），算进来会把数撑到 264——
     口径错了会把对的 23 报成错的。 */
  catOverlap: (() => {
    const h = {};
    for (const c of SCOPE_CATS)
      for (const n of (CAT_MEMBERS[c.key] || [])) h[n] = (h[n] || 0) + 1;
    let ge2 = 0;
    for (const n of Object.keys(h)) if (h[n] >= 2) ge2++;
    return ge2;
  })(),
  /* 每个用途分类各有多少张色板（源码注释里写着那几个数） */
  catCounts: (() => {
    const o = {};
    for (const k of Object.keys(CAT_MEMBERS)) o[k] = CAT_MEMBERS[k].size;
    return o;
  })(),
  /* 在用分类的 key → 显示名。README 的分类清单按显示名写着成员数，
     核对时要拿名字找回 key（成员数是运行时算的，写死必漂）。 */
  catLabels: (() => {
    const o = {};
    for (const c of SCOPE_CATS) o[c.key] = c.label;
    return o;
  })(),
  /* 在用分类的成员表并集大小（应等于色板总数——漏一张就是静默的功能缺失） */
  catUnion: (() => {
    const s = new Set();
    for (const c of SCOPE_CATS)
      for (const n of (CAT_MEMBERS[c.key] || [])) s.add(n);
    return s.size;
  })(),
  /* 色板总数（PAL_INDEX 的长度）——与上面的并集比大小 */
  paletteCount: PAL_INDEX.length,
};
process.stdout.write(JSON.stringify(out));
"""


def collect(strict: bool = False):
    """用 Node 取站点真实的注册表状态；取不到返回 None（strict 下视为不通过）。"""
    tmp_js = ROOT / ".tmp_registry_check.js"
    try:
        tmp_js.write_text(NODE_SNIPPET, encoding="utf-8")
        res = subprocess.run(
            ["node", str(tmp_js), str(ROOT)],
            capture_output=True, text=True, encoding="utf-8", cwd=str(ROOT))
        if res.returncode != 0:
            print("（Node 取站点注册表失败）\n" + (res.stderr or "")[:600])
            return "STRICT_FAIL" if strict else None
        return json.loads(res.stdout)
    except FileNotFoundError:
        print("（未找到 node，跳过注册表核对）")
        return "STRICT_FAIL" if strict else None
    except json.JSONDecodeError as e:
        print(f"（Node 输出不是合法 JSON：{e}）")
        return "STRICT_FAIL" if strict else None
    finally:
        if tmp_js.exists():
            tmp_js.unlink()


TABLE_LABEL = {
    "label": "显示名表 PAL_SEC_LABEL",
    "alias": "搜索别名表 SEC_SEARCH_ALIAS",
    "title": "悬停说明表 SEC_SEARCH_TITLE",
    "coarse": "粗组表 SOURCE_GROUPS（来源下拉那一根轴）",
    "order": "分区顺序表 PAL_SEC_ORDER",
    "style": "风格表 STYLE_OF_GROUP",
}

# 文档里「学术 N / 国风 N / 现代 N」这一句的写法（两份文档各有一处或几处）。
# 逐处核对：同一份文档里出现两次、其中一处没跟上库的变化，也是错。
STYLE_DOC_RE = re.compile(r"学术\s*(\d+)\s*/\s*国风\s*(\d+)\s*/\s*现代\s*(\d+)")
STYLE_DOCS = ("DESIGN.md", "README.md")


def check_style_counts(counts):
    """文档里的风格分档数字必须与站点实测一致。

    为什么单要一条：风格分档（学术 / 国风 / 现代各多少张）来自
    「来源分区 → 风格」这张表，写在 DESIGN / README 两处。色板库一改——
    新增一个来源库、把几张挪进新分类——这三个数跟着变，
    而**文档里的数字不会自己报错**：读者照着过期数字找东西，
    作者也看不出自己写的已经不对了。

    口径：数字取自站点自己的 PAL_INDEX（Node 里跑真的 buildPaletteIndex()），
    不是这里另算一遍——另算就是「两份实现一起漂」。
    """
    problems = []
    if not counts:
        return ["取不到站点实测的风格分档（PAL_INDEX 为空）——文档数字无从核对"]
    want = (counts.get("academic", 0), counts.get("guofeng", 0), counts.get("modern", 0))
    for doc in STYLE_DOCS:
        path = ROOT / doc
        if not path.exists():
            problems.append(f"缺少 {doc}——风格分档的数字无处可核")
            continue
        text = path.read_text(encoding="utf-8")
        hits = STYLE_DOC_RE.findall(text)
        if not hits:
            # 扫到 0 个即判失败：一个扫不到东西的检查等于没有检查
            problems.append(f"{doc}：找不到「学术 N / 国风 N / 现代 N」这一处"
                             "（措辞可能改了）——风格分档的数字无人核对")
            continue
        for got in hits:
            if tuple(int(x) for x in got) != want:
                problems.append(
                    f"{doc}：写的是 学术 {got[0]} / 国风 {got[1]} / 现代 {got[2]}，"
                    f"实测是 学术 {want[0]} / 国风 {want[1]} / 现代 {want[2]}")
    return problems


def main():
    ap = argparse.ArgumentParser(description="来源分区注册表核对")
    ap.add_argument("--strict", action="store_true",
                    help="取不到站点实现（缺 node）也算不通过（CI 用）")
    args = ap.parse_args()

    res = collect(strict=args.strict)
    if res == "STRICT_FAIL":
        print("✗ 取不到站点注册表（缺 node 或 node 跑挂）——--strict 下视为不通过")
        sys.exit(1)
    if res is None:
        print("（跳过：未取到站点实现）")
        return

    problems = []
    for row in res["groups"]:
        missing = [TABLE_LABEL[k] for k in TABLE_LABEL if not row[k]]
        if missing:
            problems.append(f"来源分区「{row['g']}」没登记在：{'、'.join(missing)}")

    for w in res.get("warns", []):
        # 站点自检打出来的告警：分区没归组 / 风格没登记 / 分类点名了不存在的色板 /
        # 色板没归入任何分类 / 色板重名——任何一条都不该在正常运行时出现
        problems.append(f"站点自检告警：{w}")

    for name in res.get("uncategorized", []):
        problems.append(f"色板没归入任何「用途」分类：{name}")

    problems.extend(check_style_counts(res.get("styleCounts") or {}))

    # 带「色盲安全 ✓」徽标的色板数（README 写着一处）
    badge = res.get("cvdBadgeCount")
    if badge is None:
        problems.append("取不到「色盲安全 ✓」徽标的条数——这一项没执行")
    else:
        want = int(badge)
        # 只核 README：它写的是**当前**的值。
        for doc in ("README.md",):
            path = ROOT / doc
            if not path.exists():
                problems.append(f"缺少 {doc}——徽标条数无处可核")
                continue
            text = path.read_text(encoding="utf-8")
            hits = re.findall(r"(\d+)\s*组[^\n]{0,12}带「色盲安全 ✓」徽标", text)
            if not hits:
                problems.append(f"{doc}：找不到「N 组…带「色盲安全 ✓」徽标」这一处"
                                 "（徽标条数无人核对）")
                continue
            for got in hits:
                if int(got) != want:
                    problems.append(f"{doc}：写的是 {got} 组带「色盲安全 ✓」徽标，"
                                    f"实测 {want} 组")

    # 用途分类之间的重叠数——README 与 DESIGN.md 各写一处
    # （「N 张色板同时属于两类及以上」）：分类成员一改它就跟着变，必须有人核。
    overlap = res.get("catOverlap")
    union = res.get("catUnion")
    if overlap is None:
        problems.append("取不到用途分类的重叠数——这一项没执行")
    else:
        want = int(overlap)
        for doc in ("README.md", "DESIGN.md"):
            path = ROOT / doc
            if not path.exists():
                problems.append(f"缺少 {doc}——分类重叠数无处可核")
                continue
            text = path.read_text(encoding="utf-8")
            # 两种写法都要认：「N 张色板同时属于两类及以上」与「N 张同时属于两类及以上」
            hits = re.findall(r"(\d+)\s*张(?:色板)?同时属于两(?:个)?类及以上", text)
            if not hits:
                problems.append(f"{doc}：找不到「N 张…同时属于两类及以上」这一处"
                                 "（分类重叠数无人核对）")
                continue
            for got in hits:
                if int(got) != want:
                    problems.append(f"{doc}：写的是 {got} 张色板同时属于两类及以上，"
                                    f"实测 {want} 张")
        if union is not None and int(union) != int(res.get("paletteCount") or union):
            problems.append(f"分类成员表的并集是 {union} 张，与色板总数对不上"
                            "——分类轴漏了色板（用户再也筛不出它）")
        # 同一句话的后半截：「其余 N 张单属一类」——N = 色板总数 − 重叠数。
        # 前半截（13 张同时属于两类及以上）有人核，后半截没人核，
        # 而两个数必须自洽（13 + 259 = 272）。
        total = int(res.get("paletteCount") or 0)
        if total:
            for doc in ("README.md", "DESIGN.md"):
                path = ROOT / doc
                if not path.exists():
                    continue
                text = path.read_text(encoding="utf-8")
                for got in re.findall(r"其余\s*(\d+)\s*张单属一类", text):
                    want_single = total - want
                    if int(got) != want_single:
                        problems.append(
                            f"{doc}：写的是「其余 {got} 张单属一类」，"
                            f"实测 {want_single} 张（{total} 张 − 重叠 {want} 张）")

    # 色调分档的条数——源码注释（01-color-science.js）与 DESIGN.md 各写一份，
    # 两处都得跟实测一致：库一变，读者就会把旧数当成现状。
    tone = res.get("toneCounts") or {}
    if not tone:
        problems.append("取不到色调分档的条数——这一项没执行")
    else:
        want = {
            "light": tone.get("light", 0),     # 浅
            "deep": tone.get("deep", 0),       # 深
            "vivid": tone.get("vivid", 0),     # 鲜艳
            "soft": tone.get("soft", 0),       # 柔和
            "none": tone.get("none", 0),       # 无档（适中色板不归任何一档）
        }
        # ① 源码注释：一句里五个数，顺序固定「浅 / 深 / 鲜艳 / 柔和 / 无档」
        src = ROOT / "assets" / "js" / "01-color-science.js"
        if not src.exists():
            problems.append("缺少 assets/js/01-color-science.js——色调分档无处可核")
        else:
            text = src.read_text(encoding="utf-8")
            m = re.search(
                r"[^\n]{0,12}分布[^：:]{0,16}：浅\s*(\d+)\s*/\s*深\s*(\d+)\s*/\s*鲜艳\s*(\d+)\s*/\s*"
                r"柔和\s*(\d+)\s*/\s*\*\*无档\s*(\d+)\*\*", text)
            if m:
                for got, key, label in zip(m.groups(),
                                           ("light", "deep", "vivid", "soft", "none"),
                                           ("浅", "深", "鲜艳", "柔和", "无档")):
                    if int(got) != want[key]:
                        problems.append(
                            f"01-color-science.js：色调「{label}」写的是 {got}，实测 {want[key]}")
            else:
                # 另一种写法也认：「四个色调徽标加起来 N，其余 M 组」——
                # 只带**合计**与**无档**两个数（逐档数字可以不写）。
                # 注释改写措辞不该让核对凭空报红，但也不能因此放过写错的数。
                m2 = re.search(r"四个色调徽标加起来\s*(\d+)\s*[，,、]\s*其余\s*(\d+)", text)
                if not m2:
                    problems.append("01-color-science.js：找不到「全站分布：浅 N / 深 N / 鲜艳 N "
                                    "/ 柔和 N / 无档 N」或「四个色调徽标加起来 N，其余 M 组」"
                                    "这一处（色调分档无人核对）")
                else:
                    s = want["light"] + want["deep"] + want["vivid"] + want["soft"]
                    if int(m2.group(1)) != s:
                        problems.append(
                            f"01-color-science.js：四个色调徽标加起来写的是 {m2.group(1)}，"
                            f"实测 {s}")
                    if int(m2.group(2)) != want["none"]:
                        problems.append(
                            f"01-color-science.js：无档写的是 {m2.group(2)}，实测 {want['none']}")
        # ② DESIGN.md：同五个数（顺序：浅 / 深 / 鲜艳 / 柔和 / 无档）
        dsg = ROOT / "DESIGN.md"
        if not dsg.exists():
            problems.append("缺少 DESIGN.md——色调分档无处可核")
        else:
            text = dsg.read_text(encoding="utf-8")
            m2 = re.search(
                r"分布为\s*浅\s*(\d+)\s*/\s*深\s*(\d+)\s*/\s*鲜艳\s*(\d+)\s*/\s*柔和\s*(\d+)"
                r"\s*/\s*无档\s*(\d+)", text)
            if not m2:
                problems.append("DESIGN.md：找不到「分布为 浅 N / 深 N / 鲜艳 N / 柔和 N / 无档 N」"
                                "这一处（色调分档无人核对）")
            else:
                for got, key, label in zip(m2.groups(),
                                           ("light", "deep", "vivid", "soft", "none"),
                                           ("浅", "深", "鲜艳", "柔和", "无档")):
                    if int(got) != want[key]:
                        problems.append(
                            f"DESIGN.md：色调「{label}」写的是 {got}，实测 {want[key]}")

    # 用途分类的条数——06-palettes.js 的注释里写着
    # 「现代流行色 N + 电影 N + 美术馆 N = N 张」：分类成员一改
    # （拆分 / 合并 / 增删来源库）它就悄悄过期，必须有人核。
    cat_counts = res.get("catCounts") or {}
    if not cat_counts:
        problems.append("取不到用途分类的条数——这一项没执行")
    else:
        src = ROOT / "assets" / "js" / "06-palettes.js"
        if not src.exists():
            problems.append("缺少 assets/js/06-palettes.js——分类条数无处可核")
        else:
            text = src.read_text(encoding="utf-8")
            m = re.search(
                r"现代流行色\s*(\d+)\s*\+\s*电影\s*(\d+)\s*\+\s*美术馆\s*(\d+)"
                r"\s*=\s*(\d+)\s*张", text)
            if not m:
                problems.append("06-palettes.js：找不到「现代流行色 N + 电影 N + 美术馆 N = N 张」"
                                "这一处（分类条数无人核对）")
            else:
                for got, key, label in zip(m.groups(),
                                           ("modern", "film", "museum", None),
                                           ("现代与流行色", "电影与插画配色", "美术馆藏画配色", "合计")):
                    if key is None:
                        want = sum(int(cat_counts.get(k, 0)) for k in ("modern", "film", "museum"))
                    else:
                        want = int(cat_counts.get(key, 0))
                    if int(got) != want:
                        problems.append(
                            f"06-palettes.js：分类「{label}」写的是 {got}，实测 {want}")

    # README 的分类清单也给每格写了成员数——成员数是运行时算出来的
    # （来源分区 ∪ 具名精选 ∪ 场景推荐），文档写死必漂，逐格与实测对。
    labels = res.get("catLabels") or {}
    rdm = ROOT / "README.md"
    if not labels or not rdm.exists():
        problems.append("README 的分类成员数无从核对（label 表或 README 缺失）")
    else:
        rtext = rdm.read_text(encoding="utf-8")
        for key, label in labels.items():
            # 把**所有**出现都收上来：只取第一处的话，README 正文里若先出现
            # 一次同名标签（别处提了一句），核的就不是分类表里那一处了。
            # 所有出现都得与实测一致——出现分歧就报出来（分歧本身可疑）。
            hits = [int(x) for x in re.findall(re.escape(label) + r"\s*(\d+)", rtext)]
            want = int(cat_counts.get(key, 0))
            if not hits:
                problems.append(f"README：分类「{label}」没写成员数（这一格的条数无人核对）")
            elif any(h != want for h in hits):
                problems.append(f"README：分类「{label}」写的是 {hits}，实测 {want}")

    # 两个 legacy 折算键的**张数**：源码注释里写着「张数必须不变（144 / 122）」——
    # 撤格只挪成员、不减成员，老链接折出来的才是那批色板。这个数没人核过。
    lp = ROOT / "assets" / "js" / "06-palettes.js"
    if lp.exists() and cat_counts:
        mm3 = re.search(r"张数必须不变\*\*（(\d+)\s*/\s*(\d+)）",
                        lp.read_text(encoding="utf-8"))
        if not mm3:
            problems.append("06-palettes.js：找不到「张数必须不变（N / M）」这一处"
                            "（legacy 折算的张数无人核对）")
        else:
            for got, key in zip(mm3.groups(), ("legacy-academic", "legacy-modern")):
                want = int(cat_counts.get(key, 0))
                if int(got) != want:
                    problems.append(
                        f"06-palettes.js：legacy 折算「{key}」写的是 {got}，实测 {want}")

    # DESIGN.md §3.1d 也有一张「| 分类 | 成员数 |」的表——成员数在那边同样写死。
    # 实测这份表漂过（「统计与通用图表」84 vs 53），而当时只核了**分类名**没核数：
    # 名字对得上、条数错了，没人发现。逐格与实测对。
    dsg = ROOT / "DESIGN.md"
    if labels and dsg.exists():
        dtext = dsg.read_text(encoding="utf-8")
        tab, in_tab = {}, False
        for line in dtext.splitlines():
            if not line.startswith("|"):
                in_tab = False
                continue
            if "| 分类 |" in line and "成员数" in line:
                in_tab = True
                continue
            if in_tab:
                mm = re.match(r"^\|\s*([^|\n]+?)\s*\|\s*(\d+)\s*\|", line)
                if mm:
                    tab[mm.group(1).strip()] = int(mm.group(2))
        if not tab:
            problems.append("DESIGN.md：找不到 §3.1d 的「| 分类 | 成员数 |」表（成员数无人核对）")
        else:
            for key, label in labels.items():
                want = int(cat_counts.get(key, 0))
                if label not in tab:
                    problems.append(f"DESIGN.md：§3.1d 的分类表里没有「{label}」这一格")
                elif tab[label] != want:
                    problems.append(
                        f"DESIGN.md：分类「{label}」写的是 {tab[label]}，实测 {want}")
            else:
                print("✓ DESIGN.md §3.1d 的用途分类成员数与实测一致（%d 个分类）" % len(labels))

    n = len(res["groups"])
    if problems:
        print(f"发现 {len(problems)} 个问题：")
        for p in problems:
            print("  ✗", p)
        sys.exit(1)
    sc = res.get("styleCounts") or {}
    print(f"✓ {n} 个来源分区在六张表里都登记齐，站点自检零告警，"
          f"每个色板都归入了某个「用途」分类")
    print(f"✓ 文档里的风格分档数字与实测一致"
          f"（学术 {sc.get('academic', 0)} / 国风 {sc.get('guofeng', 0)} / "
          f"现代 {sc.get('modern', 0)}）")
    print(f"✓ 文档里的「色盲安全 ✓」徽标条数与实测一致（{res.get('cvdBadgeCount')} 组）")
    tc = res.get("toneCounts") or {}
    print(f"✓ 色调分档的条数与实测一致（浅 {tc.get('light', 0)} / 深 {tc.get('deep', 0)} / "
          f"鲜艳 {tc.get('vivid', 0)} / 柔和 {tc.get('soft', 0)} / 无档 {tc.get('none', 0)}）")
    print(f"✓ README 的用途分类成员数与实测一致（{len(labels)} 个分类）")


if __name__ == "__main__":
    main()
