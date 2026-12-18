#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""守门脚本的「假绿」体检：逐条破坏每一条判据，看对应的脚本报不报。

为什么要有这个脚本：
一个检查脚本如果恒真（假绿），它守的东西等于没人守——CI 里一路绿灯，
问题却一直在库里躺着。仓库里已有两个这样的自测
（`tools/check_dupes_selftest.py` 证查重脚本、`tools/check_wiring_selftest.py`
证 CI 接线），**其余二十来个守门脚本没人证明过它们失效后会变红**：
check_tokens / check_taxonomy / check_vision / check_hue_families /
build_pinyin / build_data / build_icons / css_comment_scan / check_consistency …

本脚本在**临时目录的副本**里逐条破坏，每破坏一条就跑对应的守门脚本：
报不出来就算这条判据无效，退出码 1。

自测只碰临时目录里的副本，**不动仓库里的任何文件**。

运行：python3 tools/check_guards_selftest.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

# 沙盒要拷的东西：**完整的一套**。少拷一个文件会让守门脚本先报「缺少文件：xxx」
# 而退出——那样这条用例就是「因错误的原因而绿」（报出来的 ✗ 与要验的判据无关）。
COPY_COMMON = ("tools", "assets", "icons", "index.html", "data.js", "sw.js",
               "manifest.webmanifest", "favicon.ico", "README.md", "CONTRIBUTING.md",
               "DESIGN.md", "docs", ".github", ".gitattributes", ".gitignore", "LICENSE")


def _sandbox():
    tmp = Path(tempfile.mkdtemp(prefix="gj_guard_"))
    for item in COPY_COMMON:
        src = ROOT / item
        if not src.exists():
            continue
        dst = tmp / item
        if src.is_dir():
            shutil.copytree(src, dst)
        else:
            shutil.copy2(src, dst)
    # check_consistency.py 会用 `git ls-files` 核对「CI 引用的脚本都已进版本库」。
    # 沙盒不是 git 仓库时这一步会失败——于是**任何**破坏都会让它退出非 0，
    # 用例就成了「因缺少 .git 而绿」。这里现建一个索引，让那一步与在真仓库里等价。
    if shutil.which("git"):
        subprocess.run(["git", "init", "-q"], cwd=str(tmp), capture_output=True)
        subprocess.run(["git", "add", "-A"], cwd=str(tmp), capture_output=True)
    return tmp


# 同一把尺子的「未破坏基线」只需跑一次：key = (工具, 参数)
_BASELINE_OK = {}


def _baseline_ok(tool, args):
    """未破坏的副本必须**先全绿**，否则尺子本身坏了，后面的破坏测试没有意义。

    这一条是被自己的第一版坑出来的：check_consistency.py 在缺 ci.yml / .git 的
    沙盒里**本来就退出 1**，于是「版本号漂移」「文档条数不一致」两条用例
    都显示「✓ 会报」，实际上报的是「缺少 CI 工作流」，跟要验的判据毫无关系。
    有了基线，这种「因错误原因而绿」会直接现形。
    """
    key = (tool, tuple(args))
    if key in _BASELINE_OK:
        return _BASELINE_OK[key]
    tmp = _sandbox()
    try:
        rc, out = _run(tool, args, tmp)
        if rc == 0:
            _BASELINE_OK[key] = True
            return True
        print("  ✗ 尺子坏了  %s %s：**未破坏**的基线就不通过（退出码 %d）"
              % (tool, " ".join(args), rc))
        for line in out.splitlines():
            if line.strip().startswith("✗"):
                print("        " + line.strip()[:110])
        _BASELINE_OK[key] = False
        return False
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _run(tool, args, cwd):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    try:
        r = subprocess.run([sys.executable, str(cwd / "tools" / tool)] + list(args),
                           cwd=str(cwd), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env=env, timeout=900)
    except subprocess.TimeoutExpired:
        return 0, "（超时）"
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def case(label, tool, args, mutate, expect=""):
    """破坏一次 → 跑一次守门脚本 → 它必须报出来（退出码非 0），
    且输出里必须出现 expect 这个**该判据特有的**措辞。

    只看退出码非 0 不够：沙盒里缺文件 / git 不可用 / 依赖缺失都会让脚本变红，
    那样这条用例验的就不是目标判据。expect 把「报对了」也钉住。"""
    if not _baseline_ok(tool, args):
        return False
    tmp = _sandbox()
    try:
        note = mutate(tmp)
        if note is False:
            # 破坏点找不到 = 这条用例**没验成**（源码改了、破坏点失效）。
            # 这不是「跳过」，这是坏掉的用例——算失败，
            # 否则源码一改，这个自测就悄悄少验一条判据。
            print("  ✗ 无效  %s：破坏点在源码里找不到了（这条用例没验成）" % label)
            return False
        rc, out = _run(tool, args, tmp)
        if rc != 0:
            first = ""
            for line in out.splitlines():
                if line.strip().startswith(("✗", "[X]")):
                    first = line.strip()
                    break
            # expect 要落在**第一条**报出来的问题上：只看「输出里出现过」的话，
            # 另一条判据顺带报出来的同类措辞也能满足它——这条用例就验错了对象。
            if expect and expect not in (first or ""):
                print("  ✗ 报错了但不是这条判据  " + label)
                print("        期望第一条问题里出现「%s」，实际第一条问题是：" % expect)
                print("        " + (first or "（没找到 ✗ 行）")[:130])
                return False
            print("  ✓ 会报  " + label)
            if first:
                print("        " + first[:110])
            return True
        print("  ✗ 假绿  " + label + "：破坏之后脚本还是绿的（退出码 0）")
        for line in out.splitlines()[-4:]:
            print("        " + line.strip()[:110])
        return False
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _edit(path, old, new):
    """替换一段文字；找不到返回 False（= 这条破坏做不成 = 判据没验成）。"""
    s = path.read_text(encoding="utf-8")
    if old not in s:
        return False
    path.write_text(s.replace(old, new, 1), encoding="utf-8")
    return True


