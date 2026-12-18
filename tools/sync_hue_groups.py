#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 data.js 里 zhongguose / xkcd 两段的分组键按色系判据重排。

运行：python tools/sync_hue_groups.py [--check]

为什么需要这个脚本：
data.js 的 zhongguose / xkcd 两段是**按色系分组**的（分组键 = 组名），
而色系判据会变（口径见 DESIGN §3.1c）——判据一改，分组键就得跟着重排，
手工改 1600 多条分组的归属极易漏。

本脚本用**参照实现**（tools/check_hue_families.py 里的 family_of，
与站点 assets/js/01-color-science.js 的 hueFamilyOfRaw 逐条一致）重排分组：
组内顺序沿用库里的相对次序（不重新排序，改动只体现在「归属哪一族」）。

--check：只报差异不写文件（跑全套时用；实际由 check_hue_families.py 负责核对）。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.stdout.reconfigure(encoding="utf-8")

import data_format  # noqa: E402
from check_hue_families import family_of  # noqa: E402

# 分组键的排列顺序 = 色相环顺序（红→橙棕→黄→绿→青→蓝→紫→粉紫→中性）
# 与 HUE_ORDER（界面上的按钮顺序，按常用程度）不是一回事：
# 这里排的是数据文件里的段顺序，读 data.js 的人按色相环找。
GROUP_ORDER = ["red", "orange", "yellow", "green", "cyan", "blue", "purple",
               "magenta", "gray", "white", "black"]


def regroup(entries):
    """[{name,hex,...}] → {族: [条目]}，组内保持原次序。"""
    out = {g: [] for g in GROUP_ORDER}
    for it in entries:
        fam = family_of(it["hex"], it["name"])
        if fam not in out:
            raise SystemExit(f"未知色系 {fam}：{it['name']} {it['hex']}")
        out[fam].append(it)
    return {g: v for g, v in out.items() if v}


def main():
    import argparse
    ap = argparse.ArgumentParser(description="按色系判据重排 data.js 的分组键")
    ap.add_argument("--check", action="store_true", help="只报差异，不写文件")
    args = ap.parse_args()

    path = ROOT / "data.js"
    data, _ = data_format.load(path.read_text(encoding="utf-8"))
    dirty = False   # 「与判据不一致」——退出码只看它，不看 moved
    problems = []
    for src in ("zhongguose", "xkcd"):
        flat = [it for arr in data[src].values() for it in arr]
        new = regroup(flat)
        old = data[src]
        # 组在文件里的**排列顺序**也要对：Python 的 dict 比较不看键序，
        # `old == new` 只比内容——顺序不对也算没重排。
        want_order = [g for g in GROUP_ORDER if g in new]
        got_order = list(old.keys())
        if got_order != want_order:
            problems.append("%s：分组键顺序与色相环顺序不符（期望 %s，实得 %s）"
                            % (src, "→".join(want_order), "→".join(got_order)))
        if old == new:
            if got_order == want_order:
                print(f"✓ {src}：分组键已是最新（{len(flat)} 色）")
            continue
        dirty = True
        moved = sum(1 for g in GROUP_ORDER for it in new.get(g, []) if it not in old.get(g, []))
        if args.check:
            print(f"✗ {src}：{moved} 条的分组键与判据不符（跑 python tools/sync_hue_groups.py 重排）")
            continue
        data[src] = new
        print(f"↻ {src}：重排 {moved} 条")
    for p in problems:
        print(f"✗ {p}")
    if dirty and not args.check:
        n = data_format.write(path, data)
        print(f"✓ data.js 已写回（{n} 字节）")
    # 退出码看「与判据是否一致」，不看 moved：
    # moved == 0 但 old != new（多一个空组键、组名残留等）同样是没重排。
    if problems or (dirty and args.check):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
