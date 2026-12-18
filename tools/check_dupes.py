#!/usr/bin/env python3
"""颜色查重（data.js 守门）。

为什么要有这个脚本：
站内「颜色方案」= 一组多色配色（色板 / 色阶）。同一个色集在库里出现两次，
对用户就是**两张一模一样的卡**——翻两遍都以为自己没找到、其实找的是同一个东西。
同一色集可能被多个来源署名——库里就有 8 条色板落在 4 套相同的色集上
（matplotlib 的 tab10/tab20/tab20b/tab20c 与 Tableau / D3 官方的同名色板色值逐一相等），
已合并成 4 条双署名条目。
合并靠手工做，下次上游再加一条同色集的（比如 D3 出了 category30）就又回来了——
所以要有机器守着。

查四类问题（多色方案侧）：
  1. **同色集**：两套方案的色值集合完全相同（顺序可以不同）→ 重复方案
  2. **重名**：两套方案同名 → 站内按名字索引（PAMAP / 收藏 / 分享链接），重名会互相顶掉
  3. **套内重复色**：一套方案里同一个色出现两次（官方自带重复的除外）
  4. **改名兼容表指向的现名不存在**：PAL_RENAME 折算过去的老收藏照样「查无此板」

单色侧（传统色 / CSS / xkcd）另查两类：
  5. **一个中文名指向两个色值**：同一套命名体系里，一个名字得只指一个颜色。
     xkcd 的中文名是站内自译的近义口语名（purpleish / purpley / purplish / purply pink），
     翻译时把四个不同的色压成了同一个「紫调粉」——按实测色值逐条另给名。
     跨体系重名**不算错**：传统色的名录名（米色 / 朱红）与 CSS 的通行中译
     （beige / orange）是两套权威体系，同一个词在两套体系里指不同的色是常事，
     英文侧同样如此（CSS 的 blue 与 xkcd 的 blue 是两个色）。
  6. **一个色值挂两个名字**（同体系内）：CSS 的官方别名（gray/grey、aqua/cyan）除外。

另外报一项**只提示不改判定**的：感知近似（Oklab ΔE 很小）的色板对，以及
「只差一个色」的色板对——不是重复，但用户多半会觉得眼熟，列出供人工判断
（官方色库之间这种邻近本就很多：Tailwind 的 gray / slate / zinc…）。

运行：python3 tools/check_dupes.py（发现问题则退出码 1）
      python3 tools/check_dupes.py --near     额外打印近似色板对（不进退出码）
"""
import argparse
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import color_math  # noqa: E402
from data_format import load  # noqa: E402

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

# 官方色板自带重复色的（IGV 51 色里 #CC9900 / #99CC00 各出现两次）——豁免套内重复色
DUP_EXEMPT = {"IGV 基因组浏览器 51 色"}

# CSS 的官方别名：同一个色值挂两个名字是 Web 标准本身（gray/grey、aqua/cyan…）
CSS_ALIAS_EXEMPT = {"css"}

# 感知近似色板的判据：两套方案逐色匹配后的平均 Oklab ΔE 低于此值就列出来（仅提示）
NEAR_DE = 0.02


# ------------------------------------------------- 页面可见名（从 JS 侧解析）
def parse_js_obj(src, var_name):
    """从 JS 源码里解析一个常量对象字面量 → dict。

    为什么从 JS 解析而不是在 Python 里另抄一份：
    影视主题色板（fun 系列）的**显示名**只存在于 assets/js/06-palettes.js 的
    FUN_NAME 映射里（data.js 里存的是内部 key，如 locuszoom；
    页面上显示的是 LocusZoom）。查重脚本若用 data.js 的 key 去查，
    就等于查了一套**用户看不见的名字**——页面上的可见重名会整个漏掉
    （自测里注入三处可见重名，守门脚本一路绿灯放过）。
    从 JS 解析则两处永远同源：改了 FUN_NAME，查重脚本立刻跟着变。
    """
    m = re.search(r"const\s+%s\s*=\s*\{(.*?)\}\s*;" % re.escape(var_name), src, re.S)
    if not m:
        return None
    body = m.group(1)
    # 键值对：key:'value' 或 key: 'value'（值里可能含中文与空格）
    out = {}
    for k, v in re.findall(r"([A-Za-z_$][\w$]*)\s*:\s*'([^']*)'", body):
        out[k] = v
    return out


