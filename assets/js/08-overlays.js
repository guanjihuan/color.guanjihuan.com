/* 五个 aria-modal 浮层：焦点圈闭/归还（overlayOpen/overlayClose）、近似色查找、
   全屏放大预览（含 SVG→PNG 下载）、图片取色（median-cut → 反查）、关于 */

/* ===== 全库命名色池（近似色查找用） =====
   「查近似色」浮层与「图片取色」的结果区都要拿全库 1623 个命名色去比 ΔE。色池是
   **静态**的（只随 data.js 变），缓存在模块级只建一次，Lab 一并算好，比色直接用
   deltaE2000Lab——现算的话同一个色会被重复转换近万次。池里存来源代号，显示名由调用方映射。 */
let _simPool = null;
function simPool() {
  if (_simPool) return _simPool;
  const list = [];
  Object.values(DATA.zhongguose).forEach(arr => arr.forEach(it => list.push({ n: it.name, h: it.hex, src: 'trad' })));
  DATA.css.forEach(it => list.push({ n: it.name, h: it.hex, src: 'css' }));
  Object.values(DATA.xkcd).forEach(arr => arr.forEach(it => list.push({ n: it.name, h: it.hex, src: 'xkcd' })));
  _simPool = { list: list, lab: list.map(it => hexToLab(it.h)) };
  return _simPool;
}

/* 色板侧的同款缓存：PAL_INDEX 里每张色板的归一色值、排序签名与 Lab。
   取色结果区每次都重算 normHexes(p.colors) 与签名，再在 fit / cover 两个方向上
   把每个色与每个主色比一次 ΔE——不缓存就得每次重算 Lab。 */
let _palLabCache = null;
function palLabCache() {
  if (_palLabCache) return _palLabCache;
  _palLabCache = new Map();
  PAL_INDEX.forEach(p => {
    const pcs = normHexes(p.colors);
    _palLabCache.set(p.name, {
      pcs: pcs,
      sig: pcs.slice().sort().join(','),
      lab: pcs.map(c => hexToLab(c))
    });
  });
  return _palLabCache;
}
/* ===== 浮层焦点管理 =====
   五个浮层（近似色 / 全屏预览 / 导入收藏 / 图片取色 / 关于）都是 aria-modal 弹窗。两个键盘坑：
   1) 关闭后焦点掉回 <body>，Tab 又从头开始跑 —— 关闭时把焦点还给触发元素；
   2) Tab 能跑到浮层背后的页面上去 —— 把 Tab / Shift+Tab 限制在浮层内环绕。 */
const OVERLAY_SEL = ['#simWrap', '#zoomWrap', '#impWrap', '#pickWrap', '#aboutWrap'];
/* 浮层可以叠加（图片取色里再开「近似色」），焦点归还必须**按层**来：
   用栈——每开一层压一个触发元素，关一层弹一个；
   栈里还有浮层开着 → 焦点交给下面那一层，最后一层关闭才还给页面里的触发元素。 */
const overlayStack = [];
/* 浮层的层叠顺序按**打开次序**排：后开的压在上面。
   每开一层就把 z-index 按深度重排一次——CSS 里写死的 z-index 会让同值的
   浮层靠 DOM 顺序叠放，遮罩盖住上层的弹窗（弹窗开着却看不见，Esc 也关错层）。 */
const overlayOrder = [];
const OVERLAY_Z_BASE = 84;   // 高于 --z-modal(80)，低于 --z-menu(92) 与 --z-toast(99)
function restackOverlays() {
  overlayOrder.forEach((w, i) => {
    if (w && w.style) w.style.zIndex = String(OVERLAY_Z_BASE + i);
  });
}
let lastPointerTarget = null;
document.addEventListener('pointerdown', e => { lastPointerTarget = e.target; }, true);
/* 当前可见的浮层（按 DOM 顺序）。
   注意：「哪一层在最上面」不等于数组里的第一个——OVERLAY_SEL 的顺序与层叠顺序无关，
   按数组顺序取会拿到**下层**的浮层，Tab 被圈在下面那一层里。 */
function openOverlays() {
  return OVERLAY_SEL.map(s => $(s)).filter(w => w && !w.hidden);
}
/* 最上面那一层：按实际 computed z-index 取最大；同 z-index 时取 DOM 靠后的
   （同为 .simwrap 的三层靠 DOM 顺序叠放，后者在上面）。 */
function topmostOverlay() {
  const list = openOverlays();
  if (!list.length) return null;
  const z = w => {
    const v = parseInt(getComputedStyle(w).zIndex, 10);
    return isNaN(v) ? 0 : v;
  };
  return list.reduce((best, w) => (z(w) >= z(best) ? w : best), list[0]);
}
/* 开一层浮层：记下触发元素（关时归还焦点）+ 记下打开次序（决定谁压谁）。同一浮层
   **重复打开**时不要多压一项（栈要跟「实际开着的浮层数」一一对应）：多压一项会让关闭时
   pop 掉一个浮层内部的触发元素，焦点丢到 <body>。触发元素看**当前焦点落在哪**来定。 */
