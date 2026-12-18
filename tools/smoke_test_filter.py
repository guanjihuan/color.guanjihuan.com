#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""筛选与状态专项冒烟测试。

这一册是**一份**脚本，里面按小节切开：每一节守一条互不覆盖的契约，
节与节之间不重复，缺一节就少守一条。三册冒烟共用一个浏览器——
`python tools/smoke_test.py` 跑完全套。

  一、筛选面板与计数（面板 / 分面计数 / 排序 / 空态 / 搜索 / 收藏 / 移动端）
  二、色系与鲜艳度（族名讳校正 / 鲜艳度分面 / 白底可读 / 色相环排序）
  三、色阶排序（三页名称统一）
  四、筛选轴契约与三页对齐（面板上看得见的字必须搜得到；三页同类机制必须一致）
  五、URL 状态往返（分享链接必须还原同一屏）

运行：python tools/smoke_test_filter.py      # 只跑这一册
      python tools/smoke_test.py             # 全套（三册共用一个浏览器）"""

import json
import sys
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
from assert_util import (FAILS as fails, check, goto_hash, report,  # noqa: E402
                     search, settle, wait_hash)


# ===== 一、筛选面板与计数 =====
def _sec_filter(browser):
    """筛选面板 / 分面计数 / 排序 / 空态 / 搜索 / 收藏 / 移动端。"""
    page = browser.new_page(viewport={"width": 1600, "height": 1000})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto(URL)
    settle(page)
    # 注意：收藏等 localStorage 状态先清干净，保证断言可重复。
    page.evaluate("() => localStorage.clear()")
    page.reload()
    settle(page)

    def click(sel):
        """用 JS 触发点击：不依赖 actionability，避开 headless 偶发不出帧的问题。"""
        page.eval_on_selector(sel, "e => e.click()")

    def cards():
        return page.eval_on_selector_all("#tab-pal .pal", "e => e.length")

    def total_pals():
        """库里实际有多少组色板。

        断言里**不写死** 123：色板库会增删，写死的数字每次数据一变就先失效——
        真正要守的「渲染出来的条数 = 库里的条数」反倒没人看了。"""
        return page.evaluate("() => PAL_INDEX.length")

    def cur_len():
        return page.evaluate(
            "() => Array.from(document.querySelectorAll('#curGrid .pal')).map(e => PAMAP[e.dataset.sel].length)")

    check("页面无 JS 报错", not errors, "; ".join(errors[:3]))

    # ===== 1. 用途（分类）筛选 =====
    # 来源与场景合并成一个「用途」下拉：每个分类同时收编对应的来源库色板、
    # 场景方案推荐的色板与策展区的精选色板；分类之间有重叠。
    total = cards()
    check("精选页默认渲染全部色板（条数 = 库里条数）", total == total_pals(), f"实得 {total}，库里 {total_pals()}")
    page.select_option("#curScope", "chart")
    settle(page)
    n = cards()
    # 期望值取**站点自己的口径**（该分类下拉选项里写的条数），不写死数字：
    # 色板库会增删，写死的数字每次数据一变就先失效。
    exp_chart = page.evaluate("() => facetCounts().cat['chart']")
    check("用途筛选：只剩该分类的色板", n == exp_chart, f"实得 {n}，站点口径 {exp_chart}")
    secs = page.evaluate(
        "() => [...new Set([...document.querySelectorAll('#tab-pal .pal')]"
        ".map(e => PAL_INDEX.find(x => x.name === e.dataset.sel).group))]")
    # 「只剩该分类里的色板」的权威口径是**分类成员表** CAT_MEMBERS
    # （= 来源分区 ∪ 具名色板 ∪ 场景推荐色板），不是 `sections` 那一列——
    # sections 只列来源分区这一路，分类还会经 names / scenes 收编策展区的色板。
    member_diff = page.evaluate("""(() => {
      const got = [...document.querySelectorAll('#tab-pal .pal')].map(e => e.dataset.sel).sort();
      const want = [...(CAT_MEMBERS['chart'] || [])].sort();
      const gs = new Set(got), ws = new Set(want);
      return {extra: got.filter(x => !ws.has(x)), miss: want.filter(x => !gs.has(x)),
              got: got.length, want: want.length};
    })()""")
    check("用途筛选：不多不少（渲染出来的 = 该分类的成员）",
          not member_diff["extra"] and not member_diff["miss"],
          f"多出 {member_diff['extra'][:4]} / 少了 {member_diff['miss'][:4]}")
    # 来源分区跟着 SCOPE_CATS 变（分类会增删来源组），不写死：取该分类的
    # sections 口径，再核对渲染出来的分区集合与之相同。
    # 注意：sections 是用途分类的，SOURCE_GROUPS 的粗组 members 是另一根轴。
    exp_secs = page.evaluate(
        "() => (SCOPE_CATS.find(x => x.key === 'chart') || {sections:[]}).sections")
    check("用途筛选：来源分区都在该分类的 sections 里",
          secs and set(secs) >= set(exp_secs),
          f"渲染出的分区 {secs}，sections {exp_secs}")
    # 徽标口径 = 「若改选这个选项，还剩多少」，包括「全部」（= 清掉本维度）。
    # 选中的选项也照样显示徽标，数字就是该选项下的命中数。
    badge_all = page.eval_on_selector("#curCount .fbtn.on .fc", "e => e.textContent")
    badge_3 = page.eval_on_selector("#curCount .fbtn[data-v='3'] .fc", "e => e.textContent")
    exp_all = page.evaluate("() => passAllBut('count')")
    exp3 = page.evaluate("() => facetCounts().count['3']")
    check("分面徽标 = 若改选该选项还剩多少（选中的选项也照样显示数字）",
          badge_all.strip() == str(exp_all) and badge_3.strip() == str(exp3),
          f"全部徽标「{badge_all}」3色徽标「{badge_3}」vs {exp_all}/{exp3}")
    cat_opt = page.eval_on_selector("#curScope option[value='chart']", "e => e.textContent")
    exp_opt = page.evaluate("() => facetCounts().cat['chart']")
    check("用途下拉的选项带数量", f"（{exp_opt}）" in cat_opt, f"{cat_opt} vs {exp_opt}")
    # 下拉只列用途分类项，title 要说清它收编了哪些来源 / 精选 / 场景。
    cat_title = page.eval_on_selector("#curScope option[value='chart']", "e => e.title")
    check("用途下拉的选项 title 列出它含哪些来源",
          "ColorBrewer 分类色" in cat_title and "Paul Tol 系列" in cat_title, cat_title)

    # 不变量：面板里每个选项的徽标 = 点它之后真实看到的条数——徽标说 8、点进去是 3，
    # 用户就没法拿它预判结果；选中的选项也带徽标，同样纳入核对。
    # 基准态：用途 = 统计与通用图表，其余维度默认；核对后写回该分类复位（不用清空全部）。
    badge_invariant = page.evaluate("""(async () => {
      const wait = ms => new Promise(r => setTimeout(r, ms));
      const base = () => {
        const s = document.getElementById('curScope');
        s.value = 'chart';
        s.dispatchEvent(new Event('change'));
      };
      const groups = ['#curTone', '#curCount'];
      const bad = [];
      for (const g of groups) {
        const vs = [...document.querySelectorAll(g + ' .fbtn')].map(b => b.dataset.v);
        for (const v of vs) {
          const btn = document.querySelector(g + ' .fbtn[data-v="' + v + '"]');
          const fc = btn.querySelector('.fc');
          /* 「没有徽标」本身就算一条不符（徽标是这条契约的前提）——
             徽标整个消失时若 continue，全部选项被跳过，bad 恒为空，
             「徽标 = 实际条数」这条不变量就成了一句空话。 */
          if (!fc) { bad.push(g + '[' + v + '] 没有计数徽标'); continue; }
          if (fc.hidden) continue;                  // 徽标被隐藏的选项不参与
          const badge = fc.textContent.trim();
          btn.click();
          await wait(0);
          const n = document.querySelectorAll('#curGrid .pal').length;
          if (String(n) !== badge) bad.push(g + '[' + v + '] 徽标' + badge + '≠实际' + n);
          // 复位到基准态：用途写回统计与通用图表，其余维度回默认
          document.getElementById('fpClear').click();
          await wait(0);
          base();
          await wait(0);
        }
      }
      return bad;
    })()""")
    check("不变量：每个选项的徽标 = 点它之后真实看到的条数（色板三个维度全查）",
          len(badge_invariant) == 0, str(badge_invariant))
    # 同一条契约，下拉也要守：选项文本里的数字 = 点它之后真实看到的条数。
    # 下拉把数字写进选项文本（「统计与通用图表（53）」），比徽标更容易被当真——
    # 数字与实际不符时，用户没有「徽标是别的东西」这层解释。
    dd_invariant = page.evaluate("""(async () => {
      const wait = ms => new Promise(r => setTimeout(r, ms));
      const bad = [];
      const sel = document.querySelector('#curScope');
      const vals = [...sel.options].map(o => o.value);
      for (const v of vals) {
        sel.value = v; sel.dispatchEvent(new Event('change'));
        await wait(0);
        const n = document.querySelectorAll('#curGrid .pal').length;
        const label = [...sel.options].find(o => o.value === v).textContent;
        const shown = (label.match(/（(\\d+)）/) || [])[1];
        if (shown !== String(n)) bad.push('#curScope[' + v + '] 数字' + shown + '≠实际' + n);
      }
      // 复位：用途 = 统计与通用图表（本段后续用例的基准态）。
      sel.value = 'chart'; sel.dispatchEvent(new Event('change'));
      await wait(0);
      return bad;
    })()""")
    check("不变量：下拉每个选项的数字 = 点它之后真实看到的条数",
          len(dd_invariant) == 0, str(dd_invariant))
    # 同一条契约，从旧链接状态出发也要成立：旧链接用 src= / scn= 带着来源 / 场景，
    # 选一个分类会清掉这两轴（与分类互斥），徽标须按「来源 / 场景已清掉」的口径算，否则会
    # 写成「论文与期刊图表（8）」而点下去实际看到 21 张（默认态出发看不出这毛病）。
    legacy_bad = []
    for legacy_hash in ("#src=journal", "#scn=heat"):
        page.goto(URL + legacy_hash)
        settle(page)
        legacy_bad += page.evaluate("""(async () => {
          const wait = ms => new Promise(r => setTimeout(r, ms));
          const bad = [];
          const sel = document.querySelector('#curScope');
          const vals = [...sel.options].map(o => o.value).filter(v => v !== 'custom');
          for (const v of vals) {
            sel.value = v; sel.dispatchEvent(new Event('change'));
            await wait(0);
            const n = document.querySelectorAll('#curGrid .pal').length;
            const label = [...sel.options].find(o => o.value === v).textContent;
            const shown = (label.match(/（(\\d+)）/) || [])[1];
            if (shown !== String(n)) bad.push(legacy_hash + ' #' + v + ' 数字' + shown + '≠实际' + n);
          }
          return bad;
        })()""")
    check("不变量：旧链接（src= / scn=）状态下，下拉每个选项的数字 = 点它之后真实看到的条数",
          len(legacy_bad) == 0, str(legacy_bad[:6]))
    # 回到基准态（默认 URL + 用途=统计与通用图表），后面几段用例都按这个基准写。
    page.goto(URL)
    settle(page)
    page.select_option("#curScope", "chart")
    settle(page)
    # 复位到本段后续用例期望的基准态（用途 = 统计与通用图表，其余默认）。
    page.select_option("#curScope", "chart")
    settle(page)

    # ===== 2. 场景并进分类：用法说明进分类选项的悬停提示 =====
    # 场景不是独立的筛选轴，它收编进对应分类（scenes 字段）；
    # 各细场景的用法说明（why）进分类选项的 title。
    page.select_option("#curScope", "medbio")
    settle(page)
    n = cards()
    exp = page.evaluate("() => CAT_MEMBERS['medbio'].size")
    check("用途筛选：命中数 = 该分类的成员数", n == exp, f"{n} vs {exp}")
    rows = page.evaluate("""(() => ({
      panelGone: !document.getElementById('scenePanel'),
      optTitle: (document.querySelector('#curScope option[value="medbio"]') || {}).title || '',
      cards: document.querySelectorAll('#tab-pal .pal').length,
    }))()""")
    check("场景方案面板整块删除，用法说明进分类选项的悬停提示",
          rows["panelGone"] and "医学" in rows["optTitle"]
          and "期刊图表风格" in rows["optTitle"] and rows["cards"] > 0, str(rows))
    click("#fpClear")
    settle(page)
    check("「清空全部」复位全部条件",
          page.input_value("#curScope") == "all" and
          page.eval_on_selector_all("#curActive .ac", "e => e.length") == 0)

    # ===== 2b. 分类表自检：并集覆盖全部色板、每个分类都有货、用法说明不丢 =====
    groups = page.evaluate("""(() => {
      const opts = [...document.querySelectorAll('#curScope option')].map(o => o.value);
      const empty = [];
      const union = new Set();
      SCOPE_CATS.forEach(c => {
        const n = CAT_MEMBERS[c.key] ? CAT_MEMBERS[c.key].size : 0;
        if (!n) empty.push(c.key);
        (CAT_MEMBERS[c.key] || new Set()).forEach(x => union.add(x));
      });
      const missing = PAL_INDEX.filter(p => !union.has(p.name)).map(p => p.name);
      // 场景用法说明一条都不能丢：每条方案的 why 至少被某个分类引用（scenes 或 tips）
      const tips = SCOPE_CATS.flatMap(c => (c.scenes || []).concat(c.tips || []));
      const missedWhy = (DATA.schemes || []).filter(sc => {
        const g = SCENE_GROUP_OF[sc.scene] || sc.scene;
        return tips.indexOf(g) < 0;
      }).map(sc => sc.scene);
      return {
        opts, empty, missing, missedWhy,
        catKeys: SCOPE_CATS.map(c => c.key),
        dupNames: SCOPE_CATS.flatMap(c => c.names).filter((x, i, a) => a.indexOf(x) !== i),
      };
    })()""")
    check("分类表：并集覆盖全部色板（漏一张 = 那张再也筛不出来）",
          not groups["missing"], str(groups["missing"]))
    check("分类表：每个分类都有货（没有「选了必然空」的选项）",
          not groups["empty"], str(groups["empty"]))
    check("分类表：14 条场景方案的用法说明都被某个分类引用",
          not groups["missedWhy"], str(groups["missedWhy"]))
    check("下拉选项与分类表一一对应",
          groups["opts"] == ["all"] + groups["catKeys"], str(groups))

    # ===== 3. 色数分桶 =====
    click('#curCount .fbtn[data-v="3"]')
    settle(page)
    lens = page.evaluate(
        "() => Array.from(document.querySelectorAll('#tab-pal .pal')).map(e => PAMAP[e.dataset.sel].length)")
    check("色数桶 3：命中项全是 3 色", lens and all(x == 3 for x in lens), str(sorted(set(lens))))
    click('#curCount .fbtn[data-v="11+"]')
    settle(page)
    lens = page.evaluate(
        "() => Array.from(document.querySelectorAll('#tab-pal .pal')).map(e => PAMAP[e.dataset.sel].length)")
    check("色数桶 11+：命中项全 ≥ 11 色", lens and all(x >= 11 for x in lens), str(sorted(set(lens))))
    click("#fpClear")
    settle(page)

    # ===== 4. 排序 =====
    # 排序断言都要带「结果非空」的前提：空数组时 all() 恒为 true，
    # 结果区一张卡都没渲染出来也算通过（vacuous truth）。
    page.select_option("#curSort", "n-asc")
    settle(page)
    seq = cur_len()
    check("排序 色数少→多：策展区色数非递减",
          len(seq) > 0 and all(seq[i] <= seq[i + 1] for i in range(len(seq) - 1)), str(seq[:8]))
    page.select_option("#curSort", "n-desc")
    settle(page)
    seq = cur_len()
    check("排序 色数多→少：策展区色数非递增",
          len(seq) > 0 and all(seq[i] >= seq[i + 1] for i in range(len(seq) - 1)), str(seq[:8]))
    page.select_option("#curSort", "name")
    settle(page)
    names = page.eval_on_selector_all("#curGrid .pal", "e => e.map(x => x.dataset.sel)")
    ok = page.evaluate(
        "(ns) => { const s = ns.slice().sort((a, b) => a.localeCompare(b, 'zh-Hans-CN'));"
        " return JSON.stringify(s) === JSON.stringify(ns); }", names)
    check("排序 按名称：策展区按名称升序", len(names) > 0 and ok, str(names[:4]))
    page.select_option("#curSort", "pop")
    settle(page)

    # ===== 6. 空态 =====
    search(page, "zzz-not-exist-xyz")
    settle(page)
    check("空态出现", page.is_visible("#curEmpty"))
    btns = page.eval_on_selector_all("#curEmpty .eacts button", "e => e.map(x => x.textContent)")
    check("空态给出「清空全部筛选」按钮", any("清空全部" in t for t in btns), str(btns))
    check("空态给出放宽建议", len(btns) >= 2, str(btns))
    click("#curEmpty .eacts button")
    settle(page)
    check("空态点按钮后恢复全部色板", cards() == total_pals(), str(cards()))

    # ===== 7. 内容类型由筛选决定，结果区一次只显示一段 =====
    check("没有分区导航条", page.evaluate("!document.getElementById('secNav')"))
    head = page.inner_text("#resTypeBtn")
    check("结果区抬头显示当前内容类型（按粒度）", "多色组合" in head, head)
    vis = page.evaluate("""(() => ({
      one: ['pal','ramp','color','fav'].filter(k => !document.getElementById('tab-' + k).hidden).join(),
      head: document.getElementById('resTypeBtn').textContent.trim(),
    }))()""")
    check("结果区一次只显示一个类型（按粒度）",
          vis["one"] == "pal" and "多色组合" in vis["head"], str(vis))

    # ===== 8. 搜索只作用于当前内容类型 =====
    search(page, "viridis")
    settle(page)
    # 当前类型是色板：没有叫 viridis 的色板 → 空态。
    check("搜索在多色组合类型无命中 → 显示空态",
          page.eval_on_selector("#curEmpty", "e => !e.hidden"))
    switch = page.eval_on_selector_all("#curEmpty .eacts button", "e => e.map(x => x.textContent)")
    check("空态给出「换个类型看看」的入口", any("色阶" in t for t in switch), str(switch))
    page.eval_on_selector_all(
        "#curEmpty .eacts button",
        "e => e.forEach(b => { if (b.textContent.includes('色阶')) b.click(); })")
    settle(page)
    check("空态一键切到色阶类型并命中 1 条",
          page.eval_on_selector_all("#grWrap .cmb", "e => e.length") == 1
          and page.evaluate("document.querySelector('#typeBtns .fbtn.on').dataset.v") == "ramp",
          str(page.eval_on_selector_all("#grWrap .cmb", "e => e.length")))

    # ===== 9. 色阶类型筛选 + 计数（按钮在筛选面板的类型条件块） =====
    search(page, "")# 先清掉上一步的 viridis 关键词。
    settle(page)
    check("面板内五组类型专属条件容器都在（单色色系 / 色阶类别 / 色阶类型 / 单色来源 / 收藏类型）",
          page.evaluate("(() => { const pop = document.getElementById('filterBar');"
                        " return ['colHue','grCat','grType','colSrc','fvKind']"
                        ".map(id => pop.contains(document.getElementById(id))).every(x => x); })()"))
    click('#grType .fbtn[data-v="div"]')
    settle(page)          # 分面点击 → scheduleHash 400ms 防抖
    types = page.evaluate(
        "() => Array.from(document.querySelectorAll('#grWrap .cmb .cmn')).map(e => DATA.cmapTypes[e.textContent])")
    check("色阶页类型筛选：只剩发散型", types and all(t == "div" for t in types), str(set(types)))
    check("色阶页类型按钮带计数", page.eval_on_selector_all("#grType .fbtn .fc", "e => e.length") == 7)
    # 按钮数 = 桶数 + 「全部」：动态比对与写死哨兵**两条都要**——
    # 动态那条保证「按钮与站点自己的桶清单一致」，写死那条是「有人在看」的哨兵
    # （11 类并成 6 桶；增删桶必须同步改这里与 README / DESIGN 的份数）。
    check("渐变页类别按钮带计数",
          page.eval_on_selector_all("#grCat .fbtn .fc", "e => e.length")
          == page.evaluate("() => grCats.length + 1"))
    check("色阶来源轴：桶数 = 6（哨兵）",
          page.eval_on_selector_all("#grCat .fbtn", "e => e.length") == 7,
          str(page.eval_on_selector_all("#grCat .fbtn", "e => e.length")))
    # 色阶那一轴叫「来源」：按桶筛，按钮文字 = GR_CAT_LABEL（面板与 chip 同源）；
    # 旧名仍要搜得到（改名不该让人搜不到东西）。
    cat_names = page.eval_on_selector_all(
        "#grCat .fbtn", "e => e.map(x => x.textContent.replace(/\\d+$/, '').trim())")
    check("色阶来源轴：轴名是「来源」",
          page.eval_on_selector("#lblGrCat", "e => e.textContent.trim()") == "来源")
    check("色阶来源轴：按钮文字与 GR_CAT_LABEL 逐字一致",
          cat_names[1:] == page.evaluate(
              "() => grCats.map(c => GR_CAT_LABEL[c] || c)"), str(cat_names))
    check("色阶来源轴：无空词、无判断词、名字互不重复",
          len(set(cat_names[1:])) == len(cat_names) - 1
          and not any(("其它" in n or "慎用" in n) for n in cat_names[1:]), str(cat_names))
    check("色阶来源轴：与类型轴不撞名（桶名尾段不是裸的类型词）",
          not any(n.split(" · ")[-1] in ("发散", "顺序", "循环", "定性")
                  for n in cat_names[1:]), str(cat_names))
    # 合并的初衷就是砍掉小类：每桶最少 9 条。按 GRAD_ALL 实算桶大小，
    # **不是读按钮徽标**——徽标是交叉筛选后的「还剩多少」，此处要的是桶的本体大小。
    check("色阶来源轴：每个桶都有 ≥9 条（不为 2 条的组单开按钮）",
          page.evaluate("""() => Math.min.apply(null, grCats.map(c =>
              GRAD_ALL.filter(e => e.bucket === c).length))""") >= 9)
    # DATA.cmaps 的每一组都必须在 GR_CAT_FOLD 里登记——未登记的组会自成一桶，
    # 等于悄悄把「合并」改回「按库一类」；新增库时这条会红，逼维护者做显式决定
    check("色阶来源轴：data.js 的每个分组都在折算表里登记",
          page.evaluate("""() => Object.keys(DATA.cmaps)
              .filter(g => !Object.prototype.hasOwnProperty.call(GR_CAT_FOLD, g))""") == [])
    # 老链接折算：gc=旧组名 → 折到桶；非法值 → 'all'（不可信输入，同 __proto__ 的教训）
    check("色阶来源轴：旧组名 gc= 折到桶、非法值回 all",
          page.evaluate("() => grCatFromHash('单色渐变')") == "matplotlib 官方内置"
          and page.evaluate("() => grCatFromHash('seaborn 感知色阶')") == "感知均匀（推荐）"
          and page.evaluate("() => grCatFromHash('设计系统色阶')") == "设计系统色阶"
          and page.evaluate("() => grCatFromHash('matplotlib 官方内置')") == "matplotlib 官方内置"
          and page.evaluate("() => grCatFromHash('__proto__')") == "all"
          and page.evaluate("() => grCatFromHash('nope')") == "all")
    # 类型轴那一档叫「彩虹型」——取消空词，且与预览栏体检区的叫法一致；
    # 类型名同时进搜索域（搜得到才不算白改）。
    type_names = page.eval_on_selector_all(
        "#grType .fbtn", "e => e.map(x => x.textContent.replace(/\\d+$/, '').trim())")
    check("色阶类型轴：六档名不含空词「其它」，彩虹那档叫「彩虹型」",
          len(type_names) == 7
          and "彩虹型" in type_names
          and not any("其它" in n for n in type_names), str(type_names))
    check("色阶类型轴：六档名互不重复",
          len(set(type_names[1:])) == len(type_names) - 1, str(type_names))
    # 旧名仍要搜得到——改名不该让人搜不到东西（先清掉类型轴，否则两轴交叉后
    # 「彩虹慎用」落在非发散型里会被类型轴滤掉）。
    click('#grType .fbtn[data-v="all"]')
    settle(page)
    # 条数从类型表现算，不写死（色阶库会增删，类型分布随之变）。
    n_of = lambda t: page.evaluate("(t) => Object.values(DATA.cmapTypes).filter(x => x === t).length", t)
    # 桶/组命中数从 GRAD_ALL 现算：搜索词与桶清单必须始终自洽（合并后，
    # 搜「matplotlib」= 官方内置整桶 + 感知均匀桶里的 5 条 matplotlib 色阶）
    n_bucket = lambda b: page.evaluate(
        "(b) => GRAD_ALL.filter(e => e.bucket === b).length", b)
    n_group = lambda g: page.evaluate(
        "(g) => GRAD_ALL.filter(e => e.cat === g).length", g)
    for kw, want in (("彩虹慎用", 12), ("其它", 15), ("matplotlib 发散", 12),
                     ("彩虹型", 13), ("顺序", n_of("seq")), ("发散", n_of("div")),
                     ("matplotlib", n_bucket("matplotlib 官方内置") + n_group("感知均匀（推荐）")),
                     ("seaborn", n_group("seaborn 感知色阶")),
                     ("感知均匀", n_bucket("感知均匀（推荐）"))):
        search(page, kw)
        settle(page)
        n = page.evaluate("() => document.querySelectorAll('#grWrap .cmb').length")
        check(f"色阶搜索「{kw}」命中 {want} 条", n == want, str(n))
    search(page, "")
    settle(page)
    click('#grType .fbtn[data-v="div"]')
    settle(page)

    # ===== 10. 单色（传统色 + CSS 命名色 + xkcd 命名色 合并）/ 收藏视图计数 =====
    click("#typeBtns .fbtn[data-v='color']")
    settle(page)
    check("单色：色系按钮带数量",
          page.eval_on_selector_all("#colHue .fbtn[title*='（']", "e => e.length") >= 5)
    check("单色：来源按钮带计数（全部 + 传统色 + CSS + xkcd）",
          page.eval_on_selector_all("#colSrc .fbtn .fc", "e => e.length") == 4)
    check("单色：有「全部色系」复位按钮",
          page.eval_on_selector_all("#colHue .fbtn[data-v='all']", "e => e.length") == 1)
    check("单色：明度档带计数（全部 / 浅 / 中 / 深）",
          page.eval_on_selector_all("#colLight .fbtn .fc", "e => e.length") == 4)
    check("单色：排序下拉有 8 种方式且默认「推荐顺序」",
          # 8 种排法：推荐 / 按色系族 / 名称 / 亮→暗 / 暗→亮 / 鲜艳→淡 /
          # 对白底对比度 / 色相环；推荐顺序 = 基础色带 → 常用度 → 色系族 →
          # 来源 → 名字。
          page.eval_on_selector_all("#colSort option", "e => e.length") == 8
          and page.evaluate("document.getElementById('colSort').value") == "pop")
    # 单色三个来源各自命中数：传统色 526 / CSS 命名色 148 / xkcd 命名色 949。
    src_n = page.evaluate("""(() => {
      const out = {};
      ['trad','css','xkcd'].forEach(v => {
        document.querySelector('#colSrc .fbtn[data-v="' + v + '"]').click();
        out[v] = document.querySelectorAll('#tab-color .chip').length;
      });
      document.querySelector('#colSrc .fbtn[data-v="all"]').click();
      return out;
    })()""")
    check("单色三个来源命中数：传统色 526 / CSS 148 / xkcd 949",
          src_n["trad"] == 526 and src_n["css"] == 148 and src_n["xkcd"] == 949, str(src_n))

    # ===== 12. 收藏功能 =====
    click("#typeBtns .fbtn[data-v='pal']")
    settle(page)
    search(page, "")# 先清掉关键词，否则精选页没有卡片可收藏。
    settle(page)
    fav_name = page.evaluate(
        "() => { const c = document.querySelector('#tab-pal .pal');"
        " const n = c.dataset.sel; c.querySelector('.fav').click(); return n; }")
    settle(page)
    click("#favOnlyBtn")
    settle(page)
    favs = page.eval_on_selector_all("#fvBody .pal", "e => e.map(x => x.dataset.sel)")
    check("收藏后收藏视图出现该色板", fav_name in favs, f"{fav_name} not in {favs}")
    check("收藏视图：收藏类型按钮带计数", page.eval_on_selector_all("#fvKind .fbtn .fc", "e => e.length") == 4)   # 收藏类型含「色阶」
    # 退出收藏视图的两条路径（条件条上的 × 与「清空全部」）都必须把结果区容器与
    # 面板作用域换回来——只改状态不换视图会留下「计数说 123 组、屏幕上却是
    # 收藏列表」的不一致。
    fav_leave = page.evaluate("""(async () => {
      const wait = ms => new Promise(r => setTimeout(r, ms));
      const st = () => ({
        vis: ['pal','ramp','color','fav'].filter(k => !document.getElementById('tab-' + k).hidden),
        cnt: document.getElementById('curCnt').innerText,
        scope: [...document.querySelectorAll('#filterBar [data-scope]')].filter(e => !e.hidden).map(e => e.dataset.scope) });
      const x = [...document.querySelectorAll('#curActive .ac button')]
        .find(b => b.getAttribute('aria-label').includes('只看收藏'));
      if (x) x.click();
      await wait(0);
      const afterChip = st();
      // 再进收藏视图，用「清空全部」退出。
      document.getElementById('favOnlyBtn').click();
      await wait(0);
      document.getElementById('fpClear').click();
      await wait(0);
      const afterClear = st();
      return {afterChip: afterChip, afterClear: afterClear};
    })()""")
    check("退出收藏视图：容器 / 计数 / 面板作用域三处一致（条件条 × 与清空全部）",
          fav_leave["afterChip"]["vis"] == ["pal"] and str(total_pals()) in fav_leave["afterChip"]["cnt"]
          and fav_leave["afterChip"]["scope"] == ["pal"]
          and fav_leave["afterClear"]["vis"] == ["pal"] and str(total_pals()) in fav_leave["afterClear"]["cnt"]
          and fav_leave["afterClear"]["scope"] == ["pal"], str(fav_leave))

    # ===== 12b. 色板名里带引号，收藏视图不能整块失灵 =====
    # 导出的收藏文件可自带任意色板名（含引号等敏感字符）；名字不能拼进属性选择器
    # （.pal[data-sel="名字"]）——querySelector 抛「不是合法选择器」，且在挂监听之前，视图变死区。
    quote_res = page.evaluate("""(async () => {
      const wait = ms => new Promise(r => setTimeout(r, ms));
      // hashchange 是异步投递的：改完 hash 要等事件真的派发，状态才更新。
      const waitHash = () => new Promise(res => {
        const on = () => res();
        window.addEventListener('hashchange', on, {once: true});
        setTimeout(() => { window.removeEventListener('hashchange', on); res(); }, 500);
      });
      const nm = '坏"名字';
      const savedFavs = FAVS.slice();
      PAMAP[nm] = ['#FF0000', '#00FF00'];
      FAVS.push(nm);
      FAVS.push('经典科研四色');
      const hc1 = waitHash();
      location.hash = '#fav=1';
      await hc1;
      const card = Array.from(document.querySelectorAll('#fvBody .pal'))
        .find(c => c.dataset.sel === nm);
      if (!card) return {found: false};
      // 聚焦 ★ 后回车：焦点守护会用名字去 querySelector 找回这一条。
      card.querySelector('.fav').focus();
      card.querySelector('.fav').click();
      await wait(0);
      // 再点另一张卡的 ★：收藏视图必须还活着（监听挂上了）。
      const other = Array.from(document.querySelectorAll('#fvBody .pal'))
        .find(c => c.dataset.sel !== nm);
      const before = FAVS.length;
      if (other) other.querySelector('.fav').click();
      await wait(0);
      const changed = FAVS.length !== before;
      // 复原现场：后面的断言按「多色组合视图 + 原有收藏」继续。
      FAVS.length = 0; FAVS.push(...savedFavs);
      delete PAMAP[nm];
      const hc2 = waitHash();
      location.hash = '#tab=pal';
      await hc2;
      return {found: true, changed: changed,
              cards: document.querySelectorAll('#fvBody .pal').length};
    })()""")
    check("收藏视图：色板名含引号也能重绘（不再抛「不是合法选择器」）",
          quote_res.get("found") and not any("不是合法选择器" in e for e in errors),
          str(quote_res) + " | " + "; ".join(errors[:2]))
    check("收藏视图：色板名含引号时 ★ 按钮仍然可用（视图没变成死区）",
          quote_res.get("changed") is True, str(quote_res))

    # ===== 12c. 导出会话临时色板：名字是 __proto__ 的那条不能丢色值 =====
    # favExport 按快照里的色板名往 sessionPals 写键：普通对象上 `obj['__proto__'] = [...]`
    # 走 Object.prototype 的 setter，JSON.stringify 遂吐出 "{}" → 色值整条丢失（须用 Object.create(null)）。
    page.evaluate("""() => {
      PAMAP['__proto__'] = ['#112233', '#445566'];
      FAVS.push('__proto__');
      sessFavSet('__proto__', PAMAP['__proto__']);
    }""")
    with page.expect_download() as dl:
        page.evaluate("() => favExport()")
    payload = json.loads(Path(dl.value.path()).read_text(encoding="utf-8"))
    page.evaluate("""() => {
      const i = FAVS.indexOf('__proto__');
      if (i >= 0) FAVS.splice(i, 1);
      sessFavSet('__proto__', null);
      delete PAMAP['__proto__'];
    }""")
    sp = payload.get("sessionPals")
    check("导出会话临时色板：名字是 __proto__ 时色值不丢（导出文件仍带得上）",
          isinstance(sp, dict) and sp.get("__proto__") == ["#112233", "#445566"], str(sp))

    # ===== 14b. 空态统一：只有 #curEmpty 一处 =====
    # 空态只由 #curEmpty 出（渲染方 reportEmptyState 汇报命中数）；引擎若再带一个内联
    # .empty，就会与全局 #curEmpty 同屏叠出两个空态、两个按钮，语义还不一致。
    for scope, sel, label in (("ramp", "#grWrap", "色阶"), ("color", "#colGroups", "单色")):
        page.goto(URL + f"#tab={scope}")
        settle(page)
        # 造一个恒零命中：设计系统色阶 × 顺序类型（色阶）/ xkcd × 白 + 怪词（单色）。
        if scope == "ramp":
            page.evaluate("FACET.grCat='设计系统色阶'; FACET.grType='seq'; renderCurrentType()")
        else:
            page.evaluate("FACET.colSrc='xkcd'; FACET.colHue='white'; curState.q='zzzz'; renderCurrentType()")
        settle(page)
        dual = page.evaluate(f"""(() => ({{
          globalEmpty: !document.getElementById('curEmpty').hidden,
          inlineEmpty: !!document.querySelector('{sel} .empty'),
          inlineClear: !!document.querySelector('{sel} .empty button'),
        }}))()""")
        check(f"{label}零命中：只有全局空态一处（无引擎内联空态）",
              dual["globalEmpty"] and not dual["inlineEmpty"] and not dual["inlineClear"], str(dual))
    # 有命中时不该有空态。
    page.goto(URL + "#tab=color")
    settle(page)
    check("单色有命中时不显示空态",
          page.evaluate("document.getElementById('curEmpty').hidden"))

    # ===== 14c. 收藏视图零命中必须给出提示 =====
    # 收藏类型切到没有对应收藏的那一类时，#fvBody 空了、#curEmpty 也没出现，结果区一片空白。
    # 注意：刷新须由驱动侧 page.reload() 发起并等 load 事件，页面内 reload 会让 evaluate 打在正在导航的文档上。
    page.evaluate("localStorage.setItem('pal.favs', JSON.stringify(['经典科研四色']))")
    page.reload()
    settle(page)
    page.evaluate("document.getElementById('favOnlyBtn').click()")
    settle(page)
    page.evaluate("""[...document.querySelectorAll('#fvKind .fbtn')]
      .find(b => b.dataset.v === 'color').click()""")
    settle(page)
    fav_zero_state = page.evaluate("""(() => ({
      empty: !document.getElementById('curEmpty').hidden,
      text: document.getElementById('curEmpty').textContent.trim(),
      bodyLen: document.getElementById('fvBody').innerHTML.length,
    }))()""")
    check("收藏视图零命中：出现空态提示（不再空白一片）",
          fav_zero_state["empty"] and len(fav_zero_state["text"]) > 5, str(fav_zero_state))
    check("收藏视图空态单位是「条收藏」而非粒度单位",
          "条收藏" in fav_zero_state["text"], fav_zero_state["text"][:40])
    # 放宽建议可用：点「类型不限」后收藏列表回来
    page.evaluate("""[...document.querySelectorAll('#curEmpty .eacts button')]
      .find(b => b.textContent.includes('类型不限')).click()""")
    settle(page)
    check("收藏视图空态的放宽建议可点（点完收藏列表回来）",
          page.evaluate("document.querySelectorAll('#fvBody .pal').length") >= 1)

    # ===== 14d. hashchange：只改搜索词时结果区必须跟着回 =====
    # 注意：qChanged 要在写 curState.q **之前**算，否则恒为 false——
    # 浏览器后退（只改 hash 里的 q）时输入框与状态都回了，结果区却停在旧搜索词。
    page.goto(URL + "#tab=pal")
    settle(page)
    search(page, "莫兰迪")
    page.dispatch_event("#curSearch", "input")
    # 搜索词进 hash 走的是 400ms 防抖的 writeHash——不等它写完，
    # 读到的 hash 里还没有 q=，拿它去模拟「后退」就还原不出搜索词了。
    wait_hash(page)
    h1 = page.evaluate("location.hash")
    search(page, "青花")
    page.dispatch_event("#curSearch", "input")
    settle(page)
    page.evaluate("""(h) => {
      history.replaceState(null, '', h);
      dispatchEvent(new HashChangeEvent('hashchange'));
    }""", h1)
    settle(page)
    back = page.evaluate("""(() => ({
      stateQ: curState.q,
      shown: PAL_SHOWN,
      expected: PAL_INDEX.filter(p => palMatchQ(p, curState.q)).length,
    }))()""")
    check("hashchange 只改搜索词：结果区跟着回（无脱节）",
          back["stateQ"] == "莫兰迪" and back["shown"] == back["expected"], str(back))

    # ===== 14e. 空态的跨类型切换包含「多色组合」 =====
    # sectionTotal 必须有 pal 分支，否则恒返回 0，空态永远不给
    # 「在多色组合中查看」——明明有 123 张卡，却只提示去看别的类型。
    page.goto(URL + "#tab=ramp")
    settle(page)
    page.evaluate("FACET.grCat='设计系统色阶'; FACET.grType='seq'; renderCurrentType()")
    settle(page)
    check("sectionTotal('pal') 有值（非 0）", page.evaluate("sectionTotal('pal', '')") > 0)
    sw_btns = page.eval_on_selector_all("#curEmpty .eacts button", "e => e.map(x => x.textContent)")
    check("空态给出「在多色组合中查看」的入口",
          any("多色组合" in t for t in sw_btns), str(sw_btns))

    # ===== 14f. 会话临时色板不受「用途」筛选影响 =====
    # 会话色板（图片取色）没有出处也没有用途，分类条件一选就被藏掉——
    # 用户刚「应用到预览」的卡片凭空消失。
    sess = page.evaluate("""(() => {
      regPal('测试临时板', ['#112233','#445566','#778899']);
      SESSION_PALS.unshift({name:'测试临时板', colors:['#112233','#445566','#778899']});
      curState.cat = 'guofeng';
      renderPals();
      return {
        visible: !!document.querySelector('#curGrid .pal[data-sel="测试临时板"]'),
        passes: passFilter(SESSION_PALS[0], true),
      };
    })()""")
    check("会话临时色板在用途筛选下仍可见",
          sess["visible"] and sess["passes"], str(sess))
    page.evaluate("SESSION_PALS.length = 0; clearAllFilters()")

    # ===== 14g. 分面徽标的取数范围必须含会话临时色板 =====
    # 临时色板在结果区里（排在最前），分面计数若只数 PAL_INDEX，「色调 → 全部」的
    # 徽标就会写 123 而点下去实际看到 124 张——徽标说的与点了得到的对不上。
    cnt_fix = page.evaluate("""(() => {
      regPal('计数临时板', ['#112233','#445566','#778899']);
      SESSION_PALS.unshift({name:'计数临时板', colors:['#112233','#445566','#778899']});
      curState.tone = 'soft';
      renderPals();
      const badge = document.querySelector('#curTone button[data-v="all"] .fc');
      const before = badge ? badge.textContent : '';
      // 点「全部」后结果区真实显示多少。
      curState.tone = 'all';
      renderPals();
      const after = document.querySelector('#curCnt').textContent.trim();
      SESSION_PALS.length = 0;
      clearAllFilters();
      return {before: before, after: after};
    })()""")
    check("「全部」徽标含会话临时色板（与点击后的结果数一致）",
          cnt_fix["before"] and cnt_fix["before"] == cnt_fix["after"].split()[0],
          f"徽标「{cnt_fix['before']}」vs 结果区「{cnt_fix['after']}」")

    # ===== 14h. 分面补数按「选项全集」枚举，不按「库内还有存活者的键」 =====
    # 某选项库内 0 存活时（用只有临时板能命中的搜索词），键若不进 facetCounts 的结果，
    # 徽标就写 0 而点下去仍有临时卡片——它由**用途（分类）轴**守（会话临时板不受用途约束）。
    full_opts = page.evaluate("""(() => {
      regPal('契约板zz', ['#112233','#445566','#778899']);
      SESSION_PALS.unshift({name:'契约板zz', colors:['#112233','#445566','#778899']});
      curState.q = '契约板zz';
      renderPals();
      const fc = facetCounts();
      const badge = v => {
        const el = document.querySelector('#curScope option[value="' + v + '"]');
        return el ? (el.textContent.match(/（(\\d+)）/) || [, ''])[1] : '';
      };
      const keys = SCOPE_CATS.map(c => c.key);
      const out = {
        cats: keys.map(k => fc.cat[k]),
        badges: keys.map(badge),
        catOk: SCOPE_CATS.every(c => c.key in fc.cat),
        shown: document.querySelectorAll('#curGrid .pal').length,
      };
      SESSION_PALS.length = 0;
      clearAllFilters();
      return out;
    })()""")
    # 份数写死是**有意**的（9 格）：分类增删必须同步改这里与
    # README / DESIGN 的份数——这条是「有人在看」的哨兵，改成 == keys.length 就恒真了。
    check("库内 0 存活的用途分类也计入会话临时板（徽标=1，点下去真有卡）",
          len(full_opts["cats"]) == 9 and set(full_opts["cats"]) == {1},
          str(full_opts))
    check("用途分类的徽标也写 1（点下去真的看到那张卡）",
          set(full_opts["badges"]) == {"1"} and full_opts["shown"] == 1
          and full_opts["catOk"], str(full_opts))

    # ===== 15. 类型专属分面（面板统一筛选：可见可撤销 / 计数 / URL） =====
    # 内容类型是筛选面板里的单选：tab=ramp 即「只看色阶」。
    page.goto(URL + "#tab=ramp&gt=div")
    settle(page)
    check("URL gt=div 恢复按钮选中态",
          page.eval_on_selector('#grType .fbtn[data-v="div"]', "e => e.classList.contains('on')"))
    # 已选条件条：类型条件上条 + 可撤销
    chips = page.evaluate("Array.from(document.querySelectorAll('#curActive .ac b')).map(x => x.textContent)")
    check("已选条件条出现「类型：发散」", any("发散" in c for c in chips), str(chips))
    # 类型条件计入筛选徽标
    badge = page.evaluate("() => { const f = document.getElementById('filterCnt'); return f.hidden + ':' + f.textContent; }")
    check("条件计数计入类型条件", badge.startswith("false:") and "1" in badge, badge)
    # 结果区计数 = 当前类型的命中数（发散型 36 条）。
    cnt = page.inner_text("#curCnt")
    check("结果区计数显示当前类型命中数", "36" in cnt and "条" in cnt, cnt)
    check("色阶类型下结果区只显示色阶",
          page.evaluate("['pal','ramp','color','fav'].filter(k => !document.getElementById('tab-' + k).hidden).join()")
          == "ramp")
    # 条件 × 撤销 → FACET 复位 + 徽标隐藏
    page.eval_on_selector("#curActive .ac button", "e => e.click()")
    settle(page)
    check("条件 × 撤销复位 FACET.grType",
          page.evaluate("FACET.grType") == "all" and page.evaluate("document.getElementById('filterCnt').hidden"))
    # 弹层作用域：只显示当前类型的条件块
    page.goto(URL + "#tab=ramp")
    settle(page)
    vis = page.evaluate('''(() => {
      const pop = document.getElementById('filterBar');
      return {pal: pop.querySelector('[data-scope="pal"]').hidden,
              ramp: pop.querySelector('[data-scope="ramp"]').hidden,
              color: pop.querySelector('[data-scope="color"]').hidden};
    })()''')
    check("tab=ramp 面板只显示色阶条件块",
          vis["pal"] and not vis["ramp"] and vis["color"], str(vis))
    page.goto(URL + "#tab=pal")
    settle(page)
    vis2 = page.evaluate('''(() => {
      const pop = document.getElementById('filterBar');
      return {pal: pop.querySelector('[data-scope="pal"]').hidden,
              ramp: pop.querySelector('[data-scope="ramp"]').hidden};
    })()''')
    check("tab=pal 面板只显示多色组合条件块", not vis2["pal"] and vis2["ramp"], str(vis2))
    # 清空全部：类型条件一并清
    page.goto(URL + "#tab=ramp&gt=div&cs=trad")
    settle(page)
    click("#fpClear")
    settle(page)
    check("「清空全部」同时清掉类型条件",
          page.evaluate("FACET.grType === 'all' && FACET.colSrc === 'all'"),
          page.evaluate("JSON.stringify(FACET)"))
    # 切到渐变类型后点分面：立即按 FACET 渲染
    page.goto(URL)
    settle(page)
    click("#typeBtns .fbtn[data-v='ramp']")
    settle(page)
    click('#grType .fbtn[data-v="div"]')
    settle(page)
    check("切到渐变类型后点分面即生效", page.evaluate("FACET.grType") == "div")
    types = page.evaluate(
        "() => Array.from(document.querySelectorAll('#grWrap .cmb .cmn')).map(e => DATA.cmapTypes[e.textContent])")
    check("渐变类型按 FACET 过滤（只剩发散型 36 条）",
          types and all(t == "div" for t in types) and len(types) == 36, str(len(types or [])))
    click('#grType .fbtn[data-v="all"]')   # 复位，免得影响后续用例
    settle(page)

    # ===== 14. DATA.cmapTypes 覆盖 =====
    n_types = page.evaluate("() => Object.keys(DATA.cmapTypes).length")
    n_cmaps = page.evaluate("() => Object.values(DATA.cmaps).reduce((a, l) => a + l.length, 0)")
    # 不写死条数：色阶库会增删，写死的数字每次数据一变就先失效——
    # 真正要守的是「类型表与色阶库条数一致」。
    check("DATA.cmapTypes 覆盖全部 colormap", n_types == n_cmaps and n_cmaps > 0,
          f"{n_types} / {n_cmaps}")

    # ===== 14b. 条件计数与条件条同源 =====
    # 口径：面板底栏「已启用 N 个条件」= 已选条件条里的 chip 枚数。
    # 两者对不上会出现「只设了排序 → 底栏写 0 个条件、且『清空全部』被藏掉」。
    page.goto(URL)
    settle(page)
    cnt_state = page.evaluate("""() => ({
      chips: document.querySelectorAll('#curActive .ac').length,
      stat: document.getElementById('filterCnt').textContent,
      statHidden: document.getElementById('filterCnt').hidden,
      clearHidden: document.getElementById('fpClear').hidden })""")
    check("默认态：条件条与条件计数一致（0 枚 chip → 计数不亮、清空按钮隐藏）",
          cnt_state["chips"] == 0 and cnt_state["statHidden"] and cnt_state["clearHidden"],
          str(cnt_state))
    page.select_option("#curSort", "name")
    settle(page)
    cnt_state = page.evaluate("""() => ({
      chips: document.querySelectorAll('#curActive .ac').length,
      stat: document.getElementById('filterCnt').textContent,
      statHidden: document.getElementById('filterCnt').hidden,
      clearHidden: document.getElementById('fpClear').hidden })""")
    check("只设排序：chip 数 = 条件计数（1 = 1），「清空全部」不消失",
          cnt_state["chips"] == 1 and "1" in cnt_state["stat"]
          and not cnt_state["statHidden"] and not cnt_state["clearHidden"],
          str(cnt_state))
    page.select_option("#curSort", "pop")
    settle(page)
    # 「只看收藏」是一个条件（把结果集限制在收藏内），也要计入
    click("#favOnlyBtn")
    settle(page)
    cnt_state = page.evaluate("""() => ({
      chips: document.querySelectorAll('#curActive .ac').length,
      stat: document.getElementById('filterCnt').textContent,
      statHidden: document.getElementById('filterCnt').hidden })""")
    check("只看收藏：chip 数 = 条件计数（1 = 1）",
          cnt_state["chips"] == 1 and "1" in cnt_state["stat"] and not cnt_state["statHidden"],
          str(cnt_state))
    click("#favOnlyBtn")
    settle(page)

    # ===== 11. URL 状态 =====
    # 同文档内只改 hash（不重载）时，条件复原后结果区必须跟着重绘：「有没有变」要按 hash 本身算，
    # 不能按「有没有非默认条件」算，否则面板显示「全部」、列表却还是筛过的 526 条。
    page.goto(URL + "#tab=trad")
    settle(page)
    st1 = page.evaluate("() => ({src: FACET.colSrc, n: document.querySelectorAll('#tab-color .chip').length})")
    goto_hash(page, '#tab=color')
    st2 = page.evaluate("() => ({src: FACET.colSrc, n: document.querySelectorAll('#tab-color .chip').length})")
    check("hashchange 复原条件后结果区重绘（526 → 1623）",
          st1["n"] == 526 and st2["n"] == 1623 and st2["src"] == "all", f"{st1} → {st2}")

    # 分类轴（用途）进 URL（cat=），刷新 / 分享能还原同一屏。
    page.goto(URL + "#tab=pal&cat=chart&cnt=4")
    settle(page)
    check("URL 恢复用途筛选（cat=）",
          page.input_value("#curScope") == "chart", page.input_value("#curScope"))
    check("URL 恢复色数筛选",
          page.eval_on_selector_all("#curCount .fbtn.on", "e => e.map(x => x.dataset.v)") == ["4"])
    exp = page.evaluate(
        "() => [...CAT_MEMBERS['chart']].filter(n => PAL_META[n].n === 4).length")
    check("URL 恢复后命中数与筛选一致", cards() == exp, f"{cards()} vs {exp}")

    # **旧链接**（src= / scn=）按原语义精确还原：走「自定义（旧链接）」那条路，
    # 下拉如实显示，不假装是某个分类。
    page.goto(URL + "#tab=pal&src=Paul%20Tol%20%E7%B3%BB%E5%88%97&cnt=4")
    settle(page)
    check("旧链接的来源参数仍精确还原（旧细来源名 → 所属粗组）",
          page.input_value("#curScope") == "custom"
          and page.evaluate("() => curState.source") == "academic",
          f"{page.input_value('#curScope')} / {page.evaluate('() => curState.source')}")
    exp = page.evaluate(
        "() => PAL_INDEX.filter(p => SOURCE_GROUP_OF[p.group] === 'academic'"
        " && p.colors.length === 4).length")
    check("旧链接恢复后命中数与筛选一致", cards() == exp, f"{cards()} vs {exp}")

    # 旧链接里的**细场景名**同样映射到所属粗组。
    page.goto(URL + "#tab=pal&scn=" +
              "%E7%9B%B8%E5%85%B3%E6%80%A7%E7%9F%A9%E9%98%B5%20%2F%20%E6%AD%A3%E8%B4%9F%E5%80%BC%E7%83%AD%E5%9B%BE")
    settle(page)
    check("旧链接的场景参数仍精确还原（旧细场景名 → 所属粗组）",
          page.input_value("#curScope") == "custom"
          and page.evaluate("() => curState.scene") == "heat",
          f"{page.input_value('#curScope')} / {page.evaluate('() => curState.scene')}")
    exp = page.evaluate(
        "() => PAL_INDEX.filter(p => (PAL_META[p.name] ? PAL_META[p.name].scenes : [])"
        ".indexOf('heat') >= 0).length")
    check("旧链接恢复场景后命中数与筛选一致", cards() == exp, f"{cards()} vs {exp}")

    # ===== 15. 名称通俗化 + 色调筛选 =====
    page.goto(URL)
    settle(page)
    # 出处没有丢——下拉里改列的是用途分类，细分区的通俗名收进选项的 title
    # 与卡片角标。
    opt_label = page.eval_on_selector("#curScope option[value='paper']", "e => e.textContent")
    check("用途下拉显示分类名", "论文与期刊图表" in opt_label, opt_label)
    opt_title = page.eval_on_selector("#curScope option[value='paper']", "e => e.title")
    check("用途下拉的 title 用细分区的通俗名", "期刊图表配色" in opt_title, opt_title)
    sec_sum = page.eval_on_selector_all("#curGrid .badge.src", "e => e.map(x => x.textContent)")
    # ColorBrewer / Paul Tol / seaborn 不代俗称（色板名前缀就是工具名，
    # 角标与来源下拉必须能对上卡片名），未代俗称的分区回落原组名。
    check("卡片来源角标：未代俗称的分区回落原组名", "ColorBrewer 分类色" in sec_sum, str(sec_sum[:6]))

    # 色调筛选：命中项的 tone 全部等于所选值 + 分面计数一致
    click('#curTone .fbtn[data-v="soft"]')
    settle(page)
    tones = page.evaluate(
        "() => [...document.querySelectorAll('#tab-pal .pal')].map(e => PAL_META[e.dataset.sel].tone)")
    check("色调筛选 柔和：命中项 tone 全为 soft", tones and all(t == "soft" for t in tones),
          str(sorted(set(tones))))
    # 选中的「柔和」照样显示徽标（数字 = 该选项下的命中数）；
    # 未选中的「全部」徽标 = 清掉色调维度的命中数（= 全库，此段无其它条件）。
    tone_on_badge = page.eval_on_selector('#curTone .fbtn.on .fc', "e => e.textContent")
    tone_all_badge = page.eval_on_selector('#curTone .fbtn[data-v="all"] .fc', "e => e.textContent")
    check("色调筛选：选中项徽标照常显示、「全部」徽标 = 清掉色调后的命中数",
          tone_on_badge.strip() == str(len(tones)) and tone_all_badge.strip() == str(total_pals()),
          f"选中徽标「{tone_on_badge}」vs {len(tones)} 全部徽标「{tone_all_badge}」")
    click('#curTone .fbtn[data-v="vivid"]')
    settle(page)
    tones = page.evaluate(
        "() => [...document.querySelectorAll('#tab-pal .pal')].map(e => PAL_META[e.dataset.sel].tone)")
    check("色调筛选 鲜艳：命中项 tone 全为 vivid", tones and all(t == "vivid" for t in tones),
          str(sorted(set(tones))))
    # tone + 分类叠加（仪表盘与地图 = Tableau / Plotly / CARTO，与 vivid 有交集）。
    page.select_option("#curScope", "dash")
    settle(page)
    mixed = page.evaluate(
        "() => [...document.querySelectorAll('#tab-pal .pal')].map(e =>"
        " [PAL_META[e.dataset.sel].tone, CAT_MEMBERS['dash'].has(e.dataset.sel)])")
    check("色调+分类叠加：命中项两组条件都满足",
          mixed and all(t == "vivid" and inCat for t, inCat in mixed),
          str(mixed[:6]))
    # 已选条件条出现色调 chip
    ac = page.eval_on_selector_all("#curActive .ac", "e => e.map(x => x.textContent)")
    check("已选条件条含色调 chip", any("色调" in t for t in ac), str(ac))
    click("#fpClear")
    settle(page)

    # 色调进 URL：ton=soft 刷新还原
    page.goto(URL + "#tab=pal&ton=deep")
    settle(page)
    tones = page.evaluate(
        "() => [...document.querySelectorAll('#tab-pal .pal')].map(e => PAL_META[e.dataset.sel].tone)")
    check("URL ton=deep 还原色调筛选", tones and all(t == "deep" for t in tones), str(sorted(set(tones))))

    # 注意：goto(URL) 同文档跳转不触发重载 / hashchange，hash 状态会跨 goto 残留，
    # 这里用弹层「清空全部」显式复位。
    click("#fpClear")
    settle(page)
    check("弹层清空后恢复全库（hash 状态跨 goto 残留已复位）", cards() == total_pals(), str(cards()))

    # 搜索增强：分区名入搜索域（搜「期刊」除策展的 × 期刊风外，ggsci 8 套全部命中）。
    search(page, "期刊")
    settle(page)
    groups = page.evaluate(
        "() => [...new Set([...document.querySelectorAll('#tab-pal .pal')]"
        ".map(e => PAL_INDEX.find(x => x.name === e.dataset.sel).group))]")
    check("搜「期刊」命中 ggsci 全部 8 套（分区名入搜索域）",
          "期刊色板 · ggsci" in groups and cards() >= 10, str(groups))
    # 别名搜索：搜「matplotlib 默认」命中 tab10。
    search(page, "matplotlib 默认")
    settle(page)
    names = page.eval_on_selector_all("#tab-pal .pal", "e => e.map(x => x.dataset.sel)")
    check("搜「matplotlib 默认」命中 tab10（别名）",
          any("tab10" in x for x in names), str(names[:6]))
    # 改名后的**旧名**仍在搜索域里（DESIGN §3.1：改名必配折算、旧名进搜索域）——
    # 折算表能保住老收藏与老链接，却保不住老名字的**搜索**：那张卡明明还在库里。
    search(page, "物理 Fermi 面常用")
    settle(page)
    names = page.eval_on_selector_all("#tab-pal .pal", "e => e.map(x => x.dataset.sel)")
    check("搜旧名「物理 Fermi 面常用」命中「高区分度四色」（旧名进搜索域）",
          "高区分度四色" in names, str(names[:6]))
    # 色调词搜索：命中 = tone 为 soft，或名称/描述本身含「柔和」（文本匹配优先于色调桶，属正常）。
    search(page, "柔和")
    settle(page)
    hits = page.evaluate(
        "() => [...document.querySelectorAll('#tab-pal .pal')].map(e =>"
        " { const p = PAL_INDEX.find(x => x.name === e.dataset.sel);"
        " return { t: PAL_META[e.dataset.sel].tone, txt: p.name + (p.desc || '') }; })")
    soft_only = [h["t"] for h in hits if h["t"] == "soft"]
    check("搜「柔和」色调词入搜索域（soft 命中 + 文本命中合法）",
          hits and all(h["t"] == "soft" or "柔和" in h["txt"] for h in hits) and len(soft_only) >= 5,
          f"共{len(hits)}项 soft {len(soft_only)}项")
    # 下拉里看得见的名字，搜索必须认——粗来源组名（「学术图表库」）与
    # 场景名（「剂量梯度」）都要能搜到。
    search(page, "学术图表库")
    settle(page)
    groups = page.evaluate(
        "() => [...new Set([...document.querySelectorAll('#tab-pal .pal')]"
        ".map(e => PAL_INDEX.find(x => x.name === e.dataset.sel).group))]")
    exp_q = page.evaluate("() => palHits('学术图表库')")
    in_group = page.evaluate(
        """(gs) => {
          const members = SOURCE_GROUPS.find(x => x.key === 'academic').members;
          return gs.every(g => members.includes(g));
        }""", groups)
    check("搜「学术图表库」命中该粗组全部色板（粗来源组名入搜索域）",
          cards() == exp_q and len(groups) >= 1 and in_group,
          f"{cards()} vs {exp_q} {groups}")
    search(page, "剂量梯度")
    settle(page)
    names = page.eval_on_selector_all("#tab-pal .pal", "e => e.map(x => x.dataset.sel)")
    check("搜「剂量梯度」命中推荐它的色板（场景名入搜索域）",
          cards() >= 2 and any("地质分层" in x for x in names), f"{cards()} {names[:6]}")
    search(page, "连续强度")
    settle(page)
    n_ramp = page.evaluate(
        "() => GRAD_ALL.filter(en => rampPass(en, {cat:'all', type:'all', q:'连续强度'})).length")
    check("搜「连续强度」在色阶类型命中推荐色阶（场景名进色阶搜索域）",
          n_ramp >= 4, str(n_ramp))
    search(page, "")
    settle(page)

    # ===== 15b. 键盘：单选组 = radio group 行为（方向键在组内移动并选中） =====
    # 注意：Tab 只跨组——否则 30+ 个条件按钮要按 30 多次 Tab 才到得了结果。
    page.goto(URL)
    settle(page)
    roving = page.evaluate("""() => [...document.querySelectorAll('.roving')].map(g => ({
      id: g.id, tabbable: rovingButtons(g).filter(b => b.tabIndex === 0).length,
      total: rovingButtons(g).length }))""")
    check("每个单选组只留 1 个可 Tab 位置（方向键在组内移动）",
          all(g["tabbable"] == 1 for g in roving if g["total"]), str(roving))
    page.focus("#typeBtns .fbtn.on")
    page.keyboard.press("ArrowRight")
    settle(page)
    kb = page.evaluate("""() => ({
      on: document.querySelector('#typeBtns .fbtn.on').dataset.v,
      focused: document.activeElement.textContent.trim(),
      cnt: document.getElementById('curCnt').innerText })""")
    check("方向键在类型组内移动并选中（多色组合 → 色阶）",
          kb["on"] == "ramp" and "色阶" in kb["focused"]
          and str(page.evaluate("() => GRAD_ALL.length")) in kb["cnt"], str(kb))
    page.keyboard.press("ArrowLeft")
    settle(page)
    check("方向键再左移回多色组合",
          page.evaluate("document.querySelector('#typeBtns .fbtn.on').dataset.v") == "pal")

    # ===== 16. 筛选弹层：按钮徽标 = 生效条件数，关闭后筛选仍生效 =====
    page.goto(URL)
    settle(page)
    check("默认筛选按钮徽标隐藏",
          page.eval_on_selector("#filterCnt", "e => e.hidden") is True)
    click('#curTone .fbtn[data-v="soft"]')
    click('#curCount .fbtn[data-v="4"]')
    settle(page)
    check("面板内两项筛选 → 条件计数 = 2",
          page.eval_on_selector("#filterCnt", "e => !e.hidden && e.textContent.includes('2')"),
          page.eval_on_selector("#filterCnt", "e => e.textContent"))
    check("筛选面板常驻可见（无开合）",
          page.eval_on_selector("#filterBar", "e => !!e.offsetParent"))
    tones = page.evaluate(
        "() => [...document.querySelectorAll('#tab-pal .pal')].map(e => PAL_META[e.dataset.sel].tone)")
    counts = page.evaluate(
        "() => [...document.querySelectorAll('#tab-pal .pal')].map(e => PAL_META[e.dataset.sel].n)")
    check("关闭弹层后筛选仍生效（tone=soft ∩ 4色）",
          tones and all(t == "soft" for t in tones) and all(c == 4 for c in counts),
          f"tones={sorted(set(tones))} counts={sorted(set(counts))}")
    # 面板常驻，Esc 只清搜索 / 关浮层，没有「收起筛选」这一步。
    page.keyboard.press("Escape")
    settle(page)
    check("Esc 不影响常驻的筛选面板",
          page.eval_on_selector("#filterBar", "e => !!e.offsetParent"))
    # 清空全部：面板底栏按钮
    click("#fpClear")
    settle(page)
    check("弹层「清空全部」复位条件与徽标",
          page.eval_on_selector("#filterCnt", "e => e.hidden") and cards() == total_pals(),
          f"cards={cards()}")

    # ===== 13. 移动端 390px 无横向溢出 + 来源 / 场景 / 排序常驻弹层 =====
    mp = browser.new_page(viewport={"width": 390, "height": 844})
    mp.goto(URL)
    settle(mp)
    sw = mp.evaluate("document.documentElement.scrollWidth")
    check("移动端 390px 无横向溢出", sw <= 392, str(sw))
    # 任何宽度下来源 / 场景 / 排序都住在筛选弹层 #mrowSel；工具栏恒定四件套（无 .mselg）。
    rel = mp.evaluate("""(() => {
      const pop = document.getElementById('filterBar');
      const bar = document.querySelector('#topBar .topbarin');
      return {cat: !!pop.querySelector('#curScope'),
              srt: !!pop.querySelector('#curSort'),
              barClean: !bar.querySelector(':scope > .mselg')};
    })()""")
    check("移动端：用途/排序在筛选弹层内且工具栏无下拉",
          all([rel["cat"], rel["srt"], rel["barClean"]]), str(rel))
    # 窄屏下拉里**选项名不能被截断**。截断是静默的——闭着的 select 显示
    # 「折线 / 柱状 / 散…」，用户看不出被截，以为那就是完整名字。量的是
    # 「最长选项的文本宽 vs select 的可用文字宽」（padding 与箭头不算在内）。
    trunc = mp.evaluate("""(() => {
      const bad = [];
      for (const id of ['curScope']) {
        const s = document.getElementById(id);
        const cs = getComputedStyle(s);
        const cv = document.createElement('canvas').getContext('2d');
        cv.font = cs.fontWeight + ' ' + cs.fontSize + ' ' + cs.fontFamily;
        const budget = s.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
        for (const o of s.options) {
          const w = cv.measureText(o.textContent).width;
          if (w > budget + 0.5) bad.push(id + '[' + o.value + '] ' + Math.round(w) + '>' + Math.round(budget));
        }
      }
      return bad;
    })()""")
    check("移动端：用途下拉的选项名不被截断", len(trunc) == 0, str(trunc))
    # 筛选面板常驻展开，移动端不做底部抽屉——面板在文档流里、随页滚动。
    dr = mp.evaluate("""(() => {
      const r = document.getElementById('filterBar').getBoundingClientRect();
      return {bottom: r.bottom, vh: innerHeight, top: r.top,
              w: r.width, vw: document.documentElement.clientWidth};} )()""")
    check("移动端筛选面板常驻展开（文档流内，不做底部抽屉）",
          dr["top"] >= 0 and dr["w"] <= dr["vw"], str(dr))
    mp.select_option("#curScope", "chart")
    settle(mp)
    n_m = mp.evaluate("document.querySelectorAll('#tab-pal .pal').length")
    exp_chart = mp.evaluate("() => facetCounts().cat['chart']")
    check("移动端：弹层内用途筛选仍生效（统计与通用图表的条数与站点口径一致）",
          n_m == exp_chart, f"实得 {n_m}，站点口径 {exp_chart}")
    # 回桌面：三组仍住在弹层里，工具栏依旧干净（结构不随宽度变）。
    mp.set_viewport_size({"width": 1600, "height": 1000})
    settle(mp)
    back = mp.evaluate("""(() => {
      const pop = document.getElementById('filterBar');
      const bar = document.querySelector('#topBar .topbarin');
      return {catInPop: !!pop.querySelector('#curScope'),
              srtInPop: !!pop.querySelector('#curSort'),
              barClean: !bar.querySelector(':scope > .mselg')};
    })()""")
    check("回桌面：两组仍在弹层内、工具栏无下拉（无搬移逻辑）",
          back["catInPop"] and back["srtInPop"] and back["barClean"], str(back))
    mp.close()

    # ===== HTML 里的分面按钮必须与 JS 的分桶定义一致 =====
    # 色数档、单色来源、收藏类型、排序各在 HTML 与 JS 各写了一份；两份一旦走散，
    # 徽标算的是新分桶、点下去却按旧按钮过滤——正是「徽标说的 ≠ 点了得到的」铁律。
    defs = page.evaluate("""(() => ({
      countKeys: COUNT_BUCKETS.map(b => b.v),
      countLabels: COUNT_BUCKETS.map(b => COUNT_LABEL[b.v]),
      srcKeys: Object.keys(COL_SRC_LABEL),
      sortKeys: Object.keys(SORT_LABEL),
    }))()""")
    html = page.evaluate("""(() => ({
      countVals: [...document.querySelectorAll('#curCount .fbtn')].map(x => x.dataset.v),
      /* 按钮文字 = 首个文本节点（徽标 .fc 是独立 span，不算进标签） */
      countTexts: [...document.querySelectorAll('#curCount .fbtn')].map(x =>
        x.firstChild && x.firstChild.nodeType === 3 ? x.firstChild.textContent.trim() : ''),
      srcVals: [...document.querySelectorAll('#colSrc .fbtn')].map(x => x.dataset.v),
      sortVals: [...document.querySelectorAll('#curSort option')].map(x => x.value),
    }))""")
    # 每个分面组都多一个「全部」选项（不限制），比较时去掉
    check("色数分档：HTML 按钮与 COUNT_BUCKETS 一致",
          [v for v in html["countVals"] if v != "all"] == defs["countKeys"],
          "html=%s js=%s" % (html["countVals"], defs["countKeys"]))
    check("色数档名：HTML 按钮文字与 COUNT_LABEL 一致",
          [t for t in html["countTexts"] if t and t != "全部"] == defs["countLabels"],
          "html=%s js=%s" % (html["countTexts"], defs["countLabels"]))
    check("单色来源：HTML 按钮与 COL_SRC_LABEL 一致",
          [v for v in html["srcVals"] if v != "all"] == defs["srcKeys"],
          "html=%s js=%s" % (html["srcVals"], defs["srcKeys"]))
    check("排序：下拉选项与 SORT_LABEL 一致",
          html["sortVals"] == defs["sortKeys"],
          "html=%s js=%s" % (html["sortVals"], defs["sortKeys"]))

    # ===== 16. 操作按钮组：★ / ⧉ 统一在各条目右上角 + 色阶也能收藏 =====
    # 位置断言只比**相对关系**（离右缘多近、在不在上半部），不写死像素——
    # 卡片宽度随视口与分栏宽度变，写死坐标的断言会假失败。
    def ops_box(sel):
        return page.evaluate("""(sel) => {
            const item = document.querySelector(sel);
            if (!item) return null;
            const ops = item.querySelector('.ops');
            if (!ops) return null;
            const a = item.getBoundingClientRect(), b = ops.getBoundingClientRect();
            return {gapRight: Math.round(a.right - b.right),
                    gapTop: Math.round(b.top - a.top),
                    n: ops.querySelectorAll('button').length,
                    hasFav: !!ops.querySelector('.fav, .unfav'),
                    hasCp: !!ops.querySelector('.cp')};
        }""", sel)

    click("#typeBtns .fbtn[data-v='pal']")
    settle(page)
    search(page, "")
    settle(page)
    pal_ops = ops_box("#curGrid .pal")
    check("色板卡：★ 与 ⧉ 都在卡片右上角",
          pal_ops and pal_ops["hasFav"] and pal_ops["hasCp"]
          and pal_ops["gapRight"] <= 16 and pal_ops["gapTop"] <= 32,
          str(pal_ops))

    click("#typeBtns .fbtn[data-v='color']")
    settle(page)
    chip_ops = ops_box("#colGroups .chip")
    check("单色 chip：★ 与 ⧉ 都在色块右上角",
          chip_ops and chip_ops["hasFav"] and chip_ops["hasCp"]
          and chip_ops["gapRight"] <= 8 and chip_ops["gapTop"] <= 8,
          str(chip_ops))

    click("#typeBtns .fbtn[data-v='ramp']")
    settle(page)
    ramp_ops = ops_box("#grWrap .cmb")
    check("色阶条：★ 与 ⧉ 都在标题行右上角",
          ramp_ops and ramp_ops["hasFav"] and ramp_ops["hasCp"]
          and ramp_ops["gapRight"] <= 16 and ramp_ops["gapTop"] <= 16,
          str(ramp_ops))

    # chip 的 ⧉ 真能复制这个色（单色只能靠右键 / 长按菜单复制，触屏够不着）。
    page.evaluate("""() => {
      window.__copied = [];
      try {
        Object.defineProperty(navigator, 'clipboard', {configurable: true, value: {
          writeText: function(t) { window.__copied.push(t); return Promise.resolve(); },
          readText: function() { return Promise.resolve(window.__copied[window.__copied.length - 1] || ''); }
        }});
      } catch (e) {}
    }""")
    click("#typeBtns .fbtn[data-v='color']")
    settle(page)
    cp = page.evaluate("""() => {
        const c = document.querySelector('#colGroups .chip');
        const hex = c.dataset.hex;
        c.querySelector('.cp').click();
        return hex;
    }""")
    settle(page)
    copied = page.evaluate("() => (window.__copied || []).join('|')")
    check("单色 chip 的 ⧉ 复制这个色",
          copied.upper() == cp.upper(), f"{copied!r} vs {cp!r}")

    # 色阶能收藏：★ → FAVS 里出现 {cmap: 名}，收藏视图里出现这条色阶。
    click("#typeBtns .fbtn[data-v='ramp']")
    settle(page)
    rname = page.evaluate("""() => {
        const b = document.querySelector('#grWrap .cmb .fav');
        const nm = b.closest('.cmb').querySelector('.cmn').textContent.trim();
        b.click();
        return nm;
    }""")
    settle(page)
    st = page.evaluate("() => JSON.stringify(FAVS)")
    check("色阶 ★ 收藏：存成 {cmap: 名}", ('"cmap":"' + rname + '"') in st, st)
    click("#favOnlyBtn")
    settle(page)
    fr = page.eval_on_selector_all("#fvBody .cmb .cmn", "e => e.map(x => x.textContent.trim())")
    check("收藏视图里出现收藏的色阶", rname in fr, f"{rname} not in {fr}")
    click("#fvKind .fbtn[data-v='ramp']")
    settle(page)
    only = page.eval_on_selector_all("#fvBody .cmb .cmn", "e => e.map(x => x.textContent.trim())")
    check("收藏视图「收藏类型→色阶」筛出收藏的色阶", only == [rname], str(only))
    # 收藏视图里的色板卡也有复制按钮（与主结果区同一套）。
    click("#fvKind .fbtn[data-v='all']")
    settle(page)
    fv_ops = ops_box("#fvBody .pal")
    check("收藏视图的色板卡也有 ★ 与 ⧉",
          fv_ops and fv_ops["hasFav"] and fv_ops["hasCp"]
          and fv_ops["gapRight"] <= 16 and fv_ops["gapTop"] <= 32,
          str(fv_ops))
    # 退出收藏视图，别把状态留给后面的用例。
    click("#favOnlyBtn")
    settle(page)

    # ===== 16. 默认排序：常用 / 常见的分类与颜色靠前 =====
    page.evaluate("clearAllFilters(); setContent('pal')")
    settle(page)
    pal_order = page.evaluate("""() => {
      const idx = n => PAL_INDEX.findIndex(p => p.name === n);
      const firstStd = PAL_INDEX.find(p => p.group !== '精选策展');
      const secFirst = g => PAL_INDEX.findIndex(p => p.group === g);
      return {
        firstStdGroup: firstStd && firstStd.group,
        seabornBeforeTol: secFirst('seaborn 系列') < secFirst('Paul Tol 系列'),
        tab10: idx('tab10 · Tableau 10'),
        okabe: idx('Okabe-Ito（色盲友好·推荐）'),
        tab20b: idx('tab20b · D3 category20b'),
        ggplot: idx('ggplot2 默认五色'),
        ibm: idx('IBM 色盲安全 5'),
      };
    }""")
    check("推荐顺序：常用来源靠前（seaborn 先于 Paul Tol）",
          pal_order["firstStdGroup"] == "期刊色板 · ggsci" and pal_order["seabornBeforeTol"],
          str(pal_order))
    check("推荐顺序：组内常用套系靠前（tab10 / Okabe-Ito / ggplot2）",
          0 <= pal_order["tab10"] < pal_order["tab20b"]
          and 0 <= pal_order["okabe"] < pal_order["tab20b"]
          and 0 <= pal_order["ggplot"] < pal_order["ibm"], str(pal_order))

    # ===== 五组显式排序（不靠 data.js 书写顺序兜底） =====
    grp_order = page.evaluate("""() => {
      const idx = n => PAL_INDEX.findIndex(p => p.name === n);
      return {
        mpl4: idx('经典科研四色'),
        okabe: idx('色盲友好 Okabe-Ito'),
        geo: idx('地质分层'),
        highdiff: idx('高区分度四色'),
        guofeng: idx('故宫红墙'),
        flatui: idx('Flat UI'),
        eyecare: idx('护眼色'),
        simpsons: idx('辛普森一家'),
        github: idx('GitHub Primer 17'),
        ucsc: idx('UCSC Genome Browser 26'),
      };
    }""")
    check("推荐顺序：策展组常用在前（matplotlib 默认第一、窄门题材垫底）",
          grp_order["mpl4"] == 0
          and 0 <= grp_order["okabe"] < grp_order["geo"]
          and 0 <= grp_order["okabe"] < grp_order["highdiff"]
          and grp_order["geo"] < grp_order["guofeng"], str(grp_order))
    check("推荐顺序：影视组护眼色在前、影视主题垫底",
          grp_order["flatui"] < grp_order["eyecare"] < grp_order["simpsons"], str(grp_order))
    check("推荐顺序：生信组 GitHub Primer 打头",
          grp_order["github"] < grp_order["ucsc"], str(grp_order))

    # 排序表与数据必须对得上：表里点了库里没有的名字 → 该条排序静默失效。
    stale = page.evaluate("""() => {
      const missing = [];
      const palNames = new Set(PAL_INDEX.map(p => p.name));
      Object.entries(PAL_WITHIN_FIRST).forEach(([g, list]) => list.forEach(n => {
        if (!palNames.has(n)) missing.push('色板/' + g + '/' + n);
      }));
      const rampNames = new Set(GRAD_ALL.map(g => g.name));
      Object.entries(CMAP_FIRST).forEach(([c, list]) => list.forEach(n => {
        if (!rampNames.has(n)) missing.push('色阶/' + c + '/' + n);
      }));
      const colNames = new Set(CFG_COLOR.items.map(i => i.name));
      COLOR_POP_T0.forEach(n => { if (!colNames.has(n)) missing.push('单色T0/' + n); });
      COLOR_POP_T1.forEach(n => { if (!colNames.has(n)) missing.push('单色T1/' + n); });
      /* 基础色带（排在最前的那撮标准色）也要全部点得到名 */
      COLOR_BASE.forEach(n => { if (!colNames.has(n)) missing.push('单色基础色/' + n); });
      /* 精选策展要全部点名：漏一个就退回「按数据顺序排」，顺序又不可预期了 */
      const curated = PAL_INDEX.filter(p => p.group === '精选策展').length;
      if ((PAL_WITHIN_FIRST['精选策展'] || []).length !== curated) missing.push('精选策展未全部点名');
      return missing;
    }""")
    check("排序表里的名字都在数据里（改名后不会静默失效）", not stale, "、".join(stale[:6]))

    # 场景方案内的推荐次序也要与「精选策展」里的排名一致。
    scene_order = page.evaluate("""() => {
      const sc = n => (DATA.schemes || []).find(s => s.scene.indexOf(n) >= 0) || {};
      const cur = n => PAL_INDEX.filter(p => p.group === '精选策展').map(p => p.name);
      const rel = (list, g) => list.filter(x => cur(g).indexOf(x) >= 0)
        .map(x => cur(g).indexOf(x));
      const guofeng = sc('国风');
      const med = sc('医学');
      const relMaps = sc('相关性矩阵');
      const ramp = GRAD_ALL.filter(g => g.cat === '发散型（正负对比）').map(g => g.name);
      return {
        guofeng: guofeng.pals || [],
        guofengRanks: rel(guofeng.pals || [], '国风'),
        med: med.pals || [],
        medRanks: rel(med.pals || [], '学术'),
        maps: relMaps.maps || [],
        mapRanks: (relMaps.maps || []).map(m => ramp.indexOf(m)),
      };
    }""")
    check("场景方案：推荐次序与精选策展里的排名一致（国风 / 医学）",
          scene_order["guofengRanks"] and all(
            scene_order["guofengRanks"][i] < scene_order["guofengRanks"][i + 1]
            for i in range(len(scene_order["guofengRanks"]) - 1))
          and scene_order["medRanks"] and all(
            scene_order["medRanks"][i] < scene_order["medRanks"][i + 1]
            for i in range(len(scene_order["medRanks"]) - 1)), str(scene_order))
    check("场景方案：推荐色阶的次序与色阶列表里的次序一致（发散型）",
          scene_order["mapRanks"] and all(
            scene_order["mapRanks"][i] < scene_order["mapRanks"][i + 1]
            for i in range(len(scene_order["mapRanks"]) - 1)), str(scene_order))

    page.evaluate("setContent('color')")
    settle(page)
    hue_doms = page.eval_on_selector_all("#colHue .fbtn", "e => e.map(x => x.dataset.v)")
    hue_expected = page.evaluate("HUE_ORDER")
    # 色系是一组 .fbtn（色样 + 族名 + 数量），第一个是「全部色系」复位钮。
    check("色系按钮按常用度排序（HUE_ORDER，首项为「全部色系」）",
          hue_doms == ["all"] + hue_expected, str(hue_doms))
    check("色系按钮带可见的族名（不再是一排认不出的裸圆点）",
          page.eval_on_selector_all("#colHue .fbtn .hsw", "e => e.length") == len(hue_expected))
    red_pos = page.evaluate("""() => {
      const ns = [...document.querySelectorAll('#colGroups .chip')].map(c => c.dataset.label);
      return {dahong: ns.indexOf('大红'), lichun: ns.indexOf('丽春红'),
              red: ns.indexOf('red'), first: ns.slice(0, 3)};
    }""")
    check("单色族内常用名在前（大红 / red 先于生僻名 丽春红）",
          0 <= red_pos["dahong"] < red_pos["lichun"]
          and 0 <= red_pos["red"] < red_pos["lichun"], str(red_pos))
    # 把「名闻已久却落在 2 档长尾里」的名字提上来。
    pop_pos = page.evaluate("""() => {
      const popOf = n => { const it = CFG_COLOR.items.find(i => i.name === n); return it ? it.pop : -1; };
      return {yaohuang: popOf('姚黄'), haiqing: popOf('海青'), shangeng: popOf('山梗紫'),
              qinglian: popOf('青莲'), huilv: popOf('灰绿'), kebaozong: popOf('可可棕'),
              dusty: popOf('dusty blue'), terra: popOf('terracotta')};
    }""")
    check("单色常用度：名闻已久的传统色与口语名已提档（不再埋在长尾）",
          pop_pos["yaohuang"] == 0 and pop_pos["haiqing"] == 0 and pop_pos["shangeng"] == 0
          and pop_pos["qinglian"] == 1 and pop_pos["huilv"] == 1 and pop_pos["kebaozong"] == 1
          and pop_pos["dusty"] == 1 and pop_pos["terra"] == 1, str(pop_pos))
    # 分档表两头都复核过——生僻名让位、高频名提档。
    pop_pos2 = page.evaluate("""() => {
      const popOf = n => { const it = CFG_COLOR.items.find(i => i.name === n); return it ? it.pop : -1; };
      return {dousha: popOf('豆沙'), zhuhuang: popOf('竹篁绿'), yinzhu: popOf('银朱'),
              wumeizi: popOf('乌梅紫'), bohe: popOf('薄荷绿'), meiguohong: popOf('玫瑰红'),
              darkgreen: popOf('darkgreen'), hotpink: popOf('hot pink')};
    }""")
    check("单色常用度：查资料才用得上的名字让位（豆沙 / 竹篁绿 / 银朱 / 乌梅紫 降到 1 档）",
          pop_pos2["dousha"] == 1 and pop_pos2["zhuhuang"] == 1 and pop_pos2["yinzhu"] == 1
          and pop_pos2["wumeizi"] == 1, str(pop_pos2))
    check("单色常用度：高频名提档（薄荷绿 / 玫瑰红 进 0 档）",
          pop_pos2["bohe"] == 0 and pop_pos2["meiguohong"] == 0, str(pop_pos2))
    check("单色常用度：同一颜色的两种写法同档（darkgreen ↔ dark green、hot pink ↔ hotpink）",
          pop_pos2["darkgreen"] == 0 and pop_pos2["hotpink"] == 0, str(pop_pos2))
    # 推荐顺序 =「基础色带 → 常用度 → 色系族 → 来源 → 名字」，
    # 全站最常用的白 / 黑 / 灰不必等族序走完彩虹才露面。
    base_pos = page.evaluate("""() => {
      const ns = [...document.querySelectorAll('#colGroups .chip')].map(c => c.dataset.label);
      const idx = n => ns.indexOf(n);
      const head = ns.slice(0, COLOR_BASE.length);
      return {white: idx('white'), black: idx('black'), gray: idx('gray'),
              red: idx('red'), blue: idx('blue'), green: idx('green'),
              headOk: head.join(',') === COLOR_BASE.join(','),
              bandCount: COLOR_BASE.length,
              last: ns.length - 1};
    }""")
    check("单色：最常用的白 / 黑 / 灰 / 红 / 蓝 / 绿排在最前六位",
          base_pos["white"] == 0 and base_pos["black"] == 1 and base_pos["gray"] == 2
          and base_pos["red"] == 3 and base_pos["blue"] == 4 and base_pos["green"] == 5,
          str(base_pos))
    check("单色：基础色带按 COLOR_BASE 表的次序整体排在最前",
          base_pos["headOk"], str(base_pos))
    # 同名不同来源必须同档（chartreuse / chocolate / darkblue / goldenrod /
    # lightblue / wheat / yellowgreen 这 7 个名字不能分成两档）。
    same_tier = page.evaluate("""() => {
      const byName = {};
      CFG_COLOR.items.forEach(it => {
        const k = it.name.toLowerCase();
        (byName[k] = byName[k] || []).push(it.pop);
      });
      const bad = Object.keys(byName).filter(n => {
        const v = byName[n];
        return v.length > 1 && new Set(v).size > 1;
      });
      return bad;
    }""")
    check("单色常用度：同一个名字在各个来源里落在同一档", not same_tier,
          "、".join(same_tier[:6]))
    # 「按色系族」排法：族序浏览仍能一键回到（红族仍连成一块）。
    fam_pos = page.evaluate("""() => {
      const set = v => { const s = document.getElementById('colSort'); s.value = v;
                        s.dispatchEvent(new Event('change')); };
      set('fam');
      const ns = [...document.querySelectorAll('#colGroups .chip')].map(c => c.dataset.label);
      const model = CFG_COLOR.items
        .filter(it => colorPass(it, {src: FACET.colSrc, hue: FACET.colHue,
                                     light: FACET.colLight, q: curState.q}))
        .slice().sort((a, b) => colorCmp(a, b, 'fam'));
      const ml = model.map(it => it.name);
      const idx = n => ns.indexOf(n);
      return {matches: ns.length === ml.length && ns.every((n, i) => n === ml[i]),
              dahong: idx('dahong'), firstBlue: ns.indexOf('blue'),
              redFirst: ns.slice(0, 3).join(','),
              hasOption: [...document.getElementById('colSort').options]
                .some(o => o.value === 'fam')};
    }""")
    page.evaluate("""() => { const s = document.getElementById('colSort'); s.value = 'pop';
                               s.dispatchEvent(new Event('change')); }""")
    settle(page)
    check("单色：新增「按色系族」排法且渲染次序与模型一致", fam_pos["matches"]
          and fam_pos["hasOption"], str(fam_pos))
    # 中文名按**拼音**排：localeCompare('zh-Hans-CN') 在 Chromium 里给的是
    # 笔画序——茄皮紫 会排在 栗棕 前。
    py_order = page.evaluate("""() => {
      const ns = [...document.querySelectorAll('#colGroups .chip')].map(c => c.dataset.label);
      const idx = n => ns.indexOf(n);
      /* 渲染出来的次序必须与模型排序逐条一致（同名的色跨来源重复，
         不能按名字反查条目——要按整条数组比） */
      const model = CFG_COLOR.items
        .filter(it => colorPass(it, {src: FACET.colSrc, hue: FACET.colHue,
                                     light: FACET.colLight, q: curState.q}))
        .slice().sort((a, b) => colorCmp(a, b, 'pop'));
      const ml = model.map(it => it.name);
      const domMatches = ns.length === ml.length && ns.every((n, i) => n === ml[i]);
      /* 同一（基础色带, 常用度档, 族, 来源）之内，名字键单调不减而非严格递增：
         拼音键相等并不罕见（同音异字：浅灰 / 铅灰、殷红 / 烟红…），这些并列
         由稳定排序按数据原始次序收尾；但「键相等」必须是同音异字而非重复条目。
         注意：比较器的键链是「带 → 档 → 族 → 来源 → 名字」，必须用同一把尺子比，
         否则这条断言会在新次序下假红。 */
      const monotone = model.every((it, i) => {
        if (i === 0) return true;
        const p = model[i - 1];
        const same = p.bd === it.bd && p.pop === it.pop && p.fi === it.fi && p.sr === it.sr;
        return !same || p.nk <= it.nk;
      });
      const noDupName = model.every((it, i) => {
        if (i === 0) return true;
        const p = model[i - 1];
        const sameKey = p.bd === it.bd && p.pop === it.pop && p.fi === it.fi
                        && p.sr === it.sr && p.nk === it.nk;
        return !sameKey || p.name !== it.name;
      });
      return {qie: idx('茄皮紫'), li: idx('栗棕'), domMatches, monotone, noDupName};
    }""")
    check("单色中文名按拼音排（茄皮紫(qie) 在 栗棕(li) 之后）",
          py_order["qie"] > 0 and py_order["li"] > 0 and py_order["qie"] > py_order["li"],
          str(py_order))
    check("单色族内同档名按拼音单调（不靠 localeCompare 的笔画序）", py_order["monotone"],
          str(py_order))
    check("拼音键相同的只能是同音异字（不得有同名重复条目）", py_order["noDupName"],
          str(py_order))
    check("单色渲染次序与模型排序一致", py_order["domMatches"], str(py_order))
    # 排序下拉的属性排序（明度两端 / 名称 / 鲜艳 / 对比度）。
    sort_probe = page.evaluate("""() => {
      const set = v => { const s = document.getElementById('colSort'); s.value = v;
                        s.dispatchEvent(new Event('change')); };
      const labels = () => [...document.querySelectorAll('#colGroups .chip')].map(c => c.dataset.label);
      const out = {};
      set('light');  out.light = labels().slice(0, 3);
      set('dark');   out.dark = labels().slice(0, 3);
      set('name');   out.name = labels().slice(0, 3);
      set('vivid');  out.vivid = labels().slice(0, 3);
      set('contrast'); out.contrast = labels().slice(0, 3);
      set('pop');
      return out;
    }""")
    check("单色排序：明度 亮→暗 / 暗→亮 两端相反（最亮 ≠ 最暗）",
          sort_probe["light"][0] != sort_probe["dark"][0]
          and sort_probe["light"][0] != sort_probe["vivid"][0], str(sort_probe))
    check("单色排序：按名称时中文与英文名混排在同一把字母尺上",
          all(n == n.lower() for n in sort_probe["name"]), str(sort_probe))
    search(page, "red")
    settle(page)
    exact_reds = page.eval_on_selector_all(
        "#colGroups .chip", "e => e.slice(0, 2).map(c => c.dataset.label)")
    check("单色搜索 red：完全同名的 red 排在最前",
          len(exact_reds) == 2 and all(n == "red" for n in exact_reds), str(exact_reds))
    search(page, "")
    settle(page)
    # 明度档筛选与它的分面计数（徽标 = 点它之后真实看到的条数）。
    light_probe = page.evaluate("""() => {
      const out = {};
      ['light', 'mid', 'deep'].forEach(v => {
        document.querySelector('#colLight .fbtn[data-v="' + v + '"]').click();
        out[v] = { badge: document.querySelector('#colLight .fbtn[data-v="' + v + '"] .fc').textContent,
                   n: document.querySelectorAll('#tab-color .chip').length };
      });
      document.querySelector('#colLight .fbtn[data-v="all"]').click();
      out.all = document.querySelectorAll('#tab-color .chip').length;
      return out;
    }""")
    check("单色明度筛选：徽标 = 实际条数（三档互斥且覆盖全库）",
          all(light_probe[v]["badge"] == str(light_probe[v]["n"]) for v in ("light", "mid", "deep"))
          and light_probe["all"] == 1623
          and light_probe["light"]["n"] + light_probe["mid"]["n"] + light_probe["deep"]["n"] == 1623,
          str(light_probe))

    page.evaluate("setContent('ramp')")
    settle(page)
    ramp_order = page.evaluate("""() => {
      const idx = n => GRAD_ALL.findIndex(g => g.name === n);
      return {
        first: GRAD_ALL[0] && GRAD_ALL[0].name,
        blues: idx('Blues'), pb: idx('PuBu'),
        rdbu: idx('RdBu'), coolwarm: idx('coolwarm'),
        dsFirst: GRAD_ALL.find(g => g.cat === DS_CAT),
      };
    }""")
    check("色阶默认顺序：viridis 首位、Blues 先于 PuBu",
          ramp_order["first"] == "viridis"
          and 0 <= ramp_order["blues"] < ramp_order["pb"], str(ramp_order))
    check("设计系统色阶：Tailwind · blue 最先",
          ramp_order["dsFirst"] and ramp_order["dsFirst"]["name"] == "Tailwind · blue",
          str(ramp_order["dsFirst"]))

    # ===== 所有分面轴的「徽标 = 点它之后真实看到的条数」 =====
    # 选中的选项也显示数量，于是全站每一个分面数字都是对用户的承诺
    # （「点它就会看到这么多」）；数字写错用户无从察觉，只能靠这一段守住。
    cross_axis = page.evaluate("""(async () => {
      const wait = ms => new Promise(r => setTimeout(r, ms));
      const bad = [];
      const note = (g, v, badge, n) => {
        if (String(n) !== String(badge)) bad.push(g + '[' + v + '] 徽标' + badge + '≠实际' + n);
      };
      const res = () => ({
        pal: document.querySelectorAll('#curGrid .pal').length,
        ramp: document.querySelectorAll('#grWrap .cmb').length,
        color: document.querySelectorAll('#colGroups .chip').length,
        fav: document.querySelectorAll('#fvBody .pal, #fvBody .chip, #fvBody .cmb').length,
      });
      const clear = async () => { clearAllFilters(); await wait(0); };
      const goTab = async (v) => {
        document.querySelector('#typeBtns .fbtn[data-v="' + v + '"]').click();
        await wait(0);
      };

      // 精选页：用途下拉（数量写在选项文本里）
      await clear();
      for (const id of ['curScope']) {
        const el = document.getElementById(id);
        for (const o of [...el.options]) {
          const m = o.textContent.match(/（(\\d+)）/);
          if (!m) { bad.push('#' + id + '[' + o.value + '] 选项文本里没有数量'); continue; }
          const cur = el.value;
          el.value = o.value; el.dispatchEvent(new Event('change'));
          await wait(0);
          note('#' + id, o.value, m[1], res().pal);
          el.value = cur; el.dispatchEvent(new Event('change'));
          await wait(0);
        }
      }
      // 精选页：色盲安全开关（徽标 = 打开它之后的结果数）
      {
        const b = document.getElementById('cvdSafeBtn');
        const fc = b.querySelector('.fc');
        const badge = fc && !fc.hidden ? fc.textContent.trim() : '(无徽标)';
        b.click(); await wait(0);
        note('#cvdSafeBtn', 'on', badge, res().pal);
        b.click(); await wait(0);
      }
      // 单色页：色系按钮（色样 + 族名 + 数量徽标）/ 明度档 / 来源按钮
      await clear(); await goTab('color');
      for (const dot of [...document.querySelectorAll('#colHue .fbtn')]) {
        const fc = dot.querySelector('.fc');
        if (!fc || fc.hidden) { bad.push('#colHue[' + dot.dataset.v + '] 没有数量'); continue; }
        const badge = fc.textContent.trim();
        dot.click(); await wait(0);
        note('#colHue', dot.dataset.v, badge, res().color);
      }
      for (const b of [...document.querySelectorAll('#colLight .fbtn')]) {
        const fc = b.querySelector('.fc');
        if (!fc || fc.hidden) { bad.push('#colLight[' + b.dataset.v + '] 没有数量'); continue; }
        const badge = fc.textContent.trim();
        b.click(); await wait(0);
        note('#colLight', b.dataset.v, badge, res().color);
      }
      for (const b of [...document.querySelectorAll('#colSrc .fbtn')]) {
        const fc = b.querySelector('.fc');
        if (!fc || fc.hidden) { bad.push('#colSrc[' + b.dataset.v + '] 没有数量'); continue; }
        const badge = fc.textContent.trim();
        b.click(); await wait(0);
        note('#colSrc', b.dataset.v, badge, res().color);
      }
      // 色阶页：类别 / 类型
      await clear(); await goTab('ramp');
      for (const sel of ['#grCat', '#grType']) {
        for (const b of [...document.querySelectorAll(sel + ' .fbtn')]) {
          const fc = b.querySelector('.fc');
          if (!fc || fc.hidden) { bad.push(sel + '[' + b.dataset.v + '] 没有数量'); continue; }
          const badge = fc.textContent.trim();
          b.click(); await wait(0);
          note(sel, b.dataset.v, badge, res().ramp);
        }
      }
      // 收藏视图：收藏类型（先保证有收藏，否则这一段空跑）
      await clear(); await goTab('pal');
      for (const card of [...document.querySelectorAll('#curGrid .pal')].slice(0, 3)) {
        const f = card.querySelector('.fav');
        if (f && !f.classList.contains('on')) f.click();
      }
      await wait(0);
      document.getElementById('favOnlyBtn').click(); await wait(0);
      for (const b of [...document.querySelectorAll('#fvKind .fbtn')]) {
        const fc = b.querySelector('.fc');
        if (!fc || fc.hidden) { bad.push('#fvKind[' + b.dataset.v + '] 没有数量'); continue; }
        const badge = fc.textContent.trim();
        b.click(); await wait(0);
        note('#fvKind', b.dataset.v, badge, res().fav);
      }
      await clear();
      return bad;
    })()""")
    check("不变量：全部分面轴的徽标 = 点它之后真实看到的条数"
          "（来源/场景下拉/色盲安全/色系/明度/单色来源/色阶类别/色阶类型/收藏类型）",
          len(cross_axis) == 0, str(cross_axis[:6]))

    check("全流程无 JS 报错", not errors, "; ".join(errors[:3]))

