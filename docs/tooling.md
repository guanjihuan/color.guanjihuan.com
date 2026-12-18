# 检查与重建：本地命令全清单

README 只留最常用几条；这份清单是**本地检查的全集**。`tools/` 下**每个守门脚本都必须出现在本清单里**（`check_consistency.py` 逐条核对，漏一个就报错——清单外的脚本没人知道怎么跑它，等于没有）。

本仓库**没有 CI 流水线**：检查全靠本地跑，于是这份清单就是唯一的接线方式。清单里「必跑」的那几条命令（带 `--strict` 的那些）也由 `check_consistency.py` 盯着——把 `--strict` 删掉，它会报。

本地跑之前先装依赖：`pip install -r requirements.txt`。

> ℹ 下面命令里的 `python3` 是 POSIX 写法。**Windows 上请换成 `python`**——那边的 `python3` 是微软商店的同名占位程序，会弹商店而不是跑脚本；CONTRIBUTING.md 里那几条写的就是 `python`，两处等价。

> ⚠ 依赖里有两个坑：
> ① 色觉模拟核对要的是 **colour-science**（提供 `colour` 模块），**不是** PyPI 上那个 2014 年的同名占位包 `colour`（最高 0.1.5）——装错包时 `import colour` 能过，但 `matrix_cvd_Machado2009` 没有，`tools/check_vision.py` 直接 AttributeError 崩掉；
> ② Crameri 色阶锁 **cmcrameri 2.0.2**：1.8 与站内 63 条色阶有 26 条色值不同、3 条不存在，装成 1.8 会让 `build_palettes.py --check` 误报不一致。

## 重建数据（写文件；要本地库 / npm / 网络，**核对时不要跑**）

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

## 只读核对（跑全套时就是这些）

| 命令 | 查什么 |
|---|---|
| `python3 tools/build_data.py --check` | HEX 合法性 / CSS4、xkcd 与官方一致 / 快照一致 / data.js 无重复 JSON 键 |
| `python3 tools/build_data.py --check --strict` | 同上，且缺 matplotlib 即不通过（否则官方核对被静默跳过）—— 必跑 |
| `python3 tools/build_palettes.py --check` | 色板 HEX / 重名 / 重复色 / 方案引用有效性 / colormap 类型覆盖 |
| `python3 tools/build_palettes.py --check-values` | 重采 230 套色板与 data.js 逐色比对（「色值与官方源核对过」由这条守着） |
| `python3 tools/build_palettes.py --check-cmaps` | 重采 187 条色阶的 2057 个色标逐条比对 |
| `python3 tools/build_palettes.py --verify-types` | 用本地库复核 colormap 类型表是否仍成立 |
| `python3 tools/build_palettes.py --verify-types --strict` | 同上，缺 cmcrameri / plotly / palettable 即不通过 —— 必跑 |
| `python3 tools/build_pinyin.py --check` | CSS/xkcd 中文名拼音齐全且与 pypinyin 一致 |
| `python3 tools/build_icons.py --check` | 图标资源与 favicon.ico 逐像素一致 |
| `python3 tools/check_syntax.py` | 语法体检（node --check 逐个 JS + py_compile 逐个 Python；缺 node 即不通过） |
| `python3 tools/css_comment_scan.py` | CSS 静态扫描（未闭合注释 / 花括号配平，秒级） |
| `python3 tools/check_comments.py` | 注释规范（不写版本历史（含行内版本措辞与工作流文件 / requirements.txt）/ 块注释 ≤ 6 行 / 区块标题统一；规范见 DESIGN.md §2.1） |
| `python3 tools/check_comments.py --selftest` | 上条的自测（证明每条判据真会报） |
| `python3 tools/check_tokens.py` | 设计令牌（刻度 hex↔oklch / 双主题对比度 / 组件层不写裸色值 / JS 不私造颜色） |
| `python3 tools/check_vision.py --strict` | 色觉模拟 vs colour-science 的 Machado 2009 逐色比对（不带 `--strict` 时取不到站点实现就静默跳过）+ 站自身四族状态色的色觉体检（两两 ΔE2000 ≥ 5） |
| `python3 tools/check_hue_families.py` | 色系判据三方核对（站点实现 / Python 参照 / data.js 分组键，1623 色） |
| `python3 tools/check_hue_families.py --strict` | 同上；缺 node 即不通过 —— 必跑（否则三方比对根本没跑） |
| `python3 tools/sync_hue_groups.py --check` | data.js 的色系分组键是否已按现行判据重排 |
| `python3 tools/check_taxonomy.py --strict` | 拼音 / 名称族吻合率（文档里那三个百分比也对得上） / 色调分档 / 色板声明里的 ΔE 与 L\* / 身份色 / 基础色带 / 色盲阈值校准 / 文档里的分档、扫描、边界角与色板张数 |
| `python3 tools/check_codegen.py --strict` | 29 种格式的生成物可直接粘贴运行（8 个经真解析器，其余结构校验） |
| `python3 tools/check_consistency.py` | 版本号三处一致（处数与文档写的对得上） / 文档链接 / 文档与注释条数 / 面板按钮文字 / 工具清单登记（含必跑命令的开关） / 工具分类 / 端到端脚本的失败退出码 / 离线清单（按 sw.js 里真在数组中的条目核） / 色阶色标数 / 文档叙事 / data.js 行尾 |
| `python3 tools/check_registry.py` | 来源分区六表登记齐 / 风格分档、徽标条数、色调分档、分类重叠数与实测一致 / 用途分类成员数（README 与 DESIGN 两张表）/ legacy 折算的张数 |
| `python3 tools/check_dupes.py` | 同色集 / 重名 / 套内重复色 / 改名兼容表 / 单色命名唯一性 |
| `python3 tools/check_sw.py` | sw.js 失败路径（写盘抛错仍返回网络响应 / 206 不写缓存 / 离线回落 / 缺文件不致 install 失败） |
| `python3 tools/count_asserts.py` | 各测试文件断言点数与 DESIGN.md §7 的表一致（加 --check 校验）/ §7 里的脚本总数 |

