/* 复制通道：toast 提示、copyText/fallbackCopy（clipboard API + execCommand 兜底）、
   左键预览的全站统一入口（colorLeftClick）、
   右键/长按/键盘复制菜单全套（ctx*）与全局接线 */

let toastTimer;
/* kind: 'err' = 出错的提示。错误与成功不能长得一模一样——「复制失败」和「已复制」只差
   一个字，用户往往一眼扫过去就漏了。成功提示前面带一颗绿点（pages.css 的 #toast i.ok），
   err 时整条换危险色、不带点。msg 先按文本转义再拼，提示内容里可能带着被复制的
   名字 / 代码片段，不能当 HTML 解析。 */
function toast(msg, kind) {
  const t = $('#toast');
  t.innerHTML = kind === 'err' ? esc(msg) : '<i class="ok" aria-hidden="true"></i>' + esc(msg);
  t.classList.toggle('err', kind === 'err');
  t.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove('show'), 1400);
}
/* 全局兜底：任何未捕获的异常都不该静默地把某个功能带走。事件处理器的异常不会自动冒泡到
   window.onerror（浏览器会吞掉并只打日志），所以这里用捕获阶段的监听把冒泡上来的异常收住，
   给用户一句提示。只提示一次且不打断后续功能——错误已经发生了，此处的职责是「别让它无声无息」。 */
let _errShown = 0;
function reportError(what, err) {
  console.error('[' + what + ']', err);
  if (_errShown++ >= 3) return;          // 连续出错不再刷屏
  try { toast('出了点问题：' + what + '（详见控制台）', 'err'); } catch (e) { /* toast 还没就绪 */ }
}
window.addEventListener('error', e => {
  /* 资源加载失败（img / css）也会冒到这里，但那些不是「功能坏了」，
     交给浏览器自己报，不打扰用户。 */
  if (e && e.target && e.target !== window) return;
  reportError('页面脚本出错', (e && (e.error || e.message)) || '未知错误');
});
window.addEventListener('unhandledrejection', e => {
  reportError('页面脚本出错', (e && e.reason) || '未知错误');
});
/* toast 里预览长内容时最多给几个字——三处截断（复制成功 / 复制失败 / 降级复制）
   共用这一个数，否则三种预览的长度会不一样。 */
const TOAST_PREVIEW = 48;
/* 复制一段文本。
   hex：可选——本次复制对应的颜色 HEX（复制的是名称 / RGB 串时用）。
   最近复制条据此还原色块小图标：名称串里没有 #RRGGBB，光靠解析字符串取不到色。 */
