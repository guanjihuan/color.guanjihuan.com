#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""端到端测试共用的断言助手、等待助手与收尾。

**为什么要有这个文件**：断言的**判据**、输出的**格式**、失败的**清单**、
等待的**口径**、收尾的**退出码**——这些每一件都只该有一处真值。
抄成几份，迟早漂：改了一处的输出格式（多一个前缀、换一种分隔符），
另外几处没跟上，于是同一个仓库里几份测试报告长得不一样；而「失败清单」
各存各的，一份跑挂了要翻三处才知道挂了哪些。

与 `data_format.py`（data.js 的读写格式）、`color_math.py`（sRGB 色彩数学）
同一思路：**同一件事只有一处真值**。

用法：
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from assert_util import FAILS as fails, check, report, settle  # noqa: E402

⚠ 本模块是**库**，不是守门脚本：`tools/check_consistency.py` 里有一份显式的
分类名单（TOOL_LIBS / TOOL_MANUAL），库与生成器不查登记，
其余每个脚本都必须登记进检查清单——新脚本若忘了登记，那条核对会报出来。
"""
import sys


# 失败清单：模块级共享（各冒烟脚本把它当成自己的 `fails` 用）
FAILS = []


def check(name, cond, extra=""):
    """记一条断言：✓ / ✗ + 名称；失败时把名称收进失败清单。

    extra 只在**失败**时打印（成功时打印括号里的解释纯属噪音）。
    返回布尔值（条件本身），需要按结果分支的调用点可以直接用。
    """
    mark = "✓" if cond else "✗"
    print(f"{mark} {name}" + (f"  [{extra}]" if extra and not cond else ""))
    if not cond:
        FAILS.append(name)
    return bool(cond)


# ---------------------------------------------------------------- 等待

# 全套端到端有 260 多秒**纯粹睡在 wait_for_timeout 上**——每次交互后
# 固定睡 300～900ms，理由是「等页面反应过来」。但站点的交互是同步的：
# click 的处理函数返回时 DOM 已经改好，断言读的是 DOM，不是像素。

# 于是「等两帧」就够用，比睡 700ms 快一个数量级；真正需要额外等待的场合
# （PNG 导出、图片加载、hash 的 400ms 防抖）仍然显式写 wait_for_timeout，
# 并在旁边写明为什么——那种地方不能用帧数代替。
_SETTLE_JS = """(n) => new Promise(res => {
  let done = false;
  const fin = () => { if (!done) { done = true; res(); } };
  setTimeout(fin, 80);                      // 后台页 rAF 可能不触发，兜个底
  let k = n;
  const tick = () => (k-- > 0) ? requestAnimationFrame(tick) : fin();
  requestAnimationFrame(tick);
})"""


def settle(page, frames=2):
    """等页面把当前这一帧画完（连着两次 requestAnimationFrame）。

    替代固定 sleep：站点的 DOM 更新是同步的，等两帧足以让渲染跟上，
    却又不会把整套端到端拖慢几百秒。
    """
    page.evaluate(_SETTLE_JS, frames)


# 搜索框是**防抖**的：输入停下来 250ms 之后才真的去搜（assets/js/09-shell.js
# 的 searchTimer）。所以「填完词」不等于「结果已经变了」——等两帧不够，
# 得等过那个防抖。这一条是站里唯一会给输入加防抖的地方。
SEARCH_BOX = "#curSearch"


def search(page, kw, box=SEARCH_BOX):
    """往搜索框填词，并等过它 250ms 的防抖（留 150ms 余量抗抖动）。"""
    page.fill(box, kw)
    page.wait_for_timeout(400)


def wait_hash(page, ms=600):
    """等 hash 写完——分面 / 排序改动走的是 400ms 防抖的 writeHash。

    直接读 location.hash 的断言要用它，否则读到的是上一屏的旧值。
    """
    page.wait_for_timeout(ms)


def wait_scroll_idle(page, quiet=250, timeout=4000):
    """等页面彻底不再滚动，再去开复制菜单。

    站里的复制菜单挂在 window 的 scroll 监听上——**滚一下菜单就自己关**
    （这是有意的：菜单是浮层，页面一动就该收）。而浏览器的 scroll 事件是
    **异步投递**的：上一次动作引来的那一下滚动，可能落在开菜单之后的下一帧，
    于是「刚开好的菜单」被自己关掉——测试偶发红，且与被测行为无关。

    所以开菜单前先等滚动停下来：静默 quiet 毫秒内没有新的 scroll 事件才算完。
    """
    page.evaluate("""() => {
      if (!window.__scrollWatched) {
        window.__scrollWatched = true;
        window.__scrollSeen = 0;
        window.addEventListener('scroll', () => { window.__scrollSeen++; }, true);
      }
    }""")
    waited = 0
    last = -1
    while waited < timeout:
        n = page.evaluate("() => window.__scrollSeen || 0")
        if n == last:
            return          # 这一轮没有新的 scroll 事件 → 滚停了
        last = n
        page.wait_for_timeout(quiet)
        waited += quiet


# hashchange 是**异步投递**的：改完 location.hash 立刻读状态，读到的可能是处理前
# 的旧值——「等两帧」也不保证事件已经派发出去。这类断言偶发红，更糟的是**反向的**：
# 一条「hash 不该改变状态」的断言，因为事件还没派发，读到的还是旧状态，于是**假通过**。

# 办法：改 hash 之前先在页面里挂一个计数器，等它真的被触发过再读状态。
# 判据是「事件有没有派发」，不是「等了多久」。
_HASH_GO_JS = """(h) => {
  if (!window.__hcWatched) {
    window.__hcWatched = true;
    window.__hcCount = 0;
    window.addEventListener('hashchange', () => { window.__hcCount++; });
  }
  const target = h ? ('#' + h.replace(/^#/, '')) : '';
  const same = (location.hash || '') === target;
  window.__hcWant = window.__hcCount + (same ? 0 : 1);
  location.hash = h;
}"""


def goto_hash(page, h, timeout=3000):
    """在页面里改 hash，并等站点的 hashchange 处理完。

    等不到（页面压根没派发 hashchange）不抛异常：那属于被测行为异常，
    交给后面的断言去报——这里只负责把「读到的状态是处理后的」这件事坐实。
    """
    page.evaluate(_HASH_GO_JS, h)
    try:
        page.wait_for_function("() => window.__hcCount >= window.__hcWant",
                               timeout=timeout)
    except Exception:
        pass
    settle(page)


def report():
    """打印失败清单并决定退出码（各册的收尾都调它，格式只此一份）。"""
    print()
    if FAILS:
        print(f"✗ {len(FAILS)} 项失败：" + "、".join(FAILS))
        sys.exit(1)
    print("全部通过")
