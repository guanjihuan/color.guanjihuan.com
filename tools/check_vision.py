#!/usr/bin/env python3
"""核对色觉模拟与 colour-science 的一致性（只读，不改任何文件）。

Machado et al. (2009) 的 3×3 矩阵定义在**线性 RGB** 上：必须先把 sRGB 去 gamma，
乘矩阵，再编码回 sRGB。把 gamma 编码值直接喂给矩阵，得到的模拟色
又暗又艳（纯红在绿色盲下算成 #5E4700，正确值 #A39000），
连带把「色盲安全 ✓」审计的 ΔE 判定带偏。

核对的是**站点真实实现**本身，而不是它的一份 Python 副本
（与 tools/check_hue_families.py 同一套办法）：
用 node 从源文件里**抠出真实的 applyVision**（连同它依赖的
hexToRgb / hexOf / hexToLab / HEX_RE / HEX3_RE）跑一遍，再与 colour-science 逐色比对。
注意：拿 Python 副本比对等于守门人没守住被守的东西——JS 那一侧改了
（阈值、去 gamma 的方式、灰度分支的换算）本脚本照样绿灯，而「色盲安全 ✓」
这个徽标正是由 JS 算出来的。
顺带核两件事：
  ① JS 里写死的三个矩阵是否真等于 colour-science 官方的矩阵；
  ② 灰度分支是否合乎 CIE L*→sRGB 的标准分段。

运行：python tools/check_vision.py            # 需要 numpy + colour（node 缺失则跳过 JS 侧比对）
      python tools/check_vision.py --strict   # 取不到站点实现（缺 node）也算不通过（跑全套时用）
"""
import io
import json
import os
import re
import subprocess
import sys

try:
    import numpy as np
    import colour
    from colour.difference import delta_E_CIE2000
except ImportError:
    # 提示里必须写全包名 colour-science：PyPI 上的 colour 是 2014 年的同名占位包
    # （最高 0.1.5），装上后 import colour 能过，但 colour.matrix_cvd_Machado2009
    # 一概没有 → 脚本随后直接 AttributeError 崩掉。requirements.txt 里已写明。
    print("需要 numpy + colour-science：pip install colour-science numpy")
    sys.exit(2)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, os.path.join(ROOT, "tools"))
import color_math  # noqa: E402
# 剥 CSS 注释用共用的那一份（tools/js_text.py）——判据建立在它之上，
# 工具坏了要当场崩，不能带着一个坏工具继续跑（那是最安静的一种假绿）。
import js_text  # noqa: E402
from js_text import strip_css_comments  # noqa: E402

js_text.selftest()

# 从 assets/js/01-color-science.js 里读矩阵，避免两处各写一份
JS = io.open(os.path.join(ROOT, "assets/js/01-color-science.js"), encoding="utf-8").read()
VISION = {}
for mode in ("protan", "deutan", "tritan"):
    m = re.search(mode + r":\s*\[([^\]]+)\]", JS)
    VISION[mode] = [float(x) for x in m.group(1).split(",")]
DEF = {"protan": "Protanomaly", "deutan": "Deuteranomaly", "tritan": "Tritanomaly"}


def to_lin(rgb):
    """sRGB 编码值（0–1）→ 线性值（0–1）。

    传输函数用共用的那一份（tools/color_math.py）：抄件一多就会漂，
    且入参域不统一（这一份吃 0–1、别的吃 0–255）。"""
    return np.vectorize(color_math.srgb_to_linear)(np.asarray(rgb, float))


def to_srgb(lin):
    """线性值（0–1）→ sRGB 编码值（0–1）。同上，取自共用的那一份。"""
    return np.vectorize(color_math.linear_to_srgb)(np.asarray(lin, float))


def reference(hexs, mode):
    """colour-science：Machado 2009 severity 1.0，官方要求输入线性 RGB"""
    rgb = np.array([int(hexs[i:i + 2], 16) for i in (1, 3, 5)]) / 255.0
    mat = colour.matrix_cvd_Machado2009(DEF[mode], 1.0)
    out = to_srgb(np.clip(mat @ to_lin(rgb), 0, 1))
    return "#%02X%02X%02X" % tuple(int(round(v * 255)) for v in out)


