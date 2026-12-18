#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""端到端测试共用的断言助手。

**为什么要有这个文件**：九个 `smoke_test*.py` 各抄了一份 `check()`——
十份**逐字相同**的抄件。抄件迟早漂：改了一处的输出格式（多一个前缀、
换一种分隔符），另外八处没跟上，于是同一个仓库里九份测试报告长得不一样，
读报告的人得先适应九种格式；而「失败清单」也各存各的，没法汇总。

与 `data_format.py`（data.js 的读写格式）、`color_math.py`（sRGB 色彩数学）
同一思路：**同一件事只有一处真值**。

用法（各冒烟脚本里原本的 `fails = []` 与 `def check(...)` 换成这两行）：
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from assert_util import FAILS as fails, check  # noqa: E402

⚠ 本模块是**库**，不是守门脚本：`tools/check_consistency.py` 里有一份显式的
分类名单（TOOL_LIBS / TOOL_MANUAL），库与生成器不要求进 CI，
其余每个脚本都必须被 CI 调用——新脚本若忘了登记，那条核对会报出来。
"""


# 失败清单：模块级共享（各冒烟脚本把它当成自己的 `fails` 用）
FAILS = []


def check(name, cond, extra=""):
    """记一条断言：✓ / ✗ + 名称；失败时把名称收进失败清单。

    extra 只在**失败**时打印（成功时打印括号里的解释纯属噪音）。
    返回布尔值（条件本身），需要按结果分支的调用点可以直接用。
    """
    mark = "✓" if cond else "✗"
    print(f"{mark} {name}" + (f"  [{extra}]" if extra and not cond else ""))
    if not cond:
        FAILS.append(name)
    return bool(cond)