function copyText(txt, label, kind, hex) {
  const done = () => {
    /* 长内容不整段塞进 toast：一段 439 字的 matplotlib 代码会糊掉半个屏幕
       （实测 800×104px），而用户只需要知道「复制了什么」。
       完整内容在最近复制条里；这里截断预览 + 给字数。 */
    const shown = txt.length > TOAST_PREVIEW
      ? txt.slice(0, TOAST_PREVIEW).replace(/\s+/g, ' ') + '…（' + txt.length + ' 字）'
      : txt;
    toast('已复制 ' + labelPrefix(label, txt) + shown);
    pushRecent({ kind: kind || 'color', label: label || '', val: txt, hex: hex || '' });
  };
  /* 失败也要让内容拿得到：只在 toast 里给前几十个字、说「复制失败，请手动复制」是不够的
     ——可手动的那份内容并不在手边。把完整内容放进最近复制条（点一下可再复制一次），
     并在提示里说清楚去哪儿拿。 */
  const failed = () => {
    pushRecent({ kind: kind || 'color', label: label || '', val: txt, hex: hex || '' });
    toast('复制失败，请手动复制: ' + (txt.length > TOAST_PREVIEW ? txt.slice(0, TOAST_PREVIEW).replace(/\s+/g, ' ') + '…' : txt)
      + '（完整内容已放进「最近复制」，点一下可再试一次）', 'err');
  };
  if (navigator.clipboard && navigator.clipboard.writeText) {
    /* 注意：第二个参数是**失败回调**，不是 .catch()——.then(done).catch(...) 会把 done()
       **内部**抛出的异常也当成复制失败，于是「已经复制成功、已经弹了提示」之后又跑一遍
       fallbackCopy：复制两次，还可能再弹一条「复制失败」，用户看到两条互相矛盾的提示。
       写成 .then(done, failed) 时：写剪贴板失败 → failed()；done() 自己抛错 →
       交给全局 unhandledrejection 兜底（只报一次错，不重复复制）。 */
    navigator.clipboard.writeText(txt).then(done, failed);
  } else fallbackCopy(txt, done, failed);
}
function fallbackCopy(txt, done, failed) {
  /* 记住原焦点：textarea.select() 会把焦点抢到 textarea 上，复制完把它摘掉，焦点就落到
     body——键盘用户按一次回车就「丢失位置」，后续按键（如 Shift+回车）全部落到页面上，
     复制后想继续操作只能从头 Tab。复制完把焦点还回去。 */
  const prevFocus = document.activeElement;
  const ta = document.createElement('textarea');
  ta.value = txt; ta.style.position = 'fixed'; ta.style.opacity = '0';
  /* iOS Safari / WKWebView 的 execCommand('copy') 有额外的 ritual：textarea 要 readonly
     （防止屏幕键盘弹出与视口滚动）、要先 focus 再 setSelectionRange（select() 在未聚焦的
     元素上不建立选区）。缺了这三步，非安全上下文的 iOS 上永远走「复制失败」。 */
  ta.setAttribute('readonly', '');
  document.body.appendChild(ta);
  ta.focus();
  ta.setSelectionRange(0, txt.length);
  /* execCommand('copy') 失败时是**返回 false**，不是抛异常——无条件调 done() 的话，
     浏览器拒绝了复制也照样弹「已复制 …」，用户粘出来的是上一次的旧内容。必须看返回值。 */
  let ok = false;
  try { ok = document.execCommand('copy'); } catch(e) { ok = false; }
  document.body.removeChild(ta);
  /* 还原焦点：元素可能已被重绘替换（chip 列表会重画），此时还给旧节点无效 */
  if (prevFocus && prevFocus !== document.body && prevFocus.isConnected) {
    try { prevFocus.focus({ preventScroll: true }); } catch(e) { /* 忽略 */ }
  }
  if (ok) done();
  /* 失败提示与成功提示同一截断规则：一段 400+ 字的代码整段塞进 toast 会糊掉半个屏幕，
     用户只需要知道「复制失败」和开头一眼能核对的内容。完整内容由 failed() 放进最近复制条。 */
  else if (failed) failed();
  else toast('复制失败，请手动复制: ' + (txt.length > TOAST_PREVIEW ? txt.slice(0, TOAST_PREVIEW).replace(/\s+/g, ' ') + '…' : txt), 'err');
}

/* ===== 左键预览、右键复制 —— 普通单色面的统一语义 =====
   契约（凡是能出一个单色的面都一样，不再逐面各写一套）：
     · 左键单击普通色块 → 预览该色的 5 级明度阶（默认动作；触屏轻点、回车/空格同此）
     · 右键 / 触屏长按 450ms / 菜单键 → 复制菜单（HEX / RGB / 名称 / 查近似色）
   色阶卡上多了一档粒度——点**单个色标** = 应用该色（与多色组合点色块同一契约），点卡片名字
   行 = 应用整条 cmap；Shift/Alt+点色标 = 整条。复制只从菜单走——左键的职责是「看清这个色」。 */
/* 单色面的左键统一入口：预览该色的明度阶。
   各面只负责把「这个色块的 HEX / 名字」递进来，行为本身全站只有这一份；
   回车 / 空格也走这里——键盘与鼠标同一契约。 */
function colorLeftClick(hex, label) {
  if (!hex) return false;
  previewRamp(String(hex).toUpperCase(), label || '');
  return true;
}

/* ===== 右键复制菜单（HEX / RGB / 名称 / 查近似色） =====
   桌面：右键色块 → 菜单；触屏：长按 450ms → 同一菜单；键盘：菜单键 / Shift+F10。
   普通单色菜单固定四项：复制 HEX / 复制 RGB / 复制 名称 / 查近似色；色阶色标菜单在它们之前
   多一项「预览该色明度阶」。整组/代码类复制（复制全部、复制 HEX 整组、复制代码）仍是明确的
   按钮，点击即复制。注意：菜单里不设「复制（当前格式）」一项——全局格式开关删除后它与
   「复制 HEX」是同一个动作，两个一模一样的项只会让人犯嘀咕；第一项（复制 HEX）兼任「一键复制这个色」。 */
