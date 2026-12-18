#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""回归测试：守「一次局部故障被放大成整页坏掉」的那类问题。

运行：python tools/smoke_test_regression.py（需 playwright + chromium）

这类问题不会在日常改版里自然暴露，往往要等到有人手改了 localStorage、
或某条色值形态写错才发作，而发作时的表现（整页空白）比病因更难查。
所以每一条都写成「输入 → 断言结果」，而不是「看看页面还在不在」。

覆盖：
  1. localStorage 被污染（pal.codeFmt = 原型链上的键）→ 页面仍要出结果区
  2. localStorage 里塞进 CSS 片段 → 不得原样进入 style 属性
  3. 色值形态 [名称, HEX] → 预览 / 代码生成 / 整组复制都不得抛错
  4. 视觉模拟进 URL → 分享链接能还原「对方看到的那张图」
  5. 会话临时色板（图片取色）不得写进 URL（刷新后必然查不到）
  6. prefers-contrast: more 在**深色**主题下也要生效
  7. 分隔条拖到 75% → 色阶网格不得横向溢出
  8. 横屏矮视口 → 侧栏外壳与吸顶结果条不得丢
  9. 色板卡片的名字不得被截断（库里每一张都不许）
 10. 收藏类型徽标：初次构建与进入收藏视图后都必须算上色阶
 11. 重绘销毁被聚焦的按钮后，焦点必须回到同组控件（最近复制 / 条件条 / 清空）
 12. 右键菜单：关掉后焦点回到**可聚焦的祖先**；菜单开着时右键另一个色块要跟着换
 13. 长内容的「复制代码」也要进最近复制条
 14. 跨标签页：另一页收藏的颜色要同步到本页
 15. 导出的 PNG 底色是纸白 / 单色饼图两个半环各接自己那侧 / 全透明图提示「没有可见像素」
 16. 分隔条比例不该有 6px 恒定偏置；模态浮层开着时滚轮滚不动背景
 17. 面板上看得见的分面词（风格 / 色数 / 明度）必须能搜到；HEX 不带 '#' 也算完全命中
 18. 收藏视图空着时，出口按钮不能把用户踢出收藏视图
 19. 顶层事件绑定不许把整页带崩（缺一个元素 → 结果区仍然要渲染出来）
