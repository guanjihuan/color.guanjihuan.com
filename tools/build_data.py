#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GUAN 学术配色指南 — 数据构建与核对脚本

用法（在仓库根目录执行）：
    python3 tools/build_data.py --check            # 核对 CSS4 / xkcd / HEX 合法性（不改文件）
    python3 tools/build_data.py --sample-cmaps     # 用本机 matplotlib 重采 64 条 colormap → 11 色标，回写 data.js
    python3 tools/build_data.py --sync-matplotlib  # 检查 matplotlib 默认色是否与 tab10/tab20 有出入

依赖：matplotlib、numpy（仅 --sample-cmaps / --sync-matplotlib 需要）。
仅标准库的 --check 模式可在任何环境运行。

data.js 的写回策略与格式（缩进 / 文件头注释）统一放在 tools/data_format.py，
两个构建脚本共用一份，避免两处各写一遍格式规则而走样。
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import data_format  # noqa: E402  （与 build_palettes.py 共用格式规则）

# Windows 控制台默认 GBK，输出 ✓/✗ 会抛 UnicodeEncodeError——
# 核对逻辑明明全过了，却在校验通过那一行崩掉。
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parent.parent
DATA_JS = ROOT / "data.js"

CMAP_GROUPS = {
    "感知均匀（推荐）": ["viridis", "plasma", "inferno", "magma", "cividis"],
    # 发散型： coolwarm/RdBu/bwr/seismic 四条对称红蓝起步，再按红绿/蓝棕/紫绿等色相对比排列
    "发散型（正负对比）": ["coolwarm", "RdBu", "bwr", "seismic", "RdYlBu", "RdYlGn",
                  "Spectral", "BrBG", "PiYG", "PRGn", "PuOr", "RdGy"],
    # 单色渐变：按色相族归拢 —— 蓝系、紫系、绿系、黄绿/黄、橙红系、灰
    "单色渐变": ["Blues", "PuBu", "PuBuGn", "BuPu", "Purples", "RdPu", "PuRd",
             "Greens", "BuGn", "GnBu", "YlGnBu", "YlGn",
             "Oranges", "YlOrBr", "OrRd", "YlOrRd", "Reds", "Greys"],
    # 经典/传统：jet 一族 + 地形/地球 + 老式绘图包风格
    "经典/传统": ["jet", "hsv", "rainbow", "gist_rainbow", "terrain", "ocean",
             "gist_earth", "gist_stern", "gnuplot", "CMRmap", "cubehelix", "brg"],
    # 循环型（首尾相接）：matplotlib 官方的 Cyclic 组只有三条——
    # twilight / twilight_shifted / hsv；hsv 按「明度非单调＝彩虹型」的本站判据
    # 收在「经典/传统」组，剩两条**真正首尾同色、适合周期性量**的循环色阶。
    "循环型（首尾相接）": ["twilight", "twilight_shifted"],
    # 其他常用：热度图一族、冷暖对、四季、单名色；不收 tab10/tab20（分类色在精选页，不属渐变）
    # turbo 归这里而不是「感知均匀」组——它明度非单调（中段亮两端暗）是彩虹型，
    # cool 的 L* 91→54→60 U 形鼓包同理；pink 与 gist_heat 属官方 Sequential (2) 组。
    "其他常用": ["hot", "afmhot", "copper", "bone", "cool", "spring", "summer", "autumn",
             "winter", "Wistia", "pink", "pink_r", "gray", "turbo", "gist_heat"],
}


def load_data() -> dict:
    """读 data.js → (数据字典, 原文)。格式规则见 tools/data_format.py。"""
    try:
        return data_format.load(DATA_JS.read_text(encoding="utf-8"))
    except ValueError as e:
        sys.exit(str(e))


def write_data(data: dict) -> None:
    """整份写回 data.js（格式与文件头注释统一由 data_format 提供）。"""
    n = data_format.write(DATA_JS, data)
    print(f"已回写 {DATA_JS}（{n//1024} KB）")


# ---------------------------------------------------------------- --check
HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _norm_ds(d: dict) -> dict:
    """ds 段摊平成 {设计系统: {色板名: [色值, …]}}，色值统一大写。

    这一层归一化是「锁定快照真能锁住色值」的前提：ds 是两级字典，
    比一级时迭代到的是色板**名**而不是色值，改色值比不出来。
    """
    out = {}
    for sys_name, pals in d.items():
        out[sys_name] = {p_name: [str(c).upper() for c in cols]
                          for p_name, cols in pals.items()}
    return out


