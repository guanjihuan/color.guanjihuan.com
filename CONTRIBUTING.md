# 参与贡献

本站是纯静态项目：数据在 `data.js`，页面在 `index.html` + `assets/`，工具链在 `tools/`。
无需构建，改完直接用浏览器打开即可预览。

## 开始之前

```bash
pip install -r requirements.txt
```

依赖有两个坑（`colour-science` 别装成同名占位包 `colour`、`cmcrameri` 版本锁 2.0.2），见 [docs/tooling.md](docs/tooling.md) 开头的提示。
部分检查需要 `node`（载入站点真实脚本做核对），本地请自行安装。

## 改完代码跑什么

最小集合（秒级，提交前必跑）：

```bash
python tools/check_consistency.py     # 版本号 / 文档计数 / 工具清单 / 离线清单 / 行尾
python tools/count_asserts.py --check # 断言数表与 DESIGN.md §7 一致
python tools/check_comments.py        # 注释规范
```

按改动范围加跑：

| 改了什么 | 还要跑 |
|---|---|
| `data.js` 或 `tools/build_*.py` | `python tools/build_data.py --check --strict` · `python tools/build_palettes.py --check` · `python tools/check_dupes.py` |
| CSS / 设计令牌 | `python tools/check_tokens.py` |
| 色觉相关逻辑 | `python tools/check_vision.py --strict`（含站自身状态色的色觉体检） |
| 色系 / 分类口径 | `python tools/check_taxonomy.py --strict` · `python tools/check_hue_families.py --strict` |
| 页面交互 | `python tools/smoke_test.py`（**全套端到端**，三册冒烟共用一个浏览器；需 playwright + chromium，全清单见 [docs/tooling.md](docs/tooling.md)） |

本仓库没有 CI 流水线：**全套检查都要在本地跑**（端到端需要 playwright + chromium）。逐条命令见 [docs/tooling.md](docs/tooling.md)。

## 仓库规矩（踩坑成本最高的几条）

- **版本号三处同步**：`index.html` 的 `app-version`、`sw.js` 的 `CACHE_VERSION`、README 首行——`check_consistency.py` 守着，改一处不改其余会被拦。日常改动**不必**自己升版本号，维护者在发版时统一处理。
- **`data.js` 保持 CRLF**，其余文件一律 LF（见 `.gitattributes`）；不要手工编辑 `data.js`，改 `tools/build_*.py` 再重建。
- **注释只写「为什么」**，不写版本历史；文档同理；块注释 ≤ 6 行（规范见 [DESIGN.md](DESIGN.md) §2.1，`check_comments.py` 与 `check_consistency.py` 守着）。
- **三个内容类型（多色组合 / 色阶 / 单色）的同类机制要对齐**：改了一个页面的筛选、排序或无障碍写法，把另两页拉齐，`smoke_test_filter.py` 的「筛选轴契约 + 三页对齐」一节会检查。
- **文档里的数字是活的**：README / DESIGN.md 里写的条数与实测绑定（守门脚本核对），给库里增删数据后要同步文档，否则检查变红。
- 新增 `tools/` 下的脚本时，先想清楚它属于哪一类（分类名单与判据见 [docs/tooling.md](docs/tooling.md)「共用模块」一节）：**守门脚本**必须同步登记进 [docs/tooling.md](docs/tooling.md) 的检查清单；**新的测试脚本**（chromium 冒烟 / 代码生成核对）还要进 DESIGN.md §7 的断言数表；**库与生成器**登记进 `TOOL_LIBS` / `TOOL_MANUAL` 名单即可。`check_consistency.py` 与 `count_asserts.py` 会盯这几处。

## 提 PR

- 一个 PR 说清一件事；涉及数据变化时贴上 `check_consistency.py` 的输出。
- 新收录色板须来自可离线复核的权威来源，并同步登记来源分区（显示名 / 别名 / 悬停说明等六处，`check_registry.py` 核对）；色值以官方为准，不要凭感觉改。

设计取舍与「明确不做的事」见 [DESIGN.md](DESIGN.md)，先读 §1 与 §6 可以省掉很多来回。