/* ctxSrcEl = 打开菜单时**实际被右键的那个元素**（去重用）；
   ctxFocusEl = 它的可聚焦祖先（关菜单后归还焦点用）。
   两者必须分开：若把 ctxSrcEl 换成可聚焦祖先，「长按已开过菜单、触屏随后补发
   contextmenu」的去重判断会变成「祖先 contains 新目标」——同一张卡里的**另一个**
   色块右键也会被当成重复，900ms 内点第二个色块菜单不换。 */
let ctxOpen = false, ctxSrcEl = null, ctxFocusEl = null, ctxAt = 0;

/* 单色的「名称」取值：条目自带名优先（传统色拼音 / CSS 中文名），否则全库精确反查。
   自带名**缺副名时补全库内名**：收藏条目只存 {name, hex}（拼音 / 中文名没跟着存下来），
   于是同一个色在单色页复制出来是「丽春红 · lichunhong」、在收藏页却只有「丽春红」，
   用户没法确定哪个才是准的。补全的条件是「库内名以自带名开头」；
   用户自定的名（不以库内名为前缀）保持原样，不被库名覆盖。 */
function nameStrFor(hex, item) {
  if (item && item.name) {
    const alt = item.pinyin || item.sub || item.romaji || item.zh;
    if (alt) return item.name + ' · ' + alt;
    const lib = nameLookup(hex);
    if (lib && lib.indexOf(item.name) === 0) return lib;
    return item.name;
  }
  return nameLookup(hex) || '';
}

/* ===== 右键菜单：全站统一成三种形态 =====
   一、**单色组**（凡是能出一个色的面都一样）：复制 HEX / 复制 RGB / 复制 名称 / ─ / 查近似色；
      首项可选「预览该色明度阶」（色阶色标），末项可选「收藏该色」（单色 chip 等）。
   二、**整组组**（色板卡 / 色阶卡及其内部的色块 / 色标）：预览整组 / ─ / 复制整组 HEX / 复制
      整组 RGB / ─ / 收藏该组；色板给 `colors = [...]`，色阶给 `cmap = [...]`。
   三、**记录组**（最近复制条里非颜色的记录）：复制该记录 / ─ / 查近似色。一枚色若属于某个整体，右键给**两段**：「这一枚」与「它出自的那一组」，键盘用户不许比鼠标少。 */

/* 单色菜单项：label = 浮层里显示的名字，opts.name = 已知名称（菜单「复制 名称」用）
   opts.previewRamp = 首项加「预览该色明度阶」（**组内成员**才有，见下）
   opts.fav = {name, hex} 时末项加「收藏该色」 */
function colorCtxItems(hex, label, opts) {
  const o = opts || {};
  const h = String(hex).toUpperCase();
  const nm = o.name || nameStrFor(h, o.item) || '';
  const [r, g, b] = hexToRgb(h);
  const rgb = 'rgb(' + r + ', ' + g + ', ' + b + ')';
  const items = [];
  /* 色阶色标的左键默认已是「应用该色」（与多色组合点色块同一契约），但菜单里仍留着
     这条明说出来的单色动作——触屏长按是它最显眼的入口，而「整条色阶」那组动作由同文件
     的 rampCtxItems() 接着给出。**组内成员**的菜单都把两档说清楚：「这一枚」（预览它的
     明度阶）与「那一组」（预览整组 / 复制整组 / 收藏整组）；独立单色（chip / 近似色浮层
     条目 / 图片主色 / 预览色点）左键就是预览，菜单里不重复这一项。 */
  if (o.previewRamp) {
    items.push({ label: '预览该色明度阶', hint: '5 级', act: () => colorLeftClick(h, '') });
    items.push({ sep: true });
  }
  items.push(
    // 第一项 = 一键复制这个色（快捷项；要别的格式往下点即可）
    { label: '复制 HEX', hint: h, act: () => copyText(h, label, 'color', h) },
    { label: '复制 RGB', hint: rgb, act: () => copyText(rgb, label, 'color', h) },
    { label: '复制 名称', hint: nm || '无对应名称', disabled: !nm, act: () => copyText(nm, label, 'color', h) },
    { sep: true },
    { label: '查近似色', hint: 'ΔE < 30 的命名色', act: () => openSimilar(h, label) }
  );
  /* 末项「收藏该色」：这一项本身可收藏时才给（单色 chip、最近复制条里的颜色记录）。
     写的是收藏库里同一份状态，chip 上的 ★ 由 syncColorFavChips() 一并同步。 */
  if (o.fav) items.push({ sep: true }, colorFavCtxItem(o.fav.name, o.fav.hex));
  return items;
}

