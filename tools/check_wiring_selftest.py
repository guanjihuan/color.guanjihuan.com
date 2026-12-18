#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CI 接线检查的自测：证明 check_consistency.py 的接线判据**真的会报**。

为什么要有这个脚本：
本仓库最贵的一课不是某个 bug，是**检查本身不检查东西**。`tools/check_dupes_selftest.py`
已经为查重脚本做了这件事（把 data.js 复制一份、逐条破坏每条判据、再拿脚本去跑）；
本脚本把同一套办法用在**CI 接线**这一层——

实测：把 `python tools/build_pinyin.py --check`、
`python tools/build_palettes.py --check-values`、
`python tools/build_data.py --sync-matplotlib` 里的**任意一条**从 ci.yml 里删掉，
`tools/check_consistency.py` 照样报「全部通过」——那件事从此没人跑，作业照样绿灯。
另有一处：`check_ui_cvd.py` 在同一个工作流里被调了两次，谁也没发现后一次是重复的。

本脚本把 ci.yml 复制一份、**逐条破坏**每一条接线判据，
再拿 check_consistency.py 去跑（靠它的 `--workflow` 指到副本上）：
报出来了才算这条判据有效。**先跑一遍没破坏的副本**——它必须全绿，
否则说明尺子本身坏了，后面几条「报出来了」也没有意义。

自测只碰临时目录里的副本，**不动仓库里的 ci.yml**。

运行：python3 tools/check_wiring_selftest.py（有一条判据不会报则退出码 1）
"""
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

TOOL = ROOT / "tools" / "check_consistency.py"
CI = ROOT / ".github" / "workflows" / "ci.yml"


def run(workflow_text, label, expect=None):
    """把破坏过的工作流写进临时文件，跑一遍 check_consistency.py，看它报不报。

    expect：这条判据**必须报出的那一句**（判据自己的措辞）。
    少了它，这条自测只判「报出了某样东西」——别的判据碰巧报了也算过，
    于是「这条判据其实已经失效」这件事根本看不出来（自测自己成了假绿）。"""
    tmp = Path(tempfile.mkdtemp(prefix="gj_wiring_"))
    wf = tmp / "ci.yml"
    wf.write_text(workflow_text, encoding="utf-8")
    proc = subprocess.run([sys.executable, str(TOOL), "--workflow", str(wf)],
                          capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    out = (proc.stdout or "") + (proc.stderr or "")
    ok = proc.returncode != 0
    if ok and expect:
        if expect not in out:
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
    if not CI.exists():
        print("✗ 找不到 .github/workflows/ci.yml：接线判据无从自测")
        return 1
    base = CI.read_text(encoding="utf-8")
    results = []

    # 阳性对照：**没破坏的副本**必须全绿。
    # 它绿了才说明下面几条「报出来了」是真的报，而不是脚本整体坏掉。
    tmp = Path(tempfile.mkdtemp(prefix="gj_wiring_"))
    wf = tmp / "ci.yml"
    wf.write_text(base, encoding="utf-8")
    proc = subprocess.run([sys.executable, str(TOOL), "--workflow", str(wf)],
                          capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        print("✗ 没破坏的工作流副本都没通过——尺子本身坏了，后面的自测没有意义：")
        out = (proc.stdout or "") + (proc.stderr or "")
        for line in out.splitlines()[-8:]:
            print("   ", line[:140])
        return 1
    print("  ✓ 对照  未破坏的副本全绿（尺子本身没坏）")

    # ① 「只此一处」的调用被摘掉
    for call, why in [
        ("python tools/build_pinyin.py --check", "拼音核对"),
        ("python tools/build_palettes.py --check-values", "208 套色板逐色重采比对"),
        ("python tools/build_data.py --sync-matplotlib", "tab10/tab20 与官方默认一致"),
    ]:
        broken = base.replace(call, "# 自测：这一行被删掉了", 1)
        if broken == base:
            print("  ✗ 假绿  %s（工作流里根本没有这一行，自测无从下手）" % call)
            results.append(False)
            continue
        results.append(run(broken, "调用被摘掉：%s" % why, expect=call))

    # ② --strict 被去掉
    broken = base.replace("python tools/check_vision.py --strict",
                          "python tools/check_vision.py", 1)
    results.append(run(broken, "--strict 被去掉：色觉模拟核对",
                       expect="python tools/check_vision.py --strict"))

    # ②′ 被注释掉的调用行**不算数**：一行 `# run: python tools/check_x.py`
    # 就能让「接进了 CI」这条判据过（接线判断要剔掉整行注释后再匹配）。
    broken = base.replace("        run: python tools/check_tokens.py",
                          "        # run: python tools/check_tokens.py", 1)
    results.append(run(broken, "调用行被注释掉（注释不算数）",
                       expect="tools/check_tokens.py"))

    # ③ 同一个调用串出现两次（白跑一遍）
    broken = base.replace("        run: python tools/check_ui_cvd.py",
                          "        run: python tools/check_ui_cvd.py\n"
                          "        run: python tools/check_ui_cvd.py", 1)
    results.append(run(broken, "同一个调用串出现两次",
                       expect="出现了 2 次"))

    # ④ CI 少一步（README 里写的步数没跟上）
    # 这一条判的是**账目**：README 写着「static 23 步 / e2e 12 步」，CI 改了步数
    # 而 README 没改，文档里那份清单就与实情不符；删一步更糟——那条检查从此没人跑。
    broken = base.replace(
        "      - name: 断言点数与 DESIGN.md 表格一致\n"
        "        run: python tools/count_asserts.py --check\n", "", 1)
    if broken == base:
        print("  ✗ 假绿  CI 少一步（工作流里没有那一段，自测无从下手）")
        results.append(False)
    else:
        results.append(run(broken, "CI 少一步，README 写的步数没跟上",
                           expect="CI 改了步数，README 没跟上"))

    print()
    if all(results):
        print("✓ 七条接线判据逐条破坏都能报出来——CI 接线检查不是假绿")
        return 0
    print("✗ 有判据破坏后仍不报——它守不住东西，等于没有")
    return 1


if __name__ == "__main__":
    sys.exit(main())
