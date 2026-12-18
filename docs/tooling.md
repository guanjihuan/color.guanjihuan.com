# 检查与重建：本地命令全清单

README 只留最常用几条；这份清单与 CI 一一对应。`tools/` 下**每个守门脚本都必须出现在本清单里**（`check_consistency.py` 逐条核对，漏一个就报错——清单外的脚本没人知道怎么跑它，等于没有）。

本地跑之前先装依赖：`pip install -r requirements.txt`。

> ℹ 下面命令里的 `python3` 是 POSIX 写法（CI 跑在 ubuntu 上）。**Windows 上请换成 `python`**——那边的 `python3` 是微软商店的同名占位程序，会弹商店而不是跑脚本；CONTRIBUTING.md 里那几条写的就是 `python`，两处等价。

> ⚠ 依赖里有两个坑：
> ① 色觉模拟核对要的是 **colour-science**（提供 `colour` 模块），**不是** PyPI 上那个 2014 年的同名占位包 `colour`（最高 0.1.5）——装错包时 `import colour` 能过，但 `matrix_cvd_Machado2009` 没有，`tools/check_vision.py` 直接 AttributeError 崩掉；
> ② Crameri 色阶锁 **cmcrameri 2.0.2**：1.8 与站内 63 条色阶有 26 条色值不同、3 条不存在，装成 1.8 会让 `build_palettes.py --check` 误报不一致。

## 重建数据（写文件；要本地库 / npm / 网络，**不在 CI 里**）

| 命令 | 做什么 |
|---|---|
| `python3 tools/build_data.py --sample-cmaps` | 用本机 matplotlib 重采 64 条 colormap 回写 data.js |
| `python3 tools/build_data.py --sync-matplotlib` | 核对 tab10/tab20 与当前 matplotlib 默认是否一致 |
| `python3 tools/build_palettes.py` | 重建标准色板库（DATA.pals）与场景方案（DATA.schemes） |
| `python3 tools/build_palettes.py --cmaps` | 追加 Crameri / cmocean / seaborn / Plotly 四个 colormap 分组 |
| `python3 tools/build_palettes.py --cmap-types` | 重建 colormap 类型标注（DATA.cmapTypes） |
| `python3 tools/build_pinyin.py` | 给 CSS 与 xkcd 的中文名补拼音 |
| `python3 tools/refresh_framework_palettes.py` | 重抽 npm 官方包的色值（需 npm 与网络），核对并回写快照 |

`build_data.py` 依赖 matplotlib、numpy（仅后两个模式需要）；`build_palettes.py` 另需 seaborn、ggsci、palettable、cmcrameri、plotly——缺哪个就跳过哪一段并打印提示，不会写出空段。`--sample-cmaps` 只合并它自己负责的分组，且合并后条数变少时放弃回写。

## 只读核对（CI 跑的就是这些）