/* 「收藏该色」这一项：单色 chip 与最近复制条里的颜色记录共用一份。
   判定与写入都走收藏库（02-store 的 isColorFav / toggleColorFav），
   菜单与 chip 上的 ★ 写的是同一份状态。 */
function colorFavCtxItem(name, hex) {
  const h = String(hex || '').toUpperCase();
  const nm = name || h;
  const on = isColorFav(h);
  return {
    label: on ? '取消收藏该色' : '收藏该色',
    hint: nm,
    act: () => {
      const added = toggleColorFav(nm, h);
      syncColorFavChips(h, added);
      toast(added ? '已收藏 ' + nm : '已取消收藏 ' + nm);
    }
  };
}

/* 整组的那一组菜单项——色板与色阶形状一致，只是用词与串格式不同。
   o: {name, cols, unit, previewLabel, copyLabel, copyPrefix, copyRecent,
       favWhat, favOn, previewAct, favAct, similarAct, similarHint} */
function groupCtxItems(o) {
  const cols = o.cols || [];
  if (!cols.length) return [];
  const items = [
    { label: o.previewLabel, hint: o.name + ' · ' + cols.length + ' ' + o.unit, act: o.previewAct },
    { sep: true },
    { label: o.copyLabel + ' HEX', hint: cols.length + ' ' + o.unit,
      act: () => copyText(o.copyPrefix + ' = [' + cols.map(c => "'" + c + "'").join(', ') + ']', o.copyRecent, 'palette') },
    { label: o.copyLabel + ' RGB', hint: cols.length + ' ' + o.unit,
      act: () => copyText(o.copyPrefix + ' = [' + cols.map(c => { const [r, g, b] = hexToRgb(c); return "'rgb(" + r + ', ' + g + ', ' + b + ")'"; }).join(', ') + ']', o.copyRecent + ' RGB', 'palette') }
  ];
  /* 「查这组色的近似色」：色板卡右上角的 ≋ 按钮就是它（基准取组里的**首色**）。
     面上看得见的动作，右键里也得有——否则触屏用户（够不着那一枚小按钮）就彻底没有这条路了。
     用词与单色那组的「查近似色」区分开：右键色块时两个都在（一个查这一枚、一个查这一组），
     同名两项会让用户分不清点的是哪个。 */
  if (o.similarAct) items.push({ label: o.similarLabel || '查这组色的近似色', hint: o.similarHint || '', act: o.similarAct });
  items.push(
    { sep: true },
    /* 收藏：卡片右上角的 ★ 之外的第二个入口——鼠标右键是最快的那条路，
       触屏长按菜单里也拿得到（同一份 ctxShow）。 */
    { label: o.favOn ? '取消收藏' + o.favWhat : '收藏' + o.favWhat, hint: o.name, act: o.favAct }
  );
  return items;
}

/* 色板卡（空白处或它内部的色块）→ 整组的那一组动作。
   「预览整组」「查近似色」「收藏」都复用卡片自己的按钮 / 事件，不另写一套：
   点卡片 = 设为预览案例（收藏视图里的卡片也监听同一个 click），
   ≋ 按钮 = 查这组色的近似命名色（基准取首色），★ 按钮 = 收藏
   （含它那一套「收藏后重绘结果区并把焦点带回去」的处理）。 */
function palGroupCtxItems(card) {
  const name = (card && card.dataset.sel) || '';
  const cols = Array.from(card.querySelectorAll('.sw .c[data-hex]')).map(x => x.dataset.hex.toUpperCase());
  if (!cols.length) return [];
  const first = cols[0];
  return groupCtxItems({
    name: name, cols: cols, unit: '色',
    previewLabel: '预览整组',
    copyLabel: '复制整组',
    copyPrefix: 'colors',
    /* 最近复制条上的标签要带**色板名**：标签是那一行的主文案，值为空时只剩标签——
       两套色板复制出来都写「整组」，两条记录一模一样，分不出谁是谁。
       色阶那一侧写的是「<色阶名> 色标」，两边口径一致。 */
    copyRecent: name + ' 整组',
    favWhat: '该配色',
    favOn: FAVS.indexOf(name) >= 0,
    previewAct: () => { if (card && typeof card.click === 'function') card.click(); },
    similarAct: () => openSimilar(first, name),
    similarHint: '首色 ' + first,
    favAct: () => { const b = card && card.querySelector('.fav'); if (b) b.click(); }
  });
}