"""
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

# 断言助手与失败清单共用一份（tools/assert_util.py）：九个冒烟脚本各抄一份
# check()，十份逐字相同的抄件迟早漂（改了一处的输出格式、另外八处没跟上，
# 于是同一个仓库里九份测试报告长得不一样）。
sys.path.insert(0, str(Path(__file__).resolve().parent))
from assert_util import FAILS as fails, check  # noqa: E402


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


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        # ===== 1 & 2：localStorage 被污染时页面仍要可用 =====
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(URL)
        page.wait_for_timeout(600)
        # 存的是 JSON 字符串（站点自己的写法），值取原型链上的键。
        page.evaluate("""localStorage.setItem('pal.codeFmt', JSON.stringify('toString'))""")
        page.reload()
        page.wait_for_timeout(900)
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
            page.wait_for_timeout(700)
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
        page.wait_for_timeout(700)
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
        page.wait_for_timeout(700)
        page.evaluate("""() => {
          // 模拟一条带名色值：[名称, HEX]
          regPal('__回归测试_带名色板', [['测试青', '#1188AA'], ['测试橙', '#AA7711']]);
          setPreview({kind:'palette', name:'__回归测试_带名色板',
                      colors:[['测试青','#1188AA'],['测试橙','#AA7711']]});
        }""")
        page.wait_for_timeout(500)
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
        page.wait_for_timeout(700)
        page.evaluate("""() => {
          document.querySelector('#visToggle button[data-v="deutan"]').click();
        }""")
        page.wait_for_timeout(600)
        h = page.evaluate("location.hash")
        check("视觉模拟写进 URL（分享链接能还原）", "vis=deutan" in h, h)
        page.reload()
        page.wait_for_timeout(800)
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
        page.wait_for_timeout(600)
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
        page.wait_for_timeout(600)
        page.evaluate("document.documentElement.dataset.theme='dark'")
        page.wait_for_timeout(300)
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
        page.wait_for_timeout(700)
        page.click('button[data-v="ramp"]')
        page.wait_for_timeout(800)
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
        page.wait_for_timeout(900)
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
            page.wait_for_timeout(900)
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
        page.wait_for_timeout(600)
        page.evaluate("""() => localStorage.setItem('pal.favs', JSON.stringify([
          '经典科研四色',
          {name:'胭脂紫', hex:'#30161C'},
          {name:'月白', hex:'#D6ECF0'},
          {cmap:'viridis'}
        ]))""")
        page.reload()
        page.wait_for_timeout(900)
        ramp_badge = page.evaluate("""() => {
          const b = document.querySelector('#fvKind .fbtn[data-v="ramp"] .fc');
          return b ? b.textContent.trim() : '';
        }""")
        check("初次构建的「收藏类型→色阶」徽标 = 1（不能回落成单色数 2）",
              ramp_badge == "1", f"实得 {ramp_badge!r}")
        page.eval_on_selector("#favOnlyBtn", "e => e.click()")
        page.wait_for_timeout(700)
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
        page.wait_for_timeout(700)
        page.evaluate("""() => localStorage.setItem('pal.recent', JSON.stringify([
          {val:'#1F77B4', label:'HEX', hex:'#1F77B4'},
          {val:'#FF7F0E', label:'HEX', hex:'#FF7F0E'}
        ]))""")
        page.reload()
        page.wait_for_timeout(800)
        page.evaluate("""() => {
          const b = document.querySelector('#recentList .rchip');
          b.focus();
          pushRecent({val:b.dataset.val, label:'HEX', hex:'#1F77B4'});
        }""")
        page.wait_for_timeout(300)
        af = page.evaluate("() => ({cls: document.activeElement.className, val: document.activeElement.dataset.val})")
        check("最近复制条重建后焦点回到同一条 chip",
              af["cls"] == "rchip" and af["val"] == "#1F77B4", repr(af))

        page.eval_on_selector("#curTone .fbtn[data-v='soft']", "e => e.click()")
        page.wait_for_timeout(600)
        page.evaluate("() => { const x = document.querySelector('#curActive button'); x.focus(); x.click(); }")
        page.wait_for_timeout(600)
        af = page.evaluate("""() => ({inTone: !!document.activeElement.closest('#curTone'),
          v: document.activeElement.dataset.v, on: document.activeElement.classList.contains('on')})""")
        check("撤销最后一枚条件 chip 后焦点回到该维度的「全部」按钮",
              af["inTone"] and af["v"] == "all" and af["on"], repr(af))

        page.eval_on_selector("#curTone .fbtn[data-v='soft']", "e => e.click()")
        page.wait_for_timeout(500)
        page.eval_on_selector("#fpClear", "e => e.click()")
        page.wait_for_timeout(600)
        active_id = page.evaluate("() => document.activeElement.id")
        check("「清空全部」后焦点转到当前作用域的第一个条件控件（按钮本身已隐藏）",
              # 注意：来源与场景两个下拉合并成「用途」一根轴后，控件 id 随之
              # #curSource → #curScope，断言跟的是控件而不是维度。
              active_id == "curScope", f"实得 {active_id!r}")
        page.close()

        # ===== 12：右键菜单的焦点归还 + 连续右键不被去重吞掉 =====
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(URL)
        page.wait_for_timeout(700)
        # ① 来源元素常是不可聚焦的子节点（色块 <i class="c">），
        #    对它 focus() 是空操作 → 焦点永久掉回 <body>。
        page.evaluate("""() => {
          const c = document.querySelector('#curGrid .pal .sw .c');
          const r = c.getBoundingClientRect();
          c.dispatchEvent(new MouseEvent('contextmenu', {bubbles:true, cancelable:true,
              clientX:r.left+2, clientY:r.top+2}));
        }""")
        page.wait_for_timeout(250)
        check("右键色块弹出复制菜单",
              page.evaluate("!document.getElementById('ctxMenu').hidden"))
        page.keyboard.press("Escape")
        page.wait_for_timeout(250)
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
        page.wait_for_timeout(200)
        page.close()

        # ===== 12b：导出 PNG 的底色 / 单色饼图 / 透明图取色 =====
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(URL)
        page.wait_for_timeout(700)
        # ① 导出的 PNG：查序列化后第一个 rect 的 fill（采样画布像素不可靠——
        #    坐标轴 / 面板可能正好盖住那个点），且必须在**深色主题**下验：
        #    浅色主题里图表底色本来就是纸白，「替换前 ≠ 纸白」的前提不成立。写死偏好再刷新。
        page.evaluate("localStorage.setItem('pal.theme', JSON.stringify('dark'))")
        page.reload()
        page.wait_for_timeout(700)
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
        page.wait_for_timeout(1200)
        toast = page.evaluate("(document.querySelector('#toast')||{}).textContent || ''")
        check("全透明图片提示「没有可见像素」（不再报纯白 100%）",
              "可见像素" in toast, toast)
        page.close()

        # ===== 12c：分隔条比例不该有 6px 偏置 + 模态锁背景滚动 =====
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(URL)
        page.wait_for_timeout(700)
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
        page.wait_for_timeout(300)
        locked_cls = page.evaluate("document.body.classList.contains('modal-open')")
        page.mouse.move(1200, 400)
        page.mouse.wheel(0, 600)
        page.wait_for_timeout(400)
        y_locked = page.evaluate("window.scrollY")
        page.evaluate("closeSimilar()")
        page.wait_for_timeout(300)
        page.mouse.wheel(0, 600)
        page.wait_for_timeout(400)
        y_free = page.evaluate("window.scrollY")
        check("浮层开着时滚轮滚不动背景（浮层不是滚动容器）",
              locked_cls and y_locked == 0, repr((locked_cls, y_locked)))
        check("浮层关掉后滚轮恢复正常", y_free > 0, repr(y_free))
        page.close()

        # ===== 12d：面板上看得见的分面词要能搜到 =====
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(URL)
        page.wait_for_timeout(700)

        def _search(word, tab):
            page.evaluate(f"setContent('{tab}')")
            page.wait_for_timeout(400)
            page.evaluate("""(w) => {
              const inp = document.querySelector('#curSearch');
              inp.value = w; inp.dispatchEvent(new Event('input'));
            }""", word)
            page.wait_for_timeout(700)
            n = page.evaluate("""() => {
              const sec = document.querySelector('#tab-' + contentType);
              return sec ? sec.querySelectorAll('.pal,.chip,.cmb').length : 0;
            }""")
            page.evaluate("""() => {
              const inp = document.querySelector('#curSearch');
              inp.value = ''; inp.dispatchEvent(new Event('input'));
            }""")
            page.wait_for_timeout(500)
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
        page.wait_for_timeout(600)
        page.evaluate("() => localStorage.removeItem('pal.favs')")
        page.reload()
        page.wait_for_timeout(800)
        page.evaluate("setFavOnly(true)")
        page.wait_for_timeout(600)
        btn = page.evaluate("""() => {
          const b = document.querySelector('#curEmpty .eacts button');
          return b ? b.textContent : '';
        }""")
        check("收藏为空时的主按钮是「去色板页收藏」", "去色板页收藏" in btn, repr(btn))
        page.evaluate("""() => {
          const b = document.querySelector('#curEmpty .eacts button');
          if (b) b.click();
        }""")
        page.wait_for_timeout(600)
        still_fav = page.evaluate("curState.favOnly")
        check("点它跳到多色组合页（而不是把用户踢出收藏视图）",
              still_fav is False, repr(still_fav))
        page.close()

        # ===== 13：长内容的「复制代码」也要进最近复制条 =====
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(URL)
        page.wait_for_timeout(700)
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
        page.wait_for_timeout(800)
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
        p1.wait_for_timeout(700)
        p2 = ctx.new_page()
        p2.goto(URL)
        p2.wait_for_timeout(700)
        p2.evaluate("""() => { toggleColorFav('跨页测试色', '#123456'); }""")
        p2.wait_for_timeout(900)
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
                p3.wait_for_timeout(1800)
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
                px.wait_for_timeout(900)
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
                p4.wait_for_timeout(1200)
                try:
                    p4.evaluate(f"() => activateTab('{ctype}')")
                except Exception as ex:
                    # 页面里的异常会让 evaluate 抛出来——记下来当成一条 JS 报错，
                    # 别让整个用例崩掉（崩掉看不出是哪一条不对）。
                    errs4.append("activateTab 抛错：" + str(ex).splitlines()[0])
                p4.wait_for_timeout(900)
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
                p5.wait_for_timeout(1500)
                try:
                    p5.evaluate("() => activateTab('color')")
                except Exception as ex:
                    errs5.append("activateTab 抛错：" + str(ex).splitlines()[0])
                p5.wait_for_timeout(900)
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
                p6.wait_for_timeout(1500)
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
                p7.wait_for_timeout(1200)
                p7.evaluate("() => { const c = document.querySelector('#curGrid .pal .sw .c'); if (c) c.click(); }")
                p7.wait_for_timeout(700)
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

        browser.close()

    print()
    if fails:
        print(f"✗ {len(fails)} 项未通过：")
        for f in fails:
            print("   -", f)
        sys.exit(1)
    print("全部通过")


if __name__ == "__main__":
    main()