| 命令 | 查什么 |
|---|---|
| `python3 tools/build_data.py --check` | HEX 合法性 / CSS4、xkcd 与官方一致 / 快照一致 / data.js 无重复 JSON 键 |
| `python3 tools/build_data.py --check --strict` | 同上，且缺 matplotlib 即不通过（否则官方核对被静默跳过）—— CI 用 |
| `python3 tools/build_palettes.py --check` | 色板 HEX / 重名 / 重复色 / 方案引用有效性 / colormap 类型覆盖 |
| `python3 tools/build_palettes.py --check-values` | 重采 230 套色板与 data.js 逐色比对（「色值与官方源核对过」由这条守着） |
| `python3 tools/build_palettes.py --check-cmaps` | 重采 187 条色阶的 2057 个色标逐条比对 |
| `python3 tools/build_palettes.py --verify-types` | 用本地库复核 colormap 类型表是否仍成立 |
| `python3 tools/build_palettes.py --verify-types --strict` | 同上，缺 cmcrameri / plotly / palettable 即不通过 —— CI 用 |
| `python3 tools/build_pinyin.py --check` | CSS/xkcd 中文名拼音齐全且与 pypinyin 一致 |
| `python3 tools/build_icons.py --check` | 图标资源与 favicon.ico 逐像素一致 |
| `python3 tools/check_syntax.py` | 语法体检（node --check 逐个 JS + py_compile 逐个 Python；缺 node 即不通过） |
| `python3 tools/css_comment_scan.py` | CSS 静态扫描（未闭合注释 / 花括号配平，秒级） |
| `python3 tools/check_comments.py` | 注释规范（不写版本历史（含行内版本措辞与工作流文件 / requirements.txt）/ 块注释 ≤ 6 行 / 区块标题统一；规范见 DESIGN.md §2.1） |
| `python3 tools/check_comments.py --selftest` | 上条的自测（证明每条判据真会报） |
| `python3 tools/check_tokens.py` | 设计令牌（刻度 hex↔oklch / 双主题对比度 / 组件层不写裸色值 / JS 不私造颜色） |
| `python3 tools/check_ui_cvd.py` | 站自身配色过色觉体检（四族状态色两两 ΔE2000 ≥ 5） |
| `python3 tools/check_vision.py` | 色觉模拟 vs colour-science 的 Machado 2009 逐色比对 |
| `python3 tools/check_hue_families.py` | 色系判据三方核对（站点实现 / Python 参照 / data.js 分组键，1623 色） |
| `python3 tools/check_hue_families.py --strict` | 同上；缺 node 即不通过 —— CI 用（否则三方比对根本没跑） |
| `python3 tools/sync_hue_groups.py --check` | data.js 的色系分组键是否已按现行判据重排 |
| `python3 tools/check_taxonomy.py` | 拼音 / 名称族吻合率（文档里那三个百分比也对得上） / 色调分档 / 色板声明里的 ΔE 与 L\* / 身份色 / 基础色带 / 色盲阈值校准 / 文档里的分档、扫描、边界角与色板张数 |
| `python3 tools/check_codegen.py` | 29 种格式的生成物可直接粘贴运行（8 个经真解析器，其余结构校验） |
| `python3 tools/check_consistency.py` | 版本号三处一致（处数与文档写的对得上） / 文档链接 / 文档与注释条数 / 面板按钮文字 / CI 接线（步数一个口径） / 工具分类 / 端到端脚本的失败退出码 / 离线清单（按 sw.js 里真在数组中的条目核） / 色阶色标数 / 文档叙事 / data.js 行尾 |
| `python3 tools/check_registry.py` | 来源分区六表登记齐 / 风格分档、徽标条数、色调分档、分类重叠数与实测一致 / 用途分类成员数（README 与 DESIGN 两张表）/ legacy 折算的张数 |
| `python3 tools/check_dupes.py` | 同色集 / 重名 / 套内重复色 / 改名兼容表 / 单色命名唯一性 |
| `python3 tools/check_sw.py` | sw.js 失败路径（写盘抛错仍返回网络响应 / 206 不写缓存 / 离线回落 / 缺文件不致 install 失败） |
| `python3 tools/count_asserts.py` | 各测试文件断言点数与 DESIGN.md §7 的表一致（加 --check 校验）/ §7 里的脚本总数 |
| `python3 tools/check_guards_selftest.py` | 守门脚本的变异自测（逐条破坏判据，证明它们真会报） |
| `python3 tools/check_dupes_selftest.py` | 查重脚本的自测 |
| `python3 tools/check_wiring_selftest.py` | CI 接线检查的自测 |

## 端到端（需 playwright + chromium）

