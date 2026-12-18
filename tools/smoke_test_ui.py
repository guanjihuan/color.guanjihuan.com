#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""交互与健壮性专项冒烟测试。

这一册是**一份**脚本，里面按小节切开：每一节守一条互不覆盖的契约。
三册冒烟共用一个浏览器——`python tools/smoke_test.py` 跑完全套。

  一、右键菜单与浮层焦点（左键预览 / 右键复制 / 浮层焦点归还）
  二、单选组语义与 ARIA 同步（radiogroup / aria-checked / 不可信 hash）
  三、局部故障不放大成整页坏掉（localStorage / 焦点 / 浮层 / 导出 / 跨标签页）

运行：python tools/smoke_test_ui.py          # 只跑这一册
      python tools/smoke_test.py             # 全套（三册共用一个浏览器）"""

import base64
import re
import struct
import sys
import zlib
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
URL = (ROOT / "index.html").as_uri()

# Windows 控制台默认 GBK，✓/✗ 与中文输出会崩。
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

# 断言助手、失败清单、等待助手与收尾退出码共用一份（tools/assert_util.py）：
# 抄件迟早漂——改了一处的输出格式、另外几份没跟上，于是同一个仓库里
# 几份测试报告长得不一样。
sys.path.insert(0, str(Path(__file__).resolve().parent))
from assert_util import (FAILS as fails, check, report, search, settle,  # noqa: E402
                     wait_hash, wait_scroll_idle)


# ===== 一、右键菜单与浮层焦点 =====
def right_click(page, selector, index=0):
    """右键点某个色块。

    注意：页面开了 scroll-behavior: smooth，Playwright 不等动画结束就按坐标点，
    元素在视口外时会点空。先瞬时滚动到视口中间再点。"""
    page.evaluate(
        """([sel, i]) => { const el = document.querySelectorAll(sel)[i];
             if (el) el.scrollIntoView({block: 'center', behavior: 'instant'}); }""",
        [selector, index],
    )
    settle(page)
    page.locator(selector).nth(index).click(button="right")


def _sec_interact(browser):
    """左键预览 / 右键复制菜单 / 浮层焦点管理。"""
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
    settle(page)

    # ===== 1. 右键复制菜单 =====
    right_click(page, "#curGrid .pal .sw .c")
    settle(page)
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
    settle(page)
    copied = page.evaluate("navigator.clipboard.readText()")
    check("菜单复制 HEX 写入剪贴板", bool(copied) and copied.startswith("#"), str(copied))
    check("复制后菜单自动关闭", page.evaluate("document.getElementById('ctxMenu').hidden"))

    # 复制 RGB / 名称 两项也在
    right_click(page, "#curGrid .pal .sw .c")
    settle(page)
    page.evaluate("[...document.querySelectorAll('#ctxMenu button')].find(b => b.textContent.includes('复制 RGB')).click()")
    settle(page)
    rgb = page.evaluate("navigator.clipboard.readText()")
    check("菜单复制 RGB 写入剪贴板", rgb.startswith("rgb("), str(rgb))

    # 左键单色 = 预览明度阶（复制只在右键），且不碰剪贴板
    page.evaluate("window.__copied.length = 0")
    swhex = page.evaluate("document.querySelector('#curGrid .pal .sw .c').dataset.hex.toUpperCase()")
    wait_scroll_idle(page)
    page.evaluate("document.querySelector('#curGrid .pal .sw .c').click()")
    settle(page)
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
    settle(page)
    page.evaluate("""() => document.querySelector('#curGrid .pal').focus()""")
    page.keyboard.press("p")
    settle(page)
    dot_focused = page.evaluate("""() => ({
      inDots: !!(document.activeElement && document.activeElement.closest('#demoDots')),
      hex: document.activeElement ? document.activeElement.dataset.hex : null,
    })""")
    check("色板卡按 P 把焦点送进预览色点行",
          dot_focused["inDots"] and bool(dot_focused["hex"]), str(dot_focused))
    page.keyboard.press("Shift+F10")
    settle(page)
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
    settle(page)

    # 传统色页同样有菜单
    page.evaluate("activateTab('color')")
    settle(page)
    right_click(page, "#tab-color .box")
    settle(page)
    check("传统色块也有右键菜单", page.evaluate("!document.getElementById('ctxMenu').hidden"))
    page.evaluate("ctxClose()")
    settle(page)

    # 菜单里没有「当前格式」项。
    page.evaluate("activateTab('pal')")
    settle(page)
    page.evaluate("ctxClose()")
    settle(page)
    right_click(page, "#tab-pal .pal .sw .c")
    settle(page)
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
    wait_scroll_idle(page)
    page.evaluate("ctxClose()")
    settle(page)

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
    settle(page)

    # ===== 1c. 右键菜单的三种形态：单色组 / 整组组 / 记录组 =====
    # 全站统一：每一层都给出该层的动作，缺一层就是漏。
    wait_scroll_idle(page)
    page.evaluate("activateTab('pal')")
    settle(page)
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
    settle(page)
    got = page.evaluate("""(() => {
      const el = document.querySelector('#tab-color .box');
      const chip = el.closest('.chip');
      const want = chip && chip.dataset.hex ? chip.dataset.hex.toUpperCase() : '';
      el.click();
      const pv = currentPreview();
      return {kind: pv.kind, hex: (pv.hex || '').toUpperCase(), want};
    })()""")
    settle(page)
    check("传统色左键 → ramp 预览（正是该色）",
          got["kind"] == "ramp" and got["hex"] == got["want"], str(got))

    page.evaluate("activateTab('ramp')")
    settle(page)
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
    wait_scroll_idle(page)
    page.evaluate("activateTab('ramp')")
    settle(page)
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
    settle(page)

    # 3a. 打开时焦点进入浮层；Tab 不逃逸到背后的页面
    page.evaluate("openZoom()")
    settle(page)
    check("全屏预览打开后焦点在浮层内",
          page.evaluate("document.getElementById('zoomWrap').contains(document.activeElement)"))
    escaped = False
    for _ in range(14):
        page.keyboard.press("Tab")
        settle(page)
        if not page.evaluate("document.getElementById('zoomWrap').contains(document.activeElement)"):
            escaped = True
            break
    check("浮层内 Tab 环绕，不会跑到背后的页面", not escaped)

    # 3b. 关闭后焦点归还触发元素
    page.evaluate("document.getElementById('zoomA').focus()")
    page.evaluate("openZoom()")
    settle(page)
    page.keyboard.press("Escape")
    settle(page)
    after = page.evaluate("document.activeElement.id")
    check("关闭浮层后焦点归还触发元素", after == "zoomA", f"activeElement={after}")

    # 3c. 图片取色浮层同样归还焦点
    page.evaluate("document.getElementById('pickBtn').focus()")
    page.evaluate("openPick()")
    settle(page)
    check("图片取色浮层打开后焦点在浮层内",
          page.evaluate("document.getElementById('pickWrap').contains(document.activeElement)"))
    page.keyboard.press("Escape")
    settle(page)
    after2 = page.evaluate("document.activeElement.id")
    check("图片取色浮层关闭后焦点归还", after2 == "pickBtn", f"activeElement={after2}")

    # 3d. 近似色浮层
    page.evaluate("document.querySelector('#curGrid .pal .sim').focus()")
    page.evaluate("openSimilar('#1F77B4', 'test')")
    settle(page)
    check("近似色浮层打开后焦点在浮层内",
          page.evaluate("document.getElementById('simWrap').contains(document.activeElement)"))
    page.keyboard.press("Escape")
    settle(page)
    check("近似色浮层关闭后焦点归还",
          page.evaluate("document.activeElement.classList.contains('sim')"),
          page.evaluate("document.activeElement.className"))

    # ===== 4. 打印 =====
    page.evaluate("activateTab('pal')")
    settle(page)
    check("页头有打印按钮", page.locator("#printBtn").count() == 1)
    page.evaluate("document.getElementById('printBtn').click()")
    settle(page)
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
    settle(page)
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
    settle(page)
    # 注意：必须先把指针挪开，否则 `.pal:hover .ops > button { opacity: 1 }`
    # 这条悬停规则会把按钮点亮，量到的永远是「可见」，哪怕常显规则没生效。
    page.mouse.move(2, 2)
    settle(page)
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

