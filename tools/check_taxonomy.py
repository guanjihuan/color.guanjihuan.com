#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""颜色「名称 / 分类 / 断言」体检：命名、拼音、色系归属、精选色板的事实性声明。

运行：python tools/check_taxonomy.py

查什么（与 tools/check_hue_families.py 分工）：
    check_hue_families.py 管的是**判据本身**——站点实现、Python 参照实现、
    data.js 分组键三方是否逐色一致，以及四项外部证据是否达标。
    本脚本管的是**判据之外的东西**：
      ① 名称：中文名的拼音是否与名一致（pypinyin 逐条核对）；
      ② 分类：名称断言的色族与实测色系的吻合率（CSS 官方命名色 / 传统色名 /
         xkcd 英文名三套独立标注），并列出错配最大的几类——这是「口径差」的体检，
         不是判据错误（详见 DESIGN.md §3.2「测量口径 vs 命名口径」）；
      ③ 断言：精选色板说明里写死的数字（最小 ΔE、L\\* 等距档、色盲模拟下的 ΔE）
         是否与实测相符；
      ④ 色系身份色：tokens.css 里 --p-hue-* 的 oklch 注释是否与实际色值相符，
         且每个身份色是否落在它代表的那一族里；
      ⑤ 色调分档（toneOf）用 HSL 代理量是否与感知彩度（Oklch C*）一致——
         「鲜艳」组与「柔和」组的 C* 区间一旦交叠，判据就该迁到 Oklch；
      ⑥ 基础色带（COLOR_BASE）：名单里的名字在 data.js 里是否真的存在、
         有没有重名 / 同 HEX——名单错了**页面上看不出来**（那条带静默失效）。

