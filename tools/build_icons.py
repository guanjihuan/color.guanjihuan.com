#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GUAN 学术配色指南 — 站点图标资源构建（从 favicon.ico 派生全部 PNG）

用法（在仓库根目录执行）：
    python3 tools/build_icons.py            # 生成 icons/ 下的全部 PNG
    python3 tools/build_icons.py --check    # 只读核对：已入库的 PNG 与本脚本重新生成的
                                            # 是否逐像素一致（不一致则报差异并退出码 1）

设计原则（与本站「零臆造」的口径一致）：
  * **唯一来源是 `favicon.ico`**（用户提供的 .ico）。所有 PNG 都是它的派生物，
    绝不另起一份画法——否则过几个月没人说得清哪张才是「正版」。
  * 派生物分三类，各有各的规矩（见下方各生成函数）：
      - any       方形原图直出（浏览器标签 / 桌面图标 / 社交预览）
      - maskable  Android 自适应图标：图形必须缩进**安全圆**内，四角留给系统裁切
      - monochrome Android 主题图标：只要**单色剪影**（系统按主题着色）
      - apple     iOS 主屏图标：180×180 不透明方形（iOS 自己套圆角）
  * .ico 内部本身就是 PNG 压缩的多尺寸位图（16/32/48/64/128/256），
    浏览器取 favicon 时按需挑那一档，**不需要**任何转码——原文件直接用。