## 端到端（需 playwright + chromium）

| 命令 | 查什么 |
|---|---|
| `python3 tools/smoke_test.py` | **全套端到端**：主线 + 筛选与状态 + 交互与健壮性，三册共用一个浏览器 |
| `python3 tools/smoke_test_filter.py` | 只跑「筛选与状态」册：筛选轴徽标 / 空态 / 排序 / URL 往返 / 色系两层 / 鲜艳度 / 白底可读 / 色阶排序 / 筛选轴契约 |
| `python3 tools/smoke_test_ui.py` | 只跑「交互与健壮性」册：右键菜单 / 长按 / 浮层焦点 / 单选组语义 / 恶意 hash / 局部故障不放大 |
| `python3 tools/audit_names.py --strict` | 命名审计（可及名不黏写 / 不缺名 / 无重复 id；--strict 让浏览器起不来也算不通过） |
| `python3 tools/shot_responsive.py` | 各断点首屏截图（存 .shots/resp/，人工核对用） |

三册冒烟**共用一个浏览器**：`smoke_test.py` 是全套入口，跑它 = 跑三册；
只想跑一册时单跑那个文件（各自也能独立跑）。
分册的依据是**契约不重叠**——一册里的小节之间也不重复，缺一节就少守一条。

### 改了什么就跑哪几个（不必每次跑全套）

| 改动的位置 | 最少要跑 |
|---|---|
| 预览面板 / 图型条 / 色值表（`05-preview.js`、`08-overlays.js`） | `smoke_test.py` + `smoke_test_ui.py` |
| **新增或改名了任何控件**（按钮 / 图标 / chip） | 上一行 + `audit_names.py --strict`（可及名、缺名、id 重复）+ `smoke_test_filter.py`（筛选轴契约那节：可及名唯一、最小目标尺寸） |
| 筛选面板 / 分面 / 排序（`02-store.js`、`09-shell.js` 的筛选部分） | `smoke_test_filter.py` |
| URL hash 的读写（`writeHash` / `readHash`） | `smoke_test_filter.py`（末节：URL 往返逐字段比对） |
| 单色页的分面与族名 | `smoke_test_filter.py`（色系两层 / 鲜艳度 / 白底可读那几节） |
| 色阶排序 | `smoke_test_filter.py`（色阶排序那节） |
| 动到了「局部故障被放大成整页坏掉」那条路上（localStorage、焦点、浮层） | `smoke_test_ui.py`（末节） |
| `data.js` | `check_dupes.py` + `check_taxonomy.py` + `check_consistency.py`（全静态，不必开浏览器） |

