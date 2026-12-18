#!/usr/bin/env python3
"""设计令牌体检（tokens.css 守门）。

检查三件事：
  1. 每个 --p-* 刻度都有 hex 兜底 + @supports 里的 oklch 覆盖，且两者严格一一对应
     （hex 就是同一个 oklch 值量化到 sRGB 的结果——否则老内核和新内核会渲染出两套颜色）
  2. 语义层在两套主题下的对比度：文字 ≥4.5:1（AA），控件描边/收藏星标 ≥3:1（WCAG 1.4.11）
  3. 架构纪律：组件层只引用语义层，不直接碰 --p-* 刻度；所有 var() 都有定义

运行：python3 tools/check_tokens.py（任一项不过则退出码 1）
"""
import io, os, re, sys, glob

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOK = os.path.join(ROOT, 'assets', 'css', 'tokens.css')
if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

# 色相/彩度换算复用 check_hue_families 的实现（与站点 JS 的 Oklab 换算同一套），
# 免得这里另抄一份近似公式——两份公式漂移，判据就会在两边得出不同结论。

# sRGB 色彩数学（hex→rgb / 传输函数 / 亮度 / 对比度）与 check_ui_cvd.py 共用一份，
# 同样是「同一件事只有一处真值」：两个脚本量的就是同一批 token。
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import check_hue_families as chf  # noqa: E402
from color_math import contrast, hex2rgb, oklch_to_rgb  # noqa: E402
import js_text  # noqa: E402
from js_text import strip_css_comments, strip_js_comments  # noqa: E402
# 断言助手与九个冒烟脚本共用一份（tools/assert_util.py）。
# 注意：不要在本文件再抄一份 check()——逐字相同的抄件散落全仓时，
# 改一处输出格式，其余几处不会跟着改。
from assert_util import FAILS as fails, check  # noqa: E402
# 判据是建立在这个剥注释器之上的——工具坏了判据不会报错，
# 它只是安静地看着一份错的文本然后报「通过」。这里当场自检，坏了就崩。
js_text.selftest()


# ---------- 色彩数学 ----------
# hex2rgb / srgb2lin / lum / contrast / oklch_to_rgb 见 tools/color_math.py
# （与 check_ui_cvd.py 共用同一份——两份公式漂移，判据就会在两边得出不同结论）。

# 先剥掉注释再解析：注释里也有花括号和选择器文字，
# 不剥的话块匹配会整体错位（@media 前面的注释会让 startswith('@media') 失效），
# 里面的声明会被误当成主题层的值。
CSS = strip_css_comments(io.open(TOK, encoding='utf-8').read())

# ---------- 1. hex ↔ oklch 一一对应 ----------
hexes = dict(re.findall(r'(--p-[\w-]+)\s*:\s*(#[0-9A-Fa-f]{6})\s*;', CSS))
okls = dict(re.findall(r'(--p-[\w-]+)\s*:\s*(oklch\([^)]*\))\s*;', CSS))
bad = []
for name, hx in sorted(hexes.items()):
    o = okls.get(name)
    if not o:
        bad.append(name + '(缺 oklch 覆盖)')
        continue
    L, C, H = [float(x) for x in re.match(r'oklch\(([\d.]+) ([\d.]+) ([\d.]+)\)', o).groups()]
    calc = '#%02X%02X%02X' % oklch_to_rgb(L, C, H)
    if calc != hx:
        bad.append('%s hex=%s oklch→%s' % (name, hx, calc))
check('%d 个刻度 hex 与 oklch 严格一一对应' % len(hexes), not bad, '; '.join(bad[:4]))

# 反向：只有 oklch、没有 hex 的刻度也要挑出来——单查 hex→oklch 会漏掉它们。
# 这种刻度看着「有定义」，实际在不支持 oklch() 的浏览器里会整条失效。
only_oklch = sorted(set(okls) - set(hexes))
check('每个 oklch 刻度都有一份 hex 兜底', not only_oklch, '、'.join(only_oklch[:6]))

# 同一个刻度被写两遍（值不同）时，上面的 dict() 只保留**最后一个**，
# 前一个被悄悄吞掉 → 「重复定义冲突」永远查不出来。这里显式挑出来。
def dup_defs(pattern):
    seen = {}
    dups = []
    for name, val in re.findall(pattern, CSS):
        if name in seen and seen[name] != val:
            dups.append('%s（%s vs %s）' % (name, seen[name], val))
        seen.setdefault(name, val)
    return dups
dup_tokens = dup_defs(r'(--p-[\w-]+)\s*:\s*(#[0-9A-Fa-f]{6})\s*;') + \
    dup_defs(r'(--p-[\w-]+)\s*:\s*(oklch\([^)]*\))\s*;')
check('tokens.css 里没有互相冲突的重复刻度定义', not dup_tokens, '；'.join(dup_tokens[:4]))

# ---------- 刻度单调性：索引递增 = 明度递减 ----------
def ramp_monotonic(prefix):
    vals = []
    for i in range(20):
        m = re.search(re.escape(prefix + str(i)) + r'\s*:\s*oklch\(([\d.]+)', CSS)
        if m:
            vals.append((i, float(m.group(1))))
    if len(vals) < 2:
        return False, '刻度不足'
    for (i, a), (j, b) in zip(vals, vals[1:]):
        if b > a + 1e-9:
            return False, '%s-%d(L=%.3f) 比 %s-%d(L=%.3f) 更亮' % (prefix[:-1], i, a, prefix[:-1], j, b)
    return True, ''


for fam in ('--p-gray-', '--p-slate-'):
    ok, why = ramp_monotonic(fam)
    check('%s 刻度单调（索引递增 = 越深）' % fam, ok, why)

# ---------- 2. 语义层对比度 ----------
DECL = re.compile(r'(--[\w-]+)\s*:\s*([^;{}]+);')


def parse_scopes():
    """按 { } 块切作用域；@supports 块里的 oklch 覆盖优先生效。

    必须认得出 at-rule：@media (prefers-contrast: more) 这类块里的声明
    只在特定偏好下生效，不能当成主题层的值——否则这里量出来的对比度
    会是「开了高对比度」的数值，正常主题的真值反而没被检查到。"""
    base, sup = {'light': {}, 'dark': {}}, {'light': {}, 'dark': {}}

    # 逐字符走，跟踪花括号栈：栈顶是当前块的选择器
    stack = []          # [(selector, at_rule)]  at_rule ∈ {None,'supports','media'}
    buf = ''
    i = 0
    text = CSS
    while i < len(text):
        ch = text[i]
        if ch == '{':
            sel = buf.strip()
            at = stack[-1][1] if stack else None
            if sel.startswith('@supports'):
                at = 'supports'
            elif sel.startswith('@media'):
                at = 'media'
            elif sel.startswith('@'):
                at = sel
            else:
                at = at  # 继承外层 at-rule
            scope = None
            # 默认主题是浅色，基础层 :root 就是浅色语义层；
            # 深色那套在 [data-theme="dark"] 里（同为 (0,1,0)，靠源码顺序覆盖）。
            # 于是 :root → light，[data-theme="dark"] → dark。
            if re.search(r'\[data-theme="dark"\]', sel):
                scope = 'dark'
            elif re.search(r':root', sel):
                scope = 'light'
            stack.append((sel, at))
            if scope and at != 'media':
                store = sup if at == 'supports' else base
                for m in DECL.finditer(text[i + 1:text.find('}', i) if text.find('}', i) > 0 else len(text)]):
                    store[scope][m.group(1)] = m.group(2).strip()
            buf = ''
        elif ch == '}':
            if stack:
                stack.pop()
            buf = ''
        elif ch == ';':
            buf = ''
        else:
            buf += ch
        i += 1
    return base, sup


