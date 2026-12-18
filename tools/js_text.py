#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""JS 源码扫描的共用小工具（注释剥离）。

**为什么要有这个文件**：仓库里有多条判据要盯**代码**而不是注释——
「JS 里不能出现 token 之外的颜色字面量」「基础色带名单必须与 data.js 对得上」之类。
各脚本自写「去掉注释」时出过两类坏法（判据的严苛程度取决于「谁在跑」，所以统一到一份）：

  · 纯正则剥注释：不认字符串——字符串里一个 `//`（'https://…'）会把那一行
    剩下的代码一起吃掉（漏检 = 假绿）；行尾缩进的 `// 注释` 又剥不掉
    （把注释里的颜色字面量当成代码 = 误报）。
  · 扫描器不认正则字面量：`replace(/"/g, '&quot;')` 里的那个 `"`
    被当成字符串的开头，一路吞到下一个 `"` 才收尾，
    中间的注释全被当成字符串留下（判据看的是**错的文本**）。

一条底线：**字符串与正则字面量里的内容不算代码，注释里的内容一律不算代码**。
"""

import re

# 正则字面量出现的位置：上一个「有意义的」字符是这些时，`/` 开头的多半是
# 正则而不是除号（`a / b` 是除号，`return /x/` 是正则）。
_REGEX_AFTER = set("([{,;:=!&|?+-*%^~<>")
# 这些关键字后面出现的 `/` 也是正则（`return /x/`、`typeof /x/`…）。
_REGEX_KEYWORDS = {
    "return", "typeof", "instanceof", "in", "of", "new", "delete", "void",
    "do", "else", "yield", "await", "case",
}


def _skip_regex(src, i):
    """从 '/' 处跳过一个正则字面量。

    返回 (结束后的下标, 是否确实是一个正则字面量)。
    不是正则时返回 (i, False)——调用方据此退回「这是除号」的处理。

    要处理三件事：转义 \\、字符类 [...] 里的 '/' 不算结束、正则不能跨行。
    """
    n = len(src)
    j = i + 1                   # 跳过开头的 '/'
    in_class = False
    closed = False
    while j < n:
        c = src[j]
        if c == "\\":
            j += 2
            continue
        if c == "[":
            in_class = True
        elif c == "]":
            in_class = False
        elif c == "/" and not in_class:
            j += 1
            closed = True
            break
        elif c == "\n":
            # 正则字面量不能跨行——不是正则（多半是除号）
            return i, False
        j += 1
    if not closed:
        return i, False
    # 跳过后面的标志字母（g / i / m / s / u / y）
    while j < n and src[j].isalpha():
        j += 1
    return j, True


def strip_js_comments(src):
    """去掉 JS 里的注释，**保留字符串与正则字面量的内容**。

    判据要盯的是代码，注释不算——不去注释的话，
    「比较器里有没有用到 bd」这种判据会被一句注释满足（检查自己是假绿的）。
    """
    out = []
    i, n = 0, len(src)
    last = ""          # 上一个有意义的代码字符（用来判断 '/' 是正则还是除号）
    last_word = ""     # 上一个标识符 / 关键字
    while i < n:
        c = src[i]
        if c in "'\"`":
            q = c
            out.append(c)
            i += 1
            while i < n:
                if src[i] == "\\" and i + 1 < n:
                    out.append(src[i:i + 2])
                    i += 2
                    continue
                out.append(src[i])
                if src[i] == q:
                    i += 1
                    break
                i += 1
            last = q
            last_word = ""
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            while i < n and src[i] != "\n":
                i += 1
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "*":
            j = src.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if c == "/":
            # 是正则字面量还是除号？按上一个有意义的字符判断
            is_regex = (last == "" or last in _REGEX_AFTER
                        or (last_word and last_word in _REGEX_KEYWORDS))
            if is_regex:
                j, ok = _skip_regex(src, i)
                if ok:
                    out.append(src[i:j])
                    i = j
                    last = "/"
                    last_word = ""
                    continue
                # 不是正则（多半是除号）：当普通字符处理
        out.append(c)
        if c.isalnum() or c in "_$":
            last_word += c
        else:
            last_word = ""
        if not c.isspace():
            last = c
        i += 1
    return "".join(out)


def strip_css_comments(src):
    """去掉 CSS 里的注释（整段剥掉，不留占位）。

    与 strip_js_comments 的差别：CSS 里没有字符串字面量要保护，
    但**多行注释的续行**照样会被扫到——只跳「行首是 /* 的那一行」的话，
    注释里写一句「这里原本是 rgb(...)」就能把守门脚本弄红。
    注释不是声明，不该参与判据。
    """
    return re.sub(r"/\*.*?\*/", "", src, flags=re.S)


# 用例：每一条都是「按别的写法会出错」的那种
_CASES = [
    # 字符串里的 // 不是注释——按行去注释的实现会把这一行剩下的代码一起吃掉
    ("const u = 'https://x/y';", "const u = 'https://x/y';"),
    # 行尾缩进的 // 注释要剥掉（正则版只剥「整行都是注释」的，剥不掉这一种）
    ("const a = 1; // 注释", "const a = 1; "),
    # 块注释里的内容不算代码
    ("const b = /* 注释 */ 2;", "const b =  2;"),
    # 正则字面量里的 " 不是字符串的开头
    ("return s.replace(/\"/g, '&quot;');", "return s.replace(/\"/g, '&quot;');"),
    # 正则里的字符类 [//] 里的 / 不是结束
    ("const r = /[//]/g;", "const r = /[//]/g;"),
    # 除号不是正则
    ("const q = a / b;", "const q = a / b;"),
    # 字符串里的 /* 不是块注释的开始
    ("const s = '/* not a comment */';", "const s = '/* not a comment */';"),
]


# CSS 剥注释的用例：多行注释的**续行**是最容易漏掉的那一种
_CSS_CASES = [
    ("/* 注释 */\n.a { color: red; }", "\n.a { color: red; }"),
    ("/* 注释\n   续行 rgb(1,2,3) */\n.a {}", "\n.a {}"),
    (".a { color: red; } /* 行尾 */", ".a { color: red; } "),
]


def selftest():
    """自检：上面每一条用例都必须得到期望结果。

    为什么要有：判据（「JS 里不能有裸色值」「基础色带名单要对得上」）
    是**建立在这个函数之上**的——工具本身坏掉时，判据不会报错，
    它只是安静地看着一份错的文本然后报「通过」（假绿里最安静的一种）。

    失败时直接抛 AssertionError：调用方在 import 时跑它，
    脚本当场崩掉（CI 变红），而不是带着一个坏工具继续跑。
    """
    for src, want in _CASES:
        got = strip_js_comments(src)
        if got != want:
            raise AssertionError(
                "strip_js_comments 自检失败：\n  输入 %r\n  期望 %r\n  实得 %r"
                % (src, want, got))
    for src, want in _CSS_CASES:
        got = strip_css_comments(src)
        if got != want:
            raise AssertionError(
                "strip_css_comments 自检失败：\n  输入 %r\n  期望 %r\n  实得 %r"
                % (src, want, got))
