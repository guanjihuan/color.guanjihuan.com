#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GUAN 学术配色指南 — 标准色板库数据构建

用法（在仓库根目录执行）：
    python3 tools/build_palettes.py            # 生成 DATA.pals（标准色板库）并回写 data.js
    python3 tools/build_palettes.py --cmaps    # 追加「科学色图 / 海洋 / seaborn / Plotly 扩展」四个 colormap 分组
    python3 tools/build_palettes.py --cmap-types  # 只标注 DATA.cmapTypes（colormap 类型）
    python3 tools/build_palettes.py --check    # 只读核对新段与官方来源是否一致
    python3 tools/build_palettes.py --verify-types  # 用本地各库复核静态类型表是否仍准确

设计原则（与项目「逐一核对」的口径一致）：
  * 所有色值都来自**权威来源**，绝不凭记忆手写 —— 手写常量仅限官方文档明确公布的
    Paul Tol / IBM / ggplot2 / MATLAB，并在此文件内以常量维护，便于核对。
  * 第三方库缺失时**跳过该段并提示**，不写入空段、不臆造色值。

依赖（可选，缺哪个就跳过哪个）：
    matplotlib（ColorBrewer 分类色）
    seaborn（seaborn 系列）
    palettable（Tableau / CARTO）
    ggsci（期刊与生信色板）
    cmcrameri（科学色图）
    plotly（Plotly 分类色与扩展色阶）
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import data_format  # noqa: E402  （与 build_data.py 共用格式规则）

# Windows 控制台默认 GBK，⚠/✓/中文输出会崩
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
DATA_JS = ROOT / "data.js"

# --------------------------------------------------------------------------
# 手写常量：官方文档明确公布的色值（唯一允许手写的地方）
# --------------------------------------------------------------------------
PAUL_TOL = {
    "Paul Tol · bright": {
        "c": ["#4477AA", "#66CCEE", "#228833", "#CCBB44", "#EE6677", "#AA3377", "#BBBBBB"],
        "d": "SRON Paul Tol 亮色 7 色：天文学/地学论文常用；黄与灰在灰度下接近，黑白打印需叠加线型",
    },
    "Paul Tol · muted": {
        "c": ["#332288", "#88CCEE", "#44AA99", "#117733", "#999933", "#DDCC77", "#CC6677", "#882255", "#AA4499"],
        "d": "低饱和 9 色：多线图不刺眼、长时间阅读友好；曲线建议不超过 8 条，并叠线型",
    },
    "Paul Tol · high-contrast": {
        "c": ["#004488", "#DDAA33", "#BB5566"],
        "d": "3 色极简高对比：只分三组时的稳妥选择，黑白复印后仍能区分",
    },
    "Paul Tol · light": {
        # Tol 官方《Colour Schemes》SRON/EPS/TN/09-002 Fig. 7 的 light 方案是 9 色
        # （blue/cyan/mint/pear/olive/light yellow/orange/pink/pale grey）。
        "c": ["#77AADD", "#99DDFF", "#44BB99", "#BBCC33", "#AAAA00",
              "#EEDD88", "#EE8866", "#FFAABB", "#DDDDDD"],
        "d": "Paul Tol 官方浅色 9 色：专为浅底表格标注设计，也能当定性色盘用",
    },
    "Paul Tol · dark": {
        "c": ["#332288", "#0055AA", "#117733", "#882255", "#AA4499", "#DDCC77", "#44AA99", "#AA3377", "#BBBBBB"],
        "d": "深色 9 色：深底或印刷偏暗的场景（如封面图、幻灯片）",
    },
    "Paul Tol · vibrant": {
        "c": ["#EE7733", "#0077BB", "#33BBEE", "#EE3377", "#CC3311", "#009988", "#BBBBBB"],
        "d": "鲜艳 7 色：数据点密集、需要抓眼球的场景",
    },
}

IBM_CVD_SAFE = {
    "IBM 色盲安全 5": {
        "c": ["#648FFF", "#785EF0", "#DC267F", "#FE6100", "#FFB000"],
        "d": "IBM 设计语言库「色盲安全」5 色：蓝紫品红橙黄；本站严格复算仍有相近色对（蓝盲下 #DC267F/#FE6100 ΔE≈6.5），需叠加标记",
    },
}

GGPLOT2_HUE = {
    "ggplot2 默认五色": {
        "c": ["#F8766D", "#A3A500", "#00BF7D", "#00B0F6", "#E76BF3"],
        "d": "ggplot2 默认 hue 调色板（hcl 均匀取色）：R 端用户的「默认长相」，"
             "取自 Plotly 官方 ggplot2 模板的 colorway",
    },
}

# --------------------------------------------------------------------------
# MATLAB 默认颜色顺序
# --------------------------------------------------------------------------

# 出处：MathWorks 官方文档 Axes 属性的版本历史（ColorOrder RGB 对照表）：
#   https://ww2.mathworks.cn/help/matlab/ref/matlab.graphics.axis.axes-properties.html
# 两套都是 **7 行**。

# 十六进制由 RGB 三元组按官方示例 compose("#%02X%02X%02X", round(RGB*255)) 换算；
# R2014b–R2022b 的 FactoryAxesColorOrder 与 R2023b–R2024b 的 gem 是同一组七色，
# 故第一条的适用范围写作 R2014b–R2024b。
MATLAB_DEFAULTS = {
    "MATLAB 默认色（R2014b–R2024b）": {
        "c": ["#0072BD", "#D95319", "#EDB120", "#7E2F8E", "#77AC30",
              "#4DBEEE", "#A2142F"],
        "d": "MATLAB R2014b–R2024b 的官方默认 ColorOrder（7 色；R2023b 起名为 gem）："
             "不显式设色时按此顺序取色，工程 / 物理论文里最常见的「MATLAB 蓝橙」"
             "即出自这条；类别超过 7 个会循环复用，需叠加线型或标记区分",
    },
    "MATLAB gem（R2025a+ 默认）": {
        "c": ["#1171BE", "#DD5400", "#EDB120", "#8516D1", "#3BAA32",
              "#2FBEEF", "#D1048B"],
        "d": "MATLAB R2025a 起浅色主题的默认调色板 gem（7 色）："
             "R2025a 对默认绘图颜色做了小幅调整（蓝 / 橙 / 紫 / 绿 / 青 / 品红都换了值，"
             "黄色 #EDB120 不变）；新论文与新版 MATLAB 出图可对号入座",
    },
}

# --------------------------------------------------------------------------
# 前端框架 / 图表库 / 开发者主题色板
# --------------------------------------------------------------------------

# 这一组的权威源是 **npm 上官方发布的包**：默认色就写在包内源码的字面量里
# （echarts 的 theme/v5.js、@antv/g2 的 esm/palette/*.js、highcharts 的
# css/highcharts.css 等；包与文件清单见 tools/refresh_framework_palettes.py）。

# CI 里没有 npm 也没有网络，所以**值**冻在 tools/data/framework_palettes_source.json
# （由 tools/refresh_framework_palettes.py 重抽生成，每条记着出处），
# 本文件负责把那些值配上中文说明。--check-values 会拿站内数据与快照逐色比对。
FRAMEWORK_SRC = ROOT / "tools" / "data" / "framework_palettes_source.json"

FRAMEWORK_DESC = {
    "ECharts 默认色":
        "ECharts 内置默认色板（9 色）：中文生态最常用的网页图表配色；"
        "后段两色接近，类别多时靠标记点与图例兜底",
    "AntV G2 分类十色":
        "AntV G2 官方分类十色：蓝绿起步、暖色收尾，Ant 系图表的默认长相",
    "AntV G2 分类二十色":
        "AntV G2 官方分类二十色：十色主色各配一档浅色，类别 10–20 时用；"
        "浅色档在白底上要配描边",
    "Highcharts 默认十色":
        "Highcharts v13 默认十色：明度交替的亮色盘，BI 报表与仪表盘里常见",
    "Ant Design 主题色":
        "Ant Design 13 个主题主色：中后台产品最常用的品牌色系；"
        "同一产品只用一两个主色，其余留给图表",
    "Material Design 主色":
        "Material Design 14 个主色（各色相 500 档）：官方主色集，Android 与 Web 设计常用",
    "Catppuccin Latte":
        "Catppuccin 浅色主题 14 色：编辑器与终端里最流行的一套柔和配色",
    "Catppuccin Frappé":
        "Catppuccin 深色主题 14 色（Frappé）：比 Mocha 更柔的一套深色",
    "Catppuccin Macchiato":
        "Catppuccin 深色主题 14 色（Macchiato）：居中的柔和深色",
    "Catppuccin Mocha":
        "Catppuccin 深色主题 14 色（Mocha）：最深的经典款，社区用得最多",
    "Nord 十六色":
        "Nord 十六色：北极色调色板，低饱和冷色，编辑器与界面主题常用",
    "Dracula 官方色板":
        "Dracula 官方色板 11 色：紫粉绿的开发者主题，代码截图里最常见的一套",
}

# pypalettes（Python 包）里来自 R 包的成套色板：MetBrewer（博物馆藏画取色盘）、
# khroma（感知均匀 + 色觉友好的定性盘）、pals（Kelly / Glasbey 等最大可分辨度盘）、
# Polychrome（36 色分类盘）。名字清单写死在这里，值从本地装的 pypalettes 取。
METBREWER_NAMES = [
    "Archambault", "Austria", "Benedictus", "Cassatt1", "Cassatt2", "Cross",
    "Degas", "Demuth", "Derain", "Egypt", "Gauguin", "Greek", "Hiroshige",
    "Hokusai1", "Hokusai2", "Hokusai3", "Homer1", "Homer2", "Ingres",
    "Isfahan1", "Isfahan2", "Java", "Johnson", "Juarez", "Kandinsky", "Klimt",
    "Lakota", "Manet", "Monet", "Moreau", "Morgenstern", "Nattier", "Navajo",
    "NewKingdom", "Nizami", "OKeeffe1", "OKeeffe2", "Paquin", "Peru1", "Peru2",
    "Pillement", "Pissaro", "Redon", "Renoir", "Signac", "Tam", "Tara",
    "Thomas", "Tiepolo", "Troy", "Tsimshian", "VanGogh1", "VanGogh2",
    "VanGogh3", "Veronese", "Wissing",
]

