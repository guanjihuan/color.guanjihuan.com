#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""核对色系判据：站点实现（assets/js/01-color-science.js）与本脚本逐色一致。

运行：python tools/check_hue_families.py

为什么要有这个脚本：
色系判据用 Oklch（感知均匀空间，CSS Color 4 §12），不是 HSL。
判据一改，「数据文件里的分组键」与「UI 运行时的归类」就可能各说各话——
分组键是写进 data.js 的静态文本，运行时却是从 HEX 重算的，两边一旦漂移，
用户看到的色系归属就与文档/数据文件对不上（分组键按名称关键词手工切时，
与运行时判据自相矛盾）。

本脚本做两件事：
  1. 用 Node 把站点真实的 hueFamilyOfRaw() 取出来，对全库 1623 色逐条复算，
     与本脚本的 Python 参照实现比对（两份实现必须完全一致）；
  2. 检查 data.js 里 zhongguose / xkcd 两段的**分组键**与该判据一致
     （分组键本身运行时不被读取，但它是文档与数据的事实，必须自洽）。

另有几项科学性自检：
  · 近中性判据（Oklch 彩度 < 0.040）与「名称明说灰/白」的条目是否吻合；
  · 「名称含紫且 CIELCh 落在紫区」的条目是否归进紫族；
  · 「名称含黄且 Oklch 落在黄区」的条目是否归进黄族。