# ===== 二、色系与鲜艳度 =====
# 期望的族断言（名讳层）：名字 → 族。逐条对着站点实现核。
EXPECT_FAMILY = [
    # —— CSS 官方名：色相角分不开的那几族 ——
    ("purple", "purple"),        # #800080 的 Oklch 色相角与 magenta 完全相同（328.4°）
    ("violet", "purple"),        # #EE82EE 同上（327.2°）
    ("plum", "purple"),          # #DDA0DD 同上
    ("brown", "orange"),         # #A52A2A 的色相角 25.6°，落在红区，但它是棕
    # —— 中国传统色：名字里的族声明 ——
    ("牵牛紫", "purple"),
    ("茄皮紫", "purple"),
    ("栗棕", "orange"),
    ("火山棕", "orange"),
    ("蟹壳绿", "green"),         # 暗黄绿的色相角落在黄区，名字说是绿
    ("枯绿", "green"),
    ("尘灰", "gray"),            # 暖灰的色相角落在黄区，名字说是灰
    ("玫瑰灰", "gray"),
    ("万寿菊黄", "yellow"),      # 橙底的花黄，色相角落在橙区，名字说是黄
    ("初熟杏黄", "yellow"),
    ("樱草紫", "purple"),
]
# 近中性色：名字里有颜色词也不改（彩度 < 0.040，判据归灰 / 白 / 黑）
NEUTRAL_NAMES = ["乌梅紫", "暗蓝紫", "芝兰紫", "云杉绿"]