# khroma 的定性色盘里挑「站内还没有、且不是同色重复」的几条（下列几条不要）：
#   highcontrast / vibrant 与本站的 Paul Tol high-contrast / vibrant 同色；
#   okabeito / okabeitoblack 与本站的 Okabe-Ito 同色；stratigraphy 是连续色阶。
KHQROMA_QUAL = {
    "land": "khroma · land：色觉友好的定性色盘 14 色，感知均匀取样，"
            "深浅交替便于黑白打印",
    "nightfall": "khroma · nightfall：冷色夜色的定性色盘 17 色，"
                 "深浅两级成对，类别多时更好分",
    "soil": "khroma · soil：土色系的定性色盘 24 色，为色觉友好重新排布，"
            "颜色偏自然，适合生态 / 地理题材",
    "pale": "khroma · pale：淡雅低饱和的定性色盘 6 色，适合浅底与打印",
    "mediumcontrast": "khroma · mediumcontrast：中等对比度的定性色盘 6 色，"
                      "明度差比 pale 大，白底上更清楚",
    "incandescent": "khroma · incandescent：暖白到暖黄的定性色盘 11 色，"
                    "适合热力 / 温度类题材",
    "discreterainbow": "khroma · discreterainbow：离散版彩虹定性色盘 29 色，"
                        "色相铺得开但已避开彩虹色阶的假边界问题",
}

MAXDIST_PALS = {
    "Kelly 最大对比 22 色": ("kelly",
        "Kelly 最大对比度 22 色：在给定明度范围内最大化两两可分辨度，"
        "类别多时的首选（Kelly 1983 的经典结果）"),
    "Glasbey 32 色": ("glasbey",
        "Glasbey 32 色：按最大可分辨度打包颜色空间（Glitson Glasbey 算法），"
        "类别 20–30 时用"),
    "Polychrome 36 色": ("palette36",
        "Polychrome 36 色：Polychrome 包的分类色盘，色相铺得最开，"
        "超多类别时用"),
}


# --------------------------------------------------------------------------
# 场景方案：把「画什么图 → 用哪套色 → 怎么用」写死成可检索的方案表
# --------------------------------------------------------------------------

# 每个场景内的推荐次序按「常用的、常见的排前面」排，口径与 06-palettes.js 的
# PAL_WITHIN_FIRST 同一套：① 同一批色板在全站各处**排名一致**（场景里的次序与
# 「精选策展」组内的次序对齐）；② 通用默认在前、专用惯例在后。

# ③ 色阶同理——与色阶列表里 CMAP_FIRST 的类内次序对齐，发散型那一类是
# RdBu → coolwarm → seismic …，场景里推荐的色阶不能反过来。
SCHEMES = [
    {
        "scene": "多系列折线图（3–8 条）",
        "pals": ["色盲友好 Okabe-Ito", "tab10 · Tableau 10", "Paul Tol · bright", "冷色多线",
                 "MATLAB 默认色（R2014b–R2024b）"],
        "why": "定性色板首选。务必同时叠加线型与标记点，别让颜色承担全部区分负担",
    },
    {
        "scene": "分组柱状图 / 类别对比",
        "pals": ["经典科研四色", "ColorBrewer Set2", "CARTO Bold", "NEJM 医学风"],
        "why": "类别 ≤ 6 用定性色板；柱状图靠位置区分，颜色只做辅助，可比折线图更宽松",
    },
    {
        "scene": "分类散点图（多簇）",
        "pals": ["ColorBrewer Dark2", "seaborn · deep", "Paul Tol · muted", "Tableau 色盲安全 10"],
        "why": "散点靠位置编码，颜色用来标簇；低饱和更耐看，点重叠时优先选高区分度色板",
    },
    {
        "scene": "相关性矩阵 / 正负值热图",
        "pals": ["热力图发散", "正负发散对照"],
        "maps": ["RdBu", "coolwarm", "BrBG", "PRGn"],
        "why": "发散色阶必须以中性灰/白为 0 点、两端对称；别用彩虹色阶表达正负",
    },
    {
        "scene": "连续强度（浓度 / 表达量 / 概率）",
        "pals": [],
        "maps": ["viridis", "magma", "cividis", "Blues"],
        "why": "顺序色阶要用感知均匀的（viridis/magma/cividis），jet 之类会产生假边界",
    },
    {
        "scene": "有序类别（≤7 档，如剂量梯度）",
        "pals": ["冷色渐变", "地质分层"],
        "maps": ["YlOrRd", "viridis"],
        "why": "有序类别要用单色明度阶或顺序色阶，让读者看得出顺序；不要用 Set1 这类无序定性盘",
    },
    {
        "scene": "黑白打印 / 低成本复印",
        "pals": ["灰度打印友好"],
        "why": "明度等距 + 不同线型；用右侧体检条的「灰度」指标验证 ΔL* ≥ 10",
    },
    {
        "scene": "大面积填充（面积图 / 堆叠图 / 地图）",
        "pals": ["seaborn · muted", "Paul Tol · muted", "莫兰迪低饱和", "复古油墨"],
        "why": "填充面积大，低饱和不易疲劳；相邻色阶明度差要够，否则边界糊成一片",
    },
    {
        "scene": "两组对照（处理 vs 对照）",
        "pals": ["色盲友好 Okabe-Ito", "Nature 期刊风"],
        "why": "两组时用色相与明度都拉开的一对强调色最稳：蓝 #0072B2 / 橙 #E69F00，并叠线型或标记",
    },
    {
        "scene": "医学 / 临床类论文",
        "pals": ["NEJM 医学风", "Lancet 医学风", "JAMA 柔和风", "BMJ"],
        "why": "常见的期刊图表风格，审稿人熟悉，但并非期刊强制标准；投稿前查作者指南。柱状图比折线图更常见",
    },
    {
        "scene": "生物信息学（基因 / 富集 / 通路）",
        "pals": ["UCSC Genome Browser 26", "GSEA Broad 12", "Okabe-Ito（色盲友好·推荐）", "tab20 · Tableau 20",
                 "COSMIC 突变特征替换签名"],
        "why": "基因组浏览器与 GSEA 的惯例配色，容易让读者建立领域对应",
    },
    {
        "scene": "科普 / 报告 / 海报（非论文）",
        "pals": ["多巴胺", "马卡龙", "舒适色精选", "莫兰迪五色"],
        "why": "非学术场景放宽饱和度；仍建议类别 ≤ 7，避免读者无法建立色彩—类别映射",
    },
    {
        "scene": "国风 / 传统文化主题图",
        "pals": ["故宫红墙", "青花瓷", "千里江山", "敦煌壁画"],
        "why": "从传统建筑、矿物颜料与山水意象取色；正文图注仍按论文规范配拉丁字体与图例",
    },
    {
        "scene": "演示与大屏（投影 / 远距离观看）",
        "pals": ["Paul Tol · high-contrast", "tab10 · Tableau 10", "Paul Tol · bright"],
        "why": "投影会吃掉饱和度与细节，高对比 + 粗线宽 + 大标记点是稳妥组合",
    },
    # 分布图 / 森林图 / 雷达图 / 网络图这四类论文里极常见，配色难点与前面那些都不同：
    # 分布图的分组靠位置而不是颜色；森林图每行一个颜色是噪声；雷达图的系列数
    # 一多就分不清；网络图的节点色只该编码「节点类别」。
    {
        "scene": "分布图比较（箱线 / 小提琴 / 蜂箱）",
        "pals": ["seaborn · muted", "Paul Tol · muted", "莫兰迪低饱和", "灰度打印友好"],
        "why": "组与组靠位置分，颜色不必再分一遍；要强调某一组就单独提亮它，其余压成中性灰",
    },
    {
        "scene": "森林图 / 生存分析（点估计 + 置信区间）",
        "pals": ["色盲友好 Okabe-Ito", "Paul Tol · high-contrast", "灰度打印友好"],
        "why": "点估计与置信区间通常同色，不要每行一个颜色；对照臂用第二色即可，整体越少色越清楚",
    },
    {
        "scene": "雷达图 / 平行坐标（多维对比）",
        "pals": ["高区分度四色", "tab10 · Tableau 10", "冷色多线", "莫兰迪五色"],
        "why": "多维对比靠轴而不是颜色区分，系列数控制在 4–6；再多就该换别的图型",
    },
    {
        "scene": "网络图 / 流程图 / 关系图",
        "pals": ["色盲友好 Okabe-Ito", "Paul Tol · bright", "冷色多线", "地质分层"],
        "why": "节点颜色只编码「节点类别」（3–4 类），不要给每个节点一个颜色；边要另有含义时改用线型",
    },
]

# --------------------------------------------------------------------------
# 工具函数
# --------------------------------------------------------------------------
HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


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


def hex1(c) -> str:
    """任意颜色表示 → 大写 #RRGGBB。支持 hex 串 / rgb() 串 / (r,g,b) 元组。"""
    import matplotlib.colors as mcolors
    if isinstance(c, str):
        s = c.strip()
        if HEX_RE.match(s):
            return s.upper()
        m = re.match(r"^rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", s)
        if m:
            return "#%02X%02X%02X" % tuple(int(g) for g in m.groups())
        if re.match(r"^[0-9A-Fa-f]{6}$", s):
            return "#" + s.upper()
    return mcolors.to_hex(c).upper()


def hexes(seq) -> list:
    return [hex1(c) for c in seq]


def sample_cmap(cmap, n: int = 11) -> list:
    """在 colormap 上等距取 n 个色标（含首尾），与既有 --sample-cmaps 口径一致。"""
    return [hex1(cmap(i / (n - 1))) for i in range(n)]


# --------------------------------------------------------------------------
# colormap 类型标注：顺序 seq / 发散 div / 定性 qual / 循环 cyc / 其它 other
# --------------------------------------------------------------------------

# 类型**不靠人工判断**，一律取自各来源库自带的分类表：matplotlib 按分组语义
# （发散型整组 div、单色渐变整组 seq，明度非单调的彩虹型归 other）；
# cmocean 用官方 typology；Plotly 用 _plotly_utils.colors 的成员表。

# cmcrameri 用包内 typology（结尾 S = 定性、结尾 O = 循环）。

# 下面是这些分类表的**静态快照**，好处是 --check 无需装任何库即可离线运行；
# 随时可用 --verify-types 与本地安装的库复核（库升版后如有出入会直接报出来）。
CMAP_TYPE_ZH = {
    "seq": "顺序",
    "div": "发散",
    "qual": "定性",
    "cyc": "循环",
    "other": "彩虹型",
}