# ---------------------------------------------------------------- 色彩数学
# 色彩数学一律走共用的那一份（tools/color_math.py）——全仓库曾有五份抄件，
# 入参域还不一样（0–255 与 0–1），改一边只有一边会被发现。


_OKLAB_CACHE = {}


def hex_to_oklab(h):
    """HEX → Oklab (L, A, B)。带缓存：全库 480 套方案两两比色时同色值会被反复换算。

    换算本身走 color_math（色彩数学只有一处真值）——本文件曾自己抄过一份
    Oklab 矩阵，改一边只有一边会被发现，两处的感知口径迟早分叉。
    """
    if h in _OKLAB_CACHE:
        return _OKLAB_CACHE[h]
    v = color_math.hex_to_oklab(h)
    _OKLAB_CACHE[h] = v
    return v


def delta_e(a, b):
    """Oklab 欧氏距离：同色 = 0。作为「感知上是不是几乎同一个色」的粗判据。"""
    A, B = hex_to_oklab(a), hex_to_oklab(b)
    return sum((x - y) ** 2 for x, y in zip(A, B)) ** 0.5


def norm(c):
    c = str(c).strip().upper()
    return c if c.startswith("#") else "#" + c


# ---------------------------------------------------------------- 数据收集
def collect(data, fun_display=None):
    """把 data.js 里所有「多色方案」摊平成两类。

    返回 (多色组合, 色阶)：页面上是两个独立的内容类型，名字空间也分开——
      · 多色组合 = 精选策展 / 标准色板库 / Flat UI / 影视主题色板 / 舒适色板
        （这些共用一个索引 PAMAP，收藏与分享链接按名字取）
      · 色阶 = colormap 色阶 + 设计系统色阶
        （设计系统色阶在页面上显示为「Tailwind · blue」这样带品牌前缀的名字，
          见 assets/js/07-collections.js 的 DS_BRANDS）
    单色（传统色 / CSS / xkcd）不是「方案」，不在此列——它们是命名色，
    同值重名是官方别名（gray/grey、aqua/cyan），不算重复方案。

    fun_display：影视主题色板的**页面可见名**映射（从 JS 侧解析，见 parse_js_obj）。
    传 None 时回落成 data.js 里的 key——那是用户看不见的名字，
    页面上的可见重名会漏掉，所以主流程必须真的传进来。
    """
    combos, ramps = [], []

    def add(bucket, src, name, colors):
        cols = [norm(c) for c in colors]
        # 门槛是 1 而不是 2：**重名**这条判据要覆盖任何条目——门槛卡在 2 时，
        # 有人往 curated 里塞一条单色色板（重名），检查脚本压根没看见它。
        # 色数下限另有 build_palettes.py 守（色板 ≥ 3 色）。
        if cols:
            bucket.append((src, name, cols))

    for p in data.get("curated", []):
        add(combos, "精选策展", p["name"], p["colors"])
    for grp, items in (data.get("pals") or {}).items():
        for name, item in items.items():
            add(combos, "标准色板库 · " + grp, name, item.get("c", []))
    # Flat UI 与影视主题色板：名字在页面上是**JS 映射后的**显示名，
    # 不是 data.js 里的 key —— 查 key 就等于查了一套用户看不见的名字，
    # 页面上的可见重名会整个漏掉（自测里抓到的假绿）。见 parse_js_obj()。
    flat_sub = {"default": "", "flattastic": "Flattastic", "aussie": "Aussie"}
    for k, v in (data.get("ds") or {}).get("flatui", {}).items():
        disp = "Flat UI" if k == "default" else "Flat UI · " + (flat_sub.get(k) or k)
        add(combos, "Flat UI", disp, v)
    for grp, items in (data.get("fun") or {}).items():
        disp = (fun_display or {}).get(grp, grp)
        add(combos, "影视主题色板 · " + grp, disp, [x[1] for x in items])
    for k, v in (data.get("comfy") or {}).items():
        cols = v if (v and isinstance(v[0], str)) else [x[1] for x in v]
        add(combos, "舒适色板", k, cols)

    for grp, items in (data.get("cmaps") or {}).items():
        for name, cols in items:
            add(ramps, "色阶 · " + grp, name, cols)
    # 设计系统色阶：显示名带品牌前缀（与页面一致），否则三个品牌的 blue 会撞名
    ds_brand = {"tw3": "Tailwind", "bs5": "Bootstrap 5", "material": "Material"}
    for grp, items in (data.get("ds") or {}).items():
        if grp == "flatui":
            continue
        brand = ds_brand.get(grp, grp)
        for name, cols in items.items():
            add(ramps, "设计系统色阶 · " + grp, brand + " · " + name, cols)
    return combos, ramps


