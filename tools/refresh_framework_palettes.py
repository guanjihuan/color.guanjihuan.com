#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GUAN 学术配色指南 — 前端框架 / 图表库 / 开发者主题色板的值抽取

用法（在仓库根目录执行）：
    python3 tools/refresh_framework_palettes.py            # 重抽并回写 tools/data/framework_palettes_source.json
    python3 tools/refresh_framework_palettes.py --check    # 只核对：重抽一遍，与仓库里的快照逐条比对
    python3 tools/refresh_framework_palettes.py --no-npm   # 跳过 npm 包（离线时只核对 pip 来源的部分）

标准色板库里那些「前端框架 / 图表库 / 开发者主题」的色板，权威源是 **npm 上
官方发布的包**（echarts / @antv/g2 / highcharts / @ant-design/colors /
material-colors / @catppuccin/palette / nord / dracula-theme）——
它们的默认值就写在自己包里的源码里，是字面量，可以逐条复核。
但 CI 里没有 npm、没有网络，重装一遍不现实，所以把**抽取结果**冻成一份
快照存进仓库（tools/data/framework_palettes_source.json），
tools/build_palettes.py 从这份快照生成 DATA.pals 的对应分段，
--check-values 拿站内数据与这份快照逐色比对。

快照与本脚本是**一对**：本脚本是唯一的抽取口径（哪一版包、哪个文件、
哪一段字面量），快照是它的产物；重抽结果与快照不一致会直接报出来。

每条快照都记着出处：包名 + 版本 + 包内文件 + 行内字面量，
免得「这组颜色哪来的」只能靠猜。