依赖：pypinyin（可选，缺了跳过拼音核对）；其余只用标准库。
"""
import json
import os
import subprocess
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

sys.path.insert(0, os.path.join(ROOT, "tools"))
import data_format  # noqa: E402
import color_math  # noqa: E402
import check_hue_families as chf  # noqa: E402
import js_text  # noqa: E402
from js_text import strip_js_comments  # noqa: E402
# 判据是建立在这个剥注释器之上的——工具坏了判据不会报错，
# 它只是安静地看着一份错的文本然后报「通过」。这里当场自检，坏了就崩。
js_text.selftest()


try:
    from pypinyin import lazy_pinyin, pinyin, Style
    HAVE_PINYIN = True
except ImportError:
    HAVE_PINYIN = False


# ------------------------------------------------------------------ 断言核对
def min_pair_delta_e(colors):
    """一组色的两两最小 CIEDE2000。"""
    best = float("inf")
    pair = None
    for i in range(len(colors)):
        for j in range(i + 1, len(colors)):
            d = delta_e2000(colors[i], colors[j])
            if d < best:
                best, pair = d, (colors[i], colors[j])
    return best, pair


# CIEDE2000 与 Machado 色觉模拟只有一处真值：tools/color_math.py。
# 抄件会漂——数值上等价，但改错任何一处只有一份会被发现。
# 这里经 chf 转发（chf.apply_vision / chf.delta_e_cie2000 就是那一份）。
delta_e2000 = chf.delta_e_cie2000
apply_vision = chf.apply_vision


MODE_ZH = {"红色盲": "protan", "绿色盲": "deutan", "蓝色盲": "tritan"}


# ------------------------------------------------------- 名称 → 期望色系
# 汉语/英语里明确断言色相的词。复合名（蓝紫/紫红/灰蓝…）不进标注集——
# 它们的期望族本身就有歧义，混进来只会稀释吻合率。
ZH_KW = [
    ("紫", "purple"), ("蓝", "blue"), ("青", "cyan"), ("绿", "green"),
    ("黄", "yellow"), ("粉", "magenta"), ("桃", "magenta"), ("樱", "magenta"),
    ("茜", "red"), ("红", "red"), ("朱", "red"), ("绛", "red"), ("丹", "red"),
    ("橙", "orange"), ("棕", "orange"), ("褐", "orange"), ("驼", "orange"),
    ("茶", "orange"), ("酱", "orange"), ("灰", "gray"), ("白", "white"),
    ("黑", "black"),
]
EN_KW = [
    ("blue", "blue"), ("green", "green"), ("purple", "purple"), ("violet", "purple"),
    ("indigo", "purple"), ("orange", "orange"), ("yellow", "yellow"), ("red", "red"),
    ("pink", "magenta"), ("magenta", "magenta"), ("maroon", "red"), ("cyan", "cyan"),
    ("brown", "orange"), ("black", "black"), ("white", "white"), ("gray", "gray"),
    ("grey", "gray"), ("gold", "yellow"), ("teal", "cyan"), ("navy", "blue"),
    ("lime", "green"),
]


def zh_expectation(name):
    """名字断言了哪一个色族（只认「单一断言」的名字）。"""
    hits = [(kw, fam) for kw, fam in ZH_KW if kw in name]
    if len(hits) != 1:
        return None
    return hits[0][1]


def en_expectation(name):
    words = re.split(r"[\s/]+", name.lower())
    hits = [fam for kw, fam in EN_KW if kw in words]
    if len(hits) != 1:
        return None
    return hits[0]


# ------------------------------------------------------------------ 各项检查
def check_pinyin(data, problems, strict=False):
    """传统色拼音核对。

    多音字要当心：pypinyin 对单字给的是**最常见读音**，不一定是对应词里的读音——
    「茄」单字读 jiā（姓氏），可「茄子 / 番茄 / 茄皮紫」都读 qié。
    所以这里按**多音字候选集**核对：只要存的读音落在该字在这个词里的候选读音之内就算对，
    拿不准的（候选多于一个）单独列出来给人看，不直接判错。
    """
    if not HAVE_PINYIN:
        print("（未安装 pypinyin，跳过拼音核对）")
        # 缺依赖 = 这一整段没做。默认只提示；--strict 下算不通过
        # （CI 里必须有人守这一段，否则 pypinyin 一装不上就无声消失）。
        if strict:
            problems.append("未安装 pypinyin：拼音核对未执行（--strict 下视为不通过）")
        return
    bad = []
    multi = []
    total = 0

    def match(cands, s):
        """候选读音逐字对齐拼音串：能对上返回 True，否则 None。"""
        if not cands:
            return not s
        for c in cands[0]:
            if s.startswith(c):
                if match(cands[1:], s[len(c):]):
                    return True
        return False

    for group, arr in data["zhongguose"].items():
        for it in arr:
            total += 1
            name = it["name"]
            got = it.get("pinyin", "").lower()
            cands = pinyin(name, style=Style.NORMAL, heteronym=True,
                           errors=lambda x: [x])
            cand_list = []
            for ch in cands:
                lst = ch if isinstance(ch, list) else [ch]
                cand_list.append([str(c).lower() for c in lst if c])
            if not match(cand_list, got):
                ref = "".join(lazy_pinyin(name)).lower()
                bad.append((name, got, ref))
            else:
                # 存的值与 pypinyin 默认读音不同、但落在候选集内 → 是有意选读音
                # （如「茄皮紫」：茄子读 qié，单字默认给 jiā），列出来供人工确认
                default = "".join(lazy_pinyin(name)).lower()
                if got != default:
                    multi.append((name, f"存 {got} / 默认 {default}"))
    print(f"✓ 传统色拼音与名一致（pypinyin 多音字候选集核对）：{total - len(bad)}/{total}")
    # ⚠ 语料下限：这一项**没有**「语料为空」的护栏（其余几项都有），
    # 于是语料被清空、或遍历被改坏时，它照样打「✓ … 0/0」——一条都没核对，
    # 看着却像核对过了。库里实有 526 条传统色，掉到 400 以下说明这一整项根本没跑。
    if total < 400:
        problems.append(f"传统色拼音核对语料只有 {total} 条（应 ≥ 400）——核对未执行")
    if multi:
        names = sorted({f"{m[0]}({m[1]})" for m in multi})
        print(f"  · 词内读音与 pypinyin 默认不同（有意选读音，需人工确认）{len(names)} 条："
              + "、".join(names[:6]) + ("…" if len(names) > 6 else ""))
    for n, got, want in bad:
        problems.append(f"拼音不一致：{n} 存 {got}，应为 {want}")


def check_name_agreement(data, problems):
    """三套独立标注的「名称断言 vs 实测色系」吻合率。"""
    # ① CSS 官方命名色：名字里的色相词是官方定的，最硬的标注
    css = {it["name"]: it["hex"] for it in data["css"]}
    css_labels = {}
    for name, hexv in css.items():
        exp = en_expectation(name)
        if exp:
            css_labels[name] = (hexv, exp)
    ok = sum(1 for hexv, exp in css_labels.values() if chf.family_of(hexv) == exp)
    if css_labels:
        print(f"· CSS 官方命名色：名称族 vs 实测族吻合 {ok}/{len(css_labels)}"
              f"（{ok / len(css_labels):.0%}）")
        if ok / len(css_labels) < 0.80:
            problems.append(f"CSS 命名色吻合率只有 {ok}/{len(css_labels)}")
    else:
        print("· CSS 官方命名色：语料为空")
        problems.append("CSS 命名色吻合率语料为空——核对未执行")

    # ② 传统色名 vs 实测族
    zh_total = zh_ok = 0
    zh_mismatch = {}
    for group, arr in data["zhongguose"].items():
        for it in arr:
            exp = zh_expectation(it["name"])
            if not exp:
                continue
            zh_total += 1
            got = chf.family_of(it["hex"])
            if got == exp:
                zh_ok += 1
            else:
                zh_mismatch.setdefault((exp, got), []).append(it["name"])
    if zh_total:
        print(f"· 传统色名：名称族 vs 实测族吻合 {zh_ok}/{zh_total}"
              f"（{zh_ok / zh_total:.0%}）")
    else:
        print("· 传统色名：语料为空")
    # 传统色这一套是三套标注里条目最多的那套（453 条），吻合率必须判失败。
    # 阈值定在 50%（实测 60%）：DESIGN.md 说「名称吻合率本身不是判据的目标」，
    # 所以阈值只当**塌陷告警线**——掉到 50% 以下说明判据或语料出了大问题。
    if zh_total == 0:
        problems.append("传统色名吻合率语料为空——核对未执行")
    elif zh_ok / zh_total < 0.50:
        problems.append(f"传统色名吻合率只有 {zh_ok}/{zh_total}（{zh_ok / zh_total:.0%}），"
                        f"跌到 50% 告警线以下——判据或语料可能出了问题")
    for (exp, got), names in sorted(zh_mismatch.items(), key=lambda kv: -len(kv[1]))[:5]:
        print(f"    名「{exp}」→ 测「{got}」{len(names)} 条，例："
              + "、".join(names[:4]))

    # ③ xkcd 英文名 vs 实测族
    xk_total = xk_ok = 0
    for group, arr in data["xkcd"].items():
        for it in arr:
            exp = en_expectation(it["name"])
            if not exp:
                continue
            xk_total += 1
            if chf.family_of(it["hex"]) == exp:
                xk_ok += 1
    if xk_total:
        print(f"· xkcd 英文名：名称族 vs 实测族吻合 {xk_ok}/{xk_total}"
              f"（{xk_ok / xk_total:.0%}）")
        if xk_ok / xk_total < 0.70:
            problems.append(f"xkcd 命名吻合率只有 {xk_ok}/{xk_total}")
    else:
        print("· xkcd 英文名：语料为空")
        problems.append("xkcd 命名吻合率语料为空——核对未执行")

    # DESIGN.md 里写着这三个吻合率（「吻合率 86 / 60 / 79%」）——实测出来对不上，
    # 文档就在说谎。三套语料按 CSS 官方命名色 / 传统色名 / xkcd 英文名的顺序。
    rates = []
    if css_labels:
        rates.append(round(ok / len(css_labels) * 100))
    if zh_total:
        rates.append(round(zh_ok / zh_total * 100))
    if xk_total:
        rates.append(round(xk_ok / xk_total * 100))
    if len(rates) == 3:
        dsg = os.path.join(ROOT, "DESIGN.md")
        if not os.path.exists(dsg):
            problems.append("DESIGN.md 不在了——名称吻合率那三个数无处可核")
        else:
            text = open(dsg, encoding="utf-8").read()
            mm5 = re.search(r"吻合率\s*(\d+)\s*/\s*(\d+)\s*/\s*(\d+)%", text)
            if not mm5:
                problems.append("DESIGN.md 里找不到「吻合率 N / N / N%」那一处——"
                                "这条核对没在看它")
            else:
                want = [int(x) for x in mm5.groups()]
                if want != rates:
                    problems.append(f"DESIGN.md 里的名称吻合率是 {want}，实测 {rates}")


def check_claims(data, problems):
    """精选色板说明里写死的数字，逐条复算。"""
    HEX_RE = re.compile(r"#[0-9A-Fa-f]{6}")
    for pal in data.get("curated", []):
        desc = pal.get("desc", "")
        colors = pal.get("colors", [])
        if not colors:
            continue
        matched = 0

        # 「两两最小 ΔE N」
        m = re.search(r"两两最小\s*ΔE\s*([0-9.]+)", desc)
        if m:
            matched += 1
        if m:
            claimed = float(m.group(1))
            got, pair = min_pair_delta_e(colors)
            ok = abs(got - claimed) <= 0.05
            print(f"{'✓' if ok else '✗'} 断言核对「{pal['name']}」两两最小 ΔE："
                  f"说明 {claimed}，实测 {got:.2f}（{pair[0]} / {pair[1]}）")
            if not ok:
                problems.append(f"{pal['name']}：说明称两两最小 ΔE {claimed}，实测 {got:.2f}")
            if "为全库" in desc:
                best = None
                for path, group in four_color_groups(data):
                    d, _ = min_pair_delta_e(group)
                    if best is None or d > best[0]:
                        best = (d, path)
                if best and abs(best[0] - got) > 0.05:
                    problems.append(f"{pal['name']}：说明称四色组最高，实测最高是 "
                                    f"{best[0]:.2f}（{best[1]}）")

        # 「L*≈0/25/50/75」
        m = re.search(r"L\*\s*≈\s*([0-9/\.]+)", desc)
        if m:
            matched += 1
            claimed = [float(x) for x in m.group(1).split("/")]
            got = [chf.hex_to_lab(h)[0] for h in colors]
            ok = len(claimed) == len(got) and all(abs(a - b) <= 1.0 for a, b in zip(claimed, got))
            print(f"{'✓' if ok else '✗'} 断言核对「{pal['name']}」明度等距档："
                  f"说明 {claimed}，实测 {[round(g, 1) for g in got]}")
            if not ok:
                problems.append(f"{pal['name']}：说明称 L* 档 {claimed}，实测 "
                                f"{[round(g, 1) for g in got]}")

        # 色觉模拟下的 ΔE：「……在红色盲中 ΔE 仅 8.3」
        m = re.search(r"(红色盲|绿色盲|蓝色盲)[^。]*?ΔE\s*(?:≈|仅|只有)\s*([0-9.]+)", desc)
        if m:
            matched += 1
            mode = MODE_ZH[m.group(1)]
            claimed = float(m.group(2))
            hexes = HEX_RE.findall(desc)
            # 容差按说明里写的精度走：写「8.3」的是一位小数，容差 0.1；
            # 写「≈11」的是整数（「≈」本来就表示「大约」），容差 0.5。
            tol = 0.1 if "." in m.group(2) else 0.5
            if len(hexes) >= 2:
                got = delta_e2000(apply_vision(hexes[0], mode), apply_vision(hexes[1], mode))
                ok = abs(got - claimed) <= tol
                print(f"{'✓' if ok else '✗'} 断言核对「{pal['name']}」{m.group(1)}下 ΔE："
                      f"说明 {claimed}，实测 {got:.2f}（{hexes[0]} / {hexes[1]}）")
                if not ok:
                    problems.append(f"{pal['name']}：说明称 {m.group(1)}下 ΔE {claimed}，"
                                    f"实测 {got:.2f}")
            else:
                # 说明里写了 ΔE 断言却没点名具体色值（如「橙与粉紫在蓝色盲中 ΔE≈11」）
                # → 改成在**这套色板自己的颜色里**找有没有这么一对：
                #   找到 = 断言成立；找不到 = 说明里的数字对不上，报问题。
                hit = None
                for i in range(len(colors)):
                    for j in range(i + 1, len(colors)):
                        d = delta_e2000(apply_vision(colors[i], mode),
                                        apply_vision(colors[j], mode))
                        if abs(d - claimed) <= tol:
                            hit = (colors[i], colors[j], d)
                            break
                    if hit:
                        break
                if hit:
                    print(f"✓ 断言核对「{pal['name']}」{m.group(1)}下 ΔE："
                          f"说明 {claimed}，实测 {hit[2]:.2f}（{hit[0]} / {hit[1]}）")
                else:
                    problems.append(f"{pal['name']}：说明称 {m.group(1)}下 ΔE {claimed}，"
                                    f"但这套色板的任意两色都对不上——未能核对")

        # 说明里出现了「计量词 + 数字」却一条断言都没匹配上 → 措辞变了、断言静默消失。
        # 按「计量词 + 数字」双向匹配（ΔE / 色距 / 色差 / L*）：说明里出现这种
        # 搭配就必须解析出断言，否则收尾照样打「色板断言 … 均无问题」。
        CLAIM_HINT = re.compile(
            r"(?:ΔE|色距|色差|L\s*\*)\s*[≈约]?\s*(\d+(?:\.\d+)?)"
            r"|(\d+(?:\.\d+)?)\s*(?:ΔE|色距|色差|L\s*\*)")
        if CLAIM_HINT.search(desc) and matched == 0:
            problems.append(f"{pal['name']}：说明里有数字断言（ΔE / 色距 / L*），"
                            f"但一条也没解析出来（措辞可能改了）——未核对")


def four_color_groups(data):
    """全库里所有 4 色的组合（用于核对「四色组最高」这类断言）。
    两种形态都收：裸的 4 色数组，以及带 "colors" 字段的色板对象。"""
    out = []

    def add(path, colors):
        if (len(colors) == 4
                and all(isinstance(x, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", x) for x in colors)):
            out.append((path, list(colors)))

    def walk(obj, path):
        if isinstance(obj, list):
            add(path, obj)
            for i, v in enumerate(obj):
                if isinstance(v, dict) and isinstance(v.get("colors"), list):
                    add(path + "[" + str(v.get("name", i)) + "]", v["colors"])
        elif isinstance(obj, dict):
            if isinstance(obj.get("colors"), list):
                add(path + "[" + str(obj.get("name", "")) + "]", obj["colors"])
            for k, v in obj.items():
                walk(v, path + "/" + str(k))

    walk(data, "DATA")
    return out


def check_hue_tokens(problems, strict=False):
    """tokens.css 的 --p-hue-*：注释里的 oklch 值与实际色值是否相符，
    且每个身份色是否落在它代表的那一族里。

    身份色按主题分成两档明度（--p-hue-<族>-l / -d），
    一颗色点在浅底与在深底上该有多亮是两件事，所以浅/深各来一份取值。
    本函数核对的是**每一档**都要注释正确、族别正确——两档都不许跑偏。
    """
    css_path = os.path.join(ROOT, "assets", "css", "tokens.css")
    if not os.path.exists(css_path):
        print("（tokens.css 不存在，跳过身份色核对）")
        if strict:
            problems.append("找不到 assets/css/tokens.css：身份色核对未执行")
        return
    text = open(css_path, encoding="utf-8").read()
    pairs = re.findall(r"--p-hue-([a-z]+)(?:-([ld]))?:\s*(#[0-9A-Fa-f]{6});\s*/\*\s*oklch\(([^)]*)\)(.*?)\*/",
                       text, re.S)
    if not pairs:
        print("（tokens.css 里没找到 --p-hue-* 注释格式，跳过）")
        # 注释格式一变（/*oklch(...)*/ 少个空格、加前缀…）正则就匹配不到，
        # 11 个身份色就此无人看守——而且没有任何「必须找到多少个」的断言。
        problems.append("tokens.css 里没匹配到 --p-hue-* 注释格式：身份色核对未执行")
        return
    # 11 族 × 2 档（浅色 -l / 深色 -d）= 22 条；少一条就是有一族没分档
    if len(pairs) != 22:
        problems.append(f"身份色只匹配到 {len(pairs)} 个（应 22 个：11 族 × 浅/深两档）")
    seen = set()
    for name, tier, hexv, claim, _rest in pairs:
        L, C, H = chf.hex_to_oklch(hexv)
        nums = [float(x) for x in claim.replace("/", " ").split()]
        # C*=0 的中性色（纯白）色相无意义，只比明度与彩度
        hue_ok = (C < 0.001) or (len(nums) == 3
                                  and min(abs(H - nums[2]), 360 - abs(H - nums[2])) <= 0.6)
        ok = (len(nums) == 3
              and abs(L - nums[0]) <= 0.002
              and abs(C - nums[1]) <= 0.002
              and hue_ok)
        fam = chf.family_of(hexv)
        fam_ok = (fam == name) or (name in ("gray", "white", "black")
                                   and fam in ("gray", "white", "black"))
        label = "--p-hue-%s%s" % (name, ("-" + tier) if tier else "")
        print(f"{'✓' if ok and fam_ok else '✗'} 色系身份色 {label} {hexv}："
              f"实测 oklch({L:.3f} {C:.3f} {H:.1f})，注释 ({claim})，落在「{fam}」族")
        if not ok:
            problems.append(f"{label} 的 oklch 注释与实际不符：{hexv}")
        if not fam_ok:
            problems.append(f"{label}（{hexv}）不在自己代表的「{name}」族，"
                            f"实测落「{fam}」族")
        seen.add((name, tier))
    # 每一族的两档都必须齐全：只给一档 = 有一档没人校对
    for name in ("red", "orange", "yellow", "green", "cyan", "blue",
                 "purple", "magenta", "gray", "white", "black"):
        for tier in ("l", "d"):
            if (name, tier) not in seen:
                problems.append(f"色系身份色 --p-hue-{name}-{tier} 缺失（该族少一档明度）")


TONE_T = {
    "deep": 0.55,      # 整组 ≥60% 的色 Oklch L* ≤ 此值 → 深色
    "light": 0.78,     # 整组 ≥60% 的色 Oklch L* ≥ 此值 → 浅色
    "softC": 0.08,     # 平均 C* ≤ 此值 → 柔和（与单色页「淡」同一阈值）
    "vividC": 0.14,    # 平均 C* ≥ 此值 → 鲜艳（与单色页「艳」同一阈值）
    "softMaxC": 0.14,  # 且没有单个色 C* 超过此值（夹着艳色的不叫柔和）
}
TONE_FRAC = 0.6      # 明度档要求「整组多少比例的色」达标


def hex_of(c):
    """取一条色值的 HEX：字符串原样返回；[名称, HEX] 形态取第二项。"""
    if isinstance(c, str):
        return c
    if isinstance(c, list) and len(c) > 1 and isinstance(c[1], str):
        return c[1]
    return None


# ------------------------------------------------------------------ 基础色带
def check_base_band(data, problems):
    """「基础色」带（COLOR_BASE）必须与 data.js 对得上——否则它静默地不生效。

    背景：单色页的「推荐顺序」有一条**基础色带**——最常用的那几十个
    CSS 标准色名排在全表最前（不排的话，白 / 黑 / 灰这类最常用的颜色会按彩虹序
    掉到 1623 条的最后 200 位）。名单写在 assets/js/07-collections.js 里。

    为什么单要一条静态检查守着名单：名单写错一个字母，**页面上看不出任何异样**——
    bd 永远匹配不上，那个色照旧落在长尾里，整条「基础色带」名存实亡，
    而所有端到端测试照样绿（它们看的是「有没有报错」，不是「顺序对不对」）。
    同理，名单里若混进两个同 HEX 的名字（CSS 有 9 组这样的别名），
    顶上会并排出现两枚一模一样的 chip，看着像出了 bug。

    顺带盯住「同名同档」那条规则不是死代码：CSS_COLOR_NAMES 必须取自 DATA.css
    （data.js 里 CSS 段改名 → 这个 Set 变空 → 规则整条失效，同样静默）。
    """
    js_path = os.path.join(ROOT, "assets", "js", "07-collections.js")
    if not os.path.exists(js_path):
        problems.append("找不到 assets/js/07-collections.js——基础色带无处可查")
        return
    with open(js_path, encoding="utf-8") as f:
        raw = f.read()
    # 判据盯的是代码，注释不算（见 js_text.strip_js_comments 的说明）
    js = strip_js_comments(raw)

    m = re.search(r"const\s+COLOR_BASE\s*=\s*\[(.*?)\]\s*;", js, re.S)
    if not m:
        problems.append("assets/js/07-collections.js 里找不到 COLOR_BASE 名单"
                        "（正则没匹配上）——基础色带这一整段没人核对")
        return
    band = re.findall(r"'([^']+)'", m.group(1))

    # ① 名单非空、且有下限（整段被清空 = 基础色带名存实亡）
    if len(band) < 20:
        problems.append("基础色带只有 %d 个名字（应至少 20 个）——名单多半被清空了"
                        % len(band))

    # ② 名单里不能有重名（同名的第二个成员 bd 永远匹配不上，静默失效）
    seen = {}
    for n in band:
        seen[n] = seen.get(n, 0) + 1
    dup = sorted(n for n, c in seen.items() if c > 1)
    if dup:
        problems.append("基础色带里有重名：%s（同名的第二个成员永远匹配不上）"
                        % " / ".join(dup))

    # ③ 名单里每个名字都必须在 data.js 的 CSS 段里真的存在
    css_rows = data.get("css") or []
    css_hex = {}
    for it in css_rows:
        css_hex[it.get("name")] = it.get("hex")
    missing = [n for n in band if n not in css_hex]
    if missing:
        problems.append("基础色带里有 %d 个名字在 data.js 的 CSS 段里不存在：%s"
                        "——它们静默地不生效（bd 匹配不上），页面上看不出来"
                        % (len(missing), " / ".join(missing[:10])))

    # ④ 名单里不能有两个名字指向同一个 HEX（CSS 的 gray/grey、aqua/cyan、
    #    fuchsia/magenta 等 9 组别名）——并排两枚一模一样的 chip 像出了 bug
    byval = {}
    for n in band:
        h = css_hex.get(n)
        if h:
            byval.setdefault(h.upper(), []).append(n)
    same = [v for v in byval.values() if len(v) > 1]
    if same:
        problems.append("基础色带里有两个名字指向同一个 HEX：%s"
                        % " / ".join("、".join(g) for g in same))

    # ⑤ 「同名同档」那条规则不能是死代码：CSS_COLOR_NAMES 必须取自 DATA.css
    if not re.search(r"const\s+CSS_COLOR_NAMES\s*=\s*new Set\(\(DATA\.css", js):
        problems.append("assets/js/07-collections.js 里 CSS_COLOR_NAMES 不是取自 "
                        "DATA.css——「同名同档」这条规则可能已经失效（且静默）")

    # ⑥ 名单对了还不够，**接线**也得在：基础色带要真的参与排序。
    #    这一带是「键」bd：建表时给每条色算一个下标（进了带的排最前），
    #    比较器再拿它当首键。

    #    这两处任何一处被改掉（bd 不再赋值 / 比较器里不再看 bd），
    #    整条带就**静默失效**——名单一个字没错，页面次序却回到
    #    「白 / 黑 / 灰 垫在最后 200 位」，而上面 ①–⑤ 条全绿。
    if not re.search(r"it\.bd\s*=", js):
        problems.append("assets/js/07-collections.js 里没有给单色赋 it.bd——"
                        "基础色带的排序键没算出来（整条带静默失效）")
    if "COLOR_BASE_RANK.get(" not in js:
        problems.append("assets/js/07-collections.js 里 COLOR_BASE_RANK 没被用到——"
                        "基础色带的次序表没参与建表（整条带静默失效）")
    fm = re.search(r"function\s+colorCmp\s*\([^)]*\)\s*\{(.*?)\n\}", js, re.S)
    if not fm:
        problems.append("assets/js/07-collections.js 里找不到 colorCmp 比较器——"
                        "单色的排序键无从核对")
    elif ".bd" not in fm.group(1):
        problems.append("colorCmp 比较器里没有用到 bd——「推荐顺序」不再以"
                        "基础色带为首键（整条带静默失效）")


def tone_reference(colors):
    """站点 toneOf 的**独立参照实现**（Python 重写，与 JS 判据一一对应）。

    两份实现互为对照：任一边改了阈值、改了判据顺序、或者某一边的色值解析
    出了岔子（NaN 陷阱、空数组回落），两边就会给出不同的分档，逐条报出来。
    阈值写在上面的 TONE_T 里，与 assets/js/01-color-science.js 的 TONE_T 对齐。
    """
    ls, cs = [], []
    for c in colors:
        h = hex_of(c)
        if not h or len(h) != 7:
            continue
        L, C, _ = chf.hex_to_oklch(h)
        if not (L == L and C == C):     # NaN 检查（Python 里 nan != nan）
            continue
        ls.append(L)
        cs.append(C)
    if not ls:
        return None
    frac = lambda f: sum(1 for x in ls if f(x)) / len(ls)
    if frac(lambda x: x <= TONE_T["deep"]) >= TONE_FRAC:
        return "deep"
    if frac(lambda x: x >= TONE_T["light"]) >= TONE_FRAC:
        return "light"
    mean_c = sum(cs) / len(cs)
    if mean_c >= TONE_T["vividC"]:
        return "vivid"
    if mean_c <= TONE_T["softC"] and max(cs) <= TONE_T["softMaxC"]:
        return "soft"
    return None


TONE_NODE_SNIPPET = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const grab = (name) => {
  const i = src.indexOf('function ' + name + '(');
  let depth = 0, j = src.indexOf('{', i);
  for (let k = j; k < src.length; k++) {
    if (src[k] === '{') depth++;
    else if (src[k] === '}') { depth--; if (!depth) return src.slice(i, k + 1); }
  }
  throw new Error('function not found: ' + name);
};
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
const grabRe = (name) => {
  const i = src.indexOf('const ' + name + ' =');
  if (i < 0) throw new Error('const not found: ' + name);
  const semi = src.indexOf(';', i);
  return src.slice(i, semi + 1);
};
eval([grabRe('HEX_RE'), grabRe('HEX3_RE'), grab('hexOf'), grab('hexToRgb'),
      grab('hexToOklch'), grabConst('TONE_T'), grab('toneOf')].join('\n'));
const pals = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const out = pals.map(([n, cs]) => [n, toneOf(cs)]);
process.stdout.write(JSON.stringify(out));
"""