BASE, SUP = parse_scopes()


# ---------- 语义值求值：var() / hex / oklch / color-mix() / rgba() ----------

# color-mix() 派生的 token（--surface-* 与 --success-wash/--success-edge）
# 只有在认全 color-mix() 与 rgba() 时才求得出值，否则一律「未定义」——
# 守门看着全绿，其实那一大批派生色根本没被量过。
MIX_RE = re.compile(
    r'color-mix\(\s*in\s+srgb\s*,\s*(.+?)\s+([\d.]+)%\s*,\s*(.+?)\s*\)')
RGBA_RE = re.compile(r'rgba?\(\s*([^)]*)\)')


def mix(a, b, pct):
    """color-mix(in srgb, A p%, B)：p 是 A 的占比，B 占 (100-p)。"""
    return tuple(a[i] * pct / 100.0 + b[i] * (1 - pct / 100.0) for i in range(3))


def eval_value(v, scope, seen=None):
    """求一个语义层的取值（RGB 三元组）。透明色返回 None——
    半透明层的对比度取决于它压在什么底上，不能脱离上下文单算。"""
    seen = seen or set()
    if v is None:
        return None
    v = v.strip()
    m = re.match(r'var\((--[\w-]+)\)$', v)
    if m:
        # 环检测交给 resolve 自己（它会在入口把名字记进 seen），
        # 这里再记一次就会把正常的一层引用误判成自引用。
        return resolve(m.group(1), scope, seen)
    if v.startswith('#'):
        h = v.lstrip('#')
        if len(h) == 3:
            h = ''.join(c * 2 for c in h)
        return hex2rgb(h[:6])
    m = re.match(r'oklch\(([\d.]+) ([\d.]+) ([\d.]+)\)', v)
    if m:
        return oklch_to_rgb(*[float(x) for x in m.groups()])
    m = MIX_RE.match(v)
    if m:
        a = eval_value(m.group(1), scope, seen)
        b = eval_value(m.group(3), scope, seen)
        if a is None or b is None:
            return None
        return mix(a, b, float(m.group(2)))
    m = RGBA_RE.match(v)
    if m:
        parts = [x.strip() for x in m.group(1).split(',')]
        if len(parts) >= 4:          # 带 alpha：当作透明层，不参与对比度计算
            return None
        return tuple(float(x) for x in parts[:3])
    return None


def resolve(name, scope, seen=None):
    seen = seen or set()
    if name in seen:
        return None
    seen.add(name)
    # 刻度（--p-*）与 oklch 覆盖都在基础层（:root），两主题共用——查本主题没有就查基础层
    for sc in (scope, 'light'):
        if name in SUP.get(sc, {}):
            m = re.match(r'oklch\(([\d.]+) ([\d.]+) ([\d.]+)\)', SUP[sc][name])
            if m:
                return oklch_to_rgb(*[float(x) for x in m.groups()])
    # 语义层：本主题的块优先，缺项回落到基础层 —— 与 CSS 级联一致
    # （:root 是默认的浅色层，[data-theme="dark"] 是深色覆盖层）
    v = BASE[scope].get(name) or BASE['light'].get(name)
    if not v:
        return None
    return eval_value(v, scope, seen)


PAIRS = [
    ('--ink', '--bg', 4.5), ('--ink', '--bg-soft', 4.5), ('--ink', '--card', 4.5),
    ('--muted', '--bg', 4.5), ('--muted', '--bg-soft', 4.5), ('--muted', '--card', 4.5),
    ('--faint', '--bg', 4.5), ('--faint', '--bg-soft', 4.5), ('--faint', '--card', 4.5),
    ('--accent', '--bg', 4.5), ('--accent', '--card', 4.5), ('--accent', '--bg-soft', 4.5),
    ('--accent-fg', '--accent', 4.5),
    ('--success', '--bg', 4.5), ('--success', '--card', 4.5),
    ('--warning', '--bg', 4.5), ('--warning', '--card', 4.5),
    ('--danger', '--bg', 4.5), ('--danger', '--card', 4.5),
    ('--code-ink', '--code-bg', 4.5), ('--code-cm', '--code-bg', 4.5),
    ('--code-st', '--code-bg', 4.5), ('--code-kw', '--code-bg', 4.5),
    ('--toast-fg', '--toast-bg', 4.5),
    ('--badge-guofeng', '--badge-guofeng-bg', 4.5), ('--badge-modern', '--badge-modern-bg', 4.5),
    ('--chart-ink', '--chart-bg', 4.5),
    ('--line2', '--card', 3.0), ('--line2', '--bg', 3.0), ('--line2', '--bg-soft', 3.0),
    # ★ 收藏星标按「文字级 4.5:1」判（不是非文本对比度的 3:1）——
    # 它承载「已收藏 / 未收藏」这个状态，是内容而不是装饰，浅色那颗已压深到 #856100
    ('--fav', '--card', 4.5), ('--fav', '--bg', 4.5), ('--fav', '--bg-soft', 4.5),
    # 状态色三件套：前景压在自家淡底上（chip / badge 的实际配色）
    ('--accent', '--accent-bg', 4.5), ('--success', '--success-bg', 4.5),
    ('--warning', '--warning-bg', 4.5), ('--danger', '--danger-bg', 4.5),
    # 淡底上的次文字（辅助说明压在状态底上）
    ('--muted', '--accent-bg', 4.5), ('--muted', '--success-bg', 4.5),
    ('--muted', '--warning-bg', 4.5), ('--muted', '--danger-bg', 4.5),
    # --faint 压在四族淡底上一律查（warning / accent / success / danger）：
    # 深色主题的 --success-bg 实测只有 4.20:1（不达标），
    # 漏掉的那一对是真的不达标，不是「查了会红所以没写」。
    ('--faint', '--warning-bg', 4.5), ('--faint', '--accent-bg', 4.5),
    ('--faint', '--success-bg', 4.5), ('--faint', '--danger-bg', 4.5),
    # 选区：底上的字要读得出来
    ('--selection-fg', '--selection-bg', 4.5),
    # accent 实心按钮里的计数小片
    ('--accent-chip-fg', '--accent-chip-bg', 4.5),
    # accent 实心块的悬停态
    ('--accent-fg', '--accent-hover', 4.5),
    # 占位符（输入框里的提示文字）
    ('--placeholder', '--card', 4.5), ('--placeholder', '--bg', 4.5),
]
for scope in ('light', 'dark'):
    bad = []
    for fg, bg, need in PAIRS:
        f, b = resolve(fg, scope), resolve(bg, scope)
        if f is None or b is None:
            bad.append('%s/%s 未定义' % (fg, bg))
            continue
        r = contrast(f, b)
        if r < need:
            bad.append('%s on %s = %.2f (需 %.1f)' % (fg, bg, r, need))
    check('%s 主题 %d 项对比度达标' % (scope, len(PAIRS)), not bad, '; '.join(bad[:4]))