这三项是判据正确性的**外部证据**——规则改坏了会立刻掉分。
"""
import json
import math
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

sys.path.insert(0, os.path.join(ROOT, "tools"))
import data_format  # noqa: E402

# 色彩数学（Oklab 矩阵、CIELAB、CIEDE2000、Machado 矩阵）只有一处真值：
# tools/color_math.py。抄件会漂——CIEDE2000 在多个脚本里各手写一份时，
# 改错哪一处只有一份会被发现。导入的名字保持 color_math 里的原名（chf.hex_to_lab 等）。
from color_math import (  # noqa: E402,F401
    apply_vision, delta_e_cie2000, hex_to_lab, hex_to_oklch,
)

# 有色相的 8 族（不含灰/白/黑——那三族由彩度判据单独决定）
HUE_FAMILIES = ["red", "orange", "yellow", "green", "cyan", "blue", "purple", "magenta"]
# Oklch 色相角分界。参考色取 CSS 官方命名色（red 29.2° / orange 70.7° / yellow 109.8° /
# green 142.5° / cyan 194.8° / blue 264.1° / purple 301.4° / magenta 328.4°），
# 相邻中点为 50 / 90 / 126 / 169 / 229 / 282 / 315；实现值在中点基础上按全库语料标定。
HUE_BOUNDS = (39, 77, 116, 169, 219, 275, 321)
C_THR = 0.040          # Oklch 彩度：低于此值视为近中性
L_WHITE = 0.92         # Oklch 明度：≥ 此值且近中性 → 白
L_BLACK = 0.16         # Oklch 明度：≤ 此值且近中性 → 黑
BROWN_L = 0.55         # 棕（深橙）判定：明度上限
BROWN_C = 0.04         # 棕判定：彩度下限
BROWN_H_LO, BROWN_H_HI = 30, 110
PINK_L = 0.78          # 粉（高明度低彩度的红）：明度下限
PINK_C = 0.10          # 粉：彩度上限
PINK_H = 60.0          # 粉：色相角须在红侧（浅黄/浅棕底不算粉）

# ------------------------------------------------------- 名讳校正层
# 感知判据分不开的两族：棕 vs 红、紫 vs 粉紫——它们的色相角本来就重合
# （CSS purple 与 magenta 的 Oklch 色相角都是 328.4°），分开它们靠的是**名字**。

# 名字里最后一个颜色词就是它自己的族声明：中文取「最后一个颜色名词」，
# 英文取「最后一个独立颜色词」（greenyellow 与 yellowgreen 主色在后）。
# 下面的表与 01-color-science.js 的三张 HUE_CUE 表**逐条对应**，本脚本逐色比对。
HUE_CUE_ZH = [
    ("粉红", "magenta"), ("品红", "magenta"), ("洋红", "magenta"), ("玫红", "magenta"),
    ("藕荷", "magenta"), ("桃红", "magenta"), ("胭脂", "red"), ("朱砂", "red"),
    ("粉绿", "green"), ("粉白", "white"), ("粉紫", "purple"), ("桃紫", "purple"),
    ("雪青", "cyan"), ("天青", "cyan"), ("玄青", "cyan"), ("绀青", "cyan"),
    ("宝蓝", "blue"), ("靛蓝", "blue"), ("黛蓝", "blue"), ("湖蓝", "cyan"),
    ("月白", "white"), ("雪白", "white"), ("米白", "white"), ("乳白", "white"),
    ("象牙白", "white"), ("鱼肚白", "white"), ("豆白", "white"), ("灰白", "gray"),
    ("银白", "white"), ("淡白", "white"), ("青白", "white"), ("苍白", "white"),
    ("紫红", "red"), ("绛紫", "purple"), ("黛紫", "purple"), ("墨紫", "purple"),
    ("青莲", "purple"), ("莲子白", "white"), ("葡萄紫", "purple"), ("深紫", "purple"),
    ("红", "red"), ("橙", "orange"), ("黄", "yellow"), ("绿", "green"), ("蓝", "blue"),
    ("紫", "purple"), ("粉", "magenta"), ("白", "white"), ("黑", "black"),
    ("灰", "gray"), ("棕", "orange"), ("褐", "orange"), ("朱", "red"), ("绛", "red"),
    ("彤", "red"), ("茜", "red"), ("绯", "red"), ("翠", "green"), ("碧", "cyan"),
    ("缃", "yellow"),
]
# 复合词陷阱：字面上带颜色词、实际说的却不是那个族
HUE_CUE_ZH_EXCEPT = {
    "樱桃红": "red", "夹竹桃红": "red", "玫瑰红": "magenta", "玫瑰紫": "purple",
    "青莲": "purple", "青蛤壳紫": "purple", "葡萄紫": "purple", "墨紫": "purple",
}
HUE_CUE_EN = {
    "grey": "gray", "gray": "gray", "silver": "gray", "charcoal": "gray",
    "slate": "gray", "smoke": "white", "black": "black", "white": "white",
    "red": "red", "crimson": "red", "scarlet": "red", "maroon": "red",
    "pink": "magenta", "magenta": "magenta", "fuchsia": "magenta",
    "rose": "magenta", "blush": "magenta", "mauve": "magenta",
    "purple": "purple", "violet": "purple", "indigo": "purple",
    "lavender": "purple", "lilac": "purple", "orchid": "purple", "plum": "purple",
    "brown": "orange", "tan": "orange", "chocolate": "orange", "beige": "orange",
    "khaki": "yellow", "gold": "yellow", "yellow": "yellow", "mustard": "yellow",
    "amber": "yellow", "lemon": "yellow", "butter": "yellow", "rust": "orange",
    "orange": "orange", "coral": "orange", "peach": "orange", "apricot": "orange",
    "green": "green", "lime": "green", "emerald": "green", "mint": "green",
    "teal": "cyan", "cyan": "cyan", "turquoise": "cyan", "aqua": "cyan",
    "blue": "blue", "navy": "blue", "azure": "blue", "cobalt": "blue",
    "cerulean": "blue", "periwinkle": "blue", "denim": "blue",
}


# 色彩数学（Oklab / CIELAB / CIEDE2000 / Machado 矩阵）已移到 tools/color_math.py，
# 那里是唯一一份实现——本文件顶部从那里导入，上面那些名字照旧可用。


def _is_ascii_letter(ch):
    return ("a" <= ch <= "z") or ("A" <= ch <= "Z")


def cue_of(name):
    """名字里的族声明；返回 None = 名字没有断言任何族。

    与站点 hueFamilyCueOf() 逐条对应（两份实现必须完全一致）。
    """
    if not name:
        return None
    if any("一" <= ch <= "鿿" for ch in name):
        ex = HUE_CUE_ZH_EXCEPT.get(name)
        if ex:
            return ex
        best = None  # (结束位置, 词长, 族)
        for tok, fam in HUE_CUE_ZH:
            p = name.rfind(tok)
            if p < 0:
                continue
            end = p + len(tok)
            if best is None or end > best[0] or (end == best[0] and len(tok) > best[1]):
                best = (end, len(tok), fam)
        return best[2] if best else None
    low = name.lower()
    best = None
    for tok, fam in HUE_CUE_EN.items():
        start = 0
        while True:
            p = low.find(tok, start)
            if p < 0:
                break
            before = low[p - 1] if p > 0 else " "
            after = low[p + len(tok)] if p + len(tok) < len(low) else " "
            if not _is_ascii_letter(before) and not _is_ascii_letter(after):
                end = p + len(tok)
                if best is None or end > best[0] or (end == best[0] and len(tok) > best[1]):
                    best = (end, len(tok), fam)
            start = p + 1
    return best[2] if best else None


def family_of(hexv, name=None):
    """参照实现：与站点 hueFamilyOfRaw() 逐条对应。

    name 给了就套上名讳校正层（与站点同一套规则）；不给就是纯感知判据。
    """
    L, C, H = hex_to_oklch(hexv)
    if C < C_THR:
        if L >= L_WHITE:
            return "white"
        if L <= L_BLACK:
            return "black"
        return "gray"
    if L < BROWN_L and BROWN_H_LO <= H < BROWN_H_HI and C >= BROWN_C:
        fam = "orange"
    else:
        fam = HUE_FAMILIES[-1]
        for i, lim in enumerate(HUE_BOUNDS):
            if H < lim:
                fam = HUE_FAMILIES[i]
                break
        if fam in ("red", "orange") and L >= PINK_L and C <= PINK_C and H < PINK_H:
            fam = "magenta"
    cue = cue_of(name)
    if cue:
        fam = cue
    return fam



# ------------------------------------------------------- 取站点真实实现来比
NODE_SNIPPET = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const grab = (name) => {
  const i = src.indexOf('function ' + name + '(');
  /* 找不到函数就立刻报错：i = -1 时 src.indexOf('{', -1) 会返回**文件里第一个 {**
     的位置，于是 grab() 返回一段不相干的碎片——比对结论全是胡编的，
     而报告里只会写「未取到站点实现」，看不出真正原因是函数被改名了。
     （check_vision.py 里的同一段早有这道护栏，这里补齐。） */
  if (i < 0) throw new Error('function not found: ' + name);
  let depth = 0, j = src.indexOf('{', i);
  for (let k = j; k < src.length; k++) {
    if (src[k] === '{') depth++;
    else if (src[k] === '}') { depth--; if (!depth) return src.slice(i, k + 1); }
  }
  throw new Error('function not found: ' + name);
};
/* 取一个顶层 const 的完整声明（表）：从 "const NAME =" 起，按括号配平取到表达式结束 */
const grabConst = (name) => {
  const i = src.indexOf('const ' + name + ' =');
  if (i < 0) throw new Error('const not found: ' + name);
  /* 按括号配平扫到**整条语句**结束（分号）——
     只取「第一个 [ 或 { 到它配平为止」不够：声明被包在一层调用里时
     （如 Object.assign(Object.create(null), {…})）就截在对象字面量的 } 上，
     外层括号丢了，eval 出来的代码语法不完整（missing ) after argument list），
     整段逐色比对根本没跑，却只报一句「未取到站点实现」。
     字符串与注释里的括号 / 分号不算数。 */
  let depth = 0, quote = null;
  for (let k = i; k < src.length; k++) {
    const c = src[k];
    if (quote) { if (c === '\\') { k++; continue; } if (c === quote) quote = null; continue; }
    if (c === '/' && src[k + 1] === '/') { const nl = src.indexOf('\n', k); if (nl < 0) break; k = nl; continue; }
    if (c === '/' && src[k + 1] === '*') { const e = src.indexOf('*/', k + 2); if (e < 0) break; k = e + 1; continue; }
    if (c === '"' || c === "'" || c === '`') { quote = c; continue; }
    if (c === '(' || c === '[' || c === '{') { depth++; continue; }
    if (c === ')' || c === ']' || c === '}') { depth--; if (depth < 0) depth = 0; continue; }
    if (c === ';' && depth === 0) return src.slice(i, k + 1);
  }
  throw new Error('const not closed: ' + name);
};
eval([
  grab('hexToRgb'), grab('hexToOklch'), grab('hueFamilyCueOf'),
  grabConst('HUE_CUE_ZH'), grabConst('HUE_CUE_ZH_EXCEPT'), grabConst('HUE_CUE_EN'),
  grab('hueFamilyOfRaw')
].join('\n'));
const data = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const out = [];
for (const [srcName, arr] of Object.entries(data)) {
  for (const [name, hex] of arr) out.push([srcName, name, hex, hueFamilyOfRaw(hex, name)]);
}
process.stdout.write(JSON.stringify(out));
"""