function overlayOpen(wrap) {
  const ae = document.activeElement;
  const i = wrap ? overlayOrder.indexOf(wrap) : -1;
  if (i >= 0) {
    if (ae && ae !== document.body && !wrap.contains(ae)) {
      overlayStack[i] = ae;
    }
    restackOverlays();
    return;
  }
  const trig = (ae && ae !== document.body) ? ae : lastPointerTarget;
  overlayStack.push(trig || null);
  overlayOrder.push(wrap || null);
  restackOverlays();
  lockPageScroll();
}
/* 模态浮层开着时锁住背景滚动：遮罩是 position:fixed; inset:0，但**不是**滚动容器，
   滚轮落在遮罩空白处时事件冒泡到文档、背景照常滚，而焦点被圈在浮层里。滚动条消失
   会带来内容横向跳一下，用 body 的 padding-right 补回它占的宽度。 */
function lockPageScroll() {
  if (document.body.classList.contains('modal-open')) return;
  const sbw = window.innerWidth - document.documentElement.clientWidth;
  document.body.style.paddingRight = sbw > 0 ? sbw + 'px' : '';
  document.body.classList.add('modal-open');
}
function unlockPageScroll() {
  if (!document.body.classList.contains('modal-open')) return;
  document.body.classList.remove('modal-open');
  document.body.style.paddingRight = '';
}
/* 关一层：先把它从打开次序里摘掉，剩下的按原次序重排（谁在下面谁在上面不变）。
   触发元素按**同一索引**从栈里摘，而不是无条件 pop 栈尾——
   一旦不是按层叠顺序关闭，按索引摘才不会还错焦点。 */
function overlayClose(wrap) {
  const idx = wrap ? overlayOrder.lastIndexOf(wrap) : overlayOrder.length - 1;
  let trig = null;
  if (idx >= 0) {
    overlayOrder.splice(idx, 1);
    trig = overlayStack[idx] || null;
    overlayStack.splice(idx, 1);
  } else if (!wrap) {
    /* 无参调用（关最上层）而栈是空的：两张表同步摘掉，nothing to close。 */
    trig = overlayStack.pop() || null;
    overlayOrder.pop();
  } else {
    /* 兜底分支：**传了 wrap，但它不在打开次序里**（理论上不会发生）。不动任何数组，
       只记一条告警——pop 栈尾会弹掉**另一层**还开着的浮层的 z-index 槽位与触发元素，
       之后关它时焦点掉回 <body>，body.modal-open 也可能解不掉（滚动被锁死）。 */
    console.warn('[overlays] 关闭一个未登记的浮层', wrap);
    return;
  }
  restackOverlays();
  const stillOpen = openOverlays().length > 0;
  if (!stillOpen) unlockPageScroll();
  // 下面还有浮层开着：焦点必须留在**那一层内部**。
  // 注意不能用「下层浮层的触发元素」——它在背景页面上（例：#pickBtn），
  // 把焦点送回去等于落到还开着的 aria-modal 背后。
  if (stillOpen) {
    const lowerWrap = topmostOverlay();
    const target = (trig && lowerWrap && lowerWrap.contains(trig))
      ? trig                                   // 刚才开这一层时焦点所在的位置（在下层里）
      : (lowerWrap ? focusablesIn(lowerWrap)[0] : null);
    if (target) { try { target.focus({ preventScroll: true }); } catch (e) {} }
    return;
  }
  // 最后一层：焦点还给页面里的触发元素
  if (trig && document.contains(trig)) { try { trig.focus({ preventScroll: true }); } catch (e) { trig.focus(); } }
}
function focusablesIn(root) {
  /* 只收**真正在 Tab 序里**的元素：原生可聚焦元素若被显式写成 tabindex="-1"
     （roving 单选组里未选中的那几枚、demoteInnerActions 处理过的内部按钮），
     不该算进「可 Tab 到的序列」——否则关闭浮层时焦点可能被还给一枚这样的按钮。 */
  return Array.from(root.querySelectorAll('a[href]:not([tabindex="-1"]), button:not([disabled]):not([tabindex="-1"]), input:not([disabled]):not([tabindex="-1"]), select:not([tabindex="-1"]), textarea:not([tabindex="-1"]), [tabindex]:not([tabindex="-1"])'))
    .filter(el => el.offsetWidth || el.offsetHeight || el.getClientRects().length);
}
document.addEventListener('keydown', e => {
  if (e.key !== 'Tab') return;
  const wrap = topmostOverlay();   // 圈在最上面那一层，不是数组里的第一个
  if (!wrap) return;
  const items = focusablesIn(wrap);
  if (!items.length) { e.preventDefault(); return; }
  const first = items[0], last = items[items.length - 1];
  const cur = document.activeElement;
  if (!wrap.contains(cur)) { e.preventDefault(); (e.shiftKey ? last : first).focus(); return; }
  if (e.shiftKey && cur === first) { e.preventDefault(); last.focus(); }
  else if (!e.shiftKey && cur === last) { e.preventDefault(); first.focus(); }
}, true);

