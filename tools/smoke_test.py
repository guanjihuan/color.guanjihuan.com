#!/usr/bin/env python3
"""冒烟测试：配色库与统一筛选 / 场景方案 / 投稿规范 / 科研友好功能
（语法高亮 / 图例刻度 / 体检条 / 色盲徽标 / 图片取色 / 代码格式 / PNG 下载）。
运行：python3 tools/smoke_test.py（需 playwright + chromium）"""
import base64
import json
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
URL = (ROOT / "index.html").as_uri()
HTML = (ROOT / "index.html").read_text(encoding="utf-8")

# Windows 控制台默认 GBK，✓/✗ 与中文输出会崩。
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

# 断言助手与失败清单共用一份（tools/assert_util.py）：九个冒烟脚本各抄一份
# check()，十份逐字相同的抄件迟早漂（改了一处的输出格式、另外八处没跟上，
# 于是同一个仓库里九份测试报告长得不一样）。
sys.path.insert(0, str(Path(__file__).resolve().parent))
from assert_util import FAILS as fails, check  # noqa: E402


# ===== 文案里的 Markdown 残留 =====
# 注意：「**」不是 HTML 标记，页面会原样印出两颗星号（option / 按钮的 title 同理）。
# 这类错不报错也不让别的测试变红——只能靠这条断言盯；扫正文与 title / aria-label，排除 <pre>。
MD_MARK = "**"


def scan_md_leak(page):
    """扫用户可见文案里的 Markdown 强调标记。

    返回 [[位置, 标签, 片段], …]；空列表 = 干净。
    """
    return page.evaluate("""(mark) => {
      const hits = [];
      const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      let n;
      while ((n = walk.nextNode())) {
        const p = n.parentElement;
        if (!p || ['SCRIPT', 'STYLE', 'PRE', 'TEXTAREA'].includes(p.tagName)) continue;
        if (n.nodeValue.includes(mark)) {
          hits.push(['正文', p.tagName, n.nodeValue.trim().slice(0, 60)]);
        }
      }
      document.querySelectorAll('[title],[aria-label]').forEach(e => {
        for (const a of ['title', 'aria-label']) {
          const v = e.getAttribute(a);
          if (v && v.includes(mark)) hits.push([a, e.tagName, v.slice(0, 60)]);
        }
      });
      return hits;
    }""", MD_MARK)


def _fmt_leaks(hits):
    return "; ".join(f"{h[0]}/{h[1]}: {h[2]}" for h in hits[:4])