def set_distance(a, b):
    """两套方案的平均色差（贪心匹配后取均值）。"""
    pairs = sorted((delta_e(x, y), x, y) for x in a for y in b)
    used_a, used_b, total = set(), set(), 0.0
    for d, x, y in pairs:
        if x not in used_a and y not in used_b:
            used_a.add(x)
            used_b.add(y)
            total += d
    n = len(used_a | used_b)
    return total / n if n else 0.0


# ---------------------------------------------------------------- 单色侧
def check_single_colors(data, problems):
    """单色三库（传统色 / CSS / xkcd）的命名唯一性。

    判据：**同一套命名体系内，一个中文名只对应一个色值**。
    跨体系重名不算错——传统色的名录名（米色）与 CSS 的通行中译（beige）是两套
    权威体系，同一个词在两套体系里指不同的色是常事，英文侧同样如此
    （CSS 的 blue 与 xkcd 的 blue 是两个色）。站内要守的是体系内部：
    xkcd 的中文名是自译的近义口语名（purpleish / purpley / purplish / purply pink），
    翻译时曾把四个不同的色压成同一个「紫调粉」——那是一套体系里一个名字指两个颜色。
    """
    libs = []
    # 传统色：名字本身就是中文名（没有单独的 zh 字段）
    zg = []
    for grp, items in (data.get("zhongguose") or {}).items():
        for it in items:
            zg.append((it["name"], norm(it["hex"]), it["name"]))
    libs.append(("传统色", zg, False))
    # CSS：zh 是通行中译
    css = [(it["name"], norm(it["hex"]), it.get("zh")) for it in data.get("css", [])]
    libs.append(("CSS", css, True))
    # xkcd：zh 是站内自译
    xk = []
    for grp, items in (data.get("xkcd") or {}).items():
        for it in items:
            xk.append((it["name"], norm(it["hex"]), it.get("zh")))
    libs.append(("xkcd", xk, True))

    for lib, rows, has_zh in libs:
        # ① 一个中文名指向两个色值
        byname = {}
        for name, hexv, zh in rows:
            if not zh:
                continue
            byname.setdefault(zh, set()).add(hexv)
        for zh, hexes in sorted(byname.items()):
            if len(hexes) > 1:
                problems.append("%s：一个中文名指向 %d 个色值：%s（%s）"
                                % (lib, len(hexes), zh, " ".join(sorted(hexes))))
        # ② 一个色值挂两个名字（CSS 的官方别名除外）
        byval = {}
        for name, hexv, zh in rows:
            byval.setdefault(hexv, []).append(name)
        for hexv, names in sorted(byval.items()):
            if len(names) > 1 and lib.lower() not in CSS_ALIAS_EXEMPT:
                problems.append("%s：一个色值挂了两个名字：%s（%s）"
                                % (lib, hexv, " / ".join(sorted(names))))

    # ③ **跨体系**的同名同色：同名**且同色**时，单色页上会出现两枚**逐字相同**
    # 的 chip（名字、拼音、色值、对比度全一样），用户无从分辨是哪一条。
    # 跨体系重名本身不算错（CSS 的 blue 与 xkcd 的 blue 是两个色）。

    # CSS 的 aqua/cyan 是官方别名（同一体系内，已由 ② 豁免），但 CSS 的 cyan
    # 与 xkcd 的 cyan 同为 #00FFFF 时就该另给中文名（xkcd 译作「纯青」）。
    cross = {}
    for lib, rows, _ in libs:
        for name, hexv, zh in rows:
            if zh:
                cross.setdefault((zh, hexv), []).append("%s/%s" % (lib, name))
    for (zh, hexv), entries in sorted(cross.items()):
        if len({e.split("/")[0] for e in entries}) > 1:
            problems.append("跨体系同名同色：%s（%s）——页面上是两枚一模一样的 chip：%s"
                            % (zh, hexv, " / ".join(entries)))
    return sum(len(rows) for _, rows, _ in libs)