/* ===== 近似色浮层 ===== */
let simOpen = false;
function closeSimilar() {
  simOpen = false;
  $('#simWrap').hidden = true;
  overlayClose($('#simWrap'));
}
function openSimilar(hex, sourceName) {
  if (!/^#[0-9a-fA-F]{6}$/.test(hex)) return;
  overlayOpen($('#simWrap'));
  /* 浮层压栈之后、hidden=false 之前这段若抛错，就会留下一个「已登记但仍 hidden」的层：
     下次打开会走「已打开」分支、不再压触发元素，焦点归还永久错位。与 07 的 openImport
     同一口径：出错就把这一层正常关掉（弹栈 + 归还焦点），再把错误报给用户。 */
  try {
    simOpen = true;
    $('#simTargetSwatch').style.background = hex;
    $('#simTargetHex').textContent = hex.toUpperCase();
    /* 标题里补上这颗色的名字：只回一个 #8B0000，说不清说的是谁。名字元素在运行时
       插到 HEX 前面（那行是 flex 布局，插进去自带间距）。色板那条路传的是**色板名**
       （查的是首色的近似色），空名字时整段隐藏，标题不变。 */
    let nameEl = document.getElementById('simTargetName');
    if (!nameEl) {
      nameEl = document.createElement('span');
      nameEl.id = 'simTargetName';
      const hexEl = document.getElementById('simTargetHex');
      if (hexEl && hexEl.parentNode) hexEl.parentNode.insertBefore(nameEl, hexEl);
    }
    const nm = String(sourceName || '').trim();
    nameEl.textContent = nm;
    nameEl.hidden = !nm;
    // 全库扫描：传统色 + CSS + xkcd（色池与 Lab 已缓存，见 simPool()）
    const POOL = simPool();
    /* 分组名用**筛选面板那张表**（COL_SRC_LABEL，定义在 07-collections.js）：
       两个浮层各写一张表，改名时漏改一处，同一批色在两个浮层里就顶着两个名字。 */
    const SRC_LABEL = COL_SRC_LABEL;
    const targetLab = hexToLab(hex);
    const targetHex = hex.toUpperCase();
    const scored = [];
    for (let i = 0; i < POOL.list.length; i++) {
      const it = POOL.list[i];
      if (it.h.toUpperCase() === targetHex) continue;
      const d = deltaE2000Lab(targetLab, POOL.lab[i]);
      if (d < 30) scored.push({ d, n: it.n, h: it.h, g: SRC_LABEL[it.src] });
    }
    scored.sort((a, b) => a.d - b.d);
    const top = scored.slice(0, 12);
    const groups = {};
    top.forEach(it => { (groups[it.g] = groups[it.g] || []).push(it); });
    const body = $('#simBody');
    if (!top.length) {
      body.innerHTML = '<div class="sempty">全库中没有 ΔE &lt; 30 的近似色。</div>';
    } else {
      body.innerHTML = Object.entries(groups).map(([g, arr]) =>
        '<h3>' + esc(g) + '</h3><div class="simgrid">' +
        /* 色值与分组名都走 esc()：它们来自 data.js（手工维护段），
           拼进 data-hex 属性与 style 声明前必须转义——style 里能塞
           background-image:url(…)，正是 02-store.js 注释里警惕过的那一类。
           同一段里的色名 it.n 本来就转义了，几个字段不该一个转一个不转。 */
        arr.map(it => '<button class="simitem" data-hex="' + esc(it.h) + '" title="左键预览明度阶 · 右键复制">' +
          '<i style="background:' + esc(it.h) + '"></i>' +
          '<span class="si"><span class="n">' + esc(it.n) + '</span>' +
          '<span class="d">' + esc(it.h.toUpperCase()) + ' · ΔE ' + it.d.toFixed(1) + '</span></span></button>').join('') +
        '</div>').join('');
    }
    $('#simWrap').hidden = false;
    /* 重新打开时把浮层内的滚动位置归零：.simpop 是可滚动容器（overflow-y:auto），
       上一轮翻到第 12 条留下的偏移会留在这儿——换个色再打开浮层停在中段。 */
    const simBody = $('#simBody');
    if (simBody) simBody.scrollTop = 0;
    $('#simClose').focus();
  } catch (e) {
    closeSimilar();
    toast('近似色浮层打开失败：' + ((e && e.message) || '未知错误'), 'err');
  }
}
bindOn('#simClose', 'click', closeSimilar);
bindOn('#simWrap', 'click', e => { if (e.target === e.currentTarget) closeSimilar(); });
bindOn('#simBody', 'click', e => {
  const it = e.target.closest('.simitem');
  // 左键 = 预览它的明度阶；右键 = 复制菜单
  /* 左键预览必须有可见反馈：预览改的是右侧预览面板，而近似色浮层的遮罩
     （position:fixed; inset:0）盖住整个视口，面板在遮罩后面看不见。给一条 toast
     说明预览了哪一颗，并把近似色浮层关掉——关掉后预览面板露出来；只关这一层，不越层。 */
  if (!it) return;
  const hex = it.dataset.hex;
  if (!colorLeftClick(hex, '')) return;
  const nm = (it.querySelector('.n') && it.querySelector('.n').textContent) || hex;
  toast('已预览 ' + nm + ' 的明度阶');
  if (topmostOverlay() === $('#simWrap')) closeSimilar();
});

/* ===== 全屏放大预览浮层（点主图右上 ⤢ 打开） ===== */
let zoomOpen = false;
/* SVG 序列化 → 3x canvas → PNG 下载（白底，方便直接贴进文稿） */
function downloadSvgPng(svgEl, filename) {
  const W = 330, H = 185, SCALE = 3;
  /* SVG 只有 viewBox、没有 width/height → 浏览器按默认 300×150 给位图，
     再 drawImage 到 990×555 就是 2:1 拉成 1.78:1——导出的 PNG 是变形的，
     还带白边。序列化时补上固有尺寸，缩放才等比。 */
  let xml = new XMLSerializer().serializeToString(svgEl);
  xml = xml.replace(/<svg\b([^>]*)>/, (m, attrs) =>
    '<svg' + attrs.replace(/\s(?:width|height)="[^"]*"/g, '') +
    ' width="' + W + '" height="' + H + '">');
  /* SVG 自己铺了一层底色（--chart-bg = --card，深色主题下是**深色**），它盖住了 canvas
     里刷的纸白——导出的 PNG 于是是深底，与按钮上「白底」的说明矛盾。把序列化后的
     **第一个 <rect>**（那层底）的 fill 换成纸白：屏幕上的图不动，只有导出的那张是白底。 */
  xml = xml.replace(/(<rect\b[^>]*\bfill=")[^"]*(")/, (m, a, b) => a + paperColor() + b);
  const img = new Image();
  img.onload = () => {
    const cv = document.createElement('canvas');
    cv.width = W * SCALE; cv.height = H * SCALE;
    const ctx = cv.getContext('2d');
    ctx.fillStyle = paperColor();
    ctx.fillRect(0, 0, cv.width, cv.height);
    ctx.drawImage(img, 0, 0, cv.width, cv.height);
    cv.toBlob(blob => {
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = filename;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 3000);
    }, 'image/png');
  };
  img.onerror = () => toast('导出失败：浏览器不支持该 SVG 导出', 'err');
  img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(xml);
}
function renderZoomFigs(name, colors, vc, primary) {
  $('#zoomName').textContent = name;
  // 注意：不能与侧栏放大按钮 #zoomA 重名，否则 $('#zoomA') 命中按钮而非此处
  $('#zoomFigs').innerHTML =
    '<figure><span id="zoomFigA"></span><figcaption>' + esc(chartCaption(primary, (currentPreview().colors || []).length)) +
    /* 图型记在按钮上：导出文件名要用它，而点击处理函数拿不到 renderZoomFigs 的
       形参 primary（它是另一个作用域的局部变量）。
       按钮上的 data-type 与图注、图形是同一份渲染产物，不会与实际图型脱节。 */
    '<button class="dlpng" data-fig="A" data-type="' + esc(primary) + '" title="导出该图为 PNG（3 倍分辨率，白底）">⬇ PNG</button></figcaption></figure>';
  // 种子用 name（与侧栏一致）：多带一个 '#zoom' 会换掉随机数据流，
  // 散点 / 面积 / 饼图在浮层里就变成了另一组数据——「放大」看到的不是被放大的那张图
  $('#zoomFigA').innerHTML = demoSvg(primary, vc, name, currentPreview().kind);
}
bindOn('#zoomFigs', 'click', e => {
  const btn = e.target.closest('.dlpng');
  if (!btn) return;
  e.stopPropagation();   // 不触发浮层的「点击图表关闭」
  const fig = btn.closest('figure');
  const svg = fig.querySelector('svg');
  if (!svg) return;
  const name = $('#zoomName').textContent || 'palette';
  /* 文件名只取图型名：图注里还带「色板 51 色、只画前 8 条」的说明，整句塞进文件名
     会长得离谱（而且含括号与破折号，某些系统不让）。
     图型取按钮上的 data-type（与图注、图形同源）；取不到就回落到预览当前主图型。 */
  const cap = demoLabel[btn.dataset.type] || demoLabel[previewCharts(currentPreview()).primary] || '折线图';
  downloadSvgPng(svg, name + '-' + cap + '.png');
});
function openZoom() {
  const pv = currentPreview();
  const name = pv.name;
  const colors = pv.colors;
  if (!colors || colors.length < 1) return;
  overlayOpen($('#zoomWrap'));
  zoomOpen = true;
  const vc = visColors(colors, state.vision);
  const { primary } = previewCharts(pv);
  $$('#typeToggleB button').forEach(x => {
    const on = x.dataset.v === primary;
    x.classList.toggle('on', on);
  });
  syncRovingTabindex();
  renderZoomFigs(name, colors, vc, primary);
  $('#zoomWrap').hidden = false;
  $('#zoomClose').focus();
}
function closeZoom() {
  zoomOpen = false;
  $('#zoomWrap').hidden = true;
  overlayClose($('#zoomWrap'));
  updateCase();
}
/* 打开：点主图右上 ⤢（#zoomA 按钮）；关闭：点浮层内图表 / 遮罩 / ✕ / Esc
   先判关闭再判打开：侧栏 ⤢ 按钮和浮层图表互不重叠，但 close 优先可保证
   浮层内任何位置（含主图）都不会误触发打开 */
document.addEventListener('click', e => {
  if (e.target.closest('#zoomFigs figure')) { closeZoom(); return; }
  if (e.target.closest('#zoomA')) openZoom();
});
bindOn('#zoomClose', 'click', closeZoom);
bindOn('#zoomWrap', 'click', e => { if (e.target === e.currentTarget) closeZoom(); });
/* 浮层内图型切换：与侧栏同步，整体重绘 */
bindOn('#typeToggleB', 'click', e => {
  const b = e.target.closest('button'); if (!b) return;
  state.chartType = b.dataset.v;
  /* 写盘失败要说话（与侧栏做同一个动作的 05-preview.js 同一套约定）：
     隐私模式 / 配额已满时界面看着生效，刷新后却回退，用户毫无提示。 */
  if (!store.set('pal.chartType', state.chartType)) warnNoStorage();
  $$('#typeToggleB button').forEach(x => {
    const on = x.dataset.v === state.chartType;
    x.classList.toggle('on', on);
  });
  $$('#typeToggle button').forEach(x => {
    const on = x.dataset.v === state.chartType;
    x.classList.toggle('on', on);
  });
  syncRovingTabindex();   // 两处图型条都是单选组
  updateCase();
});

/* ===== 图片取色浮层（上传 / 粘贴 → 中位切分 → 反查） ===== */
let pickOpen = false;
/* 中位切分：像素立方体反复沿最长轴对半切，直到 ≤ 盒数；
   比简单 K-means 快一个量级且无随机性，取「平均色 × 像素占比」正合适 */
function medianCut(pixels, want) {
  if (!pixels.length) return [];
  const boxes = [pixels];
  while (boxes.length < want) {
    // 找含像素最多、且最长边 > 1（可再分）的盒子
    let bi = -1, bestLen = 1;
    boxes.forEach((b, i) => {
      if (b.length < 2) return;
      let mn = [255,255,255], mx = [0,0,0];
      b.forEach(p => { for (let k = 0; k < 3; k++) { if (p[k] < mn[k]) mn[k] = p[k]; if (p[k] > mx[k]) mx[k] = p[k]; } });
      const len = Math.max(mx[0]-mn[0], mx[1]-mn[1], mx[2]-mn[2]);
      if (len > bestLen) { bestLen = len; bi = i; }
    });
    if (bi < 0) break;
    const b = boxes[bi];
    let mn = [255,255,255], mx = [0,0,0];
    b.forEach(p => { for (let k = 0; k < 3; k++) { if (p[k] < mn[k]) mn[k] = p[k]; if (p[k] > mx[k]) mx[k] = p[k]; } });
    const axis = mx[0]-mn[0] >= mx[1]-mn[1] ? (mx[0]-mn[0] >= mx[2]-mn[2] ? 0 : 2) : (mx[1]-mn[1] >= mx[2]-mn[2] ? 1 : 2);
    b.sort((u, v) => u[axis] - v[axis]);
    // 切点取该轴上的最大空隙（而非严格中点）：两类像素数量不等时，
    // 中点会把一大簇切成两半、与小簇混成同一盒（如 192 蓝 + 408 红会切出 300 的紫盒）
    let cut = b.length >> 1, bestGap = -1;
    for (let i = 0; i < b.length - 1; i++) {
      const gap = b[i + 1][axis] - b[i][axis];
      if (gap > bestGap) { bestGap = gap; cut = i + 1; }
    }
    cut = Math.max(1, Math.min(cut, b.length - 1));
    boxes.splice(bi, 1, b.slice(0, cut), b.slice(cut));
  }
  return boxes.map(b => {
    let r = 0, g = 0, bl = 0;
    b.forEach(p => { r += p[0]; g += p[1]; bl += p[2]; });
    const n = b.length || 1;
    return { rgb: [Math.round(r/n), Math.round(g/n), Math.round(bl/n)], count: b.length };
  });
}
function rgbToHex(rgb) {
  // 先取整：小数直接 toString(16) 会得到 '12.8' 这种带点的串，拼出来的 HEX 是坏的
  return '#' + rgb.map(v => Math.round(Math.max(0, Math.min(255, v))).toString(16).padStart(2, '0')).join('').toUpperCase();
}
function openPick() {
  overlayOpen($('#pickWrap'));
  pickOpen = true;
  $('#pickWrap').hidden = false;
  $('#pickResult').hidden = true;
  $('#pickDrop').hidden = false;
  $('#pickClose').focus();
}
function closePick() {
  pickOpen = false;
  $('#pickWrap').hidden = true;
  overlayClose($('#pickWrap'));
}
bindOn('#pickBtn', 'click', openPick);
bindOn('#pickClose', 'click', closePick);
bindOn('#pickWrap', 'click', e => { if (e.target === e.currentTarget) closePick(); });
/* #pickFile 是 #pickDrop 的子节点：input.click() 派发出去的 click 会冒泡回 #pickDrop，
   重新进这个处理器——一次用户点击跑两遍处理器，某些浏览器 / 扩展若再派发一次冒泡
   click 就是无限递归。事件源就是那个 input 时直接跳过（键盘 Enter/Space 也走这条）。 */
bindOn('#pickDrop', 'click', e => {
  if (e.target === $('#pickFile')) return;
  $('#pickFile').click();
});
/* #pickDrop 是 role=button 的 div：Enter/Space 不会原生触发 click，键盘用户按了没反应 */
bindOn('#pickDrop', 'keydown', e => {
  if (e.key !== 'Enter' && e.key !== ' ') return;
  e.preventDefault();
  $('#pickFile').click();
});
bindOn('#pickFile', 'change', e => {
  const f = e.target.files && e.target.files[0];
  if (f) loadPickImage(f);
  e.target.value = '';
});
['dragover', 'dragenter'].forEach(ev => bindOn('#pickDrop', ev, e => {
  e.preventDefault();
  $('#pickDrop').classList.add('drag');
}));
['dragleave', 'drop'].forEach(ev => bindOn('#pickDrop', ev, e => {
  e.preventDefault();
  $('#pickDrop').classList.remove('drag');
}));
bindOn('#pickDrop', 'drop', e => {
  const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
  if (f && f.type.startsWith('image/')) loadPickImage(f);
});
/* 浮层开着时 Ctrl+V 直接粘贴剪贴板里的截图 */
document.addEventListener('paste', e => {
  if ($('#pickWrap').hidden) return;
  const items = e.clipboardData && e.clipboardData.items;
  if (!items) return;
  for (const it of items) {
    if (it.type.startsWith('image/')) {
      // getAsFile() 可能返回 null（部分浏览器对某些剪贴板项不给 File），
      // 直接传下去会 URL.createObjectURL(null) 抛 TypeError，整段粘贴无提示地失败
      const f = it.getAsFile();
      if (!f) { toast('无法读取剪贴板中的图片', 'err'); return; }
      loadPickImage(f);
      e.preventDefault();
      return;
    }
  }
});
function loadPickImage(fileOrBlob) {
  const url = URL.createObjectURL(fileOrBlob);
  const img = new Image();
  img.onload = () => {
    URL.revokeObjectURL(url);
    analyzePickImage(img);
  };
  img.onerror = () => { URL.revokeObjectURL(url); toast('图片读取失败'); };
  img.src = url;
}
function analyzePickImage(img) {
  // 先缩到长边 ≤ 200px 再统计像素：采样足够，速度稳定（<10ms 量级）
  const LONG = 200;
  const scale = Math.min(1, LONG / Math.max(img.naturalWidth, img.naturalHeight));
  const cv = $('#pickCanvas');
  cv.width = Math.max(1, Math.round(img.naturalWidth * scale));
  cv.height = Math.max(1, Math.round(img.naturalHeight * scale));
  const ctx = cv.getContext('2d', { willReadFrequently: true });
  /* 先画到**透明**画布上取像素：铺白底再画会让每个像素的 alpha 都成了 255，下面
     「透明像素跳过」那条判据永远不成立——全透明 PNG（Figma / AI 导出的图标、线稿）
     会被当成一张纯白图，主色报「#FFFFFF 100%」。半透明像素按「贴在白纸上」合成到白底。 */
  ctx.clearRect(0, 0, cv.width, cv.height);
  ctx.drawImage(img, 0, 0, cv.width, cv.height);
  let data;
  try { data = ctx.getImageData(0, 0, cv.width, cv.height).data; }
  catch (err) { toast('无法读取该图片像素', 'err'); return; }
  const pixels = [];
  for (let i = 0; i < data.length; i += 4) {
    const a = data[i + 3];
    if (a < 128) continue;   // 透明像素跳过
    /* 半透明像素合成到白底（与「铺白底再画」等价） */
    const k = a / 255, w = 1 - k;
    pixels.push([
      Math.round(data[i] * k + 255 * w),
      Math.round(data[i + 1] * k + 255 * w),
      Math.round(data[i + 2] * k + 255 * w),
    ]);
  }
  if (!pixels.length) { toast('图片没有可见像素'); return; }
  const total = pixels.length;
  const boxes = medianCut(pixels, 6);
  // 平均色过近（ΔE < 3）的盒合并到占比大的：图里同色被切两半时不再重复占位
  boxes.sort((a, b) => b.count - a.count);
  const kept = [];
  boxes.forEach(b => {
    const hex = rgbToHex(b.rgb);
    const near = kept.find(k => deltaE2000(hex, k.hex) < 3);
    if (near) near.count += b.count;
    else kept.push({ hex, count: b.count });
  });
  kept.forEach(k => { k.pct = k.count / total; });
  renderPickResult(kept);
}
function renderPickResult(kept) {
  $('#pickDrop').hidden = true;
  $('#pickResult').hidden = false;
  // 相近色板的标题带上真实条数：库会长大，写死「272 组」迟早说谎
  const title = $('#pickPalsTitle');
  if (title) title.textContent = '相近色板（全站 ' + PAL_INDEX.length + ' 组）';
  // 占比条（每色一段，宽度按占比）
  $('#pickProp').innerHTML = kept.map(k =>
    '<i style="flex:' + Math.max(k.pct, 0.01) + ';background:' + k.hex + '"></i>').join('');
  // 主色块：左键预览它的明度阶，右键 = 复制菜单
  $('#pickSw').innerHTML = kept.map(k => {
    const pct = Math.round(k.pct * 100);
    /* aria-label：按钮里的可见文字是 <small> 里的 HEX 与占比，
       但读屏读的是无障碍名——没有 aria-label 时它只能拿到一串零散文本。
       这里把「主色 + 占比」写成人话。 */
    return '<button class="psw" data-hex="' + k.hex + '" aria-label="主色 ' + k.hex + '，占 ' + pct + '%（左键预览明度阶，右键复制）" title="左键预览明度阶（占 ' + pct + '%）· 右键复制">' +
      '<i style="background:' + k.hex + '"></i><small>' + k.hex + ' ' + pct + '%</small></button>';
  }).join('');
  /* 近似命名色：每主色取全库最近 1 个，去重后 ≤6 条（色池与 Lab 已缓存，见 simPool）。
     来源标签与筛选面板共用一张表（COL_SRC_LABEL，定义在 07-collections.js）——两个浮层
     各写一张表，改名时漏改一处，同一批色就顶着两个名字。传统色这一档**不挂来源标签**。 */
  const POOL = simPool();
  const SRC_LABEL = Object.assign({}, COL_SRC_LABEL, { trad: '' });
  const named = [];
  kept.forEach(k => {
    const kLab = hexToLab(k.hex);
    let best = null, bestI = -1;
    for (let i = 0; i < POOL.list.length; i++) {
      const d = deltaE2000Lab(kLab, POOL.lab[i]);
      if (!best || d < best.d) { best = { d: d }; bestI = i; }
    }
    if (best && bestI >= 0) {
      const it = POOL.list[bestI];
      if (!named.some(x => x.h === it.h) && best.d < 40)
        named.push({ d: best.d, n: it.n, h: it.h, g: SRC_LABEL[it.src] });
    }
  });
  $('#pickNamed').innerHTML = named.length ? named.map(it =>
    /* 色值与来源标签同样走 esc()（见上面 simBody 那段的同一理由） */
    '<button class="pn" data-hex="' + esc(it.h) + '" title="' + esc(it.n + ' ' + it.h.toUpperCase()) + ' · ΔE ' + it.d.toFixed(1) + '，左键预览明度阶，右键复制">' +
    '<i style="background:' + esc(it.h) + '"></i>' + esc(it.n) +
    (it.g ? '<small>' + esc(it.g) + '</small>' : '') + '</button>').join('')
    : '<span style="font-size:11.5px;color:var(--faint)">图中颜色与命名色库都不太接近。</span>';
  /* 相近色板：在全站 272 组色板里找，取前 3。双向距离：fit = 主色到色板各色的平均
     最近 ΔE（拟合度）；cover = 色板各色到主色的平均最近 ΔE（多余的色要罚分，否则
     26 色的 Alphabet 永远赢）。综合分 = fit + 0.5 × cover；同色集只保留先出现的那套。 */
  const seenSig = new Set();
  const CACHE = palLabCache();
  const keptLab = kept.map(k => hexToLab(k.hex));
  const pals = PAL_INDEX.map(p => {
    const e = CACHE.get(p.name);
    if (!e) return null;
    const pcs = e.pcs, sig = e.sig;
    if (seenSig.has(sig)) return null;
    seenSig.add(sig);
    let fit = 0, cover = 0;
    for (let ki = 0; ki < kept.length; ki++) {
      let best = Infinity;
      for (let ci = 0; ci < pcs.length; ci++) {
        const d = deltaE2000Lab(keptLab[ki], e.lab[ci]);
        if (d < best) best = d;
      }
      fit += best;
    }
    for (let ci = 0; ci < pcs.length; ci++) {
      let best = Infinity;
      for (let ki = 0; ki < kept.length; ki++) {
        const d = deltaE2000Lab(keptLab[ki], e.lab[ci]);
        if (d < best) best = d;
      }
      cover += best;
    }
    fit /= kept.length; cover /= pcs.length;
    return { name: p.name, colors: pcs, fit: fit, score: fit + 0.5 * cover };
  }).filter(Boolean).sort((a, b) => a.score - b.score).slice(0, 3);
  $('#pickPals').innerHTML = pals.map(p =>
    '<button class="pp" data-name="' + esc(p.name) + '" title="综合 ΔE ' + p.score.toFixed(1) + '（拟合 ' + p.fit.toFixed(1) + '），点击查看该色板预览">' +
    '<span class="sw">' + p.colors.map(c => '<i style="background:' + c + '"></i>').join('') + '</span>' +
    esc(p.name) + '<small>ΔE ' + p.score.toFixed(1) + '</small></button>').join('');
  // 交互绑定：左键 = 预览它的明度阶，右键 = 复制菜单（全站统一契约）
  $('#pickSw').onclick = e => {
    const b = e.target.closest('.psw'); if (!b) return;
    colorLeftClick(b.dataset.hex, '图片主色');
  };
  $('#pickNamed').onclick = e => {
    const b = e.target.closest('.pn'); if (!b) return;
    colorLeftClick(b.dataset.hex, '近似命名色');
  };
  $('#pickPals').onclick = e => {
    const b = e.target.closest('.pp'); if (!b) return;
    closePick();
    activateTab('pal');
    // 结果可能来自标准色板库，且当前筛选可能把它藏起来了 —— 用 selectPalByName 兜底（会自动清筛选重绘）
    selectPalByName(b.dataset.name, true);
  };
}
/* 应用到预览：登记会话级临时色板（不写 localStorage，刷新即逝） */
bindOn('#pickApply', 'click', () => {
  const sws = $$('#pickSw .psw');
  if (!sws.length) return;
  const hexes = sws.map(b => b.dataset.hex);
  const t = new Date();
  const pad = v => String(v).padStart(2, '0');
  /* 精确到秒：只到分时，同一分钟取两张图会得到同名色板——regPal 按名覆盖，
     两张卡共用一份色值（点 A 卡预览出 B 的颜色），syncSelection 还会让两张卡
     同时高亮、收藏按名去重把两次取色误并成一条。 */
  let name = '图片取色 ' + pad(t.getHours()) + ':' + pad(t.getMinutes()) + ':' + pad(t.getSeconds());
  for (let k = 2; SESSION_PALS.some(s => s.name === name); k++) {
    name = '图片取色 ' + pad(t.getHours()) + ':' + pad(t.getMinutes()) + ':' + pad(t.getSeconds()) + ' · ' + k;
  }
  regPal(name, hexes);
  SESSION_PALS.unshift({ name, colors: hexes });
  closePick();
  activateTab('pal');
  renderPals();
  setPreview({ kind: 'palette', name, colors: hexes });
  toast('已应用到预览：' + name);
});
bindOn('#pickRe', 'click', () => {
  $('#pickResult').hidden = true;
  $('#pickDrop').hidden = false;
  $('#pickFile').click();
});

/* ===== 关于浮层（页头右上「关于」打开） =====
   浮层里只有两行静态内容（开发者 + 关于页外链），打开 / 关闭走公共的
   overlayOpen/overlayClose：触发元素（#aboutBtn）记栈、Esc 关最上层、
   Tab 圈闭与背景滚动锁定都由 OVERLAY_SEL 登记后自动获得，无需另写。 */
function openAbout() {
  overlayOpen($('#aboutWrap'));
  $('#aboutWrap').hidden = false;
  $('#aboutClose').focus();
}
function closeAbout() {
  $('#aboutWrap').hidden = true;
  overlayClose($('#aboutWrap'));
}
bindOn('#aboutBtn', 'click', openAbout);
bindOn('#aboutClose', 'click', closeAbout);
bindOn('#aboutWrap', 'click', e => { if (e.target === e.currentTarget) closeAbout(); });