def site_families(data, strict: bool = False):
    """用 Node 跑站点真实的 hueFamilyOfRaw()，返回 [(来源, 名称, HEX, 色系)]。

    strict=True 时，取不到站点实现（缺 node / node 跑挂）**视为不通过**：
    默认行为是「跳过逐色比对」并照常报「全部通过」——在 CI 里那等于
    1623 色的三方比对根本没跑，作业照样绿灯。"""
    tmp_js = os.path.join(ROOT, ".tmp_hue_check.js")
    tmp_json = os.path.join(ROOT, ".tmp_hue_check.json")
    try:
        with open(tmp_js, "w", encoding="utf-8") as f:
            f.write(NODE_SNIPPET)
        flat = {}
        for src in ("zhongguose", "css", "xkcd"):
            arr = []
            if src == "css":
                arr = [[it["name"], it["hex"]] for it in data["css"]]
            else:
                for group in data[src].values():
                    arr.extend([[it["name"], it["hex"]] for it in group])
            flat[src] = arr
        with open(tmp_json, "w", encoding="utf-8") as f:
            json.dump(flat, f, ensure_ascii=False)
        res = subprocess.run(
            ["node", tmp_js, os.path.join(ROOT, "assets/js/01-color-science.js"), tmp_json],
            capture_output=True, text=True, encoding="utf-8")
        if res.returncode != 0:
            print("（Node 取站点实现失败，跳过逐色比对）\n" + (res.stderr or "")[:400])
            return "STRICT_FAIL" if strict else None
        return json.loads(res.stdout)
    except FileNotFoundError:
        print("（未找到 node，跳过逐色比对）")
        return "STRICT_FAIL" if strict else None
    finally:
        for p in (tmp_js, tmp_json):
            try:
                os.remove(p)
            except OSError:
                pass