# ---------- 2a-2. 色系身份色：11 族 × 两档明度 ----------

# 筛选面板里的色系圆点，填色就是这一族的身份色。它是「有意义的图形」
# （WCAG 1.4.11 非文本对比），且必须**看得见**：填色在当前底色上看不出来时，
# 这一排 11 颗就变成了 9 颗 + 2 个空圈。

# 这组断言要同时防住两类退化：身份色是「两主题同值」的，浅色主题里黄
# （对白卡 1.68:1）、橙棕（2.66）、灰（2.65）三颗褪成背景色，深色主题里
# 黑（1.14）塌成黑洞；刻度分两档后，「浅色档忘了指向 -l」也会隐身。

# 核对三件事：① 11 族 × 2 档的原始刻度齐全，且语义层在两主题分别指向对应的档；
#   ② 每一档的填色对所在主题的 --card ≥ 3:1（WCAG 1.4.11）；
#   ③ 例外只有两条，且必须是这两条（白族在浅色主题、黑族在深色主题）。

# 例外那两条的填色必须如实取白 / 取黑，否则就不是这一族；而任何近白压白底、
# 任何近黑压黑底都不可能达到 3:1（相对亮度须同时 ≤0.30 且 ≥0.149，数学上无解）。

# 这两颗的**可辨识由描边承担**：.hsw 的 1px 环用 --swatch-ring（= --line2），
# 对卡片恒 ≥3:1。所以这里豁免的是「填色」，不是「这个色点」——
# 环自己站得住这件事由下面 --swatch-ring 的那一条另行核对。
HUE_FAMILIES = ('red', 'orange', 'yellow', 'green', 'cyan', 'blue', 'purple',
                'magenta', 'gray', 'white', 'black')
# 豁免：(主题, 族) → 理由写在这里，脚本会核对豁免集合恰好是这两条
HUE_EXEMPT = {
    ('light', 'white'): '填色如实取白；可辨识由 1px 描边（--swatch-ring ≥3:1）承担',
    ('dark', 'black'): '填色如实取黑；可辨识由 1px 描边（--swatch-ring ≥3:1）承担',
}
hue_missing, hue_wrong, hue_low = [], [], []
# ① 11 族 × 2 档的原始刻度齐全（原始刻度两主题共用，落在基础层）
for fam in HUE_FAMILIES:
    for tier in ('l', 'd'):
        if resolve('--p-hue-%s-%s' % (fam, tier), 'light') is None:
            hue_missing.append('--p-hue-%s-%s' % (fam, tier))
# ② 语义层按主题各指各的档；③ 每档填色对所在主题的 --card ≥3:1
for scope_key in ('light', 'dark'):
    tier = 'l' if scope_key == 'light' else 'd'
    card = resolve('--card', scope_key)
    for fam in HUE_FAMILIES:
        sem = BASE[scope_key].get('--hue-' + fam)
        want = 'var(--p-hue-%s-%s)' % (fam, tier)
        if sem is None or sem.strip() != want:
            hue_wrong.append('%s 主题的 --hue-%s = %s（应 %s）'
                             % (scope_key, fam, sem, want))
        v = resolve('--hue-' + fam, scope_key)
        if v is None or card is None:
            hue_missing.append('%s 主题 --hue-%s' % (scope_key, fam))
            continue
        if (scope_key, fam) in HUE_EXEMPT:
            continue
        r = contrast(v, card)
        if r < 3.0:
            hue_low.append('%s 主题 %s 色点对卡片 %.2f:1（需 ≥3.0）' % (scope_key, fam, r))
check('色系身份色 11 族 × 两档原始刻度齐全', not hue_missing, '；'.join(hue_missing[:6]))
check('色系身份色语义层按主题各指各的明度档', not hue_wrong, '；'.join(hue_wrong[:4]))
check('色系身份色对卡片底 ≥3:1（白族/黑族两例按描边豁免）', not hue_low, '；'.join(hue_low[:4]))
# 豁免集合本身也要守：多一条少一条都不行（多一条 = 有色点被偷偷放过；
# 少一条 = 某个豁免被当成常规项，脚本会因 3:1 达不到而变红——但那时它红的原因
# 会被误读成「色点太淡」，而不是「豁免名单写错了」）。
check('色系身份色的豁免恰好是白族×浅色主题、黑族×深色主题两条',
      set(HUE_EXEMPT) == {('light', 'white'), ('dark', 'black')},
      '实际 %d 条' % len(HUE_EXEMPT))

# ---------- 2a-3b. 语义层的**明度档对位** ----------

# 上面那条只管 --hue-* 十一族。其余带 -l / -d 两档的刻度（品牌蓝、四族状态色、
# 徽标身份色、代码高亮、accent 实心块里的计数小片…）**没人管**：
# 语义层写错一档不会报错，只会让某一枚颜色在某一主题里彻底隐身。

# 例如浅色主题里把 --accent-line 写成 var(--p-accent-line-d)，
# 学术徽标的边框就成了白底上的一道深蓝细线（1.4:1，看不见）。

# 而上面每一条断言都还是绿的（它是 var()，所以「两套主题齐备」那关过得去；
# 描边明度同档那关比的也是四族**互相之间**，四族一起写错档就一起平）。

# 判据：凡是有 -l 与 -d 两档的刻度，浅色主题的语义值必须指 -l，
# 深色主题的语义值必须指 -d。

# 无两档的刻度——中性阶 --p-gray-* / --p-slate-*、--p-near-black——不参与，
# 它们本来就是主题专属的一整套。
tiered = {}
for m in re.finditer(r'--p-([\w-]+?)-([ld])\s*:', CSS):
    tiered.setdefault(m.group(1), set()).add(m.group(2))
TIERED = {k for k, v in tiered.items() if v == {'l', 'd'}}

tier_bad = []
for scope, want in (('light', 'l'), ('dark', 'd')):
    for name, val in sorted(BASE[scope].items()):
        if name.startswith('--p-'):
            continue
        m = re.fullmatch(r'var\(--p-([\w-]+?)-([ld])\)', val.strip())
        if not m:
            continue
        base, tier = m.group(1), m.group(2)
        if base in TIERED and tier != want:
            tier_bad.append('%s 主题的 %s = %s（应指 -%s 档）'
                            % (scope, name, val, want))