/* 色阶的右键菜单：既有「这一枚色标」的单色动作，也有「整条色阶」的整体动作。色阶卡有两种
   粒度（与多色组合同构）：色标 = 一个可复制的颜色，整条 = 一串连续的色标。
   右键**色标** → 单色那组（复制 HEX / RGB / 名称 / 查近似色 + 预览该色明度阶）+ 整条那组；
   右键**卡片空白处**（标题行 / 名字）→ 只有整条那组（那里没有「这一枚」可选）。
   整条复制的格式与色板卡的「整组 HEX」不同：色阶给 matplotlib 的 cmap = [...]，
   不是 colors = [...]；色标那一组的标签给**色阶名**（要能看出那枚色出自哪条色阶）。 */
function rampCtxItems(card, seg) {
  const name = (card && card.dataset.cmap) || '';
  const cols = Array.from(card.querySelectorAll('.strip .s[data-hex]')).map(x => x.dataset.hex.toUpperCase());
  if (!cols.length) return [];
  const items = [];
  if (seg) {
    items.push.apply(items, colorCtxItems(seg.dataset.hex, name, { previewRamp: true }));
    items.push({ sep: true });
  }
  items.push.apply(items, groupCtxItems({
    name: name, cols: cols, unit: '级',
    previewLabel: '预览整条色阶',
    copyLabel: '复制整条色阶',
    copyPrefix: 'cmap',
    copyRecent: name + ' 色标',
    favWhat: '这条色阶',
    favOn: isRampFavName(name),
    previewAct: () => previewCmapCard(card),
    favAct: () => { const on = toggleRampFav(name); syncRampFavBtn(name, on); toast(on ? '已收藏 ' + name : '已取消收藏 ' + name); }
  }));
  return items;
}
/* 收藏状态变了，色阶卡右上角那颗 ★ 要跟着变（菜单里的收藏与按钮收藏是同一份状态，
   两处都写同一个 DOM 就会打架）。同名色阶可能同时出现在色阶页与收藏页，一并同步。 */
function syncRampFavBtn(name, on) {
  $$('.cmb[data-cmap]').forEach(c => {
    if (c.dataset.cmap !== name) return;
    const b = c.querySelector('.fav');
    if (!b) return;
    b.classList.toggle('on', on);
    b.setAttribute('aria-pressed', String(on));
    b.textContent = on ? '★' : '☆';
    b.title = on ? '取消收藏' : '收藏这条色阶';
  });
}
/* 同上，单色那一份：收藏状态变了，**所有**显示这个色的 chip 的 ★ 都要跟着变。
   同一个色可能在「传统色」「CSS」「xkcd」「收藏页」出现多次，各写各的会打架
   （一处亮着 ★、另一处还是 ☆）。菜单里的收藏与 chip 上的 ★ 写的是同一份状态，
   两处都走这里——这也是 07 里 chip ★ 点击处理器的唯一写入口。 */
function syncColorFavChips(hex, on) {
  const h = String(hex || '').toUpperCase();
  /* 直接按色值选，而不是把全站 1623 枚 chip 都捞出来再逐个比——为一个 chip 的状态
     去扫全站代价太大。同一个色确实会出现多次（传统色 / CSS / xkcd / 收藏页各一枚），
     所以用 querySelectorAll 一次选中全部匹配项，不是只取第一个。
     属性选择器带 i 标志（大小写不敏感）：这里必须与 toUpperCase 的口径一致，
     否则 data-hex 存着小写 hex 时就选不中了。 */
  const chips = $$('.chip[data-hex="' + CSS.escape(h) + '" i]');
  chips.forEach(chip => {
    const b = chip.querySelector('.unfav');
    if (!b) return;
    b.setAttribute('aria-pressed', String(on));
    b.style.color = on ? 'var(--fav)' : '';
    b.style.opacity = on ? '1' : '';
    const nm = chip.dataset.label || h;
    b.title = on ? '取消收藏' : '收藏此色';
    b.setAttribute('aria-label', (on ? '取消收藏' : '收藏') + ' ' + nm);
  });
}

/* 最近复制条：可能是颜色，也可能是代码/整组文本 */
function recentCtxItems(chip) {
  const val = chip.dataset.val || '';
  if (/^#[0-9a-fA-F]{6}$/.test(val)) {
    /* 纯颜色记录：给单色那组 + 「收藏该色」——
       最近复制条是「刚复制过的东西」，顺手留住它是这里最自然的一个动作。 */
    const meta = metaByHex(val);
    return colorCtxItems(val, '', { fav: { name: (meta && meta.name) || val, hex: val } });
  }
  // 名称 / RGB 记录：值里没有 HEX，色值由记录自带的 hex 给出
  const hex = chip.dataset.hex || firstHexOf(val);
  const items = [{ label: '复制该记录', hint: val, act: () => copyText(val, '', 'color', hex) }];
  if (hex) items.push({ sep: true }, { label: '查近似色', hint: hex, act: () => openSimilar(hex, '') });
  return items;
}