def site_tones(pals, strict: bool = False):
    """用 Node 跑站点真实的 toneOf()，返回 {色板名: 分档}。

    strict=True 时取不到站点实现（缺 node / 跑挂）**视为不通过**：
    默认行为是「跳过逐条比对」并照常报「全部通过」——在 CI 里那等于
    250 张色板的分档一次都没验，作业照样绿灯。"""
    tmp_js = os.path.join(ROOT, ".tmp_tone_check.js")
    tmp_json = os.path.join(ROOT, ".tmp_tone_check.json")
    try:
        with open(tmp_js, "w", encoding="utf-8") as f:
            f.write(TONE_NODE_SNIPPET)
        with open(tmp_json, "w", encoding="utf-8") as f:
            json.dump(pals, f, ensure_ascii=False)
        res = subprocess.run(
            ["node", tmp_js, os.path.join(ROOT, "assets/js/01-color-science.js"), tmp_json],
            capture_output=True, text=True, encoding="utf-8")
        if res.returncode != 0:
            print("（Node 取站点 toneOf 失败，跳过逐条比对）\n" + (res.stderr or "")[:400])
            return "STRICT_FAIL" if strict else None
        return dict(json.loads(res.stdout))
    except FileNotFoundError:
        print("（未找到 node，跳过逐条比对）")
        return "STRICT_FAIL" if strict else None
    finally:
        for p in (tmp_js, tmp_json):
            try:
                os.remove(p)
            except OSError:
                pass


