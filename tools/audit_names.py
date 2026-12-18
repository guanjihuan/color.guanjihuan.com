"""审计：把「标签与数字在文本层黏成一段」的写法全站揪出来。

筛选面板的计数徽标（`.fc`）直接拼在按钮文字后面——
「CSS / X11」+「148」=「CSS / X11148」，读屏念出来是一串分不开的字符。
这个错法不止一处：结果区抬头、条件条 chip、浮层分组名都可能把数字接在名字上。
人眼看不出来（视觉上有间距/底色），但**复制文本**与**读屏**会拿到那串连写的。

审计口径（四路）：
1. **浏览器实测**：读每个可交互控件的**可及名**（aria-label 或内容），
   查三种毛病：名字与数字连写 / 完全没有名字 / aria-labelledby 指向不存在的 id；
2. **可见文字与可及名是否一致**：可见是「CSS 命名色 148」、可及名却是别的名字，
   两处说的不是一回事（WCAG 2.5.3 要求可及名包含可见文字）；
3. **静态扫描**：源码里写死的「名字 + 数字」；
4. **旧名残留**：来源名改了以后，源码里是否还有旧写法漏网。

**扫到零个控件 = 没扫到**（浮层没打开、选择器写错……）——
这种情况必须**报错**而不是报「通过」：一个扫不到东西的检查等于没有检查。
每一路都记下**实际扫过的控件数**，为零即判失败。

用法：python tools/audit_names.py [--url URL] [--strict]

`--strict`：取不到浏览器（缺 playwright / 缺 chromium）即判不通过。
CI 里必须带上这个开关，否则浏览器那一段会被静默跳过、作业照样绿灯。
（与 check_vision.py --strict / check_hue_families.py --strict 同一套办法。）
"""
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = "file:///" + os.path.join(ROOT, "index.html").replace("\\", "/")

# Windows 控制台默认 GBK，印不出 ✓ / ✗ —— 与其它工具脚本同一套处理
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

# 一页里要扫的面：三个内容类型 × 各自的浮层。
# 浮层里的按钮是动态生成的，不开浮层就扫不到——所以浮层必须逐个打开、逐个关。
FACES = [
    ("pal", None), ("ramp", None), ("color", None),
    ("pal", "相似色浮层"), ("color", "相似色浮层"), ("ramp", "近似色浮层"),
    ("pal", "取色浮层"), ("color", "取色浮层"),
]


def scan_dom():
    """静态扫描：找出「文字 + 数字」直接连写的字面量。"""
    problems = []
    for dirpath, _dirs, files in os.walk(ROOT):
        if any(p in dirpath for p in (".git", "node_modules", "tools")):
            continue
        for fn in files:
            if not fn.endswith((".html", ".js")):
                continue
            path = os.path.join(dirpath, fn)
            try:
                text = io.open(path, encoding="utf-8").read()
            except UnicodeDecodeError:
                continue
            rel = os.path.relpath(path, ROOT)
            for m in re.finditer(r"['\"]([^'\"\n]{2,30}?)(\d{2,})['\"]", text):
                label, num = m.group(1), m.group(2)
                if label.endswith(("（", "(", " ", "：", ":", "·", "／", "/", "「")):
                    continue
                # 十六进制色值（#1F77B4 或裸的 800000）不是「名字 + 数字」
                if label.startswith("#") or label.endswith("#"):
                    continue
                if re.fullmatch(r"[0-9A-Fa-f]{6}", label + num):
                    continue
                if re.search(r"[A-Za-z]$", label):
                    # 英文单词 + 数字：CSS4 / xkcd99 这类，正常
                    continue
                # 「9-10」这类区间写法是档位名的一部分，不是黏写
                if "-" in label or "–" in label:
                    continue
                problems.append((rel, text[:m.start()].count("\n") + 1, label + num))
    return problems