/* 找一个「能接程序化焦点」的元素：往上找到第一个带 tabindex 属性的祖先，
   或原生可聚焦元素（button / a[href] / input / select / textarea）。
   为什么不能直接用 e.target：右键落在色块 <i class="c">、chip 里的 <div class="box">
   这类**不可聚焦**的子节点上，对它们调 focus() 是空操作——焦点就永久掉回 <body>。
   注意：tabindex="-1" 也要认——色板卡 / chip / 色标不占 Tab 停靠点，但**可以**被
   程序化聚焦。 */
function focusableAncestor(el) {
  let n = el;
  while (n && n.nodeType === 1 && n !== document.body) {
    if (n.hasAttribute('tabindex') ||
        /^(BUTTON|A|INPUT|SELECT|TEXTAREA)$/.test(n.tagName)) return n;
    n = n.parentElement;
  }
  return null;
}
function ctxShow(x, y, items, srcEl) {
  const m = $('#ctxMenu');
  if (!m || !items || !items.length) return;
  m.innerHTML = '';
  items.forEach(it => {
    if (it.sep) { m.appendChild(document.createElement('hr')); return; }
    const b = document.createElement('button');
    b.type = 'button';
    b.setAttribute('role', 'menuitem');
    b.disabled = !!it.disabled;
    const s = document.createElement('span');
    s.textContent = it.label;
    b.appendChild(s);
    if (it.hint) {
      /* hint 截断：菜单项的副标题会被读屏完整念出来，而「最近复制条」的记录值最长可达
         RECENT_MAX（4000）字——念四千个字不是提示，是噪音。视觉上靠 CSS 省略号截了，
         这里把**文本本身**也截到 60 字，完整内容放 title（悬停可见）。 */
      const c = document.createElement('span');
      c.className = 'ch';
      const full = String(it.hint);
      c.textContent = full.length > 60 ? full.slice(0, 60) + '…' : full;
      if (full.length > 60) b.title = full;
      b.appendChild(c);
    }
    b.addEventListener('click', ev => { ev.preventDefault(); ev.stopPropagation(); ctxClose(); if (it.act) it.act(); });
    m.appendChild(b);
  });
  m.hidden = false;
  ctxOpen = true;
  ctxSrcEl = srcEl || null;
  ctxFocusEl = focusableAncestor(srcEl) || srcEl || null;
  ctxAt = Date.now();
  // 贴光标；越界则翻到另一侧，仍越界则贴边
  const r = m.getBoundingClientRect(), PAD = 8;
  let left = x, top = y;
  if (left + r.width > innerWidth - PAD) left = x - r.width;
  if (top + r.height > innerHeight - PAD) top = y - r.height;
  m.style.left = Math.round(Math.max(PAD, Math.min(left, innerWidth - r.width - PAD))) + 'px';
  m.style.top = Math.round(Math.max(PAD, Math.min(top, innerHeight - r.height - PAD))) + 'px';
  const f = m.querySelector('button:not(:disabled)');
  if (f) f.focus({ preventScroll: true });
}
/* 菜单只有两种打开方式：右键事件（按坐标定位）与长按（按 touchstart 的坐标定位）——
   没有「以元素为锚点打开」的第三种入口。 */
function ctxClose() {
  /* 菜单没开就**连 DOM 都不用查**：这个函数挂在 scroll / wheel / blur / resize 上，
     滚动一次就调一次（触摸板惯性滚动尤其密集）——每次都 querySelector('#ctxMenu')
     纯属白做。ctxOpen 是菜单开合的唯一真值（开时置 true、关时置 false）。 */
  if (!ctxOpen) return;
  const m = $('#ctxMenu');
  if (!m || m.hidden) return;
  /* 焦点还给**可聚焦的祖先**（ctxFocusEl）：来源元素常常是不可聚焦的子节点
     （色块 <i class="c">、chip 里的 <div class="box">），对它们调 focus() 是空操作 →
     焦点永久掉回 <body>，「关掉菜单后按 Tab 从色块处接着走」这条修复等于没有。 */
  const back = ctxFocusEl || ctxSrcEl;   // 清空 innerHTML 会连焦点一起毁掉，先记住来源
  m.hidden = true;
  m.innerHTML = '';
  ctxOpen = false;
  ctxSrcEl = null;
  ctxFocusEl = null;
  // 长按抑制只该压住「长按抬手时补发的那一次 click」；菜单一关就该作废，否则用户关掉菜单
  // 再点同一色块时，这一会被吞掉。
  lpSuppressEl = null;
  // 焦点归还给触发元素：否则清空菜单后焦点掉到 <body>，再按 Tab 就从文档开头重新走，
  // 而不是从色块处接着走。
  if (back && document.contains(back) && typeof back.focus === 'function')
    back.focus({ preventScroll: true });
}