# matplotlib：彩虹型（明度非单调，学术图不建议）单独列出，其余按分组默认。
# cool 是 cyan→magenta 线性插值，L* 91→54→60 U 形鼓包，与同族单调的
# spring/summer/autumn/winter 不同，归杂项；turbo 同理（L* 12→91→24 中段亮两端暗）。

# hot / afmhot 不在此列：两者 L* 自起点单调升到 100（黑→红→橙→黄→白），
# 按本表「明度非单调才归 other」的自定标准应归「顺序」；彩度突变不等于非单调。
MPL_OTHER_CMAPS = {
    "jet", "hsv", "rainbow", "gist_rainbow", "terrain", "ocean",
    "gist_earth", "gist_stern", "gnuplot", "brg",
    "cool", "turbo",
}

# cmocean 官方 typology（matplotlib.org/cmocean，Thyng et al. 2016）：
#   sequential 14 条 / diverging 3 条（balance·delta·curl）/ cyclic 1 条（phase）。

# 注意：palettable 把全部条目都放在 sequential 模块里（模块划分 ≠ 官方 typology），
# 这里以官方 typology 为准——ice/amp/matter/oxy 两端 L* 不对称、是单向顺序色阶，
# tempo/curl 同理，用户按「发散」筛选不该看到假发散。
CMO_CMAP_TYPES = {
    # sequential
    "Algae": "seq", "Deep": "seq", "Dense": "seq", "Gray": "seq", "Haline": "seq",
    "Solar": "seq", "Speed": "seq", "Thermal": "seq", "Turbid": "seq",
    "Amp": "seq", "Ice": "seq", "Matter": "seq", "Oxy": "seq", "Tempo": "seq",
    # diverging
    "Balance": "div", "Delta": "div", "Curl": "div",
    # cyclic
    "Phase": "cyc",
}

# cmocean 条目的**站内显示名**与上游名的对应。cmocean 的灰阶官方名是**小写**
# gray（与 matplotlib 的 gray 同名），palettable 记作大写 Gray——站内两库都收
# 就会有两个只差大小写的名字，看着像同一条色阶。

# 改用「库 · 名」（与设计系统色阶的「Tailwind · blue」同一写法）区分，
# 且在**生成源头**改（不是只改 data.js）：重跑 --cmaps 不会把改名冲掉。
CMO_RENAME = {"Gray": "cmocean · Gray"}
# 反查：显示名 → 上游名。类型判定（classify_cmap）与官方核对都按上游名走，
# 拿显示名去查 CMO_CMAP_TYPES 会查不到 —— 这张表让两套名字都能用。
CMO_UNRENAME = {v: k for k, v in CMO_RENAME.items()}

# Plotly（_plotly_utils.colors 成员表快照）—— 本项目「Plotly 扩展色阶」分组用到的名字
PLOTLY_SEQ_CMAPS = {
    "Aggrnyl", "Agsunset", "Blackbody", "Bluered", "Blugrn", "Bluyl", "Brwnyl",
    "Burg", "Burgyl", "Darkmint", "Electric", "Emrld", "Magenta", "Mint", "Oryel",
    "Peach", "Pinkyl", "Plotly3", "Purp", "Purpor", "Redor", "Sunset", "Sunsetdark",
    "Teal", "Tealgrn",
}
PLOTLY_DIV_CMAPS = {
    "Armyrose", "Earth", "Fall", "Geyser", "Picnic", "Portland", "Tealrose", "Temps", "Tropic",
}
# Plotly 的循环色阶（收进「Plotly 扩展色阶」组）。三条与站内已有条目重名而
# 被跳过：twilight（matplotlib 循环组）、phase（cmocean）、hsv（matplotlib 经典组）。
PLOTLY_CYC_CMAPS = {
    "Edge", "HSV", "IceFire", "Twilight", "mrybm", "mygbm", "Phase",
}
# 一条例外：Bluered —— 蓝→紫→红，中段紫是两端混色、L* V 形（32→26→53）且两端不对称，
# 无论标 seq 还是 div 都会与体检条的 L* 单调性判定打架，与 jet 同构，归 other（彩虹/杂项）。

# Electric / Plotly3 是 plotly sequential 成员（L* 单调，属顺序色阶）；
# Picnic 是 plotly diverging 成员（蓝→白→红，中点近白 C*=0.6、两端高饱和，
# 正是本站「有中点极值 = 发散」的判据）。
PLOTLY_CMAP_OVERRIDE = {
    "Bluered": "other",
}

# cmcrameri 1.8 自带 typology 快照
CMCRAMERI_SEQ = (
    "batlow", "batlowW", "batlowK", "devon", "lajolla", "bamako", "davos", "bilbao",
    "nuuk", "oslo", "grayC", "hawaii", "lapaz", "tokyo", "buda", "acton", "turku",
    "imola", "glasgow", "lipari", "navia",
)
CMCRAMERI_DIV = (
    "broc", "cork", "vik", "lisbon", "tofino", "berlin", "roma", "bam",
    "vanimo", "managua", "delphi", "ston",
)
# oleron / bukavu / fes 是 Crameri 自己的第四类「multi-sequential（多段顺序）」：
# 两段各自单调的顺序渐变首尾相接（中段有明度跳变）。站内的六个类型档没有
# 独立档位，按其命名（…-sequential）并入「顺序」。
CMCRAMERI_MULTI = ("oleron", "bukavu", "fes")


def classify_cmap(group: str, name: str):
    """返回 colormap 的类型 key；无法判定时返回 None。"""
    if group == "科学色图（Crameri）":
        # cmcrameri 自己的判定规则：结尾 S = 定性，结尾 O = 循环，其余看基名归属
        if name.endswith("S"):
            return "qual"
        if name.endswith("O"):
            return "cyc"
        base = name
        if base in CMCRAMERI_DIV:
            return "div"
        if base in CMCRAMERI_MULTI or base in CMCRAMERI_SEQ:
            return "seq"
        return None
    if group == "海洋与地理（cmocean）":
        # 显示名（cmocean · Gray）与上游名（Gray）都能查到 —— 见 CMO_RENAME
        return CMO_CMAP_TYPES.get(CMO_UNRENAME.get(name, name))
    if group == "Plotly 扩展色阶":
        if name in PLOTLY_CMAP_OVERRIDE:
            return PLOTLY_CMAP_OVERRIDE[name]
        if name in PLOTLY_SEQ_CMAPS:
            return "seq"
        if name in PLOTLY_DIV_CMAPS:
            return "div"
        if name in PLOTLY_CYC_CMAPS:
            return "cyc"
        return None
    if group == "发散型（正负对比）":
        return "div"
    if group == "单色渐变":
        return "seq"
    if group == "循环型（首尾相接）":
        # matplotlib 官方 Cyclic 组的 twilight / twilight_shifted：
        # 首尾同色、明度走一圈回来，正是循环量该用的色阶
        return "cyc"
    if group == "seaborn 感知色阶":
        # seaborn 的四条（rocket / mako / flare / crest）都是感知均匀的**顺序**色阶：
        # 明度单调，无中点极值（不是发散），也不首尾相接（不是循环）
        return "seq"
    if group == "感知均匀（推荐）":
        # turbo 是彩虹型（L* 中段亮两端暗，matplotlib 官方明确它非感知均匀），
        # 混在「推荐」组里误导；归杂项（other），组内其余是真正的感知均匀顺序色阶
        return "other" if name in MPL_OTHER_CMAPS else "seq"
    if group == "经典/传统":
        return "other" if name in MPL_OTHER_CMAPS else "seq"
    if group == "其他常用":
        return "other" if name in MPL_OTHER_CMAPS else "seq"
    return None


def cmap_types(cmaps: dict) -> dict:
    """{colormap 名: 类型 key}；无法判定的条目不写入（由 --check 报出来）。"""
    out = {}
    for group, entries in cmaps.items():
        for name, _ in entries:
            t = classify_cmap(group, name)
            if t:
                out.setdefault(name, t)
    return out


def verify_cmap_types(strict: bool = False):
    """用本地安装的各库复核静态类型表是否仍然准确（--verify-types）。

    strict=True（配 --strict）时，缺库也算不通过：默认行为是「缺哪个就跳过
    哪一段并打印提示」，在 CI 里那等于绿灯放过——复核一段都没跑。
    """
    problems = []
    try:
        import cmcrameri.cm as cmc
        seq = set(cmc._cmap_names_sequential)
        div = set(cmc._cmap_names_diverging)
        multi = set(cmc._cmap_names_multi_sequential)
        for name in dir(cmc):
            if name.startswith("_") or name.endswith("_r"):
                continue
            if not hasattr(getattr(cmc, name), "colors"):
                continue
            if name.endswith("S"):
                t = "qual"
            elif name.endswith("O"):
                t = "cyc"
            elif name in div:
                t = "div"
            elif name in multi or name in seq:
                t = "seq"
            else:
                continue
            ours = classify_cmap("科学色图（Crameri）", name)
            if ours != t:
                problems.append(f"Crameri {name}: 静态表 {ours} ≠ 库判定 {t}")
        if set(seq) != set(CMCRAMERI_SEQ):
            problems.append("Crameri 顺序表与库不一致")
        if set(div) != set(CMCRAMERI_DIV):
            problems.append("Crameri 发散表与库不一致")
        if set(multi) != set(CMCRAMERI_MULTI):
            problems.append("Crameri 多色顺序表与库不一致")
    except ImportError:
        if strict:
            problems.append("未安装 cmcrameri：无法复核 Crameri 色阶类型（--strict 下视为不通过）")
        else:
            print("  （未安装 cmcrameri，跳过 Crameri 复核）")
    try:
        from _plotly_utils.colors import sequential, diverging, cyclical
        seq = {n for n in dir(sequential) if n[0].isupper() and not n.endswith("_r")}
        div = {n for n in dir(diverging) if n[0].isupper() and not n.endswith("_r")}
        cyc = {n for n in dir(cyclical) if n[0].isupper() and not n.endswith("_r")}
        for n in seq | div | cyc:
            if n in PLOTLY_CMAP_OVERRIDE:
                continue
            ours = classify_cmap("Plotly 扩展色阶", n)
            if ours is None:
                continue
            want = "seq" if n in seq else ("div" if n in div else "cyc")
            if ours != want:
                problems.append(f"Plotly {n}: 静态表 {ours} ≠ 库判定 {want}")
    except ImportError:
        if strict:
            problems.append("未安装 plotly：无法复核 Plotly 色阶类型（--strict 下视为不通过）")
        else:
            print("  （未安装 plotly，跳过 Plotly 复核）")
    try:
        import palettable.cmocean as cm
        # palettable 把全部 cmocean 条目都放在 sequential 模块（模块划分 ≠ 官方 typology），
        # 与官方 typology 不一致的只提示不报错
        notes = []
        for n in dir(cm.sequential):
            m = re.match(r"^(.*)_(\d+)$", n)
            if not m or m.group(1) not in CMO_CMAP_TYPES:
                continue
            want = CMO_CMAP_TYPES[m.group(1)]
            if want != "seq":
                notes.append(f"cmocean {m.group(1)}: 官方 typology {want}，palettable 模块 sequential")
        for note in notes:
            print("  （提示）", note)
    except ImportError:
        if strict:
            problems.append("未安装 palettable：无法复核 cmocean 色阶类型（--strict 下视为不通过）")
        else:
            print("  （未安装 palettable，跳过 cmocean 复核）")
    return problems


