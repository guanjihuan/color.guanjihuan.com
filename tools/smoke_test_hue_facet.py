#!/usr/bin/env python3
"""色系族名讳校正 / 鲜艳度分面 / 白底可读 / 色相环排序专项冒烟测试。

与 smoke_test_filter.py 并行：那边管筛选面板整体，这里管下面几件事。
A. 色系判据两层（感知层 + 名讳层）：CSS 官方名 purple / violet 归「紫」、brown 归「橙棕」；
   传统色按名字断言族；近中性色不因名字被拽进彩色族（乌梅紫仍是灰）。
B. 鲜艳度分面（淡 / 适中 / 艳）三档互斥且覆盖全库，计数与实际命中一致。
C. 「白底可读」筛出对纯白底对比度 ≥ 4.5 的色。
D. 色相环排序以 CSS red 为起点转一圈，中性色排在最后。
E. URL 状态：cchroma / cread / csort=hue 的写入、还原与非法值回落。
F. 条件条：两枚条件的 chip 可单独撤销，「清空全部」能一次清掉。

运行：python3 tools/smoke_test_hue_facet.py（需 playwright + chromium）
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
URL = (ROOT / "index.html").as_uri()

# Windows 控制台默认 GBK，✓/✗ 与中文输出会崩
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

# 断言助手与失败清单共用一份（tools/assert_util.py）：九个冒烟脚本各抄一份
# check()，十份逐字相同的抄件迟早漂（改了一处的输出格式、另外八处没跟上，
# 于是同一个仓库里九份测试报告长得不一样）。
sys.path.insert(0, str(Path(__file__).resolve().parent))
from assert_util import FAILS as fails, check  # noqa: E402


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


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1000})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto(URL + "#tab=color")
        page.wait_for_timeout(900)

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
        page.wait_for_timeout(500)
        labels = page.evaluate("() => Array.from(document.querySelectorAll('#colGroups .chip')).map(c => c.dataset.label)")
        check("筛「紫」能看到茄皮紫", "茄皮紫" in labels)
        check("筛「紫」能看到牵牛紫", "牵牛紫" in labels)
        check("筛「紫」看不到玫瑰灰（那是灰族）", "玫瑰灰" not in labels)
        page.eval_on_selector('#colHue .fbtn[data-v="all"]', "e => e.click()")
        page.wait_for_timeout(400)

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
            page.wait_for_timeout(400)
            n = page.locator("#colGroups .chip").count()
            check(f"点「{v}」后命中数 = 徽标数", n == want, f"{n} vs {want}")
        page.eval_on_selector('#colChroma .fbtn[data-v="all"]', "e => e.click()")
        page.wait_for_timeout(400)

        # 与其它维度叠加：来源 = 传统色 + 鲜艳度 = 艳
        page.eval_on_selector('#colSrc .fbtn[data-v="trad"]', "e => e.click()")
        page.eval_on_selector('#colChroma .fbtn[data-v="vivid"]', "e => e.click()")
        page.wait_for_timeout(500)
        n_both = page.locator("#colGroups .chip").count()
        # 注意：期望值独立重算，不能用 items 里的 it.cb（那是按 chromaBucketOf 落的，
        # 口径改错时两边同步偏，断言恒成立）。这里直接从色值算 C* 再比阈值。
        n_src = page.evaluate("""() => CFG_COLOR.items.filter(it =>
          it.src === 'trad' && hexToOklch(it.hex)[1] >= CHROMA_T.vivid).length""")
        check("鲜艳度与来源可叠加", n_both == n_src, f"{n_both} vs {n_src}")
        page.eval_on_selector("#fpClear", "e => e.click()")
        page.wait_for_timeout(500)

        # ===== C. 白底可读 =====
        page.eval_on_selector("#colReadableBtn", "e => e.click()")
        page.wait_for_timeout(500)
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
        check("URL 带 cread=1", "cread=1" in page.url, page.url)
        url = page.url
        page.goto(url)
        page.wait_for_timeout(900)
        check("刷新后白底可读仍开着", page.get_attribute("#colReadableBtn", "aria-pressed") == "true")
        check("刷新后命中数不变", page.locator("#colGroups .chip").count() == len(cw))

        # 非法值回落
        page.goto(URL + "#tab=color&cchroma=nope&cread=x")
        page.wait_for_timeout(800)
        check("非法 cchroma 回落为全部", page.locator("#colGroups .chip").count() == 1623)
        check("非法 cread 回落为关", page.get_attribute("#colReadableBtn", "aria-pressed") == "false")

        # ===== F. 条件条 =====
        page.eval_on_selector('#colChroma .fbtn[data-v="vivid"]', "e => e.click()")
        page.wait_for_timeout(400)
        page.eval_on_selector("#colReadableBtn", "e => e.click()")
        page.wait_for_timeout(400)
        chips = page.evaluate("() => Array.from(document.querySelectorAll('#curActive .ac b')).map(b => b.textContent)")
        check("条件条有鲜艳度 chip", any("鲜艳度" in c for c in chips), str(chips))
        check("条件条有白底可读 chip", any("白底可读" in c for c in chips), str(chips))
        # 单独撤销「白底可读」
        page.evaluate("""() => {
          const acs = Array.from(document.querySelectorAll('#curActive .ac'));
          const hit = acs.find(a => a.textContent.includes('白底可读'));
          hit.querySelector('button').click();
        }""")
        page.wait_for_timeout(500)
        check("撤销白底可读后只剩鲜艳度条件",
              page.get_attribute("#colReadableBtn", "aria-pressed") == "false")
        check("撤销后条件条少一枚",
              len(page.evaluate("() => Array.from(document.querySelectorAll('#curActive .ac'))")) == 1)
        page.eval_on_selector("#fpClear", "e => e.click()")
        page.wait_for_timeout(500)
        check("清空全部恢复全量", page.locator("#colGroups .chip").count() == 1623)

        # ===== D. 色相环排序 =====
        opts = page.evaluate("() => Array.from(document.querySelectorAll('#colSort option')).map(o => o.value)")
        check("排序下拉有「色相环」", "hue" in opts, str(opts))
        page.select_option("#colSort", "hue")
        page.wait_for_timeout(600)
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
        check("URL 带 csort=hue", "csort=hue" in page.url, page.url)

        # ===== 控制台 =====
        check("全程无 JS 报错", not errors, str(errors[:3]))
        browser.close()

    print()
    if fails:
        print(f"✗ {len(fails)} 项失败：")
        for f in fails:
            print("  ·", f)
        sys.exit(1)
    print("全部通过：名讳校正层 / 鲜艳度分面 / 白底可读 / 色相环排序 / URL 状态 / 条件条")


if __name__ == "__main__":
    main()
