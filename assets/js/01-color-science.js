/* 色彩科学与工具：$/$$/esc、色值换算(hexToRgb/lum/textOn/nameLookup/fmtColor)、
   色系/色调分档(hueFamilyOf/toneOf)、CIE LAB/ΔE2000、色觉模拟(VISION/applyVision)、
   明度阶(rampFromHex/previewRamp)、WCAG 对比度。被其余全部模块依赖，最先加载。
   （previewRamp 调用 setPreview——函数声明提升 + 运行时调用，加载顺序无碍） */
/* ===== 工具函数 ===== */
const $ = s => document.querySelector(s);
const $$ = (s, ctx) => Array.from((ctx || document).querySelectorAll(s));
/* ===== 顶层事件绑定（元素可能不在） =====
   离线缓存里的 index.html 可能与当前脚本差几版，元素确实可能不在；
   缺元素时跳过绑定，顶层 throw 会带崩本文件后续语句与 init()（见 DESIGN §7.0′）。 */
function bindOn(sel, type, fn, opts) {
  const el = (typeof sel === 'string') ? $(sel) : sel;
  if (!el) return null;
  el.addEventListener(type, fn, opts);
  return el;
}

/* ===== 设计令牌取值（CSS 变量 → sRGB） =====
   getComputedStyle 给的是指定值：tokens.css 用 @supports 覆盖成 oklch()，当 hex 解析得 NaN；
   借 canvas 落一次像素得与屏幕一致的 sRGB，也顺带解决 SVG 里不能写 var()。 */
const _tokCtx = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
const _tokCache = new Map();
let _tokTheme = '';

/* 兜底值：token 读不到时的最后一档（CSS 没加载等异常）。必须与 tokens.css 的同名
   token 一致——tools/check_tokens.py 会核对，两边不许各写一份各走各的。 */
const TOKEN_FALLBACK = {
  '--swatch-label-dark': '#04060A',
  '--swatch-label-light': '#FFFFFF',
  '--paper': '#FFFFFF'
};