/* 元素 → 菜单项（右键与长按共用一套解析规则） */
function ctxItemsFor(el) {
  if (!el || !el.closest) return null;
  const q = s => el.closest(s);
  let m;
  if ((m = q('.rchip[data-val]'))) return recentCtxItems(m);
  if ((m = q('.simitem[data-hex]'))) return colorCtxItems(m.dataset.hex, '', null);
  if ((m = q('.psw[data-hex]'))) return colorCtxItems(m.dataset.hex, '图片主色', null);
  if ((m = q('.pn[data-hex]'))) return colorCtxItems(m.dataset.hex, '近似命名色', null);
  if ((m = q('.chip[data-hex]'))) {
    /* 单色 chip：单色那组 + 「收藏该色」（chip 右上角就有 ★，菜单里再给一条——
       触屏长按是唯一够得着的路）。首项也补「预览该色明度阶」——**结果区网格里的三色面**
       （单色 chip / 色板色块 / 色阶色标）的菜单首项一致。 */
    return colorCtxItems(m.dataset.hex, m.dataset.label,
      { name: m.dataset.nm, previewRamp: true, fav: { name: m.dataset.label, hex: m.dataset.hex } });
  }
  if ((m = q('#demoDots i[data-hex]'))) return colorCtxItems(m.dataset.hex, currentPreview().name, null);
  if ((m = q('.cmb .strip .s[data-hex]'))) return rampCtxItems(m.closest('.cmb'), m);
  if ((m = q('.pal .sw .c[data-hex]'))) {
    /* 色板里的色块：这一枚的单色那组 + 它所属那一整组的动作（与色阶色标同构） */
    const card = m.closest('.pal');
    const items = colorCtxItems(m.dataset.hex, (card && card.dataset.sel) || '', { previewRamp: true });
    const grp = card ? palGroupCtxItems(card) : [];
    if (grp.length) items.push({ sep: true }, ...grp);
    return items;
  }
  if ((m = q('.pal'))) return palGroupCtxItems(m);
  /* 色阶卡空白处（标题行 / 名字）→ 整条色阶的那一组动作 */
  if ((m = q('.cmb'))) return rampCtxItems(m, null);
  return null;
}

