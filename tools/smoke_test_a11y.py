#!/usr/bin/env python3
"""可访问性与健壮性专项测试。

覆盖四条主线（每条都是一类真实缺陷的守门断言）：
1. **单选组 = radio group**：全站「只能选一个」的分段控件都是 radiogroup，
   组内 ←→ 移动并选中，Tab 只跨组；方向键不得被结果区的卡片导航抢走。
2. **ARIA 与选中态同步**：role=radiogroup / role=radio / aria-checked 与 .on 一致；
   独立开关（只看收藏 / 色盲安全 / 收藏星标）仍用 aria-pressed。
3. **URL hash 是不可信输入**：#pal=__proto__ / #src=不存在 / #cnt=乱写 都不能打空页面，
   也不能让面板与结果区对不上。
4. **色觉模拟**：Machado 2009 矩阵作用在**线性 RGB** 上，数值与权威实现一致
   （纯函数逐色核对见 tools/check_vision.py，本文件守关键取样点）。

运行：python3 tools/smoke_test_a11y.py（需 playwright + chromium）
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
URL = (ROOT / "index.html").as_uri()

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

# 断言助手与失败清单共用一份（tools/assert_util.py）：九个冒烟脚本各抄一份
# check()，十份逐字相同的抄件迟早漂（改了一处的输出格式、另外八处没跟上，
# 于是同一个仓库里九份测试报告长得不一样）。
sys.path.insert(0, str(Path(__file__).resolve().parent))
from assert_util import FAILS as fails, check  # noqa: E402


# 站点上所有「只能选一个」的分段控件
ROVING_IDS = ["typeBtns", "curTone", "curCount", "colSrc", "colHue",
              "colLight", "grCat", "grType", "fvKind", "typeToggle", "visToggle",
              "typeToggleB"]


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto(URL)
        page.wait_for_timeout(700)

        # ===== 1. 单选组的 ARIA 语义 =====
        for gid in ROVING_IDS:
            info = page.evaluate(
                """(gid) => {
                    const g = document.getElementById(gid);
                    if (!g) return null;
                    const btns = [...g.querySelectorAll('button')];
                    return {
                        role: g.getAttribute('role'),
                        name: g.getAttribute('aria-label') || g.getAttribute('aria-labelledby') || '',
                        n: btns.length,
                        radios: btns.filter(b => b.getAttribute('role') === 'radio').length,
                        checked: btns.filter(b => b.getAttribute('aria-checked') === 'true').length,
                        on: btns.filter(b => (b.getAttribute('class') || '').includes('on')).length,
                        pressed: btns.filter(b => b.hasAttribute('aria-pressed')).length,
                        tabbable: btns.filter(b => b.tabIndex === 0).length,
                    };
                }""", gid)
            check(f"#{gid} 是 radiogroup 且有可及名称",
                  info and info["role"] == "radiogroup" and bool(info["name"]), str(info))
            check(f"#{gid} 每个按钮都是 role=radio（{info['n'] if info else 0} 个）",
                  info and info["radios"] == info["n"], str(info))
            check(f"#{gid} 恰有一个选中（aria-checked 与 .on 一致）",
                  info and info["checked"] == 1 and info["on"] == 1, str(info))
            check(f"#{gid} 单选组只有一个可 Tab 位置（roving tabindex）",
                  info and info["tabbable"] == 1, str(info))
            check(f"#{gid} 不用 aria-pressed（那是独立开关的属性）",
                  info and info["pressed"] == 0, str(info))

        # 独立开关仍然是 aria-pressed
        for sid in ["favOnlyBtn", "cvdSafeBtn"]:
            has = page.evaluate(
                """(sid) => { const e = document.getElementById(sid);
                    return e ? e.hasAttribute('aria-pressed') : false; }""", sid)
            check(f"#{sid} 是独立开关，仍用 aria-pressed", has)

        # ===== 2. 方向键不得被结果区卡片导航抢走 =====
        # 筛选面板的「色调」组
        page.evaluate("""() => document.querySelector("#curTone button[data-v='soft']").focus()""")
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(250)
        st = page.evaluate("""() => ({
            focused: document.activeElement.id || document.activeElement.className,
            inGroup: !!document.activeElement.closest('#curTone'),
            on: document.querySelector('#curTone .fbtn.on').dataset.v,
        })""")
        check("筛选面板内按 → 仍在组内移动并选中（焦点不被抢到卡片）",
              st["inGroup"] and st["on"] == "vivid", str(st))

        # 预览面板的分段控件
        for sel, label in [("#typeToggle button[data-v='bar']", "图表类型"),
                           ("#visToggle button[data-v='deutan']", "视觉模拟")]:
            page.evaluate("(s) => document.querySelector(s).focus()", sel)
            page.keyboard.press("ArrowRight")
            page.wait_for_timeout(250)
            st = page.evaluate("""() => ({
                cls: document.activeElement.className,
                inSeg: !!document.activeElement.closest('.roving'),
            })""")
            check(f"预览面板「{label}」按 → 焦点留在控件组内",
                  st["inSeg"] and "pal" not in st["cls"], str(st))

        # 代码格式用原生 <select>（29 种格式 chip 排不下窄栏）。
        # 原生控件自带键盘 / 读屏 / 移动端下拉，只需确认可及名称与选项齐全。
        sel_info = page.evaluate("""() => {
            const s = document.getElementById('codeFmt');
            if (!s) return null;
            return {
                tag: s.tagName,
                name: s.getAttribute('aria-label') || s.getAttribute('aria-labelledby') || '',
                n: s.options.length,
                groups: s.querySelectorAll('optgroup').length,
                value: s.value,
                selected: s.selectedOptions.length,
            };
        }""")
        check("#codeFmt 是原生 select 且有可及名称",
              sel_info and sel_info["tag"] == "SELECT" and bool(sel_info["name"]), str(sel_info))
        check("#codeFmt 选项覆盖全部格式（≥29）",
              sel_info and sel_info["n"] >= 29, str(sel_info))
        check("#codeFmt 按用途分组（optgroup ≥ 5）",
              sel_info and sel_info["groups"] >= 5, str(sel_info))
        check("#codeFmt 恰有一个选中项",
              sel_info and sel_info["selected"] == 1, str(sel_info))
        # 下拉里的选项必须是真实格式 id（防止下拉停在不存在的值上）
        bad_opt = page.evaluate("""() => [...document.getElementById('codeFmt').options]
            .filter(o => !CODE_FMT_BY_ID[o.value]).map(o => o.value)""")
        check("#codeFmt 每个选项都对应已知格式", not bad_opt, str(bad_opt))

        # 代码抽屉的条头拆成「下拉 + 复制 + 展开钮」三件；
        # 展开钮单独成按钮后必须仍带可及名称。
        tog = page.evaluate("""() => {
            const b = document.getElementById('codeHead');
            if (!b) return null;
            const sr = b.querySelector('.sr-only');
            return {
                tag: b.tagName,
                expanded: b.getAttribute('aria-expanded'),
                controls: b.getAttribute('aria-controls'),
                text: (sr ? sr.textContent : b.textContent).trim(),
            };
        }""")
        check("#codeHead 是按钮且带 aria-expanded / aria-controls",
              tog and tog["tag"] == "BUTTON" and tog["expanded"] is not None
              and tog["controls"] == "codeBody", str(tog))
        check("#codeHead 有可及名称（sr-only 文字）",
              tog and bool(tog["text"]), str(tog))
        # 展开钮点一下收起、再点展开，开关不能被条头改版弄坏
        check("代码抽屉默认展开（aria-expanded=true）",
              page.evaluate("()=>document.getElementById('codeHead').getAttribute('aria-expanded')") == "true")
        page.click("#codeHead")
        page.wait_for_timeout(250)
        check("点展开钮能收起代码区",
              not page.evaluate("()=>document.getElementById('codeDrawer').classList.contains('open')"))
        check("收起后 aria-expanded 同步为 false",
              page.evaluate("()=>document.getElementById('codeHead').getAttribute('aria-expanded')") == "false")
        page.click("#codeHead")
        page.wait_for_timeout(250)
        check("再点展开钮能重新展开代码区",
              page.evaluate("()=>document.getElementById('codeDrawer').classList.contains('open')"))

        # 卡片之间的方向键导航仍然可用（不能被改坏）
        page.evaluate("""() => document.querySelector('#curGrid .pal').focus()""")
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(250)
        st = page.evaluate("""() => {
            const cards = [...document.querySelectorAll('#curGrid .pal')];
            return { idx: cards.indexOf(document.activeElement) };
        }""")
        check("结果区卡片间 ←→ 导航仍然可用", st["idx"] == 1, str(st))

        # ===== 2b. 结果区网格只占一个 Tab 停靠点（roving tabindex） =====
        # 每枚都留在 Tab 序里的话，键盘用户要按上千次才能越过结果区。
        # 整网格只占一个停靠点，方向键在网格内走（规模见 DESIGN.md §4.7）。
        for tab, sel, label in [("pal", "#curGrid", "多色组合卡片"),
                                ("color", "#colGroups", "单色 chip"),
                                ("ramp", "#grWrap", "色阶色标")]:
            page.evaluate("""(t) => setContent(t)""", tab)
            page.wait_for_timeout(900)
            st = page.evaluate("""(s) => ({
                stops: document.querySelectorAll(s + ' [tabindex="0"]').length,
                items: document.querySelectorAll(s + ' [tabindex]').length,
            })""", sel)
            check(f"{label}网格只占 1 个 Tab 停靠点（其余 tabindex=-1）",
                  st["stops"] == 1 and st["items"] > 1, str(st))
        # 停靠点跟着方向键走：移动后仍恰好一个
        page.evaluate("""() => setContent('color')""")
        page.wait_for_timeout(800)
        page.evaluate("""() => document.querySelector('#colGroups .chip[tabindex="0"]').focus()""")
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(250)
        st = page.evaluate("""() => ({
            stops: document.querySelectorAll('#colGroups [tabindex="0"]').length,
            focused: document.activeElement.className,
        })""")
        check("方向键移动后 Tab 停靠点跟着走（仍恰好 1 个）",
              st["stops"] == 1 and "chip" in (st["focused"] or ""), str(st))
        page.evaluate("""() => setContent('pal')""")
        page.wait_for_timeout(700)

        # ===== 2c. chip / 色标可聚焦 + 回车即明度阶预览 =====
        # chip 不可聚焦时键盘用户既不能预览也不能开复制菜单。
        page.evaluate("""() => setContent('color')""")
        page.wait_for_timeout(900)
        st = page.evaluate("""() => {
            const c = document.querySelector('#colGroups .chip');
            return { tabindex: c.getAttribute('tabindex'), role: c.getAttribute('role'),
                     label: (c.getAttribute('aria-label') || '').slice(0, 40) };
        }""")
        check("单色 chip 可聚焦且有无障碍名称（role=button + aria-label）",
              st["role"] == "button" and st["tabindex"] is not None and st["label"], str(st))
        # 回车 → 明度阶预览（与左键同义，全站统一契约）
        page.evaluate("""() => document.querySelector('#colGroups .chip[tabindex="0"]').focus()""")
        page.keyboard.press("Enter")
        page.wait_for_timeout(300)
        st = page.evaluate("""() => {
          const pv = currentPreview();
          const c = document.querySelector('#colGroups .chip[tabindex="0"]');
          return {kind: pv.kind, hex: (pv.hex || '').toUpperCase(),
                  want: c && c.dataset.hex ? c.dataset.hex.toUpperCase() : ''};
        }""")
        check("chip 上按回车 → 预览切为明度阶（ramp，正是该色）",
              st["kind"] == "ramp" and st["hex"] == st["want"], str(st))
        # 空格 = 与回车同键（role=button 的键盘契约两键都触发）
        page.keyboard.press("Space")
        page.wait_for_timeout(300)
        st = page.evaluate("""() => ({kind: currentPreview().kind})""")
        check("chip 上按空格 → 同样预览明度阶（ramp）", st["kind"] == "ramp", str(st))
        # chip 内 ☆ 收藏钮按回车：只收藏，不顺带改预览
        page.evaluate("""() => {
            const c = document.querySelector('#colGroups .chip[tabindex="0"]');
            c.querySelector('.unfav').focus();
        }""")
        before = page.evaluate("currentPreview().name")
        page.keyboard.press("Enter")
        page.wait_for_timeout(300)
        st = page.evaluate("""() => ({name: currentPreview().name,
                              pressed: document.querySelector('#colGroups .chip .unfav')?.getAttribute('aria-pressed')})""")
        check("chip 内 ☆ 钮按回车只切收藏、不顺带改预览",
              st["name"] == before, str(st) + " before=" + str(before))
        # 恢复现场：把刚才收藏的这一色取消掉，后面的 F 键用例要在「未收藏」状态下断言
        page.evaluate("""() => {
            const c = document.querySelector('#colGroups .chip[tabindex="0"]');
            const b = c && c.querySelector('.unfav');
            if (b) b.click();
        }""")
        page.wait_for_timeout(300)
        # ===== 2d. 色块上的文字对比度（WCAG 1.4.3） =====
        # 拼音是**画在色块上**的文字：对比度要按「合成后的实际颜色」算——
        # 给它加 opacity，textOn() 承诺的 ≥4.5:1 就失效了。这里逐枚量真实对比度。
        page.evaluate("""() => setContent('color')""")
        page.wait_for_timeout(900)
        # r""" —— 原始字符串：JS 正则里的 \( 在普通字符串里是无效转义序列，
        # Python 3.12 起发 SyntaxWarning，将来直接变 SyntaxError。
        st = page.evaluate(r"""() => {
            const lum = (r, g, b) => {
                const f = v => { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
                return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
            };
            const parse = s => {
                const m = String(s).match(/rgba?\(([^)]+)\)/);
                if (!m) return null;
                const p = m[1].split(',').map(Number);
                return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 };
            };
            let n = 0, bad = 0, worst = { ratio: 99, nm: '' };
            document.querySelectorAll('#colGroups .chip').forEach(c => {
                const box = c.querySelector('.box'), py = c.querySelector('.py');
                if (!box || !py) return;
                const bg = parse(getComputedStyle(box).backgroundColor);
                const fg = parse(getComputedStyle(py).color);
                if (!bg || !fg) return;
                const op = parseFloat(getComputedStyle(py).opacity);
                if (!isFinite(op)) return;
                const er = fg.r * op + bg.r * (1 - op);
                const eg = fg.g * op + bg.g * (1 - op);
                const eb = fg.b * op + bg.b * (1 - op);
                const l1 = lum(er, eg, eb), l2 = lum(bg.r, bg.g, bg.b);
                const ratio = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
                n++;
                if (ratio < 4.5) bad++;
                if (ratio < worst.ratio) worst = { ratio: Math.round(ratio * 100) / 100, nm: c.dataset.label || '' };
            });
            return { n, bad, worst };
        }""")
        # 拼音只有中国传统色那 526 枚有（CSS / xkcd 的 chip 显示的是英文名与中文别名）
        check("单色 chip 上的拼音文字对比度 ≥4.5:1（合成实际颜色后逐枚量）",
              st["n"] >= 500 and st["bad"] == 0 and st["worst"]["ratio"] >= 4.5, str(st))

        # 色阶色标同样可聚焦
        page.evaluate("""() => setContent('ramp')""")
        page.wait_for_timeout(900)
        st = page.evaluate("""() => {
            const s = document.querySelector('#grWrap .strip .s');
            return { tabindex: s.getAttribute('tabindex'), role: s.getAttribute('role') };
        }""")
        check("色阶色标可聚焦（role=button + tabindex）",
              st["role"] == "button" and st["tabindex"] is not None, str(st))
        page.evaluate("""() => setContent('pal')""")
        page.wait_for_timeout(600)

        # ===== 2e. 网格项**内部**的行动按钮也不能留在 Tab 序里 =====
        # 只数 [tabindex="0"] 不够：<button> 没写 tabindex 时默认可 Tab，
        # 那样断言照样通过而真实停靠点上千个。这里按实际可聚焦元素计数。
        for tab, sel, label in [("pal", "#curGrid", "多色组合卡片"),
                                ("color", "#colGroups", "单色 chip"),
                                ("ramp", "#grWrap", "色阶色标")]:
            page.evaluate("""(t) => setContent(t)""", tab)
            page.wait_for_timeout(900)
            st = page.evaluate("""(s) => {
                const root = document.querySelector(s);
                const focusables = [...root.querySelectorAll('*')].filter(el =>
                    el.tabIndex >= 0 && !el.disabled && el.offsetParent);
                const byCls = {};
                focusables.forEach(el => {
                    const k = (el.className || '').toString().split(' ')[0] || el.tagName;
                    byCls[k] = (byCls[k] || 0) + 1;
                });
                return {count: focusables.length, byCls};
            }""", sel)
            check(f"{label}结果区的实际可聚焦元素只有 1 个（内部按钮已退出 Tab 序）",
                  st["count"] == 1, str(st))

        # 内部按钮退出 Tab 序后，其操作必须有键盘通路（否则键盘用户反而做不了）
        page.evaluate("""() => setContent('pal')""")
        page.wait_for_timeout(700)
        page.evaluate("""() => document.querySelectorAll('#curGrid .pal')[2].focus()""")
        page.keyboard.press("f")
        page.wait_for_timeout(500)
        st = page.evaluate("""() => ({
            fav: FAVS.length,
            focusIsCard: !!(document.activeElement.closest && document.activeElement.closest('.pal')),
        })""")
        check("色板卡片按 F = 收藏（内部 ★ 按钮的键盘通路）",
              st["fav"] > 0 and st["focusIsCard"], str(st))
        page.evaluate("""() => setContent('color')""")
        page.wait_for_timeout(800)
        page.evaluate("""() => document.querySelector('#colGroups .chip').focus()""")
        page.keyboard.press("f")
        page.wait_for_timeout(500)
        st = page.evaluate("""() => FAVS.filter(x => !isPalFav(x)).length""")
        check("单色 chip 按 F = 收藏（内部 ☆ 按钮的键盘通路）", st > 0, str(st))
        page.evaluate("""() => setContent('ramp')""")
        page.wait_for_timeout(800)
        page.evaluate("""() => document.querySelector('#tab-ramp .strip .s').focus()""")
        page.keyboard.press("c")
        page.wait_for_timeout(500)
        st = page.evaluate("""() => document.querySelector('#toast').textContent""")
        check("色阶色标按 C = 复制整条色阶（「复制全部」按钮的键盘通路）",
              "cmap" in st, st[:60])

        # ===== 2f. 中文输入法组字期间不重渲（拼音串不该触发搜索） =====
        # 前面的方向键用例把「色调」选到了 vivid，这里先复位成「全部」，
        # 让本用例只测搜索本身。
        page.evaluate("""() => {
            const b = document.querySelector("#curTone button[data-v='all']");
            if (b) b.click();
        }""")
        page.evaluate("""() => setContent('pal')""")
        page.wait_for_timeout(700)
        # 「组字中不重渲」真正要验的是 curState.q 没变，下面那条断言在管；
        # 注意：不要拿 window.__renderCount 当证据（全站没有这个变量）。
        page.evaluate("""() => {
            const inp = document.getElementById('curSearch');
            inp.focus();
            inp.value = 'mosh';
            // 模拟组字中的 input：isComposing=true
            inp.dispatchEvent(new InputEvent('input', {bubbles: true, isComposing: true, data: 'mosh'}));
        }""")
        page.wait_for_timeout(600)
        after = page.evaluate("""() => ({
            q: curState.q,
            cnt: (document.getElementById('curCnt').textContent || '').trim(),
        })""")
        check("输入法组字中（isComposing）不触发搜索，状态不变",
              after["q"] == "", str(after))
        # 组字结束（compositionend）才按最终文本搜索
        page.evaluate("""() => {
            const inp = document.getElementById('curSearch');
            inp.value = '莫兰迪';
            inp.dispatchEvent(new CompositionEvent('compositionend', {bubbles: true, data: '莫兰迪'}));
        }""")
        page.wait_for_timeout(700)
        st = page.evaluate("""() => ({q: curState.q, cnt: (document.getElementById('curCnt').textContent||'').trim()})""")
        n_hit = int(st["cnt"].split()[0]) if st["cnt"] and st["cnt"].split()[0].isdigit() else 0
        check("组字结束后按最终文本搜索并命中（莫兰迪 2 组）",
              st["q"] == "莫兰迪" and n_hit == 2, str(st))
        page.evaluate("""() => {
            const inp = document.getElementById('curSearch');
            inp.value = '';
            inp.dispatchEvent(new InputEvent('input', {bubbles: true}));
        }""")
        page.wait_for_timeout(500)

        # ===== 3. hash 是不可信输入 =====
        for h, label in [("#pal=__proto__", "pal=__proto__"),
                         ("#pal=constructor", "pal=constructor"),
                         ("#src=__nope__&cnt=99", "非法来源 / 色数"),
                         ("#tab=color&ch=notahue", "非法色系"),
                         ("#tab=ramp&gc=__proto__", "gc=__proto__（类别）"),
                         ("#tab=ramp&gc=constructor", "gc=constructor（类别）")]:
            p2 = browser.new_page(viewport={"width": 1440, "height": 900})
            errs = []
            p2.on("pageerror", lambda e: errs.append(str(e)))
            p2.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p2.goto(URL + h)
            p2.wait_for_timeout(900)
            # 三种内容类型各自的条目：色板 .pal / 单色 .chip / 色阶 .cmb
            # （少数一种，#tab=ramp 的用例就恒为 0 条——那是断言写漏了）
            cards = p2.evaluate(
                """document.querySelectorAll('#curGrid .pal, #tab-color .chip, #tab-ramp .cmb').length""")
            check(f" hostile hash {label} 不打空页面也不报错",
                  not errs and cards > 0, f"errs={errs[:2]} cards={cards}")
            p2.close()

        # 非法条件回落成「全部」，面板与结果区一致
        p3 = browser.new_page(viewport={"width": 1440, "height": 900})
        p3.goto(URL + "#src=__nope__")
        p3.wait_for_timeout(900)
        st = p3.evaluate("""() => ({
            src: curState.source,
            // 注意：来源 / 场景两个下拉合并成「用途」一根轴，控件 id 是 #curScope。
            // 查不在 DOM 里的 #curSource 会得到 null —— 整个脚本在这一行崩掉
            // （不是失败，是抛异常），后面所有检查都跑不到。
            sel: document.querySelector('#curScope').value,
            cards: document.querySelectorAll('#curGrid .pal').length,
        })""")
        check("非法来源值回落为「全部」（下拉有值、结果不为空）",
              st["src"] == "all" and st["sel"] == "all" and st["cards"] > 0, str(st))
        p3.close()

        # ===== 4. 色觉模拟：矩阵必须作用在线性 RGB 上 =====
        # 参考值来自 colour-science（Machado 2009, severity 1.0），
        # 逐色核对见 tools/check_vision.py
        st = page.evaluate("""() => ({
            redProtan: applyVision('#FF0000', 'protan'),
            redDeutan: applyVision('#FF0000', 'deutan'),
            whiteProtan: applyVision('#FFFFFF', 'protan'),
            blackDeutan: applyVision('#000000', 'deutan'),
        })""")
        check("纯红在红色盲下模拟为 #6D5F00（线性 RGB；gamma 空间会算成 #271D00）",
              st["redProtan"].lower() == "#6d5f00", str(st))
        check("纯红在绿色盲下模拟为 #A39000（线性 RGB；gamma 空间会算成 #5E4700）",
              st["redDeutan"].lower() == "#a39000", str(st))
        check("白/黑在色觉模拟下不变", st["whiteProtan"].lower() == "#ffffff"
              and st["blackDeutan"].lower() == "#000000", str(st))

        # 带名称的色值（fun / 护眼色：[名称, HEX]）：审计不能被 NaN 骗过
        st = page.evaluate("""() => {
            const a = cvdAudit([['甲', '#D43F3A'], ['乙', '#EEA236']]);
            const b = cvdAudit(['#D43F3A', '#EEA236']);
            return { a, b };
        }""")
        check("带名色值的色盲审计给出有限数值（不是 NaN 放行）",
              st["a"]["min"] is not None and st["a"]["min"] == st["b"]["min"], str(st))

        # ===== 4b. 站自身的状态色也要过色觉安全 =====
        # 本站承诺「红/绿/蓝色盲下两两 ΔE2000 ≥ 5」，这把尺子也量自己：--success 与
        # --danger 在绿色盲下必须分得开。注意：查**渲染出来的**颜色，不是 token 字面量。
        cvd_state = page.evaluate("""() => {
          const cs = getComputedStyle(document.documentElement);
          const get = n => cs.getPropertyValue(n).trim();
          const pairs = [['success','danger'],['success','warning'],['danger','warning'],
                         ['accent','success']];
          const out = {};
          for (const [a,b] of pairs) {
            let worst = 999;
            for (const m of ['protan','deutan','tritan']) {
              const d = deltaE2000(hexToLab(applyVision(get('--'+a), m)),
                                  hexToLab(applyVision(get('--'+b), m)));
              if (d < worst) worst = d;
            }
            out[a+'-'+b] = Math.round(worst * 100) / 100;
          }
          out.colors = { success: get('--success'), danger: get('--danger') };
          return out;
        }""")
        cvd_bad = [k for k, v in cvd_state.items()
                   if k != 'colors' and isinstance(v, (int, float)) and v < 5]
        check("站自身的状态色两两在红/绿/蓝色盲下 ΔE2000 ≥ 5"
              "（本站对外承诺的同一条尺子，先得量自己）",
              not cvd_bad, "、".join("%s=%.2f" % (k, cvd_state[k]) for k in cvd_bad))
        check("站自身的 success 与 danger 确实是两枚不同的色"
              "（守「ΔE 那一列不是常数假绿」）",
              cvd_state["colors"]["success"] != cvd_state["colors"]["danger"],
              str(cvd_state["colors"]))

        # ===== 5. 收藏视图经 URL 直接进入后，面板改动要能重画列表 =====
        p4 = browser.new_page(viewport={"width": 1440, "height": 900})
        p4.goto(URL + "#fav=1")
        p4.wait_for_timeout(800)
        p4.evaluate("""() => {
            localStorage.setItem('pal.favs', JSON.stringify(['经典科研四色', {name:'月白', hex:'#F0F5FA'}]));
        }""")
        p4.reload()
        p4.wait_for_timeout(900)
        before = p4.evaluate("""() => ({
            pals: document.querySelectorAll('#fvBody .pal').length,
            chips: document.querySelectorAll('#fvBody .chip').length,
        })""")
        p4.evaluate("""() => document.querySelector('#fvKind button[data-v="color"]').click()""")
        p4.wait_for_timeout(600)
        after = p4.evaluate("""() => ({
            pals: document.querySelectorAll('#fvBody .pal').length,
            chips: document.querySelectorAll('#fvBody .chip').length,
        })""")
        check("#fav=1 直接进入后，收藏类型筛选会重画列表",
              after["pals"] == 0 and after["chips"] == 1 and before["pals"] == 1,
              f"{before} → {after}")
        p4.close()

        # ===== 5b. 收藏视图的焦点守护：重绘与「取消收藏」都不许把焦点丢给 body =====
        # ① 色阶块 .cmb 没有 tabindex，**不可聚焦**：focus 它是空操作，焦点掉回 body，
        #    rovingStop() 也不能把停靠点放到它身上。② 取消收藏后按身份查不到，焦点掉回 body。
        p5 = browser.new_page(viewport={"width": 1440, "height": 900})
        p5.goto(URL + "#fav=1")
        p5.wait_for_timeout(800)
        p5.evaluate("""() => {
            localStorage.setItem('pal.favs', JSON.stringify([{cmap:'viridis'}, {cmap:'magma'}]));
        }""")
        p5.reload()
        p5.wait_for_timeout(900)
        st = p5.evaluate("""() => {
            const seg = document.querySelector('#fvRamps .strip .s');
            if (!seg) return {none: true};
            seg.focus();
            renderFavs();
            const stop = document.querySelector('#fvRamps [data-roving-stop]');
            return {focus: document.activeElement.className,
                    stop: stop ? stop.className : 'none'};
        }""")
        check("收藏视图重绘后焦点仍落在色标上（不是 body，也不是不可聚焦的 .cmb）",
              not st.get("none") and "s" in st["focus"].split() and "cmb" not in st["focus"], str(st))
        check("收藏视图的 Tab 停靠点落在色标上（不是不可聚焦的 .cmb 容器）",
              not st.get("none") and "cmb" not in st["stop"] and "s" in st["stop"].split(), str(st))
        st = p5.evaluate("""() => {
            const segs = document.querySelectorAll('#fvRamps .strip .s');
            if (!segs.length) return {none: true};
            segs[segs.length - 1].focus();
            toggleRampFav('magma');
            renderFavs();
            return {focus: document.activeElement.tagName + '.' + document.activeElement.className,
                    onBody: document.activeElement === document.body};
        }""")
        check("收藏视图取消收藏后焦点不落回 body（键盘路径不断）",
              not st.get("none") and not st["onBody"], str(st))
        p5.close()

        # ===== 6. 浮层叠加：关掉上层浮层，焦点不得掉到还开着的浮层背后 =====
        page.evaluate("""() => {
            document.querySelector('#pickBtn').click();
        }""")
        page.wait_for_timeout(400)
        page.evaluate("""() => {
            // 在取色浮层里模拟打开近似色浮层
            openSimilar('#1F77B4', '测试');
        }""")
        page.wait_for_timeout(400)
        page.evaluate("""() => closeSimilar()""")
        page.wait_for_timeout(300)
        st = page.evaluate("""() => ({
            inPick: !!document.activeElement.closest('#pickWrap'),
            pickOpen: !document.querySelector('#pickWrap').hidden,
        })""")
        check("叠加浮层：关掉上层后焦点留在仍开着的下层浮层里",
              st["pickOpen"] and st["inPick"], str(st))
        page.evaluate("""() => closePick()""")
        page.wait_for_timeout(300)

        # ===== 6b. 叠加浮层的**层叠顺序**必须按打开次序 =====
        # z-index 写死在 CSS 里时（三个 .simwrap 都是 80），「取色浮层里再开近似色」
        # 两者同为 80，靠 DOM 顺序决定谁压谁：遮罩会盖住弹窗，Esc 也跟着关错层。
        page.evaluate("""() => document.querySelector('#pickBtn').click()""")
        page.wait_for_timeout(400)
        page.evaluate("""() => openSimilar('#1F77B4', '测试')""")
        page.wait_for_timeout(400)
        stack = page.evaluate("""() => {
            const sim = document.getElementById('simWrap');
            const r = sim.querySelector('.simpop').getBoundingClientRect();
            const el = document.elementFromPoint(r.left + r.width / 2, r.top + 30);
            return {
                visible: !sim.hidden,
                onTop: !!(el && el.closest('#simWrap')),
                zSim: sim.style.zIndex,
                zPick: document.getElementById('pickWrap').style.zIndex,
            };
        }""")
        check("叠加浮层：后开的近似色浮层压在上面（不再被取色浮层的遮罩盖住）",
              stack["visible"] and stack["onTop"], str(stack))
        page.keyboard.press("Escape")
        page.wait_for_timeout(400)
        esc_st = page.evaluate("""() => ({
            simOpen: !document.getElementById('simWrap').hidden,
            pickOpen: !document.getElementById('pickWrap').hidden,
            focusInPick: !!document.activeElement.closest('#pickWrap'),
        })""")
        check("Esc 关掉的是最上面那一层（近似色关掉，取色浮层还在且焦点在它里面）",
              (not esc_st["simOpen"]) and esc_st["pickOpen"] and esc_st["focusInPick"], str(esc_st))
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)

        # ===== 6c. 同一浮层**重复打开**不得在焦点栈里留下孤儿 =====
        # 近似色浮层里右键「查近似色」会再次 openSimilar(#simWrap)，而它还开着：
        # 再 push 一次，关闭时 pop 掉的就是浮层内部的触发元素，焦点掉到 <body>。
        page.goto(URL)
        page.wait_for_timeout(800)
        # 用真实鼠标点击打开（程序化 .click() 不会让按钮获得焦点，
        # 触发元素会退化成 lastPointerTarget，测不出焦点归还）
        page.hover("#tab-pal .pal")
        page.click("#tab-pal .pal .sim", force=True)
        page.wait_for_timeout(400)
        page.click("#simBody .simitem", button="right")
        page.wait_for_timeout(400)
        page.click('#ctxMenu button:has-text("查近似色")')
        page.wait_for_timeout(400)
        mid = page.evaluate("""() => ({
            stack: overlayStack.length,
            order: overlayOrder.length,
        })""")
        check("重复打开同一浮层：栈里不出现重复项",
              mid["stack"] == 1 and mid["order"] == 1, str(mid))
        page.click("#simClose")
        page.wait_for_timeout(400)
        end = page.evaluate("""() => ({
            stack: overlayStack.length,
            order: overlayOrder.length,
            active: document.activeElement.className || document.activeElement.tagName,
        })""")
        check("重复打开同一浮层后关闭：焦点还给最初的触发元素、栈清空",
              end["stack"] == 0 and end["order"] == 0 and "sim" in end["active"], str(end))

        # ===== 6d. / 快捷键不许在「正在输入」时抢焦点 =====
        # INPUT / TEXTAREA / SELECT 三类都要挡：下拉框里按 / 会把焦点甩到搜索框；
        # 浮层打开时更糟——焦点被甩到**模态框背后**的搜索框，等于破了模态。
        page.goto(URL)
        page.wait_for_timeout(800)
        # 来源 / 场景两个下拉合并成「用途」一根轴，下拉 id 是 #curScope
        # （本段考的是「SELECT 里按 / 不抢焦点」，与它是哪根轴无关，
        #   但 id 得跟上——否则 Playwright 一直等不到元素）。
        page.focus("#curScope")
        page.keyboard.press("/")
        page.wait_for_timeout(200)
        st_slash = page.evaluate("""() => ({
            active: document.activeElement.id,
            isSelect: document.activeElement.tagName,
        })""")
        check("/ 快捷键在下拉框里不抢焦点（焦点留在下拉框）",
              st_slash["active"] == "curScope", str(st_slash))

        # 浮层打开时按 / 不许把焦点甩到浮层背后
        page.evaluate("""() => openPick()""")
        page.wait_for_timeout(400)
        page.keyboard.press("/")
        page.wait_for_timeout(200)
        st_slash2 = page.evaluate("""() => ({
            inOverlay: !!document.activeElement.closest('#pickWrap'),
            active: document.activeElement.id || document.activeElement.tagName,
        })""")
        check("/ 快捷键在浮层打开时不越过模态边界（焦点留在浮层内）",
              st_slash2["inOverlay"], str(st_slash2))
        page.evaluate("""() => closePick()""")
        page.wait_for_timeout(300)
        # 正常场景：/ 仍然聚焦搜索框（焦点不在任何表单控件上时）
        page.evaluate("() => document.getElementById('resTypeBtn').focus()")
        page.wait_for_timeout(150)
        page.keyboard.press("/")
        page.wait_for_timeout(200)
        check("/ 快捷键在普通场景仍然聚焦搜索框",
              page.evaluate("document.activeElement.id") == "curSearch",
              page.evaluate("document.activeElement.id"))

        # ===== 6e. 计数徽标的可及名不能与按钮名粘成一串 =====
        # 「CSS / X11」+「148」在文本层相连会念成「CSS / X11148」（看着还像个色值）；
        # setBtnCount 写显式 aria-label「名称，N 单位」，名字与数字之间必须断开。
        page.goto(URL)
        page.wait_for_timeout(900)
        for tab in ("pal", "ramp", "color"):
            page.evaluate("(t) => setContent(t)", tab)
            page.wait_for_timeout(700)
            glued = page.evaluate("""() => {
              const bad = [];
              let compared = 0;
              // 所有带 .fc 数量徽标的按钮（类型标签栏 + 各分面轴）
              for (const b of document.querySelectorAll('.fbtn')) {
                const fc = b.querySelector('.fc');
                /* 有些 .fbtn 本来就没有计数徽标（图片取色 / 只看收藏 /
                   收藏视图那一组要等收藏引擎建起来才写徽标），「没有徽标」不能一律算不符。
                   但「一个都不带徽标」必须能被发现：记下真的比过了几个，比得太少就是没比。 */
                if (!fc) continue;
                if (fc.hidden) continue;
                compared++;
                const al = b.getAttribute('aria-label') || '';
                // 名字与数字必须被分隔开：徽标数字前应有一个非数字的分隔符
                /* 允许的单位 = 站内实际在用的那几个：个 / 种 / 组 / 条 / 种颜色 / 项。
                   「项」给收藏类型轴的「全部」——色板、单色、色阶混算，别的单位说不通。
                   （该档徽标写在收藏面板里，面板三个内容类型下都存在，三页各撞一次。） */
                const m = al.match(/(\\d+)\\s*(个|种|组|条|种颜色|项)?$/);
                if (!m) { bad.push(al || '(空)'); continue; }
                // 数字之前不能紧跟另一个数字或字母（那就是粘住了）
                const head = al.slice(0, al.length - m[0].length);
                if (/[0-9A-Za-z]$/.test(head)) bad.push(al);
              }
              return {bad: bad, compared: compared};
            }""")
            check(f"{tab} 页：带数量徽标的按钮，可及名里名称与数字是断开的（无「X11148」式连写）",
                  not glued["bad"], "；".join(glued["bad"][:4]))
            # 语料下限：徽标整体消失时 bad 恒为空——上面那条就成了空话。
            # 每个内容类型都有一堆带徽标的按钮，真比过 8 个以上才算「确实比过了」。
            check(f"{tab} 页：确实比过了足够多的带徽标按钮（徽标没整体消失）",
                  glued["compared"] >= 8, "只比过 %d 个" % glued["compared"])

        # 单色页三个来源的新名，且旧名仍搜得到（别名不能让人搜不到东西）
        page.evaluate("() => setContent('color')")
        page.wait_for_timeout(700)
        src_names = page.evaluate("""() => [...document.querySelectorAll('#colSrc .fbtn')]
            .map(b => (b.textContent || '').replace(/\\d+/g, '').trim())""")
        check("单色页来源轴显示名：全部 / 中国传统色 / CSS 命名色 / xkcd 命名色",
              src_names == ["全部", "中国传统色", "CSS 命名色", "xkcd 命名色"], str(src_names))

        hits = page.evaluate("""() => {
          const out = {};
          for (const q of ['X11', 'CSS / X11', 'CSS4', 'xkcd']) {
            curState.q = q; renderCurrentType();
            out[q] = document.querySelectorAll('#colGroups .chip').length;
          }
          curState.q = ''; renderCurrentType();
          return out;
        }""")
        check("来源旧名仍搜得到（搜「X11」「CSS / X11」「CSS4」都命中那 148 个 CSS 命名色）",
              hits.get("X11", 0) > 0 and hits.get("CSS / X11", 0) > 0
              and hits.get("CSS4", 0) > 0 and hits.get("xkcd", 0) > 0, str(hits))

        check("全程无 JS 报错", not errors, "; ".join(errors[:3]))
        browser.close()

    print()
    if fails:
        print(f"失败 {len(fails)} 项：" + "；".join(fails))
        sys.exit(1)
    print("全部通过")


if __name__ == "__main__":
    main()