# --------------------------------------------------------------------------
# 采集各来源
# --------------------------------------------------------------------------
def collect_brewer() -> dict:
    """ColorBrewer 定性色 8 套（matplotlib 内置官方 Brewer 定义）+ 官方全部档数子集。

    ColorBrewer 官方为每套方案发布 3–N 类的「子集版」，这里**全档收齐**
    （学术图里 7–12 个类别很常见——多组实验条件、多时间点、多物种；
    拿满版自己截断会丢掉该档的配色意图，官方子集与满版前缀不是同一回事）。
    注意：R 端 scale_*_brewer(pal, n) 在 n < 配色盘长度时走的是**插值**版本
    （如 Set1 3 类在 R 里是 #e41a1c/#ff7f00/#999999），与官方离散子集不是同一组颜色。
    """
    import matplotlib
    from matplotlib import colormaps
    desc = {
        "Set1": "R ColorBrewer 分类色：高区分度定性盘，8 类以内适用",
        "Set2": "分类图常用的一套：柔和但彼此可分，R 的 ColorBrewer 体系里很受欢迎",
        "Set3": "12 色 pastel 分类：类别多时的最后选择，配色偏淡需加描边",
        "Dark2": "深色高饱和分类盘：需要颜色在投影上跳出来时用",
        "Paired": "深浅成对：适合「每个大类下再分两小类」的分组结构",
        "Accent": "8 色强对比小盘：图例密集但类别不多时辨识度高",
        "Pastel1": "粉彩分类：浅色底 / 儿童向科普图，浅底慎用",
        "Pastel2": "粉彩分类（蓝绿倾向）：比 Pastel1 更冷，海洋/科技主题常用",
    }
    out = {}
    for n in ["Set1", "Set2", "Set3", "Dark2", "Paired", "Accent", "Pastel1", "Pastel2"]:
        out["ColorBrewer " + n] = {"c": hexes(colormaps[n].colors), "d": desc[n]}
    # 官方少分类子集（ColorBrewer 官网为每套方案发布的 3…N 类版本，全档收齐）
    try:
        from palettable.colorbrewer import COLOR_MAPS
        qual = COLOR_MAPS["Qualitative"]
        for n in ["Set1", "Set2", "Set3", "Dark2", "Paired", "Accent", "Pastel1", "Pastel2"]:
            if n not in qual:
                continue
            full = [h.upper() for h in out["ColorBrewer " + n]["c"]]
            for cls in sorted((c for c in qual[n] if str(c).isdigit()), key=int):
                cols = qual[n][cls]["Colors"]
                sub_hex = ["#%02X%02X%02X" % tuple(c) for c in cols]
                if sub_hex == full:
                    # 与满版同色（官方子集的最大档 = 满版本身）：满版已单列一条，
                    # 再收一遍就是库里两张一模一样的卡（check_dupes.py 会报）。
                    continue
                out[f"ColorBrewer {n} · {cls} 类"] = {
                    "c": sub_hex,
                    # R 端的取色口径：brewer.pal() 对定性色板逐档写死字面值，
                    # n=3/4 取的就是满版的前 3 / 前 4 个（不是插值）——
                    # 已逐条比对 RColorBrewer 1.1-3 的 R/ColorBrewer.R 源码核对一致。
                    "d": f"ColorBrewer {n} 的 {cls} 类官方离散子集（R 端 brewer.pal({cls}, \"{n}\") 取的就是这 {cls} 个值——定性色板的少类版本是满版的前缀，不做插值）",
                }
    except ImportError:
        print("  （未安装 palettable，跳过 ColorBrewer 少分类子集）")
    return out


def collect_tol() -> dict:
    return {k: {"c": list(v["c"]), "d": v["d"]} for k, v in PAUL_TOL.items()}


def collect_sns() -> dict:
    try:
        import seaborn as sns
    except ImportError:
        print("  （未安装 seaborn，跳过 seaborn 系列）")
        return {}
    desc = {
        "seaborn · deep": "统计图柔和 10 色：默认深度，论文多系列图最省心",
        "seaborn · muted": "更低饱和的 10 色：面积图、堆叠图、大面积填充",
        "seaborn · pastel": "粉彩 10 色：科普与教学场景",
        "seaborn · bright": "高饱和 10 色：远距离观看 / 演示稿",
        "seaborn · dark": "深色 10 色：深色主题幻灯片",
        "seaborn · colorblind": "seaborn 官方以色觉无障碍为目标的 10 色（Okabe-Ito 扩展）；色对较多时仍需叠加线型/标记",
        "seaborn · husl": "husl 均匀取色 6 色：需要临时凑一组好看且均匀的颜色时用",
    }
    out = {}
    for n in ["deep", "muted", "pastel", "bright", "dark", "colorblind", "husl"]:
        key = "seaborn · " + n
        out[key] = {"c": hexes(sns.color_palette(n)), "d": desc[key]}
    # seaborn 官方另发布 6 色精简版（xxx6）：类别不多时比 10 色更清爽
    six_desc = {
        "deep6": "seaborn deep 的 6 色版：3–6 个系列时比 10 色版更清爽",
        "muted6": "seaborn muted 的 6 色版：面积图 / 堆叠图用低饱和 6 色",
        "pastel6": "seaborn pastel 的 6 色版：科普与教学图",
        "bright6": "seaborn bright 的 6 色版：演示稿远距离观看",
        "dark6": "seaborn dark 的 6 色版：深色主题幻灯片",
        "colorblind6": "seaborn colorblind 的 6 色版：色盲友好且色数少，投稿首选",
    }
    for n, d in six_desc.items():
        try:
            out["seaborn · " + n] = {"c": hexes(sns.color_palette(n)), "d": d}
        except (ValueError, KeyError):
            pass
    return out


def collect_tableau() -> tuple:
    """返回 (组内条目, 官方对照值)。

    Tableau 10 / Tableau 20 与 matplotlib tab10 / tab20 是**同一套色**
    （matplotlib 当年直接取 Tableau 命名作默认循环色）——页面上不该出现两张
    一模一样的卡。它们并进「Matplotlib / D3 / 色盲安全」组的
    "tab10 · Tableau 10" / "tab20 · Tableau 20"（一条色板、两个署名）。
    这里仍把官方值取出来，供 merge_dual_credit() 核对两边的色集是否仍逐一相等；
    一旦上游换了值（不再相等），就单列回 Tableau 组，不与 matplotlib 那条混为一套。
    """
    try:
        import palettable.tableau as tb
    except ImportError:
        print("  （未安装 palettable，跳过 Tableau 官方色板）")
        return {}, {}
    out = {
        "Tableau 色盲安全 10": {"c": hexes(tb.ColorBlind_10.hex_colors),
                                "d": "Tableau 官方色盲安全 10 色：蓝橙灰三族各配深浅档，浅色可用于填充"},
    }
    # Tableau 官方另发布三套「同色相、明度更统一」的十色/九色：Light（浅底最清楚）、
    # Medium（中等明度，打印与投影都稳）、TrafficLight（红黄绿三色的语义盘）。
    # 三套都是官方发布的独立色板，与 Tableau 10 / 20 不是同一套色。
    extra = [
        ("Tableau Light 10", "TableauLight_10",
         "Tableau Light 10 色：同一组色相的浅明度版本，白底图表里对比最足"),
        ("Tableau Medium 10", "TableauMedium_10",
         "Tableau Medium 10 色：中间明度的十色，深浅底都不刺眼，商务报表常用"),
        ("TrafficLight 9", "TrafficLight_9",
         "Tableau TrafficLight 9 色：红黄绿语义盘（交通灯），适合状态类图表；"
         "红绿色觉障碍下不可靠，别单独用"),
    ]
    for label, attr, desc in extra:
        m = getattr(tb, attr, None)
        if m is None:
            continue
        out[label] = {"c": hexes(m.hex_colors), "d": desc}
    official = {
        "Tableau 10": hexes(tb.Tableau_10.hex_colors),
        # 官方 Tableau 20 = 10 色相 × 深浅两档（深浅交替排列），**不是**「Tableau 10 的前 10 个」
        # （前 10 个里混着浅色、还缺 5 个深色色相）。
        "Tableau 20": hexes(tb.Tableau_20.hex_colors),
    }
    return out, official


def collect_carto() -> dict:
    try:
        import palettable.cartocolors as cc
    except ImportError:
        print("  （未安装 palettable，跳过 CARTO Colors）")
        return {}
    desc = {
        "Bold": "CARTO Bold：饱和度较高，10 色彼此拉得开",
        "Pastel": "CARTO Pastel：浅色柔和，适合大面积填充",
        "Prism": "CARTO Prism：蓝紫主导的沉稳 10 色",
        "Safe": "CARTO Safe：以色觉安全为目标的低饱和 10 色；并非明度等距，灰度打印仍需线型",
        "Vivid": "CARTO Vivid：明亮活泼，科普与汇报可用",
        "Antique": "CARTO Antique：复古低饱和 10 色",
    }
    out = {}
    for key, label in [("Bold_10", "Bold"), ("Pastel_10", "Pastel"), ("Prism_10", "Prism"),
                       ("Safe_10", "Safe"), ("Vivid_10", "Vivid"), ("Antique_10", "Antique")]:
        m = getattr(cc.qualitative, key)
        out["CARTO " + label] = {"c": hexes(m.hex_colors), "d": desc[label]}
    return out