def _norm_comfy(d: dict) -> dict:
    """comfy 段的色值有两种形态：整条 [色值, …] 与 [标签, 裸HEX] 对。

    两种都摊平成可比的字符串——只认其中一种的话，另一种的色值就没人守。
    """
    out = {}
    for name, cols in d.items():
        norm = []
        for c in cols:
            if isinstance(c, (list, tuple)):
                norm.append([str(x).upper() for x in c])
            else:
                norm.append(str(c).upper())
        out[name] = norm
    return out


def _diff_ds(a, b, limit: int = 4) -> str:
    """两段快照的差异摘要（人类可读）。ds 比两级，其余比一层。"""
    if isinstance(a, dict):
        keys = sorted(set(a) | set(b))
        parts = []
        for k in keys:
            if k not in a:
                parts.append(f"快照里多出 {k}")
            elif k not in b:
                parts.append(f"data.js 里多出 {k}")
            elif isinstance(a[k], dict):
                for k2 in sorted(set(a[k]) | set(b[k])):
                    if a[k].get(k2) != b[k].get(k2):
                        parts.append(f"{k}/{k2} 的色值变了")
            elif a[k] != b[k]:
                parts.append(f"{k} 的色值变了")
            if len(parts) >= limit:
                break
        return "；".join(parts[:limit]) if parts else "结构相同但内容不同"
    only_a = [x for x in a if x not in b]
    only_b = [x for x in b if x not in a]
    bits = []
    if only_a:
        bits.append("data.js 多出 %s" % only_a[:limit])
    if only_b:
        bits.append("快照里多出 %s" % only_b[:limit])
    return "；".join(bits) if bits else "顺序或内容不同"