| 命令 | 查什么 |
|---|---|
| `python3 tools/smoke_test.py` | 主线冒烟 |
| `python3 tools/smoke_test_filter.py` | 分类与筛选专项 |
| `python3 tools/smoke_test_interact.py` | 交互与可访问性专项 |
| `python3 tools/smoke_test_a11y.py` | 单选组语义与健壮性 |
| `python3 tools/smoke_test_urlstate.py` | URL 状态往返 |
| `python3 tools/smoke_test_regression.py` | 回归专项（局部故障不放大成整页坏掉） |
| `python3 tools/smoke_test_hue_facet.py` | 色系名讳层 + 单色分面专项 |
| `python3 tools/smoke_test_ramp_sort.py` | 色阶排序 + 三页名称统一专项 |
| `python3 tools/smoke_test_facet_axes.py` | 筛选轴契约 + 三页对齐专项 |
| `python3 tools/audit_names.py --strict` | 命名审计（可及名不黏写 / 不缺名 / 无重复 id；--strict 让浏览器起不来也算不通过） |
| `python3 tools/audit_responsive.py` | 自适应体检（14 档视口 × 3 类型 × 2 浮层） |
| `python3 tools/shot_responsive.py` | 各断点首屏截图（存 .shots/resp/，人工核对用，不在 CI） |

## CI

`.github/workflows/ci.yml` 两段：`static`（不需要浏览器）与 `e2e`（chromium），每次 push 与 PR 都跑；CI 装的就是 `requirements.txt` 那一份。`node` 是硬依赖之一（`check_hue_families.py --strict` 要用它跑站点实现）。CI 需要远端才跑得起来——仓库没有 remote 时，配置文件只是摆设。

三处核对在 CI 里带 `--strict`（缺库即不通过，否则「跳过」等于绿灯放过）：`build_data.py --check --strict`、`build_palettes.py --verify-types --strict`、`check_hue_families.py --strict`；另跑 `build_palettes.py --check-values` 把 230 套色板重采逐色对上。

## 共用模块（被 import，不是独立脚本）

`tools/` 下这几个是**库**——别的脚本 import 它们，不直接跑，CI 里也不调用。
新脚本要复用这里的实现，不要再抄一份：抄件漂移时只有一份会被发现。

| 模块 | 提供什么 |
|---|---|
| `color_math.py` | 色彩数学的真值：sRGB 传输函数、Oklab/Oklch、CIELAB、CIEDE2000、Machado 矩阵 |
| `data_format.py` | data.js 的格式真值：解析、序列化、写回（写回时沿用文件现状的行尾） |
| `js_text.py` | 剥 JS / CSS 注释（自带自检——判据建立在它之上，工具坏了要当场崩） |
| `assert_util.py` | 断言助手与失败计数，九个冒烟脚本共用一份 |

## 脚本分三类

`tools/check_consistency.py` 里有一份**显式**的分类名单：

- **`TOOL_LIBS`** = 上面那几个库；
- **`TOOL_MANUAL`** = 生成器（`build_*.py`）与手工工具（`shot_responsive.py`）——CI 只跑它们的 `--check` 形态；
- **其余全是守门脚本**——必须被 CI 调用，且必须出现在本清单里。

分类按名单而不是按文件名前缀猜，所以 `verify_*.py`、`lint_*.py` 这类命名的新脚本同样算守门脚本，不会静默逃出 CI 的账目。

名单里的模块必须**真的被别的脚本 import**——没人 import 它的就不是库，那条核对会报出来（守门脚本被误列进名单，就此从 CI 的账目里消失）。

## 文件约定

- **行尾**：仓库里一律 LF，**`data.js` 保持 CRLF**（体量大且按字节替换的多，行尾一翻整份文件的 diff 全是噪声）——`check_consistency.py` 守着这条。见 `.gitattributes` 与 `.editorconfig`。
- **data.js 格式**：一个色值一行（缩进 1 空格，`const DATA = {...};`），格式统一由 `tools/data_format.py` 提供。整份挤一行的话，任何改动都只是「1 行替换 1 行」，diff 打不出改了哪几个色。
- **版本号**：三处同步（index.html / sw.js / README 首行）。改 CSS / JS **不必**调高 `CACHE_VERSION`——资源走 stale-while-revalidate，导航请求走网络优先（`tools/check_sw.py` 守失败路径）。