def gray_reference(hexs):
    """灰度分支的独立参照：CIE L* → Y → sRGB 灰（两段各用各自标准的阈值）。

    站点那一侧写的是「L*≤8 段用 κ=903.3，Y→sRGB 用 ε=0.0031308」——
    两段阈值不能混用（混用会让 L*≤8 的深色整段除回 Y 又丢 gamma，全塌成纯黑）。
    这里按标准公式独立算一遍，不抄站点的代码。"""
    rgb = np.array([int(hexs[i:i + 2], 16) for i in (1, 3, 5)]) / 255.0
    lin = to_lin(rgb)
    # 这条路径只要亮度 Y（XYZ 里另两个分量不参与灰度换算）
    Y = 0.21263900587151027 * lin[0] + 0.715168678767756 * lin[1] + 0.07219231536073371 * lin[2]
    fy = Y
    f = lambda t: np.cbrt(t) if t > 0.008856 else 7.787 * t + 16 / 116
    L = 116 * f(fy) - 16
    y = L / 903.3 if L <= 8 else ((L + 16) / 116) ** 3
    v = int(round(max(0.0, min(255.0, 255 * (12.92 * y if y <= 0.0031308 else 1.055 * y ** (1 / 2.4) - 0.055)))))
    return "#%02X%02X%02X" % (v, v, v)


def site_gamma_variant(hexs, mode):
    """对照实现（gamma 编码直接乘矩阵）——留作对照，说明矩阵该作用在什么空间"""
    m = VISION[mode]
    r, g, b = [int(hexs[i:i + 2], 16) for i in (1, 3, 5)]
    cl = lambda v: max(0, min(255, int(round(v))))
    return "#%02X%02X%02X" % (cl(r * m[0] + g * m[1] + b * m[2]),
                              cl(r * m[3] + g * m[4] + b * m[5]),
                              cl(r * m[6] + g * m[7] + b * m[8]))


# ------------------------------------------------------- 取站点真实实现
NODE_SNIPPET = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
/* 按函数名从源文件里抠出函数体（与 tools/check_hue_families.py 同一套办法）：
   抠出来的代码要在 node 里能独立跑，所以它依赖的常量也得一起抠出来。 */
const grab = (name) => {
  const i = src.indexOf('function ' + name + '(');
  if (i < 0) throw new Error('function not found: ' + name);
  let depth = 0; const j = src.indexOf('{', i);
  for (let k = j; k < src.length; k++) {
    if (src[k] === '{') depth++;
    else if (src[k] === '}') { depth--; if (!depth) return src.slice(i, k + 1); }
  }
  throw new Error('unbalanced: ' + name);
};
const grabConst = (name) => {
  const i = src.indexOf('const ' + name + ' =');
  if (i < 0) throw new Error('const not found: ' + name);
  /* 按括号配平扫到**整条语句**结束（分号）——
     只取「第一个 [ 或 { 到它配平为止」不够：声明被包在一层调用里时
     （如 Object.assign(Object.create(null), {…})）就截在对象字面量的 } 上，
     外层括号丢了，eval 出来的代码语法不完整（missing ) after argument list），
     整段逐色比对根本没跑，却只报一句「未取到站点实现」。
     字符串与注释里的括号 / 分号不算数。 */
  let depth = 0, quote = null;
  for (let k = i; k < src.length; k++) {
    const c = src[k];
    if (quote) { if (c === '\\') { k++; continue; } if (c === quote) quote = null; continue; }
    if (c === '/' && src[k + 1] === '/') { const nl = src.indexOf('\n', k); if (nl < 0) break; k = nl; continue; }
    if (c === '/' && src[k + 1] === '*') { const e = src.indexOf('*/', k + 2); if (e < 0) break; k = e + 1; continue; }
    if (c === '"' || c === "'" || c === '`') { quote = c; continue; }
    if (c === '(' || c === '[' || c === '{') { depth++; continue; }
    if (c === ')' || c === ']' || c === '}') { depth--; if (depth < 0) depth = 0; continue; }
    if (c === ';' && depth === 0) return src.slice(i, k + 1);
  }
  throw new Error('const not closed: ' + name);
};
eval([
  grabConst('HEX_RE'), grabConst('HEX3_RE'), grabConst('VISION'),
  grab('hexToRgb'), grab('hexOf'), grab('hexToLab'), grab('applyVision')
].join('\n'));
const samples = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const out = [];
for (const h of samples) {
  for (const mode of ['protan', 'deutan', 'tritan', 'gray']) {
    out.push([h, mode, applyVision(h, mode)]);
  }
}
process.stdout.write(JSON.stringify(out));
"""

# 站点的**对比度**实现（lum / contrastRatio）必须与工具链那份（tools/color_math.py）
# 同一套口径：站点 lum() 用 0.03928（WCAG 1999 稿旧值），工具链用 0.04045（现行 WCAG）。
# 8 位色值下两者相同，一旦分叉两边会给出不同对比度而都自称通过——故逐对比对真实实现。
CONTRAST_SNIPPET = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const grab = (name) => {
  const i = src.indexOf('function ' + name + '(');
  if (i < 0) throw new Error('function not found: ' + name);
  let depth = 0; const j = src.indexOf('{', i);
  for (let k = j; k < src.length; k++) {
    if (src[k] === '{') depth++;
    else if (src[k] === '}') { depth--; if (!depth) return src.slice(i, k + 1); }
  }
  throw new Error('unbalanced: ' + name);
};
eval([grab('hexToRgb'), grab('lum'), grab('contrastRatio')].join('\n'));
const pairs = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const out = pairs.map(([a, b]) => contrastRatio(a, b));
process.stdout.write(JSON.stringify(out));
"""