def collect_plotly() -> dict:
    try:
        import plotly.express as px
    except ImportError:
        print("  （未安装 plotly，跳过 Plotly 分类色）")
        return {}
    desc = {
        "G10": "Plotly G10：Google 系 10 色，饱和清爽",
        "T10": "Plotly T10：Tableau 系柔和 10 色",
        "Alphabet": "Plotly Alphabet 26 色：类别极多时的字母编号配色",
        "Dark24": "Plotly Dark24：24 色深色环",
        "Light24": "Plotly Light24：24 色浅色环",
        "Plotly": "Plotly 默认 10 色：仪表盘风格，饱和度较高",
    }
    out = {}
    q = px.colors.qualitative
    for key, label in [("G10", "G10"), ("T10", "T10"), ("Alphabet", "Alphabet"),
                       ("Dark24", "Dark24"), ("Light24", "Light24"), ("Plotly", "Plotly")]:
        if not hasattr(q, key):
            continue
        out["Plotly " + label] = {"c": hexes(getattr(q, key)), "d": desc[label]}
    return out


def collect_ggsci() -> dict:
    """ggsci（PyPI）：期刊 + 生物信息学主题色板。"""
    try:
        from ggsci.data import PALETTES
    except ImportError:
        print("  （未安装 ggsci，跳过期刊 / 生信色板）")
        return {}, {}
    journals = {}
    jdesc = {
        "npg": "NPG 期刊图表风格 10 色（ggsci 提炼，非官方标准）：Nature 系常见配色",
        "aaas": "AAAS / Science 期刊图表风格 10 色（ggsci 提炼，非官方标准）：高饱和深色系",
        "nejm": "NEJM 期刊图表风格 8 色（ggsci 提炼，非官方标准）：常见医学论文配色",
        "lancet": "Lancet 期刊图表风格 9 色（ggsci 提炼，非官方标准）",
        "jama": "JAMA 期刊图表风格 7 色（ggsci 提炼，非官方标准）：灰绿基调，柔和",
        "bmj": "BMJ 期刊图表风格 9 色（ggsci 提炼，非官方标准）",
        "jco": "JCO 期刊图表风格 10 色（ggsci 提炼，非官方标准）",
        "frontiers": "Frontiers 期刊图表风格 10 色（ggsci 提炼，非官方标准）",
    }
    for key, label in [("npg", "NPG · Nature"), ("aaas", "AAAS · Science"), ("nejm", "NEJM"),
                       ("lancet", "Lancet"), ("jama", "JAMA"), ("bmj", "BMJ"),
                       ("jco", "JCO"), ("frontiers", "Frontiers")]:
        if key not in PALETTES:
            continue
        vals = list(PALETTES[key].values())[0]
        if not all(isinstance(v, str) and v.startswith("#") for v in vals):
            continue
        journals[label] = {"c": [v.upper() for v in vals], "d": jdesc[key]}

    bio = {}
    bdesc = {
        "ucscgb": "UCSC 基因组浏览器 26 色：染色体/基因组学界通用",
        "gsea": "Broad Institute GSEA 12 色：富集分析通路图惯例配色",
        "primer": "GitHub Primer 17 色：开发者工具配色，兼顾深浅底",
        "atlassian": "Atlassian 分类 8 色：企业级数据可视化常用",
        "igv": "IGV（整合基因组查看器）51 色：基因组注释与样本分组的扩展分类色",
    }
    for key, label in [("ucscgb", "UCSC Genome Browser 26"), ("gsea", "GSEA Broad 12"),
                       ("primer", "GitHub Primer 17"), ("atlassian", "Atlassian 分类八色"),
                       ("igv", "IGV 基因组浏览器 51 色")]:
        if key not in PALETTES:
            continue
        vals = list(PALETTES[key].values())[0]
        if not all(isinstance(v, str) and v.startswith("#") for v in vals):
            continue
        bio[label] = {"c": [v.upper() for v in vals], "d": bdesc.get(key, "")}

    # COSMIC 的另两套：站内另有「COSMIC 癌症特征」（十大特征 · 浅色版，来自
    # DATA.fun）；「突变特征替换签名」是 COSMIC 突变特征（mutation signature）的
    # 标准配色，肿瘤基因组论文里按特征分类着色时直接用它。
    cosmic_desc = {
        "hallmarks_dark": "COSMIC 十大癌症特征 · 暗色版（Wellcome Sanger COSMIC）："
                          "深色版投影 / 深色主题下更清楚",
        "signature_substitutions": "COSMIC 突变特征替换签名 6 色：按碱基替换类型"
                                  "（C>A / C>G / C>T / T>C / T>G / T>A）着色，"
                                  "肿瘤基因组论文的标准做法",
    }
    cosmic = PALETTES.get("cosmic") or {}
    for key, desc in cosmic_desc.items():
        vals = cosmic.get(key)
        if not vals:
            continue
        vals = list(vals)
        if not all(isinstance(v, str) and v.startswith("#") for v in vals):
            continue
        bio[f"COSMIC {'十大特征 · 暗色版' if key == 'hallmarks_dark' else '突变特征替换签名'}"] = {
            "c": [v.upper() for v in vals], "d": desc}
    return journals, bio


def collect_framework() -> dict:
    """前端框架 / 图表库 / 开发者主题色板。

    值来自 tools/data/framework_palettes_source.json —— 那是 tools/refresh_framework_palettes.py
    从 npm 官方包里抽出来的快照（CI 里没有 npm 与网络，故把值冻在仓库里）。
    这里负责把快照里的色值配上中文说明；快照缺文件时整段跳过并提示。
    """
    if not FRAMEWORK_SRC.exists():
        print("  （未找到 tools/data/framework_palettes_source.json，跳过框架 / 图表库色板）")
        return {}
    try:
        doc = json.loads(FRAMEWORK_SRC.read_text(encoding="utf-8"))
    except ValueError as e:
        print(f"  （framework_palettes_source.json 解析失败：{e}，跳过框架 / 图表库色板）")
        return {}
    out = {}
    for section, items in (doc.get("sections") or {}).items():
        bucket = {}
        for name, item in items.items():
            cols = [str(c).upper() for c in item.get("c", [])]
            if len(cols) < 3:
                continue
            d = FRAMEWORK_DESC.get(name)
            if not d:
                print(f"  （框架色板「{name}」缺中文说明，先在 FRAMEWORK_DESC 里补上）")
                continue
            bucket[name] = {"c": cols, "d": d}
        if bucket:
            out[section] = bucket
    return out


def _pypalettes_load(name):
    """从 pypalettes 取一套色板（它返回带 alpha 的 8 位 HEX，统一截成 6 位）。"""
    import pypalettes
    cols = pypalettes.load_palette(name)
    return [str(c)[:7].upper() for c in cols]


def collect_wesanderson() -> dict:
    """Wes Anderson 电影配色（palettable 的 wesanderson 组：37 套）。"""
    try:
        import palettable.wesanderson as wa
    except ImportError:
        print("  （未安装 palettable，跳过 Wes Anderson 电影配色）")
        return {}
    import re as _re
    out = {}
    for attr in dir(wa):
        if not _re.fullmatch(r"[A-Za-z]+\d*_\d+", attr):
            continue
        mod = getattr(wa, attr)
        cols = hexes(mod.hex_colors)
        base = attr.rsplit("_", 1)[0]
        label = _re.sub(r"(\D)(\d+)$", r"\1 \2", base)
        out["Wes Anderson · " + label] = {
            "c": cols,
            "d": f"取自 Wes Anderson 电影的视觉基调（{len(cols)} 色）：饱和与撞色明显，"
                 f"适合插画式图表与专题封面；与学术配色的克制感不同",
        }
    return out


def collect_metbrewer() -> dict:
    """MetBrewer 美术馆配色（pypalettes → R 包 MetBrewer，56 套）。"""
    try:
        import pypalettes  # noqa: F401
    except ImportError:
        print("  （未安装 pypalettes，跳过 MetBrewer 美术馆配色）")
        return {}
    out = {}
    for name in METBREWER_NAMES:
        try:
            cols = _pypalettes_load(name)
        except Exception as e:
            # 注意：这里把异常打出来——跳过 ≠ 对上了（上游改了色板名 / 抽取 API
            # 变了 / 值格式变了，操作者不该只看到「重采结果里没有这一套」）。
            print("  ! 跳过 %s：%s" % (name, str(e)[:120]))
            continue
        if len(cols) < 3:
            continue
        out["MetBrewer · " + name] = {
            "c": cols,
            "d": f"大都会艺术博物馆藏画的取色盘（{len(cols)} 色，MetBrewer 包）："
                 f"饱和柔和、题材感强，适合数据插画与专题图",
        }
    return out


def collect_khroma() -> dict:
    """khroma 的定性色盘（pypalettes → R 包 khroma，感知均匀 + 色觉友好）。"""
    try:
        import pypalettes  # noqa: F401
    except ImportError:
        print("  （未安装 pypalettes，跳过 khroma 定性色盘）")
        return {}
    out = {}
    for name, desc in KHQROMA_QUAL.items():
        try:
            cols = _pypalettes_load(name)
        except Exception as e:
            # 注意：这里把异常打出来——跳过 ≠ 对上了（上游改了色板名 / 抽取 API
            # 变了 / 值格式变了，操作者不该只看到「重采结果里没有这一套」）。
            print("  ! 跳过 %s：%s" % (name, str(e)[:120]))
            continue
        if len(cols) < 3:
            continue
        out[name] = {"c": cols, "d": desc}
    return out


def collect_maxdist() -> dict:
    """最大可分辨度色盘（pypalettes → R 包 pals / Polychrome）。"""
    try:
        import pypalettes  # noqa: F401
    except ImportError:
        print("  （未安装 pypalettes，跳过最大可分辨度色盘）")
        return {}
    out = {}
    for label, (name, desc) in MAXDIST_PALS.items():
        try:
            cols = _pypalettes_load(name)
        except Exception as e:
            # 注意：这里把异常打出来——跳过 ≠ 对上了（上游改了色板名 / 抽取 API
            # 变了 / 值格式变了，操作者不该只看到「重采结果里没有这一套」）。
            print("  ! 跳过 %s：%s" % (name, str(e)[:120]))
            continue
        if len(cols) < 3:
            continue
        out[label] = {"c": cols, "d": desc}
    return out