def main():
    results = []

    # ---- check_tokens.py：组件层写裸色值 / token 引用未定义 ----
    def m_tokens_literal(tmp):
        p = tmp / "assets" / "css" / "components.css"
        p.write_text(p.read_text(encoding="utf-8")
                     + "\n.badge.src { color: #ABCDEF; }\n", encoding="utf-8")
    results.append(case("组件层写裸色值 → check_tokens", "check_tokens.py", [],
                        m_tokens_literal, expect="#ABCDEF"))

    def m_tokens_undef(tmp):
        p = tmp / "assets" / "css" / "components.css"
        # 把一处 var(--faint) 改成 var(--faint-typo)（该 token 未定义）
        return _edit(p, "var(--faint)", "var(--faint-typo)")
    results.append(case("引用未定义的 token → check_tokens", "check_tokens.py", [],
                        m_tokens_undef, expect="--faint-typo"))

    # ---- check_taxonomy.py：传统色的拼音与 pypinyin 不一致 ----
    def m_taxo_pinyin(tmp):
        import re
        p = tmp / "data.js"
        s = p.read_text(encoding="utf-8")
        mm = re.search(r'"pinyin":\s*"([a-z]+)"', s)
        if not mm:
            return False
        bad = "zzz" + mm.group(1)
        p.write_text(s[:mm.start()] + '"pinyin": "%s"' % bad + s[mm.end():], encoding="utf-8")
        return True
    results.append(case("传统色拼音与 pypinyin 不一致 → check_taxonomy", "check_taxonomy.py", [],
                        m_taxo_pinyin, expect="拼音不一致"))

    # ---- check_taxonomy.py：文档里色系边界那组数字与实测不符 ----
    def m_taxo_sweep_doc(tmp):
        p = tmp / "DESIGN.md"
        return _edit(p, "当前取值吻合 723 条", "当前取值吻合 700 条")
    results.append(case("文档里的色系边界扫描数字写错 → check_taxonomy", "check_taxonomy.py", [],
                        m_taxo_sweep_doc, expect="与实测不符"))

    # ---- check_taxonomy.py：文档里单色明度分档那组数字与实测不符 ----
    def m_taxo_light_doc(tmp):
        p = tmp / "DESIGN.md"
        return _edit(p, "浅 541 / 中 828 / 深 254", "浅 540 / 中 828 / 深 254")
    results.append(case("文档里的单色明度分档写错 → check_taxonomy", "check_taxonomy.py", [],
                        m_taxo_light_doc, expect="单色明度分档与实测不符"))

    # ---- check_taxonomy.py：文档里那组数字**整个找不到** → 也要报 ----
    # 「取不到就算问题」这条分支不许静默放过：写法一改，核对就等于没在看它。
    def m_taxo_light_doc_gone(tmp):
        p = tmp / "DESIGN.md"
        return _edit(p, "浅 541 / 中 828 / 深 254 = 1623", "（分档数字见 data.js）")
    results.append(case("文档里找不到单色明度分档那组数字 → check_taxonomy", "check_taxonomy.py", [],
                        m_taxo_light_doc_gone, expect="找不到单色明度分档那组数字"))

    # ---- check_taxonomy.py：文档里定性色板张数 / 场景方案条数与实测不符 ----
    def m_taxo_qual_doc(tmp):
        p = tmp / "DESIGN.md"
        return _edit(p, "定性色板（分类用，265 张）", "定性色板（分类用，266 张）")
    results.append(case("文档里的定性色板张数写错 → check_taxonomy", "check_taxonomy.py", [],
                        m_taxo_qual_doc, expect="定性色板张数与实测不符"))

    def m_taxo_scene_doc(tmp):
        p = tmp / "docs" / "features.md"
        return _edit(p, "18 条场景方案", "19 条场景方案")
    results.append(case("文档里的场景方案条数写错 → check_taxonomy", "check_taxonomy.py", [],
                        m_taxo_scene_doc, expect="场景方案条数与实测不符"))

    # ---- check_taxonomy.py：取不到 SEQ_PALETTES 名单 / 找不到场景方案那句 → 也要报 ----
    def m_taxo_seq_gone(tmp):
        p = tmp / "assets" / "js" / "06-palettes.js"
        return _edit(p, "const SEQ_PALETTES = new Set([", "const SEQ_PALETTES_GONE = new Set([")
    results.append(case("取不到 SEQ_PALETTES 名单 → check_taxonomy", "check_taxonomy.py", [],
                        m_taxo_seq_gone, expect="取不到 06-palettes.js 的 SEQ_PALETTES 名单"))

    def m_taxo_scene_gone(tmp):
        p = tmp / "docs" / "features.md"
        return _edit(p, "18 条场景方案", "场景方案若干条")
    results.append(case("文档里找不到场景方案那组数字 → check_taxonomy", "check_taxonomy.py", [],
                        m_taxo_scene_gone, expect="找不到「N 条场景方案」"))

    # ---- check_tokens.py：DESIGN.md 里那两个数（判据项数 / 对比度对数）过期 → 要报 ----
    def m_tokens_doc_items(tmp):
        p = tmp / "DESIGN.md"
        return _edit(p, "42 项，判据覆盖三组", "43 项，判据覆盖三组")
    results.append(case("文档里的判据项数过期 → check_tokens", "check_tokens.py", [],
                        m_tokens_doc_items, expect="判据项数与本文件一致"))

    def m_tokens_doc_pairs(tmp):
        p = tmp / "DESIGN.md"
        return _edit(p, "双主题各 50 项", "双主题各 49 项")
    results.append(case("文档里的对比度对数过期 → check_tokens", "check_tokens.py", [],
                        m_tokens_doc_pairs, expect="对比度对数与 PAIRS 一致"))

    # ---- check_consistency.py：投稿规范条数 / COLOR_BASE 条数与实际不符 → 要报 ----
    def m_rules_count(tmp):
        p = tmp / "docs" / "rules.md"
        return _edit(p, "（10 条硬规则）", "（9 条硬规则）")
    results.append(case("文档里的投稿规范条数写错 → check_consistency", "check_consistency.py", [],
                        m_rules_count, expect="实有"))

    def m_color_base_doc(tmp):
        p = tmp / "DESIGN.md"
        return _edit(p, "`COLOR_BASE` 38 个", "`COLOR_BASE` 37 个")
    results.append(case("文档里的 COLOR_BASE 条数写错 → check_consistency", "check_consistency.py", [],
                        m_color_base_doc, expect="COLOR_BASE 37 个"))

    # ---- 离线清单：PRECACHE 里的一条被注释掉 → check_consistency 要报 ----
    # 这条判据先前是**假绿**的：清单是扫 sw.js 全文正则提取的，注释里的
    # 条目也算数——把真条目注释掉，它仍在扫描结果里，离线清单照旧「一致」。
    def m_precache_commented(tmp):
        p = tmp / "sw.js"
        return _edit(p, "  './assets/js/pwa.js',\n", "  // './assets/js/pwa.js',\n")
    results.append(case("PRECACHE 条目被注释掉 → check_consistency", "check_consistency.py", [],
                        m_precache_commented, expect="PRECACHE"))

    # ---- 端到端脚本的失败退出被删 → check_consistency 要报 ----
    # 断言助手只把失败收进清单，退出码由各脚本自己决定——少一句
    # sys.exit(1)，那一整份测试在 CI 上永远绿。
    def m_e2e_exit_removed(tmp):
        p = tmp / "tools" / "smoke_test.py"
        s = p.read_text(encoding="utf-8")
        old = "        sys.exit(1)\n"
        if old not in s:
            return False
        p.write_text(s.replace(old, "", 1), encoding="utf-8")
        return True
    results.append(case("端到端脚本少了失败退出 → check_consistency", "check_consistency.py", [],
                        m_e2e_exit_removed, expect="非零退出"))

    # ---- 判据被**诱饵**满足：从不调用的函数里放一段 if fails: sys.exit(1) ----
    # 扫源码找「if fails: … sys.exit(1)」的判据会被这种诱饵骗过：
    # 它在文件里任何地方都能满足，而真正的失败路径照样以 0 退出。
    def m_e2e_exit_decoy(tmp):
        p = tmp / "tools" / "smoke_test_urlstate.py"
        s = p.read_text(encoding="utf-8")
        old = "        sys.exit(1)\n"
        if old not in s:
            return False
        s = s.replace(old, "", 1)
        s += "\n\ndef _decoy():\n    if fails:\n        sys.exit(1)\n"
        p.write_text(s, encoding="utf-8")
        return True
    results.append(case("判据被诱饵函数满足 → check_consistency", "check_consistency.py", [],
                        m_e2e_exit_decoy, expect="非零退出"))

    # ---- return 1 没有变成退出码（main() 的返回值被丢掉）→ check_consistency 要报 ----
    # `if __name__ == "__main__": main()` 把返回值丢了 → 断言失败仍然以 0 退出。
    def m_e2e_return_dropped(tmp):
        p = tmp / "tools" / "smoke_test_facet_axes.py"
        s = p.read_text(encoding="utf-8")
        old = "    sys.exit(main())"
        if old not in s:
            return False
        p.write_text(s.replace(old, "    main()", 1), encoding="utf-8")
        return True
    results.append(case("main() 的返回值没变成退出码 → check_consistency",
                        "check_consistency.py", [], m_e2e_return_dropped, expect="非零退出"))

    # ---- README 写的 CI 步数被改成别的数 → check_consistency 要报 ----
    # 两处判据（接线核对 / 文档计数）数的是**同一个口径**：跑 tools/ 下脚本的步。
    # 口径不统一的话，README 写哪个数都会被另一条判红。
    def m_readme_step_count(tmp):
        p = tmp / "README.md"
        s = p.read_text(encoding="utf-8")
        old = "`static`（23 步静态核对"
        if old not in s:
            return False
        p.write_text(s.replace(old, "`static`（24 步静态核对", 1), encoding="utf-8")
        return True
    results.append(case("README 写的 CI 步数写错 → check_consistency",
                        "check_consistency.py", [], m_readme_step_count, expect="步"))

    # ---- 注释计数判据的措辞被改掉 → check_consistency 要报 ----
    # 「总命中数够」不够：某一类措辞被改写后，那一条判据一次都不跑了，
    # 而脚本照样说「核对了 N 处」。
    def m_count_phrase_gone(tmp):
        p = tmp / "assets" / "js" / "06-palettes.js"
        return _edit(p, "张卡片只占一个 Tab 停靠点", "张卡片共用一个 Tab 停靠点")
    results.append(case("注释计数判据的措辞被改写 → check_consistency", "check_consistency.py", [],
                        m_count_phrase_gone, expect="一处都没命中"))

    # ---- 豁免标记写进说明文字 → check_comments 仍要检查那个文件 ----
    # 豁免标记的老口径是「注释里出现这个词就整份跳过」——任何在说明文字里
    # 提到它的文件都会整份免检（本检查脚本自己当时就是这么免掉的）。
    def m_exempt_in_prose(tmp):
        p = tmp / "tools" / "check_wiring_selftest.py"
        s = p.read_text(encoding="utf-8")
        if "no-comment-check" in s:
            return False
        # 一条提到标记的说明文字 + 一条版本叙事：老口径下整份被豁免（不报），
        # 新口径下只认「整条注释只有标记」→ 版本叙事照报。
        s += '\n# 说明文字里提到 no-comment-check 这个标记\n# v4.39：这行是版本叙事\n'
        p.write_text(s, encoding="utf-8")
        return True
    results.append(case("豁免标记写进说明文字 → check_comments 仍报版本叙事",
                        "check_comments.py", [], m_exempt_in_prose, expect="版本叙事"))

    # ---- 守门脚本被误列进 TOOL_LIBS → 它从 CI 的账目里消失 → check_consistency 要报 ----
    # 分类名单是「哪个脚本必须进 CI」的唯一依据：名单里的就不查接线。
    # 于是一个守门脚本只要被写进 TOOL_LIBS，就此在 CI 上从没跑过，却没人发现。
    def m_gate_into_libs(tmp):
        p = tmp / "tools" / "check_consistency.py"
        s = p.read_text(encoding="utf-8")
        old = 'TOOL_LIBS = {\n    "assert_util.py",'
        if old not in s:
            return False
        new = 'TOOL_LIBS = {\n    "check_dupes.py",\n    "assert_util.py",'
        p.write_text(s.replace(old, new, 1), encoding="utf-8")
        return True
    results.append(case("守门脚本被误列进 TOOL_LIBS → check_consistency",
                        "check_consistency.py", [], m_gate_into_libs, expect="TOOL_LIBS"))

    # ---- tools 里有脚本解析不了 → import 关系不完整 → check_consistency 要报 ----
    # 解析不了的文件不算「没 import 任何东西」——那样它会被误判成守门脚本没被
    # import。正确做法是**报出来**：这条核对的数据不全，就不能说它查过了。
    def m_unparsable_tool(tmp):
        p = tmp / "tools" / "check_taxonomy.py"
        s = p.read_text(encoding="utf-8")
        p.write_text(s + "\n\ndef broken(:\n    pass\n", encoding="utf-8")
        return True
    results.append(case("tools 里有脚本解析不了 → check_consistency",
                        "check_consistency.py", [], m_unparsable_tool, expect="解析不了"))

    # ---- 文档里「版本号 N 处」的 N 与实际核对的地方数不符 → check_consistency 要报 ----
    # 版本号少核一处而文档里的「N 处」不跟着改，
    # 读者会以为还有第四个人在守——而其实没人守。
    def m_version_place_count(tmp):
        p = tmp / "README.md"
        s = p.read_text(encoding="utf-8")
        old = "版本号三处必须一致"
        if old not in s:
            return False
        p.write_text(s.replace(old, "版本号四处必须一致", 1), encoding="utf-8")
        return True
    results.append(case("文档里的版本号处数写错 → check_consistency",
                        "check_consistency.py", [], m_version_place_count, expect="处数"))

    # ---- 文档里的本地链接指向不存在的文件 → check_consistency 要报 ----
    # 少一个文件而文档里的链接没跟着改，读者点过去是 404，CI 一路绿灯。
    def m_doc_link_broken(tmp):
        p = tmp / "README.md"
        s = p.read_text(encoding="utf-8")
        old = "[docs/rules.md](docs/rules.md)"
        if old not in s:
            return False
        p.write_text(s.replace(old, "[docs/rules.md](docs/removed.md)", 1), encoding="utf-8")
        return True
    results.append(case("文档里的链接指向不存在的文件 → check_consistency",
                        "check_consistency.py", [], m_doc_link_broken, expect="不存在的文件"))

    # ---- 文档里那些「写死的数」：改一处 → 对应的核对要报 ----
    def m_design_solid_counts(tmp):
        p = tmp / "DESIGN.md"
        return _edit(p, "中国传统色 526 含拼音", "中国传统色 527 含拼音")
    results.append(case("DESIGN.md 里的单色分库条数写错 → check_consistency",
                        "check_consistency.py", [], m_design_solid_counts, expect="中国传统色"))

    def m_format_count(tmp):
        p = tmp / "README.md"
        return _edit(p, "29 种格式的代码导出", "28 种格式的代码导出")
    results.append(case("文档里的代码导出格式数写错 → check_consistency",
                        "check_consistency.py", [], m_format_count, expect="种格式"))

    def m_source_lib_count(tmp):
        p = tmp / "README.md"
        return _edit(p, "十个来源库的取用内容", "九个来源库的取用内容")
    results.append(case("文档里的来源库数写错 → check_consistency",
                        "check_consistency.py", [], m_source_lib_count, expect="来源库"))

    def m_single_cat_count(tmp):
        p = tmp / "DESIGN.md"
        return _edit(p, "其余 259 张单属一类", "其余 258 张单属一类")
    results.append(case("DESIGN.md 里「其余 N 张单属一类」写错 → check_registry",
                        "check_registry.py", ["--strict"], m_single_cat_count, expect="单属一类"))

    def m_legacy_fold_count(tmp):
        p = tmp / "assets" / "js" / "06-palettes.js"
        return _edit(p, "张数必须不变**（144 / 122）", "张数必须不变**（144 / 121）")
    results.append(case("legacy 折算的张数写错 → check_registry",
                        "check_registry.py", ["--strict"], m_legacy_fold_count, expect="legacy"))

    def m_hue_bounds_doc(tmp):
        p = tmp / "DESIGN.md"
        return _edit(p, "39 / 77 / 116 / 169 / 219 / 275 / 321",
                     "39 / 77 / 116 / 169 / 219 / 275 / 322")
    results.append(case("DESIGN.md 里的边界角写错 → check_taxonomy",
                        "check_taxonomy.py", ["--strict"], m_hue_bounds_doc, expect="边界角"))

    def m_cmap_stops(tmp):
        p = tmp / ".github" / "workflows" / "ci.yml"
        return _edit(p, "**色阶的 2057 个采样色值**", "**色阶的 2013 个采样色值**")
    results.append(case("CI 注释里的色标数写错 → check_consistency",
                        "check_consistency.py", [], m_cmap_stops, expect="采样色值"))

    def m_script_total(tmp):
        p = tmp / "DESIGN.md"
        return _edit(p, "十个独立脚本", "九个独立脚本")
    results.append(case("DESIGN.md §7 的独立脚本总数写错 → count_asserts --check",
                        "count_asserts.py", ["--check"], m_script_total, expect="独立脚本"))

    def m_exempt_unregistered(tmp):
        p = tmp / "assets" / "js" / "06-palettes.js"
        s = p.read_text(encoding="utf-8")
        p.write_text("// no-comment-check\n" + s, encoding="utf-8")
        return True
    results.append(case("豁免标记没登记 → check_comments",
                        "check_comments.py", [], m_exempt_unregistered, expect="EXEMPT_ALLOW"))

    def m_agreement_rate_doc(tmp):
        p = tmp / "DESIGN.md"
        return _edit(p, "吻合率 86 / 60 / 79%", "吻合率 86 / 60 / 78%")
    results.append(case("DESIGN.md 里的名称吻合率写错 → check_taxonomy",
                        "check_taxonomy.py", ["--strict"], m_agreement_rate_doc, expect="吻合率"))

    # ---- build_data.py --check：ds 段色值被改 → 锁定快照要报 ----
    # ds 是两级字典，先前的比对只走一层（迭代到的是色板**名**），色值一个都没比——
    # 改掉一个色值，513 个设计系统色值就此无人看守。
    def m_ds_color_changed(tmp):
        p = tmp / "data.js"
        s = p.read_text(encoding="utf-8", newline="")
        i = s.index('"ds": {')
        j = s.index('"#C0392B"', i)          # flatui.default 的第一档
        p.write_text(s[:j] + '"#DEADBE"' + s[j + len('"#C0392B"'):],
                     encoding="utf-8", newline="")
        return True
    results.append(case("ds 段色值被改 → build_data --check", "build_data.py", ["--check"],
                        m_ds_color_changed, expect="与官方不一致"))

    # ---- 锁定快照与 data.js 对不上 → build_data --check 要报 ----
    # 改快照而不是改 data.js：这样只触发「锁定快照」这一条判据，
    # 两条判据同时触发时看不出是哪一条在报（expect 只认第一条问题）。
    def m_ds_snapshot_changed(tmp):
        import json
        p = tmp / "tools" / "data" / "theme_palettes_source.json"
        snap = json.loads(p.read_text(encoding="utf-8"))
        cols = snap["ds"]["flatui"]["default"]
        cols[0] = "#DEADBE"
        p.write_text(json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")
        return True
    results.append(case("锁定快照与 data.js 对不上 → build_data --check", "build_data.py",
                        ["--check"], m_ds_snapshot_changed, expect="锁定快照"))

    # ---- build_pinyin.py --check：CSS / xkcd 少一条拼音 ----
    def m_pinyin_missing(tmp):
        import re
        p = tmp / "data.js"
        s = p.read_text(encoding="utf-8")
        mm = re.search(r'"py":\s*"[a-z]+"', s)
        if not mm:
            return False
        # 把这一整个字段连同**相邻的一个逗号**一起去掉，JSON 仍合法——
        # 否则这条用例验的是「JSON 解析失败」，不是「拼音缺失」。
        # （py 有时是对象的最后一个字段，有时不是，两种都要能删。）
        head, tail = s[:mm.start()], s[mm.end():]
        if head.rstrip().endswith(","):
            head = head.rstrip()[:-1]
        elif tail.lstrip().startswith(","):
            tail = tail.lstrip()[1:]
        else:
            return False
        p.write_text(head + tail, encoding="utf-8")
        return True
    results.append(case("少一条 CSS/xkcd 拼音 → build_pinyin --check", "build_pinyin.py",
                        ["--check"], m_pinyin_missing, expect="缺拼音字段"))

    # ---- css_comment_scan.py：未闭合的 CSS 注释 ----
    def m_css_comment(tmp):
        p = tmp / "assets" / "css" / "base.css"
        p.write_text(p.read_text(encoding="utf-8")
                     + "\n/* 没闭合的注释\n.x { color: red; }\n", encoding="utf-8")
    results.append(case("未闭合的 CSS 注释 → css_comment_scan", "css_comment_scan.py", [],
                        m_css_comment, expect="[X]"))

    # ---- build_icons.py --check：改一个 PNG 的一个像素 ----
    def m_icon_pixel(tmp):
        from PIL import Image
        p = tmp / "icons" / "icon-192.png"
        im = Image.open(p).convert("RGBA")
        px = im.load()
        px[0, 0] = (255, 0, 255, 255)
        im.save(p)
        return True
    results.append(case("改一个 PNG 像素 → build_icons --check", "build_icons.py",
                        ["--check"], m_icon_pixel, expect="像素不符"))

    # ---- check_consistency.py：版本号漂移 / 文档条数与 data.js 不一致 ----
    def m_version(tmp):
        p = tmp / "index.html"
        s = p.read_text(encoding="utf-8")
        import re
        mm = re.search(r'content="(v\d+\.\d+\.\d+)"', s)
        if not mm:
            return False
        p.write_text(s[:mm.start()] + 'content="v9.99.9"' + s[mm.end():], encoding="utf-8")
        return True
    results.append(case("版本号漂移 → check_consistency", "check_consistency.py", [],
                        m_version, expect="版本号不一致"))

    def m_doc_count(tmp):
        import re
        p = tmp / "README.md"
        s = p.read_text(encoding="utf-8")
        # 破坏点要**指到总表行**（按形状匹配），不能只找「第一个 272」——
        # README 里同一个数出现在好几处，改错位置这条用例就验到别的东西上去。
        mm = re.search(r"(\|\s*\*\*多色组合\*\*\s*\|[^|]*\|\s*)272(\s*组\s*\|)", s)
        if not mm:
            return False
        p.write_text(s[:mm.start()] + mm.group(1) + "271" + mm.group(2) + s[mm.end():],
                     encoding="utf-8")
        return True
    results.append(case("文档里的条数与 data.js 不一致 → check_consistency", "check_consistency.py", [],
                        m_doc_count, expect="多色组合总表行"))

    # ---- check_consistency.py：排序档少一句说明（option 的 title 没了）----
    # 三页的排序下拉都是「标签 + 一句话说明」两件套，两张表各写各的。
    # 新加一档时只加标签忘了加说明，页面上看不出异样——所以要有下面这个故障注入。
    def m_sort_title(tmp):
        p = tmp / "assets" / "js" / "07-collections.js"
        s = p.read_text(encoding="utf-8")
        import re
        # 删掉单色排序里「按名称」那一档的说明（只动 title 表）
        mm = re.search(r"\n\s*name: '中文按「拼音」[^']*',", s)
        if not mm:
            return False
        p.write_text(s[:mm.start()] + "\n" + s[mm.end():], encoding="utf-8")
        return True
    results.append(case("排序档少一句说明 → check_consistency", "check_consistency.py", [],
                        m_sort_title, expect="没有说明"))

    # ---- check_taxonomy.py：基础色带名单写错一个字母 ----
    # 「基础色带」是单色页推荐顺序顶上那撮标准色。名单里写错一个字母，那个色
    # 就**静默地不生效**——页面上只是次序悄悄退回原样，看不出任何异样。
    def m_base_band_typo(tmp):
        p = tmp / "assets" / "js" / "07-collections.js"
        s = p.read_text(encoding="utf-8")
        import re
        mm = re.search(r"const\s+COLOR_BASE\s*=\s*\[[^\]]*?'gray',", s, re.S)
        if not mm:
            return False
        p.write_text(s[:mm.start()] + mm.group(0).replace("'gray',", "'grayx',")
                     + s[mm.end():], encoding="utf-8")
        return True
    results.append(case("基础色带名单写错一个字母 → check_taxonomy", "check_taxonomy.py",
                        ["--strict"], m_base_band_typo, expect="基础色带里有"))

    # ---- check_registry.py --strict：文档里的风格分档数字与实测不一致 ----
    # 「学术 / 国风 / 现代」各多少张是**由来源分区登记表定出来的**，写在
    # DESIGN / README 两处；色板库一改这三个数跟着变。

    # 破坏方式：把文档里的「学术 N」改成一个明显不对的数——改的是**文档**，
    # 不是数据（改数据的话站点与文档会一起变，反而测不出「文档没跟上」）。
    def m_style_doc_count(tmp):
        import re
        p = tmp / "README.md"
        s = p.read_text(encoding="utf-8")
        mm = re.search(r"学术\s*(\d+)\s*/\s*国风\s*(\d+)\s*/\s*现代\s*(\d+)", s)
        if not mm:
            return False
        bad = str(int(mm.group(1)) + 1)
        p.write_text(s[:mm.start()] + f"学术 {bad} / 国风 {mm.group(2)} / 现代 {mm.group(3)}"
                     + s[mm.end():], encoding="utf-8")
        return True
    results.append(case("文档里的风格分档数字与实测不一致 → check_registry", "check_registry.py",
                        ["--strict"], m_style_doc_count, expect="写的是 学术"))

    # ---- check_registry.py --strict：文档里的「分类重叠数」与实测不一致 ----
    # 「N 张色板同时属于两类及以上」写在 README 与 DESIGN.md 各一处，分类成员一改就过期。
    # 破坏方式：只改文档里的数为 23（非实测值）——改数据会让站点与文档一起变，测不出「没跟上」。
    def m_overlap_doc_count(tmp):
        import re
        p = tmp / "README.md"
        s = p.read_text(encoding="utf-8")
        mm = re.search(r"(\d+)\s*张色板同时属于两类及以上", s)
        if not mm:
            return False
        p.write_text(s[:mm.start()] + "23 张色板同时属于两类及以上" + s[mm.end():],
                     encoding="utf-8")
        return True
    results.append(case("文档里的分类重叠数与实测不一致 → check_registry", "check_registry.py",
                        ["--strict"], m_overlap_doc_count, expect="同时属于两类及以上"))

    # ---- check_consistency.py：注释里「N 张色板里只有 M 张被方案引用过」的数字写错 ----
    # 这一句写着两个数（色板总数 / 被场景引用过的色板数），库一增删就悄悄过期。
    # 破坏时**顺带把那一句折成两行**：核对正则按「去掉所有空白」之后找，折行不该让它找不到。
    def m_scene_ref_count(tmp):
        import re
        p = tmp / "assets" / "js" / "06-palettes.js"
        s = p.read_text(encoding="utf-8")
        mm = re.search(r"(\d+)\s*张色板里只有\s*(\d+)\s*张被方案\s*引用过", s)
        if not mm:
            return False
        bad = str(int(mm.group(1)) + 1)
        s = (s[:mm.start()] + f"{bad} 张色板里只有 {mm.group(2)} 张被方案\n     引用过"
             + s[mm.end():])
        p.write_text(s, encoding="utf-8")
        return True
    results.append(case("注释里「被方案引用过」的色板总数写错 → check_consistency",
                        "check_consistency.py", [], m_scene_ref_count,
                        expect="色板总数写"))

    # ---- check_vision.py --strict：改色觉模拟矩阵的一个系数 ----
    def m_vision_matrix(tmp):
        p = tmp / "assets" / "js" / "01-color-science.js"
        return _edit(p, "protan: [0.152286,", "protan: [0.152999,")
    results.append(case("改色觉模拟矩阵系数 → check_vision --strict", "check_vision.py",
                        ["--strict"], m_vision_matrix, expect="✗ protan"))

    # ---- check_hue_families.py --strict：改色系判据 ----
    def m_hue_rule(tmp):
        p = tmp / "assets" / "js" / "01-color-science.js"
        return _edit(p, "function hueFamilyOfRaw(hexv, name) {",
                     "function hueFamilyOfRaw(hexv, name) {\n  return 'red';")
    results.append(case("改色系判据 → check_hue_families --strict", "check_hue_families.py",
                        ["--strict"], m_hue_rule, expect="站点实现与参照实现不一致"))

    # ---- build_data.py --check --strict：非法 HEX ----
    def m_bad_hex(tmp):
        p = tmp / "data.js"
        s = p.read_text(encoding="utf-8")
        if '"#1F77B4"' not in s:
            return False
        p.write_text(s.replace('"#1F77B4"', '"#1F77B"', 1), encoding="utf-8")
        return True
    results.append(case("非法 HEX → build_data --check --strict", "build_data.py",
                        ["--check", "--strict"], m_bad_hex, expect="非法 HEX"))

    # ---- check_registry.py --strict：来源分区少登记一处（前端表里删掉一条） ----
    # 新增一个来源库色板要在六处前端表里登记齐，漏一处**不会报错**——页面照常
    # 渲染，只有浏览器控制台留一行 warn，CI 里没人看控制台。

    # ⚠ 破坏的是**搜索别名表**（SEC_SEARCH_ALIAS），不是显示名表：显示名是
    # **刻意可选**的（ColorBrewer / Paul Tol / seaborn 三个分区刻意不配，
    # secLabel() 回落原 key），拿它当破坏点这条判据验不到东西。
    def m_registry(tmp):
        import re
        p = tmp / "assets" / "js" / "06-palettes.js"
        s = p.read_text(encoding="utf-8")
        m = re.search(r"const SEC_SEARCH_ALIAS = \{\n", s)
        if not m:
            return False
        mm = re.search(r"\n  '[^']+': '[^']*',", s[m.end():])
        if not mm:
            return False
        at = m.end() + mm.start()
        p.write_text(s[:at] + s[at + mm.end() - mm.start():], encoding="utf-8")
        return True
    results.append(case("来源分区少登记一处搜索别名 → check_registry --strict", "check_registry.py",
                        ["--strict"], m_registry, expect="没登记在：搜索别名表"))

    # ---- build_palettes.py --check：标准色板库里出现非法 HEX ----
    def m_pal_bad_hex(tmp):
        import re
        p = tmp / "data.js"
        s = p.read_text(encoding="utf-8")
        # 标准色板库区段里的一枚色值改成非法的 5 位 hex
        mm = re.search(r'"pals":\s*\{', s)
        if not mm:
            return False
        seg = s[mm.start():]
        mm2 = re.search(r'"#([0-9A-F]{6})"', seg)
        if not mm2:
            return False
        at = mm.start() + mm2.start()
        p.write_text(s[:at] + '"#' + mm2.group(1)[:5] + '"' + s[at + len(mm2.group(0)):], encoding="utf-8")
        return True
    results.append(case("标准色板库里出现非法 HEX → build_palettes --check", "build_palettes.py",
                        ["--check"], m_pal_bad_hex, expect="非法 HEX"))

    # ---- count_asserts.py --check：断言表的行里多出一根竖线 ----
    # 断言表只有 3 列（文件 / 断言数 / 覆盖说明）。行中间多一根未转义的 `|`
    # 会把后半段说明挤进**不存在的第 4 列**——渲染时被丢弃，读源码的人却看得见。
    def m_table_extra_pipe(tmp):
        import re
        p = tmp / "DESIGN.md"
        s = p.read_text(encoding="utf-8")
        mm = re.search(r"\| `tools/smoke_test_interact\.py` \|", s)
        if not mm:
            return False
        line_end = s.find("\n", mm.start())
        line = s[mm.start():line_end]
        # 插在**第三根竖线之后**（即「文件 / 断言数」两列都认得的位置），
        # 这样行首的匹配仍然成立，坏掉的只是列数——报出来的才是
        # 「多一根竖线」这条判据，而不是「表里找不到该行」。
        pipes = [i for i, ch in enumerate(line) if ch == "|"]
        if len(pipes) < 3:
            return False
        at = mm.start() + pipes[2] + 1
        p.write_text(s[:at] + " | " + s[at:], encoding="utf-8")
        return True
    results.append(case("断言表的行里多一根竖线 → count_asserts --check", "count_asserts.py",
                        ["--check"], m_table_extra_pipe, expect="根竖线"))

    # ---- count_asserts.py --check：§7 散文里「N 个 chromium 冒烟」过期 → 要报 ----
    def m_smoke_count_prose(tmp):
        p = tmp / "DESIGN.md"
        return _edit(p, "（9 个 chromium 冒烟", "（8 个 chromium 冒烟")
    results.append(case("§7 里「N 个 chromium 冒烟」写错 → count_asserts --check",
                        "count_asserts.py", ["--check"], m_smoke_count_prose,
                        expect="个 chromium 冒烟"))


    # ===== 把「查重/接线之外那些没人证明过的判据」也钉上 =====
    # 下面几条是用变异测试查出来的**假绿**（改坏了却照样绿）；这里把破坏点钉进
    # 自测，将来谁把修复改回去，自测会当场报出来。

    # ---- check_tokens：打印主题的对比度矩阵 ----
    # 这条判据要盯的是「打印时实际取到的值」，不是「打印块提到过没有」。
    def m_print_ink_light(tmp):
        p = tmp / "assets" / "css" / "tokens.css"
        s = p.read_text(encoding="utf-8")
        i = s.find("@media print")
        if i < 0:
            return False
        head, tail = s[:i], s[i:]
        # 打印块里的 --ink 换成浅色档 → 印出来是白字白纸
        if "--ink: var(--p-gray-9);" not in tail:
            return False
        tail = tail.replace("--ink: var(--p-gray-9);", "--ink: var(--p-gray-0);", 1)
        p.write_text(head + tail, encoding="utf-8")
        return True
    results.append(case("打印主题的 --ink 换成浅色档（白字白纸）→ check_tokens",
                        "check_tokens.py", [], m_print_ink_light,
                        expect="打印主题下的对比度矩阵"))

    # ---- check_tokens：prefers-contrast 的选择器列表多一个结尾逗号 ----
    # CSS 里这是语法错误 → 浏览器丢弃整条规则 → 高对比度增强对两套主题同时失效。
    def m_pc_trailing_comma(tmp):
        p = tmp / "assets" / "css" / "tokens.css"
        s = p.read_text(encoding="utf-8")
        i = s.find("@media (prefers-contrast: more)")
        if i < 0:
            return False
        head, tail = s[:i], s[i:]
        old = '[data-theme="dark"] {'
        if old not in tail:
            return False
        tail = tail.replace(old, '[data-theme="dark"],\n  {', 1)
        p.write_text(head + tail, encoding="utf-8")
        return True
    results.append(case("prefers-contrast 选择器列表多一个结尾逗号 → check_tokens",
                        "check_tokens.py", [], m_pc_trailing_comma,
                        expect="语法合法（无空项"))

    # ---- check_tokens：组件层写 oklch()（原正则只认 hex/rgb/hsl）----
    def m_tokens_oklch(tmp):
        p = tmp / "assets" / "css" / "components.css"
        p.write_text(p.read_text(encoding="utf-8")
                     + "\n.badge.src2 { color: oklch(0.5 0.1 250); }\n", encoding="utf-8")
        return True
    results.append(case("组件层写 oklch() → check_tokens", "check_tokens.py", [],
                        m_tokens_oklch, expect="裸色值"))

    # ---- check_consistency：CI 里删掉 --check-cmaps（被子串匹配掩盖）----
    def m_ci_drop_cmaps(tmp):
        p = tmp / ".github" / "workflows" / "ci.yml"
        s = p.read_text(encoding="utf-8")
        if "python tools/build_palettes.py --check-cmaps" not in s:
            return False
        p.write_text(s.replace("        run: python tools/build_palettes.py --check-cmaps\n", "", 1),
                     encoding="utf-8")
        return True
    results.append(case("CI 里删掉 build_palettes.py --check-cmaps → check_consistency",
                        "check_consistency.py", [], m_ci_drop_cmaps,
                        expect="--check-cmaps"))

    # ---- check_consistency：--strict 被改成 --strict-disabled ----
    def m_ci_strict_disabled(tmp):
        p = tmp / ".github" / "workflows" / "ci.yml"
        s = p.read_text(encoding="utf-8")
        if "python tools/check_hue_families.py --strict" not in s:
            return False
        p.write_text(s.replace("python tools/check_hue_families.py --strict",
                               "python tools/check_hue_families.py --strict-disabled", 1),
                     encoding="utf-8")
        return True
    results.append(case("CI 里 --strict 被改成 --strict-disabled → check_consistency",
                        "check_consistency.py", [], m_ci_strict_disabled,
                        expect="python tools/check_hue_families.py --strict」"))

    # ---- check_consistency：index.html 引用了没进预缓存的本地文件 ----
    # 离线清单只扫 assets/ 与 icons/，根目录下的引用文件漏掉 → 离线打开时 404。
    def m_offline_missing_precache(tmp):
        (tmp / "app-extra.js").write_text("// 临时文件\n", encoding="utf-8")
        p = tmp / "index.html"
        s = p.read_text(encoding="utf-8")
        i = s.find("</head>")
        if i < 0:
            return False
        p.write_text(s[:i] + '<script src="app-extra.js"></script>\n' + s[i:],
                     encoding="utf-8")
        return True
    results.append(case("index.html 引用了没进 PRECACHE 的本地文件 → check_consistency",
                        "check_consistency.py", [], m_offline_missing_precache,
                        expect="app-extra.js"))

    # ---- check_consistency：源码注释里的「全部 N 张色板」数字写错 ----
    def m_comment_count(tmp):
        p = tmp / "assets" / "js" / "06-palettes.js"
        s = p.read_text(encoding="utf-8")
        import re as _re
        mm = _re.search(r"全部 (\d+) 张色板", s)
        if not mm:
            return False
        p.write_text(s[:mm.start()] + "全部 %d 张色板" % (int(mm.group(1)) + 1) + s[mm.end():],
                     encoding="utf-8")
        return True
    results.append(case("注释里的「全部 N 张色板」数字写错 → check_consistency",
                        "check_consistency.py", [], m_comment_count,
                        expect="张色板"))

    # ---- check_consistency：用途分类名与代码对不上 ----
    def m_scope_cat_label(tmp):
        p = tmp / "assets" / "js" / "06-palettes.js"
        s = p.read_text(encoding="utf-8")
        import re as _re
        mm = _re.search(r"key:'museum',\s*label:'([^']+)'", s)
        if not mm:
            return False
        p.write_text(s[:mm.start(1)] + "美术馆配色" + s[mm.end(1):], encoding="utf-8")
        return True
    results.append(case("用途分类名与代码对不上 → check_consistency",
                        "check_consistency.py", [], m_scope_cat_label,
                        expect="分类"))

    # ---- check_taxonomy：色板断言的措辞从「ΔE」改成「色距」 ----
    # 断言就此**不存在**了，而收尾照样打「色板断言 … 均无问题」。
    def m_claim_wording(tmp):
        p = tmp / "data.js"
        s = p.read_text(encoding="utf-8")
        if "ΔE≈11" not in s:
            return False
        p.write_text(s.replace("ΔE≈11", "色距≈11", 1), encoding="utf-8")
        return True
    results.append(case("色板断言的措辞从「ΔE」改成「色距」→ check_taxonomy",
                        "check_taxonomy.py", [], m_claim_wording,
                        expect="数字断言"))

    # ---- check_codegen：色值**取值**被改错（个数对、值错）----
    # 只数「有几个色值」是不够的：4 个色值里有一个写错了（#1F77B5 vs #1F77B4），
    # 个数照样是 4，检查全绿，而用户粘出去的是坏色值。
    def m_codegen_value(tmp):
        p = tmp / "assets" / "js" / "04-codegen.js"
        s = p.read_text(encoding="utf-8")
        old = "      '    static final String[] COLORS = {',\n      codeList(up, '        ', '\"'),"
        new = "      '    static final String[] COLORS = {',\n      codeList(up, '        ', '\"').replace('#1F77B4', '#1F77B5'),"
        if old not in s:
            return False
        p.write_text(s.replace(old, new, 1), encoding="utf-8")
        return True
    results.append(case("色值取值被改错（个数对、值错）→ check_codegen",
                        "check_codegen.py", ["--strict"], m_codegen_value,
                        expect="色值"))

    # ---- check_codegen：注释里的 */ 没被转义（名字提前闭合注释）----
    def m_codegen_block(tmp):
        p = tmp / "assets" / "js" / "04-codegen.js"
        s = p.read_text(encoding="utf-8")
        old = "  if (style === 'block') t = t.replace(/\\*\\//g, '*\\\\/');"
        if old not in s:
            return False
        p.write_text(s.replace(old, "  if (style === 'block') { /* 破掉了转义 */ }", 1),
                     encoding="utf-8")
        return True
    results.append(case("注释里的 */ 没被转义（名字提前闭合注释）→ check_codegen",
                        "check_codegen.py", ["--strict"], m_codegen_block,
                        expect="提前闭合"))

    # ---- check_consistency：README 的页面结构示意图里的条数写错 ----
    # 示意图里那三个数不在任何表里（表里的数有 check_counts 看着），谁都不核：
    # 库里一增删，示意图就停在旧数，而同一个文件上方的表是对的——文档自相矛盾。
    def m_readme_mockup(tmp):
        p = tmp / "README.md"
        s = p.read_text(encoding="utf-8")
        old = "[多色组合 272]"
        if old not in s:
            return False
        p.write_text(s.replace(old, "[多色组合 250]", 1), encoding="utf-8")
        return True
    results.append(case("README 页面结构示意图里的条数写错 → check_consistency",
                        "check_consistency.py", [], m_readme_mockup,
                        expect="页面结构示意图"))

    # ---- check_consistency：DESIGN.md 的「SCOPE_CATS（N 个分类）」写错 ----
    def m_design_cats(tmp):
        p = tmp / "DESIGN.md"
        s = p.read_text(encoding="utf-8")
        old = "`SCOPE_CATS`（9 个分类）"
        if old not in s:
            return False
        p.write_text(s.replace(old, "`SCOPE_CATS`（8 个分类）", 1), encoding="utf-8")
        return True
    results.append(case("DESIGN.md 的用途分类份数写错 → check_consistency",
                        "check_consistency.py", [], m_design_cats,
                        expect="SCOPE_CATS"))

    # ---- check_consistency：文档里写起版本叙事 / 改写史 ----
    # 注释那份规矩由 check_comments.py 守着，文档这份由 check_consistency 守着。
    # 两条判据各破坏一次：断言恒真的话，这条检查就是假绿。
    def m_doc_version_narrative(tmp):
        p = tmp / "README.md"
        s = p.read_text(encoding="utf-8")
        old = "## 怎么用"
        if old not in s:
            return False
        p.write_text(s.replace(old, "## 怎么用（v4.45 起调整过）", 1), encoding="utf-8")
        return True
    results.append(case("文档里写起版本叙事 → check_consistency",
                        "check_consistency.py", [], m_doc_version_narrative,
                        expect="版本叙事"))

    def m_doc_past_tense(tmp):
        p = tmp / "DESIGN.md"
        s = p.read_text(encoding="utf-8")
        old = "## 1. 定位"
        if old not in s:
            return False
        p.write_text(s.replace(old, "## 1. 定位\n\n原先这里写的是别的东西。", 1),
                     encoding="utf-8")
        return True
    results.append(case("文档里写着改写史 → check_consistency",
                        "check_consistency.py", [], m_doc_past_tense,
                        expect="改写史"))

    # ---- check_ui_cvd.py：把「成功绿」换成「危险红」 ----
    # 这一条量的是**站自身**的状态色：成功绿与危险红在绿色盲下必须分得开。
    # 判据一失效，站点自己的「通过 / 出错」就只剩文字在区分。

    # 破坏方式：把深色主题的 --p-green-d 改成 --p-red-d 的同一个色值。
    def m_ui_cvd_same_green_red(tmp):
        import re
        p = tmp / "assets" / "css" / "tokens.css"
        s = p.read_text(encoding="utf-8")
        mg = re.search(r"--p-green-d\s*:\s*(#[0-9A-Fa-f]{6})\s*;", s)
        mr = re.search(r"--p-red-d\s*:\s*(#[0-9A-Fa-f]{6})\s*;", s)
        if not mg or not mr:
            return False
        p.write_text(s[:mg.start()] + "--p-green-d: %s;" % mr.group(1) + s[mg.end():],
                     encoding="utf-8")
        return True
    results.append(case("成功绿与危险红取同一个色值 → check_ui_cvd",
                        "check_ui_cvd.py", [], m_ui_cvd_same_green_red,
                        expect="success↔danger"))

    # ---- check_sw.py：缓存写盘失败不再兜住（把响应一起丢掉）----
    # 写缓存抛错若把 network 变成 null，整站资源全部加载失败——而网络明明是好的。
    # 这一条要能抓住它。
    def m_sw_cache_write_raises(tmp):
        p = tmp / "sw.js"
        return _edit(p,
                     "        console.warn('[sw] 缓存写入失败（响应仍照常返回）：', err);",
                     "        throw err;")
    results.append(case("缓存写盘失败把响应一起丢掉 → check_sw",
                        "check_sw.py", [], m_sw_cache_write_raises,
                        expect="写缓存失败仍返回网络响应"))

    # ---- sync_hue_groups.py --check：data.js 的分组键与判据不符 ----
    # 分组键 = 色系归属（红 / 橙棕 / …）。判据一改、data.js 没跟着重排，页面上的
    # 色系分组就与实际色相不符。破坏方式：把一条**红色系**的颜色改成纯蓝。

    # ⚠ 两个坑：
    #   ① 不能只改分组键的名字——「red」改成「purple」会在 zhongguose 里造出
    #      **重复的 JSON 键**：脚本确实变红了，但报的不是这条判据。

    #   ② 不能只改色值——站内判据是**名讳优先**（名字里的「红」说了算），名字不改
    #      的话改成蓝色也判不出差异。名字与色值必须一起改。
    def m_hue_group_key(tmp):
        import re
        p = tmp / "data.js"
        s = p.read_text(encoding="utf-8")
        m = re.search(r'"zhongguose"\s*:\s*\{\s*"red"\s*:\s*\[\s*\{\s*"name":\s*"([^"]+)"'
                      r'\s*,\s*"hex":\s*"(#[0-9A-Fa-f]{6})"', s)
        if not m:
            return False
        s2 = s[:m.start()] + m.group(0).replace(m.group(1), "zz-test-color") \
                                   .replace(m.group(2), "#0000FF") + s[m.end():]
        p.write_text(s2, encoding="utf-8")
        return True
    results.append(case("data.js 的色系分组键与判据不符 → sync_hue_groups --check",
                        "sync_hue_groups.py", ["--check"], m_hue_group_key,
                        expect="分组键与判据不符"))

    # ---- check_syntax.py：站点脚本里有一处语法错误 ----
    # 经典脚本里任何一处语法错误都会让该文件停在错误处、后面的文件一起不执行——
    # 整页只剩一条工具栏。这一条是「整站还能不能跑」的最后一道闸。
    def m_js_syntax_error(tmp):
        p = tmp / "assets" / "js" / "01-color-science.js"
        return _edit(p,
                     "const $ = s => document.querySelector(s);",
                     "const $ = s => document.querySelector(s;")
    results.append(case("站点脚本里有一处语法错误 → check_syntax",
                        "check_syntax.py", [], m_js_syntax_error,
                        expect="语法错误"))

    # ---- check_consistency：注释里的「来源库那 N 张」写错 ----
    # STYLE_OF_GROUP 那张「来源分区 → 风格」表只管来源库（不含策展区），
    # 注释里写着那个条数，分类成员一改它就过期。
    def m_src_lib_count(tmp):
        p = tmp / "assets" / "js" / "06-palettes.js"
        s = p.read_text(encoding="utf-8")
        old = "来源库那 243 张"
        if old not in s:
            return False
        p.write_text(s.replace(old, "来源库那 230 张", 1), encoding="utf-8")
        return True
    results.append(case("注释里的「来源库那 N 张」写错 → check_consistency",
                        "check_consistency.py", [], m_src_lib_count,
                        expect="来源库那 N 张"))

    # ---- check_consistency：注释里的「全部 N 条顺序色阶」写错 ----
    # 顺序型色阶的条数（DATA.cmapTypes 里 type == 'seq' 的条数）。
    def m_seq_count(tmp):
        p = tmp / "assets" / "js" / "07-collections.js"
        s = p.read_text(encoding="utf-8")
        old = "全部 104 条"
        if old not in s:
            return False
        p.write_text(s.replace(old, "全部 98 条", 1), encoding="utf-8")
        return True
    results.append(case("注释里的「全部 N 条顺序色阶」写错 → check_consistency",
                        "check_consistency.py", [], m_seq_count,
                        expect="全部 N 条顺序色阶"))

    # ---- check_registry：用途分类的条数写错 ----
    # 06-palettes.js 的注释里写着「现代流行色 N + 电影 N + 美术馆 N = N 张」，
    # 那三个数与合计都要对得上分类成员表（实测 18 / 34 / 56 = 108）。
    def m_cat_counts(tmp):
        p = tmp / "assets" / "js" / "06-palettes.js"
        s = p.read_text(encoding="utf-8")
        old = "现代流行色 18 + 电影 34 + 美术馆 56"
        if old not in s:
            return False
        p.write_text(s.replace(old, "现代流行色 21 + 电影 34 + 美术馆 56", 1),
                     encoding="utf-8")
        return True
    results.append(case("用途分类的条数写错 → check_registry",
                        "check_registry.py", ["--strict"], m_cat_counts,
                        expect="分类「现代与流行色」"))

    print()
    if all(results):
        print("✓ %d 条判据逐条破坏都能报出来——守门脚本不是假绿" % len(results))
        return 0
    print("✗ 有判据破坏后仍不报——它守不住东西，等于没有")
    return 1


if __name__ == "__main__":
    sys.exit(main())