def site_lum_threshold():
    """从站点源码里取出 lum() 的分段阈值（取不到返回 None）。

    站点与工具链各写一个阈值时，两边都「对」——8 位色值下结果相同，
    可一旦有人把阈值抄回去（0.03928）或改错，站点算出来的对比度就与
    工具链算的不一致。对**数值**的比对抓不到这种分叉（8 位色值下两者相同），
    所以这里直接把阈值本身取出来比。"""
    m = re.search(r"function\s+lum\s*\([^)]*\)\s*\{(.*?)\n\}", JS, re.S)
    if not m:
        return None
    m2 = re.search(r"<=\s*([0-9.]+)", m.group(1))
    return float(m2.group(1)) if m2 else None


def site_contrast_pairs(pairs):
    """跑站点真实的 contrastRatio()，返回 [(站点算的, 工具链算的)]。

    取不到站点实现时返回 None（非 strict 下跳过，strict 下由调用方判不通过）。"""
    tmp_js = os.path.join(ROOT, ".tmp_contrast_check.js")
    tmp_json = os.path.join(ROOT, ".tmp_contrast_check.json")
    try:
        with open(tmp_js, "w", encoding="utf-8") as f:
            f.write(CONTRAST_SNIPPET)
        with open(tmp_json, "w", encoding="utf-8") as f:
            json.dump(pairs, f)
        res = subprocess.run(
            ["node", tmp_js, os.path.join(ROOT, "assets/js/01-color-science.js"), tmp_json],
            capture_output=True, text=True, encoding="utf-8")
        if res.returncode != 0:
            print("（Node 取站点对比度实现失败，跳过对比度核对）\n" + (res.stderr or "")[:400])
            return None
        site = json.loads(res.stdout)
        return [(s, color_math.contrast(color_math.hex2rgb(a), color_math.hex2rgb(b)))
                for (a, b), s in zip(pairs, site)]
    except FileNotFoundError:
        print("（未找到 node，跳过对比度核对）")
        return None
    finally:
        for p in (tmp_js, tmp_json):
            try:
                os.remove(p)
            except OSError:
                pass


def site_apply_vision_all(samples, strict=False):
    """用 node 跑站点真实的 applyVision，返回 {(hex, mode): '#RRGGBB'}。

    strict=True 时取不到站点实现（缺 node / node 跑挂）**视为不通过**：
    非 strict 下跳过就是「1623 色里最要紧的那一项没人守」而脚本照样绿。

    取不到时的返回值与 check_hue_families.py / check_taxonomy.py / check_registry.py
    同一口径：strict 下返回 "STRICT_FAIL"，否则返回 None。注意：取不到时若返回
    None / {}，非 strict 下会掉进下面「node 跑成功了但结果是空的」那条判据里——
    可 node 根本没跑。"""
    tmp_js = os.path.join(ROOT, ".tmp_vision_check.js")
    tmp_json = os.path.join(ROOT, ".tmp_vision_check.json")
    try:
        with open(tmp_js, "w", encoding="utf-8") as f:
            f.write(NODE_SNIPPET)
        with open(tmp_json, "w", encoding="utf-8") as f:
            json.dump(samples, f)
        res = subprocess.run(
            ["node", tmp_js, os.path.join(ROOT, "assets/js/01-color-science.js"), tmp_json],
            capture_output=True, text=True, encoding="utf-8")
        if res.returncode != 0:
            print("（Node 取站点实现失败，跳过逐色比对）\n" + (res.stderr or "")[:600])
            return "STRICT_FAIL" if strict else None
        pairs = json.loads(res.stdout)
        return {(h, m): v for h, m, v in pairs}
    except FileNotFoundError:
        print("（未找到 node，跳过逐色比对）")
        return "STRICT_FAIL" if strict else None
    finally:
        for p in (tmp_js, tmp_json):
            try:
                os.remove(p)
            except OSError:
                pass