def collect_tools() -> tuple:
    """Matplotlib / D3 / Okabe-Ito 三类工具默认色。返回 (组内条目, D3 官方对照值)。

    tab10 / tab20 / tab20b / tab20c 与 Tableau / D3 官方的同名色板**色集完全相同**
    （matplotlib 当年直接取 Tableau 命名作默认循环色；tab20b/c 引自 D3），
    合并成一条、名字同时带两个出处：「tab10 · Tableau 10」。
    D3 官方值仍然取出来核对：两边色集不再相等时（上游改了值），
    merge_dual_credit() 会把 D3 那几条单列回去，不硬说「同一套色」。
    """
    import matplotlib
    from matplotlib import colormaps
    out = {
        "tab10 · Tableau 10": {
            "c": hexes(colormaps["tab10"].colors),
            "d": "matplotlib 默认循环色（tab10）：不显式设置颜色时按此顺序取色；"
                 "与 Tableau 官方 Tableau 10 是同一套色（matplotlib 当年沿用 Tableau 命名）",
        },
        "tab20 · Tableau 20": {
            "c": hexes(colormaps["tab20"].colors),
            "d": "matplotlib 扩展 20 色（tab20）：深浅成对，10 条以上曲线时用它；"
                 "与 Tableau 官方 Tableau 20 是同一套色",
        },
        "tab20b · D3 category20b": {
            "c": hexes(colormaps["tab20b"].colors),
            "d": "matplotlib tab20b：五组色相 × 四档明度的 20 色扩展，深浅成组；"
                 "与 D3 schemeCategory20b 是同一套色（matplotlib 引自 D3）",
        },
        "tab20c · D3 category20c": {
            "c": hexes(colormaps["tab20c"].colors),
            "d": "matplotlib tab20c：五组色相 × 四档明度的 20 色扩展，深浅成组；"
                 "与 D3 schemeCategory20c 是同一套色（matplotlib 引自 D3）",
        },
    }
    d3_official = {}
    try:
        from ggsci.data import PALETTES
        for key, label, d in [
            ("observable", "Observable 10", "Observable 数据杂志默认 10 色：低饱和、屏幕友好"),
        ]:
            if key not in PALETTES:
                continue
            vals = list(PALETTES[key].values())[0]
            if all(isinstance(v, str) and v.startswith("#") for v in vals):
                out[label] = {"c": [v.upper() for v in vals], "d": d}
        # D3 官方 schemeCategory10 / 20 / 20b / 20c：与 matplotlib 的 tab10 / tab20 /
        # tab20b / tab20c 逐色相同（matplotlib 的 tab20b/c 本就引自 D3），
        # 因此**不单列**——合并进上面那四条双署名条目。这里只留官方值供核对。
        for key in ("category10", "category20", "category20b", "category20c"):
            vals = PALETTES.get("d3", {}).get(key)
            if vals and all(isinstance(v, str) and v.startswith("#") for v in vals):
                d3_official["D3 " + key] = [v.upper() for v in vals]
    except ImportError:
        # 别静默跳过：缺 ggsci 时丢的不只是「Observable 10」这一条色板——
        # D3 官方的 schemeCategory10/20/20b/20c 也取不到，merge_dual_credit()
        # 就没有对照值可核，「同一套色」的说法不再被验证过。
        print("  （未安装 ggsci，跳过 Observable 10 与 D3 官方对照值）")
    # Okabe-Ito 全 8 色（Nature Methods 推荐）
    okabe = ["#E69F00", "#56B4E9", "#009E73", "#F0E442", "#0072B2", "#D55E00", "#CC79A7", "#000000"]
    out["Okabe-Ito（色盲友好·推荐）"] = {
        "c": okabe,
        "d": "Nature Methods 推荐的无障碍 8 色；蓝色盲下橙 #E69F00 与粉紫 #CC79A7 偏近（ΔE≈11），多线图务必叠线型",
    }
    return out, d3_official


# 同色不同署名 → 合并成一条。matplotlib 与 Tableau / D3 的同名官方色板色值逐一
# 相等：页面上会出现两张一模一样的卡，库里是两份重复色值，「相近色板」搜索
# 还会把它们互相顶掉。

# 合并后旧名进 PAL_RENAME（老收藏 / 老分享链接照常解析），
# 别名进 PAL_NICK（搜任一名字都命中）。

# 表里记的是「官方对照名 → 站内合并名」：对照名那一侧如果还在（色集已不等于
# 合并名那条），就单列回各自的组——上游换了值时，「同一套色」的说法就不成立了。
DUAL_CREDIT = [
    # (站内合并名, 官方对照名列表)
    # 合并的前提是「对照侧的官方色集与合并名那条逐一相等」。
    # 不等（上游各自改过值）→ 把对照名单列回它自己的组，两套并存，不硬并。
    ("tab10 · Tableau 10", ["Tableau 10", "D3 category10"]),
    ("tab20 · Tableau 20", ["Tableau 20", "D3 category20"]),
    ("tab20b · D3 category20b", ["D3 category20b"]),
    ("tab20c · D3 category20c", ["D3 category20c"]),
]
# 对照名单列时归到哪个组
DUAL_CREDIT_GROUP = {
    "Tableau 10": "Tableau 官方色板",
    "Tableau 20": "Tableau 官方色板",
    "D3 category10": "Matplotlib / D3 / 色盲安全",
    "D3 category20": "Matplotlib / D3 / 色盲安全",
    "D3 category20b": "Matplotlib / D3 / 色盲安全",
    "D3 category20c": "Matplotlib / D3 / 色盲安全",
}
# 合并前**对外发过**的旧名 → 新名（前端 PAL_RENAME 用）。「对外发过」= 站内以
# 这个名字发过卡片：老收藏 / 老分享链接里存的就是它，合并后必须能折算回新名，
# 否则老收藏会在收藏页消失。从未作为卡片发过的（D3 category10/20）不在表里。
DUAL_CREDIT_OLD_NAMES = {
    "Tableau 10": "tab10 · Tableau 10",
    "Tableau 20": "tab20 · Tableau 20",
    "tab10 · 默认循环色": "tab10 · Tableau 10",
    "tab20 · 20 色": "tab20 · Tableau 20",
    "tab20b · 20 色": "tab20b · D3 category20b",
    "tab20c · 20 色": "tab20c · D3 category20c",
    "D3 category20b": "tab20b · D3 category20b",
    "D3 category20c": "tab20c · D3 category20c",
}


def merge_dual_credit(sections: dict, official: dict) -> list:
    """把「同色不同署名」的色板合并成一条；色集不再相等的不合并。

    official：对照侧的官方色值 {名字: [HEX, ...]}。
    返回实际发生合并的对照名列表（供日志用）。
    """
    merged = []
    for main_name, counterparts in DUAL_CREDIT:
        main_item = None
        for items in sections.values():
            if main_name in items:
                main_item = items[main_name]
                break
        if not main_item:
            continue
        for other_name in counterparts:
            vals = official.get(other_name)
            if not vals:
                continue
            if set(vals) == set(main_item["c"]):
                merged.append(other_name)   # 同一套色 → 只留合并名那一条
            else:
                # 上游色值已分叉：两边是不同的色板，各存各的，不硬并
                sections.setdefault(DUAL_CREDIT_GROUP[other_name], {})[other_name] = {
                    "c": vals,
                    "d": f"{other_name}：与 {main_name} 同源但色值已不同（上游各自更新过），两套并存",
                }
    return merged


# --------------------------------------------------------------------------
# 主流程
# --------------------------------------------------------------------------
def build_pals() -> dict:
    print("采集标准色板库 …")
    sections = {}
    sections["期刊色板 · ggsci"] = collect_ggsci()[0]
    sections["ColorBrewer 分类色"] = collect_brewer()
    sections["Paul Tol 系列"] = collect_tol()
    sections["seaborn 系列"] = collect_sns()
    tableau_items, tableau_official = collect_tableau()
    sections["Tableau 官方色板"] = tableau_items
    sections["CARTO Colors"] = collect_carto()
    sections["Plotly 分类色"] = collect_plotly()
    sections["生物信息学与工具"] = collect_ggsci()[1]
    sections["通用与无障碍"] = dict(IBM_CVD_SAFE, **GGPLOT2_HUE)
    tool_items, d3_official = collect_tools()
    sections["Matplotlib / D3 / 色盲安全"] = tool_items
    # MATLAB 默认颜色顺序（手写常量，出处见文件头的 MATLAB_DEFAULTS）
    sections["MATLAB 默认色"] = dict(MATLAB_DEFAULTS)
    # 主流图表库默认色 / UI 框架主题色 / 开发者主题配色（npm 官方包的值）
    # 电影与美术馆配色（palettable / pypalettes）
    # khroma 色觉友好定性盘、最大可分辨度色盘
    sections.update(collect_framework())
    sections["Wes Anderson 电影配色"] = collect_wesanderson()
    sections["MetBrewer 美术馆配色"] = collect_metbrewer()
    sections["khroma 定性色盘"] = collect_khroma()
    sections["最大可分辨度色盘"] = collect_maxdist()
    # 同色不同署名合并：matplotlib 与 Tableau / D3 的同名官方色板色集相同，
    # 合并成一条双署名条目，别在库里存两份一模一样的色值。
    official = {}
    official.update(tableau_official)
    official.update(d3_official)
    merged = merge_dual_credit(sections, official)
    if merged:
        print("  同色不同署名已合并：" + "、".join(merged))
    # 空段剔除（缺库时）
    return {k: v for k, v in sections.items() if v}


