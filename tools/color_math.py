#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""色彩数学的唯一真值源（sRGB / CIELAB / Oklab / 色觉模拟 / 对比度）。

仓库里有七八个脚本各自要算色彩：check_tokens（量站点令牌对比度）、
check_ui_cvd（量站点状态色的色觉安全）、check_vision（拿 colour-science
逐色核对站点实现）、check_hue_families（色系判据）、check_taxonomy
（名称 ↔ 色系吻合率）、check_dupes（方案查重）。抄件迟早会漂，
而且漂的方式很隐蔽——**两份抄件都「对」，但对的是不同口径**：

  · 传输函数的入参域不一样：有一份吃 0–255、有一份吃 0–1，
    名字还都叫 srgb2lin / to_lin——互相抄一行就是 255 倍的错。
  · CIEDE2000 两份独立手写：色相归一化写成 `atan2 % 360` 与
    `(atan2 + 360) % 360`，数值上等价，但**改错哪一处只有一份会被发现**。
  · 站点自己的 lum() 用 0.03928（WCAG 1999 稿的阈值），工具链用
    0.04045（现行 WCAG）——8 位色值下两者结果相同，一旦入参不是整数就会分叉。

与 `data_format.py`（data.js 的读写格式）同一思路：**同一件事只有一处真值**。

口径与站点实现（assets/js/01-color-science.js）一致：
  · sRGB 传输函数：c ≤ 0.04045 走线性段，否则 ((c + 0.055) / 1.055) ** 2.4
  · 相对亮度：0.2126 R + 0.7152 G + 0.0722 B（线性 RGB 上算）
  · 对比度：(hi + 0.05) / (lo + 0.05)

用法（与其它工具共用 data_format.py 的写法一致）：
    sys.path.insert(0, os.path.join(ROOT, 'tools'))
    import color_math  # noqa: E402