def check(strict: bool = False):
    problems = []
    try:
        data, _ = data_format.load(DATA_JS.read_text(encoding="utf-8"))
    except ValueError as e:
        # 重复的 JSON 键 / 格式不符：直接报出来并失败。
        # 重复键 = 同名键后者覆盖前者 = 那一段数据在**重建写回时真的被删掉**，
        # 而解析不报错、页面照常渲染。
        print(f"✗ {e}")
        # 注意：这里必须 sys.exit 而不是 return 1——check() 的返回值**没人接**
        # （main() 里直接丢弃），return 1 等于退出码 0，是个「报错了却算通过」的空跑。
        sys.exit(1)

    # 1. 全库 HEX 合法性（fun 系列约定存裸 HEX 无 #，单独校验）
    def walk(obj, path):
        if isinstance(obj, str):
            if obj.startswith("#") and not HEX_RE.match(obj):
                problems.append(f"{path}: 非法 HEX '{obj}'")
        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                walk(v, f"{path}[{i}]")
        elif isinstance(obj, dict):
            for k, v in obj.items():
                walk(v, f"{path}.{k}")

    walk(data, "DATA")

    # fun 系列（影视/机构主题色板）：[[label, 裸HEX], …]，无 # 前缀
    BARE_HEX_RE = re.compile(r"^[0-9A-Fa-f]{6}$")
    for fam, pairs in data.get("fun", {}).items():
        for i, pr in enumerate(pairs):
            if not (isinstance(pr, list) and len(pr) == 2 and BARE_HEX_RE.match(str(pr[1]))):
                problems.append(f"fun.{fam}[{i}]: 应为 [名称, 6位裸HEX]（无 #），得到 {pr!r}")

    # 2. CSS4 与 matplotlib 官方逐色核对（可选，无 matplotlib 时跳过）
    try:
        import matplotlib.colors as mcolors
        css4 = {name.upper(): c.upper() for name, c in mcolors.CSS4_COLORS.items()}
        ours = {it["name"].upper(): it["hex"].upper() for it in data["css"]}
        for name, hexv in css4.items():
            if name not in ours:
                problems.append(f"css 缺失: {name} {hexv}")
            elif ours[name] != hexv:
                problems.append(f"css 不一致: {name} ours={ours[name]} official={hexv}")
        for name, hexv in ours.items():
            if name not in css4:
                problems.append(f"css 多余: {name} {hexv}")
        xkcd = {name.replace("xkcd:", "").strip().upper(): c.upper()
                for name, c in mcolors.XKCD_COLORS.items()}
        ours_x = {it["name"].upper(): it["hex"].upper()
                  for arr in data["xkcd"].values() for it in arr}
        missing = set(xkcd) - set(ours_x)
        if missing:
            problems.append(f"xkcd 缺失 {len(missing)} 个，如: {sorted(missing)[:5]}")
        extra = set(ours_x) - set(xkcd)
        if extra:
            problems.append(f"xkcd 多余 {len(extra)} 个，如: {sorted(extra)[:5]}")
        for name in set(xkcd) & set(ours_x):
            if xkcd[name] != ours_x[name]:
                problems.append(f"xkcd 不一致: {name} ours={ours_x[name]} official={xkcd[name]}")
    except ImportError:
        # 注意：--strict 下缺库也算不通过。CI 里必须带这个开关——
        # 否则「没装 matplotlib」与「核对通过」输出一样，148 个 CSS4 色与
        # 949 个 xkcd 色的官方一致性一条都没比。
        if strict:
            print("✗ 未安装 matplotlib：无法与官方核对 CSS4 / xkcd（--strict 下视为不通过）")
            print("  安装：pip install matplotlib==3.11.0")
            sys.exit(1)
        print("（未安装 matplotlib，跳过 CSS4/xkcd 官方核对）")

    # 3. 精选配色：无重复色名、无重复 HEX、色数 ≥ 4
    names = [p["name"] for p in data["curated"]]
    dup = {n for n in names if names.count(n) > 1}
    if dup:
        problems.append(f"精选配色重名: {dup}")
    for p in data["curated"]:
        if len(p["colors"]) < 4:
            problems.append(f"精选 '{p['name']}' 色数 < 4")
        if len(set(c.upper() for c in p["colors"])) != len(p["colors"]):
            problems.append(f"精选 '{p['name']}' 有重复颜色")
        for c in p["colors"]:
            if not HEX_RE.match(c):
                problems.append(f"精选 '{p['name']}' 非法 HEX '{c}'")

    # 4. colormap 采样条数 = 11
    for grp, entries in data["cmaps"].items():
        for name, vals in entries:
            if len(vals) != 11:
                problems.append(f"cmap {name}: 采样 {len(vals)} 个（应 11）")

    # 4b. 中国传统色：与仓库内的锁定快照比对。这一段没有官方表可比对
    #     （上游 zhongguose.com 已是 Flash 页面，今天抓不到），所以用
    #     tools/data/zhongguose_source.json 存一份锁定快照（改动须显式同步）。
    snap_path = ROOT / "tools" / "data" / "zhongguose_source.json"
    if snap_path.exists():
        snap = json.loads(snap_path.read_text(encoding="utf-8"))
        snap_rows = {(r["name"], r["hex"].upper(), r.get("pinyin", "")) for r in snap["colors"]}
        live_rows = set()
        for grp, entries in (data.get("zhongguose") or {}).items():
            for it in entries:
                live_rows.add((it["name"], it["hex"].upper(), it.get("pinyin", "")))
        only_live = live_rows - snap_rows
        only_snap = snap_rows - live_rows
        for name, hexv, py in sorted(only_live)[:10]:
            problems.append(f"传统色 {name} {hexv} 不在锁定快照里（改了就同步 tools/data/zhongguose_source.json）")
        for name, hexv, py in sorted(only_snap)[:10]:
            problems.append(f"锁定快照里的 {name} {hexv} 在 data.js 中不见了")
        if len(only_live) > 10 or len(only_snap) > 10:
            problems.append(f"传统色与锁定快照差异过大：新增 {len(only_live)} / 丢失 {len(only_snap)}")
    else:
        # 与上面同理：快照文件没进版本库时，这道核对在 CI 里等于没跑。
        if strict:
            problems.append("未找到 tools/data/zhongguose_source.json："
                            "传统色锁定快照比对无法执行（--strict 下视为不通过）")
        else:
            print("（未找到 tools/data/zhongguose_source.json，跳过传统色快照比对）")

    # 4c. 设计系统 / 主题色板：官方锚点 + 锁定快照。ds 段每族 500 档是官方
    #     公布的字面量 → 与 tools/data/official_palette_anchors.json 逐条核对；
    #     fun / comfy 段没有权威源 → 用锁定快照冻结。
    anchors_path = ROOT / "tools" / "data" / "official_palette_anchors.json"
    if anchors_path.exists():
        anchors = json.loads(anchors_path.read_text(encoding="utf-8"))
        ds = data.get("ds") or {}
        # 每族的 500 档索引：Bootstrap 9 档（索引 4），Material 10 档（索引 5），
        # Tailwind 11 档（索引 5）——档位不同，索引也不同（见锚点文件 steps 字段）。
        idx = {"bs5": 4, "material": 5, "tw3": 5}
        # 注意：夹具**为空**时，这整段核对等于没跑（下面的循环体一次都不执行），
        # 而 --strict 只校验「文件在不在」，不校验「内容在不在」——
        # 夹具空 = 不通过。
        for key, what in (("anchors", "设计系统色板的官方 500 档锚点"),
                          ("fun", "社区调色板的官方值")):
            if not (anchors.get(key) or {}):
                problems.append("official_palette_anchors.json 的 %s 段是空的——%s一条都没比对"
                                "（夹具空了，这道核对等于没跑）" % (key, what))
        for lib, table in (anchors.get("anchors") or {}).items():
            if lib == "flatui":
                for pal, exp in table.items():
                    got = (ds.get("flatui") or {}).get(pal)
                    if got is None:
                        problems.append(f"ds.flatui.{pal} 不在 data.js 里")
                    elif [x.upper() for x in got] != [x.upper() for x in exp]:
                        problems.append(f"ds.flatui.{pal} 与官方不一致：ours={got} official={exp}")
                continue
            for pal, exp in table.items():
                scale = (ds.get(lib) or {}).get(pal)
                if not scale:
                    problems.append(f"ds.{lib}.{pal} 不在 data.js 里")
                    continue
                i = idx.get(lib, 5)
                if len(scale) <= i:
                    problems.append(f"ds.{lib}.{pal} 只有 {len(scale)} 档，取不到 500 档")
                    continue
                if scale[i].upper() != exp.upper():
                    problems.append(f"ds.{lib}.{pal} 的 500 档与官方不一致："
                                    f"ours={scale[i]} official={exp}")
        for fam, table in (anchors.get("fun") or {}).items():
            pairs = (data.get("fun") or {}).get(fam)
            if not pairs:
                problems.append(f"fun.{fam} 不在 data.js 里")
                continue
            have = {str(p[0]): str(p[1]).upper().lstrip("#") for p in pairs}
            for label, exp in table.items():
                if label not in have:
                    problems.append(f"fun.{fam} 缺 {label}")
                elif have[label] != exp.upper().lstrip("#"):
                    problems.append(f"fun.{fam}.{label} 与官方不一致："
                                    f"ours=#{have[label]} official={exp}")
    else:
        # 与上面同理：锚点文件没进版本库时，这道核对在 CI 里等于没跑，
        # --strict 下必须视为不通过。
        if strict:
            problems.append("未找到 tools/data/official_palette_anchors.json："
                            "官方色板锚点比对无法执行（--strict 下视为不通过）")
        else:
            print("（未找到 tools/data/official_palette_anchors.json，跳过官方锚点核对）")

    snap2_path = ROOT / "tools" / "data" / "theme_palettes_source.json"
    if snap2_path.exists():
        snap2 = json.loads(snap2_path.read_text(encoding="utf-8"))
        for seg in ("ds", "fun", "comfy"):
            live = data.get(seg)
            frozen = snap2.get(seg)
            # 缺段 = 报出来（continue 会让该段的锁定比对整段蒸发）。
            if live is None:
                problems.append("data.js 缺 %s 段——锁定快照无法比对" % seg)
                continue
            if frozen is None:
                problems.append("theme_palettes_source.json 缺 %s 段——该段的锁定比对无法执行" % seg)
                continue
            if seg == "fun":
                # fun 存的是 [标签, 裸HEX] 对，顺序有意义（色板顺序即用途顺序）
                a = [[str(x[0]), str(x[1]).upper()] for x in live]
                b = [[str(x[0]), str(x[1]).upper()] for x in frozen]
            elif seg == "ds":
                # ds 是**两级**字典 {设计系统: {色板名: [色值, …]}}——比一级的话
                # 迭代到的是色板**名**而不是色值，改掉一个色值这条核对照样绿。
                a = _norm_ds(live)
                b = _norm_ds(frozen)
            else:
                # comfy 的色值有两种形态：整条 [色值, …] 与 [标签, 裸HEX] 对。
                # 两种都摊平成可比的字符串，别让其中一种悄悄不比。
                a = _norm_comfy(live)
                b = _norm_comfy(frozen)
            if a != b:
                problems.append(f"{seg} 段与锁定快照不一致（{_diff_ds(a, b)}）——改动请同步 "
                                f"tools/data/theme_palettes_source.json")
    else:
        # 同上：ds / fun / comfy 三段的冻结快照没了，这三段就没人守。
        if strict:
            problems.append("未找到 tools/data/theme_palettes_source.json："
                            "主题色板快照比对无法执行（--strict 下视为不通过）")
        else:
            print("（未找到 tools/data/theme_palettes_source.json，跳过主题色板快照比对）")

    # 5. 全站色板名必须唯一。站内 PAL_META / SCENE_OF_PAL / PAMAP 全都按**名字**做键，
    #    重名会让两个色板共用一份元数据——表现是「徽标说 N 条、屏幕上筛出 M 条」。
    #    fun 系列的名字来自 JS 侧的 FUN_NAME 映射（不在 data.js 里），那边另有断言。
    def palette_names():
        out = []
        for p in data.get("curated", []):
            out.append(("curated", p.get("name", "")))
        for grp, items in (data.get("pals") or {}).items():
            for name in items:
                out.append((f"pals[{grp}]", name))
        for k in (data.get("ds", {}).get("flatui") or {}):
            out.append(("ds.flatui", "Flat UI" if k == "default" else f"Flat UI · {k}"))
        for k in (data.get("comfy") or {}):
            out.append(("comfy", k))
        return out

    by_name = {}
    for src, nm in palette_names():
        if not nm:
            problems.append(f"{src}: 色板名为空")
            continue
        by_name.setdefault(nm, []).append(src)
    for nm, srcs in by_name.items():
        if len(srcs) > 1:
            problems.append(f"色板重名 '{nm}'：{'、'.join(srcs)}")

    if problems:
        print(f"发现 {len(problems)} 个问题：")
        for p in problems:
            print("  ✗", p)
        sys.exit(1)
    print("✓ 核对通过：HEX 全部合法，CSS4/xkcd 与 matplotlib 官方一致（若已核对），无重复/缺失")