def check_tone_separation(data, problems, strict: bool = False):
    """色板「色调」分档（toneOf）：站点实现 vs 本脚本参照实现，逐张对照。

    判据是 Oklch（感知量，HSL 的饱和度不是）。这里核「两份实现是否一致」——
    同一份数据、同一套阈值，JS 与 Python 各算一遍，
    任一边走偏（NaN 陷阱、判据顺序改错、阈值漂移）都会在这里现形。

    另有两道**感知量**的独立断言（不依赖任一份实现，只看数据本身）：
      · 「鲜艳」组的每张色板，平均 C* 必须 ≥ 0.14（与单色页「艳」的阈值同一套），
        且至少有一个色达到「艳」——否则「鲜艳」这个标签就是空的；
      · 「柔和」组的每张色板，平均 C* 必须 ≤ 0.08 **且没有单个色超过 0.14**
        （夹着艳色的不叫柔和）。
    """
    pals = []
    for p in data.get("curated", []):
        pals.append((p["name"], p["colors"]))
    for grp, items in (data.get("pals") or {}).items():
        for name, v in items.items():
            pals.append((name, v["c"]))
    for k, v in (data.get("ds") or {}).get("flatui", {}).items():
        pals.append(("Flat UI" if k == "default" else "Flat UI · " + k, v))
    for k, pairs in (data.get("fun") or {}).items():
        pals.append((k, ["#" + str(pr[1]).lstrip("#").upper() for pr in pairs]))
    for k, v in (data.get("comfy") or {}).items():
        pals.append((k, v))

    site = site_tones(pals, strict=strict)
    if site == "STRICT_FAIL":
        problems.append("未取到站点 toneOf 实现（缺 node 或 node 执行失败）——"
                        "逐张分档比对未执行（--strict 下视为不通过）")
        site = None
    elif not site:
        # node 跑成功了却一张都没返回：写法 `got = site.get(name) if site else ref`
        # 会让 got **冒充**参照实现，250 张色板一条没比、mism 恒为 0——
        # 这种情况直接记成问题（严格模式与非严格模式都不放过）。
        problems.append("站点 toneOf 一张都没返回（node 跑成功了但结果是空的）——"
                        "逐张分档比对未执行")
        site = None

    dist = {}
    mism = 0
    for name, colors in pals:
        ref = tone_reference(colors)
        got = site.get(name) if site is not None else ref
        if site is not None and got != ref:
            mism += 1
            if mism <= 10:
                problems.append(f"色调分档不一致：{name} 站点={got} 参照={ref}")
        dist[got or "none"] = dist.get(got or "none", 0) + 1
    if mism:
        problems.append(f"站点 toneOf 与参照实现共 {mism} 张色板分档不一致")
    print(f"· 色调分档（Oklch 判据）分布 {len(pals)} 张："
          + " · ".join(f"{k} {v}" for k, v in sorted(dist.items())))

    # 感知量断言：标签要名副其实
    groups = {"vivid": [], "soft": [], "deep": [], "light": []}
    for name, colors in pals:
        t = tone_reference(colors)
        if t not in groups:
            continue
        hexes = [h for h in (hex_of(c) for c in colors)
                 if h and h.startswith("#") and len(h) == 7]
        if not hexes:
            continue
        labs = [chf.hex_to_oklch(h) for h in hexes]
        groups[t].append((name, sum(l[1] for l in labs) / len(labs),
                          max(l[1] for l in labs)))
    for name, mean_c, max_c in groups["vivid"]:
        if mean_c < TONE_T["vividC"] - 1e-9:
            problems.append(f"「{name}」被标成鲜艳，但平均 C* 只有 {mean_c:.3f}")
        if max_c < TONE_T["vividC"] - 1e-9:
            problems.append(f"「{name}」被标成鲜艳，但没有一个色达到艳（C* ≥ {TONE_T['vividC']}）")
    for name, mean_c, max_c in groups["soft"]:
        if mean_c > TONE_T["softC"] + 1e-9:
            problems.append(f"「{name}」被标成柔和，但平均 C* 高达 {mean_c:.3f}")
        if max_c > TONE_T["softMaxC"] + 1e-9:
            problems.append(f"「{name}」被标成柔和，却夹着 C*={max_c:.3f} 的艳色——"
                            f"柔和组要求每个色都不超过 {TONE_T['softMaxC']}")
    if groups["vivid"] and groups["soft"]:
        vivid_min = min(v for _, v, _ in groups["vivid"])
        soft_max = max(v for _, v, _ in groups["soft"])
        print(f"  · 「鲜艳」组最低平均 C*={vivid_min:.3f}，"
              f"「柔和」组最高平均 C*={soft_max:.3f} → "
              + ("完全不交叠" if vivid_min > soft_max else "有交叠，分档判据要重看"))
        if vivid_min <= soft_max:
            problems.append("「鲜艳」组与「柔和」组的平均 C* 区间交叠")
    for t in ("vivid", "soft", "deep", "light"):
        if not groups[t]:
            problems.append(f"色调分档「{t}」一档都没有——判据可能失效（分布退化）")