check('语义层按主题各指各的明度档（%d 个双档刻度逐个核对）' % len(TIERED),
      not tier_bad, '; '.join(tier_bad[:4]))

# 色点画在 .hsw 上，环用 --swatch-ring —— 豁免的两颗全靠它站住，这一条不能塌
ring_bad = []
for scope_key in ('light', 'dark'):
    ring = resolve('--swatch-ring', scope_key)
    card = resolve('--card', scope_key)
    if ring is None or card is None:
        ring_bad.append('%s 主题 --swatch-ring 未定义' % scope_key)
    elif contrast(ring, card) < 3.0:
        ring_bad.append('%s 主题 --swatch-ring 对卡片 %.2f:1（需 ≥3.0）'
                        % (scope_key, contrast(ring, card)))
check('色点描边 --swatch-ring 对卡片 ≥3:1（白/黑两色点的可辨识全靠它）',
      not ring_bad, '；'.join(ring_bad[:4]))

# ---------- 2a-3. 徽标淡底必须带染色 ----------

# 四颗徽标（学术 / 色盲安全 / 国风 / 现代）各自有「淡底 + 前景」两件。
# 淡底的价值在于**带色相**——它一眼告诉你是哪一族徽标。

# 深色主题必须带 --p-badge-gf-d-bg / --p-badge-md-d-bg 两枚刻度，否则国风 /
# 现代两颗的底色直接退化成中性的 --p-slate-7：同级的学术（蓝调）与色盲安全
# （绿调）都留着染色，只有这两颗没有——深色主题四个徽标有两个丢了身份色。

# 判据不写死彩度阈值：中性阶本身也带一点冷调（浅色 --p-gray-3 彩度 0.0059、
# 深色 --p-slate-7 彩度 0.0159），所以阈值应当**以该主题自己的中性面为水位**。

#   ① 淡底的彩度 ≥ 1.5 × 同主题中性面（--bg-soft）的彩度 → 确实上了染色；
#   ② 淡底的色相与该徽标**前景**的色相一致（±15°）→ 染的是「这一族」的色，
#      而不是随便染了个色。

# 改主题的灰阶时水位会跟着动，判据不会失准。
badge_bad = []
for scope_key in ('light', 'dark'):
    neutral = resolve('--bg-soft', scope_key)
    if neutral is None:
        badge_bad.append('%s 主题 --bg-soft 未定义' % scope_key)
        continue
    _, nc, _ = chf.hex_to_oklch('#%02X%02X%02X' % neutral)
    for fg_name, bg_name in (('--badge-guofeng', '--badge-guofeng-bg'),
                             ('--badge-modern', '--badge-modern-bg')):
        bg = resolve(bg_name, scope_key)
        fg = resolve(fg_name, scope_key)
        if bg is None or fg is None:
            badge_bad.append('%s 主题 %s / %s 未定义' % (scope_key, fg_name, bg_name))
            continue
        _, bc, bh = chf.hex_to_oklch('#%02X%02X%02X' % bg)
        _, fc, fh = chf.hex_to_oklch('#%02X%02X%02X' % fg)
        if bc < nc * 1.5:
            badge_bad.append('%s 主题 %s 彩度 %.4f < 中性面水位 %.4f（底色退化成中性，徽标丢了身份色）'
                             % (scope_key, bg_name, bc, nc * 1.5))
        dh = abs(bh - fh)
        dh = min(dh, 360 - dh)
        if dh > 15:
            badge_bad.append('%s 主题 %s 色相 %.1f° 与前景 %.1f° 相差 %.1f°（染的不是这一族的色）'
                             % (scope_key, bg_name, bh, fh, dh))
check('徽标淡底两主题都带本族色相的染色（不退化成中性底）', not badge_bad, '；'.join(badge_bad[:4]))

# ---------- 2b. alpha 刻度与基色一致 ----------

# 半透明层用预先算好的 rgba() 刻度 --p-<基色>-a<透明度百分比>，
# 不用 color-mix()（Safari 15.4–16.1 认不得它，变量整条失效 →
# 吸顶工具栏背景消失）。这些刻度是手抄的，必须核对：

#   ① RGB 部分与基色刻度完全一致；② alpha 等于后缀标的那个百分比。

# 抄错一个通道 → 表面层与它的基色对不上，肉眼看是「有点脏的白」，
# 但算出来的对比度已经不是设计意图了。
alpha_bad = []
# ⚠ 这一段扫**两个作用域**：alpha 刻度全部定义在 :root（= light 作用域），
#   BASE['dark'] 里一条都没有 → 只遍历它循环体一次都不执行 → 恒真。
#   （实测：BASE['light'] 的 alpha 刻度数 = 10，BASE['dark'] = 0。）

# 基色优先在同一个作用域里找（找不到再跨作用域找）。
alpha_seen = 0
for scope in ('light', 'dark'):
    for name, val in sorted(BASE[scope].items()):
        m = re.match(r'--p-(.+)-a(\d+)$', name)
        if not m:
            continue
        alpha_seen += 1
        base_name = '--p-' + m.group(1)
        want_alpha = int(m.group(2)) / 100.0
        mm = re.match(r'rgba\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*\)', val)
        if not mm:
            alpha_bad.append('%s 不是 rgba() 形式' % name)
            continue
        got = tuple(float(mm.group(i)) for i in (1, 2, 3))
        got_a = float(mm.group(4))
        base = BASE[scope].get(base_name) or BASE['light'].get(base_name) or BASE['dark'].get(base_name)
        if not base:
            alpha_bad.append('%s 的基色 %s 不存在' % (name, base_name))
            continue
        bm = re.match(r'#([0-9A-Fa-f]{6})', base)
        if not bm:
            alpha_bad.append('%s 的基色 %s 不是 hex' % (name, base_name))
            continue
        want = hex2rgb(bm.group(1))
        if any(abs(g - w) > 0.5 for g, w in zip(got, want)):
            alpha_bad.append('%s 的 RGB %s ≠ 基色 %s' % (name, got, want))
        if abs(got_a - want_alpha) > 1e-6:
            alpha_bad.append('%s 的 alpha %s ≠ %s' % (name, got_a, want_alpha))
check('alpha 刻度与基色刻度逐条一致', not alpha_bad, '; '.join(alpha_bad[:4]))
# 条数也守着：上面那段若因作用域改动再次退化成「一条都不比对」，
# 「逐条一致」会照旧打勾——这一条让它当场变红。
check('alpha 刻度共 10 条（两套主题各 5 层）', alpha_seen == 10, '实得 %d 条' % alpha_seen)

# ---------- 2c. 两套主题的语义 token 齐备 ----------

# 浅色语义层写在基础层 :root，深色那套写在 [data-theme="dark"]。
# 两个块必须覆盖同一批语义 token——深色块漏掉一个，深色主题就会悄悄
# 沿用浅色层的值（两主题渲染出两套颜色，而且只在深色下看得见）。

