#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""data.js 的读写格式（build_data.py 与 build_palettes.py 共用一份）

这两个脚本都要「读回 data.js → 改其中几段 → 整份写回」。
格式规则（转义、缩进、文件头注释）两处各写一遍迟早走样，
所以收在这里，两边都从这里取。

格式本身：
    /* 文件头注释（来源说明 + 维护指引） */
    const DATA = {
     "curated": [
      {
       "name": "…",
    …
    };

缩进 1 空格、一个色值一行：整份数据挤在一行时，
git diff 打不出「改了哪几个色」，git blame 也只会在那一行上滚；
拆开后 diff 与 blame 都能落到具体条目上。

文件头注释说明各段是手写还是生成的：手写段与生成段混在一起时，
「这条色阶是官方采样还是有人手改过」这种问题最难查。
"""

import json
import os
import re
from pathlib import Path

# 文件头注释（两个脚本写回时都用这一份，保证只有一处真值）
HEADER = """/* data.js —— 站内唯一的颜色数据源。
 *
 * 各段的来历：
 *   curated / zhongguose / css / xkcd / fun / comfy / schemes —— 手写维护
 *   pals / cmaps / ds / cmapTypes —— 由 tools/build_palettes.py 从各官方库采样生成
 *
 * zhongguose / xkcd 两段的分组键 = 站内色系判据（hueFamilyOf，见
 * assets/js/01-color-science.js），判据是**两层**：
 *   ① 感知层：按 **Oklch 感知色相**分 11 族（红→橙棕→黄→绿→青→蓝→紫→粉紫→
 *      灰→白→黑）——感知彩度 C*<0.040 判中性（白/灰/黑），棕（深橙，
 *      L*<0.55 且 30°≤h<110°）归「橙棕」，红/橙两档里 L*≥0.78 且 C*≤0.10
 *      且色相在红侧（h<60°）的粉底改判「粉紫」。
 *   ② 名讳层：名字里最后一个颜色词就是它自己的族声明（中文传统色取最后一个
 *      颜色名词，英文取最后一个独立颜色词），与感知层冲突时以声明为准——
 *      棕 vs 红、紫 vs 粉紫这两族本来就分不开（CSS purple 与 magenta 的色相角
 *      都是 328.4°），靠的是名字不是色相；暗色与低彩度时色相角不稳，也靠名字
 *      兜底。近中性色（C*<0.040）不校正，仍按感知层归灰/白/黑。
 * 分组键与 UI 的「色系」筛选完全一致——感知层按 Oklch 切（HSL 的色相角在
 * 低明度/低彩度时会漂移，饱和度也不是感知量，见 01-color-science.js 的注释），
 * 名讳层与感知层同源一份表（不是两套各写一份的分组）。
 *
 * 改完请跑：
 *   python tools/build_data.py --check        # HEX 合法性 / 与官方数据一致
 *   python tools/build_palettes.py --check    # 色板库 / 色阶 / 场景引用
 *   python tools/check_hue_families.py        # 分组键与色系判据三方一致
 *
 * 格式：const DATA = <JSON>;，缩进 1 空格、一个色值一行。
 * 这么排是为了让 git diff 能看出「改了哪几个色」——整份数据挤在一行的话，
 * 任何改动都显示成「1 行替换 1 行」，diff 与 blame 都失去意义。
 *
 * 行尾：本文件刻意用 CRLF（.gitattributes 里标了 `-text`），
 * 按字节替换它时不会整文件 diff；tools/data_format.py 的 write()
 * 会沿用目标文件现状的行尾，换台机器重建也不会翻成 LF。
 *
 * 许可：随仓库按 MIT 发布（见 LICENSE）。色值来自第三方来源，
 * 上游各自的许可证继续有效——出处见 README「数据来源与核对」。 */
"""

# 读：允许文件头注释在前面
_LOAD_RE = re.compile(r"^(?:\s*/\*.*?\*/\s*)?const DATA = (.*);\s*$", re.S)


def load(text: str):
    """读 data.js 的原文 → (数据字典, 原文)。格式不符时抛 ValueError。

    注意：重复的 JSON 键在这里**拒收**（不让 json.loads 静默取最后一个）：
    重复键 = 那一段数据被覆盖 = 重建脚本写回时**真的把它删掉**了。
    """
    data, dups = _parse(text)
    if dups:
        raise ValueError(
            "data.js 有重复的 JSON 键：%s（同名键后者覆盖前者，"
            "那一段数据会被静默覆盖；重建脚本写回时就真的把它删掉了）"
            % "、".join(dups[:5])
        )
    return data, text


class _DupDict(dict):
    """带「同名键」记录的 dict。

    JSON 里同名键**后出现的覆盖先出现的**，json.loads 与浏览器的 JSON.parse
    都是这个行为且**不报任何错**——一处手滑就能让某段数据凭空消失。
    这里把重复的键记下来，供 build_data.py --check 报出来。
    """

    def __init__(self, pairs):
        super().__init__(pairs)
        seen = set()
        dups = []
        for k, _ in pairs:
            if k in seen:
                dups.append(k)
            seen.add(k)
        self.dups = dups


def _parse(text: str):
    """data.js 原文 → (数据字典, 重复键列表)。只解析一遍。

    解析时用 _DupDict 兜住「同名键」：json.loads 默认保留最后一个、
    静默丢掉前面的那份——这里要把那份的路径记下来。"""
    m = _LOAD_RE.match(text)
    if not m:
        raise ValueError(
            "data.js 格式不符：应为「文件头注释（可选）+ const DATA = <JSON>;」"
        )
    data = json.loads(m.group(1), object_pairs_hook=_DupDict)
    out = []

    def walk(node, path):
        if isinstance(node, _DupDict):
            for k in node.dups:
                out.append("%s.%s" % (path, k))
            for k, v in node.items():
                walk(v, "%s.%s" % (path, k))
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, "%s[%d]" % (path, i))

    walk(data, "DATA")
    return data, out


def dump(data: dict) -> str:
    """数据字典 → data.js 的完整文本（含文件头注释）。

    注意：**行尾一律是 LF**——落盘时的行尾由 write() 按目标文件现状决定
    （见 detect_newline）。
    """
    body = json.dumps(data, ensure_ascii=False, indent=1)
    return HEADER + "const DATA = " + body + ";\n"


def detect_newline(path: Path) -> str:
    """目标文件现在用哪种行尾：CRLF 还是 LF。

    注意：write_text() 的 newline 默认是 None，即**跟随操作系统**
    （Windows 写 CRLF、Linux/macOS 写 LF）。data.js 整份是 CRLF，
    .gitattributes 里给它标了 `-text`，行尾是**文件自己的属性**——
    翻成 LF 会让整份文件在 git diff 里显示成一次改动。
    规则：文件已存在就沿用它自己的行尾，不存在才用 LF。
    """
    try:
        raw = path.read_bytes()
    except OSError:
        return "\n"
    if not raw:
        return "\n"
    return "\r\n" if b"\r\n" in raw else "\n"


def write(path: Path, data: dict) -> int:
    """写回 data.js，返回新文件字节数。

    行尾沿用目标文件现状（见 detect_newline），不随操作系统变——
    否则换台机器重建一次数据就变成整文件 diff。

    写入是**原子的**：先写同目录下的临时文件，再 os.replace 换名。
    直接往目标文件上写会先截断再逐块写，中途断电 / 进程被杀 / 磁盘满，
    留在盘上的是一个**截断的 data.js**（282 KB 的站内唯一数据源）；
    原子替换把那个窗口关掉：要么还是旧文件，要么已经是新文件。
    注意：临时文件必须与目标**同目录**——跨目录的 os.replace 不是原子操作，
    且在 Windows 上还会因「目标正被占用」而失败。
    """
    text = dump(data)
    nl = detect_newline(path)
    if nl != "\n":
        text = text.replace("\r\n", "\n").replace("\n", nl)
    raw = text.encode("utf-8")
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    try:
        with open(tmp, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        # 失败时别把临时文件留在盘上（下次跑会以为它是正经数据文件）
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass
        raise
    return len(raw)