def cmaps_extra(existing_cmaps=()) -> dict:
    """新增三个 colormap 分组：Crameri 科学色图、cmocean 海洋、Plotly 扩展。"""
    groups = {}
    try:
        import cmcrameri.cm as cmc
        import matplotlib
        names = [n for n in dir(cmc)
                 if not n.startswith("_") and not n.endswith("_r")
                 and isinstance(getattr(cmc, n), matplotlib.colors.Colormap)]
        groups["科学色图（Crameri）"] = [[n, sample_cmap(getattr(cmc, n))] for n in sorted(names)]
    except ImportError:
        print("  （未安装 cmcrameri，跳过科学色图分组）")
    try:
        import palettable.cmocean as cm
        entries = []
        for kind in ("sequential", "diverging"):
            mod = getattr(cm, kind)
            # cmocean 以 Algae_3 … Algae_20 这样的「离散级数」存放；
            # 每族取级数最多的那个，用它的 mpl_colormap 插值出连续色阶
            fams = {}
            for n in [x for x in dir(mod) if not x.startswith("_") and not x.endswith("_r")]:
                m = re.match(r"^(.*)_(\d+)$", n)
                if not m:
                    continue
                base, num = m.group(1), int(m.group(2))
                if base not in fams or num > fams[base][0]:
                    fams[base] = (num, getattr(mod, n))
            for base in sorted(fams):
                num, m = fams[base]
                entries.append([CMO_RENAME.get(base, base), sample_cmap(m.mpl_colormap)])

        if entries:
            groups["海洋与地理（cmocean）"] = entries
    except ImportError:
        print("  （未安装 palettable，跳过 cmocean 分组）")
    try:
        import seaborn as sns
        import matplotlib
        # seaborn 自带的四条感知均匀顺序色阶（rocket / mako 深色向亮、
        # flare / crest 亮色向深）——Python 用户最熟的 seaborn 自己的色阶。
        names = [("rocket", "rocket"), ("mako", "mako"), ("flare", "flare"), ("crest", "crest")]
        entries = []
        for label, attr in names:
            try:
                cm = sns.color_palette(attr, as_cmap=True)
            except (ValueError, KeyError, AttributeError):
                continue
            entries.append([label, sample_cmap(cm)])
        if entries:
            groups["seaborn 感知色阶"] = entries
    except ImportError:
        print("  （未安装 seaborn，跳过 seaborn 感知色阶分组）")
    try:
        import plotly.express as px
        import matplotlib
        # 跳过与既有分组重名的（matplotlib 60 条 + Crameri + cmocean），避免同一色阶出现两次
        skip = {n.lower() for grp in existing_cmaps for n, _ in grp}
        try:
            import cmcrameri.cm as cmc
            skip |= {n.lower() for n in dir(cmc)
                     if not n.startswith("_") and isinstance(getattr(cmc, n), matplotlib.colors.Colormap)}
        except ImportError:
            pass
        try:
            import palettable.cmocean as cm
            for kind in ("sequential", "diverging"):
                mod = getattr(cm, kind)
                skip |= {re.sub(r"_\d+$", "", n).lower() for n in dir(mod)
                         if not n.startswith("_") and not n.endswith("_r")}
        except ImportError:
            pass
        seq, div, cyc = [], [], []
        for attr, bucket in (("sequential", seq), ("diverging", div), ("cyclical", cyc)):
            mod = getattr(px.colors, attr)
            for n in [x for x in dir(mod) if not x.startswith("_")]:
                if n.endswith("_r") or n.lower() in skip:
                    continue
                v = getattr(mod, n)
                if not isinstance(v, list):
                    continue
                bucket.append([n, sample_cmap(_PlotlyCmap(v))])
        if seq:
            groups["Plotly 扩展色阶"] = seq + div + cyc
    except ImportError:
        print("  （未安装 plotly，跳过 Plotly 扩展色阶分组）")
    return groups


class _PlotlyCmap:
    """把 plotly 的颜色列表包装成 colormap 接口，便于统一采样。"""

    def __init__(self, colors):
        import matplotlib
        # plotly 的颜色可能是 'rgb(r,g,b)' 字符串，先统一成 #RRGGBB 再建查表
        self.colors = [hex1(c) for c in colors]
        self.lut = matplotlib.colors.LinearSegmentedColormap.from_list("x", self.colors)

    def __call__(self, x):
        return self.lut(x)


def main():
    ap = argparse.ArgumentParser(description="标准色板库数据构建")
    ap.add_argument("--cmaps", action="store_true", help="追加 Crameri / cmocean / seaborn / Plotly 四个 colormap 分组")
    ap.add_argument("--cmap-types", action="store_true", help="标注 DATA.cmapTypes（colormap 类型）并回写")
    ap.add_argument("--verify-types", action="store_true", help="用本地各库复核静态类型表")
    ap.add_argument("--check", action="store_true", help="只读核对新段")
    ap.add_argument("--check-values", action="store_true",
                    help="重采一遍标准色板库，与 data.js 里的色值逐条比对（需各官方库）")
    ap.add_argument("--check-cmaps", action="store_true",
                    help="重采一遍色阶（DATA.cmaps），与 data.js 里的 11 个色标逐条比对（需各官方库）")
    ap.add_argument("--strict", action="store_true",
                    help="与 --verify-types 同用：缺少复核用的第三方库也算不通过（CI 用）")
    args = ap.parse_args()

    if args.check:
        sys.exit(check())

    if args.check_values:
        data, _ = load_data()
        problems = check_values(data)
        if problems:
            print(f"发现 {len(problems)} 个问题：")
            for p in problems:
                print("  ✗", p)
            sys.exit(1)
        # 结论要按两种口径分开说（见 FROZEN_SNAPSHOT_GROUPS 的说明）：对仓库内
        # 冻结的那几组，比对的另一端**不是上游官方源**——说成「与官方源逐色
        # 一致」是夸大（上游漂移它发现不了）。
        n_up = n_fr = 0
        for grp, items in (data.get("pals") or {}).items():
            if grp in FROZEN_SNAPSHOT_GROUPS:
                n_fr += len(items)
            else:
                n_up += len(items)
        print("✓ 标准色板库逐色一致（重采结果与 data.js 完全相同）")
        print(f"  · 与**上游库**重采逐色比对：{n_up} 套"
              f"（这一类能发现上游升版带来的漂移）")
        print(f"  · 与**仓库内冻结快照**逐色比对：{n_fr} 套"
              f"（{len(FROZEN_SNAPSHOT_GROUPS)} 组："
              + "、".join(sorted(set(FROZEN_SNAPSHOT_GROUPS.values())))
              + "）——这一类只能发现「有人手改了 data.js 的色值」，"
                "发现不了上游漂移")
        return

    if args.check_cmaps:
        data, _ = load_data()
        problems = check_cmaps_values(data)
        if problems:
            print("发现 %d 个问题：" % len(problems))
            for p in problems:
                print("  ✗", p)
            sys.exit(1)
        n = sum(len(v) for v in (data.get("cmaps") or {}).values())
        print("✓ 色阶与上游逐条一致（%d 条色阶 × 11 个色标，重采结果与 data.js 完全相同）" % n)
        return

    if args.verify_types:
        problems = verify_cmap_types(strict=args.strict)
        if problems:
            print(f"发现 {len(problems)} 个问题：")
            for p in problems:
                print("  ✗", p)
            sys.exit(1)
        print("✓ colormap 类型表与本地各库一致")
        return

    data, _ = load_data()
    # 可选依赖（palettable/ggsci 等）缺失时 build_pals() 只会得到部分分组，
    # 直接回写会把 data.js 里的完整色板库裁掉。守门：写入前逐名比对，
    # 「现有数据里有、这次没能重建」的色板一律不算数（合并掉的旧名除外）。
    if not args.cmaps and not args.cmap_types:
        sections_preview = build_pals()
        existing_names = {n for v in data.get("pals", {}).values() for n in v}
        preview_names = {n for v in sections_preview.values() for n in v}
        expected_gone = {old for old, new in DUAL_CREDIT_OLD_NAMES.items() if new in preview_names}
        lost = existing_names - preview_names - expected_gone
        if lost:
            print(f"⚠ 有 {len(lost)} 套色板没能重建（如 {sorted(lost)[:5]}）——"
                  f"多半是可选依赖缺失，放弃回写（安装 palettable/ggsci 等后重跑，"
                  f"或带 --check 只读核对）")
            sys.exit(1)
    if args.cmaps:
        # 去重基准只取原始 matplotlib 分组，避免把上一轮生成的扩展组也算进「已存在」
        extra_groups = {"科学色图（Crameri）", "海洋与地理（cmocean）", "Plotly 扩展色阶",
                        "seaborn 感知色阶"}
        base = [v for k, v in data.get("cmaps", {}).items() if k not in extra_groups]
        groups = cmaps_extra(base)
        if not groups:
            print("没有任何 colormap 分组可写入（缺少可选依赖？）")
            sys.exit(1)
        cmaps = data.get("cmaps", {})
        for g, entries in groups.items():
            cmaps[g] = entries
        # 缺库时给出明确的「哪一组是旧的」提示。合并的语义是「只更新能重建的
        # 那几组」，所以缺 cmcrameri / plotly 时旧的那组会原样留着——数据不丢，
        # 但对用户是静默的。这里逐组点名：哪个库缺、哪组因此没更新。
        want = {"科学色图（Crameri）": "cmcrameri",
                "海洋与地理（cmocean）": "cmocean",
                "seaborn 感知色阶": "seaborn",
                "Plotly 扩展色阶": "plotly"}
        for g, lib in want.items():
            if g not in groups:
                keep = len(cmaps.get(g, []))
                print(f"⚠ 本机没有 {lib}，「{g}」这 {keep} 条保留旧值未重新采样"
                      f"（pip install {lib} 后重跑本命令即可刷新）")
        data["cmaps"] = cmaps
        n = sum(len(v) for v in groups.values())
        print(f"新增 {n} 条 colormap，分 {len(groups)} 组")
        types = cmap_types(cmaps)
        data["cmapTypes"] = types
        print(f"colormap 类型标注：{len(types)} 条")
        write_data(data)
        return

    if args.cmap_types:
        cmaps = data.get("cmaps", {})
        types = cmap_types(cmaps)
        data["cmapTypes"] = types
        total = sum(len(v) for v in cmaps.values())
        if len(types) != total:
            missing = [en[0] for g, es in cmaps.items() for en in es if en[0] not in types]
            print(f"⚠ 有 {total - len(types)} 条 colormap 无法判定类型：{missing}")
        print(f"colormap 类型标注：{len(types)} / {total} 条")
        write_data(data)
        return

    sections = build_pals()
    data["pals"] = sections
    data["schemes"] = SCHEMES
    # 旧的三段（期刊 / D3 / 色盲安全）已被 pals 中同名分组取代，删除避免两处维护
    for legacy in ("journals", "d3", "colorblind"):
        data.pop(legacy, None)
    # mpl 段（tab10 / tab20 的官方留档）与标准色板库里的「tab10 · Tableau 10 /
    # tab20 · Tableau 20」是**同一份色值**，而全站没有一处 JS 读它——纯重复的
    # 第二真值。官方值核对改由 build_data.py --sync-matplotlib 比对标准色板库那份。
    data.pop("mpl", None)
    n = sum(len(v) for v in sections.values())
    print(f"标准色板库：{len(sections)} 组来源，{n} 套色板；场景方案 {len(SCHEMES)} 条")
    write_data(data)


# ------------------------------------------------------------------ --check
# 官方色板本身就含重复色的（IGV 51 色里 #CC9900 / #99CC00 各出现两次），豁免重复校验
DUP_EXEMPT = {"IGV 基因组浏览器 51 色"}


# ---------------------------------------------------------- --check-cmaps
# 色阶（DATA.cmaps）的采样色值缺一道看守：--check-values 只比 data["pals"]
# （标准色板库），build_data.py --check 也只查「是不是 11 个色标」，都不查色值。