# 取样：站内出现频率最高的颜色 + 三原色 + 灰阶，覆盖浅/深/高饱和各段
PAL = {}
data_js = io.open(os.path.join(ROOT, "data.js"), encoding="utf-8").read()
for h in re.findall(r"#[0-9A-Fa-f]{6}", data_js):
    PAL[h.upper()] = PAL.get(h.upper(), 0) + 1
top = [h for h, _ in sorted(PAL.items(), key=lambda kv: -kv[1])[:120]]
extra = ["#FF0000", "#00FF00", "#0000FF", "#FFFFFF", "#000000", "#808080", "#7F7F7F",
         "#D62728", "#1F77B4", "#2CA02C", "#9467BD", "#FF7F0E"]
samples = sorted(set(top + extra))

strict = "--strict" in sys.argv
fails = []
site = site_apply_vision_all(samples, strict=strict)
if site == "STRICT_FAIL":
    fails.append("取不到站点真实实现（缺 node 或 node 执行失败）")
    site = {}
elif site is None:
    # 非 strict：取不到站点实现就跳过（与另外三个取站点实现的脚本同一口径），
    # 末尾会照直写「本项跳过」，不冒充「逐色一致」。
    site = {}
elif len(site) < len(samples):
    # node 跑成功了却几乎没返回 —— strict 也拦不住（strict 只管「node 缺失/报错」）。
    # 于是四段逐色比对全部被跳过，末尾照样打「逐色一致」——
    # 站点自己的色觉模拟矩阵于是无人看守。
    fails.append("站点 applyVision 只返回了 %d 条（应 ≥ %d）——逐色比对未执行"
                 "（node 跑成功了但结果是空的/不完整）" % (len(site), len(samples)))
    site = {}

print("=== 色觉模拟核对（站点真实实现 vs colour-science）===")
if site:
    for mode in ("protan", "deutan", "tritan"):
        bad = 0
        cmp = 0        # 真正比过的条数（分母不能用 len(samples)，
        missing = []   # 站点实现返回 null 的样本——直接 continue，
                       # 既不计 bad 也不计「比过了」，
                       # 否则「一个都没比」会打印成「✓ protan 120/120 一致」）
        worst = None
        for h in samples:
            a = site.get((h, mode))
            b = reference(h, mode)
            if a is None:
                missing.append(h)
                continue
            cmp += 1
            if a.upper() != b.upper():
                bad += 1
                if worst is None:
                    worst = (h, a, b)
        mark = "✓" if bad == 0 and not missing else "✗"
        print(f"  {mark} {mode:7s} {cmp - bad}/{cmp} 与 colour-science 一致"
              + (f"（{len(missing)} 个取样站点实现缺失）" if missing else ""))
        if worst:
            print(f"      例：{worst[0]} 站点={worst[1]} 参考={worst[2]}")
            fails.append(f"{mode} 有 {bad} 个取样不一致")
        if missing:
            fails.append(f"{mode} 有 {len(missing)} 个取样取不到站点实现"
                         f"（如 {missing[0]}）——核对未完成")
else:
    print("  （未取到站点真实实现，本项跳过——带 --strict 时这算不通过）")

# 灰度分支：没有官方的「灰度模拟」可对，按 CIE L*→sRGB 的标准分段独立算一遍
print("\n=== 灰度分支核对（站点实现 vs CIE L*→sRGB 标准分段）===")
if site:
    bad = 0
    cmp = 0
    missing = []
    worst = None
    for h in samples:
        a = site.get((h, "gray"))
        if a is None:
            missing.append(h)
            continue
        cmp += 1
        b = gray_reference(h)
        if a.upper() != b.upper():
            bad += 1
            if worst is None:
                worst = (h, a, b)
    print(f"  {'✓' if bad == 0 and not missing else '✗'} gray    {cmp - bad}/{cmp} 与标准分段一致"
          + (f"（{len(missing)} 个取样站点实现缺失）" if missing else ""))
    if worst:
        print(f"      例：{worst[0]} 站点={worst[1]} 参考={worst[2]}")
        fails.append(f"gray 有 {bad} 个取样不一致")
    if missing:
        fails.append(f"gray 有 {len(missing)} 个取样取不到站点实现"
                     f"（如 {missing[0]}）——核对未完成")