def check_cvd_threshold(data, problems):
    """色盲安全阈值 ΔE2000 = 5 的**外部证据**核对。

    「色盲安全」是一个可以拿业界公认答案校准的指标：
      · **公认无障碍**的配色（各自作者都声明过色盲友好）应当过审：
        Okabe-Ito（Nature Methods 推荐的无障碍 8 色）、IBM 色盲安全 5、
        Tableau 色盲安全 10、seaborn colorblind（6 色版与 10 色版）；
      · **公认不安全**的配色应当不过审：matplotlib 默认 tab10 / tab20 系列
        （与 Tableau 官方合并为「tab10 · Tableau 10」等双署名条目）、
        ColorBrewer Set1 / Dark2。

    这两组的实测最差 ΔE（红/绿/蓝色盲三种模拟、severity 1.0、两两全比）分别是：
      无障碍组 5.4 ~ 11.1；不安全组 0.7 ~ 3.2 —— 两组之间是**空的**。
    阈值取 5 正好落在这段空隙里：两组判别 100% 正确。
    阈值若取 12，无障碍组 5 套全部不过审——
    站内自己推荐的 Okabe-Ito 都拿不到「色盲安全」徽标，徽标就成了摆设。
    """
    CVD_MIN_DE = 5
    pals = data.get("pals", {})
    ACCESSIBLE = ["Okabe-Ito（色盲友好·推荐）", "IBM 色盲安全 5",
                  "Tableau 色盲安全 10", "seaborn · colorblind",
                  "seaborn · colorblind6"]
    UNSAFE = ["tab10 · Tableau 10", "tab20 · Tableau 20", "tab20b · D3 category20b",
              "tab20c · D3 category20c",
              "ColorBrewer Set1", "ColorBrewer Dark2"]

    def min_de(colors):
        """三种 CVD 模拟下两两最小 ΔE2000（severity 1.0，与站点 applyVision 同口径）。"""
        norm = [c.upper() for c in colors]
        best = float("inf")
        for mode in ("protan", "deutan", "tritan"):
            sim = [chf.apply_vision(c, mode) for c in norm]
            for i in range(len(sim)):
                for j in range(i + 1, len(sim)):
                    best = min(best, chf.delta_e_cie2000(sim[i], sim[j]))
        return best

    index = {}
    for grp in pals.values():
        for name, v in grp.items():
            index[name] = v["c"]

    print(f"· 色盲阈值校准（阈值 ΔE2000 = {CVD_MIN_DE}，三类模拟 / severity 1.0 / 两两全比）：")
    checked = 0
    for label, names, want_pass in (("公认无障碍", ACCESSIBLE, True),
                                     ("公认不安全", UNSAFE, False)):
        for nm in names:
            if nm not in index:
                # 校准样本是**写死的全角名字**（含 · 与全角括号）。
                # 名字被改一个字符 → 这一条校准样本消失，而 11 条里少 1 条
                # 完全不影响结论——核心论断照样打勾。缺一条就报「未执行」。
                problems.append(f"色盲阈值校准缺样本「{nm}」（色板库里没有这个名字）——该条未执行")
                continue
            checked += 1
            m = min_de(index[nm])
            got = m >= CVD_MIN_DE
            mark = "✓" if got == want_pass else "✗"
            print(f"    {mark} {nm:<28} 最差 ΔE = {m:5.1f}  → "
                  + ("过审" if got else "不过审")
                  + f"（应为{'过审' if want_pass else '不过审'}）")
            if got != want_pass:
                problems.append(
                    f"色盲阈值 {CVD_MIN_DE} 判错「{nm}」：最差 ΔE {m:.1f}，"
                    f"应为{'过审' if want_pass else '不过审'}——阈值需重新校准")
    want_total = len(ACCESSIBLE) + len(UNSAFE)
    if checked != want_total:
        problems.append(f"色盲阈值校准只执行了 {checked}/{want_total} 条样本——校准不完整")