"""
import math

# WCAG 2.x 现行定义的 sRGB 传输函数分段阈值（1999 稿用的是 0.03928，
# 8 位色值下与本值等价，非整数入参下不等价——全仓库只此一处写死）。
SRGB_LINEAR_THRESHOLD = 0.04045
# 线性 → sRGB 编码段的反向阈值（与上面那个不是同一个数，别混用）
SRGB_ENCODE_THRESHOLD = 0.0031308


# ---------------------------------------------------------------- 基础换算
def hex2rgb(h):
    """'#1F77B4' / '1F77B4' / '#abc' → (r, g, b)（0–255）。"""
    h = str(h).strip().lstrip('#')
    if len(h) == 3:
        h = ''.join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def hex_to_rgb01(h):
    """HEX → [r, g, b]（0–1 归一化）。3 位缩写会展开成 6 位。"""
    return [c / 255.0 for c in hex2rgb(h)]


def srgb_to_linear(c):
    """sRGB 编码值（0–1）→ 线性值（0–1）。"""
    return c / 12.92 if c <= SRGB_LINEAR_THRESHOLD else ((c + 0.055) / 1.055) ** 2.4


def linear_to_srgb(v):
    """线性值（0–1）→ sRGB 编码值（0–1，越界先夹到 [0, 1]）。"""
    v = max(0.0, min(1.0, v))
    return v * 12.92 if v <= SRGB_ENCODE_THRESHOLD else 1.055 * v ** (1 / 2.4) - 0.055


def srgb2lin(c):
    """sRGB 编码值（0–255）→ 线性值（0–1）。

    注意入参域：这一份吃 **0–255**（0–1 的那一份叫 srgb_to_linear）。
    两个名字都在仓库里出现，抄错入参域就是 255 倍的错。"""
    return srgb_to_linear(c / 255.0)


def lum(rgb):
    """相对亮度（WCAG 定义）：线性 RGB 上按 0.2126 / 0.7152 / 0.0722 加权。"""
    r, g, b = [srgb2lin(x) for x in rgb]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    """对比度（WCAG 2.x）：(L_亮 + 0.05) / (L_暗 + 0.05)。"""
    la, lb = lum(a), lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


# ---------------------------------------------------------------- Oklab / Oklch

# 矩阵取 CSS Color 4 §12 的 Oklab 参考值：正向走「线性 RGB → XYZ → LMS → Lab」
# 三步矩阵，反向走 Ottosson 的直接逆矩阵（不严格互逆，差在 1e-4 量级）。
# 注意：check_tokens 的「hex ↔ oklch 严格一一对应」要求**逐字节相等**——

# 反向这一份必须与生成 tokens.css 时用的完全一致。
RGB_TO_XYZ = [
    [0.41239079926595934, 0.357584339383878, 0.1804807884018343],
    [0.21263900587151027, 0.715168678767756, 0.07219231536073371],
    [0.01933081871559182, 0.11919477979462598, 0.9505321522496607],
]
XYZ_TO_LMS = [
    [0.8190224432164319, 0.3619062562801221, -0.12887378261216414],
    [0.0329836671980271, 0.9292868468965546, 0.03614466816999844],
    [0.048177199566046255, 0.26423952494422764, 0.6335478258136937],
]
LMS_TO_LAB = [
    [0.2104542553, 0.7936177850, -0.0040720468],
    [1.9779984951, -2.4285922050, 0.4505937099],
    [0.0259040371, 0.7827717662, -0.8086757660],
]
OKLAB_TO_SRGB = [
    [4.0767416621, -3.3077115913, 0.2309699292],
    [-1.2684380046, 2.6097574011, -0.3413193965],
    [-0.0041960863, -0.7034186147, 1.7076147010],
]


def hex_to_oklab(hexv):
    """HEX → (L, A, B)：Oklab 的三个分量。

    与 hex_to_oklch 同一口径（CSS Color 4 的矩阵链），只是不折成
    彩度 / 色相角——「两个色差多远」要的是 a / b 两个正交分量。
    """
    r, g, b = [srgb_to_linear(v) for v in hex_to_rgb01(hexv)]
    xyz = [sum(RGB_TO_XYZ[i][j] * (r, g, b)[j] for j in range(3)) for i in range(3)]
    lms = [sum(XYZ_TO_LMS[i][j] * xyz[j] for j in range(3)) for i in range(3)]
    # 立方根要保留符号（线性 RGB 全为非负，但浮点误差可能让 LMS 出现极小负值）
    lms = [math.copysign(abs(v) ** (1 / 3), v) if v else 0.0 for v in lms]
    return tuple(sum(LMS_TO_LAB[i][j] * lms[j] for j in range(3)) for i in range(3))


def hex_to_oklch(hexv):
    """HEX → (L, C, H)：Oklch 明度 / 彩度 / 色相角（度）。"""
    L, A, B = hex_to_oklab(hexv)
    return L, math.hypot(A, B), math.degrees(math.atan2(B, A)) % 360


def oklch_to_rgb(L, C, H):
    """(L, C, H) → (r, g, b)（0–255）。

    反向换算用的是 Ottosson 的直接逆矩阵——tokens.css 里的 oklch 值
    就是按它生成的，check_tokens 的「hex ↔ oklch 严格一一对应」
    要求这条路径**逐字节**还原出 tokens.css 里的 hex，所以这里不能换算法。"""
    h = math.radians(H)
    a, b = C * math.cos(h), C * math.sin(h)
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l_ ** 3, m_ ** 3, s_ ** 3
    out = []
    for row in OKLAB_TO_SRGB:
        c = row[0] * l + row[1] * m + row[2] * s
        out.append(max(0, min(255, round(linear_to_srgb(c) * 255))))
    return tuple(out)


# ---------------------------------------------------------------- CIELAB / CIEDE2000
# 线性 sRGB → CIELAB（D65 白点），用于「粉色降级」与 CIEDE2000。
XYZ_D65 = [
    [0.4124564, 0.3575761, 0.1804375],
    [0.2126729, 0.7151522, 0.0721750],
    [0.0193339, 0.1191920, 0.9503041],
]
WHITE = [0.95047, 1.0, 1.08883]


def hex_to_lab(hexv):
    """HEX → CIELAB (L*, a*, b*)。"""
    r, g, b = [srgb_to_linear(v) for v in hex_to_rgb01(hexv)]
    xyz = [sum(XYZ_D65[i][j] * (r, g, b)[j] for j in range(3)) for i in range(3)]
    f = lambda t: t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    fx, fy, fz = f(xyz[0] / WHITE[0]), f(xyz[1] / WHITE[1]), f(xyz[2] / WHITE[2])
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def delta_e_cie2000(hex1, hex2):
    """CIEDE2000 色差（Sharma et al. 公式），输入为 '#RRGGBB'。"""
    L1, a1, b1 = hex_to_lab(hex1)
    L2, a2, b2 = hex_to_lab(hex2)
    kL = kC = kH = 1.0
    C1, C2 = math.hypot(a1, b1), math.hypot(a2, b2)
    Cb = (C1 + C2) / 2
    G = 0.5 * (1 - math.sqrt(Cb ** 7 / (Cb ** 7 + 25 ** 7)))
    a1p, a2p = a1 * (1 + G), a2 * (1 + G)
    C1p, C2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h = lambda x, y: 0.0 if (x == 0 and y == 0) else (math.degrees(math.atan2(y, x)) % 360)
    h1p, h2p = h(a1p, b1), h(a2p, b2)
    dLp = L2 - L1
    dCp = C2p - C1p
    if C1p * C2p == 0:
        dhp = 0.0
    else:
        dhp = h2p - h1p
        if dhp > 180:
            dhp -= 360
        elif dhp < -180:
            dhp += 360
    dHp = 2 * math.sqrt(C1p * C2p) * math.sin(dhp * math.pi / 360)
    Lbp = (L1 + L2) / 2
    Cbp = (C1p + C2p) / 2
    if C1p * C2p == 0:
        hbp = h1p + h2p
    else:
        hbp = (h1p + h2p) / 2
        if abs(h1p - h2p) > 180:
            hbp += 180 if h1p + h2p < 360 else -180
    T = (1 - 0.17 * math.cos(math.radians(hbp - 30))
         + 0.24 * math.cos(math.radians(2 * hbp))
         + 0.32 * math.cos(math.radians(3 * hbp + 6))
         - 0.20 * math.cos(math.radians(4 * hbp - 63)))
    dTheta = 30 * math.exp(-((hbp - 275) / 25) ** 2)
    Cbp7 = Cbp ** 7
    RC = 2 * math.sqrt(Cbp7 / (Cbp7 + 25 ** 7))
    Lbp50 = (Lbp - 50) ** 2
    SL = 1 + (0.015 * Lbp50) / math.sqrt(20 + Lbp50)
    SC = 1 + 0.045 * Cbp
    SH = 1 + 0.015 * Cbp * T
    RT = -math.sin(math.radians(2 * dTheta)) * RC
    x = dLp / (kL * SL)
    y = dCp / (kC * SC)
    z = dHp / (kH * SH)
    return math.sqrt(x * x + y * y + z * z + RT * y * z)


# ---------------------------------------------------------------- 色觉模拟
# Machado et al. (2009) 的严重度 1.0 矩阵，与站点 assets/js/01-color-science.js
# 的 VISION 常量一致（tools/check_vision.py 逐色核对过与 colour-science 一致）。
MACHADO_2009 = {
    "protan": [0.152286, 1.052583, -0.204868,
               0.114503, 0.786281, 0.099216,
               -0.003882, -0.048116, 1.051998],
    "deutan": [0.367322, 0.860646, -0.227968,
               0.280085, 0.672501, 0.047413,
               -0.011820, 0.042940, 0.968881],
    "tritan": [1.255528, -0.076749, -0.178779,
               -0.078411, 0.930809, 0.147602,
               0.004733, 0.691367, 0.303900],
}


def apply_vision(hexv, mode):
    """按 Machado 2009 矩阵在**线性 RGB** 上模拟色觉障碍，返回 '#RRGGBB'。"""
    m = MACHADO_2009[mode]
    lin = [srgb_to_linear(v) for v in hex_to_rgb01(hexv)]
    out = []
    for i in range(3):
        out.append(m[i * 3] * lin[0] + m[i * 3 + 1] * lin[1] + m[i * 3 + 2] * lin[2])
    return "#" + "".join("%02X" % round(linear_to_srgb(v) * 255) for v in out)
