# -*- coding: utf-8 -*-
"""扫描 CSS 文件的注释隐患：
1. 未闭合注释（有起头没有收尾，吞掉文件尾部）
2. 注释区间内出现提前闭合的定界符（星号紧跟斜杠），会吞掉后续规则
3. 每个文件花括号配平
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def scan(path):
    src = open(path, encoding='utf-8').read()
    problems = []
    i, n = 0, len(src)
    in_comment = False
    depth = 0  # 花括号配平只统计注释与字符串之外的部分（字符串未计入）
    line = 1
    comment_start = None
    while i < n:
        c = src[i]
        if c == '\n':
            line += 1
        if in_comment:
            if c == '*' and i+1 < n and src[i+1] == '/':
                # 注释在此收尾；区间内部是否另有定界符，由下面的二次扫描检查
                in_comment = False
                i += 2
                continue
            i += 1
            continue
        else:
            if c == '/' and i+1 < n and src[i+1] == '*':
                in_comment = True
                comment_start = line
                i += 2
                continue
            # 注释**外**的孤立闭合定界符（星号紧跟斜杠）——docstring 第 2 条要抓的。
            # 注释文本里把收尾定界符当普通字符写了出来，注释就会**提前闭合**，
            # 后面的文字被浏览器当成 CSS 解析（表现是「渐变分区塌陷」这类结果）。
            if c == '*' and i+1 < n and src[i+1] == '/':
                problems.append(f"  line {line}: 注释外出现孤立的 '*/' —— "
                                f"多半是某条注释里写了 '*/' 提前闭合了，"
                                f"后面的内容被当成 CSS 解析")
                i += 2
                continue
            if c == '{':
                depth += 1
            elif c == '}':
                depth -= 1
                if depth < 0:
                    problems.append(f"  line {line}: 多余的 '}}'")
                    depth = 0
            i += 1
    if in_comment:
        problems.append(f"  line {comment_start}: 注释未闭合（吞掉文件尾部）")
    if depth != 0:
        problems.append(f"  花括号不配平：depth={depth}")
    # 二次扫描：逐个注释区间，检查其内部（去掉首尾定界符）是否还包含 '/*' 或疑似被误写的 ' * /'
    j = 0
    while True:
        a = src.find('/*', j)
        if a < 0:
            break
        b = src.find('*/', a + 2)
        if b < 0:
            break
        inner = src[a+2:b]
        # 注释内部再出现 /* —— 说明前面某处定界符错位（或嵌套注释意图，CSS 不支持）
        k = inner.find('/*')
        if k >= 0:
            problems.append(f"  注释(起 line {src.count(chr(10),0,a)+1}) 内部又出现 '/*' —— 定界符错位/嵌套注释")
        j = b + 2
    return problems

# 路径锚在脚本自身，不锚当前工作目录：
#   换个 cwd（CI 里 `cd tools`、本地 `cd tools && python css_comment_scan.py`）
#   就匹配到 0 个文件 → 退出码 0 —— 扫描静默变成空跑。tools/ 下别的脚本都锚 __file__。
files = sorted(str(p) for p in (ROOT / 'assets' / 'css').glob('*.css'))
if not files:
    print(f"[X] 在 {ROOT / 'assets' / 'css'} 下没找到任何 .css —— 扫描没有对象，不算通过")
    sys.exit(1)
total = 0
for f in files:
    ps = scan(f)
    if ps:
        total += len(ps)
        print(f"[X] {f}")
        for p in ps:
            print(p)
    else:
        print(f"[OK] {f}")
print(f"\n{len(files)} 个文件，{total} 处问题")
sys.exit(1 if total else 0)
