#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""给 CSS 与 xkcd 的中文名补上拼音。

**为什么**：站内三个单色库里，只有中国传统色那 526 条带拼音（`pinyin` 字段），
CSS 的 148 条与 xkcd 的 312 条虽然都有中文名（`zh` 字段），却**没有拼音**——
而单色页的搜索域只吃 `it.sub`（拼音）。于是：
  搜「yuebai」能命中「月白」   ✓
  搜「ailishilan」命中不了「爱丽丝蓝」  ✗
README 与页面上都写着「拼音可搜」，这条承诺只在三分之一的库上成立——
按本仓库自己的规矩「**界面上看得见的名字，搜索必须认**」，这是漏网的一条。

修法：把拼音**算进数据文件**（而不是在浏览器里现算——拼音转换需要词典，
站点是零依赖的纯静态页，塞一个拼音库进去不值当）。
本脚本是这条数据的一处真值：
  python tools/build_pinyin.py           # 补写 / 刷新 data.js 里的 py 字段
  python tools/build_pinyin.py --check   # 只核对（跑全套时用）：缺字段或拼音不对即不通过

拼音由 **pypinyin** 生成（与 tools/check_taxonomy.py 核对中国传统色拼音时
用的是同一个库与同一套参数），缺它即判不通过——不静默跳过。
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import data_format  # noqa: E402

DATA_JS = ROOT / "data.js"

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


def load_pypinyin():
    try:
        from pypinyin import lazy_pinyin, Style
    except ImportError:
        return None
    return lazy_pinyin, Style


def pinyin_of(text, lazy_pinyin, Style):
    """中文名 → 拼音串（全小写、无声调、字母之间不留空格）。

    传统色的拼音是**逐字**拼的（如 丽春红 → lichunhong），
    这里用同一套口径：HTMLLike 对应「lì chūn hóng」这种带空格的，
    这里取 NORMAL（lichunhong）——与 check_taxonomy.py 核对的写法一致。
    """
    return "".join(lazy_pinyin(text, style=Style.NORMAL)).lower()


def entries_with_zh(data):
    """站内所有「有中文名」的条目：(路径, 条目, 中文名)。

    CSS 的 148 条在 data['css']（一个数组），xkcd 的 949 条在 data['xkcd']
    （按族分组的字典）；中国传统色的 526 条**已经有** pinyin 字段，不在本脚本范围内。
    """
    out = []
    for i, it in enumerate(data.get("css") or []):
        if it.get("zh"):
            out.append(("css[%d]" % i, it, it["zh"]))
    for grp, arr in (data.get("xkcd") or {}).items():
        for i, it in enumerate(arr or []):
            if it.get("zh"):
                out.append(("xkcd.%s[%d]" % (grp, i), it, it["zh"]))
    return out


def main():
    ap = argparse.ArgumentParser(description="给 CSS / xkcd 的中文名补拼音")
    ap.add_argument("--check", action="store_true", help="只核对，不写文件（跑全套时用）")
    args = ap.parse_args()

    lib = load_pypinyin()
    if lib is None:
        print("✗ 缺 pypinyin：拼音算不出来")
        print("  这一条不是「锦上添花」——站内已经承诺「拼音可搜」，")
        print("  CSS 与 xkcd 的中文名没有拼音就是承诺没兑现（详见本文件的说明）。")
        print("  装：pip install pypinyin")
        return 1
    lazy_pinyin, Style = lib

    text = DATA_JS.read_text(encoding="utf-8")
    try:
        data, _ = data_format.load(text)
    except ValueError as e:
        print("✗ %s" % e)
        return 1

    entries = entries_with_zh(data)
    if not entries:
        print("✗ data.js 里没有找到任何带中文名的 CSS / xkcd 条目——数据结构变了？")
        return 1
    # 语料下限：entries_with_zh() 只收**带 zh 字段**的条目——
    # 某条 CSS / xkcd 的 zh 被删掉 → 它不在检查范围里 → --check 照样绿，
    # 只是条数变小了。这里断言「CSS 148 条 + xkcd 312 条必须在范围内」。
    n_css = sum(1 for p, it, _ in entries if p.startswith("css"))
    n_xk = sum(1 for p, it, _ in entries if p.startswith("xkcd"))
    if n_css < 148 or n_xk < 312:
        print("✗ 带中文名的条目只有 CSS %d 条 / xkcd %d 条（应为 148 / 312）——"
              "有条目的中文名被删掉了，它们不在拼音核对的范围里"
              % (n_css, n_xk))
        return 1

    missing, wrong, changed = [], [], 0
    for path, it, zh in entries:
        want = pinyin_of(zh, lazy_pinyin, Style)
        got = it.get("py")
        if not got:
            missing.append("%s %s（%s）" % (path, it.get("name", ""), zh))
        elif got != want:
            wrong.append("%s %s：现有 %s ≠ 应为 %s" % (path, it.get("name", ""), got, want))
        else:
            continue
        if not args.check:
            it["py"] = want
            changed += 1

    if args.check:
        if missing or wrong:
            if missing:
                print("✗ %d 条 CSS / xkcd 中文名缺拼音字段 py：" % len(missing))
                for x in missing[:6]:
                    print("   ", x)
            if wrong:
                print("✗ %d 条 py 与 pypinyin 算出的不一致：" % len(wrong))
                for x in wrong[:6]:
                    print("   ", x)
            print("  修：python tools/build_pinyin.py")
            return 1
        print("✓ %d 条 CSS / xkcd 中文名的拼音齐全且与 pypinyin 一致" % len(entries))
        return 0

    if changed:
        n = data_format.write(DATA_JS, data)
        print("已回写 %s（%d KB）：补齐 %d 条拼音" % (DATA_JS.name, n // 1024, changed))
    else:
        print("✓ %d 条 CSS / xkcd 中文名的拼音已经是最新，无需改动" % len(entries))
    return 0


if __name__ == "__main__":
    sys.exit(main())