许可：色值来自第三方包各自的许可证继续有效（出处见每条的 "from"）。
本站按 MIT 发布自己的代码与组织方式。
"""

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tools" / "data" / "framework_palettes_source.json"

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

# --------------------------------------------------------------------------
# 要抽的 npm 包：包名 → 抽取方式
# --------------------------------------------------------------------------
NPM_PACKAGES = [
    ("echarts", "6.1.0"),
    ("@antv/g2", "5.4.9"),
    ("highcharts", "13.1.1"),
    ("@ant-design/colors", "8.0.1"),
    ("material-colors", "1.2.6"),
    ("@catppuccin/palette", "1.8.0"),
    ("nord", "0.2.1"),
    ("dracula-theme", "1.1.0"),
]

def norm(h: str) -> str:
    """统一成大写 6 位 HEX（去掉 alpha 位）。"""
    h = h.strip().lstrip("#")
    if len(h) == 8:
        h = h[:6]
    return "#" + h.upper()


def run(cmd, cwd=None):
    # Windows 上 npm 是 npm.cmd，CreateProcess 不能直接执行 .cmd —— 走 shell。
    shell = sys.platform.startswith("win")
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", shell=shell)


def pack_npm(tmp: Path):
    """把要用的 npm 包抓到临时目录，返回 {包名: 解包目录}。"""
    dest = tmp / "npm"
    dest.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, ver in NPM_PACKAGES:
        r = run(["npm", "pack", name, "--silent", "--pack-destination", str(dest)])
        if r.returncode != 0:
            # 注意：抓取失败**不再 continue**——少抽一套会让 --check 报
            # 「快照与重抽不一致」，看起来像「npm 包升版了」，真正原因是网络故障。
            print(f"  ✗ npm pack {name} 失败：{r.stderr.strip()[:200]}")
            print("  （抓不到就不是「版本升级」，而是没抽成——请重跑或用 --no-npm 明确离线）")
            sys.exit(2)
        tgz = dest / r.stdout.strip().splitlines()[-1].strip()
        target = dest / name.replace("@", "").replace("/", "-")
        target.mkdir(parents=True, exist_ok=True)
        import tarfile
        with tarfile.open(tgz) as tf:
            tf.extractall(target, filter="data")
        out[name] = target / "package"
        print(f"  ✓ {name}@{ver}")
    return out


# --------------------------------------------------------------------------
# 各包的抽取
# --------------------------------------------------------------------------
def extract_echarts(pkg: Path):
    """echarts 的默认色板：theme/v5.js 里的 colorPalette 变量。"""
    f = pkg / "theme" / "v5.js"
    if not f.exists():
        return None
    txt = f.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"var colorPalette\s*=\s*\[(.*?)\];", txt, re.S)
    if not m:
        return None
    cols = [norm(x) for x in re.findall(r"#([0-9a-fA-F]{6})", m.group(1))]
    return {"name": "ECharts 默认色", "c": cols, "file": "theme/v5.js",
            "at": "var colorPalette"}


def extract_antv(pkg: Path):
    """AntV G2 的分类色板：esm/palette/category10.js 与 category20.js。"""
    out = {}
    for key, label in (("category10", "AntV G2 分类十色"), ("category20", "AntV G2 分类二十色")):
        f = pkg / "esm" / "palette" / f"{key}.js"
        if not f.exists():
            continue
        txt = f.read_text(encoding="utf-8", errors="replace")
        cols = [norm(x) for x in re.findall(r"#([0-9A-Fa-f]{6})", txt)]
        out[label] = {"c": cols, "file": f"esm/palette/{key}.js", "at": f"export const {key}"}
    return out


def extract_highcharts(pkg: Path):
    """Highcharts v13 的默认十色：css/highcharts.css 里的 --highcharts-color-N。"""
    f = pkg / "css" / "highcharts.css"
    if not f.exists():
        return None
    txt = f.read_text(encoding="utf-8", errors="replace")
    seen = {}
    for m in re.finditer(r"--highcharts-color-(\d+)\s*:\s*(#[0-9a-fA-F]{6})", txt):
        i = int(m.group(1))
        if i not in seen:
            seen[i] = norm(m.group(2))
    if not seen:
        return None
    cols = [seen[i] for i in sorted(seen)]
    return {"name": "Highcharts 默认十色", "c": cols, "file": "css/highcharts.css",
            "at": "--highcharts-color-0…9"}


def extract_antd(pkg: Path):
    """Ant Design 的 13 个主题主色：lib/presets.js 的 presetPrimaryColors。"""
    f = pkg / "lib" / "presets.js"
    if not f.exists():
        return None
    txt = f.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"presetPrimaryColors\s*=\s*\{(.*?)\}", txt, re.S)
    if not m:
        return None
    pairs = re.findall(r'"([A-Za-z]+)"\s*:\s*"(#[0-9A-Fa-f]{6})"', m.group(1))
    cols = [norm(c) for _, c in pairs]
    names = [n for n, _ in pairs]
    return {"name": "Ant Design 主题色", "c": cols, "keys": names,
            "file": "lib/presets.js", "at": "presetPrimaryColors"}


def extract_material(pkg: Path):
    """Material Design 的主色：dist/colors.json 各色相的 500 档（经典 14 色相）。"""
    f = pkg / "dist" / "colors.json"
    if not f.exists():
        return None
    data = json.loads(f.read_text(encoding="utf-8"))
    hues = ["red", "pink", "purple", "indigo", "blue", "cyan", "teal", "green",
            "lime", "yellow", "amber", "orange", "brown", "grey"]
    cols, keys = [], []
    for h in hues:
        v = (data.get(h) or {}).get("500")
        if not v:
            continue
        cols.append(norm(v))
        keys.append(h)
    return {"name": "Material Design 主色", "c": cols, "keys": keys,
            "file": "dist/colors.json", "at": "<hue>.500"}


def extract_catppuccin(pkg: Path):
    """Catppuccin 四套主题（latte / frappe / macchiato / mocha），各 14 色。"""
    f = pkg / "esm" / "palette.js"
    if not f.exists():
        return {}
    txt = f.read_text(encoding="utf-8", errors="replace")
    out = {}
    order = ["rosewater", "flamingo", "pink", "mauve", "red", "maroon", "peach",
             "yellow", "green", "teal", "sky", "sapphire", "blue", "lavender"]
    for flavor, label in (("latte", "Catppuccin Latte"), ("frappe", "Catppuccin Frappé"),
                          ("macchiato", "Catppuccin Macchiato"), ("mocha", "Catppuccin Mocha")):
        m = re.search(r'"%s"\s*:\s*\{' % flavor, txt)
        if not m:
            continue
        seg = txt[m.start():m.start() + 20000]
        hexes = {}
        for cm in re.finditer(r'"([a-z]+)"\s*:\s*\{\s*"name"\s*:\s*"[^"]*"\s*,\s*"order"\s*:\s*\d+\s*,\s*"hex"\s*:\s*"(#[0-9a-fA-F]{6})"', seg):
            hexes[cm.group(1)] = norm(cm.group(2))
        cols = [hexes[k] for k in order if k in hexes]
        if cols:
            out[label] = {"c": cols, "file": "esm/palette.js", "at": f'"{flavor}".colors'}
    return out


def extract_nord(pkg: Path):
    """Nord 十六色：src/lesscss/nord.less 的 @nord0…@nord15。"""
    f = pkg / "src" / "lesscss" / "nord.less"
    if not f.exists():
        return None
    txt = f.read_text(encoding="utf-8", errors="replace")
    got = {}
    for m in re.finditer(r"@nord(\d+)\s*:\s*(#[0-9A-Fa-f]{6})", txt):
        got[int(m.group(1))] = norm(m.group(2))
    if not got:
        return None
    cols = [got[i] for i in sorted(got)]
    return {"name": "Nord 十六色", "c": cols, "file": "src/lesscss/nord.less",
            "at": "@nord0…@nord15"}


def extract_dracula(pkg: Path):
    """Dracula 官方色板：README.md 的 Color Palette 表（12 行，11 个不重复色）。"""
    f = pkg / "README.md"
    if not f.exists():
        return None
    txt = f.read_text(encoding="utf-8", errors="replace")
    order = ["Background", "Current Line", "Selection", "Foreground", "Comment",
             "Cyan", "Green", "Orange", "Pink", "Purple", "Red", "Yellow"]
    hexes = {}
    for m in re.finditer(r"^\s*([A-Za-z][A-Za-z ]*?)\s*\|\s*`(#[0-9a-fA-F]{6})`",
                         txt, re.M):
        hexes[m.group(1).strip()] = norm(m.group(2))
    cols, seen = [], set()
    for k in order:
        v = hexes.get(k)
        if v and v not in seen:      # Selection 与 Current Line 同色，只留一次
            seen.add(v)
            cols.append(v)
    if not cols:
        return None
    return {"name": "Dracula 官方色板", "c": cols, "file": "README.md",
            "at": "Color Palette 表"}


# --------------------------------------------------------------------------
# 主流程
# --------------------------------------------------------------------------
def collect_npm(with_npm=True):
    """抽出全部 npm 来源的色板，返回 {分区名: {色板名: {c, from}}}。"""
    sections = {}
    if not with_npm:
        return sections
    with tempfile.TemporaryDirectory(prefix="guan-npm-") as td:
        tmp = Path(td)
        print("抓取 npm 包 …")
        pkgs = pack_npm(tmp)
        print("抽取色值 …")

        def add(section, items):
            """items: {(包, 版本, 色板名): {c, file, at, keys?}} → 快照的一个分区。"""
            if not items:
                return
            bucket = sections.setdefault(section, {})
            for (pkg, ver, name), item in items.items():
                rec = {
                    "c": item["c"],
                    "from": f"npm:{pkg}@{ver} · {item['file']} · {item.get('at', '')}".strip(" ·"),
                }
                if item.get("keys"):
                    rec["keys"] = item["keys"]
                bucket[name] = rec

        # 图表库默认色
        chart = {}
        if "echarts" in pkgs:
            item = extract_echarts(pkgs["echarts"])
            if item:
                chart[("echarts", "6.1.0", item["name"])] = item
        if "@antv/g2" in pkgs:
            for k, v in (extract_antv(pkgs["@antv/g2"]) or {}).items():
                chart[("@antv/g2", "5.4.9", k)] = v
        if "highcharts" in pkgs:
            item = extract_highcharts(pkgs["highcharts"])
            if item:
                chart[("highcharts", "13.1.1", item["name"])] = item
        add("主流图表库默认色", chart)

        # UI 框架主题色
        ui = {}
        if "@ant-design/colors" in pkgs:
            item = extract_antd(pkgs["@ant-design/colors"])
            if item:
                ui[("@ant-design/colors", "8.0.1", item["name"])] = item
        if "material-colors" in pkgs:
            item = extract_material(pkgs["material-colors"])
            if item:
                ui[("material-colors", "1.2.6", item["name"])] = item
        add("UI 框架主题色", ui)

        # 开发者主题配色
        dev = {}
        if "@catppuccin/palette" in pkgs:
            for k, v in (extract_catppuccin(pkgs["@catppuccin/palette"]) or {}).items():
                dev[("@catppuccin/palette", "1.8.0", k)] = v
        if "nord" in pkgs:
            item = extract_nord(pkgs["nord"])
            if item:
                dev[("nord", "0.2.1", item["name"])] = item
        if "dracula-theme" in pkgs:
            item = extract_dracula(pkgs["dracula-theme"])
            if item:
                dev[("dracula-theme", "1.1.0", item["name"])] = item
        add("开发者主题配色", dev)

    return sections


def build(with_npm=True):
    sections = collect_npm(with_npm)
    doc = {
        "note": ("前端框架 / 图表库 / 开发者主题色板的**值快照**：权威源是 npm 上官方发布的包，"
                 "默认值就写在包内源码的字面量里。本文件由 tools/refresh_framework_palettes.py "
                 "重抽生成（npm pack → 解包 → 按「包内文件 + 字面量位置」抽取），"
                 "每条的 from 记着出处。tools/build_palettes.py 从本文件生成 DATA.pals 的对应分段，"
                 "--check-values 会拿站内数据与本文件逐色比对。改色值请改本文件并同步重抽。"),
        "generated_by": "tools/refresh_framework_palettes.py",
        "sections": sections,
    }
    return doc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只核对，不写文件")
    ap.add_argument("--no-npm", action="store_true", help="跳过 npm 包（离线）")
    args = ap.parse_args()

    doc = build(with_npm=not args.no_npm)
    if not doc["sections"]:
        # 注意：空跑**不再退出 0**——一律退出 1：要么真抽到东西，要么明说没抽到。
        # --no-npm 表示「不用 npm 包」，而 npm 包**就是唯一的来源**，必然抽不出东西。
        print("没有抽到任何色板：--no-npm 表示「不用 npm 包」，"
              "而 npm 包正是本脚本唯一的来源——请去掉 --no-npm 后重跑"
              "（CI 里没有 npm 与网络，这一格只能靠冻结快照 tools/data/framework_palettes_source.json）")
        sys.exit(1)

    if args.check:
        if not OUT.exists():
            print(f"✗ 缺少 {OUT}")
            sys.exit(1)
        old = json.loads(OUT.read_text(encoding="utf-8"))
        a = json.dumps(old.get("sections", {}), ensure_ascii=False, sort_keys=True)
        b = json.dumps(doc["sections"], ensure_ascii=False, sort_keys=True)
        if a == b:
            print(f"✓ 框架色板快照核对通过：{sum(len(v) for v in doc['sections'].values())} 套")
            return
        print("✗ 框架色板快照与重抽结果不一致（npm 包升版或抽取口径变了）：")
        for sec, items in doc["sections"].items():
            for name, item in items.items():
                prev = (old.get("sections", {}).get(sec) or {}).get(name)
                if prev is None:
                    print(f"   + {sec} / {name}")
                elif prev.get("c") != item["c"]:
                    print(f"   ~ {sec} / {name}：{prev.get('c')} → {item['c']}")
        sys.exit(1)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    n = sum(len(v) for v in doc["sections"].values())
    print(f"✓ 已回写 {OUT}（{n} 套色板）")


if __name__ == "__main__":
    main()