# ===== 二、单选组语义与 ARIA 同步 =====
# 站点上所有「只能选一个」的分段控件
ROVING_IDS = ["typeBtns", "curTone", "curCount", "colSrc", "colHue",
              "colLight", "grCat", "grType", "fvKind", "typeToggle", "visToggle",
              "typeToggleB"]


def _sec_a11y(browser):
    """单选组 = radio group；ARIA 与选中态同步；hash 是不可信输入。"""
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto(URL)
    settle(page)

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
    settle(page)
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
        settle(page)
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
    settle(page)
    check("点展开钮能收起代码区",
          not page.evaluate("()=>document.getElementById('codeDrawer').classList.contains('open')"))
    check("收起后 aria-expanded 同步为 false",
          page.evaluate("()=>document.getElementById('codeHead').getAttribute('aria-expanded')") == "false")
    page.click("#codeHead")
    settle(page)
    check("再点展开钮能重新展开代码区",
          page.evaluate("()=>document.getElementById('codeDrawer').classList.contains('open')"))

    # 卡片之间的方向键导航仍然可用（不能被改坏）
    page.evaluate("""() => document.querySelector('#curGrid .pal').focus()""")
    page.keyboard.press("ArrowRight")
    settle(page)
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
        settle(page)
        st = page.evaluate("""(s) => ({
            stops: document.querySelectorAll(s + ' [tabindex="0"]').length,
            items: document.querySelectorAll(s + ' [tabindex]').length,
        })""", sel)
        check(f"{label}网格只占 1 个 Tab 停靠点（其余 tabindex=-1）",
              st["stops"] == 1 and st["items"] > 1, str(st))
    # 停靠点跟着方向键走：移动后仍恰好一个
    page.evaluate("""() => setContent('color')""")
    settle(page)
    page.evaluate("""() => document.querySelector('#colGroups .chip[tabindex="0"]').focus()""")
    page.keyboard.press("ArrowRight")
    settle(page)
    st = page.evaluate("""() => ({
        stops: document.querySelectorAll('#colGroups [tabindex="0"]').length,
        focused: document.activeElement.className,
    })""")
    check("方向键移动后 Tab 停靠点跟着走（仍恰好 1 个）",
          st["stops"] == 1 and "chip" in (st["focused"] or ""), str(st))
    page.evaluate("""() => setContent('pal')""")
    settle(page)

    # ===== 2c. chip / 色标可聚焦 + 回车即明度阶预览 =====
    # chip 不可聚焦时键盘用户既不能预览也不能开复制菜单。
    page.evaluate("""() => setContent('color')""")
    settle(page)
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
    settle(page)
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
    settle(page)
    st = page.evaluate("""() => ({kind: currentPreview().kind})""")
    check("chip 上按空格 → 同样预览明度阶（ramp）", st["kind"] == "ramp", str(st))
    # chip 内 ☆ 收藏钮按回车：只收藏，不顺带改预览
    page.evaluate("""() => {
        const c = document.querySelector('#colGroups .chip[tabindex="0"]');
        c.querySelector('.unfav').focus();
    }""")
    before = page.evaluate("currentPreview().name")
    page.keyboard.press("Enter")
    settle(page)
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
    settle(page)
    # ===== 2d. 色块上的文字对比度（WCAG 1.4.3） =====
    # 拼音是**画在色块上**的文字：对比度要按「合成后的实际颜色」算——
    # 给它加 opacity，textOn() 承诺的 ≥4.5:1 就失效了。这里逐枚量真实对比度。
    page.evaluate("""() => setContent('color')""")
    settle(page)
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
    settle(page)
    st = page.evaluate("""() => {
        const s = document.querySelector('#grWrap .strip .s');
        return { tabindex: s.getAttribute('tabindex'), role: s.getAttribute('role') };
    }""")
    check("色阶色标可聚焦（role=button + tabindex）",
          st["role"] == "button" and st["tabindex"] is not None, str(st))
    page.evaluate("""() => setContent('pal')""")
    settle(page)

    # ===== 2e. 网格项**内部**的行动按钮也不能留在 Tab 序里 =====
    # 只数 [tabindex="0"] 不够：<button> 没写 tabindex 时默认可 Tab，
    # 那样断言照样通过而真实停靠点上千个。这里按实际可聚焦元素计数。
    for tab, sel, label in [("pal", "#curGrid", "多色组合卡片"),
                            ("color", "#colGroups", "单色 chip"),
                            ("ramp", "#grWrap", "色阶色标")]:
        page.evaluate("""(t) => setContent(t)""", tab)
        settle(page)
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
    settle(page)
    page.evaluate("""() => document.querySelectorAll('#curGrid .pal')[2].focus()""")
    page.keyboard.press("f")
    settle(page)
    st = page.evaluate("""() => ({
        fav: FAVS.length,
        focusIsCard: !!(document.activeElement.closest && document.activeElement.closest('.pal')),
    })""")
    check("色板卡片按 F = 收藏（内部 ★ 按钮的键盘通路）",
          st["fav"] > 0 and st["focusIsCard"], str(st))
    page.evaluate("""() => setContent('color')""")
    settle(page)
    page.evaluate("""() => document.querySelector('#colGroups .chip').focus()""")
    page.keyboard.press("f")
    settle(page)
    st = page.evaluate("""() => FAVS.filter(x => !isPalFav(x)).length""")
    check("单色 chip 按 F = 收藏（内部 ☆ 按钮的键盘通路）", st > 0, str(st))
    page.evaluate("""() => setContent('ramp')""")
    settle(page)
    page.evaluate("""() => document.querySelector('#tab-ramp .strip .s').focus()""")
    page.keyboard.press("c")
    settle(page)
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
    settle(page)
    # 「组字中不重渲」真正要验的是 curState.q 没变，下面那条断言在管；
    # 注意：不要拿 window.__renderCount 当证据（全站没有这个变量）。
    page.evaluate("""() => {
        const inp = document.getElementById('curSearch');
        inp.focus();
        inp.value = 'mosh';
        // 模拟组字中的 input：isComposing=true
        inp.dispatchEvent(new InputEvent('input', {bubbles: true, isComposing: true, data: 'mosh'}));
    }""")
    settle(page)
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
    # 组字结束也走搜索的 250ms 防抖——不等它就看不到结果。
    page.wait_for_timeout(300)
    st = page.evaluate("""() => ({q: curState.q, cnt: (document.getElementById('curCnt').textContent||'').trim()})""")
    n_hit = int(st["cnt"].split()[0]) if st["cnt"] and st["cnt"].split()[0].isdigit() else 0
    check("组字结束后按最终文本搜索并命中（莫兰迪 2 组）",
          st["q"] == "莫兰迪" and n_hit == 2, str(st))
    page.evaluate("""() => {
        const inp = document.getElementById('curSearch');
        inp.value = '';
        inp.dispatchEvent(new InputEvent('input', {bubbles: true}));
    }""")
    settle(page)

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
        settle(p2)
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
    settle(p3)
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
    settle(p4)
    p4.evaluate("""() => {
        localStorage.setItem('pal.favs', JSON.stringify(['经典科研四色', {name:'月白', hex:'#F0F5FA'}]));
    }""")
    p4.reload()
    settle(p4)
    before = p4.evaluate("""() => ({
        pals: document.querySelectorAll('#fvBody .pal').length,
        chips: document.querySelectorAll('#fvBody .chip').length,
    })""")
    p4.evaluate("""() => document.querySelector('#fvKind button[data-v="color"]').click()""")
    settle(p4)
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
    settle(p5)
    p5.evaluate("""() => {
        localStorage.setItem('pal.favs', JSON.stringify([{cmap:'viridis'}, {cmap:'magma'}]));
    }""")
    p5.reload()
    settle(p5)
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
    settle(page)
    page.evaluate("""() => {
        // 在取色浮层里模拟打开近似色浮层
        openSimilar('#1F77B4', '测试');
    }""")
    settle(page)
    page.evaluate("""() => closeSimilar()""")
    settle(page)
    st = page.evaluate("""() => ({
        inPick: !!document.activeElement.closest('#pickWrap'),
        pickOpen: !document.querySelector('#pickWrap').hidden,
    })""")
    check("叠加浮层：关掉上层后焦点留在仍开着的下层浮层里",
          st["pickOpen"] and st["inPick"], str(st))
    page.evaluate("""() => closePick()""")
    settle(page)

    # ===== 6b. 叠加浮层的**层叠顺序**必须按打开次序 =====
    # z-index 写死在 CSS 里时（三个 .simwrap 都是 80），「取色浮层里再开近似色」
    # 两者同为 80，靠 DOM 顺序决定谁压谁：遮罩会盖住弹窗，Esc 也跟着关错层。
    page.evaluate("""() => document.querySelector('#pickBtn').click()""")
    settle(page)
    page.evaluate("""() => openSimilar('#1F77B4', '测试')""")
    settle(page)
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
    settle(page)
    esc_st = page.evaluate("""() => ({
        simOpen: !document.getElementById('simWrap').hidden,
        pickOpen: !document.getElementById('pickWrap').hidden,
        focusInPick: !!document.activeElement.closest('#pickWrap'),
    })""")
    check("Esc 关掉的是最上面那一层（近似色关掉，取色浮层还在且焦点在它里面）",
          (not esc_st["simOpen"]) and esc_st["pickOpen"] and esc_st["focusInPick"], str(esc_st))
    page.keyboard.press("Escape")
    settle(page)

    # ===== 6c. 同一浮层**重复打开**不得在焦点栈里留下孤儿 =====
    # 近似色浮层里右键「查近似色」会再次 openSimilar(#simWrap)，而它还开着：
    # 再 push 一次，关闭时 pop 掉的就是浮层内部的触发元素，焦点掉到 <body>。
    page.goto(URL)
    settle(page)
    # 用真实鼠标点击打开（程序化 .click() 不会让按钮获得焦点，
    # 触发元素会退化成 lastPointerTarget，测不出焦点归还）
    page.hover("#tab-pal .pal")
    page.click("#tab-pal .pal .sim", force=True)
    settle(page)
    page.click("#simBody .simitem", button="right")
    settle(page)
    page.click('#ctxMenu button:has-text("查近似色")')
    settle(page)
    mid = page.evaluate("""() => ({
        stack: overlayStack.length,
        order: overlayOrder.length,
    })""")
    check("重复打开同一浮层：栈里不出现重复项",
          mid["stack"] == 1 and mid["order"] == 1, str(mid))
    page.click("#simClose")
    settle(page)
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
    settle(page)
    # 来源 / 场景两个下拉合并成「用途」一根轴，下拉 id 是 #curScope
    # （本段考的是「SELECT 里按 / 不抢焦点」，与它是哪根轴无关，
    #   但 id 得跟上——否则 Playwright 一直等不到元素）。
    page.focus("#curScope")
    page.keyboard.press("/")
    settle(page)
    st_slash = page.evaluate("""() => ({
        active: document.activeElement.id,
        isSelect: document.activeElement.tagName,
    })""")
    check("/ 快捷键在下拉框里不抢焦点（焦点留在下拉框）",
          st_slash["active"] == "curScope", str(st_slash))

    # 浮层打开时按 / 不许把焦点甩到浮层背后
    page.evaluate("""() => openPick()""")
    settle(page)
    page.keyboard.press("/")
    settle(page)
    st_slash2 = page.evaluate("""() => ({
        inOverlay: !!document.activeElement.closest('#pickWrap'),
        active: document.activeElement.id || document.activeElement.tagName,
    })""")
    check("/ 快捷键在浮层打开时不越过模态边界（焦点留在浮层内）",
          st_slash2["inOverlay"], str(st_slash2))
    page.evaluate("""() => closePick()""")
    settle(page)
    # 正常场景：/ 仍然聚焦搜索框（焦点不在任何表单控件上时）
    page.evaluate("() => document.getElementById('resTypeBtn').focus()")
    settle(page)
    page.keyboard.press("/")
    settle(page)
    check("/ 快捷键在普通场景仍然聚焦搜索框",
          page.evaluate("document.activeElement.id") == "curSearch",
          page.evaluate("document.activeElement.id"))

    # ===== 6e. 计数徽标的可及名不能与按钮名粘成一串 =====
    # 「CSS / X11」+「148」在文本层相连会念成「CSS / X11148」（看着还像个色值）；
    # setBtnCount 写显式 aria-label「名称，N 单位」，名字与数字之间必须断开。
    page.goto(URL)
    settle(page)
    for tab in ("pal", "ramp", "color"):
        page.evaluate("(t) => setContent(t)", tab)
        settle(page)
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
    settle(page)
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