# 允许只写在基础层（:root）的只有两种：
#   ① 取值是 var() 引用——引用谁就等于谁，自动跟随主题
#      （--chart-bg: var(--card)、--focus-ring: var(--accent) …）

#   ② 两主题本就同值的常量（--text-halo 之类）

# 组件层的非颜色 token（间距 / 圆角 / 字号 / z-index …）不算语义层，不管。
COMPONENT_PAT = re.compile(r'^--(sp|r|fs|z)-')
COMPONENT_EXACT = {'--split-n', '--nav-h', '--head-h', '--stack-h', '--resbar-h', '--sw-h',
                    '--dur', '--ease', '--font-mono', '--icon-copy'}
SHARED_LITERAL = {'--text-halo'}   # 两主题同值的字面量（写死一遍即可）


def is_component_token(name):
    return name.startswith('--p-') or bool(COMPONENT_PAT.match(name)) or name in COMPONENT_EXACT


base_decls = BASE['light']            # :root 基础层（含浅色语义层）
dark_decls = BASE['dark']             # [data-theme="dark"] 覆盖层

orphan = sorted(set(dark_decls) - set(base_decls))
check('深色块里的每个 token 在基础层里也有一份（没有孤立的深色 token）',
      not orphan, '; '.join(orphan[:6]))

unpaired = []
for name, val in sorted(base_decls.items()):
    if is_component_token(name) or name in dark_decls:
        continue
    if not val.startswith('var(') and name not in SHARED_LITERAL:
        unpaired.append('%s=%s' % (name, val))
check('两套主题的语义 token 齐备（浅色有而深色无的，必须是 var() 引用或两主题同值）',
      not unpaired, '; '.join(unpaired[:6]))

# ---------- 2c-2. prefers-contrast 增强必须压得住两套主题 ----------

# 浅色语义层在 :root（0,1,0）、深色语义层在 [data-theme="dark"]（0,1,0），
# 两块规格相同、只靠源码顺序分胜负。所以 @media (prefers-contrast: more)
# 必须带上这两个选择器，**并且**排在两块主题层之后。

# 否则「增加对比度」对某一主题完全失效（--faint 升不到 --muted、
# --line 升不到 --line2）。
m = re.search(r'@media\s*\(prefers-contrast:\s*more\)\s*\{(.*?)\n\}', CSS, re.S)
if not m:
    check('存在 prefers-contrast: more 增强块', False, '未找到该媒体查询')
else:
    pc_sel = m.group(1).replace('\n', ' ')
    # 这里必须真解析：把选择器按逗号切开，要求**至少两段**，且其中一段是纯
    # :root，另一段含 [data-theme="dark"]。

    # 子串测试不够：单个选择器 `:root:not([data-theme="dark"])` **同时含有这两
    # 个子串**——「只盖住浅色主题」也能通过检查，深色主题的高对比度彻底失效
    # 却没人知道。

    sel_raw = pc_sel.split('{')[0].strip()

    # 分段前先查**选择器列表本身合不合法**。`if s.strip()` 把空项悄悄滤掉了，
    # 于是选择器列表末尾多一个逗号（`:root, [data-theme="dark"],`）或中间多一个
    # 逗号（`:root,, ...`）都看不出来。

    # 而这两种写法在 CSS 里是**语法错误**，浏览器会把整条规则丢掉，高对比度增强
    # 对**两套主题同时失效**，页面上只有一条「全部通过」。

    # 判据：列表里不许出现空项（结尾逗号 / 连续逗号）。
    sel_list = sel_raw.split(',')
    empty_sel = [i for i, s in enumerate(sel_list) if not s.strip()]
    check('prefers-contrast: more 增强块的选择器列表语法合法（无空项 / 结尾逗号）',
          not empty_sel,
          '选择器列表第 %s 段是空的——整条规则会被浏览器丢弃，高对比度增强两套主题同时失效'
          % '、'.join(str(i + 1) for i in empty_sel))
    sel_parts = [s.strip() for s in sel_list if s.strip()]
    has_root = any(s == ':root' or s.startswith(':root ') for s in sel_parts)
    has_dark = any('[data-theme="dark"]' in s for s in sel_parts)
    check('prefers-contrast: more 增强块盖住两套主题层（:root 与 [data-theme="dark"] 各一段）',
          has_root and has_dark and len(sel_parts) >= 2,
          '选择器分段 = %s' % sel_parts)
    check('prefers-contrast: more 提升 --faint / --line',
          '--faint: var(--muted)' in pc_sel and '--line: var(--line2)' in pc_sel,
          '增强块未同时提升两处弱对比')
    # 位置：必须排在深色块之后（靠源码顺序取胜）
    dark_pos = CSS.find('[data-theme="dark"] {')
    check('prefers-contrast: more 增强块排在主题层之后（靠源码顺序取胜）',
          dark_pos > 0 and m.start() > dark_pos,
          '增强块在主题层之前')

# ---------- 2d. 状态色三件套齐备 ----------
# 四族（accent / success / warning / danger）各有「前景 / 淡底 / 描边」三件，
# 缺一件就说明体系有洞——将来新增状态色时照着这一套填，不会各写各的。
STATES = ('accent', 'success', 'warning', 'danger')
missing = []
for scope in ('light', 'dark'):
    for st in STATES:
        for suf in ('', '-bg', '-line'):
            name = '--%s%s' % (st, suf)
            if resolve(name, scope) is None and not (suf == '' and name == '--accent'):
                missing.append('%s 缺 %s' % (scope, name))
check('状态色三件套（前景/淡底/描边）四族齐备', not missing, '; '.join(missing[:6]))

# ---------- 2c. 状态色描边的分量一致 ----------
# 同级的状态 chip（绿/黄/红）描边应该一眼看上去是同一档重量，
# 不该出现「绿色框明显比黄框重」。口径：同主题内四族的 -line 明度差 ≤ 0.02。
for scope in ('light', 'dark'):
    ls = []
    for st in STATES:
        v = resolve('--%s-line' % st, scope)
        # 取该主题语义层**真正引用**的刻度名（浅色引 -l、深色引 -d），
        # 再从 oklch 覆盖里读它的明度——按「先 -l 后 -d」的固定顺序硬找会量错族
        # （深色主题量到的是浅色那族的值），深色的 -d 族就永远核不到。
        prim = (BASE[scope].get('--%s-line' % st) or '').strip()
        pm = re.match(r'var\((--[\w-]+)\)$', prim)
        ref = pm.group(1) if pm else ''
        L = None
        for sc in (scope, 'light'):
            if ref and ref in SUP.get(sc, {}):
                mm = re.match(r'oklch\(([\d.]+)', SUP[sc][ref])
                if mm:
                    L = float(mm.group(1))
                break
        if v:
            ls.append((st, v, L))
    if len(ls) == 4:
        Ls = [x[2] for x in ls]
        ok = all(x is not None for x in Ls) and (max(Ls) - min(Ls)) <= 0.02
        check('%s 主题四个状态的描边明度同档（ΔL ≤ 0.02）' % scope, ok,
              ' '.join('%s=%.3f' % (st, L) for (st, _, L) in ls if L is not None))
    else:
        # 四个状态描边只要有一个解析不出来，这条断言就被**整条跳过**且不报错
        # （两个主题各一次）——所以缺一个要报「核对未执行」。
        check('%s 主题四个状态的描边明度同档（ΔL ≤ 0.02）' % scope, False,
              '只解析出 %d/4 个状态描边，核对未执行' % len(ls))