看着像重复的地方不是重复，是**互为对照**：
「单选组只留一个可 Tab 位置」在 `smoke_test_ui.py`（逐组核对语义）与
`smoke_test_filter.py`（泛扫所有 `.roving`）各有一份；
「清空全部」在筛选、色系、色阶三处各有一份——它们守的是**各自那页**的条件条。
删掉任何一份，等于少守一条契约。

## 跑全套

本仓库没有 CI 流水线，检查全靠本地跑：

```bash
pip install -r requirements.txt
python tools/check_consistency.py
```

上面两张表（只读核对 + 端到端）就是全套；`node` 是硬依赖之一（`check_hue_families.py --strict` 要用它跑站点实现）。

**必跑的命令**（`check_consistency.py` 盯着清单里写的必须是带开关的那一条）：`build_data.py --check --strict`、`build_palettes.py --verify-types --strict`、`check_hue_families.py --strict`、`check_vision.py --strict`、`check_taxonomy.py --strict`、`check_codegen.py --strict`、`audit_names.py --strict`；另跑 `build_palettes.py --check-values` 把 230 套色板重采逐色对上，`build_palettes.py --check-cmaps` 把 187 条色阶的 2057 个色标逐条比对。

## 共用模块（被 import，不是独立脚本）

`tools/` 下这几个是**库**——别的脚本 import 它们，不直接跑，也不进检查清单。
新脚本要复用这里的实现，不要再抄一份：抄件漂移时只有一份会被发现。

| 模块 | 提供什么 |
|---|---|
| `color_math.py` | 色彩数学的真值：sRGB 传输函数、Oklab/Oklch、CIELAB、CIEDE2000、Machado 矩阵 |
| `data_format.py` | data.js 的格式真值：解析、序列化、写回（写回时沿用文件现状的行尾） |
| `js_text.py` | 剥 JS / CSS 注释（自带自检——判据建立在它之上，工具坏了要当场崩） |
| `assert_util.py` | 断言助手、失败清单、等待助手（`settle` / `search` / `wait_hash` / `wait_scroll_idle` / `goto_hash`）、收尾退出码——三册冒烟共用一份 |

## 脚本分三类

`tools/check_consistency.py` 里有一份**显式**的分类名单：

- **`TOOL_LIBS`** = 上面那几个库；
- **`TOOL_MANUAL`** = 生成器（`build_*.py`）与手工工具（`shot_responsive.py`）——核对时只跑它们的 `--check` 形态；
- **其余全是守门脚本**——必须出现在本清单里。

分类按名单而不是按文件名前缀猜，所以 `verify_*.py`、`lint_*.py` 这类命名的新脚本同样算守门脚本，不会静默逃出清单的账目。

名单里的模块必须**真的被别的脚本 import**——没人 import 它的就不是库，那条核对会报出来（守门脚本被误列进名单，就此从清单的账目里消失）。

## 文件约定

- **行尾**：仓库里一律 LF，**`data.js` 保持 CRLF**（体量大且按字节替换的多，行尾一翻整份文件的 diff 全是噪声）——`check_consistency.py` 守着这条。见 `.gitattributes` 与 `.editorconfig`。
- **data.js 格式**：一个色值一行（缩进 1 空格，`const DATA = {...};`），格式统一由 `tools/data_format.py` 提供。整份挤一行的话，任何改动都只是「1 行替换 1 行」，diff 打不出改了哪几个色。
- **版本号**：三处同步（index.html / sw.js / README 首行）。改 CSS / JS **不必**调高 `CACHE_VERSION`——资源走 stale-while-revalidate，导航请求走网络优先（`tools/check_sw.py` 守失败路径）。