依赖：Pillow（matplotlib 会带进来，但这里显式声明，见 requirements.txt）。
"""

import argparse
import sys
from pathlib import Path

try:
    from PIL import Image, ImageFilter
except ImportError:  # pragma: no cover - 缺依赖时给出可执行的提示
    print("缺少 Pillow：pip install -r requirements.txt（或 pip install pillow）")
    sys.exit(2)

try:
    import numpy as np
except ImportError:  # pragma: no cover
    print("缺少 numpy：pip install -r requirements.txt（或 pip install numpy）")
    sys.exit(2)

ROOT = Path(__file__).resolve().parent.parent
ICO = ROOT / "favicon.ico"

# Windows 控制台默认 GBK，✓/✗/中文输出会崩
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

# .ico 里的最大一档，也是所有派生物的母版
MASTER = 256

# ---- 母版调色板（从 favicon.ico 实测取样，不是凭记忆写的） ----------------
BG = (204, 236, 251)        # 底色：淡蓝
SHADOW = (189, 221, 236)    # 斜投影：底色压暗一档
FLESH = (255, 108, 108)     # 瓜瓤：珊瑚红
CREAM = (238, 241, 186)     # 瓜皮白瓤
GREEN = (23, 106, 0)        # 外皮：深绿
SEED = (45, 32, 25)         # 瓜子

PALETTE = [BG, SHADOW, FLESH, CREAM, GREEN, SEED]
MELON_COLORS = [FLESH, CREAM, GREEN, SEED]

# 安全圆半径占图标边长的比例（Android 规范：直径 80% 的圆 = 半径 40%）
SAFE_RATIO = 0.40

# 输出清单：相对路径 -> 生成器
OUTPUTS = {
    "icons/icon-192.png": "any",
    "icons/icon-512.png": "any",
    "icons/icon-192-maskable.png": "maskable",
    "icons/icon-512-maskable.png": "maskable",
    "icons/icon-512-monochrome.png": "monochrome",
    "icons/apple-touch-icon.png": "apple",
}


# --------------------------------------------------------------------------
# 母版读取与分层
# --------------------------------------------------------------------------
def load_master():
    """取出 .ico 里最大的一档（256×256），转成 RGBA。"""
    if not ICO.exists():
        raise SystemExit(f"找不到 {ICO}——图标构建的唯一来源缺失")
    with Image.open(ICO) as im:
        sizes = sorted(im.ico.sizes(), key=lambda s: s[0])
        if not sizes:
            raise SystemExit(f"{ICO} 里没有任何尺寸的位图")
        best = sizes[-1][0]
        frame = im.ico.getimage(best).convert("RGBA")
    if frame.size != (MASTER, MASTER):
        raise SystemExit(f"母版尺寸应为 {MASTER}×{MASTER}，实际 {frame.size}")
    return frame


def flatten(master):
    """把母版压成**不透明**的方形。

    母版最外一圈像素的 alpha 是 238（不是 255）——那是 .ico 里位图自带的
    边缘抗锯齿残留。这圈半透明留在成品上，深色页面上就是一圈更亮的白边。
    画本身是铺满整格的，直接压到底色上，外圈自然消失。
    """
    return Image.alpha_composite(Image.new("RGBA", master.size, BG + (255,)), master)


def classify(arr):
    """把母版每个像素归到调色板里最近的一档。

    返回 (masks, is_melon)：masks 是各调色板颜色的布尔掩膜字典，
    is_melon 是「属于瓜本体（瓤/白瓤/皮/瓜子）」的布尔数组。
    逐像素最近邻而不是「色差小于阈值就算」——后者在底色与投影之间
    （两者只差 36）会把抗锯齿边缘整片误判，投影就会啃掉瓜的轮廓。
    """
    a = arr[..., :3].astype(np.float64)
    dists = []
    for c in PALETTE:
        d = np.sqrt(((a - np.array(c, dtype=np.float64)) ** 2).sum(axis=2))
        dists.append(d)
    idx = np.stack(dists, axis=0).argmin(axis=0)
    masks = {c: (idx == i) for i, c in enumerate(PALETTE)}
    is_melon = masks[FLESH] | masks[CREAM] | masks[GREEN] | masks[SEED]
    return masks, is_melon


def soft_alpha(arr, masks, is_melon):
    """瓜本体相对「底色」的软 alpha（0..1）。

    母版是 RGBA，但整张画满底色，**alpha 通道没有信息**（除了最外圈一像素的
    抗锯齿残留），所以软边得从颜色反推：像素 = a·瓜色 + (1-a)·底色，解出 a。
    瓜的各层颜色不同，逐层按最近邻取该层的本色来投影，比「统一个阈值」贴合得多。
    """
    a = arr[..., :3].astype(np.float64)
    bgv = np.array(BG, dtype=np.float64)
    alpha = np.zeros(a.shape[:2], dtype=np.float64)
    for c in MELON_COLORS:
        m = masks[c]
        if not m.any():
            continue
        d = np.array(c, dtype=np.float64) - bgv
        denom = float((d * d).sum())
        if denom <= 0:
            continue
        t = ((a - bgv) @ d) / denom
        alpha = np.where(m, np.maximum(alpha, np.clip(t, 0.0, 1.0)), alpha)
    alpha[~is_melon] = 0.0
    return alpha


def dilate_diagonal(mask, steps):
    """把布尔掩膜沿右下 45° 拉伸 steps 格 —— 母版里那条长投影就是这么来的
    （瓜的轮廓沿对角线重复偏移若干次，边界即投影的斜边）。"""
    out = mask.copy()
    cur = mask
    for _ in range(steps):
        nxt = np.zeros_like(cur)
        nxt[1:, 1:] = cur[:-1, :-1]
        cur = nxt
        out |= cur
    return out


# --------------------------------------------------------------------------
# 三类派生物
# --------------------------------------------------------------------------
def make_any(master, size):
    """any：方形原图直出。

    母版 256 → 目标尺寸：缩小时 LANCZOS 足够；放大时 LANCZOS 会把平涂色块
    的硬边糊掉，补一道轻 UnsharpMask 把边找回来（矢量画的边缘在 2× 下
    会明显发虚）。
    """
    if size < MASTER:
        return master.resize((size, size), Image.LANCZOS)
    out = master.resize((size, size), Image.LANCZOS)
    return out.filter(ImageFilter.UnsharpMask(radius=1.2, percent=90, threshold=2))


def make_maskable(master, size):
    """maskable：Android 自适应图标。

    系统会把图标裁成圆形 / 方形 / 水滴形，**只有中心 80% 的圆是安全的**，
    图形必须整个缩在里面；画布其余部分留给背景铺满。
    母版里那条长投影一路伸到右下角——那是「any」版的构图，在 maskable 里
    必须重画：按瓜轮廓沿对角线重新外推，保证裁切后仍是从瓜体连续延伸的斜影。
    """
    arr = np.array(master)
    masks, is_melon = classify(arr)
    alpha = soft_alpha(arr, masks, is_melon)

    # 瓜在母版里的实际外接范围（用软 alpha 的有效像素，避免抗锯齿边缘把框撑大）
    ys, xs = np.nonzero(alpha > 0.02)
    if len(xs) == 0:
        raise SystemExit("母版里没找到瓜本体，分类阈值可能需要复核")
    cx, cy = (xs.min() + xs.max()) / 2.0, (ys.min() + ys.max()) / 2.0
    far = np.sqrt(((xs - cx) ** 2) + ((ys - cy) ** 2)).max()

    # 缩到安全圆内（留 4% 余量给描边与抗锯齿）
    k = (SAFE_RATIO * size * 0.96) / far

    # 瓜图层：保留原来的红瓤 / 白瓤 / 绿皮的配色，alpha 用软边
    rgb = arr[..., :3].astype(np.float64)
    melon_master = Image.fromarray(
        np.concatenate(
            [rgb, (alpha * 255).astype(np.uint8)[..., None]], axis=2
        ).astype(np.uint8),
        "RGBA",
    )
    ns = max(1, int(round(MASTER * k)))
    melon_scaled = melon_master.resize((ns, ns), Image.LANCZOS)

    # 画布：底色铺满
    canvas = Image.new("RGBA", (size, size), BG + (255,))

    # 投影：瓜的实心轮廓沿右下 45° 外推，直到画布角
    solid_img = Image.new("L", (size, size), 0)
    ox = int(round(size / 2 - cx * k))
    oy = int(round(size / 2 - cy * k))
    solid_img.paste(melon_scaled.getchannel("A"), (ox, oy))
    solid = np.array(solid_img) > 127
    shadow = dilate_diagonal(solid, size) & ~solid
    shadow_layer = Image.new("RGBA", (size, size), SHADOW + (255,))
    shadow_layer.putalpha(Image.fromarray((shadow * 255).astype(np.uint8), "L"))
    canvas = Image.alpha_composite(canvas, shadow_layer)

    canvas.paste(melon_scaled, (ox, oy), melon_scaled)
    return canvas


def make_monochrome(master, size):
    """monochrome：Android 主题图标。

    系统按主题色给这张图**重新着色**，所以图里不能有第二种颜色——
    只有一张纯黑剪影 + 透明底。剪影取瓜的实心轮廓（外皮之内全部填实，
    瓜子也是实心的，不镂空）。
    """
    arr = np.array(master)
    masks, is_melon = classify(arr)
    alpha = soft_alpha(arr, masks, is_melon)

    # 填实：外轮廓之内全部算作瓜体（白瓤是环，环内外的瓜瓤要连成一片）
    solid = alpha > 0.5
    try:
        from scipy import ndimage

        solid = ndimage.binary_fill_holes(solid)
    except ImportError:
        # 注意：缺 scipy = 硬失败，不静默退化成凸包近似（白瓤环留空，
        # 画出来的图标与入库的不一致，把人引向「图标不一致」而不是「环境缺库」）。
        # 与同文件对 Pillow / numpy 的处理一致。
        sys.exit("需要 scipy：pip install scipy（图标镂空要靠它填洞，"
                 "退化到凸包近似会画出不一样的图标）")

    # 纯黑 + 上述 alpha（剪影直接取 sil 的点阈值）
    sil = Image.fromarray((solid * 255).astype(np.uint8), "L")
    sil = sil.resize((size, size), Image.LANCZOS)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.putalpha(sil.point(lambda v: 255 if v > 127 else 0))
    return out


def make_apple(master, size=180):
    """apple-touch-icon：iOS 主屏图标。

    iOS 自己套圆角，所以**不要**自己抠圆角，也不要留透明（iOS 会把透明
    补成黑）。整块铺满、方形、实心即可。
    """
    return make_any(master, size)


GENERATORS = {
    "any": make_any,
    "maskable": make_maskable,
    "monochrome": make_monochrome,
    "apple": make_apple,
}

# 每个输出的目标尺寸
SIZES = {
    "icons/icon-192.png": 192,
    "icons/icon-512.png": 512,
    "icons/icon-192-maskable.png": 192,
    "icons/icon-512-maskable.png": 512,
    "icons/icon-512-monochrome.png": 512,
    "icons/apple-touch-icon.png": 180,
}


def build_all():
    master = flatten(load_master())
    made = {}
    for rel, kind in OUTPUTS.items():
        size = SIZES[rel]
        img = GENERATORS[kind](master, size)
        made[rel] = img
    return made


def check(made):
    """逐像素核对已入库的文件与重新生成的是否一致。"""
    problems = []
    for rel in OUTPUTS:
        path = ROOT / rel
        if not path.exists():
            problems.append(f"缺失：{rel}")
            continue
        cur = Image.open(path).convert("RGBA")
        new = made[rel]
        if cur.size != new.size:
            problems.append(f"尺寸不符：{rel}（入库 {cur.size} / 生成 {new.size}）")
            continue
        ca = np.array(cur).astype(int)
        na = np.array(new).astype(int)
        diff = np.abs(ca - na).max(axis=2)
        n = int((diff > 0).sum())
        if n:
            worst = int(diff.max())
            problems.append(f"像素不符：{rel}（{n}/{diff.size} 个像素不同，最大差 {worst}）")
    return problems


def main():
    ap = argparse.ArgumentParser(description="从 favicon.ico 构建 icons/ 下的全部 PNG")
    ap.add_argument("--check", action="store_true", help="只读核对，不写文件")
    args = ap.parse_args()

    made = build_all()
    if args.check:
        problems = check(made)
        if problems:
            print("图标资源与 favicon.ico 不一致：")
            for p in problems:
                print("  ✗", p)
            print("\n跑 `python tools/build_icons.py` 重新生成。")
            return 1
        print(f"✓ 全部通过：{len(OUTPUTS)} 个 PNG 与 favicon.ico 逐像素一致")
        return 0

    for rel, img in made.items():
        path = ROOT / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        img.save(path, "PNG", optimize=True)
        print(f"✓ {rel}（{img.size[0]}×{img.size[1]}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