# 这一段把重采口径变成**只读比对**：重采一遍，逐条与 data.js 对。
# （实测把 viridis 第一个色标改成 #FF0000，各道检查**全部照过**。）
EXTRA_CMAP_GROUPS = {"科学色图（Crameri）", "海洋与地理（cmocean）",
                      "seaborn 感知色阶", "Plotly 扩展色阶"}


def sample_mpl_cmaps():
    """重采 matplotlib 那几组色阶（口径与 tools/build_data.py --sample-cmaps 完全一致）。

    返回 (分组 → [[名, 11 个色标]]), None)；本机没有 matplotlib 时返回 (None, 原因)。
    """
    try:
        import matplotlib
        from matplotlib import colormaps
    except ImportError:
        return None, "未安装 matplotlib"
    import build_data  # 只为拿 CMAP_GROUPS（同一份分组表，别处再抄一份就会漂）
    out = {}
    for grp, names in build_data.CMAP_GROUPS.items():
        entries = []
        for name in names:
            if name not in colormaps:
                continue
            vals = [matplotlib.colors.to_hex(colormaps[name](i / 10)).upper()
                    for i in range(11)]
            entries.append([name, vals])
        if entries:
            out[grp] = entries
    return out, None


def check_cmaps_values(data) -> list:
    """重采一遍各来源的色阶，与 data.js 的 cmaps 逐条比对（只读）。

    三条都查：站内缺的、上游没有的、色值不一样的。
    缺库的组**不算通过**——那一组等于没人看。
    """
    problems = []
    upstream = {}
    mpl, err = sample_mpl_cmaps()
    if mpl is None:
        problems.append("%s：无法复核色阶色值" % err)
    else:
        upstream.update(mpl)
    # 扩展组的去重基准只取非扩展组（与 --cmaps 写入时完全同一口径）
    base = [es for g, es in (data.get("cmaps") or {}).items()
            if g not in EXTRA_CMAP_GROUPS]
    groups = cmaps_extra(base)
    for g in sorted(EXTRA_CMAP_GROUPS):
        if g not in groups:
            problems.append("缺库：%s 这一组无法复核色阶色值" % g)
    upstream.update(groups)

    ours = data.get("cmaps") or {}
    for grp, entries in upstream.items():
        o = {n: list(c) for n, c in ours.get(grp, [])}
        u = dict((n, list(c)) for n, c in entries)
        for n in sorted(u):
            if n not in o:
                problems.append("cmaps/%s/%s：站内缺这条色阶" % (grp, n))
            elif o[n] != u[n]:
                diff = [(i + 1, a, b) for i, (a, b) in enumerate(zip(o[n], u[n])) if a != b]
                extra = "" if len(o[n]) == len(u[n]) else "（长度也不同：%d vs %d）" % (len(o[n]), len(u[n]))
                problems.append("cmaps/%s/%s：色值与上游不一致，%d 处不同（如第 %d 个 %s ≠ %s）%s"
                                % (grp, n, len(diff), diff[0][0], diff[0][1], diff[0][2], extra) if diff
                                else "cmaps/%s/%s：色值与上游不一致%s" % (grp, n, extra))
        for n in sorted(o):
            if n not in u:
                problems.append("cmaps/%s/%s：站内多出这条色阶（上游已没有）" % (grp, n))
    for grp in sorted(ours):
        if grp not in upstream:
            problems.append("cmaps/%s：这一组没采到上游样本，无法核对色值" % grp)
    return problems


# 「--check-values 逐色核对」的两种口径，必须在结论里说清楚，不能混成一句
# 「与官方源逐色一致」。上游库口径：重采用的是**本机装着的第三方库**
# （ggsci / palettable / seaborn / plotly / matplotlib / khroma …），能发现「上游升了版」。

# 仓库内冻结口径：重采用的是**仓库里冻着的常量或快照**（Paul Tol / IBM /
# ggplot2 / MATLAB 的手写常量表，以及 tools/data/framework_palettes_source.json），
# **发现不了上游漂移**，它能发现的是「有人手改了 data.js 里的色值」。

# 两者合在一起说成「与官方源逐色一致」是**夸大了**——对仓库内冻结的那 22 套而言，
# 「官方源」并不在这次比对的另一端。MATLAB 那一组另有一层人工核对（值已逐条比对
# MathWorks 官方文档），本地没有第三方库收录它，只能靠人工复核。
FROZEN_SNAPSHOT_GROUPS = {
    "Paul Tol 系列": "Paul Tol 手写常量表",
    "通用与无障碍": "IBM / ggplot2 手写常量表",
    "MATLAB 默认色": "MATLAB 手写常量表（值已按官方文档核对，但无本地第三方库可自动重采）",
    "主流图表库默认色": "tools/data/framework_palettes_source.json 冻结快照",
    "UI 框架主题色": "tools/data/framework_palettes_source.json 冻结快照",
    "开发者主题配色": "tools/data/framework_palettes_source.json 冻结快照",
}


def check_values(data) -> list:
    """把标准色板库**重新采集一遍**并与 data.js 里的逐色比对（--check-values）。

    --check 只做结构核对（HEX 合法 / 不重名 / 方案引用有效），**不看色值对不对**——
    而本站的卖点恰恰是「色值逐一与官方源核对过」；库升版或有人手改 data.js
    里的某个色，没有哪道检查会发现。

    本函数用本地安装的各官方库（ggsci / palettable / seaborn / plotly / matplotlib）
    重采一遍，与站内数据逐套逐色比对。缺库时对应的分组会整个消失——
    那本身就是「没能核对」的信号，报为问题（配合 --strict 一律不通过）。
    """
    problems = []
    stored = data.get("pals", {})
    rebuilt = build_pals()
    for grp, items in stored.items():
        if grp not in rebuilt:
            problems.append(f"{grp}: 重采结果里没有这一组（多半是生成它的库没装，"
                            f"这一组在 CI 里等于没核对）")
            continue
        got = rebuilt[grp]
        # 逐套**双向**比对：站内 → 重采 与 重采 → 站内都要查，
        # 否则删掉某一套色板（--check-values 的 problems = 0）没人知道。
        for name in got:
            if name not in items:
                problems.append(f"{grp} / {name}: 站内缺这一套（上游有、站内没有）")
        for name, item in items.items():
            if name not in got:
                problems.append(f"{grp} / {name}: 重采结果里没有这一套")
                continue
            ours = [c.upper() for c in item.get("c", [])]
            theirs = [c.upper() for c in got[name].get("c", [])]
            if ours != theirs:
                detail = "; ".join(
                    f"[{i}] 站内={a} 重采={b}"
                    for i, (a, b) in enumerate(zip(ours, theirs)) if a != b)
                if len(ours) != len(theirs):
                    detail += f"; 色数 站内={len(ours)} 重采={len(theirs)}"
                problems.append(f"{grp} / {name}: 色值与官方源不一致：{detail}")
    for grp in rebuilt:
        if grp not in stored:
            problems.append(f"{grp}: 重采结果里多出这一组（站内数据过期？）")
    return problems


def check():
    data, _ = load_data()
    problems = []
    pals = data.get("pals", {})
    if not pals:
        problems.append("缺少 pals 段")
    seen = {}
    for sec, items in pals.items():
        for name, item in items.items():
            if name in seen:
                problems.append(f"色板重名: {name}（{sec} 与 {seen[name]}）")
            seen[name] = sec
            cols = item.get("c", [])
            if len(cols) < 3:
                problems.append(f"{name}: 色数 {len(cols)} < 3")
            for h in cols:
                if not HEX_RE.match(h):
                    problems.append(f"{name}: 非法 HEX {h}")
            if len(set(cols)) != len(cols) and name not in DUP_EXEMPT:
                problems.append(f"{name}: 存在重复颜色")
            if not item.get("d"):
                problems.append(f"{name}: 缺少用途说明 d")
    # 场景方案引用的色板 / 色阶必须存在（色板可来自精选策展或标准色板库）
    all_pals = set(seen) | {p["name"] for p in data.get("curated", [])}
    all_maps = {en[0] for grp in data.get("cmaps", {}).values() for en in grp}
    for i, sc in enumerate(data.get("schemes", [])):
        if not sc.get("pals") and not sc.get("maps"):
            problems.append(f"场景方案[{i}] {sc.get('scene')}: 未指定推荐色板")
        for p in sc.get("pals", []):
            if p not in all_pals:
                problems.append(f"场景方案[{i}] 引用的色板不存在: {p}")
        for m in sc.get("maps", []):
            if m not in all_maps:
                problems.append(f"场景方案[{i}] 引用的色阶不存在: {m}")
    # colormap 类型标注：每条 colormap 都要有类型，且类型取值合法
    types = data.get("cmapTypes", {})
    for m in sorted(all_maps - set(types)):
        problems.append(f"colormap 缺少类型标注: {m}")
    for m, t in sorted(types.items()):
        if t not in CMAP_TYPE_ZH:
            problems.append(f"colormap {m}: 非法类型 {t}")
        if m not in all_maps:
            problems.append(f"colormap 类型指向不存在的色阶: {m}")
    # **类型值本身**也要与判据一致（不只查「每条都有类型、取值合法」）：类型值决定
    # 页面上的类型徽标与「按类型筛选」的结果，也是 check_dupes.py 的豁免集合。
    # 判据就是 classify_cmap()：它只读各来源库的静态分类表，不需要装任何库。
    want_types = cmap_types(data.get("cmaps") or {})
    for m in sorted(set(want_types) | set(types)):
        got, want = types.get(m), want_types.get(m)
        if want is None:
            problems.append(f"colormap {m}: 判据给不出类型（data.js 写了 {got!r}）")
        elif got != want:
            problems.append(f"colormap {m}: 类型与判据不符（站内 {got!r}，判据 {want!r}）")
    if problems:
        print(f"发现 {len(problems)} 个问题：")
        for p in problems:
            print("  ✗", p)
        sys.exit(1)
    print(f"✓ 标准色板库核对通过：{len(pals)} 组来源 / {len(seen)} 套色板，"
          f"场景方案 {len(data.get('schemes', []))} 条引用全部有效")
    if types:
        cnt = {}
        for t in types.values():
            cnt[t] = cnt.get(t, 0) + 1
        print("  colormap 类型：" + " · ".join(
            f"{CMAP_TYPE_ZH[t]} {cnt[t]}" for t in ("seq", "div", "qual", "cyc", "other") if t in cnt))
    return 0


if __name__ == "__main__":
    main()