# ---------------------------------------------------------- --sample-cmaps
def sample_cmaps():
    try:
        import matplotlib
        import matplotlib.pyplot as plt  # noqa: F401
        from matplotlib import colormaps
    except ImportError:
        sys.exit("需要 matplotlib：pip install matplotlib")
    data, _ = load_data()
    seen = set()
    cmaps = {}
    skipped = []          # 本机 matplotlib 缺的名字（见下面的回写闸）
    for grp, names in CMAP_GROUPS.items():
        entries = []
        for name in names:
            if name in seen:
                continue
            seen.add(name)
            if name not in colormaps:
                print(f"  （跳过：本机 matplotlib 无 '{name}'）")
                skipped.append(name)
                continue
            vals = [matplotlib.colors.to_hex(colormaps[name](i / 10)).upper()
                    for i in range(11)]
            entries.append([name, vals])
        if entries:
            cmaps[grp] = entries

    n = sum(len(v) for v in cmaps.values())
    print(f"采样 {n} 条 colormap × 11 色标")
    # 只更新本脚本负责的那几组（CMAP_GROUPS），其余组原样保留：
    # 整体替换会抹掉 build_palettes.py --cmaps 加进来的扩展组，类型表却还留着那些标注。
    # 合并后条数不许比原来少；但「有意删掉一条色阶」是允许的（按**原因**分）。
    existing = data.get("cmaps") or {}
    merged = dict(existing)
    for grp, entries in cmaps.items():
        merged[grp] = entries
    n_new = sum(len(v) for v in merged.values())
    n_old = sum(len(v) for v in existing.values())
    # 采样不完整（有条色阶本机 matplotlib 没有）→ 一律不回写。
    # 注意：不能只看「合并后条数有没有变少」——某个分组的色阶**整组**都没采到时，
    # merged 里保留的是旧的那组，条数不变，而这次采样其实是不完整的。
    if skipped:
        print(f"⚠ 本机 matplotlib 缺 {len(skipped)} 条色阶，采样不完整，放弃回写")
        print("  缺的是：" + "、".join(skipped))
        print("  （装齐 matplotlib 后重跑，或用 build_palettes.py --cmaps 补齐扩展组）")
        return 1
    if n_new < n_old:
        # 一条都没缺却变少 = 清单里有意删掉了色阶。回写（这正是这条命令的用法）。
        print(f"· 清单里有意删掉了 {n_old - n_new} 条色阶（CMAP_GROUPS 改动），照此回写")
    data["cmaps"] = merged
    print(f"合并后共 {n_new} 条 colormap（原有 {n_old} 条，其余组原样保留）")
    write_data(data)