def _sec_hue_facet(browser):
    """色系族名讳校正 / 鲜艳度分面 / 白底可读 / 色相环排序。"""
    page = browser.new_page(viewport={"width": 1600, "height": 1000})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto(URL + "#tab=color")
    settle(page)

    # ===== A. 名讳校正层 =====
    got = page.evaluate("""(pairs) => pairs.map(([n, f]) => {
      const it = (DATA.css || []).find(x => x.name === n);
      let hex = it ? it.hex : null;
      if (!hex) {
        for (const arr of Object.values(DATA.zhongguose)) {
          const t = arr.find(x => x.name === n);
          if (t) { hex = t.hex; break; }
        }
      }
      return hex ? hueFamilyOf(hex, n) : null;
    })""", [[n, f] for n, f in EXPECT_FAMILY])
    for (name, want), g in zip(EXPECT_FAMILY, got):
        check(f"名讳层：{name} 归 {want}", g == want, f"实得 {g}")

    neut = page.evaluate("""(names) => names.map(n => {
      let hex = null;
      for (const arr of Object.values(DATA.zhongguose)) {
        const t = arr.find(x => x.name === n);
        if (t) { hex = t.hex; break; }
      }
      return hex ? hueFamilyOf(hex, n) : null;
    })""", NEUTRAL_NAMES)
    for n, g in zip(NEUTRAL_NAMES, neut):
        check(f"近中性色不校正：{n} 仍在灰族", g == "gray", f"实得 {g}")

    # UI 上点「紫」，茄皮紫 / 牵牛紫要真的出现（名讳层在筛选里生效）
    page.eval_on_selector('#colHue .fbtn[data-v="purple"]', "e => e.click()")
    settle(page)
    labels = page.evaluate("() => Array.from(document.querySelectorAll('#colGroups .chip')).map(c => c.dataset.label)")
    check("筛「紫」能看到茄皮紫", "茄皮紫" in labels)
    check("筛「紫」能看到牵牛紫", "牵牛紫" in labels)
    check("筛「紫」看不到玫瑰灰（那是灰族）", "玫瑰灰" not in labels)
    page.eval_on_selector('#colHue .fbtn[data-v="all"]', "e => e.click()")
    settle(page)

    # ===== B. 鲜艳度分面 =====
    total = page.locator("#colGroups .chip").count()
    check("单色总数 1623", total == 1623, str(total))
    badges = page.evaluate("""() => {
      const out = {};
      document.querySelectorAll('#colChroma .fbtn').forEach(b => {
        const c = b.querySelector('.fc');
        out[b.dataset.v] = c ? parseInt(c.textContent, 10) : null;
      });
      return out;
    }""")
    check("鲜艳度三档互斥且覆盖全库",
          badges.get("soft", 0) + badges.get("mid", 0) + badges.get("vivid", 0) == 1623,
          str(badges))
    for v, want in (("soft", 420), ("mid", 528), ("vivid", 675)):
        check(f"鲜艳度「{v}」计数 {want}", badges.get(v) == want, str(badges.get(v)))
        page.eval_on_selector(f'#colChroma .fbtn[data-v="{v}"]', "e => e.click()")
        settle(page)
        n = page.locator("#colGroups .chip").count()
        check(f"点「{v}」后命中数 = 徽标数", n == want, f"{n} vs {want}")
    page.eval_on_selector('#colChroma .fbtn[data-v="all"]', "e => e.click()")
    settle(page)

    # 与其它维度叠加：来源 = 传统色 + 鲜艳度 = 艳
    page.eval_on_selector('#colSrc .fbtn[data-v="trad"]', "e => e.click()")
    page.eval_on_selector('#colChroma .fbtn[data-v="vivid"]', "e => e.click()")
    settle(page)
    n_both = page.locator("#colGroups .chip").count()
    # 注意：期望值独立重算，不能用 items 里的 it.cb（那是按 chromaBucketOf 落的，
    # 口径改错时两边同步偏，断言恒成立）。这里直接从色值算 C* 再比阈值。
    n_src = page.evaluate("""() => CFG_COLOR.items.filter(it =>
      it.src === 'trad' && hexToOklch(it.hex)[1] >= CHROMA_T.vivid).length""")
    check("鲜艳度与来源可叠加", n_both == n_src, f"{n_both} vs {n_src}")
    page.eval_on_selector("#fpClear", "e => e.click()")
    settle(page)

    # ===== C. 白底可读 =====
    page.eval_on_selector("#colReadableBtn", "e => e.click()")
    settle(page)
    cw = page.evaluate("""() => Array.from(document.querySelectorAll('#colGroups .chip'))
      .map(c => ({hex: c.dataset.hex, cr: contrastRatio(c.dataset.hex, '#FFFFFF')}))""")
    check("白底可读筛出的色都 ≥ 4.5", all(x["cr"] >= 4.5 for x in cw), str(len(cw)))
    check("白底可读命中 534 条", len(cw) == 534, str(len(cw)))
    # DESIGN.md §3.1c″ 里抄着同样这几个数——文档里的数与实测必须一致：
    # 上面几条量的是站点真实行为，文档里的数是人抄的，两边对不上必有一处过期。
    dsg = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    for label, n in (("淡", 420), ("适中", 528), ("艳", 675)):
        check(f"DESIGN.md 里的「{label} {n}」与实测一致", f"{label} {n}" in dsg)
    check("DESIGN.md 里的白底可读条数与实测一致", f"{len(cw)} 条" in dsg)
    check("开关 aria-pressed=true", page.get_attribute("#colReadableBtn", "aria-pressed") == "true")

    # ===== E. URL 状态 =====
    # 分面改动走的是 400ms 防抖的 writeHash：不等它写完，读到的是上一屏的旧 URL。
    wait_hash(page)
    check("URL 带 cread=1", "cread=1" in page.url, page.url)
    url = page.url
    page.goto(url)
    settle(page)
    check("刷新后白底可读仍开着", page.get_attribute("#colReadableBtn", "aria-pressed") == "true")
    check("刷新后命中数不变", page.locator("#colGroups .chip").count() == len(cw))

    # 非法值回落
    page.goto(URL + "#tab=color&cchroma=nope&cread=x")
    settle(page)
    check("非法 cchroma 回落为全部", page.locator("#colGroups .chip").count() == 1623)
    check("非法 cread 回落为关", page.get_attribute("#colReadableBtn", "aria-pressed") == "false")

    # ===== F. 条件条 =====
    page.eval_on_selector('#colChroma .fbtn[data-v="vivid"]', "e => e.click()")
    settle(page)
    page.eval_on_selector("#colReadableBtn", "e => e.click()")
    settle(page)
    chips = page.evaluate("() => Array.from(document.querySelectorAll('#curActive .ac b')).map(b => b.textContent)")
    check("条件条有鲜艳度 chip", any("鲜艳度" in c for c in chips), str(chips))
    check("条件条有白底可读 chip", any("白底可读" in c for c in chips), str(chips))
    # 单独撤销「白底可读」
    page.evaluate("""() => {
      const acs = Array.from(document.querySelectorAll('#curActive .ac'));
      const hit = acs.find(a => a.textContent.includes('白底可读'));
      hit.querySelector('button').click();
    }""")
    settle(page)
    check("撤销白底可读后只剩鲜艳度条件",
          page.get_attribute("#colReadableBtn", "aria-pressed") == "false")
    check("撤销后条件条少一枚",
          len(page.evaluate("() => Array.from(document.querySelectorAll('#curActive .ac'))")) == 1)
    page.eval_on_selector("#fpClear", "e => e.click()")
    settle(page)
    check("清空全部恢复全量", page.locator("#colGroups .chip").count() == 1623)

    # ===== D. 色相环排序 =====
    opts = page.evaluate("() => Array.from(document.querySelectorAll('#colSort option')).map(o => o.value)")
    check("排序下拉有「色相环」", "hue" in opts, str(opts))
    page.select_option("#colSort", "hue")
    settle(page)
    first = page.evaluate("""() => {
      const c = document.querySelector('#colGroups .chip');
      return {label: c.dataset.label, hex: c.dataset.hex};
    }""")
    h = page.evaluate("(hex) => hexToOklch(hex)[2]", first["hex"])
    check("色相环首项在红侧（色相角 < 39°）", h < 39 or h > 330, f"{first['label']} h={h:.1f}")
    last = page.evaluate("""() => {
      const cs = document.querySelectorAll('#colGroups .chip');
      const c = cs[cs.length - 1];
      return {label: c.dataset.label, hex: c.dataset.hex};
    }""")
    # 末项应为中性色（灰 / 白 / 黑），它们没有色相、排在环外；
    # 注意：判定要用带名字的族，名讳层会把「紫灰」判成灰族。
    last_fam = page.evaluate("(a) => hueFamilyOf(a.hex, a.label)", last)
    check("色相环末项是中性色", last_fam in ("gray", "white", "black"), f"{last['label']}={last_fam}")
    wait_hash(page)
    check("URL 带 csort=hue", "csort=hue" in page.url, page.url)

    # ===== 控制台 =====
    check("全程无 JS 报错", not errors, str(errors[:3]))