# ---------------------------------------------------------------- 主流程
def main():
    ap = argparse.ArgumentParser(description="颜色查重")
    ap.add_argument("--near", action="store_true",
                    help="额外打印感知近似（ΔE 小）与只差一个色的色板对，仅提示不影响退出码")
    ap.add_argument("--data", default=os.path.join(ROOT, "data.js"),
                    help="要核对的数据文件（默认 data.js；自测时指向临时文件）")
    ap.add_argument("--rename", default=os.path.join(ROOT, "assets", "js", "02-store.js"),
                    help="改名兼容表所在文件（默认 assets/js/02-store.js）")
    ap.add_argument("--js", default=os.path.join(ROOT, "assets", "js", "06-palettes.js"),
                    help="页面可见名映射所在文件（默认 assets/js/06-palettes.js）")
    ap.add_argument("--palettes", default=os.path.join(ROOT, "tools", "build_palettes.py"),
                    help="生成侧改名表所在文件（默认 tools/build_palettes.py）")
    args = ap.parse_args()

    data, _ = load(io.open(args.data, encoding="utf-8").read())
    # 页面可见名：从 JS 侧解析 FUN_NAME（影视主题色板的显示名）。
    # 解析不到、或解析到但**没覆盖全**都必须报出来——那两种情况下脚本回落成
    # data.js 的 key，等于查了一套用户看不见的名字，可见重名会整个漏掉。
    problems = []
    fun_display = None
    try:
        js_src = io.open(args.js, encoding="utf-8").read()
        fun_display = parse_js_obj(js_src, "FUN_NAME")
    except OSError as e:
        problems.append("读不到页面可见名映射文件：%s——可见重名判据未执行" % e)
    if fun_display is None:
        problems.append("页面可见名映射 FUN_NAME 未解析到（%s）——可见重名判据未执行"
                        % os.path.relpath(args.js, ROOT))
    else:
        missing = [g for g in (data.get("fun") or {}) if g not in fun_display]
        if missing:
            problems.append("页面可见名映射 FUN_NAME 缺少条目：%s——这几组回落成 "
                            "data.js 的内部 key，可见重名判据没在看它们"
                            % "、".join(sorted(missing)))

    # 段键缺失时 collect() 会安静地少收一批（它全用 data.get()），
    # 于是「同色集 / 重名 / 套内重复色」三条判据少了一整片语料却照样报绿。
    # 这里先把「该有的段」点名，再核收集到的条数下限。
    for seg in ("curated", "pals", "ds", "fun", "comfy", "cmaps"):
        if not data.get(seg):
            problems.append("data.js 缺 %s 段（或该段为空）——查重少了一整片语料" % seg)

    combos, ramps = collect(data, fun_display)
    # 语料下限：少于此说明有一整段没被收集到
    if len(combos) + len(ramps) < 400:
        problems.append("只收集到 %d 套方案（多色 %d + 色阶 %d）——语料下限 400，"
                        "少于此说明有一整段没被收集到" % (len(combos) + len(ramps), len(combos), len(ramps)))

    # ---- 1. 同色集 ----
    buckets = {}
    for src, name, cols in combos + ramps:
        buckets.setdefault(tuple(sorted(set(cols))), []).append((src, name))
    dup_sets = {k: v for k, v in buckets.items() if len(v) > 1}
    for key, lst in sorted(dup_sets.items(), key=lambda kv: kv[1][0][1]):
        problems.append("同色集重复：" + " ≡ ".join("%s / %s" % (s, n) for s, n in lst))

    # ---- 2. 重名（按页面的两个名字空间分别查） ----
    for label, group in (("多色组合", combos), ("色阶", ramps)):
        byname = {}
        for src, name, cols in group:
            byname.setdefault(name, []).append(src)
        for name, srcs in sorted(byname.items()):
            if len(srcs) > 1:
                problems.append("%s重名：%s（%s）" % (label, name, " / ".join(srcs)))

    # ---- 3. 套内重复色 ----
    #     循环型色阶的首尾两格本来就同色（环要闭上），不是重复色。
    cyc = {n for n, t in (data.get("cmapTypes") or {}).items() if t == "cyc"}
    for src, name, cols in combos + ramps:
        if len(set(cols)) == len(cols) or name in DUP_EXEMPT:
            continue
        dup = sorted({c for c in cols if cols.count(c) > 1})
        if name in cyc and cols[0] == cols[-1] and set(dup) == {cols[0]}:
            continue    # 循环色阶首尾同色：设计如此
        problems.append("套内重复色：%s / %s（%s）" % (src, name, " ".join(dup)))

    # ---- 4. 改名兼容表指向的现名必须真的在库里 ----
    rename_src = io.open(args.rename, encoding="utf-8").read()
    rename = dict(re.findall(r"PAL_RENAME\['([^']+)'\]\s*=\s*'([^']+)'", rename_src))
    # 解析出的条数要与源码里的赋值处数一致：兼容表换了写法（双引号 / 换一种
    # 赋值形态）时正则会**一条都匹配不到**，这条判据从未执行，脚本仍绿。
    # 数的是**赋值处**（PAL_RENAME['旧'] = ...），不是出现处（还有 __proto__）。
    n_decl = len(re.findall(r"PAL_RENAME\[\s*'[^']*'\s*\]\s*=", rename_src))
    if len(rename) != n_decl:
        problems.append("改名兼容表只解析到 %d 条，源码里有 %d 处 PAL_RENAME[...] 赋值——"
                        "解析口径与源码对不上，这条判据没在看它" % (len(rename), n_decl))
    if "PAL_RENAME" not in rename_src:
        problems.append("改名兼容表所在文件里没有 PAL_RENAME——这条判据没在看它")
    all_names = {name for _, name, _ in combos}
    for old, new in sorted(rename.items()):
        if new not in all_names:
            problems.append("改名兼容表指向不存在的色板：%s → %s" % (old, new))
        # 旧名不该还是库里现役的色板名：哪天有人加了一张正好叫「Tableau 10」
        # 的色板，canonPal('Tableau 10') 就会把它劫持到别处——那张色板在自己的
        # 名字下再也够不着，而收藏与分享链接全都指向了另一张卡。
        if old in all_names:
            problems.append("改名兼容表指向的名字库里已经有了：%s（改名后旧名不该还在库里）" % old)

    # ---- 4b. 色阶改名兼容表（RAMP_RENAME）同样要指向库里的现名 ----
    # 色阶名也是会外发的持久化标识（收藏存 {cmap: 名}、分享链接带 #cm=名），
    # 折算目标不存在 → 老收藏与老链接里的那条色阶「查无此条」，悄悄消失。
    ramp_rename = dict(re.findall(r"RAMP_RENAME\['([^']+)'\]\s*=\s*'([^']+)'", rename_src))
    n_ramp_decl = len(re.findall(r"RAMP_RENAME\[\s*'[^']*'\s*\]\s*=", rename_src))
    if len(ramp_rename) != n_ramp_decl:
        problems.append("色阶改名兼容表只解析到 %d 条，源码里有 %d 处 RAMP_RENAME[...] 赋值——"
                        "解析口径与源码对不上，这条判据没在看它" % (len(ramp_rename), n_ramp_decl))
    if "RAMP_RENAME" not in rename_src:
        problems.append("改名兼容表所在文件里没有 RAMP_RENAME——色阶改名这条判据没在看它")
    all_ramp_names = {name for _, name, _ in ramps}
    for old, new in sorted(ramp_rename.items()):
        if new not in all_ramp_names:
            problems.append("色阶改名兼容表指向不存在的色阶：%s → %s" % (old, new))
        if old in all_ramp_names:
            problems.append("色阶改名兼容表指向的名字库里已经有了：%s（改名后旧名不该还在库里）" % old)

    # ---- 4c. **生成侧**的改名表必须在前端折算表里同步登记 ----
    # 改名在本项目里是**两张表**：生成侧（build_palettes.py 的
    # DUAL_CREDIT_OLD_NAMES / CMO_RENAME）决定 data.js 里叫什么。

    # 前端（02-store.js 的 PAL_RENAME / RAMP_RENAME）决定旧名折算成什么。
    # 两张表**必须成对**：只改生成侧 → data.js 里换成了新名，而老收藏与老分享链接
    # 里的旧名折算不到新名 → 那条收藏在收藏页与预览里「查无此物」。

    # 口径：生成侧的每一条，前端必须有**同名同目标**的一条；前端多出来的不算错。
    py_src = io.open(args.palettes, encoding="utf-8").read()
    dual_old = dict(re.findall(r"^\s*\"([^\"]+)\":\s*\"([^\"]+)\",?\s*$",
                                py_src.split("DUAL_CREDIT_OLD_NAMES = {", 1)[-1].split("}", 1)[0],
                                re.M))
    cmo_rename = dict(re.findall(r"\"([^\"]+)\":\s*\"([^\"]+)\"",
                                 py_src.split("CMO_RENAME = {", 1)[-1].split("}", 1)[0]))
    if "DUAL_CREDIT_OLD_NAMES" not in py_src:
        problems.append("生成侧找不到 DUAL_CREDIT_OLD_NAMES——色板改名这条判据没在看它")
    if "CMO_RENAME" not in py_src:
        problems.append("生成侧找不到 CMO_RENAME——色阶改名这条判据没在看它")
    # 解析条数要与源码里的条目数一致：表换了写法（少一个等号、引号换成单引号）
    # 时正则会**一条都匹配不到**，上面两条判据从未执行，脚本仍绿。
    # 口径与前端那两张表（PAL_RENAME / RAMP_RENAME）一致。
    for label, table, name in (("色板", dual_old, "DUAL_CREDIT_OLD_NAMES"),
                               ("色阶", cmo_rename, "CMO_RENAME")):
        n_decl = len(re.findall(r"\"[^\"]+\"\s*:\s*\"[^\"]+\"",
                                py_src.split(name + " = {", 1)[-1].split("}", 1)[0]))
        if len(table) != n_decl:
            problems.append("生成侧的 %s 只解析到 %d 条，源码里有 %d 条——"
                            "解析口径与源码对不上，这条判据没在看它" % (name, len(table), n_decl))
    for old, new in sorted(dual_old.items()):
        if old not in rename:
            problems.append("生成侧改了名、前端没登记折算：色板「%s」→「%s」"
                            "（前端 PAL_RENAME 里没有这一条，老收藏与老链接会查无此板）" % (old, new))
        elif rename[old] != new:
            problems.append("改名折算两端指向不一致：色板「%s」生成侧→%s，前端→%s"
                            % (old, new, rename[old]))
    for old, new in sorted(cmo_rename.items()):
        if old not in ramp_rename:
            problems.append("生成侧改了名、前端没登记折算：色阶「%s」→「%s」"
                            "（前端 RAMP_RENAME 里没有这一条，老收藏与老链接会查无此条阶）" % (old, new))
        elif ramp_rename[old] != new:
            problems.append("改名折算两端指向不一致：色阶「%s」生成侧→%s，前端→%s"
                            % (old, new, ramp_rename[old]))

    # ---- 5. 单色三库的命名唯一性 ----
    n_single = check_single_colors(data, problems)

    # ---- 6. 感知近似 / 只差一个色（仅提示） ----
    near = []
    near_one = []
    for i in range(len(combos)):
        s1, n1, c1 = combos[i]
        set1 = set(c1)
        for j in range(i + 1, len(combos)):
            s2, n2, c2 = combos[j]
            if len(c1) != len(c2):
                continue
            d = set_distance(c1, c2)
            if d < NEAR_DE:
                near.append((d, s1, n1, s2, n2))
            # 只差一个色：形如「同套色板的 N 类 / N+1 类」——不是重复，但值得看一眼
            set2 = set(c2)
            diff = set1 ^ set2
            if len(diff) == 1 and len(set1) == len(set2):
                near_one.append((s1, n1, s2, n2, sorted(diff)[0]))

    print("共 %d 套颜色方案（多色组合 %d + 色阶 %d）+ %d 个单色"
          % (len(combos) + len(ramps), len(combos), len(ramps), n_single))
    if problems:
        print("发现 %d 个问题：" % len(problems))
        for p in problems:
            print("  ✗", p)
    else:
        print("✓ 无重复色集、无重名、无套内重复色、单色命名无歧义")
    if args.near:
        print("感知近似色板对（ΔE_avg < %.2f，仅提示——官方色库之间本就有很多邻近）：%d 对"
              % (NEAR_DE, len(near)))
        for d, s1, n1, s2, n2 in sorted(near)[:30]:
            print("  ΔE_avg=%.4f  %s/%s  ≈  %s/%s" % (d, s1, n1, s2, n2))
        print("只差一个色的色板对：%d 对" % len(near_one))
        for s1, n1, s2, n2, d in near_one[:30]:
            print("  %s/%s  ≈  %s/%s  （差 %s）" % (s1, n1, s2, n2, d))
    if problems:
        sys.exit(1)
    print("✓ 通过")


if __name__ == "__main__":
    main()
