#!/usr/bin/env python3
"""查重脚本的自测：证明 check_dupes.py 的每条判据**真的会报**。

为什么要有这个脚本：
一个检查脚本如果恒真（假绿），它守的东西等于没人守——CI 里一路绿灯，
问题却一直在库里躺着。本脚本把 data.js 复制一份，**逐条破坏**每一条判据，
再拿 check_dupes.py 去跑：报出来了才算这条判据有效。

破坏的六条：
  1. 同色集重复（两条色板同值）
  2. 色板重名（策展区与标准色板库同名）
  3. 套内重复色（一套色板里同一个色出现两次）
  4. PAL_RENAME 指向不存在的色板（老收藏折算过去会「查无此板」）
  5. 单色中文名指向两个色值（xkcd 体系内）
  6. 单色一个色值挂两个名字（非 CSS 官方别名）
  7. **页面可见**重名（影视主题色板的显示名只在 JS 侧有映射——
     查 data.js 的内部 key 就查了一套用户看不见的名字，可见重名会整个漏掉）
  8. 跨体系同名同色（单色页上两枚逐字相同的 chip）
  9. 页面可见名映射缺条目时必须报出来（不能静默回落成内部 key）
  10. 色阶改名兼容表（RAMP_RENAME）指向不存在的色阶
  11. 改名兼容表整个缺失时要报出来（不能静默跳过这条判据）
  12. **生成侧**改了名、前端折算表没登记（色板）
  13. **生成侧**改了名、前端折算表没登记（色阶）
  14. 改名兼容表的旧名不该还是库里现役的名字

自测只碰临时目录里的副本，**不动仓库里的 data.js**。

运行：python3 tools/check_dupes_selftest.py（有一条判据不会报则退出码 1）
"""
import copy
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import data_format  # noqa: E402
from data_format import load  # noqa: E402

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

TOOL = ROOT / "tools" / "check_dupes.py"
DATA = ROOT / "data.js"