function cssColorToHex(css) {
  if (!css) return null;
  css = String(css).trim();
  if (!css) return null;
  if (/^#[0-9a-f]{3}$/i.test(css)) return ('#' + css[1] + css[1] + css[2] + css[2] + css[3] + css[3]).toUpperCase();
  if (/^#[0-9a-f]{6}$/i.test(css)) return css.toUpperCase();
  /* 合法性交给 CSS.supports：fillStyle 遇非法值会静默沿用上一个值，画一画分辨不出来。 */
  if (window.CSS && CSS.supports && !CSS.supports('color', css)) return null;
  /* CSS.supports 对宽关键字（currentColor / inherit / initial / unset / revert）返回 true，
     canvas 却解析不了：fillStyle 会**静默沿用上一次的颜色**，画出来是一块完全不相干的色，
     还被当成「这个 token 就是这个颜色」用出去。这些关键字本来就不是一个颜色，判为解析失败。 */
  if (/^(currentcolor|inherit|initial|unset|revert|revert-layer)$/i.test(css)) return null;
  /* fillStyle 赋值被浏览器**静默拒绝**时，canvas 会沿用上一个颜色：CSS 认得的
     写法（oklch() / color()）canvas 可能还不认（Safari 15.4 认 CSS 的 oklch、
     16.4 才认 canvas 的），于是这里读到的是**上一次的颜色**，被当成
     「这个 token 就是这个颜色」用出去——标签对比度算错，≥4.5:1 的承诺静默失效。
     先把 fillStyle 归零成 transparent：赋值若没生效，画出来还是透明的，
     下面 alpha=0 那一行自然把它判成解析失败（调用方有兜底值）。 */
  _tokCtx.fillStyle = 'transparent';
  try { _tokCtx.fillStyle = css; } catch (e) { return null; }
  _tokCtx.clearRect(0, 0, 1, 1);
  _tokCtx.fillRect(0, 0, 1, 1);
  const d = _tokCtx.getImageData(0, 0, 1, 1).data;
  if (d[3] === 0) return null;                   /* 全透明：画不出东西，或赋值被拒 */
  return '#' + [d[0], d[1], d[2]].map(v => v.toString(16).padStart(2, '0')).join('').toUpperCase();
}

/* 取一个设计令牌的实际 sRGB 值。带缓存，且缓存按主题分桶——谁改了 data-theme
   （按钮、系统切换、调试）都不会读到上一套主题的颜色。 */
function tokenColor(name) {
  const theme = document.documentElement.dataset.theme || 'light';   // 默认主题是浅色
  if (_tokTheme !== theme) { _tokCache.clear(); _tokTheme = theme; }
  if (_tokCache.has(name)) return _tokCache.get(name);
  const v = cssColorToHex(getComputedStyle(document.documentElement).getPropertyValue(name));
  _tokCache.set(name, v);
  return v;
}
/* 换主题时要作废的不只是 token 缓存：swatchLabels() 把两个标签色与对比度交叉点
   **永久缓存**在 _swatchLabels 里，只清 _tokCache 会让 textOn() 继续用上一套主题的
   标签色，「标签对比度 ≥4.5:1」这条承诺会静默失效。 */
function clearTokenCache() { _tokCache.clear(); _swatchLabels = null; }
/* 纸白（--paper）：导出 PNG 的底色与「对白底对比度」的参照白——两主题同值 */
function paperColor() { return tokenColor('--paper') || TOKEN_FALLBACK['--paper']; }

/* 属性值一律双引号包裹，但把单引号也转义掉：将来若有人改成单引号属性
   （或把 esc 的结果塞进 JS 字面量），少一个转义就是一处注入口。 */
const esc = s => String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');

/* 「标签 + 值」的拼接（复制提示与最近复制条共用）：值已经以标签开头时不重复前缀，
   否则复制「名称」会显示成「丽春红 丽春红 · lichunhong」。
   HEX / RGB 的值不含标签，标签要留着（说明这是哪个色）。 */
function labelPrefix(label, val) {
  if (!label) return '';
  const s = String(val == null ? '' : val);
  return s.indexOf(label) === 0 ? '' : label + ' ';
}

/* ===== 搜索相关度（三页共用） =====
   四档：0 完全同名 → 1 词首命中 → 2 只是包含 → 3 主字段全没命中（口径见 DESIGN §3.1c）。
   主字段 = 用户心里的名字。判定只认主字段：分类词、来源词那套「次字段」只管
   **能不能命中**（过滤层），不参与排序——命中它们只说明「它属于某一类」，
   不如「名字里就写着这个词」贴近用户要找的东西；要拆成两档是行为变更（排序会变）。 */
function searchRank(primary, q) {
  const query = (q || '').trim().toLowerCase();
  if (!query) return 0;
  const P = (primary || []).filter(Boolean).map(v => String(v).toLowerCase());
  if (P.some(v => v === query)) return 0;
  if (P.some(v => v.startsWith(query))) return 1;
  if (P.some(v => v.includes(query))) return 2;
  return 3;
}

/* ===== 单选组（radio group） =====
   全站「只能选一个」的分段控件都是 radiogroup：组内 ←→ 上下键移动并选中，
   Tab 只在组与组之间走（roving tabindex，组里只有选中项可 Tab）——
   筛选面板有 30+ 个条件按钮，全留在 Tab 序里键盘用户要按 30 多次才到得了结果。
   注意：放在 01（最先加载）——07 建分面按钮时就要用到，晚一步就是 ReferenceError。 */
function rovingButtons(grp) {
  return $$('button[data-v], button[data-f]', grp);
}
/* 组的选中态以 .on 类为唯一真值：这里把 tabIndex 与 aria-checked 一起对齐。
   aria-checked 由本函数统一写，页面各处只管切 .on，避免两处状态打架。 */
function syncRovingTabindex() {
  $$('.roving').forEach(grp => {
    const btns = rovingButtons(grp);
    if (!btns.length) return;
    const on = btns.find(b => b.classList.contains('on')) || btns[0];
    btns.forEach(b => {
      b.tabIndex = (b === on) ? 0 : -1;
      b.setAttribute('role', 'radio');
      b.setAttribute('aria-checked', String(b === on));
    });
  });
}

/* ===== 结果区网格的 roving tabindex =====
   结果区是三个大网格：多色组合的色板卡、单色 chip（1623 枚）、色阶色标（两千多个）。
   每枚都在 Tab 序里意味着键盘用户要按上千次 Tab 才能越过结果区——
   正是筛选面板那 30+ 个条件按钮做 roving 时要解决的那个问题，这里把它补回来。
   做法与单选组一致：**整个网格只占一个 Tab 停靠点**，进入后用 ←→/↑↓ 在网格内走，
   焦点移动时把停靠点一起带走（rovingStop）。 */
function rovingStop(el, container) {
  if (!el || !container) return;
  const prev = container.querySelector('[data-roving-stop]');
  if (prev && prev !== el) {
    prev.removeAttribute('data-roving-stop');
    prev.tabIndex = -1;
  }
  el.setAttribute('data-roving-stop', '1');
  el.tabIndex = 0;
}
/* 网格刚渲染出来：停靠点落在第一项上（其余项 tabindex=-1）。
   网格被重建（筛选变化）后停靠点随 DOM 一起消失，这里重设一次。 */
function initRovingStop(container, itemSel) {
  if (!container) return;
  const items = container.querySelectorAll(itemSel);
  /* 只在**真的没有** tabindex 属性时才写：三种网格项的模板（chipHTML / palCard /
     cmapBlock）都自带 tabindex="-1"，逐个再赋一遍等于每次渲染白写上千次属性。
     注意：判的是**属性**而不是 it.tabIndex 这个 IDL 属性——后者对没有 tabindex
     属性的可聚焦元素默认返回 -1，拿它当判据会把那些项漏掉。 */
  items.forEach(it => {
    if (it.getAttribute('tabindex') !== '-1') it.tabIndex = -1;
  });
  if (items.length) rovingStop(items[0], container);
}
/* 网格项**内部**的行动按钮（★ 收藏 / ≋ 近似色 / ⧉ 复制）退出 Tab 序：
   单色 1623 枚 chip 各带一个 ☆、色板卡各带 3 个，都占着 Tab 位。
   这些操作在**项获得焦点后**都有键盘通路（见各引擎的 keydown 处理），
   所以内部按钮保留鼠标 / 触屏点击与 aria 语义，只是不再单独占 Tab 位。 */
function demoteInnerActions(item) {
  if (!item) return;
  $$('button', item).forEach(b => { b.tabIndex = -1; });
}

/* 全局分栏是静态 HTML（main > .appLayout > .appMain + .splitter + aside.curSide），
   不需要运行时搬移；#sideReopen 把手也直接写在 HTML 里。 */

/* 3 位缩写（#abc）先展开成 6 位再解析：留着缩写会让 lum() / 对比度 / hexToLab()
   一路算出 NaN（与 4.5 比较恒为 false → 标签被判成「不达标」）。展开必须在这一层做，
   不能推到调用方——有些调用点拿的是裸串（chipHTML 的 hex、textOn 的入参），绕过了 hexOf()。
   注意：这段正则必须内联在此（不可引用 HEX3_RE）——check_hue_families.py 按函数名抠出
   函数体在 node 里 eval，体内只能用彼此或 grabConst 列出的常量。 */
function hexToRgb(h) {
  const s = String(h == null ? '' : h);
  const m = s.match(/^#([0-9a-fA-F])([0-9a-fA-F])([0-9a-fA-F])$/);
  if (m) return [parseInt(m[1] + m[1], 16), parseInt(m[2] + m[2], 16), parseInt(m[3] + m[3], 16)];
  return [parseInt(s.slice(1,3),16), parseInt(s.slice(3,5),16), parseInt(s.slice(5,7),16)];
}
/* ===== 色值形态的唯一真值 =====
   一条色值有两种形态：纯 HEX 字符串 '#1F77B4'，或带名条目 [label, hex]
   ['佛头青', '#1F77B4']——后者用于卡片色块的悬浮标签。
   落进「取色值」的地方（案例面板 / 代码生成 / 图表绘制 / 复制）一律退回纯 HEX。
   统一收口到 normHexes()：消费点只认字符串，混着传会让 c.toUpperCase() 抛错、
   经 init() 的调用链把整页打空。 */
const HEX_RE = /^#[0-9a-fA-F]{6}$/;
const HEX3_RE = /^#([0-9a-fA-F])([0-9a-fA-F])([0-9a-fA-F])$/;
/* 取一条色值的 HEX：字符串原样，数组取 [1]。认不出就返回 null（不抛）。
   3 位缩写（#abc）展开成 6 位——下游 hexToRgb / deltaE2000 都按 6 位解析，
   留着缩写会算出错的值。 */
function hexOf(c) {
  let s = null;
  if (typeof c === 'string') s = c;
  else if (Array.isArray(c) && typeof c[1] === 'string') s = c[1];
  if (!s) return null;
  s = s.trim();
  if (HEX_RE.test(s)) return s;
  const m = s.match(HEX3_RE);
  if (m) return '#' + m[1] + m[1] + m[2] + m[2] + m[3] + m[3];
  return null;
}
/* 取一条色值的名字（带名条目的 [0]）；没有名字返回 null。 */
function labelOf(c) {
  if (Array.isArray(c) && typeof c[0] === 'string' && c[0].trim()) return c[0];
  return null;
}
/* 一组色值 → 纯 HEX 数组。认不出的条目被丢掉（不抛、不产生 undefined）。
   只出纯 HEX：名字另走 labelOf（色块标题要带名字时单独取），不塞进返回值里。 */
function normHexes(colors) {
  const hexes = [];
  (colors || []).forEach(c => {
    const h = hexOf(c);
    if (!h) return;
    hexes.push(h);
  });
  return hexes;
}
/* 一个色块 <i class="c"> 的 HTML：色底 + 居中的大写 HEX 小字。
   形态归一在这里做（hexOf），认不出的色值返回空串——跳过而不是拼出半个标签。
   注意：进 HTML 的属性一律走 esc()；标题要带名字（拼音 / 中文名），
   各视图（色板卡 / 收藏视图）用同一份，免得两处漂移。 */
function swatchHTML(c) {
  const hex = hexOf(c);
  if (!hex) return '';
  const lab = labelOf(c);
  const title = (lab ? lab + ' · ' : '') + '左键预览明度阶 · 右键复制';
  return '<i class="c" style="background:' + hex + '" data-hex="' + hex + '"' +
    ' title="' + esc(title) + '">' +
    '<span style="color:' + textOn(hex) + '">' + hex.toUpperCase() + '</span></i>';
}
function lum(hex) {
/* 分段阈值用 0.04045（WCAG 现行定义），与本文件其余几处传输函数（toLin / hexToOklch 等）
     以及工具链 tools/color_math.py 保持一致：8 位色值下 0.03928 与 0.04045 的结果相同
     （阈值落在 10.016 与 10.315 之间，没有整数色值落在中间），但同一个文件里两套阈值
     迟早会被抄错。 */
  const [r,g,b] = hexToRgb(hex).map(v => { v/=255; return v<=0.04045 ? v/12.92 : Math.pow((v+0.055)/1.055,2.4); });
  return 0.2126*r + 0.7152*g + 0.0722*b;
}
/* 色块上的 HEX / 名称小字：选深字还是白字，要按「哪一边对比更高」来定，不能拍一个固定阈值。
   等对比度交叉点 = sqrt((1.05) * (L深 + 0.05)) - 0.05 —— 在这个亮度上深字与白字的
   对比度相等，两边都是本次能拿到的最大值。
   两个标签色本身在 tokens.css（--swatch-label-dark / --swatch-label-light），
   这里只负责读出来并算交叉点——颜色值不再散落在 JS 里。 */
let _swatchLabels = null;
function swatchLabels() {
  if (!_swatchLabels) {
    const dark = tokenColor('--swatch-label-dark') || TOKEN_FALLBACK['--swatch-label-dark'];
    const light = tokenColor('--swatch-label-light') || TOKEN_FALLBACK['--swatch-label-light'];
    _swatchLabels = {
      dark: dark,
      light: light,
      /* 等对比度交叉点 = sqrt(1.05 × (L深 + 0.05)) − 0.05 */
      crossover: Math.sqrt(1.05 * (lum(dark) + 0.05)) - 0.05
    };
  }
  return _swatchLabels;
}
function textOn(hex) {
  const L = swatchLabels();
  return lum(hex) > L.crossover ? L.dark : L.light;
}
/* 名称格式回退查找表：全库（传统色 / CSS / xkcd）按 HEX 精确反查。
   懒构建——首次在「名称」格式下复制时一次性建索引；先到先得保持 openSimilar 同样的
   来源优先级（传统色 > CSS > xkcd）。
   META_BY_HEX 是同一份索引的「拆开」版本：sub = 拼音（传统色）、zh = 中文名（CSS 命名色）。
   收藏视图只有 {name, hex}，靠它补回副名，使同一颗色在「单色列表」与「收藏」两处长得一样。 */
let NAME_BY_HEX = null;
let META_BY_HEX = null;
function buildNameIndex() {
  NAME_BY_HEX = {};
  META_BY_HEX = {};
  const put = (it, sub, zh) => {
    const k = it.hex.toUpperCase();
    if (!(k in NAME_BY_HEX)) {
      NAME_BY_HEX[k] = sub ? (it.name + ' · ' + sub) : it.name;
      META_BY_HEX[k] = { name: it.name, sub: sub || null, zh: zh || null };
    }
  };
  Object.values(DATA.zhongguose).forEach(arr => arr.forEach(it => put(it, it.pinyin, null)));
  DATA.css.forEach(it => put(it, null, it.zh));
  // xkcd 段：312 条带中文别名（data.js 的 zh 字段）。别名是**通译**，不是按实测色相改写的——
  // xkcd 的英文名本身就是调查众数标签（olive green 实测偏黄），改写别名会让中文名与
  // 英文名对不上，中文用户反而认不出。zh 只进 META（收藏视图回填），名字索引仍用英文原名。
  Object.values(DATA.xkcd).forEach(arr => arr.forEach(it => put(it, null, it.zh || null)));
}
/* 按 HEX 取库内元信息（{name, sub, zh}）；查不到返回 null */
function metaByHex(hex) {
  if (typeof hex !== 'string') return null;
  if (!NAME_BY_HEX) buildNameIndex();
  return META_BY_HEX[hex.toUpperCase()] || null;
}
function nameLookup(hex) {
  /* 非字符串直接回 null：色值来源多样（色板条目可能是 [名, HEX] 数组），
     一次 hex.toUpperCase() 抛错就会把整页渲染打断。查不到名不是错误，是常态。 */
  if (typeof hex !== 'string') return null;
  if (!NAME_BY_HEX) {
    buildNameIndex();
  }
  return NAME_BY_HEX[hex.toUpperCase()] || null;
}
/* 色块上显示的色值：固定为 HEX。复制格式的选择权已经在右键菜单里逐项给出
   （复制 HEX / RGB / 名称），再挂一个全局档位只是让人多绕一圈。 */
function fmtColor(hex) {
  return hex.toUpperCase();
}

/* ===== 名讳校正层 =====
   感知判据（Oklch 色相角）分不开两类情况：同一色相角下本来就有两个族名（棕与红、紫与粉紫），
   暗色 / 低彩度时色相角不稳——两层结构见 DESIGN §3.1c。
   校正规则：名字里最后一个颜色词就是它自己的族声明（中文取「最后一个颜色名词」，英文取
   「最后一个独立颜色词」），与感知判据冲突时以声明为准；只在有彩色时校正（C* ≥ 0.040），
   名字里没有颜色词的传统色与无名色不校正，一律走感知判据。注意：本表与 tools/check_hue_families.py 的参照实现逐色比对（1623 条），两份必须一致。 */
const HUE_CUE_ZH = [
  /* —— 2 字复合词（必须排在单字前面；比的是「结束位置」，同一结束位置长词胜出：
     牡丹粉红的「粉红」与「红」都结束在末位，取「粉红」→ 粉紫族） —— */
  ['粉红', 'magenta'], ['品红', 'magenta'], ['洋红', 'magenta'], ['玫红', 'magenta'],
  ['藕荷', 'magenta'], ['桃红', 'magenta'], ['胭脂', 'red'], ['朱砂', 'red'],
  ['粉绿', 'green'], ['粉白', 'white'], ['粉紫', 'purple'], ['桃紫', 'purple'],
  ['雪青', 'cyan'], ['天青', 'cyan'], ['玄青', 'cyan'], ['绀青', 'cyan'],
  ['宝蓝', 'blue'], ['靛蓝', 'blue'], ['黛蓝', 'blue'], ['湖蓝', 'cyan'],
  ['月白', 'white'], ['雪白', 'white'], ['米白', 'white'], ['乳白', 'white'],
  ['象牙白', 'white'], ['鱼肚白', 'white'], ['豆白', 'white'], ['灰白', 'gray'],
  ['银白', 'white'], ['淡白', 'white'], ['青白', 'white'], ['苍白', 'white'],
  ['紫红', 'red'], ['绛紫', 'purple'], ['黛紫', 'purple'], ['墨紫', 'purple'],
  ['青莲', 'purple'], ['莲子白', 'white'], ['葡萄紫', 'purple'], ['深紫', 'purple'],
  /* —— 单字（青 / 玄 / 缁 / 缥 / 苍 / 素 / 墨 / 铅 / 黛 故意**不在**表里：
     「青」在中文里同时指蓝与绿（天青 / 群青 / 竹月青 各指不同的色），
     这一类含糊词交给感知判据，比硬分更稳妥） —— */
  ['红', 'red'], ['橙', 'orange'], ['黄', 'yellow'], ['绿', 'green'], ['蓝', 'blue'],
  ['紫', 'purple'], ['粉', 'magenta'], ['白', 'white'], ['黑', 'black'], ['灰', 'gray'],
  ['棕', 'orange'], ['褐', 'orange'], ['朱', 'red'], ['绛', 'red'], ['彤', 'red'],
  ['茜', 'red'], ['绯', 'red'], ['翠', 'green'], ['碧', 'cyan'], ['缃', 'yellow'],
];
/* 复合词陷阱：字面上带颜色词、实际说的却不是那个族。
   樱桃红 / 夹竹桃红 里含「桃红」二字，但它们是红不是粉；
   玫瑰红 / 玫瑰紫 则是粉紫不是红。 */
/* 无原型对象：这张表按**色名**索引，而色名来自 data.js（外部数据）。普通对象上
   HUE_CUE_ZH_EXCEPT['constructor'] 取到的是继承来的函数，会被当成「族名」返回。
   站内其它按名字索引的表（PAMAP / CODE_FMT_BY_ID / PAL_NICK / SOURCE_GROUP_OF）
   一律用 Object.create(null)，这里不能是唯一一个例外。 */
const HUE_CUE_ZH_EXCEPT = Object.assign(Object.create(null), {
  '樱桃红': 'red', '夹竹桃红': 'red', '玫瑰红': 'magenta', '玫瑰紫': 'purple',
  '青莲': 'purple', '青蛤壳紫': 'purple', '葡萄紫': 'purple', '墨紫': 'purple',
});
/* 英文颜色词 → 族。取**最后一个独立颜色词**（前后不能是字母）：
   "grey blue" 是蓝、"blue grey" 是灰——两种写法都存在，词序即语义，
   与 CSS 官方名的构词一致（greenyellow 与 yellowgreen 是两个不同的色，主色在后）。 */
const HUE_CUE_EN = {
  grey: 'gray', gray: 'gray', silver: 'gray', charcoal: 'gray', slate: 'gray',
  smoke: 'white', black: 'black', white: 'white',
  red: 'red', crimson: 'red', scarlet: 'red', maroon: 'red',
  pink: 'magenta', magenta: 'magenta', fuchsia: 'magenta', rose: 'magenta',
  blush: 'magenta', mauve: 'magenta',
  purple: 'purple', violet: 'purple', indigo: 'purple', lavender: 'purple',
  lilac: 'purple', orchid: 'purple', plum: 'purple',
  brown: 'orange', tan: 'orange', chocolate: 'orange', beige: 'orange',
  khaki: 'yellow', gold: 'yellow', yellow: 'yellow', mustard: 'yellow',
  amber: 'yellow', lemon: 'yellow', butter: 'yellow', rust: 'orange',
  orange: 'orange', coral: 'orange', peach: 'orange', apricot: 'orange',
  green: 'green', lime: 'green', emerald: 'green', mint: 'green',
  teal: 'cyan', cyan: 'cyan', turquoise: 'cyan', aqua: 'cyan',
  blue: 'blue', navy: 'blue', azure: 'blue', cobalt: 'blue', cerulean: 'blue',
  periwinkle: 'blue', denim: 'blue',
};
/* 名字里的族声明（中文取最后一个颜色名词 / 英文取最后一个独立颜色词）。
   返回 null = 名字没有断言任何族（交给感知判据）。 */
function hueFamilyCueOf(name) {
  if (!name || typeof name !== 'string') return null;
  /* 中文名（含汉字）与英文名走两套词表——传统色的构词是「最后一个颜色名词」，
     英文名的构词是「最后一个独立颜色词」，两者的判定规则不同。 */
  if (/[一-鿿]/.test(name)) {
    const ex = HUE_CUE_ZH_EXCEPT[name];
    if (ex) return ex;
    let best = null;
    for (let i = 0; i < HUE_CUE_ZH.length; i++) {
      const tok = HUE_CUE_ZH[i][0], fam = HUE_CUE_ZH[i][1];
      const p = name.lastIndexOf(tok);
      if (p < 0) continue;
      const end = p + tok.length;
      if (!best || end > best.end || (end === best.end && tok.length > best.len))
        best = { end: end, len: tok.length, fam: fam };
    }
    return best ? best.fam : null;
  }
  const low = name.toLowerCase();
  let best = null;
  for (const tok in HUE_CUE_EN) {
    const fam = HUE_CUE_EN[tok];
    let from = 0, p;
    while ((p = low.indexOf(tok, from)) >= 0) {
      const before = p > 0 ? low.charAt(p - 1) : ' ';
      const after = low.charAt(p + tok.length) || ' ';
      /* 只认独立词：前后不能是字母（"rosybrown" 里没有独立的 "brown"） */
      if (!/[a-z]/.test(before) && !/[a-z]/.test(after)) {
        const end = p + tok.length;
        if (!best || end > best.end || (end === best.end && tok.length > best.len))
          best = { end: end, len: tok.length, fam: fam };
      }
      from = p + 1;
    }
  }
  return best ? best.fam : null;
}

/* 色系归类：结果按 HEX + 名字缓存。
   单色列表的筛选是**按色系分桶**的——外层遍历 11 个色系族、内层再遍历全部 1623 条，
   每条色值的色系被重复推导 11 次；一次按键下来 hueFamilyOf 被调用约 6 万次，
   而算出来的分类**全都一样**。缓存后每个色值只算一次，其余全是查表。
   键要带名字：名讳校正层让同一个 HEX 在不同名字下可能归不同的族
   （「牵牛紫」与「紫」就不同），只按 HEX 缓存会把两份结果互相覆盖。 */
const _hueCache = new Map();
function hueFamilyOf(hexv, name) {
  /* 归一走 hexOf：3 位缩写（'#abc'）要展开成 6 位，否则色相角会落到最后一档，
     同一个颜色写作 '#abc' 与 '#AABBCC' 会得到**两个不同的色系**。 */
  const h = hexOf(hexv);
  if (!h) return 'gray';
  /* 缓存键带名字：名讳校正层让同一个色值在不同名字下可能归不同的族
     （「牵牛紫」按名讳归紫，而同一色值若换个名字，声明就变了）。 */
  const key = name ? h.toUpperCase() + '|' + name : h.toUpperCase();
  const hit = _hueCache.get(key);
  if (hit !== undefined) return hit;
  const fam = hueFamilyOfRaw(h, name);
  _hueCache.set(key, fam);
  return fam;
}
function hueFamilyOfRaw(hexv, name) {
  /* 感知判据：Oklch 色相角 + 彩度（HSL 的色相角在低明度 / 低彩度处会漂移，彩度也不是
     感知量——理由与标定过程见 DESIGN §3.2）。扇区角度以 CSS 官方命名色作参照标定，
     实现用 39 / 77 / 116 / 169 / 219 / 275 / 321。
     棕不是色相而是「深橙」：L*<0.55 且 30°≤h<110° 且 C*≥0.04 → 归「橙棕」。
     粉也不是色相，而是「高明度低彩度的红」：红 / 橙两档里 L≥0.78 且 C≤0.10 的粉底改判
     「粉紫」，但须再加一道**色相护栏**（h<60°），否则浅黄 / 浅棕底也会被算成粉。 */
  const [L, C, H] = hexToOklch(hexv);
  // 近中性：感知彩度低于阈值 → 白 / 灰 / 黑
  if (C < 0.040) {
    if (L >= 0.92) return 'white';
    if (L <= 0.16) return 'black';
    return 'gray';
  }
  let fam;
  // 棕（深橙）归「橙棕」
  if (L < 0.55 && H >= 30 && H < 110 && C >= 0.04) {
    fam = 'orange';
  } else {
    // 有色：按 Oklch 色相角分 8 档
    if (H < 39) fam = 'red';
    else if (H < 77) fam = 'orange';
    else if (H < 116) fam = 'yellow';
    else if (H < 169) fam = 'green';
    else if (H < 219) fam = 'cyan';
    else if (H < 275) fam = 'blue';
    else if (H < 321) fam = 'purple';
    else fam = 'magenta';
    // 粉色降级（红/橙两档中的高明度低彩度粉底；色相须在红侧 h<60°）
    if ((fam === 'red' || fam === 'orange') && L >= 0.78 && C <= 0.10 && H < 60) fam = 'magenta';
  }
  /* 名讳校正：名字里的族声明优先于色相角。
     近中性色在上面已经 return 掉了——它们是灰 / 白 / 黑，不该被名字拽进彩色族。 */
  const cue = hueFamilyCueOf(name);
  if (cue) fam = cue;
  return fam;
}

const HUE_ZH = {red:'红',orange:'橙棕',yellow:'黄',green:'绿',cyan:'青',blue:'蓝',purple:'紫',magenta:'粉紫',gray:'灰',white:'白',black:'黑'};
/* 色系按钮 / 单色列表的排列顺序：按「日常找色时的常见程度」而不是色相环。
   红、蓝、绿是论文图表与设计里最常被点开的三族；橙 / 黄 / 紫 / 青 / 粉紫次之；
   灰、白、黑是中性色，放最后。key 本身不变（hash / 筛选 / 数据分组都按 key）。 */
const HUE_ORDER = ['red','blue','green','orange','yellow','purple','cyan','magenta','gray','white','black'];
/* 色系圆点的身份色在 tokens.css（--hue-*）：色相与彩度两主题不变，
   只按主题调一档明度（浅色 -l / 深色 -d），好让圆点在各自底色上都看得见。 */
const HUE_DOT = {red:'--hue-red',orange:'--hue-orange',yellow:'--hue-yellow',green:'--hue-green',
  cyan:'--hue-cyan',blue:'--hue-blue',purple:'--hue-purple',magenta:'--hue-magenta',
  gray:'--hue-gray',white:'--hue-white',black:'--hue-black'};
/* 取圆点实际颜色（解析成 sRGB，各内核都能画） */
/* 取不到就退到中性灰（--hue-gray）：色系圆点画不出来总比画错色强 */
function hueDot(f) { return tokenColor(HUE_DOT[f]) || tokenColor('--hue-gray'); }

/* 色板「色调」分档（精选页筛选第五维）：按整组的明度 / 彩度分布归档，不看色相——272 组里
   269 组跨 ≥2 个色系，按色相筛没有区分度。
   阈值用 Oklch（与站内色系判据同一套感知量）：深色 整组 ≥60% 的色 L* ≤ 0.55；浅色 整组
   ≥60% 的色 L* ≥ 0.78；鲜艳 平均 C* ≥ 0.14；柔和 平均 C* ≤ 0.08 且没有任何一个色 C* > 0.14
   （平均彩度低却夹着一个艳色的不算柔和）。优先级 深 > 浅 > 鲜艳 > 柔和 > 无标签（适中不设档，
   避免「全命中」的假筛选）；「无档」是有意的：272 组里四个色调徽标加起来 135，其余 137 组一律不出现。 */
/* 实测全库分布（272 组色板）：浅 38 / 深 19 / 鲜艳 53 / 柔和 25 / **无档 137**
   —— 与 check_registry.py 的实测逐项比对，改判据或改库后数字对不上即报。 */
const TONE_T = { deep: 0.55, light: 0.78, softC: 0.08, vividC: 0.14, softMaxC: 0.14 };
function toneOf(colors) {
  /* 非法色值直接跳过：hexOf 认不出时返回 null，脏值不许进统计 ——
     否则 NaN 会静默地把一组色判成「柔和」（NaN 被所有判据排除 → 走空数组路径）。
     toneOf 在建 PAL_META 时对全部色板都要跑，一条脏数据就能放大成整页坏掉。 */
  const ls = [], cs = [];
  colors.forEach(c => {
    const hex = hexOf(c);
    if (!hex) return;
    const [L, C] = hexToOklch(hex);
    if (!isFinite(L) || !isFinite(C)) return;
    ls.push(L); cs.push(C);
  });
  if (!ls.length) return null;
  const frac = f => ls.filter(f).length / ls.length;
  if (frac(L => L <= TONE_T.deep) >= 0.6) return 'deep';
  if (frac(L => L >= TONE_T.light) >= 0.6) return 'light';
  const meanC = cs.reduce((a, b) => a + b, 0) / cs.length;
  if (meanC >= TONE_T.vividC) return 'vivid';
  if (meanC <= TONE_T.softC && Math.max.apply(null, cs) <= TONE_T.softMaxC) return 'soft';
  return null;
}
const TONE_ZH = {soft:'柔和', vivid:'鲜艳', light:'浅色', deep:'深色'};

/* ===== 单色的明度分档 =====
   色板那边分的是「整组的色调」（toneOf 看一组色的分布），单色这边是**一个颜色自己的明度**
   ——两件事不是一回事，阈值也不共用。
   判据用 Oklch 的 L（与站内色系判据同一套感知量）：L ≥ 0.75 → 浅色，L ≤ 0.45 → 深色，其余
   → 中间调；三档**互斥且覆盖全库**（1623 条：浅 541 / 中 828 / 深 254），三个徽标加起来正好
   等于「全部」——不像色板的色调那样留一档「无标签」。色系筛「什么颜色」，明度筛「多亮多深」。 */
const LIGHT_ZH = { light:'浅色', mid:'中间调', deep:'深色' };
const LIGHT_T = { light: 0.75, deep: 0.45 };
function lightBucketOf(L) {
  return L >= LIGHT_T.light ? 'light' : (L <= LIGHT_T.deep ? 'deep' : 'mid');
}

/* ===== 单色的鲜艳度分档 =====
   明度轴答「多亮多深」，鲜艳度轴答「多艳」——两者正交，不能互相替代：金 #FFD700 与暗金
   #B8860B 明度差一大截，彩度却差不多；银 #C0C0C0 与灰 #808080 明度差一大截，彩度都接近 0。
   判据用 Oklch 的彩度 C*（与色系判据同一套感知量）：C* < 0.08 → 淡，0.08 ≤ C* < 0.14 →
   适中，C* ≥ 0.14 → 艳；三档互斥且覆盖全库（1623 条：淡 420 / 适中 528 / 艳 675）。
   近中性色（灰 / 白 / 黑）彩度接近 0，落在「淡」档：它们确实不艳。 */
const CHROMA_ZH = { soft:'淡', mid:'适中', vivid:'艳' };
const CHROMA_T = { soft: 0.08, vivid: 0.14 };
function chromaBucketOf(C) {
  return C < CHROMA_T.soft ? 'soft' : (C < CHROMA_T.vivid ? 'mid' : 'vivid');
}

/* ===== 色觉模拟 / 灰度（Machado et al. 2009, severity 1.0） ===== */
/* 无原型对象：这张表按**模式名**索引，而模式名可能来自 URL hash / localStorage
   （外部输入）。普通对象上 VISION['toString'] 取到的是继承来的函数，
   会被当成 3×3 矩阵去乘，算出一串 NaN 拼成 '#NaNNaNNaN' 的假颜色——
   正是本函数下面那段注释警告的事。站内其它按外部键索引的表一律用
   Object.create(null)，这里不能是唯一一个例外。 */
const VISION = Object.assign(Object.create(null), {
  normal: null,
  protan: [0.152286, 1.052583, -0.204868, 0.114503, 0.786281, 0.099216, -0.003882, -0.048116, 1.051998],
  deutan: [0.367322, 0.860646, -0.227968, 0.280085, 0.672501, 0.047413, -0.011820, 0.042940, 0.968881],
  tritan: [1.255528, -0.076749, -0.178779, -0.078411, 0.930809, 0.147602, 0.004733, 0.691367, 0.303900],
});
const VISION_ZH = {normal:'正常', protan:'红色盲', deutan:'绿色盲', tritan:'蓝色盲', gray:'灰度'};

function applyVision(hex, mode) {
  if (mode === 'normal' || !mode) return hex;
  /* 先归一成合法 6 位 HEX：非法串会算出 NaN，拼成 '#NaNNaNNaN' 这样的假颜色，
     deltaE2000 / lum 拿到它恒判「达标」，等于给用户发一张没验证过的色盲安全通行证。
     认不出的色值原样返回（不是颜色就保持原样，至少类型不变）。 */
  const h = hexOf(hex);
  if (!h) return hex;
  const [r, g, b] = hexToRgb(h);
  if (mode === 'gray') {
    /* 灰度按 CIE L* 明度换算成 sRGB 灰（与打印 / 灰阶显示一致）；直接 lum()*255 是
       感知非线性里的线性压缩，中明度色会被压得接近黑。
       两段都要按各自的标准分段：L*→Y 用 CIE 的 κ·ε=903.3（L*≤8 段），Y→sRGB 用
       sRGB 自己的 ε=0.0031308（不能混用——混用会让 L*≤8 的深色整段塌成纯黑）。 */
    const [L] = hexToLab(h);
    const y = L <= 8 ? L / 903.3 : Math.pow((L + 16) / 116, 3);
    const v = Math.max(0, Math.min(255, Math.round(255 * (y <= 0.0031308 ? 12.92 * y : 1.055 * Math.pow(y, 1 / 2.4) - 0.055))));
    return '#' + [v, v, v].map(x => x.toString(16).padStart(2, '0')).join('').toUpperCase();
  }
  const m = VISION[mode];
  /* 认不出的模式（URL / localStorage 里塞进来的怪值）原样返回，不当成矩阵用：
     上面 VISION 是无原型对象，继承键取不到了，但拼错的模式名仍会取到 undefined，
     照样会算出一串 NaN。宁可不动颜色，也不要给用户发一张没验证过的假色。 */
  if (!m) return hex;
  /* Machado 2009 的矩阵定义在**线性 RGB** 上：必须先把 sRGB 去 gamma（解码），
     乘完矩阵再编码回 sRGB。直接拿 gamma 编码值去乘会得到又暗又艳的假象——
     纯红 #FF0000 在绿色盲下会算成 #5E4700（近黑的橄榄色），正确值是 #A39000。
     偏差不止难看：模拟后的色对要再算 ΔE2000，那是「色盲安全 ✓」徽标的判定依据，
     算错等于给用户发错安全承诺。数值以 colour-science 的 matrix_cvd_Machado2009
     逐色核对一致（见 tools/check_vision.py）。 */
  const toLin = v => { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
  const toSrgb = v => {
    v = Math.max(0, Math.min(1, v));
    return Math.round(255 * (v <= 0.0031308 ? v * 12.92 : 1.055 * Math.pow(v, 1 / 2.4) - 0.055));
  };
  const R = toLin(r), G = toLin(g), B = toLin(b);
  /* 输出统一大写：全站色值口径是大写 HEX（data.js / hexOf 展开后的串），
     小写会让大小写敏感的等值比较（vc[k] === c）失配。 */
  return '#' + [
    R * m[0] + G * m[1] + B * m[2],
    R * m[3] + G * m[4] + B * m[5],
    R * m[6] + G * m[7] + B * m[8],
  ].map(v => toSrgb(v).toString(16).padStart(2, '0')).join('').toUpperCase();
}
const visColors = (colors, mode) => normHexes(colors).map(h => applyVision(h, mode));

/* ===== CIEDE2000（近似色查找用） ===== */
function hexToLab(hex) {
  let [r, g, b] = hexToRgb(hex).map(v => { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); });
  let x = (r * 0.4124 + g * 0.3576 + b * 0.1805) / 0.95047;
  let y =  r * 0.2126 + g * 0.7152 + b * 0.0722;
  let z = (r * 0.0193 + g * 0.1192 + b * 0.9505) / 1.08883;
  const f = t => t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116;
  x = f(x); y = f(y); z = f(z);
  return [116 * y - 16, 500 * (x - y), 200 * (y - z)];
}

/* ===== Oklab / Oklch（色系归类用） =====
   Oklab 是 CSS Color 4 §12 规定的**感知均匀**颜色空间：两条等 ΔE 的色差在视觉上
   一样大，色相角绕色相环一周就是一整圈色相。HSL 不是——它的色相角在低明度 / 低彩度
   时会漂移（#2E317C 满天星紫 HSL h=237.7 落进蓝区，Oklch h=276.3 才是紫），彩度也不是感知量。
   转换链：sRGB → 线性 RGB → XYZ(D65) → LMS → LMS^(1/3) → Oklab → Oklch。
   矩阵取 CSS Color 4 §12 的参考值，与 colour-science 的 XYZ_to_Oklab 逐色核对一致。 */
function hexToOklch(hex) {
  let [r, g, b] = hexToRgb(hex).map(v => { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); });
  // 线性 sRGB → XYZ (D65)
  const X = 0.41239079926595934 * r + 0.357584339383878 * g + 0.1804807884018343 * b;
  const Y = 0.21263900587151027 * r + 0.715168678767756 * g + 0.07219231536073371 * b;
  const Z = 0.01933081871559182 * r + 0.11919477979462598 * g + 0.9505321522496607 * b;
  // XYZ → LMS → LMS^(1/3)
  const l = Math.cbrt(0.8190224432164319 * X + 0.3619062562801221 * Y - 0.12887378261216414 * Z);
  const m = Math.cbrt(0.0329836671980271 * X + 0.9292868468965546 * Y + 0.03614466816999844 * Z);
  const s = Math.cbrt(0.048177199566046255 * X + 0.26423952494422764 * Y + 0.6335478258136937 * Z);
  // LMS' → Oklab
  const L = 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s;
  const A = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s;
  const B = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s;
  const C = Math.hypot(A, B);
  let H = Math.atan2(B, A) * 180 / Math.PI;
  if (H < 0) H += 360;
  return [L, C, H];
}
const inGamut = rgb => rgb.every(v => v >= -0.0008 && v <= 1.0008);
/* ===== 明度阶：Oklch 恒色相构造 =====
   单色 → 明度阶：**在 Oklch 里保持色相角不变**，只改明度。端点取全量程 0/100：偏内收缩会让
   L*<8 或 >96 的原色被钳出阶外、端级步距塌到 8——「原色必在阶中」与「最小步距 ≥10」双双失守；
   高 L* 端超出 sRGB 色域时自动压低彩度（见 oklchMaxChroma）。为什么不用 CIELAB 的 a* / b*
   恒定：那只固定了 CIELAB 自己的色相角，而站内判色系用的是 Oklch 色相角（实测 1623 色里
   924 个色阶跨族）。明度阶梯仍用 CIELAB L* 作目标值（跨度 ΔL*≥40、级差 ΔL*≥10、L* 不越界），原色那一级直接用源色本身。 */
function oklchToLinRgb(L, C, H) {
  // Oklab → 线性 sRGB（CSS Color 4 §12 参考矩阵的逆变换）
  const h = H * Math.PI / 180, a = C * Math.cos(h), b = C * Math.sin(h);
  const l_ = L + 0.3963377774 * a + 0.2158037573 * b;
  const m_ = L - 0.1055613458 * a - 0.0638541728 * b;
  const s_ = L - 0.0894841775 * a - 1.2914855480 * b;
  const l = l_ * l_ * l_, m = m_ * m_ * m_, s = s_ * s_ * s_;
  return [
     4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s,
  ];
}
/* 给定 Oklab 明度 L 与色相角 H，sRGB 色域内允许的最大彩度（二分）。 */
function oklchMaxChroma(L, H) {
  let lo = 0, hi = 0.4;
  for (let i = 0; i < 22; i++) {
    const mid = (lo + hi) / 2;
    if (inGamut(oklchToLinRgb(L, mid, H))) lo = mid; else hi = mid;
  }
  return lo;
}
/* 反解：求 Oklab 明度 L，使「色相 H、彩度取 min(C0, 色域上限)」的颜色
   其 CIELAB L* 等于 target。L* 随 Oklab L 单调递增，故二分即可。 */
function solveOklabL(target, C0, H) {
  const f = L => {
    const C = Math.min(C0, oklchMaxChroma(L, H));
    const rgb = oklchToLinRgb(L, C, H);
    const Y = 0.21263900587151027 * rgb[0] + 0.715168678767756 * rgb[1] + 0.07219231536073371 * rgb[2];
    const fy = Y > 0.008856 ? Math.cbrt(Y) : 7.787 * Y + 16 / 116;
    return 116 * fy - 16;
  };
  let lo = 0, hi = 1;
  for (let i = 0; i < 34; i++) {
    const mid = (lo + hi) / 2;
    if (f(mid) < target) lo = mid; else hi = mid;
  }
  return (lo + hi) / 2;
}
/* 单色 → 明度阶：Oklch 恒色相，CIELAB L* 阶梯定目标（详见上方注释）。
   步距 ΔL*≈16：相邻级灰度 ΔL*16 ≥ 10（现有灰度阈值），达标。彩度恒定的前提是色域
   装得下；装不下时按色域上限压低，ΔE2000 会低于名义值——这是 sRGB 色域的物理限制。 */
function rampFromHex(hex, n) {
  const want = n || 5;
  /* 归一成 6 位大写：3 位写法（#abc）在这里展开——一条阶里混着 3 位与 6 位写法，
     任何按「长度 / 大小写」比色的下游都会把它当成另一种颜色。
     认不出的色值**不硬凑**（原串照抄进阶里会让下游按颜色算的代码拿到一串垃圾）：
     与其产出假颜色，不如交一条空阶。 */
  const hex6 = (hexOf(hex) || '').toUpperCase();
  if (!hex6) return [];
  const [L0] = hexToLab(hex6);
  const [, C0, H0] = hexToOklch(hex6);
  const LO = 0, HI = 100, STEP = 16;
  const belowRoom = Math.max(0, Math.floor((L0 - LO) / STEP));   // 原色下方能放几级
  const aboveRoom = Math.max(0, Math.floor((HI - L0) / STEP));   // 原色上方能放几级
  /* 级数不能超过 L* 行程摆得下的数量：下面 belowRoom 级 + 上面 aboveRoom 级 + 原色本身。
     N 超过这个上限时末端 L* 被钳到 100，**顶上两级颜色完全相同**（ΔL* = 0），
     直接违反本函数注释承诺的「相邻级 ΔL* ≥ 10」。
     所以把 N 收到行程允许的上限：全库 1623 色实测下限是 6（floor(100/16) = 6），
     n = 5 的现有行为**逐字不变**。 */
  const N = Math.max(1, Math.min(want, belowRoom + aboveRoom + 1));
  const half = Math.floor(N / 2);
  /* 分配策略：短侧先占、长侧补足——两侧的空间都用上，且分配随 L* 连续变化：
     肉眼分不出的两个颜色（#4B4B4B L*=31.9 与 #4C4C4C L*=32.3），展开出的明度阶
     不该天差地别。全库 1623 色实测，阶首元素的最大跳变是 16.2 L*（正好一个级差），
     「原色必在阶里 / 级差 ≥ 10 L* / L* 不越界」三条不变量仍然成立。 */
  let below = Math.min(belowRoom, half);
  let above = Math.min(aboveRoom, N - 1 - below);
  let left = (N - 1) - below - above;
  while (left > 0) {
    if (aboveRoom - above >= belowRoom - below) above++; else below++;
    left--;
  }
  const offs = [];
  for (let k = below; k >= 1; k--) offs.push(-k * STEP);
  offs.push(0);                                          // 原色必在阶中
  for (let k = 1; k <= above; k++) offs.push(k * STEP);
  return offs.map(o => {
    if (o === 0) return hex6;                           // 原色逐字留在阶里
    const target = Math.max(LO, Math.min(HI, L0 + o));
    const L = solveOklabL(target, C0, H0);
    const C = Math.min(C0, oklchMaxChroma(L, H0));
    const rgb = oklchToLinRgb(L, C, H0);
    const enc = v => {
      v = v <= 0.0031308 ? 12.92 * v : 1.055 * Math.pow(Math.max(v, 0), 1 / 2.4) - 0.055;
      return Math.round(Math.min(1, Math.max(0, v)) * 255);
    };
    return '#' + rgb.map(enc).map(v => v.toString(16).padStart(2, '0')).join('').toUpperCase();
  });
}
/* 单色 → 明度阶预览（左键 / 回车的默认动作，全站单色面通用）：只更新右栏，不碰剪贴板。 */
function previewRamp(hex, label) {
  if (!hex) return;
  /* String() 兜住非字符串入参：这里一抛 TypeError，整条点击链（复制菜单 → 预览）
     就断在半路。认不出的色值交给 rampFromHex 判空，不在这里造色。 */
  const h = String(hex).toUpperCase();
  /* 标题认的是**这一颗色**，不是「它出自哪张色板」：一律用这颗色自己的名字
     （库里查得到就用名字，查不到就用 HEX），label 只当**出处**（来自哪张色板 / 图片取色），
     单独存在预览对象里。否则点「经典科研四色」的第一颗色块，面板标题写着色板名，
     面板里显示的却是**那一颗色**的 5 级明度阶。 */
  const nm = nameLookup(h) || h;
  setPreview({ kind: 'ramp', name: nm, from: label || '', colors: rampFromHex(h, 5), hex: h });
}
/* ΔE2000 的内核：**只吃 Lab**，不吃 HEX。热调用点几乎全是「拿一批固定颜色两两比」
   （色觉安全审计：110 张色板 × 全部色对 × 3 种色盲模式 ≈ 1.8 万次；图片取色找近似色
   又一万多次），同一个 HEX 的 Lab 会被反反复复算几千遍。
   拆成两层：要比较的一侧自己备好了 Lab 时走 deltaE2000Lab；只拿到 HEX 时
   deltaE2000 可用（内部转调它，行为完全一致）。 */
function deltaE2000Lab(lab1, lab2) {
  const [L1, a1, b1] = lab1, [L2, a2, b2] = lab2;
  const kL = 1, kC = 1, kH = 1;
  const C1 = Math.hypot(a1, b1), C2 = Math.hypot(a2, b2);
  const Cb = (C1 + C2) / 2, Cb7 = Math.pow(Cb, 7);
  const G = 0.5 * (1 - Math.sqrt(Cb7 / (Cb7 + Math.pow(25, 7))));
  const a1p = a1 * (1 + G), a2p = a2 * (1 + G);
  const C1p = Math.hypot(a1p, b1), C2p = Math.hypot(a2p, b2);
  const h = (x, y) => (!x && !y) ? 0 : (Math.atan2(y, x) * 180 / Math.PI + 360) % 360;
  const h1p = h(a1p, b1), h2p = h(a2p, b2);
  const dLp = L2 - L1, dCp = C2p - C1p;
  let dhp;
  if (C1p * C2p === 0) dhp = 0;
  else { dhp = h2p - h1p; if (dhp > 180) dhp -= 360; else if (dhp < -180) dhp += 360; }
  const dHp = 2 * Math.sqrt(C1p * C2p) * Math.sin(dhp * Math.PI / 360);
  const Lbp = (L1 + L2) / 2, Cbp = (C1p + C2p) / 2;
  let hbp;
  if (C1p * C2p === 0) hbp = h1p + h2p;
  else { hbp = (h1p + h2p) / 2; const d = Math.abs(h1p - h2p); if (d > 180) { if (h1p + h2p < 360) hbp += 180; else hbp -= 180; } }
  const T = 1 - 0.17 * Math.cos((hbp - 30) * Math.PI / 180) + 0.24 * Math.cos(2 * hbp * Math.PI / 180)
    + 0.32 * Math.cos((3 * hbp + 6) * Math.PI / 180) - 0.20 * Math.cos((4 * hbp - 63) * Math.PI / 180);
  const dTheta = 30 * Math.exp(-Math.pow((hbp - 275) / 25, 2));
  const Cbp7 = Math.pow(Cbp, 7);
  const RC = 2 * Math.sqrt(Cbp7 / (Cbp7 + Math.pow(25, 7)));
  const Lbp50 = Math.pow(Lbp - 50, 2);
  const SL = 1 + 0.015 * Lbp50 / Math.sqrt(20 + Lbp50);
  const SC = 1 + 0.045 * Cbp;
  const SH = 1 + 0.015 * Cbp * T;
  const RT = -Math.sin(2 * dTheta * Math.PI / 180) * RC;
  return Math.sqrt(Math.pow(dLp / (kL * SL), 2) + Math.pow(dCp / (kC * SC), 2) + Math.pow(dHp / (kH * SH), 2)
    + RT * (dCp / (kC * SC)) * (dHp / (kH * SH)));
}

/* HEX 入口：把两个色值转成 Lab 后交给内核。 */
function deltaE2000(hex1, hex2) {
  return deltaE2000Lab(hexToLab(hex1), hexToLab(hex2));
}

/* ===== WCAG 对比度 ===== */
function contrastRatio(hex1, hex2) {
  const [l1, l2] = [lum(hex1), lum(hex2)].sort((a, b) => b - a);
  return (l1 + 0.05) / (l2 + 0.05);
}