# ------------------------------------------------------------------ 自检项
def corpus_floor(problems, label, tot, floor):
    """外部证据的**语料下限**：语料为空 → 这一项核对根本没有执行 → 算问题。

    六项外部证据的判据不能是 `ok >= tot`：tot 由数据筛选条件决定，
    而筛选条件一次都没命中时 tot = 0，`0 >= 0` 成立 → 打着 ✓ 的「0/0」。
    于是判据被改坏到「一条都选不出来」时，六项外部证据一起变成全绿——
    而它们本来的作用恰恰是「规则改坏了会立刻掉分」。
    """
    if tot < floor:
        problems.append(f"外部证据「{label}」语料只有 {tot} 条（应 ≥ {floor}），核对未执行")


def check(data, strict: bool = False):
    problems = []
    site = site_families(data, strict=strict)
    if site == "STRICT_FAIL":
        problems.append("未取到站点 hueFamilyOfRaw 实现（缺 node 或 node 执行失败）——"
                        "逐色比对未执行（--strict 下视为不通过）")
        site = None
    # node 跑成功了却一条都没返回 —— 与「取不到实现」同样等于这一项没人做：
    # 这条判据若写在 `if site:` **里面**（恒假），site=[] 时整段比对直接被跳过。

    # ⚠ 门槛必须是**库里应有的全部条数**，不是拍脑袋的整数：期望值从 data.js
    # 现算（传统色 + CSS + xkcd），库里加减条目时门槛自动跟着变。
    expect_n = (sum(len(v) for v in data["zhongguose"].values())
                + len(data["css"])
                + sum(len(v) for v in data["xkcd"].values()))
    if site is not None and len(site) < expect_n:
        problems.append("站点 hueFamilyOfRaw 只返回了 %d 条归族结果（应 ≥ %d）——"
                        "逐色比对未执行（node 跑成功了但结果是空的或不全的）"
                        % (len(site), expect_n))
        site = None
    if site:
        mism = 0
        for src, name, hexv, fam in site:
            if fam != family_of(hexv, name):
                mism += 1
                if mism <= 10:
                    problems.append(f"站点实现与参照实现不一致：{src} {name} {hexv} 站点={fam} 参照={family_of(hexv, name)}")
        if mism:
            problems.append(f"站点 hueFamilyOfRaw 与本脚本参照实现共 {mism} 处不一致")
        else:
            print(f"✓ 站点实现与参照实现逐色一致（{len(site)} 色，含名讳校正层）")
    else:
        # 非 strict 模式下「取不到站点实现」是允许的，但必须说清楚这一项没做，
        # 否则 CI 里换个方式调用（本仓库的 CI 用 --strict）就悄悄变成空跑。
        print("  （未取到站点实现，逐色比对未执行）")

    # data.js 的分组键必须与判据一致
    group_mismatch = 0
    for src in ("zhongguose", "xkcd"):
        for group, arr in data[src].items():
            for it in arr:
                if family_of(it["hex"], it["name"]) != group:
                    group_mismatch += 1
                    problems.append(f"{src}.{group} 的 {it['name']} {it['hex']} 按判据应归 "
                                    f"{family_of(it['hex'], it['name'])}")
    # 这一行 ✓ 必须有条件：分组键与判据不符时不能照样打 ✓，
    # 只有末尾的「发现 N 个问题」才看得出不对。日志里一排绿勾里混着一个假绿，
    # 正是「看不出哪里坏了」的典型。有出入打 ✗ 并报数量。
    if group_mismatch:
        print(f"✗ data.js 分组键与色系判据不一致（{group_mismatch} 处）")
    else:
        print("✓ data.js 分组键与色系判据一致")

    # 外部证据 1：名称断言「中性」的传统色（感知彩度低于阈值）应落在灰 / 白 / 黑族。
    # 注意「XX灰」「XX白」在中文传统命名里也用于**带色调**的浅色（玫瑰灰 / 莲子白 …），
    # 那些色相明确、彩度够高，本就不该进灰白族——所以只考核「名字断言了中性」的那批。
    tot = ok = 0
    miss = []
    for group, arr in data["zhongguose"].items():
        for it in arr:
            n = it["name"]
            if not (n.endswith("灰") or n.endswith("白")):
                continue
            L, C, H = hex_to_oklch(it["hex"])
            if C >= C_THR:
                continue
            tot += 1
            got = family_of(it["hex"])
            if got in ("gray", "white", "black"):
                ok += 1
            else:
                miss.append(f"{n} {it['hex']} → {got}（名字断言中性，应在灰/白/黑族）")
    print(f"{'✓' if ok >= tot else '✗'} 名称断言中性的传统色归入中性族：{ok}/{tot}")
    corpus_floor(problems, "名称断言中性的传统色归中性族", tot, 20)
    if miss:
        problems.extend(miss[:10])
    if ok < tot:
        problems.append(f"名称断言中性的传统色有 {tot - ok} 条不在中性族")

    # 外部证据 1b：白 / 灰的分界用 CSS 官方命名色校准——CSS 把 13 个名字叫「白」
    # （white…aliceblue）、9 个叫「灰」（gainsboro…darkslategray，见下面两张清单），
    # 本站分界必须与这 22 条一致（边界阈值就是照它们定的）。
    CSS_WHITE = ["white", "snow", "ivory", "linen", "oldlace", "seashell", "floralwhite",
                 "antiquewhite", "whitesmoke", "ghostwhite", "mistyrose", "lavenderblush",
                 "aliceblue"]
    CSS_GRAY = ["gainsboro", "lightgray", "silver", "darkgray", "gray", "dimgrey",
                "slategray", "lightslategray", "darkslategray"]
    css_map = {it["name"]: it["hex"] for it in data["css"]}
    bad = []
    for n in CSS_WHITE:
        if family_of(css_map[n]) != "white":
            bad.append(f"CSS {n} {css_map[n]} 应归 white")
    for n in CSS_GRAY:
        if family_of(css_map[n]) != "gray":
            bad.append(f"CSS {n} {css_map[n]} 应归 gray")
    if family_of(css_map["black"]) != "black":
        bad.append("CSS black 应归 black")
    print(f"{'✓' if not bad else '✗'} 白 / 灰分界与 CSS 官方命名色一致："
          f"{len(CSS_WHITE) + len(CSS_GRAY) + 1 - len(bad)}/"
          f"{len(CSS_WHITE) + len(CSS_GRAY) + 1}")
    problems.extend(bad)

    # 外部证据 2：名称含「紫」且 CIELCh 落在紫区（275°–320°）且彩度够的应归紫族
    # 近中性色（C*<0.040）不算：它们按判据归灰 / 白 / 黑（乌梅紫 #1E131D 的彩度
    # 只有 0.026，肉眼就是近黑，名字里的「紫」不该把它拽进彩色族）。
    tot = ok = 0
    for group, arr in data["zhongguose"].items():
        for it in arr:
            if "紫" not in it["name"]:
                continue
            L, a, b = hex_to_lab(it["hex"])
            C = math.hypot(a, b)
            H = math.degrees(math.atan2(b, a)) % 360
            if not (275 <= H <= 320 and C > 10):
                continue
            if hex_to_oklch(it["hex"])[1] < C_THR:
                continue
            tot += 1
            if family_of(it["hex"], it["name"]) == "purple":
                ok += 1
    print(f"{'✓' if ok >= tot else '✗'} 名称含「紫」且落在紫区的高彩度传统色归紫族：{ok}/{tot}")
    corpus_floor(problems, "名称含「紫」归紫族", tot, 4)
    if ok < tot:
        problems.append(f"名称含「紫」且落在紫区的高彩度传统色有 {tot - ok} 条没归紫族")

    # 外部证据 5：名讳校正层的**不变量**——凡是名字断言了族、且颜色本身有彩色的
    # 条目，都必须归到那个族。这一条把「名讳层」钉死成一个可核对的行为，而不是
    # 一张随手的名单：改词表时若漏了某个族，这里会立刻掉分。
    tot = ok = 0
    bad_cue = []
    for src in ("zhongguose", "css", "xkcd"):
        arr = data["css"] if src == "css" else [
            it for g in data[src].values() for it in g]
        for it in arr:
            cue = cue_of(it["name"])
            if not cue:
                continue
            if hex_to_oklch(it["hex"])[1] < C_THR:
                continue          # 近中性色不校正（按判据归灰 / 白 / 黑）
            tot += 1
            got = family_of(it["hex"], it["name"])
            if got == cue:
                ok += 1
            else:
                bad_cue.append(f"{src} {it['name']} {it['hex']} 声明 {cue}，实得 {got}")
    print(f"{'✓' if ok >= tot else '✗'} 名字声明的族与归族结果一致：{ok}/{tot}")
    corpus_floor(problems, "名字声明的族与归族结果一致", tot, 100)
    if ok < tot:
        problems.append(f"名讳校正层有 {tot - ok} 条没按声明归族")
    problems.extend(bad_cue[:10])

    # 外部证据 3：名称含「黄」且 Oklch 落在黄区（80°–105°）的应归黄族
    tot = ok = 0
    for group, arr in data["zhongguose"].items():
        for it in arr:
            if "黄" not in it["name"]:
                continue
            L, C, H = hex_to_oklch(it["hex"])
            if not (80 <= H <= 105 and C > 0.06):
                continue
            tot += 1
            if family_of(it["hex"]) == "yellow":
                ok += 1
    print(f"{'✓' if ok >= tot * 0.9 else '✗'} 名称含「黄」且落在黄区的传统色归黄族：{ok}/{tot}")
    corpus_floor(problems, "名称含「黄」归黄族", tot, 20)
    if ok < tot * 0.9:
        problems.append(f"名称含「黄」且落在黄区的传统色只有 {ok}/{tot} 归对族")

    # 外部证据 4：粉色降级不能吃掉浅黄 / 浅棕底。粉色降级判据是
    # 「L*≥0.78 且 C*≤0.10 且色相在红侧 h<60°」，只看明度彩度时蛋壳黄
    # #F8C387(h=69.4°)、鹿角棕 #E3BD8D(h=72.9°) 这类浅底会被算成粉。

    # 这里用名称反查（只考核彩度够高、因而确实落在某个色相族里的浅色）：
    # ① 名字断言「粉 / 桃」且色相在红侧（30°≤h<60°）的，应落粉紫族；
    # ② 名字断言「黄 / 棕」且色相在橙黄侧（60°≤h<110°）的，不应落粉紫族。
    tot = ok = 0
    for group, arr in data["zhongguose"].items():
        for it in arr:
            L, C, H = hex_to_oklch(it["hex"])
            if not (L >= PINK_L and C <= PINK_C and C >= C_THR and 30 <= H < PINK_H):
                continue
            if "粉" in it["name"] or "桃" in it["name"]:
                tot += 1
                if family_of(it["hex"]) == "magenta":
                    ok += 1
                else:
                    problems.append(
                        f"名称含「粉/桃」的浅色 {it['name']} {it['hex']} 应归 magenta，"
                        f"实得 {family_of(it['hex'])}")
    print(f"{'✓' if ok >= tot else '✗'} 名称断言「粉/桃」的红侧浅色归粉紫族：{ok}/{tot}")
    corpus_floor(problems, "「粉/桃」浅色归粉紫族", tot, 2)
    tot = ok = 0
    for group, arr in data["zhongguose"].items():
        for it in arr:
            L, C, H = hex_to_oklch(it["hex"])
            if not (L >= PINK_L and C <= PINK_C and C >= C_THR and PINK_H <= H < 110):
                continue
            if "黄" in it["name"] or "棕" in it["name"]:
                tot += 1
                if family_of(it["hex"]) != "magenta":
                    ok += 1
                else:
                    problems.append(
                        f"名称含「黄/棕」的浅色 {it['name']} {it['hex']} 被算成粉紫，"
                        f"实得 {family_of(it['hex'])}")
    print(f"{'✓' if ok >= tot else '✗'} 名称断言「黄/棕」的橙黄侧浅色不落粉紫族：{ok}/{tot}")
    corpus_floor(problems, "「黄/棕」浅色不落粉紫族", tot, 3)

    return problems


def main():
    import argparse
    ap = argparse.ArgumentParser(description="色系判据三方核对")
    ap.add_argument("--strict", action="store_true",
                    help="取不到站点实现（缺 node）也算不通过（CI 用）")
    args = ap.parse_args()
    data, _ = data_format.load(open(os.path.join(ROOT, "data.js"), encoding="utf-8").read())
    problems = check(data, strict=args.strict)
    if problems:
        print()
        print(f"发现 {len(problems)} 个问题：")
        for p in problems[:40]:
            print("  ✗", p)
        sys.exit(1)
    print()
    print("全部通过：色系判据（站点实现 / 参照实现 / data.js 分组键）三方一致，"
          "7 项外部证据核对通过")


if __name__ == "__main__":
    main()