# ---------- 3. 架构纪律 ----------
cssfiles = {os.path.basename(f): io.open(f, encoding='utf-8').read()
            for f in glob.glob(os.path.join(ROOT, 'assets', 'css', '*.css'))}
jsfiles = {os.path.basename(f): io.open(f, encoding='utf-8').read()
           for f in glob.glob(os.path.join(ROOT, 'assets', 'js', '*.js'))}

viol = []
for name, s in cssfiles.items():
    if name == 'tokens.css':
        continue
    for m in re.finditer(r'var\((--p-[\w-]+)', s):
        viol.append('%s: %s' % (name, m.group(1)))
check('组件层不直接引用 --p-* 刻度', not viol, '; '.join(viol[:4]))

defined = set(re.findall(r'(--[\w-]+)\s*:', CSS))
for s in cssfiles.values():
    defined |= set(re.findall(r'(--[\w-]+)\s*:', s))
for s in jsfiles.values():
    defined |= set(re.findall(r"setProperty\('(--[\w-]+)'", s))

dangling = []
for name, s in list(cssfiles.items()) + list(jsfiles.items()):
    body = strip_css_comments(s) if name.endswith('.css') else s
    for m in re.finditer(r"var\((--[\w-]+)|getPropertyValue\('(--[\w-]+)'\)", body):
        tok = m.group(1) or m.group(2)
        if tok not in defined:
            dangling.append('%s: %s' % (name, tok))
check('所有 var() / getPropertyValue() 引用都有定义', not dangling, '; '.join(dangling[:4]))

hard = []
for name, s in cssfiles.items():
    if name == 'tokens.css':
        continue
    # 扫描范围**包含 print.css**——打印样式表也是组件层，里面写死一个 hex
    # 同样绕过令牌体系（打印时用的色值没人再校准）。

    # 色值写法补齐 **oklch() 与 color-mix()**，与 JS 侧那套正则五种写法
    # （hex / rgb / hsl / oklch() / color-mix()）口径一致；口径不一致时，
    # `color: oklch(0.5 0.1 250)` 与 `color-mix(in srgb, ...)` 会从缝里溜过去。
    for i, line in enumerate(strip_css_comments(s).splitlines(), 1):
        for m in re.finditer(
                r'#[0-9A-Fa-f]{3,8}\b'
                r'|rgba?\(\s*[\d.\s,%/]+\)'
                r'|hsla?\(\s*[\d.\s,%/deg]+\)'
                r'|oklch\(\s*[\d.\s,%/deg]+\)'
                r'|color-mix\([^)]*\)', line):
            hard.append('%s:%d %s' % (name, i, m.group(0)))
check('组件层无裸色值（全部走 token；含 oklch() / color-mix()，打印样式表同样受管）',
      not hard, '; '.join(hard[:4]))

# ---------- 3b. 语义层纪律 ----------
# 语义层只允许「引用刻度」或「透明混合」两种写法，不许直接抄一份色值：
# 抄了就等于多了一个没有出处、也不受刻度校准约束的颜色。
SEM_SCOPES = []
for scope in ('light', 'dark'):
    body = BASE[scope]
    for name, val in body.items():
        if name.startswith('--p-'):
            continue
        if val.startswith('#') or re.match(r'oklch\(', val):
            SEM_SCOPES.append('%s: %s = %s' % (scope, name, val))
check('语义层不直接写色值（只引用刻度 / 用 color-mix 派生）', not SEM_SCOPES,
      '; '.join(SEM_SCOPES[:4]))

# ---------- 3c. 旧 token 名不得复活 ----------
# 重命名过的语义 token 一旦在别处复活，就会出现两套叫法各指一色。
RETIRED = ['--accent-soft', '--success-wash', '--success-edge',
           '--ok', '--gold', '--gold-bg', '--gold-line', '--accent2']
revived = []
for name, s in list(cssfiles.items()) + list(jsfiles.items()):
    for old in RETIRED:
        if re.search(re.escape(old) + r'\b', s):
            revived.append('%s: %s' % (name, old))
check('已废弃的 token 名不再出现', not revived, '; '.join(revived[:4]))

# ---------- 3d. JS 层不许私造颜色 ----------

# JS 里的颜色必须是 token 的镜像：唯一允许的字面量是 TOKEN_FALLBACK 里的兜底值，
# 且兜底值必须与 tokens.css 的同名 token 取值一致（两边不许各写一份）。

# 剥注释用共用的那一份（tools/js_text.py）：它认字符串，正则剥法不认——
# 字符串里的 'https://' 会把那一行剩下的代码一起吃掉（漏检 = 假绿），
# 行尾缩进的 // 注释又剥不掉（把注释里的颜色字面量当成代码 = 误报）。

fallback_map = {}
# TOKEN_FALLBACK 对象本身的文本：白名单按**位置**认（字面量必须写在这个对象里），
# 而不是按**取值**认——按取值认的话，这个 hex 值在兜底表里出现过就放过。

# 于是 JS 里任何一处随手写一个 #FFFFFF 都能通过检查（值恰好在表里），
# 与「JS 不许私造颜色」这条纪律相抵触。
fallback_blocks = {}
for name, s in jsfiles.items():
    m = re.search(r'TOKEN_FALLBACK\s*=\s*\{(.*?)\n\}', s, flags=re.S)
    if m:
        fallback_blocks[name] = m.group(1)
        for k, v in re.findall(r"'(--[\w-]+)'\s*:\s*'(#[0-9A-Fa-f]{6})'", m.group(1)):
            fallback_map[k] = v.upper()

# 颜色字面量的**完整**写法清单：6 位 hex 之外，还要认
#   #abc / #ABCD（3–4 位缩写）、#04060AFF（8 位带 alpha）、
#   rgb(0,0,0,.5) / hsl(210 50% 50%) / oklch(0.5 0.1 250) / color-mix(...)

# 少认一种写法，它就能从缝里溜过去。

# rgb/hsl 的参数只允许「数字 · 百分号 · 空白 · 斜杠 / 度」，
# 这样 `'rgb(' + r + ', ' + g + ')'` 这种**运行时拼出来**的字符串不会被误判
# （它里面有引号与字母，不匹配该字符集）。
JS_COLOR_RE = re.compile(
    r'#[0-9A-Fa-f]{3,8}\b'
    r'|rgba?\(\s*[\d.\s,%/]+\)'
    r'|hsla?\(\s*[\d.\s,%/deg]+\)'
    r'|oklch\(\s*[\d.\s,%/deg]+\)'
    r'|color-mix\([^)]*\)')

