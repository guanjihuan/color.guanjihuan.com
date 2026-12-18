#!/usr/bin/env python3
"""「筛选轴契约 + 三页对齐」专项冒烟测试。

与其它专项互不覆盖——这里只管两类事：

  A. 筛选轴的契约：界面上看得见的字，搜索必须认。
     面板上写着「橙棕」那一族有 186 条颜色，搜「橙棕」却是 0 命中，
     用户只会以为功能坏了，所以这里逐轴核对，哪根轴漏一次当场报出来。

  B. 三页的同类机制必须一致：排序档名、分面选项的「0 命中变暗」口径、
     卡片的无障碍名、行动按钮的可及名、色标的最小目标尺寸。

运行：python3 tools/smoke_test_facet_axes.py（需 playwright + chromium）
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
URL = (ROOT / "index.html").as_uri()

# Windows 控制台默认 GBK，✓/✗ 与中文输出会崩。
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

# 断言助手与失败清单共用一份（tools/assert_util.py）：九个冒烟脚本各抄一份
# check()，十份逐字相同的抄件迟早漂（改了一处的输出格式、另外八处没跟上，
# 于是同一个仓库里九份测试报告长得不一样）。
sys.path.insert(0, str(Path(__file__).resolve().parent))
from assert_util import FAILS as fails, check  # noqa: E402


# 每一根分面轴：内容类型 + 容器选择器 + 轴名
AXES = [
    ("pal", "#curTone", "色调"),
    ("pal", "#curCount", "色数"),
    ("ramp", "#grCat", "来源"),
    ("ramp", "#grType", "类型"),
    ("color", "#colSrc", "来源"),
    ("color", "#colHue", "色系"),
    ("color", "#colLight", "明度"),
    ("color", "#colChroma", "鲜艳度"),
]

# 三页的排序下拉
SORTS = [("pal", "#curSort"), ("ramp", "#grSort"), ("color", "#colSort")]


def visible_hits(page):
    """当前可见内容类型的结果条数（隐藏分区里残留的 DOM 不算）。

    返回 -1 = 当前根本没有可见的结果区，是哨兵值；调用方必须当成失败，
    否则「结果区整个坏掉」会被判成「每个选项名都搜得到」。"""
    return page.evaluate("""() => {
        const sec = [...document.querySelectorAll('section[id^=tab-]')].find(s => !s.hidden);
        if (!sec) return -1;
        return sec.querySelectorAll('.pal, .cmb, .chip').length;
    }""")


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1000})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto(URL)
        page.wait_for_timeout(900)

        # ===== A. 每一根分面轴上的可见文字都得能搜到 =====
        for tab, sel, axname in AXES:
            page.evaluate("(t) => setContent(t)", tab)
            page.wait_for_timeout(1200)
            page.fill("#curSearch", "")
            page.wait_for_timeout(500)
            labels = page.evaluate(
                """(s) => [...document.querySelectorAll(s + ' .fbtn')]
                       .map(b => (b.dataset.v || '') + '\\u0001' +
                              Array.from(b.childNodes).filter(n => n.nodeType === 3)
                                   .map(n => n.nodeValue).join('').trim())""",
                sel)
            bad = []
            # 注意：轴必须真的存在且有选项，否则下面那个 for 一次都不跑、bad 恒为空，
            # 「每个选项名都能搜到」恒真（轴改名即整份文件的断言全部作废）。
            # 「扫到 0 个即判失败」是站内既有的做法（见 tools/audit_names.py）。
            check(f"{tab} 页「{axname}」轴存在且有选项", len(labels) > 0,
                  "选择器 " + sel + " 没取到任何选项")
            for entry in labels:
                v, vis = entry.split("\u0001", 1)
                vis = vis.strip()
                # 「全部」是这一维的复位按钮，不是内容类目：库里没有叫「全部」的
                # 东西，搜它必然 0 命中，不在契约内。
                if not vis or vis.startswith("全部"):
                    continue
                page.fill("#curSearch", vis)
                page.wait_for_timeout(420)
                n = visible_hits(page)
                if n <= 0:      # 0 = 搜不到；-1 = 结果区整个不在（更糟）
                    bad.append(vis + "（可见结果条数 " + str(n) + "）")
            page.fill("#curSearch", "")
            page.wait_for_timeout(250)
            check(f"{tab} 页「{axname}」轴上的每个选项名都能搜到", not bad, "、".join(bad))
            # 哨兵单独报一条：结果区整个不可见时，「bad」里每项都带 -1，
            # 但根因值得单列（否则一批断言一起红，看不出病根）。
            check(f"{tab} 页有可见的结果区（搜索域核对的前提）",
                  visible_hits(page) >= 0, str(visible_hits(page)))

        # ===== B. 色系族名（单列一条断言） =====
        page.evaluate("() => setContent('color')")
        page.wait_for_timeout(1200)
        hue_hits = {}
        for fam in ("橙棕", "粉紫", "青"):
            page.fill("#curSearch", fam)
            page.wait_for_timeout(500)
            hue_hits[fam] = visible_hits(page)
        page.fill("#curSearch", "")
        page.wait_for_timeout(300)
        check("单色页搜「橙棕」能命中那一族（面板上写着 186 条）",
              hue_hits["橙棕"] > 0, str(hue_hits))
        check("单色页搜「粉紫」能命中那一族", hue_hits["粉紫"] > 0, str(hue_hits))
        check("单色页搜「青」能命中那一族", hue_hits["青"] > 0, str(hue_hits))

        # ===== B2. 拼音可搜：CSS 与 xkcd 的中文名也要能按拼音搜到 =====
        # 注意：站内写着「拼音可搜」，所以三套库都要能按拼音搜到。
        py_hits = {}
        for py in ("ailisilan", "gudongbai", "feihong", "yuebai"):
            page.fill("#curSearch", py)
            page.wait_for_timeout(450)
            py_hits[py] = visible_hits(page)
        page.fill("#curSearch", "")
        page.wait_for_timeout(300)
        # 爱丽丝蓝（CSS）/ 古董白（CSS）/ 绯红（xkcd）/ 月白（传统色）
        check("搜「ailisilan」命中 CSS 的「爱丽丝蓝」（拼音可搜要三套库都成立）",
              py_hits["ailisilan"] > 0, str(py_hits))
        check("搜「gudongbai」命中 CSS 的「古董白」", py_hits["gudongbai"] > 0, str(py_hits))
        check("搜「feihong」命中 xkcd 的「绯红」", py_hits["feihong"] > 0, str(py_hits))
        check("搜「yuebai」命中传统色的「月白」（守住别退）",
              py_hits["yuebai"] > 0, str(py_hits))

        # ===== C. 三页的排序档名逐字一致 =====
        page.fill("#curSearch", "")
        names = {}
        for tab, sel in SORTS:
            page.evaluate("(t) => setContent(t)", tab)
            page.wait_for_timeout(900)
            names[tab] = page.evaluate(
                """(s) => { const o = document.querySelector(s + ' option[value=name]');
                          return o ? o.textContent.trim() : null; }""", sel)
        check("三页排序下拉的「按名称」显示名逐字相同",
              names["pal"] is not None and names["pal"] == names["ramp"] == names["color"],
              str(names))

        # ===== D. 「全部」那一档永不变暗（它是这一维的复位钮） =====
        # 用一个搜不到任何东西的词：所有选项的命中数都是 0。
        for tab, sel, axname in AXES:
            page.evaluate("(t) => setContent(t)", tab)
            page.wait_for_timeout(1000)
            page.fill("#curSearch", "zzz查无此词zzz")
            page.wait_for_timeout(700)
            st = page.evaluate(
                """(s) => {
                    const bs = [...document.querySelectorAll(s + ' .fbtn')];
                    const all = bs.find(b => b.dataset.v === 'all');
                    const others = bs.filter(b => b.dataset.v !== 'all');
                    return {
                        allDim: all ? all.classList.contains('zero') : null,
                        othersDim: others.filter(b => b.classList.contains('zero')).length,
                        others: others.length,
                    };
                }""", sel)
            check(f"{tab} 页「{axname}」轴：0 命中时「全部」不变暗",
                  st["allDim"] is False, str(st))
            check(f"{tab} 页「{axname}」轴：0 命中的其它选项变暗",
                  st["others"] > 0 and st["othersDim"] == st["others"], str(st))
        page.fill("#curSearch", "")
        page.wait_for_timeout(400)

        # ===== D2. 同一条规则，但「全部」不是选中项的情形 =====
        # 注意：dimIfZero 的判据是 `!on && v !== 'all' && n === 0`，只有「选了别的项」
        # 且这一维 0 命中时，`v !== 'all'` 这道守卫才被问到，这里逐轴走一遍。
        for tab, sel, axname in AXES:
            page.evaluate("(t) => setContent(t)", tab)
            page.wait_for_timeout(1000)
            picked = page.evaluate(
                """(s) => {
                    const bs = [...document.querySelectorAll(s + ' .fbtn')];
                    const other = bs.find(b => b.dataset.v !== 'all');
                    if (!other) return null;
                    other.click();
                    return other.dataset.v;
                }""", sel)
            if picked is None:
                check(f"{tab} 页「{axname}」轴：存在可切换的非「全部」选项", False, "没有非「全部」选项")
                continue
            page.wait_for_timeout(700)
            # 再搜一个查无此词的词：这一维的所有命中数归零，「全部」的计数也归零
            page.fill("#curSearch", "zzz查无此词zzz")
            page.wait_for_timeout(900)
            st = page.evaluate(
                """(s) => {
                    const bs = [...document.querySelectorAll(s + ' .fbtn')];
                    const all = bs.find(b => b.dataset.v === 'all');
                    const others = bs.filter(b => b.dataset.v !== 'all');
                    return {
                        allDim: all ? all.classList.contains('zero') : null,
                        allOn: all ? all.classList.contains('on') : null,
                        othersDim: others.filter(b => b.classList.contains('zero')).length,
                        others: others.length,
                    };
                }""", sel)
            check(f"{tab} 页「{axname}」轴：选中别的项 + 0 命中时「全部」仍不变暗",
                  st["allDim"] is False and st["allOn"] is False, str(st))
            # 复原：把这一维点回「全部」（否则后面的用例会带着这一维的条件跑，
            # 出现「搜 Okabe-Ito 却 0 命中」这种别处造成的失败）
            page.evaluate("(s) => { const a = document.querySelector(s + \" .fbtn[data-v='all']\"); if (a) a.click(); }", sel)
            page.wait_for_timeout(400)
            page.fill("#curSearch", "")
            page.wait_for_timeout(500)

        # ===== E. 色板页的搜索相关度排序 =====
        page.evaluate("() => setContent('pal')")
        page.wait_for_timeout(1200)
        page.fill("#curSearch", "Okabe-Ito")
        page.wait_for_timeout(800)
        first_is_exact = page.evaluate(
            """() => { const n = document.querySelector('#curGrid .pal .nm');
                      return n ? n.textContent.trim().toLowerCase().startsWith('okabe-ito') : false; }""")
        check("色板页：搜到的完全同名色板排在只「包含」的前面", bool(first_is_exact))
        page.fill("#curSearch", "")
        page.wait_for_timeout(400)

        # ===== F. 色板卡的无障碍名含看得见的角标 =====
        page.evaluate("() => setContent('pal')")
        page.wait_for_timeout(1200)
        card_names = page.evaluate(
            """() => [...document.querySelectorAll('#curGrid .pal')].slice(0, 40).map(e => ({
                aria: e.getAttribute('aria-label') || '',
                badge: (e.querySelector('.tags .badge') || {}).textContent || '',
            }))""")
        missing = [c["badge"] for c in card_names
                   if c["badge"] and c["badge"] not in c["aria"]]
        check("色板卡的无障碍名里带着看得见的角标文字", not missing, "、".join(missing[:5]))

        # ===== G. 卡片行动按钮的可及名必须唯一（带卡名） =====
        page.evaluate("() => setContent('pal')")
        page.wait_for_timeout(1200)
        pal_ops = page.evaluate(
            """() => [...document.querySelectorAll('#curGrid .pal')].map(card => {
                 const nm = (card.querySelector('.nm') || {}).textContent || '';
                 return [...card.querySelectorAll('.ops button')].map(b => ({
                     label: b.getAttribute('aria-label') || '',
                     ok: (b.getAttribute('aria-label') || '').includes(nm),
                 }));
             }).flat()""")
        check("色板卡的行动按钮可及名都带卡名（不重名）",
              bool(pal_ops) and all(o["ok"] for o in pal_ops),
              str([o["label"] for o in pal_ops if not o["ok"]][:3]))
        page.evaluate("() => setContent('ramp')")
        page.wait_for_timeout(1400)
        ramp_ops = page.evaluate(
            """() => [...document.querySelectorAll('#grWrap .cmb')].map(card => {
                 const nm = (card.querySelector('.cmn') || {}).textContent || '';
                 return [...card.querySelectorAll('.ops button')].map(b => ({
                     label: b.getAttribute('aria-label') || '',
                     ok: (b.getAttribute('aria-label') || '').includes(nm),
                 }));
             }).flat()""")
        check("色阶卡的行动按钮可及名都带色阶名（不重名）",
              bool(ramp_ops) and all(o["ok"] for o in ramp_ops),
              str([o["label"] for o in ramp_ops if not o["ok"]][:3]))

        # ===== H. 色阶色标的最小目标尺寸（WCAG 2.5.8：24×24） =====
        page.evaluate("() => setContent('ramp')")
        page.wait_for_timeout(1400)
        mark_box = page.evaluate(
            """() => { const e = document.querySelector('#grWrap .strip .s');
                      if (!e) return null;
                      const r = e.getBoundingClientRect();
                      return [Math.round(r.width), Math.round(r.height)]; }""")
        check("色阶色标的点击目标 ≥ 24×24（WCAG 2.5.8）",
              mark_box is not None and mark_box[0] >= 24 and mark_box[1] >= 24, str(mark_box))

        # ===== I. 跳过链接：存在、平时藏起来、聚焦时能跳到结果区 =====
        # 注意：必须重新加载页面——上面几轮在搜索框里打过字，浏览器记住了
        # 「顺序聚焦的起点」，blur() 不会复位它，第一次 Tab 就不是从页首开始。
        page.goto(URL)
        page.wait_for_timeout(1000)
        skip = page.evaluate(
            """() => { const a = document.querySelector('a.skip');
                      if (!a) return null;
                      const r = a.getBoundingClientRect();
                      return {href: a.getAttribute('href'), text: a.textContent.trim(),
                              onscreen: r.bottom > 0 && r.top < window.innerHeight}; }""")
        check("页首有跳过链接，且平时不在视口里", skip is not None and not skip["onscreen"], str(skip))
        page.keyboard.press("Tab")
        focused_is_skip = page.evaluate(
            "() => document.activeElement.classList.contains('skip')")
        check("按 Tab 第一下落在跳过链接上", bool(focused_is_skip))
        if focused_is_skip:
            page.keyboard.press("Enter")
            page.wait_for_timeout(400)
            landed = page.evaluate(
                "() => { const r = document.getElementById('results'); return !!r && r.contains(document.activeElement); }")
            check("跳过链接的落点是结果区", bool(landed))

        # ===== I2. 跳过链接不能碰 hash：整站状态都存在 hash 的参数里 =====
        # 注意：href="#results" 触发 hashchange → readHash() 回落默认值，搜索词 / 筛选 /
        # 当前内容类型被静默清空；上一条只验「焦点落在结果区」，验不出状态被清。
        page.goto(URL)
        page.wait_for_timeout(1000)
        page.evaluate("() => setContent('ramp')")
        page.wait_for_timeout(900)
        page.fill("#curSearch", "viridis")
        page.wait_for_timeout(700)
        before = page.evaluate(
            """() => ({hash: location.hash, type: contentType, q: curState.q,
                           style: curState.style})""")
        # 用真实点击（不是 .click() 的程序化调用）——程序化 click 同样触发默认行为，
        # 但真实点击才走得完「聚焦 → 回车 → 浏览器导航」这条用户路径。
        page.focus("a.skip")
        page.keyboard.press("Enter")
        page.wait_for_timeout(700)
        after = page.evaluate(
            """() => ({hash: location.hash, type: contentType, q: curState.q,
                           style: curState.style})""")
        check("点跳过链接不改变地址栏里的 hash（否则状态会被 readHash 清空）",
              after["hash"] == before["hash"], f"{before['hash']} → {after['hash']}")
        check("点跳过链接后搜索词 / 筛选 / 当前类型都还在",
              after["q"] == before["q"] and after["type"] == before["type"]
              and after["style"] == before["style"],
              f"{before} → {after}")
        # 兜底那条路：任何纯片段的 hash（页内锚点）都不得被当成状态。
        # 判据：writeHash() 写出来的 hash 一定是参数形式（含 '='），纯片段没有。
        page.evaluate("() => { location.hash = '#results'; }")
        page.wait_for_timeout(700)
        after2 = page.evaluate(
            """() => ({hash: location.hash, type: contentType, q: curState.q,
                           style: curState.style})""")
        check("纯片段的 hash（页内锚点）不触发状态重置",
              after2["q"] == before["q"] and after2["type"] == before["type"]
              and after2["style"] == before["style"], f"{before} → {after2}")

        # ===== J. 结果区有标题（读屏的「按标题跳转」能直达内容） =====
        heads = page.evaluate(
            """() => [...document.querySelectorAll('section[id^=tab-] h2')].map(h => h.textContent.trim())""")
        check("四个结果区各有一个 sr-only 标题", len(heads) == 4, str(heads))

        # ===== K. 场景方案：四条要搜得到、也要归进粗组 =====
        # 「分布图比较 / 森林图·生存分析 / 雷达图·多维对比 / 网络图·流程图·关系图」搜索要认，
        # 粗组也要认——漏归组 = 那条方案的推荐色板在任何下拉里都捞不出来。
        page.evaluate("() => setContent('pal')")
        page.wait_for_timeout(1200)
        scn_hits = {}
        for kw in ("箱线", "森林图", "雷达", "网络图"):
            page.fill("#curSearch", kw)
            page.wait_for_timeout(450)
            scn_hits[kw] = visible_hits(page)
        page.fill("#curSearch", "")
        page.wait_for_timeout(300)
        check("新场景方案都能被搜到（分布图 / 森林图 / 雷达图 / 网络图）",
              all(v > 0 for v in scn_hits.values()), str(scn_hits))
        grp_ok = page.evaluate(
            """() => ['分布图比较（箱线 / 小提琴 / 蜂箱）','森林图 / 生存分析（点估计 + 置信区间）',
                       '雷达图 / 平行坐标（多维对比）','网络图 / 流程图 / 关系图']
                       .every(s => !!SCENE_GROUP_OF[s])""")
        check("新场景方案都归进了某个粗组（漏归组 = 推荐色板捞不出来）", grp_ok)
        cat_ok = page.evaluate(
            """() => SCOPE_CATS.some(c => (c.scenes || []).includes('dist') && (c.scenes || []).includes('net'))""")
        check("新粗组被「用途」分类收编（tips / scenes 至少有一处挂着）", cat_ok)

        check("全程无 JS 报错", not errors, "；".join(errors[:3]))
        browser.close()

    if fails:
        print(f"\n失败 {len(fails)} 项：")
        for f in fails:
            print("  ✗ " + f)
        return 1
    print("\n全部通过：分面轴契约 / 三页对齐 / 无障碍名 / 最小目标尺寸 / 跳过链接")
    return 0


if __name__ == "__main__":
    sys.exit(main())
