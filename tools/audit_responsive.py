#!/usr/bin/env python3
"""自适应（响应式）体检：多档视口下量横向溢出、文本裁切、触控目标尺寸。

运行：python3 tools/audit_responsive.py
输出：每档视口的体检表 + 问题清单；有问题时退出码 1（CI 用它守门）。

四类检查：
  1. 横向溢出：任何元素越过视口右缘 / 左缘（fixed 元素除外）；
  2. 触控目标：可交互元素小于 WCAG 2.2 SC 2.5.8 的 24×24 CSS px；
  3. 文本裁切：设了 overflow:hidden 却把文字切掉（ellipsis 截断是设计，不算）；
  4. 窄屏预览面板：主图被面板裁掉 / 控件行落在面板之外——
     ≤1000px 的预览面板有三种形态（竖屏吸顶条 / 横屏矮视口的整列面板 /
     桌面左右分栏），前两种的共同点是「面板有固定高度、内部可滚」，
     于是主图有可能被面板的下沿切掉、控件行可能整条落在面板外。

关于豁免（EXEMPT）：目标不计入「触控目标偏小」时**必须有理由**——
WCAG 2.5.8 本身就写了两条例外：
  · Inline：位于句子中的行内链接，其尺寸被行高所限；
  · Equivalent：同一页面上有等效的替代控件（分隔条可以用 ←/→ / Home / End 调整宽度）。
把豁免写清楚，比默默放过好——后来的人能看懂为什么这儿不管。
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
URL = (ROOT / "index.html").as_uri()

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

# 常见设备档位（含横竖屏）
VIEWPORTS = [
    (320, 700, "320 最窄"),
    (360, 740, "360 常见安卓"),
    (390, 844, "390 iPhone14"),
    (414, 896, "414 大屏手机"),
    (600, 900, "600 小平板"),
    (768, 1024, "768 竖屏平板"),
    (740, 360, "740×360 窄横屏"),
    (844, 390, "844×390 手机横屏"),
    (926, 428, "926×428 大屏横屏"),
    (1024, 768, "1024 竖屏平板"),
    (1280, 800, "1280 笔记本"),
    (1440, 900, "1440 桌面"),
    (1600, 1000, "1600 桌面"),
    (1920, 1080, "1920 桌面"),
]

# 矮横屏（手机横放）：纵向空间极紧，页面头部会把它占满，
# 内容区起点必须留在视口内，否则首屏一屏内容都看不到。
# 这些档位额外检查「首屏能看到多少内容」。
SHORT_LANDSCAPE = [(740, 360), (844, 390), (926, 428)]
LAND_MIN_CONTENT = 24  # px：首屏至少要露出的内容高度

# 触控目标最小尺寸（WCAG 2.2 SC 2.5.8）
MIN_TAP = 24

# 内容类型（tab）：筛选条件组随类型切换，每一种都要查一遍
TABS = [("pal", "多色组合"), ("ramp", "色阶"), ("color", "单色")]

# 浮层：打开它的按钮选择器 → 名称。窄屏下浮层的宽度最容易顶出视口。
OVERLAYS = [
    ("#zoomA", "全屏放大预览"),
    ("#pickBtn", "图片取色"),
]

# 豁免：选择器 → 理由
EXEMPT = {
    "#splitter": "分隔条：命中区宽度被两栏之间的 12px 缝隙所限（WCAG 2.5.8 等效控件例外——"
                 "它可聚焦，←/→ 调 2%、Shift 加速、Home/End 到两端；窄屏 ≤1000px 直接不显示）",
}

PROBE = r"""
(EXEMPT) => {
  const vw = document.documentElement.clientWidth;
  const out = {vw, hScroll: 0, offenders: [], clipped: [], tiny: [], exempt: []};
  out.hScroll = Math.max(0, document.documentElement.scrollWidth - vw);
  if (out.hScroll > 0) {
    for (const el of document.querySelectorAll('body *')) {
      const r = el.getBoundingClientRect();
      if (r.width === 0 || r.height === 0) continue;
      if (r.right > vw + 1 || r.left < -1) {
        const cs = getComputedStyle(el);
        if (cs.position === 'fixed' && cs.visibility !== 'hidden') continue;
        out.offenders.push({
          sel: el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') +
               (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/).join('.') : ''),
          left: Math.round(r.left), right: Math.round(r.right),
        });
      }
    }
    out.offenders = out.offenders.slice(0, 12);
  }
  const SEL = 'button, a[href], input, select, [role="button"], [tabindex]:not([tabindex="-1"])';
  const desc = el => el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') +
    (el.className && typeof el.className === 'string' && el.className
      ? '.' + el.className.trim().split(/\s+/).join('.') : '');
  const exempt = node => Object.keys(EXEMPT).some(p => node.matches(p));
  for (const el of document.querySelectorAll(SEL)) {
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none') continue;
    if (r.bottom < 0 || r.top > innerHeight) continue; // 视口外不计入（可滚到）
    if (r.width >= 24 && r.height >= 24) continue;
    const sel = desc(el);
    if (exempt(el)) { out.exempt.push({sel, w: Math.round(r.width), h: Math.round(r.height)}); continue; }
    out.tiny.push({
      sel: sel, w: Math.round(r.width), h: Math.round(r.height),
      text: (el.textContent || el.value || '').trim().slice(0, 18),
    });
  }
  out.tiny = out.tiny.slice(0, 12);
  // 扫到的元素个数也要回传：选择器一旦失效（类名改了、模板换了），
  // 下面的循环一次都不跑，「✓ 文本没被裁切」是**扫不到东西的通过**——
  // 一个扫不到东西的检查等于没有检查（同 tools/audit_names.py 的 zero_faces）。
  const CLIP_SEL = '.chip .lab .n, .chip .lab .v, .pal .nm, .cmb .cmn, .fbtn, .restype, .fsel, .tabsbar .fbtn';
  const clipEls = document.querySelectorAll(CLIP_SEL);
  out.nClip = clipEls.length;
  for (const el of clipEls) {
    const cs = getComputedStyle(el);
    if (cs.textOverflow === 'ellipsis' || cs.overflow === 'visible') continue;
    if (el.scrollWidth > el.clientWidth + 2 && cs.overflow === 'hidden') {
      out.clipped.push({sel: desc(el), text: (el.textContent||'').trim().slice(0,20), sw: el.scrollWidth, cw: el.clientWidth});
    }
  }
  out.clipped = out.clipped.slice(0, 10);
  // ④ 筛选条件组的横向裁切：条件被推到屏幕外且无从察觉 = 功能不可达。
  //   窄屏段是换行（base.css ≤680px），任何宽度下都不该再出现横向溢出。
  out.condHidden = [];
  const fgroups = document.querySelectorAll('.fbscopes .fgroup');
  out.nGroups = fgroups.length;
  for (const g of fgroups) {
    if (!g.offsetParent) continue;
    const h = g.scrollWidth - g.clientWidth;
    if (h > 2) out.condHidden.push({sel: g.id || '(无名)', hidden: Math.round(h)});
  }
  // ⑤ 浮层溢出：打开的浮层（.zoompop / .simpop）必须整个落在视口内。
  //   浮层容器自带 padding（还要叠刘海安全区），而浮层自身若用 vw 定宽，
  //   vw 不含那圈 padding——两者相加就顶出视口，右缘被裁（320px 实测右溢出 11px）。
  out.overlay = [];
  for (const wrap of document.querySelectorAll('.zoomwrap:not([hidden]), .simwrap:not([hidden])')) {
    const pop = wrap.querySelector('.zoompop, .simpop');
    if (!pop) continue;
    const pb = pop.getBoundingClientRect();
    const over = Math.round(Math.max(pb.right - vw, -pb.left));
    if (over > 1) {
      out.overlay.push({sel: pop.className, over, right: Math.round(pb.right)});
    }
  }
  // ⑥ 窄屏预览吸顶条（≤1000px 的竖屏形态）：条里必须看得到完整的图与控件。
  //   · 主图按宽度铺满而条高只有 38vh，平板档图长到 300–520px 会被下沿切掉，
  //     所以图按高度定尺寸，必须整张落在条内。

  //   · 「图表类型 / 视觉模拟」两排控件整条落在条外（390×844 实测顶边 297 > 条底 269），
  //     不刻意去滚就够不着，所以控件行钉在条的下沿。

  //   判据：条是「吸顶条形态」时（高度固定、内部可滚）才查——横屏矮视口走
  //   左右分栏（面板是一整列），不适用这两条。
  out.strip = [];
  out.stripChecked = false;
  {
    const side = document.querySelector('.curSide');
    const caseEl = side && side.querySelector('.case');
    if (side && caseEl) {
      const stripH = side.getBoundingClientRect().height;
      const caseH = caseEl.getBoundingClientRect().height;
      // 吸顶条形态的判据：条与面板等高（高度被 --peek-h 钉死），
      // 且面板**内部可滚**（滚的是代码 / 色点，控件行钉在条底）。
      // 横屏矮视口走左右分栏：面板是一整列、高度随内容长高、内部不滚。
      const isStrip = Math.abs(stripH - caseH) < 2 &&
                      getComputedStyle(caseEl).overflowY !== 'visible';
      out.stripChecked = isStrip;
      if (isStrip) {
        const cb = caseEl.getBoundingClientRect();
        const svg = side.querySelector('.casefigs svg');
        if (svg) {
          const sb = svg.getBoundingClientRect();
          if (sb.height > cb.height + 1 || sb.bottom > cb.bottom + 1) {
            out.strip.push({
              k: '主图被面板裁掉',
              msg: '图 ' + Math.round(sb.width) + '×' + Math.round(sb.height) +
                   '，条内可视 ' + Math.round(cb.height) + 'px（超出 ' +
                   Math.round(sb.bottom - cb.bottom) + 'px）',
            });
          }
        }
        const ctrl = side.querySelector('.ctrlrow');
        // 控件行的检查只针对**钉底**的那一种形态（竖屏吸顶条：
        // 控件行 sticky 在条底，必须始终落在面板内）；横屏矮视口的面板
        // 是一整列，控件行随面板滚动，那种形态不查这一条。
        if (ctrl && getComputedStyle(ctrl).position === 'sticky') {
          const cr = ctrl.getBoundingClientRect();
          if (cr.bottom > cb.bottom + 1 || cr.top >= cb.bottom - 1) {
            out.strip.push({
              k: '控件行落在面板之外',
              msg: '控件行 ' + Math.round(cr.top) + '–' + Math.round(cr.bottom) +
                   '，条底 ' + Math.round(cb.bottom),
            });
          }
        }
      }
    }
  }
  return out;
}
"""


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        problems = []
        for w, h, label in VIEWPORTS:
            page = browser.new_page(viewport={"width": w, "height": h})
            page.goto(URL)
            page.wait_for_timeout(500)
            r = page.evaluate(PROBE, EXEMPT)
            # 窄屏（≤1000px）走「顶部吸顶条」形态，矮横屏例外（走左右分栏）。
            # 见 assets/css/pages.css 的 @media (max-width: 1000px) 与
            # @media (max-width: 1000px) and (orientation: landscape) and (max-height: 500px)。
            expect_strip = (w <= 1000) and not (h <= 500 and w > h)
            print(f"\n=== {label}  {w}x{h} ===")
            print(f"  横向溢出: {r['hScroll']}px")
            if r["hScroll"] > 0:
                for o in r["offenders"]:
                    print(f"    ! {o['sel']}  left={o['left']} right={o['right']}")
                problems.append(f"[{label}] 横向溢出 {r['hScroll']}px：{r['offenders'][:3]}")
            if r["tiny"]:
                print(f"  小于 {MIN_TAP}px 的触控目标: {len(r['tiny'])}")
                for t in r["tiny"]:
                    print(f"    - {t['sel']} {t['w']}x{t['h']} “{t['text']}”")
                problems.append(f"[{label}] 触控目标偏小：{r['tiny'][:3]}")
            if r["clipped"]:
                print(f"  文本裁切: {len(r['clipped'])}")
                for c in r["clipped"]:
                    print(f"    - {c['sel']} “{c['text']}” {c['cw']}→{c['sw']}")
                # 注意：文本裁切**也要判失败**——同一函数里相邻的 hScroll /
                # tiny / strip / condHidden / overlay 都调了 problems.append。
                # 文字被 overflow:hidden 切掉（色值截断成「#1F77B…」）无人看守。
                problems.append(f"[{label}] 文本被裁切："
                                + "；".join(f"{c['sel']} “{c['text']}”" for c in r["clipped"][:3]))
            if r.get("nClip", 0) == 0:
                # 选择器扫不到元素 = 这条判据根本没在看页面（类名改了、模板换了）
                print("  ✗ 文本裁切判据扫到 0 个元素——选择器已失效，这条检查没执行")
                problems.append(f"[{label}] 文本裁切判据扫到 0 个元素（选择器失效）——该检查未执行")
            if r["strip"]:
                print(f"  ✗ 窄屏预览面板：{len(r['strip'])} 项")
                for s in r["strip"]:
                    print(f"    - {s['k']}：{s['msg']}")
                problems.append(f"[{label}] 吸顶条：{[s['k'] for s in r['strip']]}")
            elif r.get("stripChecked"):
                print("  ✓ [窄屏预览条] 主图完整可见、控件行在面板内")
            elif expect_strip:
                # 窄屏（≤1000px 且不是矮横屏）本该是「吸顶条形态」；
                # 识别不出来（.curSide/.case 改名、overflowY 的算法变了）时
                # 既不检查也不报错——这一项是实测发生过的硬伤，必须有人守。
                problems.append(f"[{label}] 未识别到窄屏吸顶条形态——吸顶条这一项未执行")

            # ⑤ 筛选条件组在**每个内容类型**下都不能有条件被裁到屏幕外。
            #    只查默认页会漏掉「色阶」页（它的「类别」组有 11 项，最容易溢出）。
            for tab, tab_label in TABS:
                clicked = page.evaluate(
                    """(tab) => {
                      const btn = document.querySelector('#typeBtns .fbtn[data-v="' + tab + '"]');
                      if (!btn) return false;
                      btn.click();
                      return true;
                    }""", tab)
                page.wait_for_timeout(450)
                if not clicked:
                    # 按钮找不到 → 停在**上一个** tab，却拿它的度量冒充这一档，
                    # 然后照样打「✓ 筛选条件全部可见」——这类「用 A 冒充 B」必须判失败。
                    problems.append(f"[{label}/{tab_label}] 类型按钮 {tab} 不存在——该项未执行")
                    continue
                cur = page.evaluate(
                    """() => {
                      const on = document.querySelector('#typeBtns .fbtn.on');
                      return on ? on.dataset.v : null;
                    }""")
                if cur != tab:
                    problems.append(f"[{label}/{tab_label}] 没能切到该类型（当前 {cur}）——该项未执行")
                    continue
                rr = page.evaluate(PROBE, EXEMPT)
                if rr.get("nGroups", 0) == 0:
                    # 条件组一个都没扫到 → 「全部可见」是扫不到东西的通过
                    print(f"  ✗ [{tab_label}] 筛选条件组扫到 0 个——选择器失效，该项未执行")
                    problems.append(f"[{label}/{tab_label}] 筛选条件组扫到 0 个（选择器失效）——该项未执行")
                elif rr["condHidden"]:
                    print(f"  ✗ [{tab_label}] 筛选条件被裁到屏幕外：{rr['condHidden']}")
                    problems.append(f"[{label}/{tab_label}] 筛选条件被裁：{rr['condHidden']}")
                else:
                    print(f"  ✓ [{tab_label}] 筛选条件全部可见")

            # ⑥ 浮层：逐个打开，量它有没有顶出视口。
            for opener, ov_label in OVERLAYS:
                ok = True
                opened = page.evaluate(
                    """(sel) => {
                      const b = sel ? document.querySelector(sel) : null;
                      if (!b) return false;
                      b.click();
                      return true;
                    }""", opener)
                page.wait_for_timeout(450)
                if not opened:
                    # 入口按钮找不到 → 浮层**从未打开** → 后面量到的 overlay 恒为空，
                    # 却照样打「✓ 浮层完整落在视口内」——这一项必须判失败。
                    problems.append(f"[{label}/{ov_label}] 浮层入口 {opener} 不存在——该项未执行")
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(250)
                    continue
                ro = page.evaluate(PROBE, EXEMPT)
                if ro["overlay"]:
                    print(f"  ✗ [{ov_label}] 浮层顶出视口：{ro['overlay']}")
                    problems.append(f"[{label}/{ov_label}] 浮层溢出：{ro['overlay']}")
                    ok = False
                if ok:
                    print(f"  ✓ [{ov_label}] 浮层完整落在视口内")
                page.keyboard.press("Escape")
                page.wait_for_timeout(250)

            # ⑦ 矮横屏：首屏必须露得出内容。横屏的高度只有 360–430px，
            #    页面头部（页头 + 工具栏 + 标签栏 + 筛选面板 + 结果条）很容易占满，
            #    内容区起点一旦掉到视口之外，首屏就只剩一排控件。修法见 pages.css。
            if (w, h) in SHORT_LANDSCAPE:
                rl = page.evaluate("""() => {
                  const lay = document.querySelector('#appLayout').getBoundingClientRect();
                  return {top: Math.round(lay.top), vh: innerHeight};
                }""")
                visible = rl["vh"] - rl["top"]
                if visible < LAND_MIN_CONTENT:
                    print(f"  ✗ [横屏首屏] 内容区起点 {rl['top']}px，首屏只露出 {visible}px "
                          f"（要求 ≥{LAND_MIN_CONTENT}px）")
                    problems.append(f"[{label}] 横屏首屏内容仅 {visible}px（起点 {rl['top']}px）")
                else:
                    print(f"  ✓ [横屏首屏] 内容区起点 {rl['top']}px，首屏露出 {visible}px")
            page.close()
        browser.close()

    print("\n\n===== 问题清单 =====")
    if problems:
        for p in problems:
            print(" ✗", p)
        print(f"\n共 {len(problems)} 项")
        return 1
    print(f" ✓ {len(VIEWPORTS)} 档视口 × {len(TABS)} 个内容类型 × {len(OVERLAYS)} 个浮层：")
    print("   无横向溢出、无过小的触控目标、无意外裁切、无被裁掉的筛选条件、无出界的浮层")
    print("   矮横屏首屏也留得出内容")
    print("   （豁免项见脚本顶部 EXEMPT，均有 WCAG 2.5.8 的明文例外依据）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