def _doc_sweep_numbers(text):
    """从文档里取出色系边界扫描那组数字：(当前取值, 区间下界, 区间上界)。

    两种写法都认：DESIGN.md 写「当前取值吻合 N 条、区间 L–U」，
    docs/data-sources.md 写「吻合条数在 L–U 条之间波动，当前取值 N」。
    取不到返回 None——调用方按「取不到就算问题」处理，不静默放过。
    """
    m = re.search(r"当前取值吻合\s*(\d+)\s*条、区间\s*(\d+)\s*[–—-]\s*(\d+)", text)
    if m:
        return int(m.group(1)), int(m.group(2)), int(m.group(3))
    m = re.search(r"吻合条数在\s*(\d+)\s*[–—-]\s*(\d+)\s*条之间波动，当前取值\s*(\d+)", text)
    if m:
        return int(m.group(3)), int(m.group(1)), int(m.group(2))
    return None


def check_hue_bounds_sweep(data, problems):
    """色系边界 ±12° 扫描：复算 DESIGN.md §3.2 声称的「宽平台」稳健性。

    DESIGN.md / docs/data-sources.md 两处都写着「7 个边界各自做 ±12° 扫描，
    吻合条数在 689–738 条之间波动，当前取值 723——落在一段宽平台上，不是过拟合到
    某个单点（`tools/check_taxonomy.py` 可复算）」。

    这个函数存在的意义：文档写了「可复算」，tools/ 下就必须真有代码复算——
    否则那个数字无从核对。本函数把扫描真正实现出来，文档里的数字按本函数口径实测；
    **两处文档写的那三个数还要与实测逐个对上**（对不上就报），
    否则「文档说 723、实测 711」这种漂移没人发现。

    口径（与文档描述一致）：以「名称断言的色族 vs 实测色系」的**吻合条数**为指标，
    7 个边界各自在 ±12° 内逐度扫描，记录吻合数的取值范围。
    名称断言用本脚本既有的 zh_expectation / en_expectation（单断言口径），
    语料取传统色 + xkcd + CSS 官方命名色三处——与 check_name_agreement 的 ①②③ 同源。
    （CSS 也在语料里：当前取值那 723 条 = 传统色 270 + xkcd 435 + CSS 18，
      少算 CSS 就只有 705，文档里的数字与口径就都对不上了。）
    """
    # 语料：传统色 + xkcd + CSS 官方命名色（三处都进）
    items = []
    for group, arr in data["zhongguose"].items():
        for it in arr:
            exp = zh_expectation(it["name"])
            if exp:
                items.append((it["hex"], exp))
    for group, arr in data["xkcd"].items():
        for it in arr:
            exp = en_expectation(it["name"])
            if exp:
                items.append((it["hex"], exp))
    for it in data["css"]:
        exp = en_expectation(it["name"])
        if exp:
            items.append((it["hex"], exp))

    orig = tuple(chf.HUE_BOUNDS)

    def agree(bounds):
        chf.HUE_BOUNDS = tuple(bounds)
        try:
            return sum(1 for hexv, exp in items if chf.family_of(hexv) == exp)
        finally:
            chf.HUE_BOUNDS = orig

    base = agree(orig)
    lo, hi = base, base
    for i in range(len(orig)):
        for d in range(-12, 13):
            if d == 0:
                continue
            b = list(orig)
            b[i] = orig[i] + d
            v = agree(b)
            lo, hi = min(lo, v), max(hi, v)
    # 联合最优（各边界同时在 ±12° 内取最优）：看当前值离最优点有多远
    cur = list(orig)
    improved = True
    while improved:
        improved = False
        for i in range(len(orig)):
            for d in range(-12, 13):
                b = list(cur)
                b[i] = orig[i] + d
                v = agree(b)
                if v > agree(cur):
                    cur = b
                    improved = True
    joint_best = agree(cur)

    print("· 色系边界 ±12° 扫描（指标：名称断言族 vs 实测族 的吻合条数）：")
    print(f"    当前取值 {list(orig)} → 吻合 {base} 条；单边界扫描区间 {lo}–{hi}")
    print(f"    联合最优（各边界同时在 ±12° 内取优）→ {joint_best} 条 @ {list(cur)}")
    print(f"    → 当前值落在宽平台上（区间宽度 {hi - lo} 条），非过拟合到单点")
    # 注意：断言必须是真判定——`lo` 初值就是 base、之后只做 min()，
    # 写成 `base < lo` 恒为假（假绿）。文档写着「当前值落在一段宽平台上」，故断言两条：
    #   ① 当前值必须落在扫描区间内；② 平台宽度 ≥ 20 条（否则疑似过拟合到单点）。
    if not (lo <= base <= hi):
        problems.append(f"色系边界扫描异常：当前值 {base} 不在扫描区间 {lo}–{hi} 内")
    if hi - lo < 20:
        problems.append(f"色系边界落在窄平台上（区间宽度 {hi - lo} 条），疑似过拟合到单点")
    if not items:
        problems.append("色系边界扫描语料为空——扫描未执行")
    # DESIGN.md 与 docs/data-sources.md 里那**七个边界角本身**也要与 HUE_BOUNDS 对上：
    # 角度改了文档不跟着改，读者照着文档里的角理解判据，与站点实际用的不是一回事。
    for rel in ("DESIGN.md", "docs/data-sources.md"):
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            continue
        text = open(path, encoding="utf-8").read()
        # 只在**写着边界角的那一行**里找这七个数（全文扫容易撞上别的斜杠串）。
        mm4 = None
        for ln in text.splitlines():
            if "边界角" in ln or "色相角" in ln:
                mm4 = re.search(r"(\d+(?:\s*/\s*\d+){6})", ln)
                if mm4:
                    break
        if not mm4:
            problems.append(f"{rel} 里找不到那七个边界角——这条核对没在看它")
            continue
        got_angles = [int(x) for x in re.split(r"\s*/\s*", mm4.group(1))]
        if got_angles != list(orig):
            problems.append(f"{rel} 里的边界角是 {got_angles}，代码里是 {list(orig)}")

    # 文档里那三个数要与实测逐个对上：文档写「可复算」就得真对得上。
    # 取不到数也算问题——取不到说明写法变了，这条核对等于没在看它（不许静默放过）。
    for rel in ("DESIGN.md", "docs/data-sources.md"):
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            problems.append(f"{rel} 不在了——色系边界那组数字无处可核")
            continue
        got = _doc_sweep_numbers(open(path, encoding="utf-8").read())
        if got is None:
            problems.append(f"{rel} 里找不到色系边界扫描的那组数字（当前取值 / 区间）——"
                            "这条核对没在看它")
            continue
        doc_base, doc_lo, doc_hi = got
        if (doc_base, doc_lo, doc_hi) != (base, lo, hi):
            problems.append(f"{rel} 里写的色系边界扫描数字与实测不符："
                            f"文档 当前取值 {doc_base} / 区间 {doc_lo}–{doc_hi}，"
                            f"实测 当前取值 {base} / 区间 {lo}–{hi}")