# ------------------------------------------------------- --sync-matplotlib
def sync_matplotlib():
    try:
        import matplotlib
        from matplotlib import colormaps  # noqa: F401
    except ImportError:
        sys.exit("需要 matplotlib：pip install matplotlib")

    data, _ = load_data()
    mpl_colors = matplotlib.colors

    def pal_hexes(pal_name):
        """站内**真正渲染**的那份 tab10 / tab20（标准色板库里的那两条）。"""
        grp = data.get("pals", {}).get("Matplotlib / D3 / 色盲安全", {})
        item = grp.get(pal_name)
        if not item:
            return None
        return [c.upper() for c in item.get("c", [])]

    def plt_tab10():
        import matplotlib.pyplot as plt
        return [prop["color"] for prop in plt.rcParamsDefault["axes.prop_cycle"]]

    def plt_tab20():
        import matplotlib as mpl
        # tab20 是 ListedColormap，直接读 .colors 得到官方配对顺序（深/浅交替），
        # 比按位置采样更稳健（采样落在分段边界附近易错位）。
        return [mpl_colors.to_hex(c).upper() for c in mpl.colormaps["tab20"].colors]

    tab10 = [mpl_colors.to_hex(c).upper() for c in plt_tab10()]
    tab20 = [mpl_colors.to_hex(c).upper() for c in plt_tab20()]

    # 要核对的就是**站内真正渲染的那一份**（标准色板库里的双署名条目）：
    # 同一套色值的第二副本没人读，两份真值迟早会漂，而漂了还是「核对通过」。
    diffs = []
    for pal_name, official in (("tab10 · Tableau 10", tab10), ("tab20 · Tableau 20", tab20)):
        ours = pal_hexes(pal_name)
        if ours is None:
            diffs.append((f"标准色板库缺 {pal_name}", [], official))
        elif ours != official:
            diffs.append((f"标准色板库 {pal_name}", ours, official))
    if diffs:
        for key, ours, official in diffs:
            print(f"✗ {key} 与当前 matplotlib({matplotlib.__version__}) 默认不一致：")
            for i, (a, b) in enumerate(zip(ours, official)):
                mark = "  " if a == b else "→ "
                print(f"   {mark}[{i}] ours={a} official={b}")
        print("如需更新，请手动修改 data.js 标准色板库里的 tab10 / tab20（改动请同步 README）。")
        sys.exit(1)
    print(f"✓ tab10/tab20（标准色板库渲染用的那份）与 matplotlib {matplotlib.__version__} 默认一致")


def main():
    ap = argparse.ArgumentParser(description="GUAN 学术配色指南数据构建与核对")
    ap.add_argument("--check", action="store_true", help="核对数据合法性/与官方一致（只读）")
    ap.add_argument("--strict", action="store_true",
                    help="与 --check 同用：缺少比对用的第三方库也算不通过（CI 用）")
    ap.add_argument("--sample-cmaps", action="store_true", help="重采 colormap 回写 data.js")
    ap.add_argument("--sync-matplotlib", action="store_true", help="核对 tab10/tab20 与当前 matplotlib")
    args = ap.parse_args()

    if not any([args.check, args.sample_cmaps, args.sync_matplotlib]):
        ap.print_help()
        return
    if args.check:
        check(strict=args.strict)
    if args.sample_cmaps:
        # sample_cmaps() 用返回值表示「采样不完整」，这里把它透出去当退出码。
        sys.exit(sample_cmaps())
    if args.sync_matplotlib:
        sync_matplotlib()


if __name__ == "__main__":
    # 退出码必须来自 main() 的返回值
    sys.exit(main())