def run(data, label, rename_src=None, expect=None, js_src=None, palettes_src=None):
    """把破坏过的数据放进临时目录，跑一遍 check_dupes.py，看它报不报。

    expect：这条判据**必须报出的那一句**（判据自己的措辞）。
    少了它，这条自测只判「报出了**某样东西**」——别的判据碰巧报了也算过，
    于是「这条判据其实已经失效」这件事根本看不出来（自测自己成了假绿）。
    逐条破坏各自只触发各自的判据，所以这句措辞是稳定的。

    js_src：替换页面可见名映射所在的 JS 文件（默认用仓库里那份）。
    用来验「映射解析不到时必须报出来」——静默回落成 data.js 的 key
    就等于查了一套用户看不见的名字，可见重名会整个漏掉。

    palettes_src：替换生成侧改名表所在的文件（默认用仓库里那份）。
    用来验「生成侧改了名、前端没登记折算」——只改生成侧时，
    data.js 换成了新名而老收藏折算不过去，那条收藏会悄悄消失。"""
    tmp = Path(tempfile.mkdtemp(prefix="gj_dupes_"))
    data_file = tmp / "data.js"
    data_format.write(data_file, data)
    cmd = [sys.executable, str(TOOL), "--data", str(data_file)]
    if rename_src is not None:
        rp = tmp / "02-store.js"
        rp.write_text(rename_src, encoding="utf-8")
        cmd += ["--rename", str(rp)]
    if js_src is not None:
        jp = tmp / "06-palettes.js"
        jp.write_text(js_src, encoding="utf-8")
        cmd += ["--js", str(jp)]
    if palettes_src is not None:
        pp = tmp / "build_palettes.py"
        pp.write_text(palettes_src, encoding="utf-8")
        cmd += ["--palettes", str(pp)]
    proc = subprocess.run(cmd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    out = (proc.stdout or "") + (proc.stderr or "")
    ok = "✗" in out and proc.returncode != 0
    if ok and expect:
        ok = expect in out
        if not ok:
            print("  ✗ 假绿  " + label + "（报了别的问题，不是这一条判据）")
            return False
    first = ""
    for line in out.splitlines():
        if line.strip().startswith("✗"):
            first = line.strip()
            break
    print(("  ✓ 会报  " if ok else "  ✗ 假绿  ") + label)
    if first:
        print("        " + first[:120])
    elif not ok:
        print("        （没有报出问题——这条判据形同虚设）")
    return ok


def main():
    base, _ = load(DATA.read_text(encoding="utf-8"))
    results = []

    # ① 同色集重复
    d = copy.deepcopy(base)
    grp = d["pals"]["Matplotlib / D3 / 色盲安全"]
    grp["自测·同色集"] = {"c": list(grp["tab10 · Tableau 10"]["c"]), "d": "自测"}
    results.append(run(d, "同色集重复", expect="同色集重复"))

    # ② 色板重名（策展区 vs 标准色板库——两处共用一个名字索引）
    d = copy.deepcopy(base)
    d["curated"].append({"name": "Okabe-Ito（色盲友好·推荐）", "style": "academic",
                          "demo": "line", "desc": "自测",
                          "colors": ["#E69F00", "#56B4E9", "#009E73", "#F0E442"]})
    results.append(run(d, "色板重名", expect="多色组合重名"))

    # ③ 套内重复色
    d = copy.deepcopy(base)
    it = d["pals"]["Matplotlib / D3 / 色盲安全"]["tab10 · Tableau 10"]
    it["c"] = list(it["c"]) + [it["c"][0]]
    results.append(run(d, "套内重复色", expect="套内重复色"))

    # ④ PAL_RENAME 指向不存在的色板
    results.append(run(base, "改名兼容表指向不存在的色板",
                       rename_src="const PAL_RENAME = Object.create(null);\n"
                                 "PAL_RENAME['旧名'] = '不存在的色板';\n"
                                 "const RAMP_RENAME = Object.create(null);\n"
                                 "RAMP_RENAME['旧色阶'] = 'cmocean · Gray';\n",
                       expect="改名兼容表指向不存在的色板"))

    # ⑤ 单色中文名指向两个色值（xkcd 体系内）
    d = copy.deepcopy(base)
    done = False
    for items in d["xkcd"].values():
        for it in items:
            if it.get("zh") == "极浅青白":
                it["zh"] = "极浅蓝"
                done = True
                break
        if done:
            break
    results.append(run(d, "单色中文名指向两个色值", expect="一个中文名指向"))

    # ⑥ 单色一个色值挂两个名字（xkcd 不是 CSS，没有官方别名这回事）
    d = copy.deepcopy(base)
    first = d["xkcd"]["red"][0]
    d["xkcd"]["red"].append({"name": "自测·重复色值", "hex": first["hex"], "zh": "自测别名"})
    results.append(run(d, "单色一个色值挂两个名字", expect="一个色值挂"))

    # ⑦ **页面可见**重名（影视主题色板的显示名只在 JS 侧有映射）。
    # 色值刻意取成不同——否则触发的是「同色集重复」，验不到「可见重名」这条判据。
    # 脚本查的是 data.js 的内部 key locuszoom，页面显示的是 LocusZoom。
    d = copy.deepcopy(base)
    d["curated"].append({"name": "LocusZoom", "style": "modern", "demo": "bar",
                          "desc": "自测", "colors": ["#123456", "#654321"]})
    results.append(run(d, "页面可见重名（fun 系列显示名）", expect="多色组合重名"))

    # ⑧ 跨体系同名同色：两枚逐字相同的 chip
    d = copy.deepcopy(base)
    for items in d["xkcd"].values():
        for it in items:
            if it["name"] == "cyan":
                it["zh"] = "青色"        # 与 CSS 的 aqua/cyan 同名同色
    results.append(run(d, "跨体系同名同色（两枚一样的 chip）", expect="跨体系同名同色"))

    # ⑨ 页面可见名映射缺条目时必须报出来（不能静默回落成 data.js 的 key）
    results.append(run(base, "可见名映射缺失时报出来",
                       js_src="const FUN_NAME = {};\n",
                       expect="可见重名判据没在看它们"))

    # ⑩ 色阶改名兼容表指向不存在的色阶（老收藏折算过去会「查无此条阶」）
    results.append(run(base, "色阶改名兼容表指向不存在的色阶",
                       rename_src="const PAL_RENAME = Object.create(null);\n"
                                 "PAL_RENAME['旧名'] = '经典科研四色';\n"
                                 "const RAMP_RENAME = Object.create(null);\n"
                                 "RAMP_RENAME['旧色阶'] = '不存在的色阶';\n",
                       expect="色阶改名兼容表指向不存在的色阶"))

    # ⑪ 改名兼容表整个缺失时要报出来（不能静默跳过这条判据）
    results.append(run(base, "改名兼容表缺失时报出来",
                       rename_src="// 这里什么表都没有\n",
                       expect="这条判据没在看它"))

    # ⑫ 生成侧改了名、前端没登记折算（色板）——
    # 改名在本项目里是**两张表**：生成侧决定 data.js 里叫什么，前端 PAL_RENAME
    # 决定读到旧名时折算成什么。只改生成侧 → 老收藏的旧名折算不到新名，「查无此板」。
    py_src = (ROOT / "tools" / "build_palettes.py").read_text(encoding="utf-8")
    py_broken = py_src.replace(
        'DUAL_CREDIT_OLD_NAMES = {\n',
        'DUAL_CREDIT_OLD_NAMES = {\n    "自测·只登记在生成侧的旧名": "tab10 · Tableau 10",\n', 1)
    results.append(run(base, "生成侧改了名、前端没登记折算（色板）",
                       palettes_src=py_broken,
                       expect="前端没登记折算"))

    # ⑬ 生成侧改了名、前端没登记折算（色阶）——同一套道理，对象是色阶
    py_broken2 = py_src.replace(
        'CMO_RENAME = {"Gray": "cmocean · Gray"}',
        'CMO_RENAME = {"Gray": "cmocean · Gray", "自测·只登记在生成侧的旧色阶": "cmocean · Gray"}', 1)
    results.append(run(base, "生成侧改了名、前端没登记折算（色阶）",
                       palettes_src=py_broken2,
                       expect="前端没登记折算"))

    # ⑭ PAL_RENAME 的旧名不该还是库里现役的色板名——否则 canonPal 会把它劫持到
    # 别处：那张色板在自己的名字下再也够不着。
    js_src_real = (ROOT / "assets" / "js" / "02-store.js").read_text(encoding="utf-8")
    js_broken = js_src_real.replace(
        "PAL_RENAME['物理 Fermi 面常用'] = '高区分度四色';",
        "PAL_RENAME['物理 Fermi 面常用'] = '高区分度四色';\n"
        "PAL_RENAME['经典科研四色'] = '高区分度四色';", 1)
    results.append(run(base, "改名兼容表的旧名仍在库里",
                       rename_src=js_broken,
                       expect="改名后旧名不该还在库里"))

    print()
    if all(results):
        print("✓ %d 条判据逐条破坏都能报出来——查重脚本不是假绿" % len(results))
        return 0
    print("✗ 有判据破坏后仍不报——它守不住东西，等于没有")
    return 1


if __name__ == "__main__":
    sys.exit(main())