/* ===== 全局接线：右键 / 长按 / 键盘 打开复制菜单 ===== */
let lpTimer = null, lpTarget = null, lpXY = null, lpSuppressEl = null, lpSuppressUntil = 0;
function lpCancel() {
  if (lpTimer) clearTimeout(lpTimer);
  lpTimer = null; lpTarget = null; lpXY = null;
}
document.addEventListener('contextmenu', e => {
  lpCancel();
  const items = ctxItemsFor(e.target);
  if (!items || !items.length) return;   // 不是可复制的色块 → 保留浏览器原生菜单
  e.preventDefault();
  // 长按已开过菜单（触屏会先触发计时器、再补发原生 contextmenu）：不重复开
  if (ctxOpen && ctxSrcEl && Date.now() - ctxAt < 900 &&
      (ctxSrcEl === e.target || (ctxSrcEl.contains && ctxSrcEl.contains(e.target)))) return;
  // 键盘触发（菜单键 / Shift+F10）的 contextmenu 坐标为 0 → 贴到目标元素下方
  let x = e.clientX, y = e.clientY;
  if (!x && !y) {
    const r = e.target.getBoundingClientRect ? e.target.getBoundingClientRect() : null;
    x = r ? r.left : 40; y = r ? r.bottom : 40;
  }
  ctxShow(x, y, items, e.target);
});
/* 触屏：长按 450ms 弹同一菜单；移动超过 12px 视为滚动，取消 */
document.addEventListener('touchstart', e => {
  if (e.touches.length !== 1) return;
  lpTarget = e.target;
  lpXY = { x: e.touches[0].clientX, y: e.touches[0].clientY };
  if (lpTimer) clearTimeout(lpTimer);
  lpTimer = setTimeout(() => {
    lpTimer = null;
    const el = lpTarget, pt = lpXY;
    lpTarget = null; lpXY = null;
    if (!el || !pt) return;
    const items = ctxItemsFor(el);
    if (!items || !items.length) return;
    ctxShow(pt.x, pt.y, items, el);
    // 抑制长按结束后浏览器补发的那一次 click（只压色块自身，菜单项点击不受影响）
    lpSuppressEl = el;
    lpSuppressUntil = Date.now() + 700;
  }, 450);
}, { passive: true });
document.addEventListener('touchmove', e => {
  if (!lpXY || !e.touches.length) return;
  const t = e.touches[0];
  if (Math.abs(t.clientX - lpXY.x) > 12 || Math.abs(t.clientY - lpXY.y) > 12) lpCancel();
}, { passive: true });
['touchend', 'touchcancel'].forEach(ev => document.addEventListener(ev, () => {
  /* 抑制窗口从**抬手**起算，不从弹菜单那一刻：长按弹出菜单后手指常会继续按 1 秒以上
     才抬起，从弹出时刻 +700ms 起算，浏览器在抬手后补发的 click 到达时窗口早已过期——
     抑制失效，补发的 click 会触发色块的左键动作（复制 / 选卡），刚弹出的菜单还没看清
     就又多了一次操作。 */
  if (lpSuppressEl && ctxOpen) lpSuppressUntil = Date.now() + 700;
  lpCancel();
}, { passive: true }));
/* 长按后补发的 click 不应触发别的动作 */
document.addEventListener('click', e => {
  if (!lpSuppressEl || Date.now() > lpSuppressUntil) return;
  const t = e.target;
  if (!(t === lpSuppressEl || (lpSuppressEl.contains && lpSuppressEl.contains(t)))) return;
  lpSuppressEl = null;
  e.stopPropagation(); e.preventDefault();
}, true);
/* 点菜单外 / Esc / 滚动 → 关闭 */
document.addEventListener('pointerdown', e => {
  if (ctxOpen && !(e.target.closest && e.target.closest('#ctxMenu'))) ctxClose();
}, true);
document.addEventListener('keydown', e => {
  if (!ctxOpen) return;
  const m = $('#ctxMenu');
  // Esc 只关菜单（不再冒泡去关浮层/清搜索）
  if (e.key === 'Escape' || e.key === 'Esc') { e.preventDefault(); e.stopPropagation(); ctxClose(); return; }
  if (e.key === 'Tab') { ctxClose(); return; }
  const items = Array.from(m.querySelectorAll('button:not(:disabled)'));
  if (!items.length) return;
  const i = items.indexOf(document.activeElement);
  /* i 可能是 -1（菜单里一个可聚焦项都没有时）：菜单打开时会把焦点落在第一枚可用按钮上，
     但焦点仍可能丢——点菜单的空白处（padding）会把焦点挪到 body，这时 indexOf 给出 -1。
     注意：ArrowUp 在 i < 0 时会落在**倒数第二项**上（最后一项被跳过），而「从没有焦点往上」
     本该停在最后一项——所以把 i < 0 当作「还没进菜单」，ArrowUp 落在最后一项
     （与 ArrowDown 落在第一项对称）。 */
  const idx = i < 0 ? 0 : i;
  if (e.key === 'ArrowDown') { e.preventDefault(); e.stopPropagation(); items[i < 0 ? 0 : (idx + 1) % items.length].focus(); }
  else if (e.key === 'ArrowUp') { e.preventDefault(); e.stopPropagation(); items[i < 0 ? items.length - 1 : (idx - 1 + items.length) % items.length].focus(); }
  else if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); e.stopPropagation(); }
  else if (e.key === 'Home') { e.preventDefault(); e.stopPropagation(); items[0].focus(); }
  else if (e.key === 'End') { e.preventDefault(); e.stopPropagation(); items[items.length - 1].focus(); }
}, true);
window.addEventListener('scroll', ctxClose, true);
window.addEventListener('wheel', ctxClose, { passive: true });
window.addEventListener('blur', ctxClose);
/* 窗口尺寸变了，菜单要跟着关：菜单是 fixed 定位（贴光标 / 贴元素下方），窗口一变窄变矮，
   它就可能落到视口外面（甚至被裁掉一半），还挡在那儿。 */
window.addEventListener('resize', ctxClose);