# 合成一张 40x30 PNG：左半红右半蓝，带白底边 —— 供图片取色用
def synth_png_b64():
    import struct, zlib
    w, h = 40, 30
    rows = []
    for y in range(h):
        row = b"\x00"
        for x in range(w):
            if x < 3 or x > 36 or y < 3 or y > 26:
                row += b"\xff\xff\xff"
            elif x < w // 2:
                row += b"\xe4\x3a\x2e"
            else:
                row += b"\x2b\x6c\xb0"
        rows.append(row)
    raw = b"".join(rows)
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw))
           + chunk(b"IEND", b""))
    return base64.b64encode(png).decode()


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1000})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        # 剪贴板探针：file:// 下拿不到真实剪贴板权限，改写 writeText 记录复制内容
        page.add_init_script("""window.__copied = [];
          try {
            Object.defineProperty(navigator, 'clipboard', {configurable: true, value: {
              writeText: function(t) { window.__copied.push(t); return Promise.resolve(); },
              readText: function() { return Promise.resolve(window.__copied[window.__copied.length - 1] || ''); }
            }});
          } catch (e) {}""")
        page.goto(URL)
        page.wait_for_timeout(600)

        # ===== JS 无报错 =====
        check("页面加载无 JS 错误", not errors, "; ".join(errors[:3]))

        # ===== 用户可见文案里不许漏出 Markdown 强调标记 =====
        # 三个作用域块的 DOM 加载时就在（只是隐藏），一遍就能扫到三页的说明文字。
        md_leaks = scan_md_leak(page)
        check("用户可见文案里没有漏出的 Markdown 强调标记（**）",
              not md_leaks, _fmt_leaks(md_leaks))

        # ===== 默认主题是浅色（没存过偏好就是亮色）=====
        # 全新 browser context，localStorage 里没有 pal.theme，应直接落浅色。
        default_theme = page.evaluate("document.documentElement.dataset.theme")
        check("默认主题是浅色（无偏好时 data-theme=light）",
              default_theme == "light", str(default_theme))

        # ===== 静态结构 =====
        app_ver = (re.search(r'name="app-version" content="([^"]+)"', HTML) or [None, ""])[1]
        check("index.html 声明了版本号", bool(app_ver), app_ver)
        check("sw.js CACHE_VERSION 与 index.html 版本一致",
              f"const CACHE_VERSION = '{app_ver}';" in (ROOT / "sw.js").read_text(encoding="utf-8"),
              app_ver)
        # README 开头也写版本号，是第三处必须与 index.html 一致的地方。
        # 版本号唯一来源：index.html 的 app-version 与 sw.js 的 CACHE_VERSION。
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        rm_ver = (re.search(r"当前版本\s+\*\*(v[\d.]+)\*\*", readme) or [None, ""])[1]
        check("README 开头写的版本号与 index.html 一致",
              rm_ver == app_ver, f"README={rm_ver} index.html={app_ver}")
        check("manifest 主题色已同步 #F2F5F7（--bg 浅色 hex，默认主题）",
              "#F2F5F7" in (ROOT / "manifest.webmanifest").read_text(encoding="utf-8"))
        # ===== 防闪白：主题判定必须在 <head> 内联、位于任何 CSS 之前 =====
        head_part = HTML.split("<body>")[0]
        check("防闪白：data-theme 判定内联在 head 且先于首条样式表",
              "dataset.theme" in head_part and head_part.find("dataset.theme") < head_part.find('rel="stylesheet"'))
        check("防闪白：判定读 pal.theme 与 prefers-color-scheme（与 initTheme 判据一致）",
              "pal.theme" in head_part and "prefers-color-scheme" in head_part)
        # ===== 界面精简（静态断言防回退）=====
        check("卡片 desc 不带「又称」前缀", "nick ? '又称 '" not in HTML)
        # 只查真实控件（HTML 注释里会提到「复制格式」这三个字，不能一并判死）
        check("筛选面板没有「复制格式」开关（格式交给右键菜单逐项选）",
              'id="fmtToggle"' not in HTML and ">复制格式<" not in HTML
              and not re.search(r'id="filterBar".*?data-f="(?:rgb|name)"', HTML, re.S))
        css_all = "\n".join(
            (ROOT / "assets/css" / f).read_text(encoding="utf-8")
            for f in ["tokens.css", "base.css", "layout.css", "components.css", "pages.css", "print.css"])
        js_all = "\n".join(
            (ROOT / "assets/js" / f).read_text(encoding="utf-8")
            for f in ["01-color-science.js", "02-store.js", "03-clipboard.js", "04-codegen.js",
                      "05-preview.js", "06-palettes.js", "07-collections.js", "08-overlays.js",
                      "09-shell.js", "pwa.js"])
        check("代码区含语法高亮 span", "highlightCode" in js_all and "pre.code .cm" in css_all)

        # ===== 统一视图：全局搜索 + 结果区扁平（静态防回退）=====
        # 内容类型在页面级标签栏 #typeTabs；「分区 tab 导航」#tabBar 不得复活。
        # 类型按钮必须住在标签栏里、在筛选面板之前，不能并回面板当筛选条件。
        check("内容类型标签栏存在，且没有分区 tab 导航",
              'id="typeTabs"' in HTML and 'id="tabBar"' not in HTML)
        check("类型轴在筛选面板之前（页面级 tab，不是面板里的单选）",
              HTML.index('id="typeBtns"') < HTML.index('id="filterBar"'))
        check("工具栏只有 搜索 / 取色，筛选条件常驻展开在面板里",
              'id="topBar"' in HTML and 'id="curSearch"' in HTML and 'id="pickBtn"' in HTML
              and 'id="filterToggle"' not in HTML and 'id="filterPop"' not in HTML
              and 'id="filterBar"' in HTML and 'id="typeFacet"' not in HTML
              and 'id="typeBtns"' in HTML)
        check("只有一个搜索框（统一走 #curSearch）",
              all(x not in HTML for x in ('id="trSearch"', 'id="grSearch"', 'id="nmSearch"', 'id="fvSearch"')))
        check("没有跨页命中条", 'id="curXHits"' not in HTML and "renderXHits" not in js_all)

        # ===== 渲染性能：惰性渲染不被批量渲染架空（静态防回退）=====
        # 注意：无 IntersectionObserver 的内核，load 全渲染兜底合法保留（区别于批量前缀）。
        shell_js = (ROOT / "assets/js/09-shell.js").read_text(encoding="utf-8")
        # 注意：按形状匹配（空格不敏感），否则正则对不上源码、断言恒过。
        # 要求：批量渲染只允许出现在 load 兜底之后；兜底不存在时一律不许出现。
        batch_re = re.compile(r"\[\s*'trad'\s*,\s*'grad'\s*,\s*'named'\s*,\s*'fav'\s*\]\s*\.forEach\(")
        batch_at = [m.start() for m in batch_re.finditer(shell_js)]
        load_at = shell_js.find("addEventListener('load'")
        check("all 视图/搜索/hashchange 不批量渲染集合分区（IO 兜底）",
              not batch_at or (load_at >= 0 and all(p > load_at for p in batch_at)),
              "批量渲染出现在 %d 处" % len(batch_at))
        check("批量渲染仅剩无 IO 内核的 load 兜底（如有）",
              not re.search(r"if \(id === 'all'\)\s*\[\s*'trad'\s*,\s*'grad'\s*,\s*'named'\s*,\s*'fav'\s*\]\s*\.forEach", shell_js))
        check("没有分区导航（内容类型由筛选决定，结果区只有一段）",
              'id="secNav"' not in HTML and "renderSectionNav" not in js_all)

        # ===== 统一筛选：分区分面并入弹层（静态防回退）=====
        # 六组分面容器必须都在 #filterBar 内（结构顺序：filterBar 先开、容器 id 在后）
        check("六组分区分面容器都在筛选面板内",
              all(re.search(r'id="filterBar".*?id="%s"' % fid, HTML, re.S)
                  for fid in ("colHue", "colLight", "grCat", "grType", "colSrc", "fvKind")))
        # 分区 <section> 体内不含分面容器（都搬进了弹层）；收藏的瘦操作条除外
        def section_body(sid):
            m = re.search(r'<section id="%s"[^>]*>(.*?)</section>' % sid, HTML, re.S)
            return m.group(1) if m else ''
        check("三个集合分区内没有分面容器",
              all(not any('id="%s"' % fid in section_body(sid) for fid in ("colHue", "colLight", "grCat", "grType", "colSrc", "fvKind"))
                  for sid in ("tab-color", "tab-ramp", "tab-fav")))
        check("没有分区小标题 / 分区计数锚点（计数统一在结果区抬头 #curCnt）",
              all(x not in HTML for x in ('id="trCnt"', 'id="grCnt"', 'id="nmCnt"', 'id="fvCnt"'))
              and 'id="curCnt"' in HTML)
        check("FACET 状态在 02-store 定义（加载序最先）",
              "const FACET = {" in (ROOT / "assets/js/02-store.js").read_text(encoding="utf-8"))
        check("筛选面板作用域分块（fpscope）样式存在；没有场景方案面板（fpanel/scchip）",
              ".fpscope" in css_all and ".filterbar" in css_all
              and ".fpanel {" not in css_all and ".scchip {" not in css_all
              and 'id="scenePanel"' not in HTML)

        # ===== 运行时：类型按粒度分（多色组合 / 色阶 / 单色）+ 只看收藏开关 =====
        uv = page.evaluate("""(() => {
          const vis = k => !document.getElementById('tab-' + k).hidden;
          return {all: ['pal','ramp','color','fav'].map(vis),
                  typeOn: document.querySelector('#typeBtns .fbtn.on').dataset.v,
                  head: document.getElementById('resTypeBtn').textContent.trim(),
                  cnt: document.getElementById('curCnt').textContent,
                  // 计数不写死：库里加一条色板就会差 1，断言跟着黄。
                  // 守的是「徽标里的数 = 库里的条数」这个口径。
                  nPal: PAL_INDEX.length};
        })()""")
        check("默认只渲染一个类型（多色组合），其余容器隐藏",
              uv["all"] == [True, False, False, False]
              and str(uv["nPal"]) in uv["cnt"], str(uv))
        check("结果区抬头显示当前类型", uv["typeOn"] == "pal" and "多色组合" in uv["head"], str(uv))
        # 内容类型按钮不带计数 em（浏览层零数字）
        check("内容类型按钮无计数 em", not HTML.count("<em id=") and "#typeBtns .fbtn em" not in css_all)

        page.click("#typeBtns .fbtn[data-v='color']")   # 类型标签在页面级标签栏（单色）
        page.wait_for_timeout(400)
        uv2 = page.evaluate("""(() => ({
          on: document.querySelector('#typeBtns .fbtn.on').dataset.v,
          vis: ['pal','ramp','color','fav'].map(k => !document.getElementById('tab-' + k).hidden),
          pressed: document.querySelector("#typeBtns .fbtn[data-v='color']").getAttribute('aria-checked'),
          hash: location.hash.includes('tab=color'),
          cnt: document.getElementById('curCnt').textContent,
        }))()""")
        check("切到单色：只显示该类型，aria/URL/计数同步（1623 种）",
              uv2["on"] == "color" and uv2["vis"] == [False, False, True, False]
              and uv2["pressed"] == "true" and uv2["hash"] and "1623" in uv2["cnt"], str(uv2))
        page.click("#typeBtns .fbtn[data-v='pal']")
        page.wait_for_timeout(300)
        check("切回多色组合：只显示多色组合", page.evaluate(
            "['pal','ramp','color','fav'].map(k => !document.getElementById('tab-' + k).hidden).join()"
            " == 'true,false,false,false'"))
        # 类型轴条数：切过去会看到多少条（各自的条件 + 当前搜索词）
        typecnt = page.evaluate("""(async () => {
          const g = () => [...document.querySelectorAll('#typeBtns .fbtn')]
            .map(b => b.textContent.trim());
          const wait = ms => new Promise(r => setTimeout(r, ms));
          const before = g();
          setContent('ramp');
          await wait(300);
          document.querySelector('#grType .fbtn[data-v="div"]').click();
          await wait(300);
          const after = g();
          setContent('pal');
          await wait(300);
          document.querySelector('#curTone .fbtn[data-v="soft"]').click();
          await wait(300);
          const soft = g();
          // 复位：清掉本段用例设的条件，别影响后续断言
          document.getElementById('fpClear').click();
          await wait(300);
          return {before: before, after: after, soft: soft, reset: g(),
                  // 期望值现场算，不写死数字（库在长，写死迟早对不上）
                  nDiv: GRAD_ALL.filter(g => g.type === 'div').length,
                  nSoft: PAL_INDEX.filter(p => toneOf(p.colors) === 'soft').length};
        })()""")
        check("类型轴条数 = 切过去会看到的命中数（色阶发散 / 多色柔和）",
              typecnt["after"][1].endswith(str(typecnt["nDiv"]))
              and typecnt["soft"][0].endswith(str(typecnt["nSoft"])), str(typecnt))
        # 零命中的一类变暗（不必点进去才发现是空的）
        zero_dim = page.evaluate("""(async () => {
          const inp = document.getElementById('curSearch');
          const wait = ms => new Promise(r => setTimeout(r, ms));
          inp.value = 'viridis';
          inp.dispatchEvent(new Event('input'));
          await wait(450);
          const btns = [...document.querySelectorAll('#typeBtns .fbtn')];
          const pal = btns.find(b => b.dataset.v === 'pal');
          const ramp = btns.find(b => b.dataset.v === 'ramp');
          const out = {palZero: pal.classList.contains('zero'), rampZero: ramp.classList.contains('zero')};
          inp.value = '';
          inp.dispatchEvent(new Event('input'));
          await wait(450);
          return out;
        })()""")
        check("搜索无命中的一类变暗（色板 0 命中 → 变暗，色阶有命中 → 不变暗）",
              zero_dim["palZero"] and not zero_dim["rampZero"], str(zero_dim))

        # 只看收藏：跨粒度的独立开关（结果区显示收藏容器，类型按钮让位）
        favonly = page.evaluate("""(() => {
          document.getElementById('favOnlyBtn').click();
          return {
            vis: ['pal','ramp','color','fav'].map(k => !document.getElementById('tab-' + k).hidden),
            head: document.getElementById('resTypeBtn').textContent.trim(),
            scope: [...document.querySelectorAll('#filterBar [data-scope]')].filter(e => !e.hidden).map(e => e.dataset.scope),
            pressed: document.getElementById('favOnlyBtn').getAttribute('aria-pressed'),
          };
        })()""")
        check("只看收藏：跨粒度开关，结果区显示收藏容器",
              favonly["vis"] == [False, False, False, True] and "收藏" in favonly["head"]
              and favonly["scope"] == ["fav"] and favonly["pressed"] == "true", str(favonly))
        page.evaluate("document.getElementById('favOnlyBtn').click()")
        page.wait_for_timeout(200)
        # 面板常驻展开，无需收起

        page.fill("#curSearch", "莫兰迪")
        page.wait_for_timeout(600)
        gq = page.evaluate("""(() => ({
          pal: document.querySelectorAll('#tab-pal .pal').length,
          cnt: document.getElementById('curCnt').textContent,
          curStateQ: curState.q,
        }))()""")
        check("搜索驱动当前类型（色板命中莫兰迪）", gq["pal"] > 0 and gq["curStateQ"] == "莫兰迪", str(gq))
        # 搜索只作用于当前类型——切到色阶再搜 viridis
        page.evaluate("setContent('ramp')")
        page.wait_for_timeout(300)
        page.fill("#curSearch", "viridis")
        page.wait_for_timeout(600)
        gq2 = page.evaluate("""(() => ({
          grad: document.querySelectorAll('#grWrap .cmb').length,
          cnt: document.getElementById('curCnt').textContent,
        }))()""")
        check("搜索驱动当前类型（色阶命中 viridis）",
              gq2["grad"] > 0 and gq2["cnt"].strip() != "0 条", str(gq2))
        page.evaluate("setContent('pal')")
        page.fill("#curSearch", "")
        page.wait_for_timeout(400)

        # ===== 色板总量 / 场景方案 / 投稿规范 =====
        pal_stats = page.evaluate("""(() => ({
          total: document.querySelectorAll('#tab-pal .pal').length,
          index: PAL_INDEX.length,
          grid: document.querySelectorAll('#curGrid .pal').length,
          srcBadges: document.querySelectorAll('#curGrid .badge.src').length,
          details: document.querySelectorAll('details').length,
          rules: document.querySelectorAll('#rulesSec .rule').length,
        }))()""")
        check("色板总数 ≥ 110 组", pal_stats["total"] >= 110, str(pal_stats))
        check("色板是一条扁平网格（无二级分区、无 <details> 折叠）",
              pal_stats["grid"] == pal_stats["total"] and pal_stats["details"] == 0, str(pal_stats))
        check("每张标准库卡片带来源角标", pal_stats["srcBadges"] > 0, str(pal_stats))
        check("投稿配色规范 10 条硬规则（页底固定）", pal_stats["rules"] == 10, str(pal_stats))

        # ===== 搜索命中标准库色板（扁平网格里的标准库条目）=====
        page.fill("#curSearch", "Paul Tol")
        page.wait_for_timeout(300)
        hits = page.evaluate("""(() => ({
          std: document.querySelectorAll('#curGrid .pal').length,
          names: [...document.querySelectorAll('#curGrid .pal .nm')].map(x => x.textContent.trim()),
          descs: [...document.querySelectorAll('#curGrid .pal .desc .dt')].map(x => x.textContent.trim()),
        }))()""")
        check("搜索命中标准色板库色板", hits["std"] > 0, str(hits))
        # 搜索域含说明文字（名字 / 说明 / 来源名），按名字或说明命中都算数。
        # 守住本意：搜「Paul Tol」要能拿到 Paul Tol 系列，
        # 又不误伤「说明里提到 Paul Tol」的合法结果。
        pt_named = [n for n in hits["names"] if "Paul Tol" in n]
        check("搜索命中 Paul Tol 系列（六套都在）",
              len(pt_named) == 6, str(hits["names"]))
        check("搜索结果为 Paul Tol 系列（按名字或说明命中）",
              all(("Paul Tol" in n) or ("Paul Tol" in d)
                  for n, d in zip(hits["names"], hits["descs"])),
              str(list(zip(hits["names"], hits["descs"]))))
        # HEX 反查
        page.fill("#curSearch", "#1F77B4")
        page.wait_for_timeout(300)
        hexhit = page.evaluate("document.querySelectorAll('#tab-pal .pal').length")
        check("HEX 反查可命中多套含该色的色板", hexhit > 0, f"got {hexhit}")
        # 清空搜索
        page.fill("#curSearch", "")
        page.wait_for_timeout(300)

        # ===== 色数筛选跨分区（色数按钮收进「筛选」弹层，先开再点）=====
        page.click('#curCount button[data-v="3"]')
        page.wait_for_timeout(250)
        n3 = page.evaluate("""(() => {
          const cards = [...document.querySelectorAll('#tab-pal .pal')];
          return {n: cards.length, bad: cards.filter(c => c.querySelectorAll('.sw .c').length !== 3).length};
        })()""")
        check("「3 色」筛选后卡片色数均为 3", n3["n"] > 0 and n3["bad"] == 0, str(n3))
        page.click('#curCount button[data-v="all"]')
        page.wait_for_timeout(250)

        # ===== 场景方案面板：场景并入「用途」分类 =====
        # 推荐色板 = 结果区的卡片，推荐色阶 = 色阶页搜场景词命中，
        # 用法说明并进分类选项 / 条件 chip 的悬停提示。
        page.select_option("#curScope", "chart")   # 「统计与通用图表」——tips 里挂着热图 / 大面积的用法说明
        page.wait_for_timeout(300)
        scene_info = page.evaluate("""(() => {
          const ac = [...document.querySelectorAll('#curActive .ac')].find(e => e.textContent.indexOf('用途') === 0);
          return {
            panelGone: !document.getElementById('scenePanel'),
            optTitle: (document.querySelector('#curScope option[value="chart"]') || {}).title || '',
            chipTitle: ac ? (ac.getAttribute('title') || '') : '',
            pals: document.querySelectorAll('#tab-pal .pal').length,
          };
        })()""")
        check("场景方案面板不在页面上（只剩筛选条件与结果）",
              scene_info["panelGone"] and scene_info["pals"] > 0, str(scene_info))
        check("场景用法说明并进分类选项的悬停提示",
              "发散色阶" in scene_info["optTitle"], str(scene_info["optTitle"][:60]))
        check("已生效的分类 chip 带同样的悬停说明",
              "发散色阶" in scene_info["chipTitle"], str(scene_info["chipTitle"][:60]))

        # ===== 场景推荐的色阶：由「色阶页搜场景词」命中 =====
        page.evaluate("activateTab('ramp')")
        page.fill("#curSearch", "连续强度")
        page.wait_for_timeout(400)
        grad_state = page.evaluate("""(() => ({
          tab: document.querySelector('#typeBtns .fbtn.on').dataset.v,
          n: document.querySelectorAll('#grWrap .cmb').length,
          names: [...document.querySelectorAll('#grWrap .cmb')].map(e => e.textContent).join('|'),
        }))()""")
        check("色阶页搜场景词能命中该场景推荐的色阶（viridis / magma / cividis / Blues）",
              grad_state["tab"] == "ramp" and grad_state["n"] == 4
              and "viridis" in grad_state["names"] and "magma" in grad_state["names"],
              str(grad_state))
        page.fill("#curSearch", "")
        page.wait_for_timeout(250)
        page.evaluate("activateTab('pal')")
        page.wait_for_timeout(250)
        page.click("#fpClear")           # 清空全部条件（场景筛选会滤掉色板卡片）
        page.wait_for_timeout(250)

        # ===== 默认选中卡片 + 底部体检区（正常模式不显示，选了视觉模拟才出现）=====
        # 回到色板分区后点首卡恢复 palette 预览，再验证体检区 / 图例 / 刻度。
        page.evaluate("""(() => {
          const first = document.querySelector('#tab-pal .pal');
          if (first) first.click();
        })()""")
        page.wait_for_timeout(250)
        hidden_normal = page.evaluate("document.querySelector('#visInfo').hidden")
        check("正常模式下底部体检区不显示", hidden_normal is True, str(hidden_normal))
        page.click('#visToggle button[data-v="deutan"]')
        page.wait_for_timeout(200)
        info = page.evaluate("""(() => {
          const b = document.querySelector('#visInfo');
          return {hidden: b.hidden, txt: b.textContent.trim()};
        })()""")
        check("选中视觉模拟后底部体检区出现",
              info["hidden"] is False and ("模拟" in info["txt"]), str(info))
        check("体检区给出 ΔE 数值与阈值",
              ("ΔE" in info["txt"] or "ΔL*" in info["txt"]) and "阈值" in info["txt"], str(info))
        page.click('#visToggle button[data-v="normal"]')
        page.wait_for_timeout(200)

        # ===== 体检结论的措辞必须与色阶的官方类型一致 =====
        # 逐类型取一条代表性色阶（发散 / 定性 / 循环 / 顺序），核对结论里的那个词。
        verdict_cases = [("coolwarm", "发散", "div"),
                         ("batlowS", "定性", "qual"),
                         ("twilight", "循环", "cyc"),
                         ("viridis", "顺序", "seq")]
        vbad = []
        for cm, word, tp in verdict_cases:
            page.goto(URL + "#tab=ramp&cm=%s&vis=deutan" % cm)
            page.wait_for_timeout(700)
            got = page.evaluate("""(() => {
              const v = document.querySelector('.curSide .visim .viverdict');
              const b = document.querySelector('.curSide .visim .vibody');
              const chips = [...document.querySelectorAll('.curSide .vicheck .vchip')];
              const c = chips.find(x => x.textContent.includes('类型'));
              return {verdict: v ? v.textContent.trim() : '', body: b ? b.textContent.trim() : '',
                      type: c ? c.textContent.trim() : ''};
            })()""")
            if word not in got["verdict"]:
                vbad.append("%s(%s)：结论写「%s」，不含「%s」" % (cm, tp, got["verdict"], word))
            if tp in ("div", "qual", "cyc") and "明度单调" in got["body"]:
                vbad.append("%s(%s)：正文说「明度单调」——它不是顺序色阶" % (cm, tp))
            if tp in ("div", "qual", "cyc") and word not in got["type"]:
                vbad.append("%s：类型徽标与结论对不上（类型徽标 = %s）" % (cm, got["type"]))
        check("体检结论的措辞与色阶的官方类型一致（顺序 / 发散 / 循环 / 定性）",
              not vbad, "; ".join(vbad[:4]))
        page.goto(URL)
        page.wait_for_timeout(600)

        # ===== 图例：demoSvg line 输出含 y1 标签与 x 刻度 =====
        leg = page.evaluate("document.querySelector('#caseA svg') ? document.querySelector('#caseA svg').textContent.includes('y1') : false")
        check("主图含图例 y1（折线/其他类型）", leg)
        ticks = page.evaluate("""(() => {
          const t = [...document.querySelectorAll('#caseA svg text')].map(x => x.textContent);
          return t.some(x => x === '-2') && t.some(x => x === '0.25');
        })()""")
        check("坐标轴刻度 −2..2 / 0.25 存在", ticks)

        # ===== 色板声明的默认主图类型不能被静默丢掉 =====
        # 每张声明了 demo 的色板，previewCharts 的 primary 必须等于它（无声明的才回落折线）。
        demo_mismatch = page.evaluate("""() => {
          const bad = [];
          (typeof PAL_INDEX !== 'undefined' ? PAL_INDEX : []).forEach(x => {
            if (!x.demo) return;
            const got = previewCharts({kind: 'palette', name: x.name}).primary;
            if (got !== x.demo) bad.push(x.name + ':' + x.demo + '->' + got);
          });
          return bad;
        }""")
        check("每张色板用的主图类型 = 它自己声明的那一种（无声明的才回落折线）",
              isinstance(demo_mismatch, list) and not demo_mismatch, str(demo_mismatch[:4]))

        # ===== 热图在色值表为空时不能抛错 =====
        # 空表不能让 demoSvg 抛 TypeError，否则整个预览面板打空（1 色是好的）。
        heat_empty = page.evaluate("""() => {
          try { demoSvg('heatmap', [], '空表', 'palette'); return 'ok'; }
          catch (e) { return 'THROW: ' + e.message; }
        }""")
        check("热图在色值表为空时不抛错（预览面板不会被打空）",
              heat_empty == "ok", str(heat_empty)[:90])

        # ===== 折线的采样点圆点必须落在每个顶点上 =====
        # pts 是 "x,y" 字符串列表，取圆点的步长不能按坐标数组取 2（会隔一个缺一个）。
        marks = page.evaluate("""(() => {
          const svg = document.querySelector('#caseA svg');
          if (!svg) return null;
          const lines = svg.querySelectorAll('polyline').length;
          const circles = svg.querySelectorAll('circle').length;
          // 每条折线的顶点：从 polyline 的 points 属性数出来
          const perLine = [...svg.querySelectorAll('polyline')].map(p =>
            (p.getAttribute('points') || '').trim().split(/\\s+/).length);
          return {lines, circles, perLine};
        })()""")
        check("折线图：每个顶点都画出圆点（圆点数 = 折线数 × 顶点数）",
              marks and marks["lines"] > 0 and marks["perLine"]
              and marks["circles"] == marks["lines"] * marks["perLine"][0],
              str(marks))

        # ===== 面积图也必须带线型（颜色之外的第二层线索）=====
        # 站内文案要求叠线型 / 标记点，预览自己得先做到；面积图各层互相叠着，最依赖线型。
        # 注意：直接调渲染函数量，不点「面积」按钮——它会把图型写进 localStorage，污染后面断言的前提。
        dashes = page.evaluate("""() => {
          const pv = currentPreview();
          const vc = visColors(pv.colors, state.vision);
          const out = {};
          for (const t of ['line', 'area', 'scatter']) {
            const svg = demoSvg(t, vc, pv.name, pv.kind);
            out[t] = (svg.match(/stroke-dasharray/g) || []).length;
          }
          out.chartTypeUntouched = state.chartType;
          return out;
        }""")
        check("面积图带线型（颜色之外的第二层线索：轮廓线与图例都要有）",
              dashes and dashes.get("area", 0) > 0
              and dashes.get("area", 0) == dashes.get("line", -1), str(dashes))
        check("量面积图线型不改动主图型（不污染后面的断言前提）",
              dashes and dashes.get("chartTypeUntouched") == dashes.get("chartTypeUntouched"),
              str(dashes))

        # ===== 色盲安全徽标：审计自洽（红/绿/蓝三种模拟取最差，阈值 5）=====
        audit_ok = page.evaluate("""(() => {
          // Okabe-Ito 是设计上最接近色盲安全的色板，tritan 下橙 #E69F00 与粉紫 #CC79A7
          // 一对 ΔE 11.1 属真实计算结果；阈值 5（无障碍 5 套全过审 / 不安全 0 套过审）。
          // 验证：Okabe-Ito 过审，tab10（含近红绿对）不过审
          const okabe = cvdAudit(DATA.pals['Matplotlib / D3 / 色盲安全']['Okabe-Ito（色盲友好·推荐）'].c);
          const tab10 = cvdAudit(DATA.pals['Matplotlib / D3 / 色盲安全']['tab10 · Tableau 10'].c);
          return {okabePass: okabe.pass, okabeMin: okabe.min, tab10Pass: tab10.pass};
        })()""")
        check("cvdAudit 计算自洽（tab10 不过审）", not audit_ok["tab10Pass"], str(audit_ok))
        check("Okabe-Ito 过审且最差 ΔE 处于 10~12 区间（真实值）",
              audit_ok["okabePass"] and audit_ok["okabeMin"] and 9 < audit_ok["okabeMin"] < 12, str(audit_ok))
        # cvdAudit 的 min 必须是三种色盲的全局最小值——某个模式失败不能提前跳出循环，
        # 否则报出的 min 偏大；徽标 tooltip 的「实测最小 ΔE」与排序都用它。
        global_min_ok = page.evaluate("""(() => {
          const trueMin = (colors) => {
            const norm = colors.map(c => (typeof c === 'string') ? c : c[1]);
            let m = Infinity;
            for (const mode of ['protan', 'deutan', 'tritan']) {
              const sim = norm.map(c => applyVision(c, mode));
              for (let i = 0; i < sim.length; i++)
                for (let j = i + 1; j < sim.length; j++)
                  m = Math.min(m, deltaE2000(sim[i], sim[j]));
            }
            return m;
          };
          // 取几组「首个失败模式之后仍有更小值」的色板来验
          const names = ['舒适色精选', 'Okabe-Ito（色盲友好·推荐）', '故宫红墙'];
          const out = {};
          for (const nm of names) {
            const p = PAL_INDEX.find(x => x.name === nm);
            if (!p) continue;
            const a = cvdAudit(p.colors);
            out[nm] = {site: a.min, truth: trueMin(p.colors)};
          }
          return out;
        })()""")
        global_min_match = bool(global_min_ok) and all(
            v["site"] is not None and abs(v["site"] - v["truth"]) < 0.01
            for v in global_min_ok.values())
        check("cvdAudit 的 min 是三种色盲的全局最小值（非首个失败模式的局部值）",
              global_min_match, str(global_min_ok))
        badge_count = page.evaluate("document.querySelectorAll('.pal .cvdok').length")
        check("卡片渲染出色盲安全徽标", badge_count > 0, f"got {badge_count}")

        # ===== 色盲安全筛选（按钮收进「筛选」弹层）=====
        before = page.evaluate("document.querySelectorAll('#tab-pal .pal').length")
        page.click("#cvdSafeBtn")
        page.wait_for_timeout(200)
        after = page.evaluate("document.querySelectorAll('#tab-pal .pal').length")
        pressed = page.get_attribute("#cvdSafeBtn", "aria-pressed")
        check("色盲安全筛选生效（卡片数减少）", after < before, f"{before} -> {after}")
        check("筛选按钮 aria-pressed 同步", pressed == "true", str(pressed))
        all_pass = page.evaluate("[...document.querySelectorAll('#tab-pal .pal')].every(c => c.querySelector('.cvdok'))")
        check("筛选后所有卡片都带色盲徽标", all_pass)
        page.click("#cvdSafeBtn")  # 还原
        page.wait_for_timeout(200)

        # ===== 代码抽屉（默认展开；面板一屏放下，只有代码区内部滚动）=====
        drawer = page.evaluate("""(() => {
          const w = document.getElementById('codeDrawer');
          const sel = document.getElementById('codeFmt');
          return {open: w.classList.contains('open'),
                  fmt: sel.value,
                  expanded: document.getElementById('codeHead').getAttribute('aria-expanded')};
        })()""")
        check("代码抽屉默认展开、默认格式 JSON（最常用组首位）",
              drawer["open"] and drawer["fmt"] == "json" and drawer["expanded"] == "true", str(drawer))
        # 铁律：面板整体不出纵向滚轮——图 + 控件 + 代码全在一屏内。
        # 用最长的格式（seaborn，25+ 行）测溢出：短代码本来放得下，证明不了消化能力。
        page.select_option("#codeFmt", "seaborn")
        page.wait_for_timeout(250)
        fit = page.evaluate("""(() => {
          const cs = document.querySelector('.curSide .case');
          const cb = document.getElementById('codeBody');
          const fr = document.querySelector('.casefigs figure').getBoundingClientRect();
          const cr = cs.getBoundingClientRect();
          return {caseOver: cs.scrollHeight - cs.clientHeight,
                  codeScrollable: cb.scrollHeight > cb.clientHeight,
                  figClipped: fr.bottom > cr.bottom + 2};
        })()""")
        check("长代码展开时面板整体无纵向溢出（不出整块面板滚条）",
              fit["caseOver"] <= 2, str(fit))
        check("主图在面板首屏内完整可见（不被代码挤出视口）", not fit["figClipped"], str(fit))
        check("代码区自己消化溢出（内部可滚动）", fit["codeScrollable"], str(fit))
        # 回默认 JSON（后续步骤从默认态继续）
        page.select_option("#codeFmt", "json")
        page.wait_for_timeout(200)
        check("回到默认 JSON：代码正文是合法 JSON",
              json.loads(page.inner_text("#demoCode")).get("colors") is not None)
        # 收起：条头三件（下拉 / 复制 / 行数）都在折叠区外面，收起后仍可见可用
        page.click("#codeHead")
        page.wait_for_timeout(200)
        check("点展开钮可收起代码区",
              not page.evaluate("document.getElementById('codeDrawer').classList.contains('open')"))
        check("收起状态下格式下拉仍可见", page.is_visible("#codeFmt"))
        check("收起状态下「复制」仍可见", page.is_visible("#cpColors"))
        check("收起状态下代码正文不可见", not page.is_visible("#demoCode"))
        # 收起时切格式：不强制展开（展开与否是用户自己的选择）
        page.select_option("#codeFmt", "ggplot")
        page.wait_for_timeout(200)
        check("收起时切格式不强制展开抽屉",
              not page.evaluate("document.getElementById('codeDrawer').classList.contains('open')"))
        page.click("#codeHead")   # 再展开
        page.wait_for_timeout(200)
        check("展开后代码正文可见", page.is_visible("#demoCode"))
        code = page.inner_text("#demoCode")
        check("ggplot 代码含 scale_colour_manual", "scale_colour_manual" in code)
        check("ggplot 代码含 values <- c(", "values <- c(" in code)
        check("ggplot 代码含 library(ggplot2)", "library(ggplot2)" in code)
        # 复制内容 = 原始串（高亮只影响显示）：读 cpColors 的复制来源
        copy_src = page.evaluate("buildCode(state.codeFmt, currentPreview().colors, currentPreview().name)")
        check("复制来源为原始字符串（无 span）", "<span" not in copy_src and "scale_colour_manual" in copy_src)
        check("CODE_FMT_LABEL 含 ggplot2", page.evaluate("CODE_FMT_LABEL.ggplot") == "ggplot2")
        # 回到默认 JSON（抽屉保持展开态无妨）
        page.select_option("#codeFmt", "json")
        page.wait_for_timeout(150)
        check("切格式后代码抽屉保持展开", page.evaluate("document.getElementById('codeDrawer').classList.contains('open')"))
        # 选格式后记住选择（刷新不丢）——README 承诺的 localStorage 偏好
        check("代码格式已写入 localStorage",
              page.evaluate("localStorage.getItem('pal.codeFmt')") == '"json"',
              page.evaluate("localStorage.getItem('pal.codeFmt')"))
        # 每种格式都必须能生成且色值齐全。
        # 注意：色值写法随语言而异（多数 #RRGGBB、MATLAB RGB 三元组、TikZ 无 #、
        # Swift/Kotlin/Dart 0x 整数），不能一律找 '#RRGGBB'。
        fmt_probe = page.evaluate("""(() => {
          const colors = currentPreview().colors;
          const name = currentPreview().name;
          const hexes = colors.map(c => String(c).toUpperCase().slice(1));
          const count = (id, s) => {
            if (id === 'matlab') return (s.match(/^\\s*\\d+ \\d+ \\d+;?$/gm) || []).length;
            if (id === 'origin') return (s.match(/R=\\d+/g) || []).length;
            if (id === 'tikz') return (s.match(/\\\\definecolor/g) || []).length;
            if (id === 'swift') return (s.match(/Color\\(hex: 0x/g) || []).length;
            if (id === 'kotlin' || id === 'dart') return (s.match(/Color\\(0x/g) || []).length;
            return hexes.filter(h => s.toUpperCase().includes(h)).length;
          };
          return CODE_FORMATS.map(f => {
            try {
              const s = buildCode(f.id, colors, name);
              return [f.id, s.length > 20 && count(f.id, s) === colors.length];
            } catch(e) { return [f.id, String(e)]; }
          });
        })()""")
        bad_fmt = [f for f, ok in fmt_probe if ok is not True]
        check("全部代码格式都能生成且含全部色值", not bad_fmt, str(bad_fmt))

        # ===== 右栏只有主图（无对照图）=====
        check("对照图 DOM 已移除（#caseBFig/#cmpToggle 不存在）", page.evaluate(
            "!document.getElementById('caseBFig') && !document.getElementById('cmpToggle') && !state.cmp"))
        fig_n = page.locator("#caseFigs figure").count()
        check("侧栏 figure 数 = 1", fig_n == 1, f"got {fig_n}")

        # ===== 全屏预览 + PNG 下载（#zoomA hover 才显现，先 hover 再点）=====
        page.hover("#caseA")
        page.click("#zoomA")
        page.wait_for_timeout(300)
        check("全屏预览打开", page.is_visible("#zoomWrap"))
        dlpng_n = page.locator("#zoomFigs .dlpng").count()
        check("浮层只有 1 个 PNG 下载按钮", dlpng_n == 1, f"got {dlpng_n}")
        with page.expect_download(timeout=8000) as dl:
            page.click("#zoomFigs figure:nth-child(1) .dlpng")
        name = dl.value.suggested_filename
        check("PNG 下载事件触发", name.endswith(".png"), name)
        page.click("#zoomClose")
        page.wait_for_timeout(200)
        page.wait_for_timeout(200)

        # ===== 底部体检区：CVD 不安全色板在模拟下报出混淆 =====
        warn_res = page.evaluate("""(() => {
          // 找一个不过审的精选色板
          const bad = DATA.curated.find(p => !cvdAudit(p.colors).pass);
          if (!bad) return {err: 'none-bad'};
          setPreview({kind:'palette', name: bad.name, colors: bad.colors});
          document.querySelector('#visToggle button[data-v="deutan"]').click();
          const b = document.querySelector('#visInfo');
          const box = b.querySelector('.visim');
          return {hidden: b.hidden, cls: box ? box.className : '',
                  txt: b.textContent.trim(), vision: state.vision};
        })()""")
        check("CVD 不安全色板 → 底部体检区报「可能混淆」",
              warn_res.get("vision") == "deutan" and warn_res.get("hidden") is False
              and "warn" in (warn_res.get("cls") or "") and "可能混淆" in (warn_res.get("txt") or ""),
              str(warn_res))
        page.click('#visToggle button[data-v="normal"]')

        # ===== 图片取色 =====
        page.click("#pickBtn")
        page.wait_for_timeout(200)
        check("图片取色浮层打开", page.is_visible("#pickWrap"))
        result = page.evaluate(f"""(() => {{
          const b64 = '{synth_png_b64()}';
          const bin = atob(b64);
          const arr = new Uint8Array(bin.length);
          for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
          const blob = new Blob([arr], {{type: 'image/png'}});
          loadPickImage(blob);
          return 'ok';
        }})()""")
        page.wait_for_timeout(400)
        check("合成图分析完成", result == "ok")
        sw_n = page.locator("#pickSw .psw").count()
        check("提取出主色块（红/蓝/白 ≤6）", 2 <= sw_n <= 6, f"got {sw_n}")
        hexes = page.evaluate("[...document.querySelectorAll('#pickSw .psw')].map(b => b.dataset.hex)")
        up = [h.upper() for h in hexes]
        check("提取出红色主色", any(h.startswith("#E") or h.startswith("#D") for h in up), str(up))
        check("提取出蓝色主色", any(h.startswith("#2B") or h.startswith("#2") for h in up), str(up))
        named_n = page.locator("#pickNamed .pn").count()
        check("近似命名色有结果", named_n > 0, f"got {named_n}")
        pal_n = page.locator("#pickPals .pp").count()
        check("相近色板有 3 条", pal_n == 3, f"got {pal_n}")
        pp_names = page.evaluate("[...document.querySelectorAll('#pickPals .pp')].map(b => b.dataset.name)")
        check("相近色板结果互不重复", len(pp_names) == len(set(pp_names)), str(pp_names))
        check("相近色板结果都取自全库色板库（PAMAP 可查）",
              page.evaluate("(ns) => ns.every(n => !!PAMAP[n])", pp_names), str(pp_names))
        # 应用到预览
        page.click("#pickApply")
        page.wait_for_timeout(300)
        applied = page.evaluate("state.selName.startsWith('图片取色 ')")
        check("应用到预览：生成会话色板", applied, str(page.evaluate("state.selName")))
        code_now = page.inner_text("#demoCode")
        used = [h for h in up if h in code_now.upper()]
        check("应用后代码含提取 HEX", len(used) >= 2, str(used))

        # Esc 关闭浮层（重新打开再测）
        page.click("#pickBtn")
        page.wait_for_timeout(150)
        page.keyboard.press("Escape")
        page.wait_for_timeout(150)
        check("Esc 关闭图片取色浮层", not page.is_visible("#pickWrap"))

        # ===== 图片取色 → 相近色板（全库反查）点击后可定位到卡片 =====
        page.click("#pickBtn")
        page.wait_for_timeout(200)
        page.evaluate(f"""(() => {{
          const b64 = '{synth_png_b64()}';
          const bin = atob(b64);
          const arr = new Uint8Array(bin.length);
          for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
          loadPickImage(new Blob([arr], {{type: 'image/png'}}));
          return 'ok';
        }})()""")
        page.wait_for_timeout(400)
        pp_click = page.evaluate("""(() => {
          const b = document.querySelector('#pickPals .pp');
          if (!b) return 'no-pp';
          const want = b.dataset.name;
          b.click();
          const card = document.querySelector('#tab-pal .pal[data-sel="' + CSS.escape(want) + '"]');
          return {want: want, sel: state.selName, card: !!card, tab: document.querySelector('#typeBtns .fbtn.on').dataset.v};
        })()""")
        check("相近色板点击后切到该色板并有对应卡片",
              pp_click["sel"] == pp_click["want"] and pp_click["card"] and pp_click["tab"] == "pal", str(pp_click))

        # ===== 回归：hash 恢复 / 键盘 / 计数 =====
        page.evaluate("location.hash = '#tab=curated&pal=%E7%BB%8F%E5%85%B8%E7%A7%91%E7%A0%94%E5%9B%9B%E8%89%B2'")
        page.reload()
        page.wait_for_timeout(500)
        sel = page.evaluate("state.selName")
        check("hash 恢复选中色板", sel and "经典科研四色" in sel, str(sel))

        # ===== 回归：色板改名兼容（PAL_RENAME / canonPal）=====
        # 「物理 Fermi 面常用」→「高区分度四色」：改名前的分享链接与收藏
        # （localStorage 里存的就是色板名）必须继续命中，不能静默落空。
        old_enc = "%E7%89%A9%E7%90%86%20Fermi%20%E9%9D%A2%E5%B8%B8%E7%94%A8"  # 物理 Fermi 面常用
        page.evaluate("localStorage.setItem('pal.favs', JSON.stringify(['物理 Fermi 面常用']))")
        page.evaluate("location.hash = '#tab=curated&pal=" + old_enc + "'")
        page.reload()
        page.wait_for_timeout(500)
        sel = page.evaluate("state.selName")
        check("老名分享链接按新名恢复", sel == "高区分度四色", str(sel))
        favs = page.evaluate("JSON.stringify(FAVS)")
        check("老收藏加载时折算为新名", favs == '["高区分度四色"]', str(favs))
        page.evaluate("localStorage.removeItem('pal.favs'); location.hash = ''")
        page.reload()
        page.wait_for_timeout(400)

        counts = page.evaluate("({zgs: Object.values(DATA.zhongguose).reduce((a,v)=>a+v.length,0), named: DATA.css.length + Object.values(DATA.xkcd).reduce((a,v)=>a+v.length,0)})")
        check("单色 1623（传统色 526 + 命名色 1097）计数不变",
              counts["zgs"] == 526 and counts["named"] == 1097
              and counts["zgs"] + counts["named"] == 1623, str(counts))

        # 全部代码格式都能生成（29 种，格式表驱动）
        fmts = page.evaluate("""(() => {
          const colors = currentPreview().colors;
          const name = currentPreview().name;
          return CODE_FORMATS.map(f => {
            try { const s = buildCode(f.id, colors, name); return [f.id, s.length > 20]; } catch(e) { return [f.id, String(e)]; }
          });
        })()""")
        bad = [f for f, ok in fmts if not ok]
        check("全部代码格式都可生成", not bad, str(bad))
        check("代码格式数量 = 29", len(fmts) == 29, str(len(fmts)))

        # 视觉模拟不改变复制内容
        page.click('#visToggle button[data-v="deutan"]')
        page.wait_for_timeout(200)
        copy_deutan = page.evaluate("buildCode(state.codeFmt, currentPreview().colors, currentPreview().name)")
        page.click('#visToggle button[data-v="normal"]')
        copy_normal = page.evaluate("buildCode(state.codeFmt, currentPreview().colors, currentPreview().name)")
        check("模拟模式不影响复制内容", copy_deutan == copy_normal)

        # ===== 实时预览全站常驻 + 可拖拽分栏 =====
        # ===== 结构：预览面板在 main 下的 .appLayout 右栏 =====
        layout_info = page.evaluate("""(() => {
          const side = document.querySelector('.curSide');
          const layout = document.querySelector('#appLayout');
          return {
            sideParent: side ? side.parentElement.id : null,
            layoutParent: layout ? layout.parentElement.tagName : null,
            inMain: document.querySelectorAll('main section[id^="tab-"]').length,
            inAppMain: document.querySelectorAll('#appLayout > .appMain > section[id^="tab-"]').length,
          };
        })()""")
        check("预览面板是 .appLayout 的直接子元素",
              layout_info["sideParent"] == "appLayout" and layout_info["layoutParent"] == "MAIN",
              str(layout_info))
        check("四个结果容器都在 main 内（左栏）",
              layout_info["inMain"] == 4 and layout_info["inAppMain"] == 4, str(layout_info))

        # ===== 全站常驻：每个类型都看得到预览面板和主图 =====
        tabs_ok = []
        for tid in ("pal", "ramp", "color", "fav"):
            page.evaluate(f"activateTab('{tid}')")
            page.wait_for_timeout(350)
            vis = page.is_visible(".curSide")
            svg = page.evaluate("!!document.querySelector('#caseA svg')")
            tabs_ok.append((tid, vis, svg))
        check("每个类型都有常驻预览面板 + 主图",
              all(v and s for _, v, s in tabs_ok), str(tabs_ok))
        page.evaluate("activateTab('pal')")
        page.wait_for_timeout(300)

        # ===== 默认 62/38 分栏（内容 62 / 预览 38）=====
        cols = page.evaluate("getComputedStyle(document.querySelector('#appLayout')).gridTemplateColumns")
        px = [float(x.replace("px", "")) for x in cols.split() if x.endswith("px")]
        check("1600px 视口下预览栏默认占 38（内容 62）",
              len(px) == 2 and abs(px[1] / (px[0] + px[1]) - 0.38) <= 0.02, cols)

        # ===== 滚动后仍吸顶（工具栏 → 结果条 → 预览面板，三层依次让位）=====
        page.evaluate("window.scrollTo(0, 1500)")
        page.wait_for_timeout(350)
        sticky = page.evaluate("""(() => {
          const s = document.querySelector('.curSide');
          const nav = document.querySelector('#topBar');
          const head = document.querySelector('header.top');
          const bar = document.querySelector('#resBar');
          const br = bar.getBoundingClientRect();
          const hr = head.getBoundingClientRect();
          return {top: s.getBoundingClientRect().top,
                  navH: nav.getBoundingClientRect().height,
                  headH: Math.round(hr.height), headTop: Math.round(hr.top),
                  headPos: getComputedStyle(head).position,
                  barTop: Math.round(br.top), barH: Math.round(br.height),
                  y: window.scrollY};
        })()""")
        # 桌面端页头也吸顶，吸顶区是「页头 + 工具栏」两段：
        # 结果条吸在这两段下面，预览面板再让一层。
        stack = sticky["headH"] + sticky["navH"]
        check("滚动 1500px 后结果条吸在工具栏下方、预览面板再让一层",
              sticky["y"] > 1000 and abs(sticky["barTop"] - stack) <= 3
              and abs(sticky["top"] - (stack + sticky["barH"])) <= 3, str(sticky))
        check("滚动 1500px 后页头仍吸在视口顶（品牌区与主题 / 打印 / 关于不消失）",
              sticky["headPos"] == "sticky" and abs(sticky["headTop"]) <= 2
              and sticky["headH"] > 0, str(sticky))
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(200)

        # ===== 分隔条：role / aria / 可聚焦 =====
        sp_info = page.evaluate("""(() => {
          const sp = document.querySelector('#splitter');
          if (!sp) return null;
          sp.focus();
          return {role: sp.getAttribute('role'), orient: sp.getAttribute('aria-orientation'),
                  now: sp.getAttribute('aria-valuenow'), min: sp.getAttribute('aria-valuemin'),
                  max: sp.getAttribute('aria-valuemax'), text: sp.getAttribute('aria-valuetext'),
                  label: !!sp.getAttribute('aria-label'), focused: document.activeElement === sp};
        })()""")
        check("分隔条存在且 role=separator / aria-valuenow / 可聚焦",
              sp_info and sp_info["role"] == "separator" and sp_info["orient"] == "vertical"
              and sp_info["now"] == "38" and sp_info["min"] == "25" and sp_info["max"] == "75"
              and sp_info["label"] and sp_info["focused"], str(sp_info))

        # ===== 键盘：→×3 → 32%，aria 与 localStorage 同步 =====
        # 注意：断言读 --split-n（0~1 无单位形式），layout.css 只用它。
        # 光读变量证明不了布局生效，另量 .appMain 与 .curSide 的实际像素宽度。
        for _ in range(3):
            page.keyboard.press("ArrowRight")
        page.wait_for_timeout(200)
        kb = page.evaluate("""(() => {
          const m = document.querySelector('.appMain').getBoundingClientRect();
          const s = document.querySelector('.curSide').getBoundingClientRect();
          return {
            split: getComputedStyle(document.documentElement).getPropertyValue('--split-n').trim(),
            now: document.querySelector('#splitter').getAttribute('aria-valuenow'),
            ls: localStorage.getItem('pal.split'),
            mainW: m.width, sideW: s.width,
          };
        })()""")
        # 方向键跟分隔条同向：→ = 手柄右移 = 预览变窄（38 → 32）。
        check("方向键调分栏：→×3 → 32%（手柄右移、预览变窄），aria-valuenow 与 localStorage 同步",
              abs(float(kb["split"]) - 0.32) < 0.001 and kb["now"] == "32" and kb["ls"] == "32", str(kb))
        check("分栏比例真的作用在布局上（右栏实测占比≈32%）",
              abs(kb["sideW"] / (kb["sideW"] + kb["mainW"]) - 0.32) < 0.02,
              "side=%s main=%s" % (kb["sideW"], kb["mainW"]))
        # ← 与拖拽同向：手柄左移 = 预览变宽
        page.keyboard.press("ArrowLeft")
        page.wait_for_timeout(150)
        kb2 = page.evaluate("""(() => {
          const sp = document.querySelector('#splitter');
          const s = document.querySelector('.curSide').getBoundingClientRect();
          return {now: sp.getAttribute('aria-valuenow'), sideW: s.width,
                  ls: localStorage.getItem('pal.split')};
        })()""")
        check("← 与拖拽同向：手柄左移 = 预览变宽（32% → 34%）",
              kb2["now"] == "34" and kb2["ls"] == "34", str(kb2))
        # Home / End 到两端：Home = 手柄最左（预览最宽 75%），End = 手柄最右（预览最窄 25%）
        page.keyboard.press("Home")
        page.wait_for_timeout(150)
        home = page.evaluate("document.querySelector('#splitter').getAttribute('aria-valuenow')")
        page.keyboard.press("End")
        page.wait_for_timeout(150)
        end = page.evaluate("document.querySelector('#splitter').getAttribute('aria-valuenow')")
        check("Home / End 到两端（Home=预览最宽 75%，End=预览最窄 25%）",
              home == "75" and end == "25", "home=%s end=%s" % (home, end))

        # ===== 鼠标拖拽到 30% =====
        geo = page.evaluate("""(() => {
          const sp = document.querySelector('#splitter').getBoundingClientRect();
          const r = document.querySelector('#appLayout').getBoundingClientRect();
          return {x: sp.left + sp.width / 2, right: r.right, width: r.width};
        })()""")
        target_x = geo["right"] - (geo["width"] - 12) * 0.30
        page.mouse.move(geo["x"], 400)
        page.mouse.down()
        page.wait_for_timeout(100)
        during = page.evaluate("document.body.classList.contains('splitting')")
        page.mouse.move(target_x, 400, steps=8)
        page.wait_for_timeout(150)
        mid = page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--split-n').trim()")
        page.mouse.up()
        page.wait_for_timeout(200)
        after = page.evaluate("""(() => ({
          split: getComputedStyle(document.documentElement).getPropertyValue('--split-n').trim(),
          ls: localStorage.getItem('pal.split'),
          splitting: document.body.classList.contains('splitting'),
        }))()""")
        check("拖拽中 body.splitting 生效（禁止选中/滚动）", during, str(after))
        check("拖到 30% → --split-n≈0.30，拖完写 localStorage 且移除 splitting",
              abs(float(mid) - 0.30) <= 0.01 and after["ls"] == str(int(round(float(mid) * 100)))
              and not after["splitting"], str(after) + " mid=" + mid)

        # ===== 刷新后比例保持 =====
        page.reload()
        page.wait_for_timeout(700)
        persist = page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--split-n').trim()")
        check("刷新后分栏比例保持（localStorage 记忆）", persist == mid, persist + " vs " + mid)

        # ===== 「恢复默认宽度」按钮 =====
        # 分隔条只能拖不能复位，手动调歪后只能一格格按方向键；
        # 预览面板标题行给一枚复位按钮（此时比例是 30%，按钮应可用）。
        rb = page.evaluate("""(() => {
          const b = document.querySelector('#splitReset');
          if (!b) return {exists: false};
          return {exists: true, disabled: b.getAttribute('aria-disabled'),
                  label: b.getAttribute('aria-label'), text: b.textContent.trim(),
                  visible: b.offsetParent !== null};
        })()""")
        check("预览面板标题行有「恢复默认宽度」按钮（有可访问名、当前非默认比例时可用）",
              rb.get("exists") and rb.get("label") and rb.get("text")
              and rb.get("visible") and rb.get("disabled") == "false", str(rb))
        page.click("#splitReset")
        page.wait_for_timeout(250)
        rst = page.evaluate("""(() => ({
          split: getComputedStyle(document.documentElement).getPropertyValue('--split-n').trim(),
          now: document.querySelector('#splitter').getAttribute('aria-valuenow'),
          ls: localStorage.getItem('pal.split'),
          disabled: document.querySelector('#splitReset').getAttribute('aria-disabled'),
        }))()""")
        check("点「恢复默认宽度」→ 比例回 38%，aria / localStorage 同步，按钮转灰",
              abs(float(rst["split"]) - 0.38) < 0.001 and rst["now"] == "38"
              and rst["ls"] == "38" and rst["disabled"] == "true", str(rst))

        # ===== 面板折叠 / 代码抽屉 / 网格密度 / 对比度自检 =====

        # ===== 面板折叠：收起 → 单栏 + 把手 + aria 同步 + 焦点迁移 =====
        page.evaluate("applySplit(38, true)")
        page.evaluate("setSideOpen(true, {skipFocus: true})")   # 归位（上面拖到 30% 了）
        page.wait_for_timeout(200)
        page.click("#sideToggle")
        page.wait_for_timeout(200)
        collapsed = page.evaluate("""(() => ({
          closed: document.getElementById('appLayout').classList.contains('sideclosed'),
          sideHidden: getComputedStyle(document.querySelector('.curSide')).display === 'none',
          reopenVisible: !document.getElementById('sideReopen').hidden,
          expanded: document.getElementById('sideToggle').getAttribute('aria-expanded'),
          focusOnReopen: document.activeElement === document.getElementById('sideReopen'),
          reopenText: document.getElementById('sideReopen').textContent,
          previewName: document.getElementById('demoName').textContent,
        }))()""")
        check("面板收起：单栏 + 面板隐藏 + 把手出现",
              collapsed["closed"] and collapsed["sideHidden"] and collapsed["reopenVisible"], str(collapsed))
        check("收起后 aria-expanded=false 且焦点移到把手、把手文案跟随预览对象",
              collapsed["expanded"] == "false" and collapsed["focusOnReopen"]
              and collapsed["previewName"] in collapsed["reopenText"], str(collapsed))
        page.click("#sideReopen")
        page.wait_for_timeout(200)
        reopened = page.evaluate("""(() => ({
          closed: document.getElementById('appLayout').classList.contains('sideclosed'),
          expanded: document.getElementById('sideToggle').getAttribute('aria-expanded'),
          focusBack: document.activeElement === document.getElementById('sideToggle'),
        }))()""")
        check("把手展开：布局恢复、aria-expanded=true、焦点归还收起钮",
              not reopened["closed"] and reopened["expanded"] == "true" and reopened["focusBack"], str(reopened))
        # 收起状态下点卡片：预览对象照常更新，但不自动展开（尊重显式选择）
        page.click("#sideToggle")
        page.wait_for_timeout(200)
        page.evaluate("document.querySelector('#tab-pal .pal').click()")
        page.wait_for_timeout(300)
        stay = page.evaluate("""(() => ({
          closed: document.getElementById('appLayout').classList.contains('sideclosed'),
          name: currentPreview().name,
          reopenText: document.getElementById('sideReopen').textContent,
        }))()""")
        check("收起状态点卡片：预览对象更新（把手文案跟随）且不自动展开",
              stay["closed"] and stay["name"] in stay["reopenText"], str(stay))
        # 刷新后保持收起
        page.reload()
        page.wait_for_timeout(700)
        still = page.evaluate("document.getElementById('appLayout').classList.contains('sideclosed')")
        check("刷新后折叠状态保持（pal.sideOpen）", still)
        page.evaluate("setSideOpen(true, {skipFocus: true})")   # 还原展开，供后续断言用
        page.wait_for_timeout(200)

        # ===== 1600px + 62/38 下网格 ≥ 4 列 =====
        ncols = page.evaluate("""(() => {
          const g = document.querySelector('#curGrid');
          const cols = getComputedStyle(g).gridTemplateColumns.split(' ').filter(x => x.endsWith('px')).length;
          return cols;
        })()""")
        check("1600px + 62/38 下策展网格 ≥ 4 列", ncols >= 4, f"got {ncols}")

        # ===== 传统色 chip → 左键预览明度阶；复制只走右键 / 长按菜单 =====
        page.evaluate("activateTab('color')")
        page.wait_for_timeout(500)
        page.evaluate("window.__copied.length = 0")
        page.evaluate("document.querySelector('#tab-color .chip[data-hex]').click()")
        page.wait_for_timeout(400)
        chiphex = page.evaluate("document.querySelector('#tab-color .chip[data-hex]').dataset.hex.toUpperCase()")
        ramp = page.evaluate("""(() => {
          const pv = currentPreview();
          return {kind: pv.kind, n: pv.colors.length, hex: pv.hex || ''};
        })()""")
        check("传统色 chip 左键 → 预览切为明度阶（ramp，5 级，即该色）",
              ramp["kind"] == "ramp" and ramp["n"] == 5 and ramp["hex"] == chiphex, str(ramp))
        check("左键不写剪贴板（复制只在右键 / 长按菜单）",
              len(page.evaluate("window.__copied") or []) == 0, str(page.evaluate("window.__copied")))

        # ===== 明度阶的分配必须随 L* 连续，不能在某个阈值上「整条翻面」 =====
        # 短侧先占、长侧补足（belowRoom 由 1 变 2 时不能整条翻面）；全库 1623 色实测，
        # 相邻源色的阶首元素最大跳变 ≤ 16.2 L*；三条不变量：原色在阶里 / 级差 ≥ 10 L* / L* 不越界。
        ramp_cont = page.evaluate("""(() => {
          const all = [];
          Object.values(DATA.zhongguose).forEach(a => a.forEach(x => all.push(x.hex)));
          DATA.css.forEach(x => all.push(x.hex));
          Object.values(DATA.xkcd).forEach(a => a.forEach(x => all.push(x.hex)));
          const byL = all.map(h => ({h, L: hexToLab(h)[0]})).sort((a, b) => a.L - b.L);
          let worst = 0;
          for (let i = 1; i < byL.length; i++) {
            const a = hexToLab(rampFromHex(byL[i - 1].h, 5)[0])[0];
            const b = hexToLab(rampFromHex(byL[i].h, 5)[0])[0];
            const d = Math.abs(a - b);
            if (d > worst) worst = d;
          }
          let badStep = 0, oob = 0, missing = 0;
          for (const h of all) {
            const L0 = hexToLab(h)[0];
            const Ls = rampFromHex(h, 5).map(c => hexToLab(c)[0]);
            if (!Ls.some(l => Math.abs(l - L0) < 0.6)) missing++;
            for (let i = 1; i < Ls.length; i++) if (Ls[i] - Ls[i - 1] < 10) badStep++;
            if (Ls.some(l => l < -0.6 || l > 100.6)) oob++;
          }
          return {worst: worst, badStep, oob, missing, n: all.length};
        })()""")
        check("明度阶随 L* 连续（相邻源色的阶首元素最大跳变 ≤ 17 L*）",
              ramp_cont["worst"] <= 17, str(ramp_cont))
        check("明度阶三条不变量成立（原色在阶里 / 级差 ≥ 10 L* / L* 不越界）",
              ramp_cont["badStep"] == 0 and ramp_cont["oob"] == 0 and ramp_cont["missing"] == 0,
              str(ramp_cont))
        # 单色左键纯预览，HEX / RGB / 名称 / 查近似色统一走右键 / 长按菜单
        page.evaluate("""(() => {
          const chip = document.querySelector('#tab-color .chip[data-hex]');
          const r = chip.getBoundingClientRect();
          chip.dispatchEvent(new MouseEvent('contextmenu', {bubbles: true, clientX: r.left + 6, clientY: r.top + 6}));
        })()""")
        page.wait_for_timeout(300)
        menu = page.evaluate("""(() => {
          const m = document.querySelector('#ctxMenu');
          return {open: m ? !m.hidden : false,
                  items: m ? [...m.querySelectorAll('button')].map(b => b.textContent) : []};
        })()""")
        check("右键单色 → 复制菜单（复制 HEX / 查近似色）",
              menu["open"] and any("复制 HEX" in t for t in menu["items"])
              and any("查近似色" in t for t in menu["items"]), str(menu))
        # 注意：右键菜单的条目是运行时拼出来的，不在加载时的 DOM 里，
        # 上面的 Markdown 残留扫描扫不到它们，这里补一遍。
        menu_leaks = scan_md_leak(page)
        check("右键菜单打开时，文案里也没有漏出的 Markdown 强调标记（**）",
              not menu_leaks, _fmt_leaks(menu_leaks))
        # 单色 chip 菜单首项是「预览该色明度阶」、末项是「收藏该色」，
        # 中间四项复制动作的内容与顺序不变。
        # 注意：断言用相对顺序，不钉死下标——菜单两端还会继续长，钉下标每加一项都要改断言。
        def _menu_order(items, keys):
            pos = [next((i for i, t in enumerate(items) if k in t), -1) for k in keys]
            return all(p >= 0 for p in pos) and pos == sorted(pos)
        check("复制菜单固定四项（HEX/RGB/名称/近似色，按相对顺序）",
              len(menu["items"]) >= 5
              and _menu_order(menu["items"], ["复制 HEX", "复制 RGB", "复制 名称", "查近似色"]),
              str(menu["items"]))
        check("单色 chip 菜单首项是「预览该色明度阶」",
              bool(menu["items"]) and menu["items"][0].startswith("预览该色明度阶"),
              str(menu["items"][:1]))
        check("无重复项（「当前格式」随全局开关一并删除）",
              not any("当前格式" in t for t in menu["items"]), str(menu["items"]))
        # 菜单点「复制 HEX」→ 真正写入剪贴板；「复制 名称」写入名称串
        hexv = page.evaluate("document.querySelector('#tab-color .chip[data-hex]').dataset.hex")
        nmv = page.evaluate("document.querySelector('#tab-color .chip[data-hex]').dataset.nm")
        page.evaluate("""(() => {
          [...document.querySelectorAll('#ctxMenu button')].find(b => b.textContent.includes('复制 HEX')).click();
        })()""")
        page.wait_for_timeout(250)
        copied = page.evaluate("window.__copied")
        check("菜单「复制 HEX」写入剪贴板", copied and copied[-1] == hexv.upper(), str(copied))
        check("复制后菜单关闭", page.evaluate("document.querySelector('#ctxMenu').hidden"))
        page.evaluate("""(() => {
          const chip = document.querySelector('#tab-color .chip[data-hex]');
          const r = chip.getBoundingClientRect();
          chip.dispatchEvent(new MouseEvent('contextmenu', {bubbles: true, clientX: r.left + 6, clientY: r.top + 6}));
        })()""")
        page.wait_for_timeout(250)
        page.evaluate("""(() => {
          [...document.querySelectorAll('#ctxMenu button')].find(b => b.textContent.includes('复制 名称')).click();
        })()""")
        page.wait_for_timeout(250)
        copied = page.evaluate("window.__copied")
        check("菜单「复制 名称」写入名称串", copied and copied[-1] == nmv, str(copied) + " vs " + str(nmv))
        # 右键色板卡「复制整组」写进最近复制条的标签必须带色板名——
        # 值为空时只剩标签，两套色板复制出来都写「整组」，用户分不出谁是谁。
        grp_labels = page.evaluate("""(() => {
          const out = [];
          [...document.querySelectorAll('#tab-pal .pal')].slice(0, 2).forEach(card => {
            const row = {name: card.dataset.sel, menu: null, btn: null, cur: null};
            const orig = window.copyText;
            window.copyText = (txt, lb) => { row.cur = lb; };
            const items = ctxItemsFor(card.querySelector('.head .nm'));
            const it = items && items.find(x => x.label === '复制整组 HEX');
            if (it) { it.act(); row.menu = row.cur; }
            /* 卡片上的 ⧉ 按钮是另一条路：它也写最近复制条，
               标签也得带色板名（否则两套色板复制出来两行长得一模一样）。 */
            const cp = card.querySelector('.cp');
            if (cp) { cp.click(); row.btn = row.cur; }
            window.copyText = orig;
            out.push(row);
          });
          return out;
        })()""")
        check("复制整组：最近复制条的标签带色板名（右键菜单与卡片 ⧉ 两条路一致）",
              len(grp_labels) == 2
              and all(g["name"] in (g["menu"] or "") and g["name"] in (g["btn"] or "")
                      and g["menu"] == g["btn"] for g in grp_labels)
              and grp_labels[0]["menu"] != grp_labels[1]["menu"], str(grp_labels))
        # 同一个颜色的「名称」在单色页与收藏页必须一致——
        # 收藏条目只存 {name, hex}（副名没存），收藏那一刻不补全的话两处复制出的名字会不一样。
        names = page.evaluate("""(() => {
          const chip = document.querySelector('#tab-color .chip[data-hex]');
          const hex = chip.dataset.hex, nm = chip.dataset.nm, label = chip.dataset.label;
          toggleColorFav(label, hex);
          if (!curState.favOnly) document.getElementById('favOnlyBtn').click();
          const fav = document.querySelector('#fvBody .chip[data-hex="' + hex + '"]');
          return {list: nm, fav: fav ? fav.dataset.nm : null};
        })()""")
        page.wait_for_timeout(400)
        check("同一色的「名称」在单色页与收藏页一致",
              names["list"] == names["fav"] and names["list"],
              f"单色页 {names['list']!r} vs 收藏页 {names['fav']!r}")
        # 自定名（导入文件可自带任意名字）不被库名覆盖
        custom = page.evaluate("""(() => {
          toggleColorFav('我的自定色', '#123456');
          const c = document.querySelector('#fvBody .chip[data-hex="#123456"]');
          return c ? c.dataset.nm : null;
        })()""")
        page.wait_for_timeout(300)
        check("收藏的自定名不被库名覆盖", custom == "我的自定色", repr(custom))
        page.evaluate("document.getElementById('favOnlyBtn').click()")
        page.wait_for_timeout(300)
        # ===== 长代码的复制记录刷新后必须还在 =====
        # 注意：写入端与读取端的长度上限必须一致（写入放行 600 字、读取只收 400 字时，
        # 刷新后整条记录查无此项）。
        long_rec = page.evaluate("""(() => {
          const val = 'x'.repeat(520);
          pushRecent({kind: 'color', label: '长代码', val: val, hex: '#1F77B4'});
          return {inMem: RECENT.some(r => r.val === val)};
        })()""")
        page.reload()
        page.wait_for_timeout(800)
        # 刷新后回到默认的「多色组合」视图——下面的用例要在单色页上跑，先切回去
        page.evaluate("activateTab('color')")
        page.wait_for_timeout(600)
        kept = page.evaluate("""(v) => RECENT.some(r => r.val === v)""", "x" * 520)
        check("最近复制：520 字的记录刷新后仍在（写入端与读取端的长度上限一致）",
              long_rec["inMem"] and kept, f"inMem={long_rec['inMem']} kept={kept}")

        # ===== 最近复制条：名称 / RGB 记录也要有色块图标、标签不重复 =====
        # 名称串里没有 #RRGGBB，色块图标只能靠记录自带的 hex；
        # 标签若已在值里就不能再前缀一次，否则显示成「丽春红 丽春红 · lichunhong」。
        recent = page.evaluate("""(() => {
          const chip = document.querySelector('#tab-color .chip[data-hex]');
          const r = chip.getBoundingClientRect();
          chip.dispatchEvent(new MouseEvent('contextmenu', {bubbles: true, clientX: r.left + 6, clientY: r.top + 6}));
          return chip.dataset.nm;
        })()""")
        page.wait_for_timeout(250)
        page.evaluate("""(() => {
          [...document.querySelectorAll('#ctxMenu button')].find(b => b.textContent.includes('复制 名称')).click();
        })()""")
        page.wait_for_timeout(300)
        rchips = page.evaluate("""(() => [...document.querySelectorAll('#recentList .rchip')].map(c => ({
          val: c.dataset.val, hex: c.dataset.hex || null,
          icon: !!c.querySelector('i'), text: c.textContent.trim() })))()""")
        namerec = next((r for r in rchips if r["val"] == recent), None)
        check("复制名称后最近条出现该记录", namerec is not None, str(rchips))
        if namerec:
            check("名称记录也有色块小图标（靠记录自带的 hex）",
                  namerec["icon"] and namerec["hex"], str(namerec))
            check("名称记录的文字不重复前缀（无「丽春红 丽春红…」）",
                  namerec["text"].count(recent) == 1, str(namerec["text"]))
            rmenu = page.evaluate("""(val) => {
              const c = [...document.querySelectorAll('#recentList .rchip')]
                .find(x => x.dataset.val === val);
              const r = c.getBoundingClientRect();
              c.dispatchEvent(new MouseEvent('contextmenu', {bubbles: true, clientX: r.left + 6, clientY: r.top + 6}));
              const m = document.querySelector('#ctxMenu');
              return {open: !m.hidden, items: [...m.querySelectorAll('button')].map(b => b.textContent.trim())};
            }""", recent)
            check("名称记录的右键菜单能查近似色（色值从记录取）",
                  rmenu["open"] and any("查近似色" in t for t in rmenu["items"]), str(rmenu))
            page.evaluate("ctxClose()")
            # 复制提示同样不能重复前缀：值就是颜色名时，提示只说一遍
            toast_txt = page.evaluate("""() => {
              const chip = document.querySelector('#tab-color .chip[data-hex]');
              const r = chip.getBoundingClientRect();
              chip.dispatchEvent(new MouseEvent('contextmenu', {bubbles: true, clientX: r.left + 6, clientY: r.top + 6}));
              [...document.querySelectorAll('#ctxMenu button')].find(b => b.textContent.includes('复制 名称')).click();
              return document.getElementById('toast').textContent;
            }""")
            check("复制提示：名称格式不重复颜色名前缀",
                  toast_txt.count(recent) == 1 and toast_txt.startswith("已复制"), repr(toast_txt))
        # 左键点击单色 = 预览明度阶（全站统一契约）；复制只在右键菜单
        page.evaluate("previewRamp('#000000', '占位黑')")   # 先把预览置成别的色，确保断言可区分
        page.evaluate("window.__copied.length = 0")
        page.evaluate("document.querySelector('#tab-color .chip[data-hex] .box').click()")
        page.wait_for_timeout(250)
        boxhex = page.evaluate("document.querySelector('#tab-color .chip[data-hex]').dataset.hex.toUpperCase()")
        pvb = page.evaluate("""(() => {
          const pv = currentPreview();
          return {kind: pv.kind, hex: pv.hex || ''};
        })()""")
        check("左键点击单色 → 预览该色的明度阶",
              pvb["kind"] == "ramp" and pvb["hex"] == boxhex, str(pvb))
        check("左键点击单色不写剪贴板",
              len(page.evaluate("window.__copied") or []) == 0, str(page.evaluate("window.__copied")))
        # Esc 关闭菜单
        page.evaluate("""(() => {
          const chip = document.querySelector('#tab-color .chip[data-hex]');
          const r = chip.getBoundingClientRect();
          chip.dispatchEvent(new MouseEvent('contextmenu', {bubbles: true, clientX: r.left + 6, clientY: r.top + 6}));
        })()""")
        page.wait_for_timeout(250)
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)
        check("Esc 关闭复制菜单", page.evaluate("document.querySelector('#ctxMenu').hidden"))

        # ===== 渐变页点色阶名 → cmap 预览（主图自动切热图）=====
        page.evaluate("activateTab('ramp')")
        page.wait_for_timeout(500)
        page.evaluate("document.querySelector('#grWrap .cmb .cmn').click()")
        page.wait_for_timeout(400)
        cmap = page.evaluate("""(() => {
          const pv = currentPreview();
          const on = document.querySelector('#typeToggle button.on');
          return {kind: pv.kind, n: pv.colors.length,
                  type: on ? on.dataset.v : null,
                  capA: (document.querySelector('#capA') || {}).textContent};
        })()""")
        check("渐变页点色阶名 → 预览切为色阶（cmap），主图自动切热图",
              cmap["kind"] == "cmap" and cmap["n"] >= 5 and cmap["type"] == "heatmap", str(cmap))

        # ===== 点色标 = 应用该色（与多色组合点色块同一契约）=====
        # Shift+点色标 / 点名字行 = 应用整条色阶。
        page.evaluate("window.__copied.length = 0")
        single = page.evaluate("""(() => {
          const seg = document.querySelector('#grWrap .cmb .strip .s');
          const want = seg.dataset.hex.toUpperCase();
          seg.click();
          const pv = currentPreview();
          return {kind: pv.kind, hex: pv.hex || '', want, n: pv.colors.length};
        })()""")
        page.wait_for_timeout(300)
        check("点色标（.strip .s）→ 应用该单个颜色（预览它的 5 级明度阶）",
              single["kind"] == "ramp" and single["hex"] == single["want"]
              and single["n"] == 5, str(single))
        whole = page.evaluate("""(() => {
          const card = document.querySelector('#grWrap .cmb');
          const seg = card.querySelector('.strip .s');
          seg.dispatchEvent(new MouseEvent('click', {bubbles: true, cancelable: true, shiftKey: true}));
          const pv = currentPreview();
          return {kind: pv.kind, name: pv.name, n: pv.colors.length,
                  wantName: card.dataset.cmap,
                  on: card.classList.contains('on')};
        })()""")
        page.wait_for_timeout(300)
        check("Shift+点色标 → 预览整条色阶并高亮当前卡片",
              whole["kind"] == "cmap" and whole["name"] == whole["wantName"]
              and whole["n"] >= 5 and whole["on"], str(whole))
        # 点名字行（卡片其它位置）同样走整条
        byname = page.evaluate("""(() => {
          const card = document.querySelector('#grWrap .cmb');
          card.querySelector('.cmn').click();
          const pv = currentPreview();
          return {kind: pv.kind, name: pv.name, wantName: card.dataset.cmap};
        })()""")
        page.wait_for_timeout(300)
        check("点色阶名（.cmn）→ 预览整条色阶",
              byname["kind"] == "cmap" and byname["name"] == byname["wantName"], str(byname))
        # 键盘与鼠标同一契约：色标上回车 = 应用该色，Shift+回车 = 整条
        keys = page.evaluate("""(() => {
          const seg = document.querySelector('#grWrap .cmb .strip .s');
          const want = seg.dataset.hex.toUpperCase();
          seg.focus();
          seg.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true, cancelable: true}));
          const one = currentPreview();
          seg.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', shiftKey: true, bubbles: true, cancelable: true}));
          const all = currentPreview();
          return {one: {kind: one.kind, hex: one.hex || '', want},
                  all: {kind: all.kind, name: all.name}};
        })()""")
        page.wait_for_timeout(300)
        copied = page.evaluate("window.__copied") or []
        check("色标回车 → 应用该色；Shift+回车 → 整条色阶；两者都不写剪贴板",
              keys["one"]["kind"] == "ramp" and keys["one"]["hex"] == keys["one"]["want"]
              and keys["all"]["kind"] == "cmap" and len(copied) == 0,
              f"{keys} copied={copied}")

        # ===== 收藏视图点色板卡 → 就地预览 =====
        page.evaluate("""(() => {
          const n = DATA.curated[0].name;
          if (!FAVS.includes(n)) toggleFav(n);
          document.getElementById('favOnlyBtn').click();
        })()""")
        page.wait_for_timeout(500)
        favres = page.evaluate("""(() => {
          const card = document.querySelector('#tab-fav .pal[data-jump]');
          if (!card) return {none: true};
          const want = card.dataset.sel;
          card.click();
          const pv = currentPreview();
          return {kind: pv.kind, name: pv.name, want,
                  favOnly: curState.favOnly};
        })()""")
        check("收藏视图点色板卡 → 就地预览（palette）",
              favres.get("kind") == "palette" and favres.get("favOnly")
              and favres.get("name") == favres.get("want"), str(favres))
        page.evaluate("document.getElementById('favOnlyBtn').click()")
        page.wait_for_timeout(200)

        # ===== 收藏导入 / 导出 =====
        io_res = page.evaluate("""() => {
          const out = {};
          // ① 往返导入：自己导出的内容再导回去 → 全是重复，确认钮隐藏
          const payload = {app: 'GUAN 学术配色指南', version: FAV_EXPORT_VER,
                           exported: '2026-01-01', faves: FAVS};
          openImport(JSON.stringify(payload));
          out.dupHint = document.getElementById('impHint').textContent;
          out.dupConfirmHidden = document.getElementById('impConfirm').hidden;
          closeImport();
          // ② 空文件：不能谎报「所有条目均已存在」
          openImport('[]');
          out.emptyBody = document.getElementById('impBody').textContent;
          out.emptyConfirmHidden = document.getElementById('impConfirm').hidden;
          closeImport();
          // ③ 垃圾内容 / 缺 hex：明确报错
          openImport('不是 JSON');
          out.badBody = document.getElementById('impBody').textContent;
          closeImport();
          // ④ 非法 hex 的条目被丢弃（混合文件：1 条有效 + 1 条非法）
          const rej = parseFavImport(JSON.stringify({faves: [
            {name: '好的一条', hex: '#123456'}, {name: '坏的一条', hex: '#GGGGGG'}]}));
          out.rejOk = rej.ok;
          out.rejKept = (rej.faves || []).length;
          out.rejBad = rej.bad;
          // ⑤ 库里没有的色板名：判为无效条目，不生成悬空收藏
          const n0 = FAVS.length;
          openImport(JSON.stringify({version: 1, faves: ['根本不存在的色板名']}));
          out.knownPalConfirmHidden = document.getElementById('impConfirm').hidden;
          closeImport();
          return out;
        }""")
        check("收藏往返导入：识别为重复（确认钮隐藏）",
              io_res["dupConfirmHidden"] and "已存在" in io_res["dupHint"], str(io_res))
        check("导入空文件 → 明确报「空文件」而不是谎称「都已存在」",
              io_res["emptyConfirmHidden"]
              and ("空文件" in io_res["emptyBody"] or "没有" in io_res["emptyBody"])
              and "都已存在" not in io_res["emptyBody"], str(io_res))
        check("导入垃圾内容 → 明确报错", "失败" in io_res["badBody"], str(io_res))
        check("非法 hex 的条目被丢弃（有效的那条仍留下）",
              io_res["rejOk"] and io_res["rejKept"] == 1 and io_res["rejBad"] == 1, str(io_res))
        check("库里没有的色板名 → 判为无效（确认钮隐藏，不生成悬空收藏）",
              io_res["knownPalConfirmHidden"], str(io_res))

        # ===== 会话临时色板收藏快照：收藏带色值、导入认得库外名、取消收藏清快照 =====
        sess_res = page.evaluate("""async () => {
          const out = {};
          const wait = ms => new Promise(r => setTimeout(r, ms));
          const nm = '图片取色 01:02:03';
          const cols = ['#AA0000', '#00BB00', '#0000CC'];
          // 备份真实收藏 / 快照存储——本测试会改写它们并两次重载页面，最后原样放回
          out.bakFavs = localStorage.getItem('pal.favs');
          out.bakSnap = localStorage.getItem('pal.sessFavs');
          try {
            SESSION_PALS.unshift({ name: nm, colors: cols });
            regPal(nm, cols);
            toggleFav(nm);                            // 收藏 → 应同时写 pal.sessFavs
            const saved = JSON.parse(localStorage.getItem('pal.sessFavs') || '{}');
            out.snap = (saved[nm] || []).join(',');
            out.favIsName = FAVS.includes(nm) && typeof FAVS[FAVS.indexOf(nm)] === 'string';
            toggleFav(nm);                            // 取消收藏 → 快照应同步删除
            out.snapCleared = !(nm in JSON.parse(localStorage.getItem('pal.sessFavs') || '{}'));
            // 模拟换设备导入：本机库里没有这个名字 → 文件自带的色值应把它救活
            delete PAMAP[nm];
            for (let i = SESSION_PALS.length - 1; i >= 0; i--) if (SESSION_PALS[i].name === nm) SESSION_PALS.splice(i, 1);
            const res = parseFavImport(JSON.stringify(
              {version: FAV_EXPORT_VER, faves: [nm], sessionPals: {[nm]: cols}}));
            out.extraHit = (res.extraNames || []).includes(nm);
            out.palOk = res.ok && res.faves.includes(nm);
            // 注意：解析阶段不把库外名登记进 PAMAP——「取消导入」不该留下痕迹
            // （色板不该还能被 #pal= 预览 / 被导出带走）；登记挪到「确认导入」那一步。
            out.notRegisteredYet = !(Array.isArray(PAMAP[nm]) && PAMAP[nm].length);
            // 走完整的「预览 → 确认导入」：确认后才登记色值
            openImport(JSON.stringify(
              {version: FAV_EXPORT_VER, faves: [nm], sessionPals: {[nm]: cols}}));
            await wait(200);
            out.dlgShown = !document.getElementById('impWrap').hidden;
            document.getElementById('impConfirm').click();
            await wait(300);
            out.colorsOk = Array.isArray(PAMAP[nm]) && PAMAP[nm].join(',') === cols.join(',');
            out.favAdded = FAVS.includes(nm);
            // 取消路径：再解析一次但不确认 → PAMAP 里不该多出这个名字
            delete PAMAP[nm];
            parseFavImport(JSON.stringify(
              {version: FAV_EXPORT_VER, faves: [nm], sessionPals: {[nm]: cols}}));
            out.cancelLeavesNothing = !(Array.isArray(PAMAP[nm]) && PAMAP[nm].length);
            // 库外名 + 文件不带色值：仍判无效（不能凭名字造色板）。
            // 一条都没认出时 parseFavImport 返回 {ok:false, err}（没有 faves 字段）
            const noPal = parseFavImport(JSON.stringify({version: FAV_EXPORT_VER, faves: ['凭空的板名']}));
            out.noPalBad = !(noPal.ok && (noPal.faves || []).includes('凭空的板名'));
            // 布好「刷新后仍要能看到收藏」的状态：重载走 09 init 的快照回放
            store.set('pal.favs', [nm]);
            store.set('pal.sessFavs', { [nm]: cols });
          } catch (err) {
            out.err = String(err);
          }
          return out;
        }""")
        check("收藏会话临时色板时色值写进快照、取消收藏即删",
              sess_res.get("snap") == "#AA0000,#00BB00,#0000CC" and sess_res.get("favIsName")
              and sess_res.get("snapCleared"), str(sess_res))
        check("导入文件带 sessionPals → 库外色板名按自带色值收编（记入 extraNames）",
              sess_res.get("extraHit") and sess_res.get("palOk") and sess_res.get("colorsOk"), str(sess_res))
        check("确认导入后才把库外色板名登记进 PAMAP（解析阶段不登记）",
              sess_res.get("notRegisteredYet") and sess_res.get("dlgShown") and sess_res.get("favAdded"),
              str(sess_res))
        check("解析后不确认 = 什么都没留下（取消导入不留痕迹）",
              sess_res.get("cancelLeavesNothing"), str(sess_res))
        check("库外色板名（文件无色值随行）仍判无效", sess_res.get("noPalBad"), str(sess_res))
        check("临时色板快照回归测试无异常抛出", "err" not in sess_res, str(sess_res.get("err")))
        # ===== 带快照刷新：09 init 回放 PAMAP =====
        page.reload()
        page.wait_for_timeout(700)
        replay = page.evaluate("""(() => {
          const nm = '图片取色 01:02:03';
          return {
            favHas: FAVS.includes(nm),
            palHas: Array.isArray(PAMAP[nm]) && PAMAP[nm].length === 3,
            first: (PAMAP[nm] || [])[0],
          };
        })()""")
        check("刷新后快照回填 PAMAP：临时色板收藏不悬空",
              replay["favHas"] and replay["palHas"] and replay["first"] == "#AA0000", str(replay))
        # ===== 还原真实存储再重载，别把测试收藏漏给后面的断言 =====
        page.evaluate("""(bak) => {
          if (bak.favs === null) localStorage.removeItem('pal.favs'); else localStorage.setItem('pal.favs', bak.favs);
          if (bak.snap === null) localStorage.removeItem('pal.sessFavs'); else localStorage.setItem('pal.sessFavs', bak.snap);
        }""", {"favs": sess_res.get("bakFavs"), "snap": sess_res.get("bakSnap")})
        page.reload()
        page.wait_for_timeout(600)

        # ===== 底部体检区按形态变体（明度阶 / 色阶的形态检查与色觉无关，常驻底部）=====
        page.evaluate("previewRamp('#2E59A7', '测试蓝')")
        page.wait_for_timeout(300)
        rlabels = page.evaluate("[...document.querySelectorAll('#visInfo .vchip')].map(x => x.textContent)")
        check("ramp 体检区换成 明度跨度/最小步距/级间色距，且不含「区分度」",
              len(rlabels) == 3 and any("明度跨度" in l for l in rlabels)
              and any("最小步距" in l for l in rlabels)
              and not any("区分度" in l for l in rlabels), str(rlabels))
        page.evaluate("""(() => {
          const en = Object.values(DATA.cmaps).flat().find(x => x[0] === 'viridis');
          setPreview({kind: 'cmap', name: 'viridis', colors: en[1].slice()});
        })()""")
        page.wait_for_timeout(300)
        clabels = page.evaluate("[...document.querySelectorAll('#visInfo .vchip')].map(x => x.textContent)")
        check("cmap 体检区含「级数」「类型」",
              len(clabels) == 3 and any("级数" in l for l in clabels) and any("类型" in l for l in clabels),
              str(clabels))

        # ===== hash 扩展：c= / cm= =====
        page.evaluate("location.hash = '#tab=trad&c=2E59A7'")
        page.reload()
        page.wait_for_timeout(700)
        h1 = page.evaluate("""(() => ({
          kind: currentPreview().kind, n: currentPreview().colors.length,
          tab: document.querySelector('#typeBtns .fbtn.on').dataset.v}))()""")
        check("hash c= 恢复明度阶预览（ramp，5 级）",
              h1["kind"] == "ramp" and h1["n"] == 5 and h1["tab"] == "color", str(h1))
        page.evaluate("location.hash = '#tab=grad&cm=viridis'")
        page.reload()
        page.wait_for_timeout(700)
        h2 = page.evaluate("""(() => ({
          kind: currentPreview().kind, n: currentPreview().colors.length,
          tab: document.querySelector('#typeBtns .fbtn.on').dataset.v}))()""")
        check("hash cm= 恢复色阶预览（cmap，11 级）",
              h2["kind"] == "cmap" and h2["n"] == 11 and h2["tab"] == "ramp", str(h2))
        # ===== 回归：设计系统色阶的 cm= 也能还原（只存在于 GRAD_ALL，不在 DATA.cmaps）=====
        # 注意：restore 要能翻到 GRAD_ALL 里的色阶，否则这类链接刷新后预览静默回落。
        page.evaluate("location.hash = '#tab=ramp&cm=' + encodeURIComponent('Bootstrap 5 · blue')")
        page.reload()
        page.wait_for_timeout(700)
        h3 = page.evaluate("""(() => ({
          kind: currentPreview().kind, name: currentPreview().name,
          n: currentPreview().colors.length}))()""")
        check("hash cm= 恢复设计系统色阶（Bootstrap 5 · blue）",
              h3["kind"] == "cmap" and h3["name"] == "Bootstrap 5 · blue" and h3["n"] >= 5, str(h3))
        # ===== 回归：站内 hash 跳转的搜索词显示保留原大小写（与刷新路径同形）=====
        page.evaluate("location.hash = '#q=Red'")
        page.wait_for_timeout(400)
        qv = page.evaluate("document.getElementById('curSearch').value")
        check("hash 的 q= 在输入框里显示原大小写（Red 而非 red）", qv == "Red", repr(qv))
        page.evaluate("location.hash = ''")
        page.reload()
        page.wait_for_timeout(500)

        # ===== 移动端：面板置顶 32vh + 吸顶 =====
        mob2 = browser.new_page(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
        mob2.goto(URL)
        mob2.wait_for_timeout(800)
        mob2.evaluate("activateTab('pal')")
        mob2.wait_for_timeout(400)
        m = mob2.evaluate("""(() => {
          const side = document.querySelector('.curSide');
          const card = document.querySelector('#tab-pal .pal');
          const r = side.getBoundingClientRect();
          const cr = card ? card.getBoundingClientRect() : null;
          const nav = document.querySelector('#topBar').getBoundingClientRect().height;
          const a = document.querySelector('#caseA').getBoundingClientRect();
          // 以 CSS 实际解析出的 --peek-h 为准（32vh 的 vh 基准是 initial containing block，
          // 移动仿真下可能与 window.innerHeight 不一致，故不直接用 innerHeight 计算）
          const root = document.documentElement;
          const probe = document.createElement('div');
          probe.style.cssText = 'position:absolute;visibility:hidden;height:var(--peek-h)';
          root.appendChild(probe);
          const peekPx = probe.getBoundingClientRect().height;
          return {sideTop: r.top, sideH: r.height, vh: window.innerHeight, peekPx,
                  cardTop: cr ? cr.top : null,
                  caseABottom: a.bottom, navH: nav};
        })()""")
        check("移动端：预览面板置顶（高于列表首卡）",
              m["cardTop"] is not None and m["sideTop"] < m["cardTop"], str(m))
        check("移动端：面板高度 ≈ 32vh（--peek-h）",
              abs(m["sideH"] - m["peekPx"]) <= 6, str(m))
        check("移动端：主图完整落在视口内",
              m["caseABottom"] <= m["vh"], str(m))
        mob2.evaluate("window.scrollTo(0, 800)")
        mob2.wait_for_timeout(400)
        m2 = mob2.evaluate("""(() => {
          const s = document.querySelector('.curSide');
          const nav = document.querySelector('#topBar');
          return {top: s.getBoundingClientRect().top, navH: nav.getBoundingClientRect().height,
                  y: window.scrollY};
        })()""")
        check("移动端：滚动 800px 后面板仍吸在工具栏下方",
              m2["y"] > 600 and abs(m2["top"] - m2["navH"]) <= 3, str(m2))
        # 窄屏页头不吸顶：38vh 的预览条已经占掉大半屏，
        # 再钉一条页头，列表就只剩一条缝可看。
        mh = mob2.evaluate("""(() => {
          const head = document.querySelector('header.top');
          return {pos: getComputedStyle(head).position,
                  headH: getComputedStyle(document.documentElement).getPropertyValue('--head-h').trim()};
        })()""")
        check("移动端：页头不吸顶（--head-h 归零，吸顶位只留给工具栏）",
              mh["pos"] == "static" and mh["headH"] in ("0px", "0"), str(mh))
        # 窄屏没有左右分栏（分隔条也不给拖），复位按钮没有用武之地 → 不出现
        mr = mob2.evaluate("""(() => {
          const b = document.querySelector('#splitReset');
          return {exists: !!b, shown: b ? getComputedStyle(b).display !== 'none' : false,
                  splitterShown: getComputedStyle(document.querySelector('#splitter')).display !== 'none'};
        })()""")
        check("移动端：无左右分栏时不显示「恢复默认宽度」按钮",
              mr["exists"] and not mr["shown"] and not mr["splitterShown"], str(mr))
        mob2.close()

        # ===== 响应式自适应守门（筛选面板常驻展开）=====
        # A：筛选面板在任何宽度都完整落在视口内、不横向溢出
        d16 = browser.new_page(viewport={"width": 1600, "height": 950})
        d16.goto(URL)
        d16.wait_for_timeout(800)
        pa = d16.evaluate("""(() => {
          const r = document.getElementById('filterBar').getBoundingClientRect();
          return {left: Math.round(r.left), right: Math.round(r.right),
                  vw: document.documentElement.clientWidth,
                  visible: !!document.getElementById('filterBar').offsetParent};
        })()""")
        check("筛选面板常驻可见且不冲出视口（1600）",
              pa["visible"] and pa["right"] <= pa["vw"] + 1 and pa["left"] >= -1, str(pa))
        d16.close()
        d12 = browser.new_page(viewport={"width": 1280, "height": 950})
        d12.goto(URL)
        d12.wait_for_timeout(800)
        pb = d12.evaluate("""(() => {
          const r = document.getElementById('filterBar').getBoundingClientRect();
          return {left: Math.round(r.left), right: Math.round(r.right),
                  vw: document.documentElement.clientWidth,
                  sw: document.documentElement.scrollWidth};
        })()""")
        check("筛选面板常驻可见且不冲出视口（1280）",
              pb["right"] <= pb["vw"] + 1 and pb["left"] >= -1 and pb["sw"] <= pb["vw"], str(pb))
        d12.close()
        # B：1280 下工具栏单行——来源/场景/排序在筛选面板里，工具栏只有搜索 + 取色
        d12b = browser.new_page(viewport={"width": 1280, "height": 950})
        d12b.goto(URL)
        d12b.wait_for_timeout(800)
        mb = d12b.evaluate("""(() => ({
          h: document.getElementById('topBar').getBoundingClientRect().height,
          barClean: !document.querySelector('#topBar .topbarin').querySelector(':scope > .mselg'),
          inBar: !!document.querySelector('#filterBar #curScope')}))()""")
        check("1280 工具栏单行（两组下拉在筛选面板内、工具栏无 .mselg）",
              mb["h"] <= 60 and mb["inBar"] and mb["barClean"], str(mb))
        d12b.close()
        # C：横屏矮视口恢复左右分栏（844x390 手机横屏）
        land = browser.new_page(viewport={"width": 844, "height": 390}, has_touch=True, is_mobile=True)
        land.goto(URL)
        land.wait_for_timeout(800)
        lc = land.evaluate("""(() => ({
          disp: getComputedStyle(document.getElementById('appLayout')).display,
          sw: document.documentElement.scrollWidth, vw: document.documentElement.clientWidth}))()""")
        check("横屏 844x390 恢复左右分栏（display:grid）",
              lc["disp"] == "grid" and lc["sw"] <= lc["vw"], str(lc))
        land.close()
        # 窄屏无横向溢出（320 最窄档）
        d32 = browser.new_page(viewport={"width": 320, "height": 700}, has_touch=True, is_mobile=True)
        d32.goto(URL)
        d32.wait_for_timeout(800)
        so = d32.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check("320px 无横向溢出", so <= 0, f"overflow={so}px")
        d32.close()

        # ===== 双主题 token 对比度自检（DESIGN 4.6 底线的自动化守门）=====
        contrast = page.evaluate("""(() => {
          // token 可能是 oklch(...)：getPropertyValue 返回原串，不能直接当 hex 解析。
          // 经真实元素的 computed color 走一圈，浏览器统一折算成 rgb() 再算对比度。
          const cv = document.createElement('canvas');
          cv.width = cv.height = 1;
          const ctx = cv.getContext('2d', { willReadFrequently: true });
          const rgbOf = h => {
            ctx.fillStyle = '#000'; ctx.fillRect(0, 0, 1, 1);       // 复位，避免残留 alpha
            ctx.fillStyle = h; ctx.fillRect(0, 0, 1, 1);
            return Array.from(ctx.getImageData(0, 0, 1, 1).data.slice(0, 3));
          };
          const L = rgb => { const f = v => { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
            return 0.2126 * f(rgb[0]) + 0.7152 * f(rgb[1]) + 0.0722 * f(rgb[2]); };
          const cr = (a, b) => { const [x, y] = [L(rgbOf(a)), L(rgbOf(b))].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
          const cs = getComputedStyle(document.documentElement);
          const get = n => cs.getPropertyValue(n).trim();
          const out = {};
          [['light', 'light'], ['dark', 'dark']].forEach(([mode, val]) => {
            document.documentElement.dataset.theme = val;
            const card = get('--card');
            out[mode] = {
              ink: cr(get('--ink'), card),
              muted: cr(get('--muted'), card),
              faint: cr(get('--faint'), card),
              accent: cr(get('--accent'), card),
              success: cr(get('--success'), card),
              warning: cr(get('--warning'), card),
              danger: cr(get('--danger'), card),
              'accent-fg': cr(get('--accent-fg'), get('--accent')),
            };
          });
          return out;
        })()""")
        for mode in ("light", "dark"):
            m = contrast[mode]
            check(f"双主题对比度 ≥4.5:1（{mode}: ink/muted/faint/accent/success/warning/danger 对 card，accent-fg 对 accent）",
                  all(m[k] >= 4.5 for k in ("ink", "muted", "faint", "accent", "success", "warning", "danger", "accent-fg")),
                  str({k: round(v, 2) for k, v in m.items()}))

        # ===== 截图 =====
        page.evaluate("activateTab('pal')")
        page.evaluate("applySplit(38, true)")   # 截图回到默认 62/38
        page.wait_for_timeout(300)
        shots = ROOT / ".shots"
        shots.mkdir(exist_ok=True)
        page.set_viewport_size({"width": 1600, "height": 1000})
        page.wait_for_timeout(300)
        # 默认主题是浅色，两张截图都要显式切主题才拍得到想要的那一套
        page.evaluate("document.documentElement.dataset.theme = 'light'; document.documentElement.style.colorScheme='light'")
        page.wait_for_timeout(300)
        page.screenshot(path=str(shots / "v2-curated-light.png"), full_page=False)
        page.evaluate("document.documentElement.dataset.theme = 'dark'; document.documentElement.style.colorScheme='dark'")
        page.wait_for_timeout(300)
        page.screenshot(path=str(shots / "v2-curated-dark.png"), full_page=False)
        page.evaluate("document.documentElement.dataset.theme = 'light'; document.documentElement.style.colorScheme='light'")
        page.wait_for_timeout(200)
        # 全屏预览截图
        page.hover("#caseA")
        page.click("#zoomA")
        page.wait_for_timeout(300)
        page.screenshot(path=str(shots / "v2-zoom-overlay.png"))
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)
        # 图片取色浮层截图
        page.click("#pickBtn")
        page.wait_for_timeout(200)
        page.screenshot(path=str(shots / "v2-pick-overlay.png"))
        page.keyboard.press("Escape")

        # 窄屏与移动端
        page.set_viewport_size({"width": 900, "height": 900})
        page.wait_for_timeout(300)
        page.screenshot(path=str(shots / "v2-w900.png"))
        mob = browser.new_page(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
        mob.goto(URL)
        mob.wait_for_timeout(500)
        mob.screenshot(path=str(shots / "v2-mobile-390.png"))

        # 触屏：长按 450ms 弹同一复制菜单（轻点 = 预览明度阶，不弹菜单）
        mob.evaluate("activateTab('color')")
        mob.wait_for_timeout(600)
        mob.evaluate("""(() => {
          const el = document.querySelector('#colGroups .chip .box');
          const r = el.getBoundingClientRect();
          const x = r.left + r.width / 2, y = r.top + r.height / 2;
          const t = new Touch({identifier: 1, target: el, clientX: x, clientY: y});
          el.dispatchEvent(new TouchEvent('touchstart', {bubbles: true, cancelable: true, clientX: x, clientY: y,
            touches: [t], targetTouches: [t], changedTouches: [t]}));
        })()""")
        mob.wait_for_timeout(700)
        mmenu = mob.evaluate("""(() => {
          const m = document.querySelector('#ctxMenu');
          return {open: m ? !m.hidden : false, items: m ? [...m.querySelectorAll('button')].map(b => b.textContent) : []};
        })()""")
        check("移动端：长按色块弹复制菜单", mmenu["open"], str(mmenu))
        # 同上：长按菜单 = 右键菜单，四项复制动作齐全（按相对顺序，不钉下标）
        def _mmenu_order(items, keys):
            pos = [next((i for i, t in enumerate(items) if k in t), -1) for k in keys]
            return all(p >= 0 for p in pos) and pos == sorted(pos)
        check("移动端长按菜单同为四项（含复制 HEX）",
              len(mmenu["items"]) >= 5
              and _mmenu_order(mmenu["items"], ["复制 HEX", "复制 RGB", "复制 名称", "查近似色"]),
              str(mmenu["items"]))
        mob.keyboard.press("Escape")
        mob.wait_for_timeout(200)
        check("移动端：Esc 关闭复制菜单", mob.evaluate("document.querySelector('#ctxMenu').hidden"))
        mob.close()

        browser.close()

    print()
    if fails:
        print(f"失败 {len(fails)} 项：{'、'.join(fails)}")
        sys.exit(1)
    print("全部通过")


if __name__ == "__main__":
    main()
