#!/usr/bin/env python3
"""「色阶排序 + 色阶色盲安全开关 + 三页名称统一」专项冒烟测试。

色阶页要在一两百条色阶里挑一条（热图用 viridis 还是 magma？发散用 RdBu
还是 coolwarm？），没有排序就只能一条条扫。

本文件只管这几件事（与 smoke_test_filter.py 互不覆盖）：

  A. 面板与控件：三页都有排序下拉；色阶的下拉选项 = RAMP_SORT_LABEL（值与文字），
     默认 'pop'；色阶的下拉落在色阶作用域面板内（切到色阶才可见）
  B. 五种属性排序真的改了次序，且不改命中集合（条数恒等于库里实际的条数）
  C. 与多色组合 / 单色同一口径：排序算一个条件（chip / 底栏计数 / 单独撤销 /
     「清空全部」一次清掉）
  D. URL 状态：gsort= 的写入、还原与非法值回落
  E. 搜索的相关度是第一键（搜 cool 时完全同名的 cool 排在只「包含」的 coolwarm 之前）
  F. 色阶页的「色盲安全 ✓」开关（与多色组合页同名同义；判据 = 非相邻档位 ΔE）
  G. 三页的名称统一：默认排序档同名同键（pop）、属性档写法同形、
     三页的排序选项都有逐档 title

运行：python3 tools/smoke_test_ramp_sort.py（需 playwright + chromium）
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


# 结果区里当前这批色阶的名字（按渲染次序）
NAMES = "() => [...document.querySelectorAll('#grWrap .cmb')].map(x => x.dataset.cmap)"

# 三页的排序下拉：选项文字是否逐字等于各自的标签表
SAME_TEXTS = """() => {
  const same = (sel, tbl) => {
    const texts = [...document.querySelectorAll(sel + ' option')].map(o => o.textContent);
    const labels = Object.keys(tbl).map(k => tbl[k]);
    return JSON.stringify(texts) === JSON.stringify(labels);
  };
  return same('#curSort', SORT_LABEL) && same('#colSort', COLOR_SORT_LABEL)
      && same('#grSort', RAMP_SORT_LABEL);
}"""


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1000})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)

        # ===== A. 面板与控件 =====
        page.goto(URL + "#tab=ramp")
        page.wait_for_timeout(900)

        opts = page.evaluate("""() => ({
          keys: Object.keys(RAMP_SORT_LABEL),
          vals: [...document.querySelectorAll('#grSort option')].map(o => o.value),
          texts: [...document.querySelectorAll('#grSort option')].map(o => o.textContent),
          labels: Object.values(RAMP_SORT_LABEL),
          cur: document.getElementById('grSort').value,
          inScope: !!document.querySelector('.fpscope[data-scope="ramp"] #grSort'),
          /* 三页都有排序下拉（多色组合 / 单色 / 色阶） */
          three: ['#curSort', '#colSort', '#grSort'].map(s => !!document.querySelector(s)),
        })""")
        check("色阶排序下拉的选项值与 RAMP_SORT_LABEL 一致（同序）",
              opts["vals"] == opts["keys"], f"{opts['vals']} vs {opts['keys']}")
        check("色阶排序下拉的选项文字与 RAMP_SORT_LABEL 一致（标签只有一份）",
              opts["texts"] == opts["labels"], f"{opts['texts']} vs {opts['labels']}")
        check("色阶排序的默认值是 'pop'（推荐顺序）", opts["cur"] == "pop", opts["cur"])
        check("色阶排序下拉落在色阶作用域面板内", opts["inScope"], str(opts["inScope"]))
        check("三页都有排序下拉（多色组合 / 单色 / 色阶）",
              all(opts["three"]), str(opts["three"]))
        check("排序有六档（推荐 / 名称 / 类型 / 明度跨度 / 级间色距 / 色盲安全）",
              len(opts["keys"]) == 6, str(opts["keys"]))

        # ===== A′. 三页的名称统一 =====
        naming = page.evaluate("""() => ({
          labels: [SORT_LABEL.pop, COLOR_SORT_LABEL.pop, RAMP_SORT_LABEL.pop],
          keys: [Object.keys(SORT_LABEL)[0], Object.keys(COLOR_SORT_LABEL)[0],
                 Object.keys(RAMP_SORT_LABEL)[0]],
          /* 每一档都有逐档说明（option 的 title） */
          titles: ['#curSort', '#colSort', '#grSort'].map(s =>
            [...document.querySelectorAll(s + ' option')].every(o => (o.title || '').trim().length > 0)),
          /* 色觉相关的档：三页叫同一个词 */
          cvdWords: [SORT_LABEL.cvd, RAMP_SORT_LABEL.cvd],
          /* 「按名称」档三页都有，且都带括号说明 */
          nameWords: [SORT_LABEL.name, COLOR_SORT_LABEL.name, RAMP_SORT_LABEL.name],
        })""")
        check("三页的默认排序档同名（推荐顺序（常用优先））",
              naming["labels"] == ["推荐顺序（常用优先）"] * 3, str(naming["labels"]))
        check("三页的默认排序键同名（都是 pop）",
              naming["keys"] == ["pop"] * 3, str(naming["keys"]))
        check("三页的排序选项文字 = 各自标签表（标签只有一份）",
              page.evaluate(SAME_TEXTS), "")
        check("三页的排序选项都有逐档说明（option 的 title）",
              all(naming["titles"]), str(naming["titles"]))
        check("色觉相关的档三页叫同一个词（色盲安全优先）",
              naming["cvdWords"] == ["色盲安全优先", "色盲安全优先"], str(naming["cvdWords"]))
        check("「按名称」档三页都有且都带括号说明",
              all("按名称" in w and "（" in w for w in naming["nameWords"]),
              str(naming["nameWords"]))

        # 默认次序：viridis 开头（推荐顺序），且条数与库里实际的一致
        base = page.evaluate(NAMES)
        check("默认次序是推荐顺序（viridis 首位）",
              base and base[0] == "viridis", str(base[:3]))
        # 注意：条数跟库里实际的比，不写死数字——色阶库会增补，
        # 写死的数字会随库长大变成假红。
        total = page.evaluate("() => GRAD_ALL.length")
        check("色阶条数 = 库里实际的条数", len(base) == total, f"{len(base)} vs {total}")

        # ===== B. 五种属性排序 =====
        def sorted_names(mode):
            page.select_option("#grSort", mode)
            page.wait_for_timeout(350)
            return page.evaluate(NAMES)

        # 按名称：字母序单调
        names = sorted_names("name")
        mono = page.evaluate("""(ns) => ns.every((n, i) => i === 0 ||
            n.localeCompare(ns[i - 1], 'en') > 0)""", names)
        check("按名称排序：结果区次序是字母序", mono, str(names[:5]))

        # 按类型：类型档按 TYPE_ORDER 分组（单调不减）
        names = sorted_names("type")
        grouped = page.evaluate("""(ns) => {
          /* 按**渲染次序**取类型（不是按 GRAD_ALL 的原序——那只是数据顺序，
             拿它去判「渲染次序是否按类型分组」会得到假阴性） */
          const byName = Object.create(null);
          GRAD_ALL.forEach(e => { byName[e.name] = TYPE_ORDER.indexOf(e.type); });
          const order = ns.map(n => byName[n]);
          return order.every((v, i) => i === 0 || v >= order[i - 1]);
        }""", names)
        check("按类型排序：结果区按类型分组（顺序 → 发散 → …）", grouped, str(names[:5]))

        # 明度跨度：大 → 小
        # 注意：期望值不用站点的 rampMetric()（它与被测排序同源，口径搞反时
        # 断言会一起通过），改为在测试里独立重算（只用 hexToLab / deltaE2000）。
        names = sorted_names("span")
        span_ok = page.evaluate("""(ns) => {
          const m = ns.map(n => {
            const en = GRAD_ALL.find(e => e.name === n);
            const Ls = (en.colors || []).map(c => hexToLab(c)[0]).filter(x => isFinite(x));
            return Ls.length ? Math.max.apply(null, Ls) - Math.min.apply(null, Ls) : 0;
          });
          return m.every((v, i) => i === 0 || v <= m[i - 1] + 1e-9);
        }""", names)
        check("按明度跨度排序：跨度非增（大 → 小）", span_ok, str(names[:5]))

        # 级间色距：大 → 小（同样独立重算：相邻两级的 ΔE2000 最小值）
        names = sorted_names("sep")
        sep_ok = page.evaluate("""(ns) => {
          const m = ns.map(n => {
            const en = GRAD_ALL.find(e => e.name === n);
            const cs = en.colors || [];
            let mn = Infinity;
            for (let i = 1; i < cs.length; i++) mn = Math.min(mn, deltaE2000(cs[i - 1], cs[i]));
            return isFinite(mn) ? mn : 0;
          });
          return m.every((v, i) => i === 0 || v <= m[i - 1] + 1e-9);
        }""", names)
        check("按级间色距排序：相邻级最小 ΔE 非增（大 → 小）", sep_ok, str(names[:5]))

        # 色盲安全优先：与多色组合页同一口径——通过审计的排前面，
        # 同档内再按最差色对的 ΔE 从大到小
        names = sorted_names("cvd")
        cvd_ok = page.evaluate("""(ns) => {
          const v = ns.map(n => rampMetric(GRAD_ALL.find(e => e.name === n), 'cvd'));
          const pass = v.map(x => x >= CVD_MIN_DE ? 0 : 1);
          /* 先看「通过审计的在前」（0 段全在 1 段前），再看同档内 ΔE 非增 */
          const grouped = pass.every((p, i) => i === 0 || p >= pass[i - 1]);
          const mono = v.every((x, i) => i === 0 || pass[i] !== pass[i - 1] || x <= v[i - 1] + 1e-9);
          return grouped && mono;
        }""", names)
        check("按色盲安全优先排序：通过审计的在前、同档内最差 ΔE 非增", cvd_ok, str(names[:5]))

        # 色盲档的指标身份锚点：站点口径是「非相邻档位之间」的最小 ΔE，
        # 它必然 ≥ 「任意两档之间」的最小 ΔE（少比几对，最小值只会更大或相等）。
        # 这条不等式与 rampMetric 的具体实现无关，能挡住「口径被换掉」这类改动。
        cvd_anchor = page.evaluate("""(ns) => {
          return ns.every(n => {
            const en = GRAD_ALL.find(e => e.name === n);
            const cs = en.colors || [];
            if (cs.length < 3) return true;
            /* 循环型色阶首尾两级是同一段圆环上的邻居，不算「需要区分的一对」——
               与站点 pairPairs(…, wrap) 同一口径（首尾对要排除）。 */
            const cyc = en.type === 'cyc';
            const skip = (i, j) => cyc && i === 0 && j === cs.length - 1;
            let all = Infinity, nonAdj = Infinity;
            for (const mode of ['protan', 'deutan', 'tritan']) {
              const sim = cs.map(c => applyVision(c, mode));
              for (let i = 0; i < sim.length; i++) {
                for (let j = i + 1; j < sim.length; j++) {
                  if (skip(i, j)) continue;
                  const de = deltaE2000(sim[i], sim[j]);
                  all = Math.min(all, de);
                  if (j !== i + 1) nonAdj = Math.min(nonAdj, de);
                }
              }
            }
            if (!isFinite(all) || !isFinite(nonAdj)) return true;
            const site = rampMetric(en, 'cvd');
            return site >= all - 1e-6 && site <= nonAdj + 1e-6;
          });
        }""", names)
        check("色盲档的指标是「非相邻档位之间」的最小 ΔE（夹在任意两档与相邻两档之间）",
              cvd_anchor, str(names[:5]))

        # 排序不改命中集合：每一档的条数都与库里实际的一致
        counts = {}
        for m in ["pop", "name", "type", "span", "sep", "cvd"]:
            sorted_names(m)
            counts[m] = len(page.evaluate(NAMES))
        check("排序不改命中集合（六档条数都与库里实际的一致）",
              all(v == total for v in counts.values()), str(counts))

        # ===== C. 排序算一个条件 =====
        page.select_option("#grSort", "span")
        page.wait_for_timeout(350)
        cond = page.evaluate("""() => ({
          chips: [...document.querySelectorAll('#curActive .ac')].map(x => x.textContent),
          cnt: document.getElementById('filterCnt').textContent,
          clearHidden: document.getElementById('fpClear').hidden,
        })""")
        check("排序在条件条里出 chip", len(cond["chips"]) == 1
              and "排序" in cond["chips"][0], str(cond["chips"]))
        check("排序计入底栏的已启用条件数", "1" in cond["cnt"], cond["cnt"])
        check("有条件时「清空全部」可见", cond["clearHidden"] is False, str(cond["clearHidden"]))

        # 单独撤销那枚 chip → 回到推荐顺序
        page.click("#curActive .ac button")
        page.wait_for_timeout(400)
        back = page.evaluate("""() => ({
          sort: document.getElementById('grSort').value,
          chips: document.querySelectorAll('#curActive .ac').length,
          first: document.querySelector('#grWrap .cmb').dataset.cmap,
        })""")
        check("撤销排序 chip 后回到推荐顺序",
              back["sort"] == "pop" and back["chips"] == 0 and back["first"] == "viridis",
              str(back))

        # 「清空全部」能一次清掉排序
        page.select_option("#grSort", "name")
        page.wait_for_timeout(300)
        page.click("#fpClear")
        page.wait_for_timeout(500)
        cleared = page.evaluate("""() => ({
          sort: document.getElementById('grSort').value,
          cnt: document.getElementById('filterCnt').hidden,
        })""")
        check("「清空全部」能清掉色阶排序",
              cleared["sort"] == "pop" and cleared["cnt"] is True, str(cleared))

        # ===== F. 色阶页的「色盲安全 ✓」开关 =====
        page.goto(URL + "#tab=ramp")
        page.wait_for_timeout(900)
        sw = page.evaluate("""() => {
          const b = document.getElementById('grCvdBtn');
          return {
            txt: b.textContent.replace(/[0-9]/g, '').trim(),
            badge: b.querySelector('.fc') ? b.querySelector('.fc').textContent : null,
            pressed: b.getAttribute('aria-pressed'),
            all: GRAD_ALL.length,
            pass: GRAD_ALL.filter(e => rampMetric(e, 'cvd') >= CVD_MIN_DE).length,
          };
        }""")
        check("色阶页有「色盲安全 ✓」开关（与多色组合页同名）",
              sw["txt"] == "色盲安全 ✓", sw["txt"])
        check("开关的徽标 = 只留这一类时还剩多少条",
              sw["badge"] == str(sw["pass"]) and sw["pass"] < sw["all"],
              f"badge={sw['badge']} pass={sw['pass']} all={sw['all']}")
        # 打开开关 → 只剩通过审计的那些
        page.click("#grCvdBtn")
        page.wait_for_timeout(700)
        on = page.evaluate("""() => ({
          n: document.querySelectorAll('#grWrap .cmb').length,
          pressed: document.getElementById('grCvdBtn').getAttribute('aria-pressed'),
          chips: [...document.querySelectorAll('#curActive .ac')].map(x => x.textContent),
          allPass: [...document.querySelectorAll('#grWrap .cmb')].every(x =>
            rampMetric(GRAD_ALL.find(e => e.name === x.dataset.cmap), 'cvd') >= CVD_MIN_DE),
        })""")
        check("打开开关后只剩色觉友好的色阶",
              on["n"] == sw["pass"] and on["pressed"] == "true" and on["allPass"],
              str({k: on[k] for k in ('n', 'pressed', 'allPass')}))
        check("开关在条件条里出 chip（色盲安全）",
              len(on["chips"]) == 1 and "色盲安全" in on["chips"][0], str(on["chips"]))
        # 撤销 chip → 开关关掉、条数回到全库
        page.click("#curActive .ac button")
        page.wait_for_timeout(600)
        off = page.evaluate("""() => ({
          n: document.querySelectorAll('#grWrap .cmb').length,
          pressed: document.getElementById('grCvdBtn').getAttribute('aria-pressed'),
          chips: document.querySelectorAll('#curActive .ac').length,
        })""")
        check("撤销 chip 后开关关掉、条数回到全库",
              off["n"] == sw["all"] and off["pressed"] == "false" and off["chips"] == 0,
              str(off))
        # URL 往返
        page.click("#grCvdBtn")
        page.wait_for_timeout(500)
        page.evaluate("() => writeHash()")
        page.wait_for_timeout(250)
        h2 = page.evaluate("location.hash")
        check("开关写进 hash（grcvd=1）", "grcvd=1" in h2, h2)
        page.goto(URL + h2)
        page.wait_for_timeout(1000)
        restored2 = page.evaluate("""() => ({
          pressed: document.getElementById('grCvdBtn').getAttribute('aria-pressed'),
          n: document.querySelectorAll('#grWrap .cmb').length,
        })""")
        check("hash 往返后开关还原",
              restored2["pressed"] == "true" and restored2["n"] == sw["pass"], str(restored2))

        # ===== D. URL 状态 =====
        page.select_option("#grSort", "cvd")
        page.wait_for_timeout(400)
        page.evaluate("() => writeHash()")
        page.wait_for_timeout(250)
        h = page.evaluate("location.hash")
        check("排序写进 hash（gsort=）", "gsort=cvd" in h, h)
        page.goto(URL + h)
        page.wait_for_timeout(1000)
        restored = page.evaluate("""() => ({
          sort: document.getElementById('grSort').value,
          first: document.querySelector('#grWrap .cmb').dataset.cmap,
        })""")
        check("hash 往返后排序还原", restored["sort"] == "cvd", str(restored))
        # 还原后的次序与排序口径一致（不是只还原了下拉的值）
        cvd_ok2 = page.evaluate("""() => {
          const ns = [...document.querySelectorAll('#grWrap .cmb')].map(x => x.dataset.cmap);
          const v = ns.map(n => rampMetric(GRAD_ALL.find(e => e.name === n), 'cvd'));
          const pass = v.map(x => x >= CVD_MIN_DE ? 0 : 1);
          const grouped = pass.every((p, i) => i === 0 || p >= pass[i - 1]);
          const mono = v.every((x, i) => i === 0 || pass[i] !== pass[i - 1] || x <= v[i - 1] + 1e-9);
          return grouped && mono;
        }""")
        check("hash 还原后结果区的次序也是排过的", cvd_ok2, "")

        # 非法值回落
        page.goto(URL + "#tab=ramp&gsort=bogus")
        page.wait_for_timeout(900)
        bad = page.evaluate("""() => ({
          sort: document.getElementById('grSort').value,
          n: document.querySelectorAll('#grWrap .cmb').length,
        })""")
        check("非法 gsort 回落 'pop' 且不空页面",
              bad["sort"] == "pop" and bad["n"] == total, str(bad))

        # ===== E. 搜索的相关度是第一键 =====
        page.goto(URL + "#tab=ramp")
        page.wait_for_timeout(800)
        page.fill("#curSearch", "cool")
        page.wait_for_timeout(600)
        hits = page.evaluate(NAMES)
        check("搜 cool：完全同名的 cool 排在只「包含」的 coolwarm 之前",
              hits and hits[0] == "cool", str(hits[:4]))

        check("全程无 JS 报错", not errors, str(errors[:3]))
        browser.close()

    print()
    if fails:
        print(f"✗ {len(fails)} 条未通过：" + "；".join(fails))
        sys.exit(1)
    print("全部通过")


if __name__ == "__main__":
    main()