def _solids(data):
    """全库单色条目 [(名字, HEX)]：传统色 + CSS 命名色 + xkcd 命名色。"""
    out = []
    for group, arr in data["zhongguose"].items():
        for it in arr:
            out.append((it["name"], it["hex"]))
    for it in data["css"]:
        out.append((it["name"], it["hex"]))
    for group, arr in data["xkcd"].items():
        for it in arr:
            out.append((it["name"], it["hex"]))
    return out


def check_doc_color_tiers(data, problems):
    """DESIGN.md 里那两组单色数字要与实测一致。

    两组：单色明度分档（浅 / 中 / 深各多少条），以及「名字声明了族、
    本身有彩色的条目必须归那个族」的达成数。两组数都随库里增删颜色而变——
    文档不跟着改，读者照着过期数字找东西，而文档自己不会报错。

    取不到文档里那组数字也算问题：取不到说明写法变了，这条核对等于没在看它。
    """
    solids = _solids(data)
    if not solids:
        problems.append("单色语料为空——分档核对未执行")
        return
    light = mid = deep = 0
    declared = []
    for name, hexv in solids:
        L, C, _ = color_math.hex_to_oklch(hexv)
        if L >= 0.75:
            light += 1
        elif L <= 0.45:
            deep += 1
        else:
            mid += 1
        cue = chf.cue_of(name)
        if cue and C >= 0.040:
            declared.append((name, hexv, cue))
    in_family = sum(1 for n, h, cue in declared if chf.family_of(h, n) == cue)
    print(f"· 单色明度分档：浅 {light} / 中 {mid} / 深 {deep} = {len(solids)}")
    print(f"· 名字声明了族且有彩色的条目：{in_family}/{len(declared)} 归到声明的族")

    path = os.path.join(ROOT, "DESIGN.md")
    if not os.path.exists(path):
        problems.append("DESIGN.md 不在了——单色分档那两组数字无处可核")
        return
    text = open(path, encoding="utf-8").read()

    m = re.search(r"浅\s*(\d+)\s*/\s*中\s*(\d+)\s*/\s*深\s*(\d+)\s*=\s*(\d+)", text)
    if not m:
        problems.append("DESIGN.md 里找不到单色明度分档那组数字（浅 / 中 / 深 = 总数）——"
                        "这条核对没在看它")
    else:
        want = tuple(int(m.group(i)) for i in (1, 2, 3, 4))
        got = (light, mid, deep, len(solids))
        if want != got:
            problems.append("DESIGN.md 里写的单色明度分档与实测不符："
                            "文档 浅 %d / 中 %d / 深 %d = %d，实测 浅 %d / 中 %d / 深 %d = %d"
                            % (want + got))

    m = re.search(r"（当前\s*(\d+)\s*/\s*(\d+)）", text)
    if not m:
        problems.append("DESIGN.md 里找不到「名字声明族」的达成数那处（当前 N/N）——"
                        "这条核对没在看它")
    else:
        want = (int(m.group(1)), int(m.group(2)))
        got = (in_family, len(declared))
        if want != got:
            problems.append("DESIGN.md 里写的「名字声明族」达成数与实测不符："
                            "文档 %d/%d，实测 %d/%d" % (want + got))


