#!/usr/bin/env python3
"""URL 状态专项测试：分享链接必须还原同一屏。

承诺「刷新或分享链接均可还原同一屏筛选视图」跨四层：curState / FACET 真值 → writeHash 的写
→ readHash / applyHashFilters 的读 → 刷新后的还原；任一层不对称都会丢条件或打不开。
用例：每种类型设满全部条件 → 取 hash → 重新加载 → 逐字段比对；
另测三种预览形态（色板 / 单色明度阶 / 色阶）与恶意 hash。

运行：python3 tools/smoke_test_urlstate.py（需 playwright + chromium）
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


STATE = """() => ({
  type: contentType, q: curState.q, cat: curState.cat, source: curState.source, scene: curState.scene,
  count: curState.count, tone: curState.tone,
  cvd: curState.cvdSafe, sort: curState.sort, favOnly: curState.favOnly,
  colSrc: FACET.colSrc, colHue: FACET.colHue, colLight: FACET.colLight, colSort: FACET.colSort,
  grCat: FACET.grCat, grType: FACET.grType, grSort: FACET.grSort, grCvd: FACET.grCvd,
  favKind: FACET.favKind,
  preview: state.preview ? state.preview.kind : null,
  visible: ['tab-pal', 'tab-ramp', 'tab-color', 'tab-fav'].filter(id => !document.getElementById(id).hidden),
})"""

# 每个类型：设满该类型的全部条件（走真实状态字段，不走 UI，避免依赖控件布局）
CASES = [
    ("多色组合",
     """() => {
        curState.cat = 'chart';   // 来源与场景合并成「用途」一根轴
        curState.count = '4'; curState.style = 'academic'; curState.tone = 'soft';
        curState.cvdSafe = true; curState.sort = 'name'; curState.q = '红';
        setContent('pal');
      }"""),
    ("色阶",
     """() => {
        FACET.grCat = 'ColorBrewer 分类色'; FACET.grType = 'seq';
        FACET.grSort = 'span'; FACET.grCvd = true;
        setContent('ramp');
      }"""),
    ("单色",
     """() => {
        FACET.colSrc = 'trad'; FACET.colHue = 'red';
        FACET.colLight = 'deep'; FACET.colSort = 'light';
        setContent('color');
      }"""),
]


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        # 旧链接（#sty=…）折算成用途分类后，各自实测多少张——第 8 段拿它当基准，
        # 「站内写出去的 cat= 链接」应当还原出同一个集合。
        sty_count = {}

        # ===== 1. 每种类型的全条件往返 =====
        for label, setup in CASES:
            page.goto(URL)
            page.wait_for_timeout(700)
            page.evaluate(setup)
            page.wait_for_timeout(500)
            page.evaluate("() => writeHash()")
            page.wait_for_timeout(200)
            h = page.evaluate("location.hash")
            before = page.evaluate(STATE)
            page.goto(URL + h)
            page.wait_for_timeout(1100)
            after = page.evaluate(STATE)
            diff = {k: (before.get(k), after.get(k)) for k in before if before.get(k) != after.get(k)}
            check(f"{label}：全条件经 URL 往返后一致", not diff, str(diff))
            check(f"{label}：往返后结果区容器正确",
                  after["visible"] == [before["visible"][0]], str(after["visible"]))

        # ===== 2. 收藏视图（跨粒度开关）=====
        page.goto(URL)
        page.wait_for_timeout(700)
        page.click("#favOnlyBtn")
        page.wait_for_timeout(900)
        h = page.evaluate("location.hash")
        check("收藏视图写入 fav=1", "fav=1" in h, h)
        page.goto(URL + h)
        page.wait_for_timeout(1100)
        st = page.evaluate(STATE)
        check("收藏视图经 URL 往返后仍开着", st["favOnly"] and st["visible"] == ["tab-fav"], str(st))

        # 收藏类型（色板 / 单色）也要进 URL
        page.evaluate("""() => document.querySelector('#fvKind button[data-v="color"]').click()""")
        page.wait_for_timeout(700)
        h2 = page.evaluate("location.hash")
        check("收藏类型写入 fk=", "fk=" in h2, h2)
        page.goto(URL + h2)
        page.wait_for_timeout(1100)
        st = page.evaluate(STATE)
        check("收藏类型经 URL 往返后保留", st["favKind"] == "color", str(st))

        # ===== 3. 三种预览形态 =====
        for label, h_in, want in [
            ("色板", "#pal=经典科研四色", "palette"),
            ("单色明度阶", "#c=1F77B4", "ramp"),
            ("色阶", "#cm=viridis", "cmap"),
        ]:
            page.goto(URL + h_in)
            page.wait_for_timeout(1000)
            st = page.evaluate(STATE)
            check(f"hash 可还原「{label}」预览", st["preview"] == want, str(st["preview"]))

        # ===== 4. 恶意 / 非法 hash：不能打空页面，也不能留下对不上的状态 =====
        for label, h_in in [
            ("pal=__proto__", "#pal=__proto__"),
            ("pal=constructor", "#pal=constructor"),
            ("非法色值", "#c=ZZZZ"),
            ("不存在的分类", "#cat=nope"),
            ("不存在的来源", "#src=__nope__"),
            ("不存在的色数", "#cnt=999"),
            ("不存在的风格", "#sty=nope"),
            ("不存在的色调", "#ton=nope"),
            ("不存在的排序", "#sort=nope"),
            ("不存在的场景", "#scn=nope"),
            ("不存在的色系", "#ch=nope"),
            ("不存在的明度档", "#clight=nope"),
            ("不存在的单色排序", "#csort=nope"),
            ("不存在的类别", "#gc=nope"),
            ("不存在的类型", "#gt=nope"),
            ("不存在的收藏类型", "#fk=nope"),
        ]:
            p2 = browser.new_page(viewport={"width": 1440, "height": 900})
            errs = []
            p2.on("pageerror", lambda e: errs.append(str(e)))
            p2.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p2.goto(URL + h_in)
            p2.wait_for_timeout(900)
            n = p2.evaluate(
                """() => document.querySelectorAll('#curGrid .pal, #tab-color .chip, #grWrap .cmb').length""")
            st = p2.evaluate(STATE)
            ok = not errs and n > 0 and st["visible"]
            check(f"非法 hash（{label}）不打空页面且状态自洽", ok,
                  f"errs={errs[:1]} n={n} state={st}")
            p2.close()

        # ===== 4b：hash 里的值限长 —— 不可信输入不能整段进内存 =====
        # hash 可以是任意长的一串：几 MB 的 #c= 会被整段带进预览对象、每次重渲复制一遍（DESIGN §4.5：读回一律当不可信输入）。
        # 判据量**读回来的那一段**：只看写回后的地址栏会恒真（写回端另有兜底，认不出的值回落到默认预览）。
        for key, h_in, limit in [("c", "#c=" + "A" * 5000, 7),
                                 ("pal", "#pal=" + "x" * 5000, 80),
                                 ("cm", "#cm=" + "x" * 5000, 80)]:
            p2 = browser.new_page(viewport={"width": 1440, "height": 900})
            errs = []
            p2.on("pageerror", lambda e: errs.append(str(e)))
            p2.goto(URL)
            p2.wait_for_timeout(900)
            ln = p2.evaluate(
                """(a) => {
                  // replaceState 不触发事件：页面自己的规范化（写回）不会先一步把片段改掉
                  history.replaceState(null, '', location.pathname + location.search + a[0]);
                  const v = readHash()[a[1]] || '';
                  return v.length;
                }""", [h_in, key])
            check(f"hash 里的 {key}= 超长值读回时被限长（≤ {limit}）",
                  not errs and ln <= limit, f"长度={ln} errs={errs[:1]}")
            p2.close()

        # ===== 5. 地址栏规范化：非法参数不许留在 URL 里 =====
        # 状态层已清洗掉非法值，地址栏却还留着；分享出去的链接会自相矛盾。
        # 写回用 replaceState，不触发事件。
        page.goto(URL)
        page.wait_for_timeout(800)
        page.evaluate("location.hash = '#sort=bogus&cnt=999&sty=zzz'")
        page.wait_for_timeout(700)
        h_norm = page.evaluate("location.hash")
        st_norm = page.evaluate(STATE)
        check("非法 hash 参数被清洗后写回地址栏（URL 不再带垃圾参数）",
              "sort=bogus" not in h_norm and "cnt=999" not in h_norm and "sty=zzz" not in h_norm,
              h_norm)
        # 注意：别查 curState.style，「风格」轴不存在，该字段读出来是 undefined。
        check("清洗后状态与默认值自洽",
              st_norm["sort"] == "pop" and st_norm["count"] == "all" and st_norm["cat"] == "all",
              str(st_norm))

        # ===== 6. 旧链接（老类型 id）规范化 =====
        page.goto(URL + "#tab=grad&cm=viridis")
        page.wait_for_timeout(1200)
        h_legacy = page.evaluate("location.hash")
        check("旧链接 #tab=grad 规范成 #tab=ramp（语义不变）", "tab=ramp" in h_legacy, h_legacy)

        # ===== 7. 旧链接的「风格」参数（sty=）要折算成等价的用途分类 =====
        # 「风格」轴不存在，链接里的 sty= 仍要折算成等价分类：
        # modern → 'legacy-modern'、academic → 'legacy-academic'，面板标签带「旧链接」。
        for sty, want_cat in (("modern", "legacy-modern"),
                               ("academic", "legacy-academic"),
                               ("guofeng", "guofeng")):
            p3 = browser.new_page(viewport={"width": 1440, "height": 900})
            errs3 = []
            p3.on("pageerror", lambda e: errs3.append(str(e)))
            p3.goto(URL + f"#sty={sty}")
            p3.wait_for_timeout(1500)
            r3 = p3.evaluate("""() => ({
                cat: curState.cat,
                n: document.querySelectorAll('#curGrid .pal').length,
                opt: (document.querySelector('#curScope option[value="' + curState.cat + '"]')||{}).textContent || ''
            })""")
            check(f"旧链接 #sty={sty} 折算成等价的用途分类（{want_cat}）",
                  r3["cat"] == want_cat and r3["n"] > 0 and not errs3,
                  f"cat={r3['cat']} n={r3['n']} opt={r3['opt']!r} errs={errs3[:1]}")
            # 折算态必须在面板上看得见：否则用户只看到结果区少了很多张，
            # 面板却显示成一个正常分类，无从判断是链接失效还是筛选条件。

            # academic / modern 落在只在旧链接下存在的键上（标签带「旧链接」）；
            # guofeng 落在一个常规分类上，标签就是它本来的名字。
            want_legacy = want_cat.startswith("legacy-")
            ok3 = bool(r3["opt"]) and (("旧链接" in r3["opt"]) if want_legacy else True)
            check(f"旧链接 #sty={sty} 的还原态在面板上如实显示", ok3, r3["opt"])
            sty_count[want_cat] = r3["n"]
            p3.close()

        # ===== 8. 站内自己写出去的链接必须能原样还原（分享出去不能丢筛选）=====
        # applyHashFilters 要认整个 LEGACY_CAT_KEYS 名单，不能只认一个写死的键；
        # 注意：必须全新加载页面，同 hash 导航只触发 hashchange，永远测不出「链接坏了」。
        for cat in ("legacy-academic", "legacy-modern"):
            p4 = browser.new_page(viewport={"width": 1440, "height": 900})
            errs4 = []
            p4.on("pageerror", lambda e: errs4.append(str(e)))
            p4.goto(URL + f"#cat={cat}")
            p4.wait_for_timeout(1500)
            r4 = p4.evaluate("""() => ({
                cat: curState.cat,
                n: document.querySelectorAll('#curGrid .pal').length,
                opt: (document.querySelector('#curScope option[value="' + curState.cat + '"]')||{}).textContent || ''
            })""")
            # 条数不写死：跟**同一分类的旧链接**（#sty=…）实测条数比——
            # 两个入口指的是同一个集合，条数理应一致（口径跟着站点走，不写死整数）。
            want_n = sty_count.get(cat)
            check(f"站内写出的 cat={cat} 链接在全新页面里原样还原",
                  r4["cat"] == cat and want_n is not None and r4["n"] == want_n and not errs4,
                  f"cat={r4['cat']} n={r4['n']}（旧链接同分类 {want_n}）opt={r4['opt']!r} errs={errs4[:1]}")
            p4.close()

        # ===== 9. 浏览器历史：后退/前进能回到站内状态，且不留多余条目 =====
        # 用户显式改动状态会留一条历史条目。两条边界要守住：

        #   ① **初始化不留**——启动时结果区「自动选首卡」会把 hash 由空写成 #pal=…，
        #      那是一次状态同步而不是「换了一屏」；若此刻 push，页面上就多一条
        #      与当前 URL 相同的历史条目，用户按一次「后退」什么也没退掉。

        #   ② **连续改动合并成一条**——连点几个分面若各留一条，
        #      前进/后退键就变成灾难。
        p9 = browser.new_page(viewport={"width": 1440, "height": 900})
        errs9 = []
        p9.on("pageerror", lambda e: errs9.append(str(e)))
        p9.goto(URL)
        p9.wait_for_timeout(1500)
        hist0 = p9.evaluate("() => history.length")
        p9.go_back()
        p9.wait_for_timeout(1200)
        # 判据：**后退之后应当已经离开本站**（地址不再是本站的 URL）。
        # 注意：判据别写成「URL 以空串结尾」那种恒真式——endswith("") 对任何字符串都成立。
        check("初始化不留多余的历史条目（后退直接离开本站）",
              not p9.url.startswith(URL),
              f"hist={hist0} back→{p9.url[:70]}")
        p9.close()

        p10 = browser.new_page(viewport={"width": 1440, "height": 900})
        p10.goto(URL + "#tab=color&q=viridis")
        p10.wait_for_timeout(1600)
        base = p10.evaluate("() => history.length")
        p10.click("#typeBtns .fbtn[data-v='pal']")
        p10.wait_for_timeout(900)
        after_switch = p10.evaluate("() => history.length")
        check("切内容类型留一条历史条目", after_switch == base + 1,
              f"{base} → {after_switch}")
        p10.go_back()
        p10.wait_for_timeout(1400)
        st10 = p10.evaluate(
            """() => ({
                vis: ['tab-pal','tab-ramp','tab-color','tab-fav'].filter(x => {
                    const e = document.getElementById(x); return e && !e.hidden; }),
                q: (document.getElementById('curSearch')||{}).value || ''
            })""")
        check("后退能回到上一屏（内容类型与搜索词一并还原）",
              st10["vis"] == ["tab-color"] and st10["q"] == "viridis", str(st10))
        p10.go_forward()
        p10.wait_for_timeout(1400)
        st10b = p10.evaluate(
            """() => ['tab-pal','tab-ramp','tab-color','tab-fav'].filter(x => {
                const e = document.getElementById(x); return e && !e.hidden; })""")
        check("前进能回到后一屏", st10b == ["tab-pal"], str(st10b))

        # 合并窗口（800ms）要单独验：得让每次改动**都真的触发一次写回**，
        # 又落在同一个窗口内——所以点与点之间等 500ms：短于 400ms 的防抖会被
        # 合并成一次写回（那验的是防抖，不是合并窗口），长于 800ms 就该各留一条。
        base2 = p10.evaluate("() => history.length")
        for v in ("soft", "vivid", "light"):
            p10.click("#curTone .fbtn[data-v='" + v + "']")
            p10.wait_for_timeout(500)
        p10.wait_for_timeout(1000)
        after_facets = p10.evaluate("() => history.length")
        check("连续改动合并成一条历史条目（800ms 内连点三个分面只留一条）",
              after_facets - base2 == 1, f"{base2} → {after_facets}")
        # hash 为空时 location.hash 返回**空串**（不是 '#'）——拿 '#' 比永远不等，于是
        # 每写一次「空状态」就真开一条历史条目；条目片段相同、按后退**不触发 hashchange**
        # （站内没监听 popstate）→ 后退键像是坏了。空状态真实存在（图片取色的临时色板不写 URL）。
        grew = p10.evaluate("""() => {
          clearAllFilters();
          contentType = 'pal';
          curState.q = '';
          curState.favOnly = false;
          const inp = document.querySelector('#curSearch');
          if (inp) inp.value = '';
          SESSION_PALS.push({name: '图片取色 00:00:00', colors: ['#123456']});
          state.preview = {kind: 'palette', name: '图片取色 00:00:00', colors: ['#123456']};
          history.replaceState(null, '', location.pathname + location.search);
          const b = history.length;
          writeHash({push: true});
          return history.length - b;
        }""")
        check("hash 为空时再写状态不留新历史条目（后退键不被同片段条目吃掉）",
              grew == 0, f"history.length 增加了 {grew}")
        p10.close()

        check("全程无 JS 报错", not errors, "; ".join(errors[:3]))
        browser.close()

    print()
    if fails:
        print(f"失败 {len(fails)} 项：" + "；".join(fails))
        sys.exit(1)
    print("全部通过")


if __name__ == "__main__":
    main()
