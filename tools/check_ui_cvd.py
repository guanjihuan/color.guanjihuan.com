#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""站自身配色的色觉安全体检。

**为什么要有这一条**：本站对外承诺的规矩是「红/绿/蓝色盲模拟后两两
ΔE2000 ≥ 5 才算色盲安全」——这是站内所有用户配色都过的同一把尺子
（明度阶 / 色阶 / 色板的「色盲安全 ✓」徽标全按它判定）。
但这把尺子只量用户选的色，站点自己的配色从不参与：
`--success`（绿）与 `--danger`（红）这一对，在绿色盲模拟下的 ΔE2000
只有 1.45（深色主题）/ 2.23（浅色主题）——绿色盲看这两颗几乎是同一颗
橄榄色，「通过」与「出错」在颜色上分不开。
一个教人配色安全的站点，自己的状态色过不了同一把尺子，说不过去。

本脚本用 **colour-science**（与 tools/check_vision.py 同一套依赖，
Machado et al. 2009 矩阵 + CIEDE2000）逐对复算：
  · 四族状态色的前景两两之间，在 protan / deutan / tritan 三种模拟下
    的最小 ΔE2000 必须 ≥ 5（阈值取本站对外承诺的那一个）
  · 两套主题都要过

⚠ 缺 colour-science 时**判不通过**，不静默跳过——
   「一个没跑的检查等于没有检查」是本仓库反复付过学费的地方
   （见 requirements.txt 里关于包名 colour-science 的那段说明）。
   运行：python3 tools/check_ui_cvd.py（任一项不过则退出码 1）
"""
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOK = os.path.join(ROOT, 'assets', 'css', 'tokens.css')
# 剥 CSS 注释用共用的那一份（tools/js_text.py）——判据建立在它之上，
# 工具坏了要当场崩，不能带着一个坏工具继续跑（那是最安静的一种假绿）。
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import js_text  # noqa: E402
from js_text import strip_css_comments  # noqa: E402

js_text.selftest()

if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

try:
    import numpy as np
    import colour
    from colour.difference import delta_E_CIE2000
except ImportError:
    print('✗ 缺 colour-science（PyPI 包名 colour-science，不是 colour）')
    print('  这一条是本站对外承诺的同一条判据（ΔE2000 ≥ 5），缺依赖就等于没人看守')
    print('  装：pip install -r requirements.txt')
    sys.exit(1)

# 本站对外承诺的阈值——与 05-preview.js 的 CVD_MIN_DE 一致（该常量的值 = 5）。
# 注意：CVD_MIN_DE 定义在 assets/js/05-preview.js，
# 01-color-science.js 里并没有这个常量。
THRESHOLD = 5.0
KINDS = ('Protanomaly', 'Deuteranomaly', 'Tritanomaly')

# 四族状态色的前景 token（语义层名 → 两主题各指哪一档刻度）
STATE_FG = {
    'accent': ('--p-blue-d', '--p-blue-l'),
    'success': ('--p-green-d', '--p-green-l'),
    'warning': ('--p-amber-d', '--p-amber-l'),
    'danger': ('--p-red-d', '--p-red-l'),
}

# 必须能互相分开的组合。accent（蓝）是品牌/选中态，不是状态色，
# 但它与 success（绿）在同一屏上同时出现（选中卡片的蓝边 + 体检 chip 的绿），
# 分不开同样会误导，所以一并纳入。
PAIRS = [
    ('success', 'danger'),   # 通过 vs 出错
    ('success', 'warning'),  # 体检 chip 的两种态
    ('danger', 'warning'),
    ('accent', 'success'),
    ('accent', 'warning'),
    ('accent', 'danger'),
]

# sRGB 色彩数学与 check_tokens.py 共用一份（tools/color_math.py）：
# 两个脚本量的就是同一批 token，两份抄件漂移就会对同一对颜色给出不同结论。
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from color_math import hex2rgb, srgb2lin  # noqa: E402
# 断言助手与九个冒烟脚本共用一份（tools/assert_util.py）：
# 全仓库一共十二份逐字相同的 check() 抄件——改一处输出格式，
# 另外十一处不会跟着改。
from assert_util import FAILS as fails, check  # noqa: E402


def sim(rgb, kind):
    """Machado 2009（severity 1.0）：矩阵作用在**线性 RGB** 上。"""
    lin = np.array([srgb2lin(v) for v in rgb])
    out = colour.blindness.matrix_cvd_Machado2009(kind, 1.0) @ lin
    srgb = np.where(out <= 0.0031308, out * 12.92,
                    1.055 * np.power(np.clip(out, 0, None), 1 / 2.4) - 0.055)
    return np.clip(srgb, 0, 1)


def dE_cvd(a, b, kind):
    sa, sb = sim(a, kind), sim(b, kind)
    return float(delta_E_CIE2000(
        colour.XYZ_to_Lab(colour.sRGB_to_XYZ(sa)),
        colour.XYZ_to_Lab(colour.sRGB_to_XYZ(sb))))


def main():
    css = io.open(TOK, encoding='utf-8').read()
    css = strip_css_comments(css)
    prim = dict(re.findall(r'(--p-[\w-]+)\s*:\s*(#[0-9A-Fa-f]{6})\s*;', css))

    missing = [n for pair in STATE_FG.values() for n in pair if n not in prim]
    if missing:
        check('四族状态色的前景刻度齐全', False, '缺 ' + '、'.join(missing))
        return 1
    # 这条断言的条件从数据推出来：状态色必须是四族，且前景刻度一个不缺。
    # 注意：写死 `check(..., True)` 就是恒真断言——上面 `if missing: … return 1`
    # 只保证不会漏报，保证不了这条断言本身有效。
    check('四族状态色的前景刻度齐全', len(STATE_FG) == 4 and not missing,
          '状态色 %d 族，缺 %s' % (len(STATE_FG), '、'.join(missing)))

    for scope, tier in (('dark', 0), ('light', 1)):
        vals = {k: hex2rgb(prim[v[tier]]) for k, v in STATE_FG.items()}
        bad = []
        detail = []
        for a, b in PAIRS:
            worst = min(dE_cvd(vals[a], vals[b], k) for k in KINDS)
            if worst < THRESHOLD:
                bad.append('%s↔%s 最小 ΔE %.2f' % (a, b, worst))
            detail.append('%s↔%s %.2f' % (a, b, worst))
        check('%s 主题：状态色两两在红/绿/蓝色盲下 ΔE2000 ≥ %.0f' % (scope, THRESHOLD),
              not bad, '; '.join(bad))
        print('    ' + ' · '.join(detail))

    # 记一句基线：这套数不是拍脑袋的，是从 tokens.css 的实际取值算出来的。
    print('  （Machado et al. 2009，severity 1.0；CIEDE2000；')
    print('   矩阵作用在线性 RGB 上，与站点 01-color-science.js 的实现同口径，')
    print('   后者与 colour-science 的逐色比对由 tools/check_vision.py 守着）')
    return 0 if not fails else 1


if __name__ == '__main__':
    code = main()
    if code:
        print('\n未通过 %d 项' % len(fails))
    else:
        print('\n全部通过：站自身的配色过了与用户配色同一把尺子')
    sys.exit(code)