def scan_runtime(page, scope=None):
    """浏览器实测。返回 (问题列表, 实际扫过的控件数)。

    控件数必须一并报出来：扫到 0 个说明这一面根本没打开或选择器写错了，
    那种情况不能算「通过」。
    """
    res = page.evaluate("""(scope) => {
      const out = [];
      const sel = 'button, a[href], input, select, textarea, [role=radio], [role=switch]';
      const all = document.querySelectorAll(sel);
      /* 「扫到 0 个控件 = 失败」这个守卫按**作用域**（浮层内部）数，
         并单独报「作用域是不是开着」——开着才谈得上「扫过了」。
         数全文档的控件时浮层没开成也有几百个，失败就报不出来。 */
      const scopeEl = scope ? document.querySelector(scope) : null;
      const opened = scope ? !!(scopeEl && !scopeEl.hidden) : true;
      const scoped = scope ? document.querySelectorAll(scope + ' ' + sel) : all;
      // 数字徽标的数字是**计数**，与名字之间必须有分隔；
      // 但色板名本身也可能以数字结尾（ColorBrewer Set1 / seaborn · deep6），
      // 那种数字是名字的一部分、不是计数——所以只查**带 .fc 计数徽标**的按钮。
      const isCountBadge = el => !!el.querySelector('.fc');
      for (const el of all) {
        const al = el.getAttribute('aria-label');
        const lb = el.getAttribute('aria-labelledby');
        const name = (al && al.trim()) ? al.trim()
                   : (lb ? '' : (el.textContent || '').replace(/\\s+/g, ' ').trim());
        const visible = (el.textContent || '').replace(/\\s+/g, ' ').trim();
        // ① 计数徽标的数字与按钮名黏成一串（中间没有分隔符）＝ 读屏分不开边界
        if (isCountBadge(el)) {
          const fc = el.querySelector('.fc');
          const num = (fc.textContent || '').trim();
          const label = (el.textContent || '').replace(/\\s+/g, ' ').trim().slice(0, -num.length).trim();
          // 名字应以非数字结尾（去掉计数徽标后），而可及名里两者之间要有分隔
          const glued = label && num && name === label + num;
          if (glued) {
            out.push({kind: '黏写', name, visible, tag: el.tagName,
                      id: el.id || '', cls: String(el.className || '').slice(0, 40)});
          }
        }
        // ② 完全没有可及名（读屏只会念出「按钮」）
        if (!name && !lb) {
          out.push({kind: '缺名', name: '(空)', visible, tag: el.tagName,
                    id: el.id || '', cls: String(el.className || '').slice(0, 40)});
        }
        // ③ aria-labelledby 指向不存在的 id（名字会整个丢掉）
        if (lb) {
          for (const id of lb.trim().split(/\\s+/)) {
            if (id && !document.getElementById(id)) {
              out.push({kind: '悬空 labelledby', name: lb, visible, tag: el.tagName,
                        id: el.id || '', cls: String(el.className || '').slice(0, 40)});
            }
          }
        }
        // ④ 计数徽标的数字必须在可及名里念得出来（WCAG 2.5.3）：
        //    可见的「名称 + 148」，可及名不能只念「CSS 命名色」把数字丢了。
        //    只查带 .fc 的按钮——图标按钮（可见「≋」）本来就没有数字可对。
        if (isCountBadge(el) && name) {
          const num = (el.querySelector('.fc').textContent || '').trim();
          if (num && !name.includes(num)) {
            out.push({kind: '计数不在可及名里', name, visible, tag: el.tagName,
                      id: el.id || '', cls: String(el.className || '').slice(0, 40)});
          }
        }
      }
      return {out, n: scoped.length, opened: opened};
    }""", scope)
    return res["out"], res["n"], res["opened"]


def scan_dup_ids(page):
    return page.evaluate("""() => {
      const seen = {}, dup = [];
      for (const el of document.querySelectorAll('[id]')) {
        if (seen[el.id]) dup.push(el.id);
        seen[el.id] = 1;
      }
      return dup;
    }""")


# 浮层名 → 容器选择器：扫「浮层里的控件」时按它取作用域
FACE_SCOPE = {"相似色浮层": "#simWrap", "近似色浮层": "#simWrap", "取色浮层": "#pickWrap"}


def open_face(page, face):
    """把浮层打开（关着就扫不到里面**动态生成**的控件）。

    注意：这里**不吞异常**——浮层没开成时后面照样打「✓ 无黏写」，
    所以让异常带出来，由调用方判失败。"""
    if face in ("相似色浮层", "近似色浮层"):
        page.evaluate("() => openSimilar('#FF6B6B', '')")
    elif face == "取色浮层":
        page.evaluate("() => openPick()")
    page.wait_for_timeout(700)


def close_face(page):
    page.evaluate("""() => {
      try { if (typeof closePick === 'function') closePick(); } catch (e) {}
      try { if (typeof closeSimilar === 'function') closeSimilar(); } catch (e) {}
    }""")
    page.wait_for_timeout(350)


def _blank_comments(text):
    """把注释内容抹成空格（**换行保留**，行号不变）。

    为什么：这一段扫的是「源码里还有没有旧名」，而**说明旧名的地方**也是源码——
    注释里写着「数字与按钮名会粘成一段（「CSS / X11」+「148」）」是在讲那个坑，
    不是在用旧名。用关键词白名单放行是脆的（改个措辞就误报），
    而「是不是注释」是确定的——所以先把注释抹掉再扫：注释里的旧名一律放过，
    **代码里**的旧名（显示名、别名表的值…）照报不误。"""
    def blank(m):
        return re.sub(r"[^\n]", " ", m.group(0))
    out = re.sub(r"/\*.*?\*/", blank, text, flags=re.S)
    out = re.sub(r"(?<!:)//[^\n]*", blank, out)
    return out