js_colors = []
for name, s in jsfiles.items():
    body = strip_js_comments(s)
    # 把兜底表那段挖掉——那里的字面量是**允许**的（且另有一条断言核对它与 token 一致）
    blk = fallback_blocks.get(name, '')
    body = body.replace(blk, '') if blk else body
    for m in JS_COLOR_RE.finditer(body):
        v = m.group(0)
        # 这里只有**按位置**的豁免（兜底表那段已在上一行 body.replace(blk, '')
        # 挖掉），不再按值放行——按值的白名单纯属多余，而且正好是它想堵的洞：
        # 任何 JS 文件里随手写一个 #FFFFFF 都能过（兜底表里就有 #FFFFFF）。
        js_colors.append('%s: %s' % (name, v))
check('JS 里没有 token 之外的颜色字面量（含 3/8 位 hex · rgb() · hsl() · oklch() · color-mix()）',
      not js_colors, '; '.join(js_colors[:4]))

# 兜底表不能是空的：JS 里一个颜色字面量都没有时，「JS 里没有 token 之外的颜色字面量」
# 与「JS 兜底色与 token 取值一致」两条都**恒真**——一个扫不到东西的检查等于没有检查。
# （与 alpha 刻度那条「共 10 条」同一个教训。）

# 断言名与实际口径一致：查的就是「非空且 ≥3 条」。
check('JS 兜底色表非空且至少 3 条（防空转）',
      len(fallback_map) >= 3, '实际 %d 条' % len(fallback_map))

drift = []
for tok, val in sorted(fallback_map.items()):
    real = resolve(tok, 'light')
    if real is None:
        drift.append('%s 未定义' % tok)
        continue
    hx = '#%02X%02X%02X' % real
    if hx.upper() != val.upper():
        drift.append('%s 兜底 %s ≠ token %s' % (tok, val, hx))
check('JS 兜底色与 token 取值一致', not drift, '; '.join(drift[:4]))

# ---------- 2e. 打印主题块的完整性 ----------

# @media print 里那一整段 [data-theme="dark"] 是**第三套主题**：
# 它把深色主题的语义值逐条改写成浅色档（白纸打印）。
# 它靠「手抄一份」维护，于是有一个天然的失效模式。

# **新增一个带主题的语义 token 时忘了在打印块里补一条**——
# 打印时它仍是深色主题的取值（近白底上的白字 = 白纸白字，什么都看不见），
# 而上面每一条断言都还是绿的（那些断言量的是屏幕主题，不是打印主题）。

# 判据（不是「必须逐条重写」，而是「打印时**实际取到的值**不能还是深色那套」）：
# 在打印作用域里按 CSS 级联求值（打印块的声明覆盖深色主题块），
# 凡是**取值链最终落在深色专属刻度上**的语义 token，打印时取到的值必须与深色主题不同。

# 这样 --swatch-ring 这种「本身是 var(--line2)、靠 --line2 跟着换」的
# 也能正确判定——它不必被重抄，但打印时确实换成了浅色那档。

# 「深色专属刻度」= 双档刻度的 -d 档（--p-blue-d …）+ 深色中性阶 --p-slate-*。

# 判定走**取值链**而不是「两套主题求值后比大小」：后者对「只在深色层声明的
# token」失效（浅色层求值会回落到基础层，两边相等 → 被当成「与主题无关」→
# 恰恰漏掉了最危险的那一类）。
PRIM_TIER = {}
for m in re.finditer(r'(--p-([\w-]+?)-([ld]))\s*:', CSS):
    PRIM_TIER[m.group(1)] = m.group(3)


def dark_specific_chain(name, seen=None):
    """这个 token 的取值链最终落在深色专属刻度上吗？"""
    seen = seen or set()
    if name in seen:
        return False
    seen.add(name)
    v = (BASE['dark'].get(name) or '').strip()
    m = re.match(r'var\((--[\w-]+)\)$', v)
    if not m:
        return False
    ref = m.group(1)
    if ref.startswith('--p-slate-'):
        return True
    if ref in PRIM_TIER:
        return PRIM_TIER[ref] == 'd'
    return dark_specific_chain(ref, seen)


pm = re.search(r'@media\s+print\s*\{(.*?)\n\}', CSS, re.S)
if not pm:
    check('存在 @media print 的打印主题块', False, '未找到该媒体查询')
else:
    print_decls = {}
    for k, v in re.findall(r'(--[\w-]+)\s*:\s*([^;{}]+);', pm.group(1)):
        print_decls[k] = v.strip()
    dark_names = [n for n in sorted(BASE['dark'])
                  if not n.startswith('--p-') and dark_specific_chain(n)]
    dark_vals = {n: resolve(n, 'dark') for n in dark_names}
    # 在打印作用域里重新求值：打印块的声明覆盖基础层 :root
    saved = BASE['dark']
    BASE['dark'] = dict(BASE['dark'])
    BASE['dark'].update(print_decls)
    try:
        stale = []
        for name in dark_names:
            pv = resolve(name, 'dark')
            # 两种「已覆盖」算合格：① 打印块里**直接重写**了它；
            # ② 它没被重写，但取值链上的某个被重写的 token 让它**跟着变了**
            #    （--swatch-ring → var(--line2) → 打印块改了 --line2）。

            # 直接判「打印值 ≠ 深色值」是错的：有些族的两档本来就同值
            # （--p-hue-green-l 与 -d 是同一颗 #319E43），重写了也一样。
            covered = name in print_decls or (pv is not None and pv != dark_vals[name])
            if not covered:
                stale.append(name)
    finally:
        BASE['dark'] = saved
    # --scrim 是唯一的例外：浮层遮罩在打印时整块被隐藏（print.css 里
    # .simwrap / .zoomwrap 是 display:none），遮罩印不印无所谓。
    stale = [n for n in stale if n != '--scrim']
    check('打印主题块把全部「带主题」的语义 token 都换成了浅色档（%d 个逐个复核）'
          % len(dark_names), not stale, '仍是深色取值：' + '、'.join(stale[:6]))
    # **打印主题的对比度也要真跑一遍**。

    # 上面那条判据是「打印块里提到了这个 token，或它的取值链被改了」——
    # 61 个 token 里有 60 个是靠「提到了」这一支通过的（`or` 短路），
    # 真正被逐个**求值**的只有一个。于是「打印时取到的值」这件事**根本没被查过**。

    # 把打印块里的 --ink 改成 var(--accent-line)（浅色底上也是浅色），
    # 印出来是白字白纸——上面那条照样绿，因为 --ink 确实「被打印块提到了」。

    # 这里把打印作用域真正装进去，再跑一遍与深浅主题同一套对比度矩阵。
    saved2 = BASE['dark']
    BASE['dark'] = dict(BASE['dark'])
    BASE['dark'].update(print_decls)
    try:
        pbad = []
        for fg, bg, need in PAIRS:
            f, b = resolve(fg, 'dark'), resolve(bg, 'dark')
            if f is None or b is None:
                continue
            r = contrast(f, b)
            if r < need:
                pbad.append('%s on %s = %.2f (需 %.1f)' % (fg, bg, r, need))
        check('打印主题下的对比度矩阵也达标（%d 对逐个复核）' % len(PAIRS),
              not pbad, '; '.join(pbad[:4]))
    finally:
        BASE['dark'] = saved2

