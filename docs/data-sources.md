# 数据来源与核对

README「数据来源与核对」一节的全文展开。**全部色值都来自可离线复核的权威来源或官方文档，没有一处是凭感觉编的。**

> 传统色来自 [中国色](https://zhongguose.com/) · 期刊色板来自 [ggsci](https://nanx.me/ggsci/) · 命名色与 [Matplotlib 官方数据](https://matplotlib.org/stable/gallery/color/named_colors.html)核对（xkcd 949 色取自 matplotlib `XKCD_COLORS`，原始色卡由 Randall Munroe 制作）
>
> ggsci 的期刊色板是从期刊图表提炼的**风格配色**，并非期刊官方标准；投稿要求以目标期刊的作者指南为准。
>
> 色觉模拟采用 Machado et al. (2009) 矩阵 · 仅供投稿前自检参考

## 来源清单与逐库核对方式

| 来源 | 取用内容 | 复核方式 |
|---|---|---|
| matplotlib | ColorBrewer 分类色 8 套（满版）、tab10 / tab20 / tab20b / tab20c、64 条 colormap | `matplotlib.colormaps`，权威内置 |
| seaborn 0.13 | deep / muted / pastel / bright / dark / colorblind / husl + 六个 6 色精简版 | `seaborn.color_palette` |
| ggsci (PyPI) | 期刊 8 套（NPG / AAAS / NEJM / Lancet / JAMA / BMJ / JCO / Frontiers）+ 生信 7 套（UCSC 26 色 / GSEA 12 色 / GitHub Primer 17 色 / Atlassian 8 色 / IGV 51 色 / COSMIC 十大特征暗色版 10 色 / COSMIC 突变特征替换签名 6 色）+ Observable / D3 | `ggsci.data.PALETTES` |
| palettable | ColorBrewer 官方各档离散子集（定性 8 套 × 3…N 类；与满版同色的那一档不收）、Tableau 10/20 + 色盲安全 10、CARTO 6 套 | `palettable.*` |
| cmcrameri | 63 条科学色图（batlow / vik / lisbon / bilbao …） | `cmcrameri.cm` |
| cmocean | 18 条海洋与地理色图 | `palettable.cmocean` |
| plotly | 分类色 6 套（G10 / T10 / Alphabet 26 / Dark24 / Light24 / Plotly）+ 38 条扩展色阶 + ggplot2 模板 colorway | `plotly.express.colors`、`plotly/package_data/templates/ggplot2.json` |
| pypalettes | MetBrewer 美术馆配色 56 套、khroma 色觉友好定性盘 7 套、MaxDistinct 最大可分辨度 3 套（Kelly 22 / Glasbey 32 / Polychrome 36） | `pypalettes.load_palette`（收录 R 包 MetBrewer / khroma / pals / Polychrome 的官方取值） |
| npm 官方包 | 图表库默认色 4 套（ECharts / AntV G2 十色与二十色 / Highcharts 十色）、UI 框架主题色 2 套（Ant Design 13 主色 / Material Design 14 主色）、开发者主题配色 6 套（Catppuccin 四主题 / Nord / Dracula） | `tools/refresh_framework_palettes.py` 从包内源码字面量抽取，结果冻结在 `tools/data/framework_palettes_source.json`（每条记着包名、版本、包内文件与字面量位置） |
| 官方文档 | Paul Tol 6 套、IBM 色盲安全 5 色、Okabe-Ito 8 色、ggplot2 默认五色、MATLAB 默认颜色顺序 2 套（MathWorks Axes 属性文档的 ColorOrder 版本历史表） | `tools/build_palettes.py` |

## 手写字面量的范围

只有五套是手写字面量（官方文档公布值，写在 `tools/build_palettes.py` 里——四处在文件顶部的常量区，Okabe-Ito 的 8 色字面量在该文件下方的函数体内）：Paul Tol 6 套、IBM 色盲安全 5 色、Okabe-Ito 8 色、ggplot2 默认五色、MATLAB 默认颜色顺序 2 套（R2014b–R2024b 的 7 色 / R2025a 起的 gem 7 色）。

MATLAB 那两套与前面四套性质不同：**本地没有任何第三方库收录它，无法自动重采**——`--check-values` 对它只能发现「有人手改了 data.js 的色值」，发现不了上游漂移。它的值已于 2026-12-17 逐条比对 MathWorks 官方文档（Axes 属性页的版本历史，R2024b / R2025a 两列 ColorOrder 的 RGB 三元组）确认无误，核对口径写在 `tools/build_palettes.py` 的 `MATLAB_DEFAULTS` 注释里。

**npm 那一行为什么不是「照抄一遍」**：ECharts、AntV G2、Highcharts、Ant Design、Material Design、Catppuccin、Nord、Dracula 的默认色就写在各自包内源码的字面量里，抽出来即字面量核对。但 CI 里没有 npm 也没有网络，所以把**抽取结果**冻在 `tools/data/framework_palettes_source.json`（每条都记着出处），由 `tools/refresh_framework_palettes.py` 重抽比对——`--check` 只看结构，`--check-values` 才是拿色值逐条对上的那一层。

## 其余核对项

- 中国传统色整理自 zhongguose.com（526 种，含拼音）；**上游已无法机器抓取**（该站是 2008 年前后的 Flash 页面），所以在 `tools/data/zhongguose_source.json` 存一份**锁定快照**，`tools/build_data.py --check` 逐条比对，改动必须显式同步快照。拼音有四处订正、两处保留本地写法，逐条记录在 `tools/check_taxonomy.py` 的输出里。
- CSS4 148 色与 matplotlib 官方 `mcolors.CSS4_COLORS` 逐一核对一致；xkcd 色来自 matplotlib `mcolors.XKCD_COLORS`（949 种），其中 312 条附**按英文名直译**的中文别名。
- **单色中文名的唯一性判据**：同一套命名体系内，一个中文名只对应一个色值（跨体系重名不算错）。`tools/check_dupes.py` 守着，`tools/check_dupes_selftest.py` 证明它真会报。
- Tableau 10/20 与 matplotlib tab10/tab20 等四对「双署名」已合并成一条色板、名字带两个出处；老收藏与老分享链接按 `PAL_RENAME` 折算，旧名也进搜索域。
- 跨库同名的色阶用「库 · 名」区分（如「cmocean · Gray」），按 `RAMP_RENAME` 折算。
- colormap 采样值由本机 matplotlib / cmcrameri / cmocean / plotly 生成（每条 11 个色标）；重建用的库版本已在 `requirements.txt` 锁到当前 data.js 的采样版本——锁版本重采出的色值与站内数据逐条一致。
- 官方色板自身含重复色的（IGV 51 色里 #CC9900 / #99CC00 各出现两次）在 `--check` 中显式豁免，其余一律不允许重复。
- ColorBrewer 少分类子集与 R 端取色一致（RColorBrewer 1.1-3 逐条比对：n=3/4 取满版的前 3 / 前 4 个，不做插值）。

## 判据的数字从哪来

- **色盲阈值 ΔE2000 = 5 是按业界两组配色校准出来的**：公认无障碍的（Okabe-Ito / IBM 色盲安全 5 / Tableau 色盲安全 10 / seaborn colorblind）最差 ΔE 5.4~11.1，公认不安全的（tab10 / tab20 / Tableau 10 / ColorBrewer Set1·Dark2）是 0.7~3.2——两组之间是空的，阈值 5 正好落进这段空隙。校准过程由 `tools/check_taxonomy.py` 逐条复算守着。
- **色系边界**（11 族，Oklch 色相角 39 / 77 / 116 / 169 / 219 / 275 / 321）：以 CSS 官方命名色的色相角相邻中点起步、按全库语料标定；7 个边界各自做 ±12° 扫描，吻合条数在 689–738 条之间波动，当前取值 723——落在一段宽平台上，不是过拟合到某个单点（`tools/check_taxonomy.py` 可复算）。完整推导见 DESIGN.md §3.2。

## 取舍

色值不确定的一律不收（如 Economist / FT 版式色、ggsci 未收录的 biorxiv / iop / jove 套系），宁缺勿错 —— 本项目卖点就是「逐一核对过」。