# ===== 三、局部故障不放大成整页坏掉 =====
def _solid_png(w, h, rgba):
    """生成一张纯色 PNG（rgba = (r,g,b,a)），用来喂「图片取色」。"""
    raw = b""
    for _ in range(h):
        raw += b"\x00" + bytes(rgba) * w

    def chunk(tag, data):
        c = tag + data
        return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw))
    png += chunk(b"IEND", b"")
    return png


def _sec_regression(browser):
    """一次局部故障不能被放大成整页坏掉。"""
    # ===== 1 & 2：localStorage 被污染时页面仍要可用 =====
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page.goto(URL)
    settle(page)
    # 存的是 JSON 字符串（站点自己的写法），值取原型链上的键。
    page.evaluate("""localStorage.setItem('pal.codeFmt', JSON.stringify('toString'))""")
    page.reload()
    settle(page)
    cards = page.evaluate("document.querySelectorAll('.pal').length")
    # 注意：条数跟库里实际的比，不写死数字。
    # 写死的数字每次数据一变就先失效，真正要守的「一条不少地渲染出来」反倒没人看。
    n_total = page.evaluate("() => PAL_INDEX.length")
    check("被污染的 pal.codeFmt 不打空结果区（全部色板都渲染出来）",
          cards == n_total, f"实得 {cards}，库里 {n_total}")
    code_len = page.evaluate(
        "() => ((document.querySelector('#demoCode')||{}).textContent||'').length")
    check("被污染的 pal.codeFmt 时代码面板仍出内容", code_len > 10, f"实得 {code_len}")

    # 同一个键再试 constructor / __proto__
    for bad in ("constructor", "__proto__"):
        page.evaluate("(k)=>localStorage.setItem('pal.codeFmt', JSON.stringify(k))", bad)
        page.reload()
        settle(page)
        n = page.evaluate("document.querySelectorAll('.pal').length")
        check(f"pal.codeFmt='{bad}' 同样不打空结果区", n == n_total, f"实得 {n}")

    # ===== 1b：读盘端（parseFavs）与导入端同一把尺 + 认不出的模式不产出假颜色 =====
    # 收藏名超长：读盘侧不限长，超长名字能读进来、能导出，重新导入却被判成无效条目
    # 整条丢掉（「导出 → 再导入 走下来，一条收藏凭空消失」），且 PAMAP 查不到 → 悬空收藏。
    favs_long = page.evaluate("""() => {
      const long = 'x'.repeat(200);
      return {
        keep: parseFavs(['tab10']).length,
        dropPal: parseFavs([long]).length,
        dropRamp: parseFavs([{cmap: long}]).length,
      };
    }""")
    check("读盘端丢弃超长的收藏条目（与导入端同一把尺）",
          favs_long["dropPal"] == 0 and favs_long["dropRamp"] == 0,
          f"实得 {favs_long}")
    check("读盘端仍认得出正常的收藏条目", favs_long["keep"] == 1, f"实得 {favs_long}")
    # 认不出的色觉模式名：不能被当成 3×3 矩阵去乘（算出一串 NaN → '#NaNNaNNaN' 的
    # 假颜色，而 NaN < 阈值恒为 false → 等于发一张没验证过的「色盲安全」通行证）。
    vis_bad = page.evaluate("""() => ({
      weird: applyVision('#1F77B4', 'toString'),
      unknown: applyVision('#1F77B4', 'nope'),
    })""")
    check("认不出的色觉模式不产出假颜色（返回原色）",
          vis_bad["weird"] == "#1F77B4" and vis_bad["unknown"] == "#1F77B4",
          f"实得 {vis_bad}")

    # RECENT 里的 hex 若不校验，会原样拼进 style 属性。
    page.evaluate("""() => {
      localStorage.setItem('pal.recent', JSON.stringify([
        {kind:'color', label:'HEX', val:'#112233', hex:'red;background-image:url(https://evil.example/x.png)'}
      ]));
    }""")
    page.reload()
    settle(page)
    style = page.evaluate("""() => {
      const i = document.querySelector('#recentList i');
      return i ? (i.getAttribute('style') || '') : '';
    }""")
    check("localStorage 里的非法 hex 不得进入 style 属性",
          "background-image" not in style and "evil.example" not in style, repr(style))
    check("非法 hex 的记录仍被丢弃（不产生半截样式）", style.strip() == "" or "background:#" in style,
          repr(style))
    page.close()

    # ===== 3：色值形态 [名称, HEX] =====
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(URL)
    settle(page)
    page.evaluate("""() => {
      // 模拟一条带名色值：[名称, HEX]
      regPal('__回归测试_带名色板', [['测试青', '#1188AA'], ['测试橙', '#AA7711']]);
      setPreview({kind:'palette', name:'__回归测试_带名色板',
                  colors:[['测试青','#1188AA'],['测试橙','#AA7711']]});
    }""")
    settle(page)
    check("带名色值 [名称,HEX] 不抛错", not errors, "; ".join(errors[:2]))
    code = page.evaluate("() => (document.querySelector('#demoCode')||{}).textContent||''")
    check("带名色值生成的代码取的是 HEX 而不是 [名称,HEX]",
          "#1188AA" in code and "测试青" not in code, code[:120])
    dots = page.evaluate("""() => {
      const i = document.querySelector('.casedots i');
      return i ? (i.getAttribute('data-hex') || '') : '';
    }""")
    check("带名色值的色点渲染出纯 HEX", dots == "#1188AA", repr(dots))
    page.close()

    # ===== 4 & 5：URL 状态 =====
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page.goto(URL)
    settle(page)
    page.evaluate("""() => {
      document.querySelector('#visToggle button[data-v="deutan"]').click();
    }""")
    wait_hash(page)
    h = page.evaluate("location.hash")
    check("视觉模拟写进 URL（分享链接能还原）", "vis=deutan" in h, h)
    page.reload()
    settle(page)
    vis = page.evaluate("""() => {
      const b = document.querySelector('#visToggle button.on');
      return b ? b.dataset.v : '';
    }""")
    check("刷新后视觉模拟从 URL 还原", vis == "deutan", vis)

    # 会话临时色板不得写进 URL（刷新后必然查不到）。
    page.evaluate("""() => {
      SESSION_PALS.push({name:'图片取色 12:34:56', colors:['#112233','#445566']});
      setPreview({kind:'palette', name:'图片取色 12:34:56',
                  colors:['#112233','#445566'], labels:[null,null]});
    }""")
    settle(page)
    h = page.evaluate("location.hash")
    check("会话临时色板不进 URL（刷新后必然查不到，写进去就是坏链接）",
          "12%3A34%3A56" not in h and "图片取色" not in h, h)
    page.close()

    # ===== 6：深色主题下的高对比度偏好 =====
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    cdp = page.context.new_cdp_session(page)
    cdp.send("Emulation.setEmulatedMedia", {"features": [
        {"name": "prefers-color-scheme", "value": "dark"},
        {"name": "prefers-contrast", "value": "more"}]})
    page.goto(URL)
    settle(page)
    page.evaluate("document.documentElement.dataset.theme='dark'")
    settle(page)
    r = page.evaluate("""() => {
      const cs = getComputedStyle(document.documentElement);
      return {faint: cs.getPropertyValue('--faint').trim(),
              muted: cs.getPropertyValue('--muted').trim(),
              line:  cs.getPropertyValue('--line').trim(),
              line2: cs.getPropertyValue('--line2').trim()};
    }""")
    check("深色主题下 prefers-contrast:more 生效（--faint 升到 --muted）",
          r["faint"] == r["muted"], f"{r['faint']} vs {r['muted']}")
    check("深色主题下 prefers-contrast:more 生效（--line 升到 --line2）",
          r["line"] == r["line2"], f"{r['line']} vs {r['line2']}")
    page.close()

    # ===== 7：分隔条拖到 75% 时色阶网格不溢出 =====
    page = browser.new_page(viewport={"width": 1200, "height": 800})
    page.goto(URL)
    settle(page)
    page.click('button[data-v="ramp"]')
    settle(page)
    r = page.evaluate("""() => {
      document.documentElement.style.setProperty('--split-n','0.75');
      const g = document.querySelector('.cmgrid');
      return {c: g.clientWidth, s: g.scrollWidth};
    }""")
    check("分隔条拖到 75% 时色阶网格不横向溢出",
          r["s"] <= r["c"] + 1, f"client {r['c']} / scroll {r['s']}")
    page.close()

    # ===== 8：横屏矮视口 =====
    page = browser.new_page(viewport={"width": 844, "height": 390})
    page.goto(URL)
    settle(page)
    r = page.evaluate("""() => {
      const c = document.querySelector('.curSide .case');
      const cs = getComputedStyle(c);
      const rb = document.querySelector('.resbar');
      return {radius: cs.borderRadius, shadow: cs.boxShadow,
              resbar: rb ? getComputedStyle(rb).position : 'none'};
    }""")
    check("横屏：侧栏外壳不是无边框方块", r["radius"] != "0px", r["radius"])
    check("横屏：侧栏有投影", r["shadow"] not in ("none", ""), r["shadow"])
    check("横屏：结果条仍吸顶（滚到深处仍看得见命中数）", r["resbar"] == "sticky", r["resbar"])
    page.close()

    # ===== 9：色板卡片名字不截断 =====
    for w, h, tag in ((1600, 1000, "1600"), (1280, 900, "1280"), (390, 844, "390")):
        page = browser.new_page(viewport={"width": w, "height": h})
        page.goto(URL)
        settle(page)
        r = page.evaluate("""() => {
          const names = [...document.querySelectorAll('.pal .nm')];
          const bad = names.filter(n => n.scrollWidth > n.clientWidth + 1);
          const badges = [...document.querySelectorAll('.pal .top .badge')];
          const badB = badges.filter(b => b.scrollWidth > b.clientWidth + 1);
          /* 条数跟库里实际的比，不写死数字：写死的数字每次数据一变就先失效，
             真正要守的「一张都不截断」反倒没人看了。 */
          return {n: names.length, total: PAL_INDEX.length, trunc: bad.length,
                  bTrunc: badB.length, samples: bad.slice(0,3).map(x=>x.textContent.trim())};
        }""")
        check(f"{tag}px：{r['total']} 张色板卡的名字一张都不截断",
              r["n"] == r["total"] and r["trunc"] == 0,
              f"实得 {r['n']} 张 / 截断 {r['trunc']} {r['samples']}")
        check(f"{tag}px：徽标不被裁掉（截断的徽标 = 半句话）",
              r["bTrunc"] == 0, f"截断 {r['bTrunc']}")
        if tag == "390":
            header_h = page.evaluate(
                "() => Math.round(document.querySelector('header').getBoundingClientRect().height)")
            check("390px：主题/打印按钮与标题同一行（页头不被挤成两行）",
                  header_h <= 80, f"页头高 {header_h}px")
        page.close()

    # ===== 10：收藏类型徽标不能漏算色阶 =====
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page.goto(URL)
    settle(page)
    page.evaluate("""() => localStorage.setItem('pal.favs', JSON.stringify([
      '经典科研四色',
      {name:'胭脂紫', hex:'#30161C'},
      {name:'月白', hex:'#D6ECF0'},
      {cmap:'viridis'}
    ]))""")
    page.reload()
    settle(page)
    ramp_badge = page.evaluate("""() => {
      const b = document.querySelector('#fvKind .fbtn[data-v="ramp"] .fc');
      return b ? b.textContent.trim() : '';
    }""")
    check("初次构建的「收藏类型→色阶」徽标 = 1（不能回落成单色数 2）",
          ramp_badge == "1", f"实得 {ramp_badge!r}")
    page.eval_on_selector("#favOnlyBtn", "e => e.click()")
    settle(page)
    ramp_badge2 = page.evaluate("""() => {
      const b = document.querySelector('#fvKind .fbtn[data-v="ramp"] .fc');
      return b ? b.textContent.trim() : '';
    }""")
    check("进入收藏视图后同一徽标仍 = 1（两处口径同源）",
          ramp_badge2 == "1", f"实得 {ramp_badge2!r}")
    page.close()

    # ===== 11：重绘后的焦点归还 =====
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page.goto(URL)
    settle(page)
    page.evaluate("""() => localStorage.setItem('pal.recent', JSON.stringify([
      {val:'#1F77B4', label:'HEX', hex:'#1F77B4'},
      {val:'#FF7F0E', label:'HEX', hex:'#FF7F0E'}
    ]))""")
    page.reload()
    settle(page)
    page.evaluate("""() => {
      const b = document.querySelector('#recentList .rchip');
      b.focus();
      pushRecent({val:b.dataset.val, label:'HEX', hex:'#1F77B4'});
    }""")
    settle(page)
    af = page.evaluate("() => ({cls: document.activeElement.className, val: document.activeElement.dataset.val})")
    check("最近复制条重建后焦点回到同一条 chip",
          af["cls"] == "rchip" and af["val"] == "#1F77B4", repr(af))

    page.eval_on_selector("#curTone .fbtn[data-v='soft']", "e => e.click()")
    settle(page)
    page.evaluate("() => { const x = document.querySelector('#curActive button'); x.focus(); x.click(); }")
    settle(page)
    af = page.evaluate("""() => ({inTone: !!document.activeElement.closest('#curTone'),
      v: document.activeElement.dataset.v, on: document.activeElement.classList.contains('on')})""")
    check("撤销最后一枚条件 chip 后焦点回到该维度的「全部」按钮",
          af["inTone"] and af["v"] == "all" and af["on"], repr(af))

    page.eval_on_selector("#curTone .fbtn[data-v='soft']", "e => e.click()")
    settle(page)
    page.eval_on_selector("#fpClear", "e => e.click()")
    settle(page)
    active_id = page.evaluate("() => document.activeElement.id")
    check("「清空全部」后焦点转到当前作用域的第一个条件控件（按钮本身已隐藏）",
          # 注意：来源与场景两个下拉合并成「用途」一根轴后，控件 id 随之
          # #curSource → #curScope，断言跟的是控件而不是维度。
          active_id == "curScope", f"实得 {active_id!r}")
    page.close()

    # ===== 12：右键菜单的焦点归还 + 连续右键不被去重吞掉 =====
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page.goto(URL)
    settle(page)
    # ① 来源元素常是不可聚焦的子节点（色块 <i class="c">），
    #    对它 focus() 是空操作 → 焦点永久掉回 <body>。
    wait_scroll_idle(page)
    page.evaluate("""() => {
      const c = document.querySelector('#curGrid .pal .sw .c');
      const r = c.getBoundingClientRect();
      c.dispatchEvent(new MouseEvent('contextmenu', {bubbles:true, cancelable:true,
          clientX:r.left+2, clientY:r.top+2}));
    }""")
    settle(page)
    check("右键色块弹出复制菜单",
          page.evaluate("!document.getElementById('ctxMenu').hidden"))
    page.keyboard.press("Escape")
    settle(page)
    af = page.evaluate("""() => {
      const a = document.activeElement;
      return {tag: a ? a.tagName : '', cls: a ? a.className : ''};
    }""")
    check("右键菜单关闭后焦点回到色板卡（不是 <body>）",
          af["tag"] != "BODY" and "pal" in af["cls"], repr(af))
    # ② 菜单开着时右键**另一个**色块：菜单要跟着换。
    #    去重只该压住同一目标的补发；来源元素若换成可聚焦祖先，
    #    祖先 contains 新目标 → 第二个色块被吞。
    two = page.evaluate("""() => {
      const cs = document.querySelectorAll('#curGrid .pal .sw .c');
      if (cs.length < 2) return null;
      const fire = el => {
        const r = el.getBoundingClientRect();
        el.dispatchEvent(new MouseEvent('contextmenu', {bubbles:true, cancelable:true,
            clientX:r.left+2, clientY:r.top+2}));
      };
      fire(cs[0]);
      fire(cs[1]);
      const b = [...document.querySelectorAll('#ctxMenu button')]
        .find(x => x.textContent.includes('复制 HEX'));
      const hint = b ? (b.querySelector('.ch') ? b.querySelector('.ch').textContent : '') : '';
      return {h0: cs[0].dataset.hex, h1: cs[1].dataset.hex, hint};
    }""")
    check("菜单开着时右键另一个色块 → 菜单换成那一个色（去重不误吞）",
          two is not None and two["hint"].upper() == two["h1"].upper()
          and two["hint"].upper() != two["h0"].upper(), repr(two))
    page.keyboard.press("Escape")
    settle(page)
    page.close()

    # ===== 12b：导出 PNG 的底色 / 单色饼图 / 透明图取色 =====
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page.goto(URL)
    settle(page)
    # ① 导出的 PNG：查序列化后第一个 rect 的 fill（采样画布像素不可靠——
    #    坐标轴 / 面板可能正好盖住那个点），且必须在**深色主题**下验：
    #    浅色主题里图表底色本来就是纸白，「替换前 ≠ 纸白」的前提不成立。写死偏好再刷新。
    page.evaluate("localStorage.setItem('pal.theme', JSON.stringify('dark'))")
    page.reload()
    settle(page)
    px = page.evaluate("""() => {
      const svg = document.querySelector('#caseA svg');
      const xml = new XMLSerializer().serializeToString(svg);
      const raw = xml.match(/<rect\\b[^>]*\\bfill="([^"]*)"/);
      return {before: raw ? raw[1] : null, paper: paperColor(),
              theme: document.documentElement.dataset.theme};
    }""")
    # 注意：期望值必须独立，不能自己把站点导出代码里那次 replace 施加一遍
    # 再断言「替换后 == 纸白」——那样站点的导出路径从未被执行，改回去照样通过。
    # 所以两头守：① SVG 自铺的那层底色确实不是纸白；② 站点导出代码里确实有那次替换。
    check("导出的 PNG 底色是纸白：SVG 自铺的那层底色本来就不是纸白（确实有东西要替换）",
          px["theme"] == "dark" and px["before"] is not None
          and px["before"].upper() != px["paper"].upper(), repr(px))
    export_src = (ROOT / "assets" / "js" / "08-overlays.js").read_text(encoding="utf-8")
    fixed_line = [l for l in export_src.split("\n")
                  if "paperColor()" in l and "<rect" in l and "replace(" in l]
    check("导出的 PNG 底色是纸白：站点导出代码里确实把首层 rect 换成纸白",
          bool(fixed_line),
          "08-overlays.js 的 downloadSvgPng 里找不到那行替换")
    # ② 单色色板的饼图：两个半环的内点必须各在自己那一侧。
    geo = page.evaluate("""() => {
      const s = demoSvg('pie', ['#1F77B4'], '单色测试', 'palette');
      const paths = [...s.matchAll(/<path d="([^"]+)"/g)].map(m => m[1]);
      const inner = paths.map(d => {
        const m = d.match(/L(-?[\\d.]+) (-?[\\d.]+)/);
        return m ? Number(m[1]) : null;
      });
      return {n: paths.length, inner};
    }""")
    check("单色饼图：右半环接右侧内点、左半环接左侧内点",
          geo["n"] >= 2 and geo["inner"][0] is not None and geo["inner"][1] is not None
          and geo["inner"][0] > geo["inner"][1], repr(geo))
    # ③ 全透明 PNG：铺白底再画图会让每个像素的 alpha 变成 255，
    #    透明像素跳不掉，全透明图被当成纯白图报「#FFFFFF 100%」。
    png_b64 = base64.b64encode(_solid_png(4, 4, (255, 255, 255, 0))).decode()
    page.evaluate("""async (b64) => {
      const res = await fetch('data:image/png;base64,' + b64);
      const blob = await res.blob();
      const file = new File([blob], 't.png', {type: 'image/png'});
      const dt = new DataTransfer(); dt.items.add(file);
      const input = document.querySelector('#pickFile');
      input.files = dt.files;
      input.dispatchEvent(new Event('change', {bubbles: true}));
    }""", png_b64)
    settle(page)
    toast = page.evaluate("(document.querySelector('#toast')||{}).textContent || ''")
    check("全透明图片提示「没有可见像素」（不再报纯白 100%）",
          "可见像素" in toast, toast)
    page.close()

    # ===== 12c：分隔条比例不该有 6px 偏置 + 模态锁背景滚动 =====
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.goto(URL)
    settle(page)
    off = page.evaluate("""() => {
      const layout = document.querySelector('#appLayout');
      const sp = document.querySelector('#splitter');
      const r = layout.getBoundingClientRect();
      const s = sp.getBoundingClientRect();
      const center = s.left + s.width / 2;
      const w = r.width - 12;
      return {before: parseFloat(sp.getAttribute('aria-valuenow')),
              pct: ((r.right - center - 6) / w) * 100};
    }""")
    check("抓分隔条正中心时比例不变（偏 6px 就是错的）",
          abs(off["pct"] - off["before"]) < 0.6, repr(off))
    # 模态浮层开着时，滚轮不能把背景页面滚走。
    page.evaluate("openSimilar('#1F77B4', 'x')")
    settle(page)
    locked_cls = page.evaluate("document.body.classList.contains('modal-open')")
    page.mouse.move(1200, 400)
    page.mouse.wheel(0, 600)
    settle(page)
    y_locked = page.evaluate("window.scrollY")
    page.evaluate("closeSimilar()")
    settle(page)
    page.mouse.wheel(0, 600)
    settle(page)
    y_free = page.evaluate("window.scrollY")
    check("浮层开着时滚轮滚不动背景（浮层不是滚动容器）",
          locked_cls and y_locked == 0, repr((locked_cls, y_locked)))
    check("浮层关掉后滚轮恢复正常", y_free > 0, repr(y_free))
    page.close()

    # ===== 12d：面板上看得见的分面词要能搜到 =====
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page.goto(URL)
    settle(page)

    def _search(word, tab):
        page.evaluate(f"setContent('{tab}')")
        settle(page)
        page.evaluate("""(w) => {
          const inp = document.querySelector('#curSearch');
          inp.value = w; inp.dispatchEvent(new Event('input'));
        }""", word)
        page.wait_for_timeout(300)   # 搜索有 250ms 防抖
        n = page.evaluate("""() => {
          const sec = document.querySelector('#tab-' + contentType);
          return sec ? sec.querySelectorAll('.pal,.chip,.cmb').length : 0;
        }""")
        page.evaluate("""() => {
          const inp = document.querySelector('#curSearch');
          inp.value = ''; inp.dispatchEvent(new Event('input'));
        }""")
        page.wait_for_timeout(300)   # 搜索有 250ms 防抖
        return n

    for word, tab in (("现代", "pal"), ("11 色", "pal"), ("浅色", "color")):
        n = _search(word, tab)
        check(f"搜「{word}」有命中（{tab} 页：面板上写着的字必须能搜到）", n >= 1, n)
    # HEX 不带 '#' 也算「完全命中」（否则真正的 red 会被 dark red 挤到后面）。
    rank = page.evaluate("""() => {
      const it = CFG_COLOR.items.find(x => x.hex.toUpperCase() === '#FF0000');
      return it ? {a: colorSearchRank(it, 'ff0000'), b: colorSearchRank(it, '#ff0000')} : null;
    }""")
    check("HEX 不带 '#' 也是完全命中（rank 0）",
          rank is not None and rank["a"] == 0 and rank["b"] == 0, repr(rank))
    page.close()

    # ===== 12e：收藏视图空着时，出口不能把用户踢出收藏视图 =====
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page.goto(URL)
    settle(page)
    page.evaluate("() => localStorage.removeItem('pal.favs')")
    page.reload()
    settle(page)
    page.evaluate("setFavOnly(true)")
    settle(page)
    btn = page.evaluate("""() => {
      const b = document.querySelector('#curEmpty .eacts button');
      return b ? b.textContent : '';
    }""")
    check("收藏为空时的主按钮是「去色板页收藏」", "去色板页收藏" in btn, repr(btn))
    page.evaluate("""() => {
      const b = document.querySelector('#curEmpty .eacts button');
      if (b) b.click();
    }""")
    settle(page)
    still_fav = page.evaluate("curState.favOnly")
    check("点它跳到多色组合页（而不是把用户踢出收藏视图）",
          still_fav is False, repr(still_fav))
    page.close()

    # ===== 13：长内容的「复制代码」也要进最近复制条 =====
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page.goto(URL)
    settle(page)
    # 6 色板的 seaborn 代码 = 615 字，10 色板的 svg = 716 字，都超过 600 字上限。
    # 注意：写入端与读取端必须同一上限，否则「复制成功」却查不到。
    n = page.evaluate("""() => {
      const long = 'x'.repeat(1500);
      pushRecent({kind:'color', label:'长内容测试', val: long, hex:'#1F77B4'});
      return document.querySelector('#recentList').textContent.includes('长内容测试') ? 1 : 0;
    }""")
    check("超过 600 字的复制内容也进最近复制条（不被静默丢弃）", n == 1, f"实得 {n}")
    # 读盘端同一口径：超长的记录不该在刷新后凭空消失。
    page.reload()
    settle(page)
    n2 = page.evaluate("""() => {
      const t = document.querySelector('#recentList').textContent || '';
      return t.includes('长内容测试') ? 1 : 0;
    }""")
    check("超长记录刷新后仍在（写入端与读取端同一上限）", n2 == 1, f"实得 {n2}")
    page.close()

    # ===== 14：跨标签页收藏同步 =====
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    p1 = ctx.new_page()
    p1.goto(URL)
    settle(p1)
    p2 = ctx.new_page()
    p2.goto(URL)
    settle(p2)
    p2.evaluate("""() => { toggleColorFav('跨页测试色', '#123456'); }""")
    settle(p2)
    synced = p1.evaluate("""() => FAVS.some(x => x && x.hex === '#123456')""")
    check("另一标签页收藏的颜色同步到本页（不被旧快照覆写）", synced is True, f"实得 {synced!r}")
    p2.close()
    p1.close()
    ctx.close()


    # ===== 19：缺一个元素不许把整页带崩 =====
    # 顶层抛出的异常会中断该文件后续语句：init() 排在顶层绑定之后，一处 TypeError
    # 就让结果区永远不渲染；删掉「类型」按钮后仍须渲染出库里全部色板（条数不写死）。
    src_html = (ROOT / "index.html").read_text(encoding="utf-8")
    probe_id = "resTypeBtn"
    check(f"（前提）被删掉的元素 id=\"{probe_id}\" 还在 index.html 里（改名了请更新本用例）",
          f'id="{probe_id}"' in src_html)
    m = re.search(r'<button[^>]*id="' + probe_id + r'"[^>]*>.*?</button>', src_html, re.S)
    if m:
        # 副本放在仓库根目录：相对路径（assets/…、data.js）照样解析得到，
        # 与 index.html 同级时一切照旧——测的只是「少了一个元素」。
        tmp_html = ROOT / ".tmp_missing_elem.html"
        tmp_html.write_text(src_html[:m.start()] + src_html[m.end():], encoding="utf-8")
        try:
            p3 = browser.new_page(viewport={"width": 1280, "height": 900})
            errs3 = []
            p3.on("pageerror", lambda e: errs3.append(str(e)))
            p3.goto(tmp_html.as_uri())
            settle(p3)
            n3 = p3.evaluate("() => document.querySelectorAll('#curGrid .pal').length")
            want3 = p3.evaluate("() => PAL_INDEX.length")
            check("缺一个顶层绑定的元素时，结果区仍渲染出库里全部色板",
                  n3 == want3 and want3 > 0, f"实得 {n3}，库里 {want3}")
            check("缺元素时页面没有 JS 报错（顶层绑定不许抛错）",
                  not errs3, "; ".join(errs3[:2]))
            p3.close()
        finally:
            if tmp_html.exists():
                tmp_html.unlink()

    # ===== 19b：把上面那一条推广到每一个元素 =====
    # 把 index.html 里的元素逐个删一遍，每删一个都要求页面不抛 JS 错；结果区是否
    # 渲染只对上面那个用例断言：有些元素删掉后该走「出空态」那条路。
    def _strip_any(src, elem_id):
        """删掉一个元素（连它的开闭标签一起），认不出就返回 None。"""
        eid = elem_id.lstrip('#')
        m2 = re.search(r'<([a-zA-Z0-9]+)[^>]*\bid="' + re.escape(eid) + r'"[^>]*>', src)
        if not m2:
            return None
        tag = m2.group(1)
        depth, i = 1, m2.end()
        open_re = re.compile(r'<' + tag + r'\b', re.I)
        close_re = re.compile(r'</' + tag + r'>', re.I)
        while depth > 0 and i < len(src):
            mo = open_re.search(src, i)
            mc = close_re.search(src, i)
            if mc is None:
                break
            if mo and mo.start() < mc.start():
                depth += 1
                i = mo.end()
                continue
            depth -= 1
            i = mc.end()
        return src[:m2.start()] + src[i:]

    # 只删**页面自己写的**元素（index.html 里有的）。
    # 脚本动态创建的（#fvRamps / #simTargetName / #zoomFigA 等）删不掉，
    # 也不该删——它们本来就不在 HTML 里。
    html_ids = set(re.findall(r'\bid="([^"]+)"', src_html))
    bad_missing = []
    checked_missing = 0
    leftover_x = []
    for idx_x, eid in enumerate(sorted(html_ids)):
        # <html> / <body> 这类骨架元素删不得（删了页面根本没法加载）
        if eid in ("html", "body", "head"):
            continue
        stripped_x = _strip_any(src_html, eid)
        if stripped_x is None or stripped_x == src_html:
            continue
        # 每个元素用**自己的**临时文件名：Windows 上 Chromium 关闭页面后仍可能占着
        # 文件句柄，复用同一名字会让下一轮 write_text / unlink 抛 PermissionError。
        tmp_x = ROOT / f".tmp_missing_each_{idx_x}.html"
        tmp_x.write_text(stripped_x, encoding="utf-8")
        px = None
        try:
            px = browser.new_page(viewport={"width": 1280, "height": 900})
            errs_x = []
            px.on("pageerror", lambda e, acc=errs_x: acc.append(str(e)))
            px.goto(tmp_x.as_uri())
            settle(px)
            checked_missing += 1
            if errs_x:
                bad_missing.append("#" + eid + " → " + errs_x[0].splitlines()[0][:80])
        finally:
            if px is not None:
                try:
                    px.close()
                except Exception:
                    pass
            # 注意：清理失败不能让测试崩掉，残留文件留到最后统一扫并在结尾报出。
            # 测试的结论该由「页面有没有抛 JS 错」决定，而不是由文件锁决定。
            try:
                if tmp_x.exists():
                    tmp_x.unlink()
            except OSError:
                leftover_x.append(tmp_x)
    # 收尾：再试一次删掉刚才被短暂占用的文件
    for tmp_x in leftover_x:
        try:
            if tmp_x.exists():
                tmp_x.unlink()
        except OSError:
            pass
    check(f"逐个删掉页面里的元素（{checked_missing} 个）都不抛 JS 错",
          not bad_missing,
          "；".join(bad_missing[:3]))
    if leftover_x:
        print(f"  （提示：{len(leftover_x)} 个临时 HTML 因 Windows 文件锁未能删除，"
              f"可手工删掉 .tmp_missing_each_*.html）")

    # ===== 20：容器/按钮缺失时，结果区不许「一片空白 + 错的条数」 =====
    # 缺 #grWrap / #colGroups / #curGrid → 引擎构造抛错 → 结果区空白、计数留着上一页的条数；
    # 缺 #cvdSafeBtn → syncFilterButtons 裸取抛错 → 徽标、条件条、空态、计数全不更新。
    def _strip_html(src, elem_id):
        """从 HTML 源码里挖掉一个元素（连它的开闭标签一起）。"""
        eid = elem_id.lstrip('#')
        m2 = re.search(r'<([a-zA-Z0-9]+)[^>]*id="' + eid + r'"[^>]*>', src)
        if not m2:
            return None
        tag = m2.group(1)
        # 找配对的闭合标签：同一层级的 </tag>（含嵌套时用计数）
        depth, i = 1, m2.end()
        open_re = re.compile(r'<' + tag + r'\b', re.I)
        close_re = re.compile(r'</' + tag + r'>', re.I)
        while depth > 0 and i < len(src):
            mo = open_re.search(src, i)
            mc = close_re.search(src, i)
            if mc is None:
                break
            if mo and mo.start() < mc.start():
                depth += 1
                i = mo.end()
                continue
            depth -= 1
            i = mc.end()
        return src[:m2.start()] + src[i:]

    degraded_cases = [
        ("#grWrap", "ramp", "#tab-ramp", "条"),
        ("#colGroups", "color", "#tab-color", "种颜色"),
        ("#curGrid", "pal", "#tab-pal", "组"),
    ]
    for elem_id, ctype, tab_sel, unit in degraded_cases:
        stripped = _strip_html(src_html, elem_id)
        if stripped is None:
            check(f"（前提）index.html 里还有 {elem_id}（改名了请更新本用例）", False)
            continue
        tmp2 = ROOT / ".tmp_missing_container.html"
        tmp2.write_text(stripped, encoding="utf-8")
        try:
            p4 = browser.new_page(viewport={"width": 1280, "height": 900})
            errs4 = []
            p4.on("pageerror", lambda e: errs4.append(str(e)))
            p4.goto(tmp2.as_uri())
            settle(p4)
            try:
                p4.evaluate(f"() => activateTab('{ctype}')")
            except Exception as ex:
                # 页面里的异常会让 evaluate 抛出来——记下来当成一条 JS 报错，
                # 别让整个用例崩掉（崩掉看不出是哪一条不对）。
                errs4.append("activateTab 抛错：" + str(ex).splitlines()[0])
            settle(p4)
            cnt4 = p4.evaluate("() => (document.querySelector('#curCnt')||{}).textContent || ''")
            empty4 = p4.evaluate("() => { const e = document.querySelector('#curEmpty'); return !!(e && !e.hidden); }")
            check(f"缺 {elem_id} 时结果区不是空白（出空态）", empty4, f"空态可见={empty4}")
            check(f"缺 {elem_id} 时计数如实报 0（不是上一类型的条数）",
                  cnt4.strip().startswith("0"), f"实得 {cnt4!r}")
            check(f"缺 {elem_id} 时页面没有 JS 报错", not errs4, "; ".join(errs4[:2]))
            p4.close()
        finally:
            if tmp2.exists():
                tmp2.unlink()

    # #cvdSafeBtn 缺失：条件条与类型轴徽标仍要更新（那一处裸取不许打断同步）
    stripped2 = _strip_html(src_html, "cvdSafeBtn")
    if stripped2 is None:
        check("（前提）index.html 里还有 #cvdSafeBtn（改名了请更新本用例）", False)
    else:
        tmp3 = ROOT / ".tmp_missing_cvd.html"
        tmp3.write_text(stripped2, encoding="utf-8")
        try:
            p5 = browser.new_page(viewport={"width": 1280, "height": 900})
            errs5 = []
            p5.on("pageerror", lambda e: errs5.append(str(e)))
            p5.goto(tmp3.as_uri())
            settle(p5)
            try:
                p5.evaluate("() => activateTab('color')")
            except Exception as ex:
                errs5.append("activateTab 抛错：" + str(ex).splitlines()[0])
            settle(p5)
            cnt5 = p5.evaluate("() => (document.querySelector('#curCnt')||{}).textContent || ''")
            check("缺 #cvdSafeBtn 时页面没有 JS 报错", not errs5, "; ".join(errs5[:2]))
            check("缺 #cvdSafeBtn 时单色页照常出结果（计数不为空）",
                  bool(cnt5.strip()), f"实得 {cnt5!r}")
            p5.close()
        finally:
            if tmp3.exists():
                tmp3.unlink()

    # #curSearch 缺失 + 链接里带搜索词：那一行（$('#curSearch').value = q0）
    # 排在 init() 的三段 try/catch 之前，抛错 → init() 整体中断 → 结果区空白、没有空态、计数留着上一页的条数。
    # 只有链接里带 q= 才会走到那一行，所以这一段必须带 hash 打开。
    stripped3 = _strip_html(src_html, "curSearch")
    if stripped3 is None:
        check("（前提）index.html 里还有 #curSearch（改名了请更新本用例）", False)
    else:
        tmp4 = ROOT / ".tmp_missing_search.html"
        tmp4.write_text(stripped3, encoding="utf-8")
        try:
            p6 = browser.new_page(viewport={"width": 1280, "height": 900})
            errs6 = []
            p6.on("pageerror", lambda e: errs6.append(str(e)))
            p6.goto(tmp4.as_uri() + "#q=red")
            settle(p6)
            cnt6 = p6.evaluate("() => (document.querySelector('#curCnt')||{}).textContent || ''")
            empty6 = p6.evaluate("() => { const e = document.querySelector('#curEmpty'); return !!(e && !e.hidden); }")
            check("缺 #curSearch 且链接带搜索词时页面没有 JS 报错", not errs6, "; ".join(errs6[:2]))
            check("缺 #curSearch 且链接带搜索词时结果区不是空白（出空态或结果）",
                  empty6 or bool(cnt6.strip()),
                  f"空态可见={empty6} 计数={cnt6!r}")
            p6.close()
        finally:
            if tmp4.exists():
                tmp4.unlink()

    # ===== 21：预览面板少一个节点 → 其余部分照常渲染 =====
    # updateCase 里原本裸取 $('#demoName') 等六处：旧缓存的 index.html 少一个节点时
    # 整条渲染链抛错——面板整块空、setPreview 里的 writeHash 也断了（URL 不更新）。
    stripped4 = _strip_html(src_html, "demoName")
    if stripped4 is None:
        check("（前提）index.html 里还有 #demoName（改名了请更新本用例）", False)
    else:
        tmp5 = ROOT / ".tmp_missing_case.html"
        tmp5.write_text(stripped4, encoding="utf-8")
        try:
            p7 = browser.new_page(viewport={"width": 1280, "height": 900})
            errs7 = []
            p7.on("pageerror", lambda e: errs7.append(str(e)))
            p7.goto(tmp5.as_uri())
            settle(p7)
            p7.evaluate("() => { const c = document.querySelector('#curGrid .pal .sw .c'); if (c) c.click(); }")
            settle(p7)
            drew7 = p7.evaluate("() => { const s = document.querySelector('#caseA svg'); return !!(s && s.children.length); }")
            dots7 = p7.evaluate("() => { const d = document.querySelector('#demoDots'); return !!(d && d.children.length); }")
            hash7 = p7.evaluate("() => location.hash")
            check("缺 #demoName 时预览面板其余部分照常渲染（图与色点都出得来）",
                  drew7 and dots7, f"图={drew7} 色点={dots7}")
            check("缺 #demoName 时点卡片仍会更新 URL（渲染异常没打断 writeHash）",
                  ("pal=" in hash7 or "c=" in hash7), f"hash={hash7!r}")
            check("缺 #demoName 时页面没有 JS 报错", not errs7, "; ".join(errs7[:2]))
            p7.close()
        finally:
            if tmp5.exists():
                tmp5.unlink()


def run(browser):
    """跑完本册的全部小节（浏览器由调用方开，共用同一个）。"""
    _sec_interact(browser)
    _sec_a11y(browser)
    _sec_regression(browser)


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            run(browser)
        finally:
            browser.close()
    report()


if __name__ == "__main__":
    main()