# ---------- 2f. 浅色主题层不许引用深色中性阶 ----------

# 上面那条查的是「双档刻度取对了档」（--p-blue-l / --p-blue-d）。
# 中性阶是另一回事：--p-gray-* 是浅色主题那一套，--p-slate-* 是深色主题那一套，
# **两套不是同一个东西的两个档位**。

# 浅色主题里写 var(--p-slate-9) 会得到一块近黑的页面底（深色主题的底色），
# 而这条没有任何断言管着：变量引用合法、对比度也可能碰巧达标，页面只是「看着很怪」。

# 只查浅色层（基础层 :root 整块都是浅色语义层，判据干净）；
# 深色层用 --p-slate-* 是正常的。
light_slate = []
for name, val in sorted(BASE['light'].items()):
    for ref in re.findall(r'var\((--[\w-]+)\)', val):
        if ref.startswith('--p-slate-'):
            light_slate.append('%s → %s' % (name, ref))
check('浅色主题层不引用深色中性阶 --p-slate-*', not light_slate, '; '.join(light_slate[:6]))

# ---------- 首帧内联脚本里的深色 theme-color ----------

# index.html 的 <head> 内联脚本在样式表到达前就要写 meta theme-color，
# 那时读不到 CSS 变量，只能写死一个 hex——于是「深色底色」这个值有了两份：
# 内联脚本里的字面量与 tokens.css 的 --p-slate-9。

# 改一处忘了另一处，移动端地址栏的颜色就会与页面底色对不上（浅底深字时尤其明显）。
# 这里把两边钉在一起核对：字面量必须等于 token 的取值。
inline_html = io.open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
m = re.search(r"meta name=\"theme-color-dark\"\s+content=\"(#[0-9A-Fa-f]{6})\"", inline_html)
if not m:
    check('index.html 内联脚本的深色 theme-color 与 token 一致', False, '找不到 theme-color-dark 元信息')
else:
    lit = m.group(1).upper()
    real = resolve('--p-slate-9', 'dark')
    hx = ('#%02X%02X%02X' % real).upper() if real else '?'
    check('index.html 内联脚本的深色 theme-color 与 token 一致', lit == hx,
          '内联 %s ≠ --p-slate-9 %s' % (lit, hx))

# ---------- theme-color meta 也要与 token 同源 ----------

# 上面那条只钉住了 theme-color-dark（内联脚本读的那条）。
# <meta name="theme-color"> 那条仍是散字：不带 media 的那条 → 浏览器实际用的
# 那一条（取「第一条 media 匹配的」，不带 media 的恒匹配）→ 默认（浅色）主题的地址栏色。

# 改了 --p-gray-2 忘了改它，移动端地址栏就会与页面底色对不上，
# 而没有任何一条断言会响——这类「同一个事实有好几处副本」的漂移，
# 本仓库已经吃过好几次亏（版本号三写、README 里的条数、源码注释里的条数）。

# 浏览器（HTML 规范 + Chrome / Firefox 实现）取的是**第一条** media 匹配的，
# 所以带 media 的那些永远抢在脚本改的那条前面——切主题时地址栏纹丝不动，
# 浅色系统 + 深色站点还会配成「浅色地址栏 + 深色页面」。

# head 里只留一条不带 media 的 theme-color（恒匹配、恒生效），脚本改它。
# 所以这里也只钉一条，并且**额外断言**：head 里不允许再有带 media 的
# theme-color——留着就等于把地址栏的颜色交给系统而不是页面，且脚本改不动它。
META_TOKENS = [
    (r'meta name="theme-color"\s+content="(#[0-9A-Fa-f]{6})"(?!\s+media)',
     '--p-gray-2', '默认（浅色）主题'),
]
meta_bad = []
for pat, tok, label in META_TOKENS:
    mm = re.search(pat, inline_html)
    if not mm:
        meta_bad.append('%s 的 theme-color meta 没找到' % label)
        continue
    lit = mm.group(1).upper()
    real = resolve(tok, 'light')
    hx = ('#%02X%02X%02X' % real).upper() if real else '?'
    if lit != hx:
        meta_bad.append('%s 的 theme-color %s ≠ %s %s' % (label, lit, tok, hx))
check('index.html 的 theme-color meta 与 token 同源', not meta_bad, '; '.join(meta_bad[:4]))
# 带 media 的 theme-color 会抢在脚本改的那条前面（浏览器取第一条匹配的），
# 于是切主题时地址栏不再跟随——这类错不许再出现。
media_metas = re.findall(r'<meta\s+name="theme-color"[^>]*\smedia=', inline_html)
check('index.html 不带 media 的 theme-color 只有一条（带 media 的会抢在脚本前面）',
      len(media_metas) == 0,
      '发现 %d 条带 media 的 theme-color：%s' % (len(media_metas), media_metas[:2]))

# ---------- 文档里那两个数（判据项数 / 对比度对数） ----------
# DESIGN.md §4.6 写着「双主题各 N 项」与「M 项判据」——这两个数随本文件
# 改动而变（加一条判据、加一对对比度），没人核就很快过期，而过期不影响任何功能。
def _self_criteria_count():
    """本文件里 check(...) 的调用点个数（AST 数，不靠正则数字符串）。"""
    import ast
    src = open(os.path.join(ROOT, 'tools', 'check_tokens.py'), encoding='utf-8').read()
    tree = ast.parse(src)
    n = 0
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == 'check'):
            n += 1
    return n

_design = open(os.path.join(ROOT, 'DESIGN.md'), encoding='utf-8').read()
_m1 = re.search(r'(\d+) 项，判据覆盖三组', _design)
check('DESIGN.md 里写的判据项数与本文件一致',
      bool(_m1) and int(_m1.group(1)) == _self_criteria_count(),
      '文档 %s / 实测 %d' % (_m1.group(1) if _m1 else '取不到', _self_criteria_count()))
_m2 = re.search(r'双主题各 (\d+) 项', _design)
check('DESIGN.md 里写的对比度对数与 PAIRS 一致',
      bool(_m2) and int(_m2.group(1)) == len(PAIRS),
      '文档 %s / 实测 %d' % (_m2.group(1) if _m2 else '取不到', len(PAIRS)))

print()
if fails:
    print('未通过 %d 项：' % len(fails))
    for f in fails:
        print('  -', f)
    sys.exit(1)
print('全部通过')