# ===== 三、色阶排序 =====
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


def _sec_ramp_sort(browser):
    """色阶排序与三页名称统一。"""
    page = browser.new_page(viewport={"width": 1600, "height": 1000})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)

    # ===== A. 面板与控件 =====
    page.goto(URL + "#tab=ramp")
    settle(page)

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
        settle(page)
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
    settle(page)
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
    settle(page)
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
    settle(page)
    page.click("#fpClear")
    settle(page)
    cleared = page.evaluate("""() => ({
      sort: document.getElementById('grSort').value,
      cnt: document.getElementById('filterCnt').hidden,
    })""")
    check("「清空全部」能清掉色阶排序",
          cleared["sort"] == "pop" and cleared["cnt"] is True, str(cleared))

    # ===== F. 色阶页的「色盲安全 ✓」开关 =====
    page.goto(URL + "#tab=ramp")
    settle(page)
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
    settle(page)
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
    settle(page)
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
    settle(page)
    page.evaluate("() => writeHash()")
    settle(page)
    h2 = page.evaluate("location.hash")
    check("开关写进 hash（grcvd=1）", "grcvd=1" in h2, h2)
    page.goto(URL + h2)
    settle(page)
    restored2 = page.evaluate("""() => ({
      pressed: document.getElementById('grCvdBtn').getAttribute('aria-pressed'),
      n: document.querySelectorAll('#grWrap .cmb').length,
    })""")
    check("hash 往返后开关还原",
          restored2["pressed"] == "true" and restored2["n"] == sw["pass"], str(restored2))

    # ===== D. URL 状态 =====
    page.select_option("#grSort", "cvd")
    settle(page)
    page.evaluate("() => writeHash()")
    settle(page)
    h = page.evaluate("location.hash")
    check("排序写进 hash（gsort=）", "gsort=cvd" in h, h)
    page.goto(URL + h)
    settle(page)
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
    settle(page)
    bad = page.evaluate("""() => ({
      sort: document.getElementById('grSort').value,
      n: document.querySelectorAll('#grWrap .cmb').length,
    })""")
    check("非法 gsort 回落 'pop' 且不空页面",
          bad["sort"] == "pop" and bad["n"] == total, str(bad))

    # ===== E. 搜索的相关度是第一键 =====
    page.goto(URL + "#tab=ramp")
    settle(page)
    search(page, "cool")
    settle(page)
    hits = page.evaluate(NAMES)
    check("搜 cool：完全同名的 cool 排在只「包含」的 coolwarm 之前",
          hits and hits[0] == "cool", str(hits[:4]))

    check("全程无 JS 报错", not errors, str(errors[:3]))