def _seq_palette_names():
    """从 06-palettes.js 取 SEQ_PALETTES 名单（连续渐变盘）——取不到返回 None。

    取不到就返回 None 是为了让调用方**当场报出来**：名单的写法一变
    （换行、加注释、改名），这条核对必须变红，不能安静地跳过——
    跳过 = 没人看守。
    """
    path = os.path.join(ROOT, "assets", "js", "06-palettes.js")
    if not os.path.exists(path):
        return None
    src = open(path, encoding="utf-8").read()
    i = src.find("const SEQ_PALETTES = new Set([")
    if i < 0:
        return None
    j = src.find("[", i)
    depth = 0
    quote = None
    body = None
    for k in range(j, len(src)):
        c = src[k]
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
                body = src[j + 1:k]
                break
    if body is None:
        return None
    names = re.findall(r"'([^']*)'", body)
    return names or None


def check_doc_palette_numbers(data, problems):
    """DESIGN.md 与 docs/features.md 里那两组色板侧数字要与实测一致。

    两组：
      · 定性色板（分类用）多少张 = 全库色板数 − 连续渐变盘（SEQ_PALETTES）张数；
      · 场景方案多少条。

    取不到文档里那组数字也算问题——取不到说明写法变了，这条核对等于没在看它。
    """
    curated = len(data.get("curated") or [])
    std = sum(len(v) for v in (data.get("pals") or {}).values()
              if isinstance(v, (list, dict)))
    flatui = len((data.get("ds") or {}).get("flatui") or {})
    tail = flatui + len(data.get("fun") or {}) + len(data.get("comfy") or {})
    total_palettes = curated + std + tail

    seq = _seq_palette_names()
    if seq is None:
        problems.append("取不到 06-palettes.js 的 SEQ_PALETTES 名单——"
                        "定性色板那组数字没法核")
    else:
        qualitative = total_palettes - len(seq)
        print(f"· 色板：全库 {total_palettes} 张 − 连续渐变盘 {len(seq)} 张 = "
              f"定性色板 {qualitative} 张")
        path = os.path.join(ROOT, "DESIGN.md")
        text = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
        m = re.search(r"定性色板（分类用，(\d+) 张）", text)
        if not m:
            problems.append("DESIGN.md 里找不到「定性色板（分类用，N 张）」那一处——"
                            "这条核对没在看它")
        elif int(m.group(1)) != qualitative:
            problems.append("DESIGN.md 里写的定性色板张数与实测不符：文档 %s 张，实测 %d 张"
                            % (m.group(1), qualitative))

    scenes = len(data.get("schemes") or [])
    path = os.path.join(ROOT, "docs", "features.md")
    if not os.path.exists(path):
        problems.append("docs/features.md 不在了——场景方案那组数字无处可核")
        return
    text = open(path, encoding="utf-8").read()
    m = re.search(r"(\d+)\s*条场景方案", text)
    if not m:
        problems.append("docs/features.md 里找不到「N 条场景方案」那一处——"
                        "这条核对没在看它")
    elif int(m.group(1)) != scenes:
        problems.append("docs/features.md 里写的场景方案条数与实测不符：文档 %s 条，实测 %d 条"
                        % (m.group(1), scenes))


def main():
    # --strict：缺依赖 / 缺文件 / 语料为空 一律算不通过——
    # 没有它，pypinyin 没装、tokens.css 改名、色盲校准样本对不上名
    # 都会静默跳过照样绿（CI 里靠「记得装 pypinyin」兜着不可靠）。
    strict = "--strict" in sys.argv
    data, _ = data_format.load(open(os.path.join(ROOT, "data.js"), encoding="utf-8").read())
    problems = []
    check_pinyin(data, problems, strict=strict)
    check_name_agreement(data, problems)
    check_tone_separation(data, problems, strict=strict)
    check_cvd_threshold(data, problems)
    check_hue_bounds_sweep(data, problems)
    check_doc_color_tiers(data, problems)
    check_doc_palette_numbers(data, problems)
    check_claims(data, problems)
    check_hue_tokens(problems, strict=strict)
    check_base_band(data, problems)
    if problems:
        print()
        print(f"发现 {len(problems)} 个问题：")
        for p in problems[:40]:
            print("  ✗", p)
        sys.exit(1)
    print()
    print("全部通过：名称 / 拼音 / 分类吻合率 / 色调分档 / 色板断言 / 色系身份色 / 基础色带 / "
          "文档里的分档与扫描数字 均无问题")


if __name__ == "__main__":
    main()