def main():
    args = sys.argv[1:]
    url = URL
    strict = False
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--url" and i + 1 < len(args):
            url = args[i + 1]
            i += 1
        elif a == "--strict":
            strict = True
        i += 1

    bad = []
    covered = 0
    dups = []
    zero_faces = []

    print("=== 1. 浏览器实测：可交互控件的可及名 ===")
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            page = b.new_page(viewport={"width": 1440, "height": 900})
            page.goto(url)
            page.wait_for_timeout(1200)
            for tab, face in FACES:
                page.evaluate("(t) => setContent(t)", tab)
                page.wait_for_timeout(700)
                if face:
                    open_face(page, face)
                scope = FACE_SCOPE.get(face) if face else None
                rows, n, opened = scan_runtime(page, scope)
                label = tab + ("/" + face if face else "")
                covered += n
                print("    · %-22s 扫到 %4d 个控件，%d 处问题" % (label, n, len(rows)))
                if n == 0 or not opened:
                    # 浮层没开成 / 里面一个控件都没有 = 这一面**根本没被扫到**，
                    # 不能算「通过」（扫不到东西的检查等于没有检查）
                    zero_faces.append(label + ("（浮层未打开）" if not opened else "（浮层内无控件）"))
                for r in rows:
                    r["face"] = label
                    bad.append(r)
                for d in scan_dup_ids(page):
                    dups.append((label, d))
                if face:
                    close_face(page)
            b.close()
    except ImportError:
        print("  （无 playwright，跳过浏览器实测）")
        # --strict：浏览器那一段没做成 = 这一路检查没做成，不能算通过。
        zero_faces = ["(无 playwright)"] if strict else []
    except Exception as e:
        # 装了 playwright 但浏览器起不来（没跑 `playwright install chromium`）：
        # 这不是「跳过」，是**检查没做成**——--strict 下必须判不通过。
        print("  ✗ 浏览器实测失败：%s" % e)
        zero_faces = ["(浏览器不可用：%s)" % e]

    for r in bad:
        print("  ✗ [%s] %s %s «%s»（可见「%s」）"
              % (r["face"], r["kind"], (r["id"] or r["cls"])[:40], r["name"], r.get("visible", "")))
    if not bad:
        print("  ✓ 无黏写 / 无缺名 / 无悬空 labelledby / 可见数字都在可及名里")
    if zero_faces:
        print("  ✗ 扫到 0 个控件的面（= 没扫到，不算通过）：%s" % "、".join(zero_faces))
    if dups:
        print("  ✗ 重复 id：%s" % ", ".join(sorted(set(d for _f, d in dups))[:10]))
    else:
        print("  ✓ 无重复 id")
    print("    （共扫过 %d 个控件）" % covered)

    print()
    print("=== 2. 静态扫描：源码里写死的「名字 + 数字」 ===")
    probs = scan_dom()
    for rel, line, s in probs[:40]:
        print("  ✗ %s:%d  «%s»" % (rel, line, s))
    if not probs:
        print("  ✓ 无")

    print()
    print("=== 3. 源码里是否还有旧的来源名 ===")
    stale = []
    for dirpath, _dirs, files in os.walk(ROOT):
        if any(p in dirpath for p in (".git", "node_modules")):
            continue
        for fn in files:
            if not fn.endswith((".html", ".js")):
                continue
            path = os.path.join(dirpath, fn)
            try:
                text = io.open(path, encoding="utf-8").read()
            except UnicodeDecodeError:
                continue
            for i, line in enumerate(_blank_comments(text).split("\n"), 1):
                if re.search(r"CSS\s*[·/]?\s*X11", line):
                    # 别名表与说明旧名的地方不算
                    if any(k in line for k in ("COL_SRC_ALIAS", "旧名", "旧显示名", "拼成", "搜「X11」",
                                              "v4.31", "CSS4_COLORS", "css: [")):
                        continue
                    stale.append((os.path.relpath(path, ROOT), i, line.strip()[:90]))
    for rel, line, s in stale:
        print("  ✗ %s:%d  %s" % (rel, line, s))
    if not stale:
        print("  ✓ 无")

    failed = bool(bad or zero_faces or dups or probs or stale)
    print()
    if failed:
        print("✗ 命名审计未通过")
        return 1
    print("✓ 命名审计通过：无黏写、无缺名、无重复 id、无旧名残留")
    return 0


if __name__ == "__main__":
    sys.exit(main())