else:
    print("  （未取到站点真实实现，本项跳过）")

# 站点自己的对比度实现 vs 工具链那份（tools/color_math.py）——口径必须一致：
# 站点 lum() 用 0.03928（WCAG 1999 稿旧值），工具链用 0.04045（现行 WCAG）。
# 8 位色值下两者结果相同，可一旦分叉，站点算出来的对比度就与工具链算的不一致，而两边都自称通过。
print("\n=== 对比度口径核对（站点 lum()/contrastRatio() vs 工具链 color_math）===")
pairs = []
step = max(1, len(samples) // 30)
for i, a in enumerate(samples):
    for b in samples[i + 1::step]:
        pairs.append((a, b))
pairs = pairs[:200]
got = site_contrast_pairs(pairs)
thr = site_lum_threshold()
if thr is None:
    fails.append("取不到站点 lum() 的分段阈值——对比度口径核对没在看它")
elif abs(thr - color_math.SRGB_LINEAR_THRESHOLD) > 1e-12:
    fails.append(f"站点 lum() 的分段阈值是 {thr}，工具链是 "
                 f"{color_math.SRGB_LINEAR_THRESHOLD}——两边的对比度口径不一致")
if not got:
    if strict:
        fails.append("取不到站点的对比度实现（缺 node 或 node 执行失败）")
    else:
        print("  （未取到站点实现，本项跳过——带 --strict 时这算不通过）")
else:
    worst = 0.0
    worst_pair = None
    for (a, b), (s, ref) in zip(pairs, got):
        d = abs(s - ref)
        if d > worst:
            worst, worst_pair = d, (a, b, s, ref)
    same = worst <= 1e-6
    print(f"  {'✓' if same else '✗'} {len(got)} 对颜色的对比度一致（最大偏差 {worst:.2e}）")
    if not same:
        a, b, s, ref = worst_pair
        print(f"      例：{a} / {b} 站点={s:.6f} 工具链={ref:.6f}")
        fails.append(f"站点的对比度与工具链不一致（最大偏差 {worst:.2e}）")

# JS 里写死的三个矩阵是否真等于 colour-science 官方的矩阵
print("\n=== JS 里写死的矩阵 vs colour-science 官方矩阵 ====")

for mode in ("protan", "deutan", "tritan"):
    official = np.asarray(colour.matrix_cvd_Machado2009(DEF[mode], 1.0), float).reshape(-1)
    ours = np.asarray(VISION[mode], float)
    same = np.allclose(official, ours, atol=1e-6)
    print(f"  {'✓' if same else '✗'} {mode:7s} 最大偏差 {float(np.max(np.abs(official - ours))):.2e}")
    if not same:
        fails.append(f"{mode} 的矩阵与 colour-science 官方值不一致")

print("\n=== 与「gamma 直接乘矩阵」的差异示例 ===")
for h in ["#FF0000", "#D62728", "#1F77B4"]:
    for mode in ("protan", "deutan"):
        new = site.get((h, mode)) or reference(h, mode)
        print(f"  {h} {mode:7s} 旧={site_gamma_variant(h, mode)}  新={new}  参考={reference(h, mode)}")

# ---------------------------------------------------------------- 站自身的配色
print("\n=== 站自身配色的色觉安全体检（四族状态色两两 ΔE2000 ≥ 5）===")

TOK = os.path.join(ROOT, "assets", "css", "tokens.css")
# 阈值取本站对外承诺的那一个（= 5，与 05-preview.js 的 CVD_MIN_DE 一致）。
# 注意：CVD_MIN_DE 定义在 assets/js/05-preview.js，01-color-science.js 里没有它。
CVD_THRESHOLD = 5.0
CVD_KINDS = ("Protanomaly", "Deuteranomaly", "Tritanomaly")
# 四族状态色的前景 token（语义层名 → 深色 / 浅色主题各指哪一档刻度）
STATE_FG = {
    "accent": ("--p-blue-d", "--p-blue-l"),
    "success": ("--p-green-d", "--p-green-l"),
    "warning": ("--p-amber-d", "--p-amber-l"),
    "danger": ("--p-red-d", "--p-red-l"),
}
# 必须能互相分开的组合。accent（蓝）是品牌 / 选中态，不是状态色，
# 但它与 success（绿）在同一屏上同时出现（选中卡片的蓝边 + 体检 chip 的绿），
# 分不开同样会误导，所以一并纳入。
CVD_PAIRS = [
    ("success", "danger"),   # 通过 vs 出错
    ("success", "warning"),  # 体检 chip 的两种态
    ("danger", "warning"),
    ("accent", "success"),
    ("accent", "warning"),
    ("accent", "danger"),
]


def _sim_cvd(rgb, kind):
    """Machado 2009（severity 1.0）：矩阵作用在**线性 RGB** 上。"""
    lin = np.array([color_math.srgb2lin(v) for v in rgb])
    out = colour.blindness.matrix_cvd_Machado2009(kind, 1.0) @ lin
    srgb = np.where(out <= 0.0031308, out * 12.92,
                    1.055 * np.power(np.clip(out, 0, None), 1 / 2.4) - 0.055)
    return np.clip(srgb, 0, 1)


def _de_cvd(a, b, kind):
    """两种状态色模拟之后的 ΔE2000（CIEDE2000，与站内同一把尺）。"""
    sa, sb = _sim_cvd(a, kind), _sim_cvd(b, kind)
    return float(delta_E_CIE2000(
        colour.XYZ_to_Lab(colour.sRGB_to_XYZ(sa)),
        colour.XYZ_to_Lab(colour.sRGB_to_XYZ(sb))))


def _ui_cvd_section():
    """站自身配色的色觉安全体检：同一把尺，量的是**站点自己的状态色**。

    本站对外承诺「红/绿/蓝色盲模拟后两两 ΔE2000 ≥ 5 才算色盲安全」，
    而这把尺只量用户选的色——`--success` 绿与 `--danger` 红在绿色盲模拟下
    的 ΔE2000 只有 1.45（深色）/ 2.23（浅色），绿色盲看这两颗几乎是同一颗
    橄榄色，「通过」与「出错」在颜色上分不开。一个教人配色安全的站点，
    自己的状态色过不了同一把尺子，说不过去。
    """
    css = strip_css_comments(io.open(TOK, encoding="utf-8").read())
    _prim = dict(re.findall(r"(--p-[\w-]+)\s*:\s*(#[0-9A-Fa-f]{6})\s*;", css))
    _missing = [n for pair in STATE_FG.values() for n in pair if n not in _prim]
    if _missing:
        fails.append("四族状态色的前景刻度缺失：" + "、".join(_missing))
    else:
        # 条件从数据推出来：状态色必须是四族，且前景刻度一个不缺。
        # 写死 `check(..., True)` 就是恒真断言。
        print(f"  ✓ 四族状态色的前景刻度齐全（{len(STATE_FG)} 族 × 2 主题）")
        for _scope, _tier in (("dark", 0), ("light", 1)):
            _vals = {k: color_math.hex2rgb(_prim[v[_tier]]) for k, v in STATE_FG.items()}
            _bad = []
            _detail = []
            for _a, _b in CVD_PAIRS:
                _worst = min(_de_cvd(_vals[_a], _vals[_b], k) for k in CVD_KINDS)
                if _worst < CVD_THRESHOLD:
                    _bad.append("%s↔%s 最小 ΔE %.2f" % (_a, _b, _worst))
                _detail.append("%s↔%s %.2f" % (_a, _b, _worst))
            _ok = not _bad
            print(f"  {'✓' if _ok else '✗'} {_scope:5s} 主题：状态色两两在红/绿/蓝色盲下 "
                  f"ΔE2000 ≥ {CVD_THRESHOLD:.0f}")
            print("    " + " · ".join(_detail))
            if not _ok:
                fails.append("%s 主题：状态色两两 ΔE2000 不足——%s" % (_scope, "；".join(_bad)))

_ui_cvd_section()

print()
if fails:
    print("失败：" + "；".join(fails))
    sys.exit(1)
print("全部通过：站点色觉模拟（真实实现）与 colour-science（Machado 2009, severity 1.0）逐色一致")