# ===== 四、筛选轴契约与三页对齐 =====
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


def _sec_facet_axes(browser):
    """面板上看得见的字必须搜得到；三页同类机制必须一致。"""
    page = browser.new_page(viewport={"width": 1600, "height": 1000})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto(URL)
    settle(page)

    # ===== A. 每一根分面轴上的可见文字都得能搜到 =====
    for tab, sel, axname in AXES:
        page.evaluate("(t) => setContent(t)", tab)
        settle(page)
        search(page, "")
        settle(page)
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
            search(page, vis)
            settle(page)
            n = visible_hits(page)
            if n <= 0:      # 0 = 搜不到；-1 = 结果区整个不在（更糟）
                bad.append(vis + "（可见结果条数 " + str(n) + "）")
        search(page, "")
        settle(page)
        check(f"{tab} 页「{axname}」轴上的每个选项名都能搜到", not bad, "、".join(bad))
        # 哨兵单独报一条：结果区整个不可见时，「bad」里每项都带 -1，
        # 但根因值得单列（否则一批断言一起红，看不出病根）。
        check(f"{tab} 页有可见的结果区（搜索域核对的前提）",
              visible_hits(page) >= 0, str(visible_hits(page)))

    # ===== B. 色系族名（单列一条断言） =====
    page.evaluate("() => setContent('color')")
    settle(page)
    hue_hits = {}
    for fam in ("橙棕", "粉紫", "青"):
        search(page, fam)
        settle(page)
        hue_hits[fam] = visible_hits(page)
    search(page, "")
    settle(page)
    check("单色页搜「橙棕」能命中那一族（面板上写着 186 条）",
          hue_hits["橙棕"] > 0, str(hue_hits))
    check("单色页搜「粉紫」能命中那一族", hue_hits["粉紫"] > 0, str(hue_hits))
    check("单色页搜「青」能命中那一族", hue_hits["青"] > 0, str(hue_hits))

    # ===== B2. 拼音可搜：CSS 与 xkcd 的中文名也要能按拼音搜到 =====
    # 注意：站内写着「拼音可搜」，所以三套库都要能按拼音搜到。
    py_hits = {}
    for py in ("ailisilan", "gudongbai", "feihong", "yuebai"):
        search(page, py)
        settle(page)
        py_hits[py] = visible_hits(page)
    search(page, "")
    settle(page)
    # 爱丽丝蓝（CSS）/ 古董白（CSS）/ 绯红（xkcd）/ 月白（传统色）
    check("搜「ailisilan」命中 CSS 的「爱丽丝蓝」（拼音可搜要三套库都成立）",
          py_hits["ailisilan"] > 0, str(py_hits))
    check("搜「gudongbai」命中 CSS 的「古董白」", py_hits["gudongbai"] > 0, str(py_hits))
    check("搜「feihong」命中 xkcd 的「绯红」", py_hits["feihong"] > 0, str(py_hits))
    check("搜「yuebai」命中传统色的「月白」（守住别退）",
          py_hits["yuebai"] > 0, str(py_hits))

    # ===== C. 三页的排序档名逐字一致 =====
    search(page, "")
    names = {}
    for tab, sel in SORTS:
        page.evaluate("(t) => setContent(t)", tab)
        settle(page)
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
        settle(page)
        search(page, "zzz查无此词zzz")
        settle(page)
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
    search(page, "")
    settle(page)

    # ===== D2. 同一条规则，但「全部」不是选中项的情形 =====
    # 注意：dimIfZero 的判据是 `!on && v !== 'all' && n === 0`，只有「选了别的项」
    # 且这一维 0 命中时，`v !== 'all'` 这道守卫才被问到，这里逐轴走一遍。
    for tab, sel, axname in AXES:
        page.evaluate("(t) => setContent(t)", tab)
        settle(page)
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
        settle(page)
        # 再搜一个查无此词的词：这一维的所有命中数归零，「全部」的计数也归零
        search(page, "zzz查无此词zzz")
        settle(page)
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
        settle(page)
        search(page, "")
        settle(page)

    # ===== E. 色板页的搜索相关度排序 =====
    page.evaluate("() => setContent('pal')")
    settle(page)
    search(page, "Okabe-Ito")
    settle(page)
    first_is_exact = page.evaluate(
        """() => { const n = document.querySelector('#curGrid .pal .nm');
                  return n ? n.textContent.trim().toLowerCase().startsWith('okabe-ito') : false; }""")
    check("色板页：搜到的完全同名色板排在只「包含」的前面", bool(first_is_exact))
    search(page, "")
    settle(page)

    # ===== F. 色板卡的无障碍名含看得见的角标 =====
    page.evaluate("() => setContent('pal')")
    settle(page)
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
    settle(page)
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
    settle(page)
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
    settle(page)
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
    settle(page)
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
        settle(page)
        landed = page.evaluate(
            "() => { const r = document.getElementById('results'); return !!r && r.contains(document.activeElement); }")
        check("跳过链接的落点是结果区", bool(landed))

    # ===== I2. 跳过链接不能碰 hash：整站状态都存在 hash 的参数里 =====
    # 注意：href="#results" 触发 hashchange → readHash() 回落默认值，搜索词 / 筛选 /
    # 当前内容类型被静默清空；上一条只验「焦点落在结果区」，验不出状态被清。
    page.goto(URL)
    settle(page)
    page.evaluate("() => setContent('ramp')")
    settle(page)
    search(page, "viridis")
    settle(page)
    before = page.evaluate(
        """() => ({hash: location.hash, type: contentType, q: curState.q,
                       style: curState.style})""")
    # 用真实点击（不是 .click() 的程序化调用）——程序化 click 同样触发默认行为，
    # 但真实点击才走得完「聚焦 → 回车 → 浏览器导航」这条用户路径。
    page.focus("a.skip")
    page.keyboard.press("Enter")
    settle(page)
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
    goto_hash(page, '#results')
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
    settle(page)
    scn_hits = {}
    for kw in ("箱线", "森林图", "雷达", "网络图"):
        search(page, kw)
        settle(page)
        scn_hits[kw] = visible_hits(page)
    search(page, "")
    settle(page)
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

