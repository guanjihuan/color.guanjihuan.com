#!/usr/bin/env python3
"""「左键预览 / 右键复制菜单 / 浮层焦点管理」交互与可访问性冒烟测试。

与其它测试分开跑，避免互相覆盖：
  python3 tools/smoke_test.py            # 全量主线（色板库 / 筛选 / 预览 / 收藏 …）
  python3 tools/smoke_test_filter.py     # 分类与筛选体系
  python3 tools/smoke_test_interact.py   # 本文件：右键菜单 / 浮层焦点 / 左键语义

覆盖：
  1. 右键菜单（普通单色固定四项 / HEX、RGB 写入剪贴板 / 复制后自动关闭）
  2. 普通单色左键 = 预览该色的明度阶；复制只在右键 / 长按菜单
  3. 菜单无「当前格式」项，筛选面板无格式开关
  4. 传统色左键 → 明度阶；渐变页色标左键 → 应用该色，Shift+点色标 → 整条 cmap
  5. 浮层焦点：打开后焦点进入浮层、Tab 环绕不逃逸、关闭后归还触发元素
  6. 全程无 JS 报错
  7. 色阶卡的右键菜单（色标 = 单色那组 + 整条那组；卡片空白处 = 整条那组），
     且菜单里的预览 / 复制 / 收藏三项动作真的生效

运行：python3 tools/smoke_test_interact.py（需 playwright + chromium）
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


def right_click(page, selector, index=0):
    """右键点某个色块。

    注意：页面开了 scroll-behavior: smooth，Playwright 不等动画结束就按坐标点，
    元素在视口外时会点空。先瞬时滚动到视口中间再点。"""
    page.evaluate(
        """([sel, i]) => { const el = document.querySelectorAll(sel)[i];
             if (el) el.scrollIntoView({block: 'center', behavior: 'instant'}); }""",
        [selector, index],
    )
    page.wait_for_timeout(150)
    page.locator(selector).nth(index).click(button="right")


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1000})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.add_init_script("window.__printed = 0; window.print = function(){ window.__printed++; };")
        page.add_init_script("""window.__copied = [];
          try {
            Object.defineProperty(navigator, 'clipboard', {configurable: true, value: {
              writeText: function(t) { window.__copied.push(t); return Promise.resolve(); },
              readText: function() { return Promise.resolve(window.__copied[window.__copied.length - 1] || ''); }
            }});
          } catch (e) {}""")
        page.goto(URL)
        page.wait_for_timeout(700)

        # ===== 1. 右键复制菜单 =====
        right_click(page, "#curGrid .pal .sw .c")
        page.wait_for_timeout(250)
        menu_open = page.evaluate("!document.getElementById('ctxMenu').hidden")
        items = page.evaluate("[...document.querySelectorAll('#ctxMenu button')].map(b => b.textContent.trim())")
        check("右键色块弹出复制菜单", menu_open)
        check("单色组固定四项（HEX/RGB/名称/查近似色）",
              all(any(t.startswith(x) for t in items)
                  for x in ["复制 HEX", "复制 RGB", "复制 名称", "查近似色"]), str(items))
        check("色块右键另给出它所属那一组的动作（预览整组 / 复制整组 HEX·RGB / 收藏该配色）",
              any(t.startswith("预览整组") for t in items)
              and any(t.startswith("复制整组 HEX") for t in items)
              and any(t.startswith("复制整组 RGB") for t in items)
              and any(t.startswith("收藏该配色") for t in items), str(items))

        # 复制 HEX → 剪贴板探针
        page.evaluate("[...document.querySelectorAll('#ctxMenu button')].find(b => b.textContent.includes('复制 HEX')).click()")
        page.wait_for_timeout(250)
        copied = page.evaluate("navigator.clipboard.readText()")
        check("菜单复制 HEX 写入剪贴板", bool(copied) and copied.startswith("#"), str(copied))
        check("复制后菜单自动关闭", page.evaluate("document.getElementById('ctxMenu').hidden"))

        # 复制 RGB / 名称 两项也在
        right_click(page, "#curGrid .pal .sw .c")
        page.wait_for_timeout(200)
        page.evaluate("[...document.querySelectorAll('#ctxMenu button')].find(b => b.textContent.includes('复制 RGB')).click()")
        page.wait_for_timeout(200)
        rgb = page.evaluate("navigator.clipboard.readText()")
        check("菜单复制 RGB 写入剪贴板", rgb.startswith("rgb("), str(rgb))

        # 左键单色 = 预览明度阶（复制只在右键），且不碰剪贴板
        page.evaluate("window.__copied.length = 0")
        swhex = page.evaluate("document.querySelector('#curGrid .pal .sw .c').dataset.hex.toUpperCase()")
        page.evaluate("document.querySelector('#curGrid .pal .sw .c').click()")
        page.wait_for_timeout(200)
        pv = page.evaluate("() => ({kind: currentPreview().kind, hex: (currentPreview().hex || '').toUpperCase()})")
        check("左键单色 → 预览该色的明度阶（ramp）且左键不写剪贴板",
              pv["kind"] == "ramp" and pv["hex"] == swhex and not page.evaluate("window.__copied.length"),
              str(pv) + " copied=" + str(page.evaluate("window.__copied")))

        # 明度阶预览的标题认的是「这一颗色」，不是「它出自哪张色板」。
        # 两条路径必须认出同一个身份（色名或 HEX），出处只作补充说明。
        titles = page.evaluate("""(hex) => {
          const sw = document.querySelector('#curGrid .pal .sw .c[data-hex]');
          sw.click();
          const t1 = document.querySelector('#demoName').textContent.trim();
          const r = sw.getBoundingClientRect();
          sw.dispatchEvent(new MouseEvent('contextmenu', {bubbles: true,
                                                           clientX: r.left + 5, clientY: r.top + 5}));
          const btn = [...document.querySelectorAll('#ctxMenu button')]
            .find(b => b.textContent.includes('预览该色明度阶'));
          if (btn) btn.click();
          const t2 = document.querySelector('#demoName').textContent.trim();
          ctxClose();
          return {left: t1, right: t2, hex: hex};
        }""", swhex)
        # 身份 = 标题里那段颜色标识（色名或 HEX）；出处是括号里的补充，不算身份
        ident = lambda t: t.split(" · ")[0].replace("（来自", "").replace("）", "").strip()
        check("明度阶预览的标题认的是「这一颗色」（两条路径同一身份）",
              ident(titles["left"]) == ident(titles["right"]) == swhex
              or ident(titles["left"]) == ident(titles["right"]),
              str(titles))
        check("明度阶预览的标题不再是色板名（它显示的是单色的明度阶）",
              "经典科研四色 · 明度阶" != titles["left"] or "（来自" in titles["left"],
              str(titles))

        # 色板卡按 P → 焦点进入预览色点行，再按 Shift+F10 拿到「这一色 + 整组」菜单。
        # 色板卡是 role=button，其后代对 AT 呈 presentational，故色块本身不做成
        # 可聚焦按钮，改走独立的 role=button 预览色点。
        page.evaluate("activateTab('pal')")
        page.wait_for_timeout(400)
        page.evaluate("""() => document.querySelector('#curGrid .pal').focus()""")
        page.keyboard.press("p")
        page.wait_for_timeout(300)
        dot_focused = page.evaluate("""() => ({
          inDots: !!(document.activeElement && document.activeElement.closest('#demoDots')),
          hex: document.activeElement ? document.activeElement.dataset.hex : null,
        })""")
        check("色板卡按 P 把焦点送进预览色点行",
              dot_focused["inDots"] and bool(dot_focused["hex"]), str(dot_focused))
        page.keyboard.press("Shift+F10")
        page.wait_for_timeout(300)
        pmenu = page.evaluate("""() => {
          const m = document.querySelector('#ctxMenu');
          return {open: m && !m.hidden,
                  items: m ? [...m.querySelectorAll('button')].map(b => b.textContent) : []};
        }""")
        # 预览色点在预览面板里（不在卡片上），菜单给的是「这一色」那一组；
        # 整组复制由面板抬头的「复制 HEX / 复制 RGB」与卡片菜单承担。
        check("预览色点上 Shift+F10 打开这一色的复制菜单",
              pmenu["open"] and any("复制 HEX" in t for t in pmenu["items"])
              and any("查近似色" in t for t in pmenu["items"]), str(pmenu)[:240])
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)

        # 传统色页同样有菜单
        page.evaluate("activateTab('color')")
        page.wait_for_timeout(400)
        right_click(page, "#tab-color .box")
        page.wait_for_timeout(250)
        check("传统色块也有右键菜单", page.evaluate("!document.getElementById('ctxMenu').hidden"))
        page.evaluate("ctxClose()")
        page.wait_for_timeout(100)

        # 菜单里没有「当前格式」项。
        page.evaluate("activateTab('pal')")
        page.wait_for_timeout(300)
        page.evaluate("ctxClose()")
        page.wait_for_timeout(100)
        right_click(page, "#tab-pal .pal .sw .c")
        page.wait_for_timeout(250)
        # 组内成员的菜单首项是「预览该色明度阶」，「复制 HEX」不保证是第一项：
        # 只查它在菜单里，且没有「当前格式」。
        menu_items = page.evaluate("[...document.querySelectorAll('#ctxMenu button')].map(b => b.textContent.trim())")
        check("「当前格式」项已随全局开关删除（菜单里有「复制 HEX」）",
              not any("当前格式" in t for t in menu_items)
              and any(t.startswith("复制 HEX") for t in menu_items),
              "menu_open=" + str(page.evaluate("!document.getElementById('ctxMenu').hidden")) + " items=" + str(menu_items))
        check("筛选面板里已无「复制格式」开关",
              page.evaluate("!document.getElementById('fmtToggle')")
              and page.evaluate("!document.querySelector('#filterBar [data-f]')"))
        page.evaluate("ctxClose()")
        page.wait_for_timeout(150)

        # ===== 1b. 各色块入口的菜单一致 =====
        # 单色那组都是四项，且复制到的就是该色块自身。
        # 入口：色板色块 / 单色 chip / 预览色点 / 近似色浮层 / 收藏单色 chip
        entries = page.evaluate("""() => {
          const out = {};
          const grab = (sel) => {
            const el = document.querySelector(sel);
            if (!el) return {none: true};
            const r = el.getBoundingClientRect();
            el.dispatchEvent(new MouseEvent('contextmenu', {bubbles: true, clientX: r.left + 6, clientY: r.top + 6}));
            const m = document.querySelector('#ctxMenu');
            const res = {open: !m.hidden, n: m.querySelectorAll('button').length,
                         items: [...m.querySelectorAll('button')].map(b => b.textContent.trim()),
                         hex: el.dataset.hex || null};
            ctxClose();
            return res;
          };
          out.palSwatch = grab('#tab-pal .pal .sw .c');
          return out;
        }""")
        check("色板色块右键 → 组内成员的两档（单色那组 + 整组那组，十项）",
              entries["palSwatch"].get("open") and entries["palSwatch"].get("n") == 10,
              str(entries["palSwatch"].get("items")))
        # 逐入口核对：复制 HEX / RGB 写入的值必须等于该色块自己的色值
        for label, prep, sel in [
            ("色板色块", "activateTab('pal')", "#tab-pal .pal .sw .c"),
            ("预览色点", "previewRamp('#2E59A7', '测试蓝')", "#demoDots i[data-hex]"),
            ("近似色条目", "openSimilar('#2E59A7')", "#simBody .simitem[data-hex]"),
        ]:
            got = page.evaluate("""(args) => {
              const [prep, sel] = args;
              eval(prep);
              const el = document.querySelector(sel);
              if (!el) return {none: true};
              const hex = el.dataset.hex;
              const r = el.getBoundingClientRect();
              const rgb = 'rgb(' + parseInt(hex.slice(1,3),16) + ', ' + parseInt(hex.slice(3,5),16) + ', ' + parseInt(hex.slice(5,7),16) + ')';
              const fire = (label) => {
                el.dispatchEvent(new MouseEvent('contextmenu', {bubbles: true, clientX: r.left + 6, clientY: r.top + 6}));
                [...document.querySelectorAll('#ctxMenu button')].find(b => b.textContent.includes(label)).click();
              };
              window.__copied.length = 0;
              fire('复制 HEX');
              const hexOut = window.__copied[window.__copied.length - 1];
              window.__copied.length = 0;
              fire('复制 RGB');
              const rgbOut = window.__copied[window.__copied.length - 1];
              return {hex, rgb, hexOut, rgbOut, n: document.querySelectorAll('#ctxMenu button').length};
            }""", [prep, sel])
            # 注意：找不到元素时判失败，不静默跳过——否则选择器失效（比如容器改 id）
            # 会让这套测试少测两个入口，而报告上看不出任何异常。
            check(f"{label}：页面上存在可复制的色块（选择器未失效）",
                  not got.get("none"), str(got))
            if got.get("none"):
                continue
            check(f"{label}：复制 HEX 写入的是该色块自身的 HEX",
                  got["hexOut"] == got["hex"].upper(), str(got))
            check(f"{label}：复制 RGB 写入的是该色块自身的 RGB",
                  got["rgbOut"] == got["rgb"], str(got))
        page.evaluate("closeSimilar()")
        page.wait_for_timeout(150)

        # ===== 1c. 右键菜单的三种形态：单色组 / 整组组 / 记录组 =====
        # 全站统一：每一层都给出该层的动作，缺一层就是漏。
        page.evaluate("activateTab('pal')")
        page.wait_for_timeout(500)
        uni = page.evaluate("""(() => {
          const out = {};
          const grab = (el) => {
            if (!el) return null;
            const r = el.getBoundingClientRect();
            el.dispatchEvent(new MouseEvent('contextmenu', {bubbles: true, cancelable: true, clientX: r.left + 6, clientY: r.top + 6}));
            const m = document.querySelector('#ctxMenu');
            const res = [...m.querySelectorAll('button')].map(b => b.textContent.trim());
            ctxClose();
            return res;
          };
          const card = document.querySelector('#curGrid .pal');
          out.palCard = grab(card.querySelector('.head .nm'));   // 色板卡空白处
          out.chip = grab(document.querySelector('#tab-color .chip'));  // 单色 chip
          return out;
        })()""")
        check("色板卡空白处右键 → 只有整组那组（预览整组 / 复制整组 HEX·RGB / 查这组色的近似色 / 收藏该配色）",
              uni["palCard"] is not None and len(uni["palCard"]) == 5
              and all(any(t.startswith(x) for t in uni["palCard"])
                      for x in ["预览整组", "复制整组 HEX", "复制整组 RGB", "查这组色的近似色", "收藏该配色"]),
              str(uni["palCard"]))
        check("色板卡空白处右键 → 不掺单色那一组",
              uni["palCard"] is not None and not any(t.startswith("复制 HEX") for t in uni["palCard"]),
              str(uni["palCard"]))
        check("单色 chip 右键 → 单色那组 + 「预览该色明度阶」+「收藏该色」",
              uni["chip"] is not None
              and all(any(t.startswith(x) for t in uni["chip"])
                      for x in ["预览该色明度阶", "复制 HEX", "复制 RGB", "复制 名称", "查近似色", "收藏该色"]),
              str(uni["chip"]))
        check("单色 chip 右键 → 首项是「预览该色明度阶」（与色板色块 / 色阶色标同构）",
              uni["chip"] is not None and uni["chip"][0].startswith("预览该色明度阶"),
              str(uni["chip"][:1]))

        # 菜单里的动作要真的生效：收藏该色（chip ★ 同步）、预览整组
        act2 = page.evaluate("""(async () => {
          const wait = () => new Promise(r => setTimeout(r, 200));
          const m = document.querySelector('#ctxMenu');
          const openAt = (el) => {
            const r = el.getBoundingClientRect();
            el.dispatchEvent(new MouseEvent('contextmenu', {bubbles: true, cancelable: true, clientX: r.left + 6, clientY: r.top + 6}));
          };
          const pick = (txt) => [...m.querySelectorAll('button')].find(b => b.textContent.startsWith(txt)).click();
          activateTab('color');
          await wait();
          const chip = document.querySelector('#tab-color .chip');
          const hex = chip.dataset.hex;
          openAt(chip);
          pick('收藏该色');
          await wait();
          const star = chip.querySelector('.unfav');
          const faved = {saved: isColorFav(hex), pressed: star.getAttribute('aria-pressed'),
                         label: star.getAttribute('aria-label')};
          openAt(chip);
          pick('取消收藏该色');
          await wait();
          const un = {saved: isColorFav(hex), pressed: star.getAttribute('aria-pressed')};
          /* 色板卡：菜单里的「预览整组」应把整组设为预览案例 */
          activateTab('pal');
          await wait();
          const card = document.querySelector('#curGrid .pal');
          const name = card.dataset.sel;
          openAt(card.querySelector('.head .nm'));
          pick('预览整组');
          await wait();
          const pv = currentPreview();
          /* 色板卡：菜单里的「收藏该配色」应落进收藏库，卡片上的 ★ 跟着变 */
          const card2 = document.querySelector('#curGrid .pal[data-sel="' + CSS.escape(name) + '"]');
          openAt(card2.querySelector('.head .nm'));
          pick('收藏该配色');
          await wait();
          const card3 = document.querySelector('#curGrid .pal[data-sel="' + CSS.escape(name) + '"]');
          const palFav = {saved: FAVS.indexOf(name) >= 0, star: card3 ? card3.querySelector('.fav').textContent : ''};
          toggleFav(name);   // 复原收藏
          await wait();
          /* 色板色块：菜单首项「预览该色明度阶」应切到那一色的明度阶 */
          const sw = document.querySelector('#curGrid .pal .sw .c[data-hex]');
          const swhex = sw.dataset.hex.toUpperCase();
          openAt(sw);
          pick('预览该色明度阶');
          await wait();
          const pv2 = currentPreview();
          /* 色板卡：菜单里的「查这组色的近似色」应打开近似色浮层（基准取首色） */
          const card4 = document.querySelector('#curGrid .pal[data-sel="' + CSS.escape(name) + '"]');
          openAt(card4.querySelector('.head .nm'));
          pick('查这组色的近似色');
          await wait();
          const simOpen = !document.querySelector('#simWrap').hidden;
          const simN = document.querySelectorAll('#simBody .simitem[data-hex]').length;
          closeSimilar();
          return {faved, un, preview: {kind: pv.kind, name: pv.name, want: name}, palFav,
                  seg: {kind: pv2.kind, hex: (pv2.hex || '').toUpperCase(), want: swhex},
                  sim: {open: simOpen, n: simN}};
        })()""")
        check("菜单「收藏该色」→ 收藏生效且 chip 的 ★ 同步亮起",
              act2["faved"]["saved"] and act2["faved"]["pressed"] == "true"
              and "取消收藏" in act2["faved"]["label"], str(act2["faved"]))
        check("菜单「取消收藏该色」→ 取消生效且 ★ 复原",
              not act2["un"]["saved"] and act2["un"]["pressed"] == "false", str(act2["un"]))
        check("菜单「预览整组」→ 预览切到那一组",
              act2["preview"]["kind"] == "palette" and act2["preview"]["name"] == act2["preview"]["want"],
              str(act2["preview"]))
        check("菜单「收藏该配色」→ 收藏生效且卡片上的 ★ 同步亮起",
              act2["palFav"]["saved"] and act2["palFav"]["star"] == "★", str(act2["palFav"]))
        check("色板色块右键「预览该色明度阶」→ 预览切到那一色",
              act2["seg"]["kind"] == "ramp" and act2["seg"]["hex"] == act2["seg"]["want"],
              str(act2["seg"]))
        check("色板卡右键「查这组色的近似色」→ 打开近似色浮层",
              act2["sim"]["open"] and act2["sim"]["n"] > 0, str(act2["sim"]))

        # ===== 2. 左键 → 明度阶预览（传统色 / 命名色 / 渐变页一致） =====
        page.evaluate("activateTab('color')")
        page.wait_for_timeout(400)
        got = page.evaluate("""(() => {
          const el = document.querySelector('#tab-color .box');
          const chip = el.closest('.chip');
          const want = chip && chip.dataset.hex ? chip.dataset.hex.toUpperCase() : '';
          el.click();
          const pv = currentPreview();
          return {kind: pv.kind, hex: (pv.hex || '').toUpperCase(), want};
        })()""")
        page.wait_for_timeout(250)
        check("传统色左键 → ramp 预览（正是该色）",
              got["kind"] == "ramp" and got["hex"] == got["want"], str(got))

        page.evaluate("activateTab('ramp')")
        page.wait_for_timeout(600)
        got2 = page.evaluate("""(() => {
          const card = document.querySelector('#grWrap .cmb');
          const el = card.querySelector('.strip .s');
          const wantHex = el.dataset.hex.toUpperCase();
          const want = card.dataset.cmap;
          el.click();
          const pv = currentPreview();
          return {kind: pv.kind, hex: (pv.hex || '').toUpperCase(), wantHex,
                  name: pv.name, want};
        })()""")
        check("渐变页色标左键 → 应用该单个颜色（与多色组合点色块同一契约）",
              got2["kind"] == "ramp" and got2["hex"] == got2["wantHex"], str(got2))
        got2b = page.evaluate("""(() => {
          const card = document.querySelector('#grWrap .cmb');
          const el = card.querySelector('.strip .s');
          const want = card.dataset.cmap;
          el.dispatchEvent(new MouseEvent('click', {bubbles: true, cancelable: true, shiftKey: true}));
          const pv = currentPreview();
          return {kind: pv.kind, name: pv.name, want};
        })()""")
        check("渐变页 Shift+点色标 → 整条 cmap 预览（整条色阶的另一条入口）",
              got2b["kind"] == "cmap" and got2b["name"] == got2b["want"], str(got2b))

        # ===== 2b. 色阶卡的右键菜单 =====
        # 色阶是整体对象，但色标本身也是可复制的颜色——右键要给两种语义：
        # 色标 → 单色那组 + 整条那组；卡片空白处 → 只有整条那组。
        page.evaluate("activateTab('ramp')")
        page.wait_for_timeout(600)
        got3 = page.evaluate("""(() => {
          const card = document.querySelector('#grWrap .cmb');
          const grab = (el) => {
            const r = el.getBoundingClientRect();
            el.dispatchEvent(new MouseEvent('contextmenu', {bubbles: true, cancelable: true, clientX: r.left + 6, clientY: r.top + 6}));
            const m = document.querySelector('#ctxMenu');
            const res = {open: !m.hidden, items: [...m.querySelectorAll('button')].map(b => b.textContent.trim())};
            ctxClose();
            return res;
          };
          return {
            name: card.dataset.cmap,
            n: card.querySelectorAll('.strip .s[data-hex]').length,
            cardMenu: grab(card.querySelector('.cmn')),      // 卡片空白处（标题行）
            swMenu: grab(card.querySelector('.strip .s[data-hex]')),
          };
        })()""")
        check("色阶卡空白处右键 → 菜单打开",
              got3["cardMenu"]["open"], str(got3["cardMenu"]))
        check("色阶卡菜单含「预览整条色阶 / 复制整条色阶 HEX / 复制整条色阶 RGB」",
              any(t.startswith("预览整条色阶") for t in got3["cardMenu"]["items"])
              and any(t.startswith("复制整条色阶 HEX") for t in got3["cardMenu"]["items"])
              and any(t.startswith("复制整条色阶 RGB") for t in got3["cardMenu"]["items"]),
              str(got3["cardMenu"]["items"]))
        check("色阶色标右键 → 单色那组与整条那组同时在",
              any(t.startswith("预览该色明度阶") for t in got3["swMenu"]["items"])
              and any(t.startswith("复制 HEX") for t in got3["swMenu"]["items"])
              and any(t.startswith("查近似色") for t in got3["swMenu"]["items"])
              and any(t.startswith("预览整条色阶") for t in got3["swMenu"]["items"]),
              str(got3["swMenu"]["items"]))

        # 菜单里的动作要真的生效（预览 / 复制 / 收藏），不只是菜单长得像
        act = page.evaluate("""(async () => {
          const card = document.querySelector('#grWrap .cmb');
          const m = document.querySelector('#ctxMenu');
          const openAt = (el) => {
            const r = el.getBoundingClientRect();
            el.dispatchEvent(new MouseEvent('contextmenu', {bubbles: true, cancelable: true, clientX: r.left + 6, clientY: r.top + 6}));
          };
          /* 用 startsWith 而不是 includes：「收藏这条色阶」是「取消收藏这条色阶」
             的子串，用 includes 会挑错那一条。 */
          const pick = (txt) => [...m.querySelectorAll('button')].find(b => b.textContent.startsWith(txt)).click();
          const wait = () => new Promise(r => setTimeout(r, 150));
          const title = card.querySelector('.cmn');
          window.__copied.length = 0;
          openAt(title); pick('预览整条色阶'); await wait();
          const pv = currentPreview();
          openAt(title); pick('复制整条色阶 HEX'); await wait();
          const hexOut = window.__copied[window.__copied.length - 1] || '';
          openAt(title); pick('收藏这条色阶'); await wait();
          const fav = {btn: card.querySelector('.fav').textContent, saved: isRampFavName(card.dataset.cmap)};
          openAt(title); pick('取消收藏这条色阶'); await wait();
          const un = {btn: card.querySelector('.fav').textContent, saved: isRampFavName(card.dataset.cmap)};
          return {kind: pv.kind, pvName: pv.name, hexOut, fav, un,
                  name: card.dataset.cmap, n: card.querySelectorAll('.strip .s[data-hex]').length};
        })()""")
        check("菜单「预览整条色阶」→ 预览形态变 cmap",
              act["kind"] == "cmap" and act["pvName"] == act["name"], str(act))
        check("菜单「复制整条色阶 HEX」→ 写入 cmap = [...] 且含全部色标",
              act["hexOut"].startswith("cmap = [") and act["hexOut"].count("'") == act["n"] * 2,
              act["hexOut"][:70])
        check("菜单「收藏这条色阶」→ 收藏生效且卡片上的 ★ 同步",
              act["fav"]["saved"] and act["fav"]["btn"] == "★", str(act["fav"]))
        check("菜单「取消收藏这条色阶」→ 取消生效且 ★ 复原",
              not act["un"]["saved"] and act["un"]["btn"] == "☆", str(act["un"]))

        # ===== 3. 浮层焦点管理 =====
        page.evaluate("activateTab('pal')")
        page.wait_for_timeout(300)

        # 3a. 打开时焦点进入浮层；Tab 不逃逸到背后的页面
        page.evaluate("openZoom()")
        page.wait_for_timeout(250)
        check("全屏预览打开后焦点在浮层内",
              page.evaluate("document.getElementById('zoomWrap').contains(document.activeElement)"))
        escaped = False
        for _ in range(14):
            page.keyboard.press("Tab")
            page.wait_for_timeout(30)
            if not page.evaluate("document.getElementById('zoomWrap').contains(document.activeElement)"):
                escaped = True
                break
        check("浮层内 Tab 环绕，不会跑到背后的页面", not escaped)

        # 3b. 关闭后焦点归还触发元素
        page.evaluate("document.getElementById('zoomA').focus()")
        page.evaluate("openZoom()")
        page.wait_for_timeout(200)
        page.keyboard.press("Escape")
        page.wait_for_timeout(250)
        after = page.evaluate("document.activeElement.id")
        check("关闭浮层后焦点归还触发元素", after == "zoomA", f"activeElement={after}")

        # 3c. 图片取色浮层同样归还焦点
        page.evaluate("document.getElementById('pickBtn').focus()")
        page.evaluate("openPick()")
        page.wait_for_timeout(200)
        check("图片取色浮层打开后焦点在浮层内",
              page.evaluate("document.getElementById('pickWrap').contains(document.activeElement)"))
        page.keyboard.press("Escape")
        page.wait_for_timeout(250)
        after2 = page.evaluate("document.activeElement.id")
        check("图片取色浮层关闭后焦点归还", after2 == "pickBtn", f"activeElement={after2}")

        # 3d. 近似色浮层
        page.evaluate("document.querySelector('#curGrid .pal .sim').focus()")
        page.evaluate("openSimilar('#1F77B4', 'test')")
        page.wait_for_timeout(200)
        check("近似色浮层打开后焦点在浮层内",
              page.evaluate("document.getElementById('simWrap').contains(document.activeElement)"))
        page.keyboard.press("Escape")
        page.wait_for_timeout(250)
        check("近似色浮层关闭后焦点归还",
              page.evaluate("document.activeElement.classList.contains('sim')"),
              page.evaluate("document.activeElement.className"))

        # ===== 4. 打印 =====
        page.evaluate("activateTab('pal')")
        page.wait_for_timeout(400)
        check("页头有打印按钮", page.locator("#printBtn").count() == 1)
        page.evaluate("document.getElementById('printBtn').click()")
        page.wait_for_timeout(250)
        check("点打印按钮调用 window.print()", page.evaluate("window.__printed") == 1)

        # 注意：页面里已无 <details>，不要再加「打印前展开折叠分区」这类断言——
        # 它恒真（前后都是 0 == 0），等于在测一个不存在的功能。

        # 页脚（来源说明）屏幕上不显示（内容移进 README），打印时必须回来：
        # 印在纸上的色卡要能溯源。「屏幕藏 / 打印现」要成对测，只测一边的话，
        # 另一边被改坏（比如把 print.css 的 display:block 删了）不会有测试报警。
        foot = page.evaluate("""() => {
          const f = document.querySelector('footer');
          return f ? getComputedStyle(f).display : 'null';
        }""")
        check("屏幕上的页脚（来源说明）不显示（内容已移进 README）",
              foot == "none", foot)

        page.emulate_media(media="print")
        page.wait_for_timeout(300)
        pr = page.evaluate("""() => {
          const d = s => { const e = document.querySelector(s); return e ? getComputedStyle(e).display : 'null'; };
          const pal = document.querySelector('#curGrid .pal');
          return {tab: d('.topbar'), side: d('.curSide'), bar: d('.resbar'),
                  fbar: d('.filterbar'),
                  ops: d('#curGrid .pal .ops'), pal: d('#curGrid .pal'),
                  pca: pal ? getComputedStyle(pal).printColorAdjust : null,
                  foot: d('footer'),
                  footAfter: (() => {
                    const a = document.querySelector('footer a[href^="http"]');
                    return a ? getComputedStyle(a, '::after').content : 'null';
                  })(),
                  bg: getComputedStyle(document.body).backgroundColor};
        }""")
        check("打印时隐藏导航 / 预览面板 / 筛选面板 / 结果区抬头 / 悬停按钮",
              pr["tab"] == "none" and pr["side"] == "none" and pr["bar"] == "none"
              and pr["fbar"] == "none" and pr["ops"] == "none", str(pr))
        check("打印时保留色板卡片并强制保留填色",
              pr["pal"] == "block" and pr["pca"] == "exact", str(pr))
        check("打印时页脚回来（纸面色卡要能溯源）",
              pr["foot"] == "block", str(pr))
        check("打印时来源链接补出 URL（印在纸上的出处要能核对）",
              "http" in (pr["footAfter"] or ""), str(pr))
        page.emulate_media(media="screen")

        # ===== 8. 收藏视图：色板卡的复制按钮常显（不靠悬停） =====
        # 注意：「常显」规则必须写在按钮自身（#fvBody .pal .ops > button）上，
        # 只写容器 .ops 压不住按钮上的 opacity: 0 —— 触屏没有悬停，按钮会点不到。
        page.evaluate("""() => {
          try { toggleFav('经典科研四色'); } catch (e) {}
          try { setFavOnly(true); } catch (e) { curState.favOnly = true; renderCurrentType(); }
        }""")
        page.wait_for_timeout(700)
        # 注意：必须先把指针挪开，否则 `.pal:hover .ops > button { opacity: 1 }`
        # 这条悬停规则会把按钮点亮，量到的永远是「可见」，哪怕常显规则没生效。
        page.mouse.move(2, 2)
        page.wait_for_timeout(250)
        fav_btns = page.evaluate("""() => [...document.querySelectorAll('#fvBody .pal .ops > button')]
          .map(b => ({label: (b.getAttribute('aria-label') || b.textContent).trim(),
                      op: getComputedStyle(b).opacity, pe: getComputedStyle(b).pointerEvents}))""")
        copy_btns = [x for x in fav_btns if "复制" in x["label"]]
        check("收藏视图里色板卡的「复制整组颜色」常显且可点（不靠悬停）",
              bool(copy_btns) and all(x["op"] == "1" and x["pe"] != "none" for x in copy_btns),
              str(fav_btns))
        try:
            page.evaluate("""() => { try { setFavOnly(false); } catch (e) {} }""")
        except Exception:
            pass

        check("全程无 JS 错误", not errors, "; ".join(errors[:3]))
        browser.close()

    print()
    if fails:
        print(f"✗ {len(fails)} 项失败：" + "、".join(fails))
        sys.exit(1)
    print("✓ 全部通过")


if __name__ == "__main__":
    main()