# ===== 五、URL 状态往返 =====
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


def _sec_urlstate(browser):
    """分享链接必须还原同一屏。"""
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
        settle(page)
        page.evaluate(setup)
        settle(page)
        page.evaluate("() => writeHash()")
        settle(page)
        h = page.evaluate("location.hash")
        before = page.evaluate(STATE)
        page.goto(URL + h)
        settle(page)
        after = page.evaluate(STATE)
        diff = {k: (before.get(k), after.get(k)) for k in before if before.get(k) != after.get(k)}
        check(f"{label}：全条件经 URL 往返后一致", not diff, str(diff))
        check(f"{label}：往返后结果区容器正确",
              after["visible"] == [before["visible"][0]], str(after["visible"]))

    # ===== 2. 收藏视图（跨粒度开关）=====
    page.goto(URL)
    settle(page)
    page.click("#favOnlyBtn")
    wait_hash(page)
    h = page.evaluate("location.hash")
    check("收藏视图写入 fav=1", "fav=1" in h, h)
    page.goto(URL + h)
    settle(page)
    st = page.evaluate(STATE)
    check("收藏视图经 URL 往返后仍开着", st["favOnly"] and st["visible"] == ["tab-fav"], str(st))

    # 收藏类型（色板 / 单色）也要进 URL
    page.evaluate("""() => document.querySelector('#fvKind button[data-v="color"]').click()""")
    wait_hash(page)
    h2 = page.evaluate("location.hash")
    check("收藏类型写入 fk=", "fk=" in h2, h2)
    page.goto(URL + h2)
    settle(page)
    st = page.evaluate(STATE)
    check("收藏类型经 URL 往返后保留", st["favKind"] == "color", str(st))

    # ===== 3. 三种预览形态 =====
    for label, h_in, want in [
        ("色板", "#pal=经典科研四色", "palette"),
        ("单色明度阶", "#c=1F77B4", "ramp"),
        ("色阶", "#cm=viridis", "cmap"),
    ]:
        page.goto(URL + h_in)
        settle(page)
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
        settle(p2)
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
        settle(p2)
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
    settle(page)
    goto_hash(page, '#sort=bogus&cnt=999&sty=zzz')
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
    settle(page)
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
        settle(p3)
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
        settle(p4)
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
    settle(p9)
    hist0 = p9.evaluate("() => history.length")
    p9.go_back()
    settle(p9)
    # 判据：**后退之后应当已经离开本站**（地址不再是本站的 URL）。
    # 注意：判据别写成「URL 以空串结尾」那种恒真式——endswith("") 对任何字符串都成立。
    check("初始化不留多余的历史条目（后退直接离开本站）",
          not p9.url.startswith(URL),
          f"hist={hist0} back→{p9.url[:70]}")
    p9.close()

    p10 = browser.new_page(viewport={"width": 1440, "height": 900})
    p10.goto(URL + "#tab=color&q=viridis")
    # 站内把「连续 800ms 内的改动」合并成一条历史条目（writeHash 的
    # HISTORY_COALESCE_MS），而启动时那次写回也记了一次时间戳——所以
    # 动手改状态之前得先让那个窗口过去，否则第一次改动会被当成"接着上次"。
    p10.wait_for_timeout(900)
    base = p10.evaluate("() => history.length")
    p10.click("#typeBtns .fbtn[data-v='pal']")
    settle(p10)
    after_switch = p10.evaluate("() => history.length")
    check("切内容类型留一条历史条目", after_switch == base + 1,
          f"{base} → {after_switch}")
    p10.go_back()
    p10.wait_for_load_state()
    settle(p10)
    st10 = p10.evaluate(
        """() => ({
            vis: ['tab-pal','tab-ramp','tab-color','tab-fav'].filter(x => {
                const e = document.getElementById(x); return e && !e.hidden; }),
            q: (document.getElementById('curSearch')||{}).value || ''
        })""")
    check("后退能回到上一屏（内容类型与搜索词一并还原）",
          st10["vis"] == ["tab-color"] and st10["q"] == "viridis", str(st10))
    p10.go_forward()
    p10.wait_for_load_state()
    settle(p10)
    st10b = p10.evaluate(
        """() => ['tab-pal','tab-ramp','tab-color','tab-fav'].filter(x => {
            const e = document.getElementById(x); return e && !e.hidden; })""")
    check("前进能回到后一屏", st10b == ["tab-pal"], str(st10b))

    # 合并窗口（800ms）要单独验：得让每次改动**都真的触发一次写回**，
    # 又落在同一个窗口内——所以点与点之间等 500ms：短于 400ms 的防抖会被
    # 合并成一次写回（那验的是防抖，不是合并窗口），长于 800ms 就该各留一条。
    base2 = p10.evaluate("() => history.length")
    # 合并窗口是「距上一次写回 800ms 内的改动算同一轮」——上一次写回发生在
    # 切内容类型 / 前进那会儿，得先让这个窗口过去，第一改才会真的留一条。
    p10.wait_for_timeout(900)
    for v in ("soft", "vivid", "light"):
        p10.click("#curTone .fbtn[data-v='" + v + "']")
        # 点与点之间等 500ms：短于 400ms 的防抖会被合并成一次写回
        # （那验的是防抖，不是合并窗口），长于 800ms 就该各留一条。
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


def run(browser):
    """跑完本册的全部小节（浏览器由调用方开，共用同一个）。"""
    _sec_filter(browser)
    _sec_hue_facet(browser)
    _sec_ramp_sort(browser)
    _sec_facet_axes(browser)
    _sec_urlstate(browser)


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
