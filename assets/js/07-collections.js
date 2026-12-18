/* 集合类页面：我的收藏（localStorage 导入/导出）、单色集合引擎（makeCollection）、
   渐变色分区（renderGrad）、chip/色标点击委托；搜索词统一来自全局 #curSearch。
   分面按钮由 buildFacets() 建进顶部筛选面板 #filterBar，FACET（02-store）是唯一真值。 */
/* ===== 分区: 我的收藏（色板 + 单色，localStorage，导入/导出） ===== */
/* 收藏视图的搜索词用全局 curState.q，收藏类型条件在 FACET.favKind。 */
const FAV_EXPORT_VER = 1;
let FAV_TOTAL = -1;  // 最近一次 renderFavs 的命中数（-1 = 尚未渲染过），供全局计数/分区导航用

/* 解析导入的 JSON：宽松校验，返回 {ok, faves, bad, dup, total}；
   bad = 认不出来的条数，dup = 文件里自己重复的条数，total = 文件里一共写了多少条 */
function parseFavImport(json) {
  /* 名字长度上限统一到 FAV_NAME_MAX（80）：常量在 02-store.js（最先加载），本文件与 02
     的读写端共用同一个，两条入口同一把尺。注意：读盘侧与写盘侧也要用同一个上限，
     否则长色板名能导出、能读盘，却在导入时被判成「无效条目」整条丢掉。 */
  let data;
  try { data = JSON.parse(json); } catch(e) { return { ok: false, err: '不是合法的 JSON 文件' }; }
  // 支持两种顶层格式：{version, faves:[…]}（本页导出）或直接一个数组
  const arr = Array.isArray(data) ? data : (data && Array.isArray(data.faves) ? data.faves : null);
  if (!arr) return { ok: false, err: '缺少收藏列表（应为 {version, faves: […]} 或数组）' };
  const faves = [];
  let bad = 0;      // 认不出来的条目（格式不对 / 库里没有这个名）
  let dup = 0;      // 文件里**自己重复**的条目（同一份文件里出现两次）
  const total = arr.length;   // 文件里一共写了多少条
  // seen 用无原型对象当集合：普通对象上 seen['constructor'] 是继承来的函数（truthy），
  // 会把第一条叫「constructor」的条目误判成重复
  const seen = Object.create(null);
  /* 带色值的「只在本机存在过」的色板名（导出文件里的 sessionPals）：
     逐条校验时这些名字要算「库里真有」，收藏条目才不会被丢。
     注意：库里已有的名字以库的定义为准，不采纳文件的色值（防外发文件篡改标准色板）。 */
  const extraNames = [];
  /* 文件自带的色值先收起来而不是当场 regPal：解析发生在用户点「确认导入」之前，
     此时登记名字等于「取消导入」也留下了色板。
     真正的登记挪到确认那一步（见 impExtraColors）。 */
  const extraColors = Object.create(null);
  const extra = (data && !Array.isArray(data) && data.sessionPals && typeof data.sessionPals === 'object')
    ? data.sessionPals : null;
  if (extra) {
    arr.forEach(x => {
      if (typeof x !== 'string' || !x.trim()) return;
      const nm = canonPal(x.trim());
      if (!nm || nm.length > FAV_NAME_MAX || Object.prototype.hasOwnProperty.call(PAMAP, nm)) return;
      const v = Object.prototype.hasOwnProperty.call(extra, nm) ? extra[nm] : null;
      if (Array.isArray(v) && v.length && v.length <= 64 &&
          v.every(c => typeof c === 'string' && /^#?[0-9a-fA-F]{6}$/.test(c.trim()))) {
        extraColors[nm] = v.map(c => { const h = c.trim().replace(/^#/, '').toUpperCase(); return '#' + h; });
        /* 名字去重：extraNames 是集合语义，文件里同名会话色板出现多次只 push 一次，
           否则导入确认那步 sessFavSet 会被重复调用。 */
        if (extraNames.indexOf(nm) < 0) extraNames.push(nm);
      }
    });
  }
  arr.forEach(x => {
    // 裸 HEX 字符串（#8B0000 / 8B0000）按单色处理，避免被当成色板名混进来
    const hexish = typeof x === 'string' && /^#?[0-9a-fA-F]{6}$/.test(x.trim());
    if (hexish) x = { name: '', hex: x.trim() };
    if (typeof x === 'string' && x.trim() && x.trim().length <= FAV_NAME_MAX &&
        (Object.prototype.hasOwnProperty.call(PAMAP, canonPal(x.trim())) ||
         Object.prototype.hasOwnProperty.call(extraColors, canonPal(x.trim())))) {   // 色板名：必须库里真有（或文件自带色值）
      // 折算到现名（改名兼容，见 PAL_RENAME）：老收藏文件里存的还是改名前的名字，
      // 不折算就查不到色板，整条会被当成无效条目丢掉。
      const pn = canonPal(x.trim());
      // 去重键取自最终存下的名字（不是原始字符串）：否则「老名」与「现名」
      // 两条会算成两条，实际是同一组色板。
      const k = 'p:' + pn;
      if (!seen[k]) { seen[k] = 1; faves.push(pn); } else dup++;
    } else if (x && typeof x === 'object' && typeof x.hex === 'string') {
      const m = x.hex.trim().match(/^#?([0-9a-fA-F]{6})$/);
      if (m) {
        const hex = '#' + m[1].toUpperCase();
        const k = 'c:' + hex;
        /* 名字只认字符串：String(对象) 在「对象自己的 toString 不可调用」时会抛 TypeError，
           而这样的 name 在 JSON 里就能写出来（{"name":{"toString":1}}）。注意：异常从
           FileReader.onload 逃出去时用户选完文件「什么都不发生」（与 02 读盘同一口径）。 */
        const nm = (typeof x.name === 'string' && x.name.trim()) ? x.name : hex;
        if (!seen[k]) { seen[k] = 1; faves.push({ name: nm.slice(0, FAV_NAME_MAX), hex }); } else dup++;
      } else bad++;
    } else if (x && typeof x === 'object' && typeof x.cmap === 'string' && x.cmap.trim()) {
      /* 色阶收藏 {cmap: 名}：名字必须在库里真有（GRAD_ALL），否则是画不出来的悬空收藏。
         旧名折算到现名（见 RAMP_RENAME），与色板收藏的 canonPal 同一套做法。 */
      const nm = canonRamp(x.cmap.trim().slice(0, FAV_NAME_MAX));
      const en = GRAD_ALL.find(g => g.name === nm);
      if (en) {
        const k = 'r:' + nm;
        if (!seen[k]) { seen[k] = 1; faves.push({ cmap: nm }); } else dup++;
      } else bad++;
    } else bad++;
  });
  /* 一条都没认出来 = 失败要说清楚：区分「全是无效条目」（bad > 0）与
     「文件本身就是空的」（bad = 0），后者不能说成「条目均已存在，无需导入」。 */
  if (!faves.length) {
    return { ok: false, err: bad
      ? '文件里没有可识别的收藏条目（需要色板名、{name, hex} 或 {cmap: 色阶名}）'
      : '文件里没有收藏条目（空文件）', bad, dup, total };
  }
  /* 把「文件里写了多少条」「认出多少条」「重复多少条」「无效多少条」分开报：
     重复的条目不是无效数据，用户看到的条数必须与自己的文件对得上。 */
  return { ok: true, faves, bad, dup, total, extraNames, extraColors };
}

function favExport() {
  if (!FAVS.length) { toast('还没有收藏任何内容'); return; }
  /* 收藏里引用到快照名（会话临时色板，见 02 sessFavGet）时随文件带上色值：
     换设备后「按名」查无此板，不带色值这条收藏会在导入端被整条丢弃。
     库里已有的名字不受影响（导入端库定义优先）。 */
  const snaps = sessFavGet();
  let sessionPals = null;
  FAVS.forEach(x => {
    if (typeof x !== 'string' || !Object.prototype.hasOwnProperty.call(snaps, x)) return;
    /* 无原型对象：色板名来自收藏数据，导入的文件能带出任意名字——普通对象上的
       `sessionPals['__proto__'] = [...]` 会走 Object.prototype 的 __proto__ setter
       （不新建自有属性），JSON.stringify 于是吐出 "{}"，色值整条丢失。 */
    if (!sessionPals) sessionPals = Object.create(null);
    sessionPals[x] = PAMAP[x] || snaps[x];
  });
  const payload = { app: 'GUAN 学术配色指南', version: FAV_EXPORT_VER, exported: new Date().toISOString().slice(0, 10), faves: FAVS };
  if (sessionPals) payload.sessionPals = sessionPals;
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'color-favs-' + new Date().toISOString().slice(0, 10) + '.json';
  document.body.appendChild(a); a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 400);
  toast('已导出 ' + FAVS.length + ' 条收藏');
}

/* 导入浮层：选文件 → 预览 → 确认合并（重复跳过） */
let impPending = null;
let impExtra = [];   // 本次文件带来的「库外名 + 自带色值」名字（见 parseFavImport extraNames）
let impExtraColors = Object.create(null);   // 上面这些名字对应的色值（确认导入时才登记进 PAMAP）
function openImport(data) {
  overlayOpen($('#impWrap'));
  /* 解析外面兜一层 try：解析抛异常时 hidden = false 那行到不了，
     浮层被 overlayOpen 打开却仍是 hidden，用户选完文件「什么都不发生」。
     兜住之后走「导入失败」那条路：消息写进浮层。 */
  let res;
  try {
    res = parseFavImport(data);
  } catch (e) {
    res = { ok: false, err: '文件结构异常（' + ((e && e.message) || '未知错误') + '）' };
  }
  if (!res.ok) {
    $('#impMeta').textContent = '';
    $('#impBody').innerHTML = '<div class="empty" style="margin:16px 0">导入失败：' + esc(res.err) + '</div>';
    $('#impHint').textContent = '';
    $('#impConfirm').hidden = true;
    impPending = null;
    impExtra = [];
    impExtraColors = Object.create(null);
  } else {
    impPending = res.faves;
    impExtra = res.extraNames || [];
    impExtraColors = res.extraColors || Object.create(null);
    /* 去重键统一走 favKey（色板按名 / 单色按 HEX / 色阶按名） */
    const exist = {};
    FAVS.forEach(x => { exist[favKey(x)] = 1; });
    const fresh = res.faves.filter(x => !exist[favKey(x)]);
    const pals = fresh.filter(isPalFav).length;
    const ramps = fresh.filter(isRampFav).length;
    const cols = fresh.length - pals - ramps;
    /* 条数按「文件里写了多少条」报，重复与无效分开说。
       注意：「文件内重复」与下面「与现有 N 条重复的自动跳过」是两回事：
       前者是文件自己写了同一条两次，后者是与本地已有收藏撞了。 */
    const impBits = ['文件里共 ' + (res.total != null ? res.total : res.faves.length) + ' 条'];
    if (res.dup) impBits.push('文件内重复 ' + res.dup + ' 条');
    if (res.bad) impBits.push('无法识别 ' + res.bad + ' 条');
    $('#impMeta').textContent = impBits.join('，');
    $('#impBody').innerHTML =
      '<div class="impal">新增 <b style="color:var(--accent)">' + fresh.length + '</b> 条：色板 ' + pals + '、单色 ' + cols + '、色阶 ' + ramps +
      '（与现有 ' + FAVS.length + ' 条重复的自动跳过）</div>' +
      fresh.slice(0, 40).map(x => isPalFav(x)
        ? '<span class="rchip" style="margin:2px">▦ ' + esc(x) + '</span>'
        : isRampFav(x)
          ? '<span class="rchip" style="margin:2px">▤ ' + esc(x.cmap) + '</span>'
          : '<span class="rchip" style="margin:2px"><i style="background:' + esc(x.hex) + '"></i>' + esc(x.name) + '</span>').join('') +
      (fresh.length > 40 ? '<span class="rchip" style="margin:2px">…等 ' + fresh.length + ' 条</span>' : '');
    $('#impHint').textContent = fresh.length ? '确认后合并进本地收藏，不影响其他浏览器数据。' : '所有条目均已存在，无需导入。';
    $('#impConfirm').hidden = !fresh.length;
  }
  $('#impWrap').hidden = false;
  $('#impClose').focus();
}
function closeImport() { $('#impWrap').hidden = true; impPending = null; impExtra = []; impExtraColors = Object.create(null); overlayClose($('#impWrap')); }

/* 收藏条目是否命中搜索词。色板收藏：名字 + 该色板的完整搜索域（别名 / 说明 /
   来源名 / HEX），与多色组合类型的 palMatchQ 同一套口径。
   单色收藏：名字 + HEX；name 缺失（手改 localStorage）也不能炸。 */
function favMatchQ(x, q) {
  if (!q) return true;
  if (isPalFav(x)) {
    if (String(x).toLowerCase().includes(q)) return true;
    const pm = PAL_INDEX.find(p => p.name === x);
    return !!(pm && palMatchQ(pm, q));
  }
  /* 色阶收藏按名字匹配（跟色板一个口径），旧名折算到现名后也能搜到。
     搜索域与色阶页对齐：来源库名 / 分类显示名 / 别名 / 类型名 / 旧名 / 场景名——
     这些词就印在它自己的筛选按钮上，收藏页也得认。 */
  if (isRampFav(x)) {
    const cm = String(canonRamp(x.cmap) || '').toLowerCase();
    if (cm.includes(q)) return true;
    if (String(x.cmap || '').toLowerCase().includes(q)) return true;
    const en = GRAD_ALL.find(g => g.name === canonRamp(x.cmap));
    return !!(en && typeof rampMatchQ === 'function' && rampMatchQ(en, q));
  }
  const nm = String(x.name || '').toLowerCase();
  const hx = String(x.hex || '').toLowerCase();
  return nm.includes(q) || hx.includes(q);
}
/* 一条收藏能不能画出来。色板收藏存的是名字：PAMAP 里查不到（导入文件自带了
   本站没有的色板名、或手改过 localStorage）就画不出卡片。
   注意：计数也要跳过，否则徽标写 3、列表只有 2（「徽标说的」≠「点了得到的」）。 */
function favDrawable(x) {
  /* 色阶收藏要能在库里查到同名的色阶才画得出（跟色板同理）。 */
  if (isRampFav(x)) {
    const en = GRAD_ALL.find(g => g.name === canonRamp(x.cmap));
    return !!(en && en.colors && en.colors.length);
  }
  if (!isPalFav(x)) return true;
  const c = PAMAP[x];
  return Array.isArray(c) && c.length > 0;
}

/* 收藏计数：与渲染同一套判定（favMatchQ + favDrawable），
   避免「渲染后徽标」与「初次填充徽标」两套口径。三类收藏各一个计数。 */
function favCounts(q) {
  const list = FAVS.filter(x => favMatchQ(x, q) && favDrawable(x));
  return {
    pal: list.filter(isPalFav).length,
    col: list.filter(x => !isPalFav(x) && !isRampFav(x)).length,
    ramp: list.filter(isRampFav).length
  };
}

/* 「收藏类型」按钮徽标的唯一写法：初次构建（buildFacets）与每次渲染（renderFavs）
   都走这里，两处的数字必须一致。
   选中的类型同样显示徽标，与面板里其它单选组同一口径。 */
function syncFavKindCounts(fc, kind) {
  const nPal = fc.pal, nCol = fc.col, nRamp = fc.ramp;
  $$('#fvKind .fbtn').forEach(x => {
    const on = x.dataset.v === kind;
    const n = x.dataset.v === 'all' ? nPal + nCol + nRamp
      : x.dataset.v === 'pal' ? nPal : x.dataset.v === 'color' ? nCol : nRamp;
    /* 单位按收藏的类型：色板=组 / 单色=种颜色 / 色阶=条（与结果区抬头同一套词）。
       注意：「全部」把三种混在一起，没有一个单位说得通，用「项」——
       既不冒充色板也不冒充单色。 */
    const unit = countUnit(x.dataset.v);
    setBtnCount(x, n, unit);
    dimIfZero(x, on, n, x.dataset.v);
  });
}

function renderFavs() {
  const body = $('#fvBody');
  /* 焦点守护：收藏视图每次都整块重建 #fvBody，取消收藏后重绘会销毁焦点节点，
     键盘用户于是掉回 <body>、停靠点回到第一项。
     先记下焦点条目的身份（单色按 HEX、色板/色阶按名字），重绘后按身份找回。 */
  const af = document.activeElement;
  let focusId = null;
  if (af && body && body.contains(af)) {
    const chip = af.closest('.chip');
    const card = af.closest('.pal');
    const cmb = af.closest('.cmb');
    if (chip) focusId = 'c:' + chip.dataset.hex;
    else if (card) focusId = 'p:' + card.dataset.sel;
    else if (cmb) focusId = 'r:' + cmb.dataset.cmap;
  }
  /* 焦点归还：重绘之后按身份找回同一条目。注意：① .cmb 本身不可聚焦（没有 tabindex），
     焦点与停靠点都得交给块里的色标；② 这条收藏刚被取消时按身份必然查不到，
     焦点不能丢回 <body>——依次交给同组里剩下的第一项、任意剩下的第一项、结果区容器。 */
  const restoreFocus = () => {
    if (!focusId || !body) return;
    const want = focusId.slice(2);
    const kind0 = focusId[0];   // c = chip · p = palette · r = ramp
    /* 名字可能含引号等选择器敏感字符（导入的收藏文件可自带任意名字）：直接拼进属性
       选择器会让 querySelector 抛「不是合法选择器」，而这一句在挂监听之前，
       整个收藏视图变成死区。一律用 CSS.escape 转义（与 06 里卡片定位同一口径）。 */
    const target = kind0 === 'c'
      ? body.querySelector('.chip[data-hex="' + CSS.escape(want) + '"]')
      : kind0 === 'r'
        ? body.querySelector('.cmb[data-cmap="' + CSS.escape(want) + '"]')
        : body.querySelector('.pal[data-sel="' + CSS.escape(want) + '"]');
    if (target) {
      const container = kind0 === 'c' ? body.querySelector('.chips')
        : kind0 === 'r' ? body.querySelector('#fvRamps')
        : body.querySelector('.palgrid');
      const focusEl = kind0 === 'r' ? target.querySelector('.strip .s') : target;
      if (!focusEl || !container) return;
      focusEl.focus({preventScroll: true});
      rovingStop(focusEl, container);
      return;
    }
    /* 这条被取消了：同组里剩下的第一项 → 任意剩下的第一项 → 结果区容器 */
    const sameKind = kind0 === 'c' ? '.chips .chip'
      : kind0 === 'r' ? '#fvRamps .strip .s'
      : '.palgrid .pal';
    let fb = body.querySelector(sameKind);
    if (!fb) fb = body.querySelector('.palgrid .pal, #fvRamps .strip .s, .chips .chip');
    if (fb) { fb.focus({preventScroll: true }); return; }
    body.setAttribute('tabindex', '-1');
    body.focus({preventScroll: true});
  };
  /* 搜索词口径与其余引擎一致：trim + toLowerCase。favMatchQ 自己不做归一，
     而 curState.q 从 hash 进来时只 lowerCase 过、没 trim——
     于是 #fav=1&q=%20red%20 在收藏视图里一个都搜不到。 */
  const q = (curState.q || '').trim().toLowerCase();
  const kind = FACET.favKind;
  const pals = [], cols = [], ramps = [];
  FAVS.forEach(x => {
    if (isPalFav(x)) {
      if (!favMatchQ(x, q)) return;
      if (kind === 'color' || kind === 'ramp') return;
      // PAMAP 是无原型对象：收藏里若存了不存在的色板名（导入文件可自带任意名字），
      // 这里拿到 undefined，不能拿它去画卡片——直接跳过这一条。
      const colors = PAMAP[x];
      if (!Array.isArray(colors) || !colors.length) return;
      pals.push({ name: x, colors });
    } else if (isRampFav(x)) {
      /* 色阶收藏 {cmap: 名}：库里没有这个名字的条目画不出来，跟色板一样直接跳过
         （计数也跳过，徽标不能比列表多）。 */
      if (!favMatchQ(x, q)) return;
      if (kind === 'pal' || kind === 'color') return;
      const en = GRAD_ALL.find(g => g.name === canonRamp(x.cmap));
      if (!en || !en.colors || !en.colors.length) return;
      ramps.push(en);
    } else {
      if (!favMatchQ(x, q)) return;
      if (kind === 'pal' || kind === 'ramp') return;
      cols.push(x);
    }
  });
  // 类型按钮补计数（分面：忽略类型本身，只按搜索词算）。
  syncFavKindCounts(favCounts(q), kind);
  if (!FAVS.length) {
    // 空态统一由结果区的 #curEmpty 出（文案见 06 的 renderEmptyState），这里只把列表清空
    body.innerHTML = '';
    FAV_TOTAL = 0;
    if (typeof renderResultCnt === 'function' && curState.favOnly) renderResultCnt(0, countUnit('fav'));
    if (typeof reportEmptyState === 'function') reportEmptyState('fav', 0);
    restoreFocus();   // 取消的是最后一条收藏：焦点交给结果区容器，别掉回 body
    return;
  }
  if (!pals.length && !cols.length && !ramps.length) {
    // 与「还没有收藏」一样，空态统一由结果区的 #curEmpty 出（避免两处空态并存）
    body.innerHTML = '';
    FAV_TOTAL = 0;
    if (typeof renderResultCnt === 'function' && curState.favOnly) renderResultCnt(0, countUnit('fav'));
    // 筛零时必须报命中数：否则「收藏类型→单色」但收藏里没有单色时，
    // 结果区一片空白且 #curEmpty 不出现——用户看不到任何提示
    if (typeof reportEmptyState === 'function') reportEmptyState('fav', 0);
    restoreFocus();
    return;
  }
  const total = pals.length + cols.length + ramps.length;
  FAV_TOTAL = total;
  // 命中数只显示当前类型的（结果区抬头 #curCnt）
  if (typeof renderResultCnt === 'function' && curState.favOnly) renderResultCnt(total, countUnit('fav'));
  if (typeof reportEmptyState === 'function') reportEmptyState('fav', total);
  let html = '';
  // 扁平列表：类型（色板 / 单色 / 色阶）的区分交给筛选面板里的「类型」条件
  if (pals.length) {
    /* 收藏页的色板卡，操作按钮的可及名必须带色板名：每张卡都贡献两个同名按钮，
       读屏用户分不出是哪个色板（主结果区的色板卡、色阶块与单色 chip 都带名字）。
       与主结果区同一套写法。 */
    html += '<div class="palgrid">' +
      pals.map(p => {
        const colors = p.colors || [];
        const sws = colors.map(c => swatchHTML(c)).join('');
        return '<div class="pal" tabindex="-1" role="button" data-sel="' + esc(p.name) + '" data-jump="1" ' +
          'aria-keyshortcuts="Enter Space F C" ' +
          'aria-label="已收藏配色：' + esc(p.name) + '，回车在预览栏中查看，F 取消收藏，C 复制整组颜色">' +
          /* 与主结果区的色板卡同一套结构——顶栏（操作组在右上角）+ 名字行。 */
          '<div class="top"><span class="tags"></span>' +
          '<span class="ops">' +
            '<button class="fav on" tabindex="-1" aria-pressed="true" title="取消收藏" aria-label="取消收藏 ' + esc(p.name) + '">★</button>' +
            '<button class="cp" tabindex="-1" title="复制整组颜色" aria-label="复制整组颜色 ' + esc(p.name) + '"></button>' +
          '</span></div>' +
          '<div class="head"><span class="nm">' + esc(p.name) + '</span></div>' +
          (colors.length ? '<div class="desc"><span class="dt">已收藏 · 点击预览</span><span class="dn">' + colors.length + ' 色</span></div>' : '') +
          '<div class="sw">' + (sws || '<i class="c" style="background:var(--bg-soft)"><span style="color:var(--muted)">数据缺失</span></i>') + '</div></div>';
      }).join('') + '</div>';
  }
  /* 收藏的色阶与色阶列表用同一个 cmapBlock，操作组（★ / ⧉）在右上角。
     块里带事件（收藏 / 复制），所以只能挂 DOM 节点，不能拼进 innerHTML 字符串。 */
  if (ramps.length) {
    html += '<div class="cmgrid" id="fvRamps"></div>';
  }
  if (cols.length) {
    html += '<div class="chips">' +
      cols.map(x => {
        /* 收藏项只有 {name, hex}；拼音 / 中文名从库里按 HEX 反查补回来，
           使收藏页的色块与单色列表里的长得一样（见 chipHTML 的说明）。 */
        const meta = metaByHex(x.hex);
        return chipHTML({
          name: x.name, hex: x.hex,
          sub: meta ? meta.sub : null,
          zh: meta ? meta.zh : null,
          inFavView: true
        });
      }).join('') + '</div>';
  }
  body.innerHTML = html;
  /* 收藏的色阶块挂 DOM 节点（cmapBlock 自带收藏 / 复制的事件）。 */
  const rampBox = body.querySelector('#fvRamps');
  if (rampBox) ramps.forEach(en => rampBox.appendChild(cmapBlock(en.name, en.colors, en.type)));
  // 收藏视图同样是网格：各占一个 Tab 停靠点（与主结果区同一规则）
  initRovingStop(body.querySelector('.palgrid'), '.pal');
  initRovingStop(body.querySelector('.chips'), '.chip');
  initRovingStop(body.querySelector('#fvRamps'), '.strip .s');

  /* 焦点还回去：按身份找回同一条目并聚焦，同时把 Tab 停靠点带过去。
     三类条目：chip（单色，按 HEX）/ .pal（色板，按名字）/ .cmb（色阶，按名字）。 */
  restoreFocus();

  // 色板卡片：点卡片就地设为全局预览（右侧预览栏常驻，不用再跳 tab）；★ 取消收藏
  body.querySelectorAll('.pal[data-jump]').forEach(card => {
    card.addEventListener('click', e => {
      if (e.target.closest('.unfav') || e.target.closest('.ops')) return;
      const nm = card.dataset.sel;
      if (!PAMAP[nm]) { toast('该色板不在当前数据中，无法预览'); return; }
      setPreview({ kind: 'palette', name: nm, colors: PAMAP[nm] });
    });
    card.addEventListener('keydown', e => {
      if (e.target !== card) return;
      // role=button：Enter 与 Space 都要触发（div 上 Space 不会原生来一次 click）
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); card.click(); return; }
      // F = 取消收藏（卡片内 ★ 按钮退出 Tab 序后的键盘通路）
      if (e.key === 'f' || e.key === 'F') {
        e.preventDefault();
        const btn = card.querySelector('.fav');
        if (btn) btn.click();
      }
      /* C = 复制整组：卡片上的 ⧉ 按钮退出了 Tab 序（demoteInnerActions），
         键盘通路就落在这个快捷键上——与主结果区色板卡的口径一致（S / F / C 三键）。 */
      if (e.key === 'c' || e.key === 'C') {
        e.preventDefault();
        const btn = card.querySelector('.cp');
        if (btn) btn.click();
      }
    });
  });
  // 色板卡片取消收藏按钮：HTML 里 class 是 .fav.on（复用精选页星标样式），此处按 .fav 绑定
  body.querySelectorAll('.pal .fav').forEach(btn => {
    btn.addEventListener('click', e => {
      e.stopPropagation();
      toggleFav(btn.closest('.pal').dataset.sel);
      /* toggleFav 内部已同步重绘收藏视图，这里不再补一刀：
         重复全量重建（每枚 ★ 一次），量大的收藏页能感到顿挫。
         renderCurrentType 只在「底下的类型视图也要跟着变」时才有意义。 */
      if (!curState.favOnly && typeof renderCurrentType === 'function') renderCurrentType();
    });
  });
  /* 收藏的色板卡片上的 ⧉ —— 复制整组颜色（与主结果区同一动作、同一格式）。 */
  body.querySelectorAll('.pal[data-jump] .cp').forEach(btn => {
    btn.addEventListener('click', e => {
      e.stopPropagation();
      const card = btn.closest('.pal');
      const cols = PAMAP[(card && card.dataset.sel) || ''] || [];
      if (!cols.length) { toast('该色板不在当前数据中，无法复制'); return; }
      const list = cols.map(c => String(c).toUpperCase());
      /* 标签带色板名（与主结果区卡片、右键菜单同一口径）——只写「整组」的话，
         最近复制条上两套色板的两行分不出谁是谁。 */
      copyText('colors = [' + list.map(c => "'" + c + "'").join(', ') + ']',
               (card && card.dataset.sel) + ' 整组', 'palette');
    });
  });
  /* 收藏的色板卡片：色块左键 = 预览该色的明度阶（与精选页同一契约），
     复制走右键菜单。点色块不连带把整张卡片设为预览。 */
  body.querySelectorAll('.pal[data-jump] .sw').forEach(sw => {
    sw.addEventListener('click', e => {
      const c = e.target.closest('.c');
      if (!c) return;
      e.stopPropagation();
      const card = sw.closest('.pal');
      colorLeftClick(c.dataset.hex, (card && card.dataset.sel) || '');
    });
  });
  // 单色 chip：★ 取消收藏（左键预览走全局 chip 委托）
  body.querySelectorAll('.chip .unfav').forEach(btn => {
    btn.addEventListener('click', e => {
      e.stopPropagation();
      const chip = btn.closest('.chip');
      /* toggleColorFav 内部已重绘收藏视图，这里不再补一刀（避免一次点击两次全量重建）。 */
      toggleColorFav(chip.dataset.label, chip.dataset.hex);
    });
  });
}

/* #fvKind 的按钮构建 / 点击接线统一在 buildFacets()（按钮在筛选面板里） */
bindOn('#favExportBtn', 'click', favExport);
bindOn('#favImportBtn', 'click', () => {
  const inp = document.createElement('input');
  inp.type = 'file'; inp.accept = '.json,application/json';
  inp.onchange = () => {
    const f = inp.files && inp.files[0];
    if (!f) return;
    if (f.size > 2 * 1024 * 1024) { toast('文件过大（>2MB），不是有效的收藏文件'); return; }
    const rd = new FileReader();
    rd.onload = () => openImport(String(rd.result || ''));
    rd.onerror = () => toast('读取文件失败', 'err');
    rd.readAsText(f);
  };
  inp.click();
});
bindOn('#impClose', 'click', closeImport);
bindOn('#impCancel', 'click', closeImport);
bindOn('#impWrap', 'click', e => { if (e.target === e.currentTarget) closeImport(); });
bindOn('#impConfirm', 'click', () => {
  if (!impPending) return;
  /* 合并走 favsMutate：以**盘上最新内容**为基准（读-改-写），不拿内存快照整数组覆写——
     两个标签页同时开着时整数组覆写会丢条目（A 页收藏 X → 盘上 [X]；
     B 页还没收到 storage 事件、内存仍是 [] → B 页导入 Y → 写盘 [Y]，X 被抹掉）。
     其余增删路径（toggleFav / toggleColorFav / toggleRampFav）都走它，
     只有导入这一条绕开了——那正是丢条目的入口。 */
  let added = 0;
  const r = favsMutate(base => {
    const exist = Object.create(null);
    base.forEach(x => { exist[favKey(x)] = 1; });
    impPending.forEach(x => {
      const k = favKey(x);
      if (!exist[k]) { base.push(x); exist[k] = 1; added++; }
    });
    return base;
  });
  /* 文件自带色值的库外名（临时色板随收藏传过来）**现在才**登记进 PAMAP——解析阶段不登记，
     「取消导入」就不会留下任何痕迹（色板既不能被 #pal= 预览，也不会被导出带走）。
     登记后落进快照存储，这台设备刷新后也查得到；已在 FAVS 里的重复条目同样补快照。 */
  Object.keys(impExtraColors).forEach(nm => {
    const cols = impExtraColors[nm];
    if (Array.isArray(cols) && cols.length) regPal(nm, cols);
  });
  impExtra.forEach(nm => {
    if (FAVS.includes(nm) && Object.prototype.hasOwnProperty.call(PAMAP, nm)) sessFavSet(nm, PAMAP[nm]);
  });
  closeImport();
  renderFavs();
  if (typeof renderCurrentType === 'function') renderCurrentType();
  if (!r.saved) { warnNoStorage(); toast('导入失败：本地存储不可用，收藏未被保存', 'err'); return; }
  toast('已导入 ' + added + ' 条收藏');
});


/* ===== 单色集合引擎（传统色 + CSS 命名色 + xkcd 命名色 合并） ===== */
/* 单色轴的判定：来源 × 色系 × 明度 × 鲜艳度 × 白底可读 × 搜索词。命中数在内容渲染、
   分面计数、类型轴徽标、空态跨类型出口四处都要算，统一到这一份，免得「徽标说的」
   与「点了得到的」分叉。口径与 06 的 passFilter 同一套：某维传 'all' = 该维不限制。 */
function colorPass(it, o) {
  if (o.src !== 'all' && it.src !== o.src) return false;
  if (o.hue !== 'all' && it.fam !== o.hue) return false;
  /* 明度档（浅色 / 中间调 / 深色）：o.light 缺省时视为不限制——
     收藏视图与「换个类型看看」的调用点只给 src/hue/q。 */
  if (o.light && o.light !== 'all' && it.lb !== o.light) return false;
  /* 鲜艳度档（淡 / 适中 / 艳）：同上，缺省即不限制 */
  if (o.chroma && o.chroma !== 'all' && it.cb !== o.chroma) return false;
  /* 「白底可读」开关：对纯白底的对比度 ≥ 4.5（WCAG AA 正文线）。
     用固定白底而不是当前主题的纸色——这一条问「画在白底的论文图里看不看得清」，
     chip 上那个随主题变的数字答的是「配当前底色的文字行不行」。 */
  if (o.readable && it.cw < 4.5) return false;
  return colMatchQ(it, o.q);
}

/* 色阶轴的判定：来源（桶 key bucket）× 类型 ×「色盲安全」开关 × 搜索词，一份判定走四个消费方。
   「色盲安全」与多色组合页同名同义：三种色觉模拟下分得开就算通过。
   色阶判据是非相邻档位（相邻档位本就接近），阈值与站内同一把尺（CVD_MIN_DE = ΔE 5）。
   来源比的是**桶**（en.bucket）而不是出处分组（en.cat）——来源轴按桶筛。 */
function rampPass(en, o) {
  if (o.cat !== 'all' && (en.bucket || en.cat) !== o.cat) return false;
  if (o.type !== 'all' && en.type !== o.type) return false;
  if (o.cvd && rampMetric(en, 'cvd') < CVD_MIN_DE) return false;
  return rampMatchQ(en, o.q);
}

/* 名称 / HEX / 副名（拼音）/ 中文名的模糊匹配——列表、计数与类型轴条数共用同一套判定 */
function colMatchQ(it, qRaw) {
  const q = (qRaw || '').trim().toLowerCase();
  if (!q) return true;
  /* qb = 建表时算好的搜索索引（见 CFG_COLOR.items 的建表循环）：这条色所有可搜字段的
     小写化拼接，一次 includes 走完——现算的话分面计数要跑 25 遍，按一次搜索词就把
     渲染预算吃光。兜底分支（qb 不存在）逐字段现算，搜索域的内容与 qb 一致。 */
  if (it.qb) return it.qb.includes(q);
  return (it.name || '').toLowerCase().includes(q)
    || (it.hex || '').toLowerCase().includes(q)
    || (it.sub || '').toLowerCase().includes(q)
    || (it.zh || '').toLowerCase().includes(q)
    /* 来源名也进搜索域：面板上有「xkcd 命名色 / CSS 命名色 / 中国传统色」三个来源钮，
       搜「xkcd」却 0 命中，用户只会以为功能坏了。
       旧名与别名一并进域（COL_SRC_ALIAS）：搜「X11」「CSS / X11」仍要命中那 148 个 CSS 命名色。 */
    || (it.src || '').toLowerCase().includes(q)
    || srcLabel(it.src).toLowerCase().includes(q)
    || (COL_SRC_ALIAS[it.src] || []).some(a => a.toLowerCase().includes(q))
    /* 明度档名同理：面板上写着「浅色 / 中间调 / 深色」三档（浅 541 / 中 828 / 深 254），
       搜「浅色」却 0 命中——界面上看得见的字，搜索必须认 */
    || (LIGHT_ZH[it.lb] || '').includes(q)
    /* 鲜艳度档名同理（「淡 / 适中 / 艳」） */
    || (CHROMA_ZH[it.cb] || '').includes(q)
    /* 色系族名同理：面板上写着「红 / 蓝 / 绿 / 橙棕 / 黄 / 紫 / 青 / 粉紫 / 灰 / 白 / 黑」
       十一族，搜「橙棕」却 0 命中（那一族有 186 条）——界面上看得见的字，搜索必须认。 */
    || (HUE_ZH[it.fam] || '').includes(q);
}

/* 搜索结果的相关度：完全同名 → 名字/拼音/中文名以词开头 → 只是包含。
   只在有关键词时作为第一排序键，其余情况沿用常用度顺序——
   否则搜 red 时，dark red / pale red 的上百条会按色相族排在真正的 red 前面。 */
function colorSearchRank(it, q) {
  /* 三页共用的 searchRank（见 01-color-science.js）：主字段 = 名字 / 中文名 / 拼音。
     来源名 / 来源别名 / 明度档名 / 鲜艳度档名 / 色系族名只管**能不能命中**
     （过滤层），不参与排序。
     ⚠ HEX 是**例外**：它算这一颗色的「名字」——库里没有中文名的色，HEX 就是它唯一的
     标识，用户多半直接敲 6 位十六进制（'ff0000'）。所以 HEX 精确命中按第 0 档
     （完全同名）算，见下面那两行。 */
  const query = (q || '').trim().toLowerCase();
  if (!query) return 0;
  /* 色值比较**去 '#'**：it.hex 恒带 '#'，而用户多半直接敲 6 位十六进制
     （'ff0000'）——不归一的话，「完全命中」那一档永远轮不到它，
     真正的 red 会被 dark red / pale red 挤到后面。 */
  const hexKey = (it.hex || '').replace(/^#/, '').toLowerCase();
  if (hexKey && hexKey === query.replace(/^#/, '')) return 0;
  return searchRank([it.name, it.zh, it.sub, it.py], query);
}

/* 一颗单色 chip 的 HTML —— 单色列表与收藏视图共用同一份模板（两份模板会漂出可见差异）。
   opts: {name, hex, sub?, zh?, favOn?, inFavView?} */
function chipHTML(opts) {
  const hex = opts.hex;
  const name = opts.name || hex;
  const py = opts.sub ? '<i class="py" style="color:' + textOn(hex) + '">' + esc(opts.sub) + '</i>' : '';
  const zh = opts.zh ? '<b>' + esc(opts.zh) + '</b>' : '';
  const val = fmtColor(hex);
  // 对白底对比度标注（≥4.5 视为好，海报/网页直接用色参考）
  const cr = contrastRatio(hex, paperColor());
  const crCls = cr >= 4.5 ? ' good' : '';
  const crTip = '对白底对比度 ' + cr.toFixed(1) + ':1' + (cr >= 4.5 ? '，可直接配深色文字' : '，配深色文字需谨慎');
  const inFavView = !!opts.inFavView;
  // 收藏视图里的星标恒为「已收藏」；列表视图按实际收藏状态走
  const favOn = inFavView ? true : !!opts.favOn;
  const starTitle = inFavView ? '取消收藏' : (favOn ? '取消收藏' : '收藏此色');
  const starLabel = inFavView ? ('取消收藏 ' + name) : ((favOn ? '取消收藏' : '收藏') + ' ' + name);
  const favAttr = inFavView ? '' : ' data-fav="1"';
  const favStyle = (inFavView || favOn) ? 'opacity:1;color:var(--fav);' : '';
  const ariaTail = inFavView ? '，F 取消收藏' : '，F 收藏';
  /* 无障碍名要包含全部可见文字（WCAG 2.5.3 Label in Name）：chip 上看得见的中文名 /
     拼音 / 中文别名 / HEX / 对白底对比度都要带上——少了别名读屏用户听不出，
     语音控制用户念「dahong」也对不上。现在按可见顺序全部带上。 */
  const ariaParts = [];
  ariaParts.push(name);
  if (opts.zh && opts.zh !== name) ariaParts.push('（' + opts.zh + '）');
  if (opts.sub) ariaParts.push('· ' + opts.sub);
  ariaParts.push(hex.toUpperCase());
  ariaParts.push('，对白底对比度 ' + cr.toFixed(1) + ':1');
  const ariaName = ariaParts.join(' ')
    + '，回车预览明度阶' + ariaTail + '，菜单键或右键打开复制菜单';
  return '<div class="chip" tabindex="-1" role="button" data-label="' + esc(name) + '" data-hex="' + hex + '"' +
    ' data-nm="' + esc(nameStrFor(hex, opts)) + '"' +
    ' aria-label="' + esc(ariaName) + '"' +
    ' title="左键预览明度阶 · 右键（或长按）打开复制菜单">' +
    /* ★ 与 ⧉ 并排贴在色块右上角（.ops 组）：收藏与复制是同一组「就这一项」的动作，
       位置与外观跟色板卡、色阶条统一。
       ⧉ 补的是触屏路径——右键 / 长按菜单够不着。 */
    '<span class="ops">' +
      '<button class="unfav" tabindex="-1"' + favAttr + ' aria-pressed="' + favOn + '" title="' + starTitle + '" aria-label="' + esc(starLabel) + '" style="' + favStyle + '">★</button>' +
      '<button class="cp" tabindex="-1" title="复制这个颜色" aria-label="复制这个颜色 ' + esc(name) + '"></button>' +
    '</span>' +
    '<div class="box" style="background:' + hex + '">' + py + '</div>' +
    '<div class="lab"><div class="n">' + esc(name) + zh + '</div>' +
    '<div class="v"><span class="vv">' + esc(val) + '</span><span class="cr' + crCls + '" title="' + crTip + '">' + cr.toFixed(1) + '</span></div></div></div>';
}

function makeCollection(cfg) {
  /* cfg: {items:[{name,hex,sub,zh,src}], srcBtns:'#id'|null, hueBtns:'#id',
     lightBtns:'#id'|null, chromaBtns:'#id'|null, readBtn:'#id'|null, srcKey, hueKey,
     lightKey, chromaKey, readKey, sortKey, groupsId, cntId}；搜索词来自全局 #curSearch（curState.q）。 */
  const groupsEl = document.getElementById(cfg.groupsId);
  const cntEl = document.getElementById(cfg.cntId);
  let lastTotal = 0;
  const hueEl = $(cfg.hueBtns);
  const lightEl = $(cfg.lightBtns);
  const chromaEl = $(cfg.chromaBtns);
  /* 与 renderGrad 同一件事——列表容器不在时不抛错，降级成「如实汇报 0 条」的引擎。 */
  if (!groupsEl) {
    return {
      render() {
        if (typeof renderResultCnt === 'function') renderResultCnt(0, countUnit('color'));
        if (typeof reportEmptyState === 'function') reportEmptyState('color', 0);
      },
      updateCounts() {},
      get total() { return 0; }
    };
  }


  function render(qRaw) {
    const q = (qRaw || '').trim().toLowerCase();
    const src = cfg.srcKey ? FACET[cfg.srcKey] : 'all';
    const hue = FACET[cfg.hueKey];
    const light = cfg.lightKey ? FACET[cfg.lightKey] : 'all';
    const chroma = cfg.chromaKey ? FACET[cfg.chromaKey] : 'all';
    const readable = cfg.readKey ? !!FACET[cfg.readKey] : false;
    const mode = cfg.sortKey ? (FACET[cfg.sortKey] || 'pop') : 'pop';
    groupsEl.innerHTML = '';
    // 扁平列表：不按色系分组，也没有「收起/展开」折叠。
    // 「推荐顺序」下顺序仍按色系族走（红→蓝→绿…），色系筛选就是分组工具本身。
    const items = [];
    /* 一遍筛选：色系 / 来源 / 明度 / 鲜艳度 / 白底可读 / 搜索词，各维判定统一走 colorPass。
       色系族序靠排序键（it.fi），不另做分桶摊平——省掉一遍 O(N) 分桶与数组拷贝。
       族序 / 常用度 / 来源 / 名字这些属性在建表时就算好，见 CFG_COLOR.items。 */
    for (let i = 0; i < cfg.items.length; i++) {
      const it = cfg.items[i];
      if (!colorPass(it, { src: src, hue: hue, light: light, chroma: chroma, readable: readable, q: q })) continue;
      items.push(it);
    }
    /* 排序：先按当前排序方式（FACET.colSort）排；有搜索词时相关度是第一键（搜 red 时
       先给完全同名的 red），同档内再按当前排序方式排。相关度每条只算一次：
       sort 的比较次数是 O(n log n)，每次比较重算会多出几万次重复字符串处理。 */
    if (q) {
      const ranks = new Map();
      items.forEach(it => ranks.set(it, colorSearchRank(it, q)));
      items.sort((a, b) => (ranks.get(a) - ranks.get(b)) || colorCmp(a, b, mode));
    } else {
      items.sort((a, b) => colorCmp(a, b, mode));
    }
    const total = items.length;
    if (total) {
      const chips = document.createElement('div');
      chips.className = 'chips';
      /* 收藏态：先把收藏里的单色 HEX 收成 Set 再逐条查——在 map 里逐枚 FAVS.some(...)
         是 1623 枚 chip × 收藏条数，每改一次搜索词重算一遍，白白吃掉渲染预算。
         色阶收藏没有 hex，按类型过滤掉（否则读 x.hex.toUpperCase() 直接抛错）。 */
      const favHexes = new Set();
      FAVS.forEach(x => {
        if (!isPalFav(x) && !isRampFav(x) && x && typeof x.hex === 'string') favHexes.add(x.hex.toUpperCase());
      });
      chips.innerHTML = items.map(it => {
        const favOn = favHexes.has(it.hex.toUpperCase());
        /* chipHTML 的选项集是 {name, hex, sub, zh, favOn, inFavView}——拼音走 sub。 */
        return chipHTML({ name: it.name, hex: it.hex, sub: it.sub, zh: it.zh, favOn: favOn });
      }).join('');
      groupsEl.appendChild(chips);
      // 网格只占一个 Tab 停靠点（其余 chip tabindex=-1，方向键在网格内走）
      initRovingStop(chips, '.chip');
      /* chip 内的 ☆ 收藏钮退出 Tab 序（1623 枚 chip 各带一个 → Tab 要按上千次）：
         改由 chip 获得焦点后按 F 触发（见本文件下方的 chip 键盘处理）。
         模板里已写死 tabindex="-1"，无需再遍历 1623 个节点改它。 */
    }
    // 计数回填：色系色点显示「在其它条件下还剩多少」，来源按钮同理
    updateCounts(q);
    if (cntEl) cntEl.textContent = total ? total + ' 种颜色' : '无匹配';
    lastTotal = total;
    // 命中数只显示当前类型的（结果区抬头 #curCnt）
    if (typeof renderResultCnt === 'function' && contentType === cfg.type) renderResultCnt(total, countUnit('color'));
    // 空态统一由 #curEmpty 出（06 的 renderEmptyState）：引擎不带内联空态块，
    // 否则与全局空态同屏叠加（两处各带一个「清空搜索」按钮，语义还不一致）
    if (typeof reportEmptyState === 'function') reportEmptyState(cfg.type, total);
  }
  /* 按钮计数回填（内容渲染也要调；分区还没渲染时 buildFacets 直接调它）。口径与 06 的
     分面约定一致：每个选项显示「其它条件保持下」的命中数。注意：这里是全站最贵的一处计算
     ——各维判定互相独立，一趟分桶即可，不必把 1623 条各过滤 25 遍（判定与 colorPass 一致）。 */
  function updateCounts(q) {
    const src = cfg.srcKey ? FACET[cfg.srcKey] : 'all';
    const hue = FACET[cfg.hueKey];
    const light = cfg.lightKey ? FACET[cfg.lightKey] : 'all';
    const chroma = cfg.chromaKey ? FACET[cfg.chromaKey] : 'all';
    const readable = cfg.readKey ? !!FACET[cfg.readKey] : false;

    /* 先把各轴的选项值从 DOM 上收下来（计数桶要按选项建，不能凭空造） */
    const hueBtns = hueEl ? Array.from(hueEl.querySelectorAll('.fbtn')) : [];
    const lightBtns = lightEl ? Array.from(lightEl.querySelectorAll('.fbtn')) : [];
    const chromaBtns = chromaEl ? Array.from(chromaEl.querySelectorAll('.fbtn')) : [];
    const srcBtns = cfg.srcKey ? $$(cfg.srcBtns + ' .fbtn') : [];
    const cnt = { hue: {}, light: {}, chroma: {}, src: {}, readable: 0 };
    hueBtns.forEach(x => cnt.hue[x.dataset.v] = 0);
    lightBtns.forEach(x => cnt.light[x.dataset.v] = 0);
    chromaBtns.forEach(x => cnt.chroma[x.dataset.v] = 0);
    srcBtns.forEach(x => cnt.src[x.dataset.v] = 0);

    for (let i = 0; i < cfg.items.length; i++) {
      const it = cfg.items[i];
      /* 搜索命中：整趟只判一次 */
      if (!colMatchQ(it, q)) continue;
      const srcOk = (src === 'all' || it.src === src);
      const hueOk = (hue === 'all' || it.fam === hue);
      const lightOk = !(light && light !== 'all') || it.lb === light;
      const chromaOk = !(chroma && chroma !== 'all') || it.cb === chroma;
      const readOk = !readable || it.cw >= 4.5;
      /* 色系桶：色系这一维取该选项，其余维保持 */
      if (srcOk && lightOk && chromaOk && readOk) {
        if ('all' in cnt.hue) cnt.hue['all']++;
        if (it.fam in cnt.hue) cnt.hue[it.fam]++;
      }
      /* 明度桶 */
      if (srcOk && hueOk && chromaOk && readOk) {
        if ('all' in cnt.light) cnt.light['all']++;
        if (it.lb in cnt.light) cnt.light[it.lb]++;
      }
      /* 鲜艳度桶 */
      if (srcOk && hueOk && lightOk && readOk) {
        if ('all' in cnt.chroma) cnt.chroma['all']++;
        if (it.cb in cnt.chroma) cnt.chroma[it.cb]++;
      }
      /* 来源桶 */
      if (hueOk && lightOk && chromaOk && readOk) {
        if ('all' in cnt.src) cnt.src['all']++;
        if (it.src in cnt.src) cnt.src[it.src]++;
      }
      /* 「白底可读」开关：徽标 = 「只留这一条时还剩多少」 */
      if (srcOk && hueOk && lightOk && chromaOk && it.cw >= 4.5) cnt.readable++;
    }

    hueBtns.forEach(x => {
      const f = x.dataset.v;
      const n = cnt.hue[f] || 0;
      const sel = FACET[cfg.hueKey] === f;
      /* 说明文字不能被计数覆盖：buildFacets 写的是「红——只显示这一族」，
         保留原说明，只把数字缀在末尾（其它各轴的 title 是静态描述）。 */
      const desc = x.dataset.desc || x.title || HUE_ZH[f];
      x.title = desc + (n ? '（' + n + '）' : '（无）');
      dimIfZero(x, sel, n, f);   // 选中的选项不弱化
      setBtnCount(x, n, countUnit('color'));
    });
    /* 明度档（浅色 / 中间调 / 深色）：口径同上——「全部」= 清掉明度限制。 */
    lightBtns.forEach(x => {
      const v = x.dataset.v;
      const n = cnt.light[v] || 0;
      const sel = FACET[cfg.lightKey] === v;
      setBtnCount(x, n, countUnit('color'));
      dimIfZero(x, sel, n, v);
    });
    /* 鲜艳度档（淡 / 适中 / 艳）：口径同上 */
    chromaBtns.forEach(x => {
      const v = x.dataset.v;
      const n = cnt.chroma[v] || 0;
      const sel = FACET[cfg.chromaKey] === v;
      setBtnCount(x, n, countUnit('color'));
      dimIfZero(x, sel, n, v);
    });
    /* 「白底可读」开关 */
    const readEl = cfg.readBtn ? $(cfg.readBtn) : null;
    if (readEl) setBtnCount(readEl, cnt.readable, countUnit('color'));
    /* 来源按钮 = 「若改选这个来源还剩多少」：来源取该选项（「全部」= 不限制），
       色系、明度与搜索保持。选中项同样显示徽标。 */
    srcBtns.forEach(x => {
      const on = x.dataset.v === FACET[cfg.srcKey];
      const n = cnt.src[x.dataset.v] || 0;
      setBtnCount(x, n, countUnit('color'));
      dimIfZero(x, on, n, x.dataset.v);
    });
  }
  // 首次创建时只算一轮计数（内容由 renderCurrentType 统一画，避免建完再画一遍）
  updateCounts(curState.q);
  // 暴露 total（全局计数用）与计数刷新（buildFacets 的接线里用）；
  // render 的 q 由调用方（全局搜索）统一喂
  return { render, updateCounts, get total() { return lastTotal; } };
}

/* ===== 常用度分档（POP）：单色列表「族内常用优先」 =====
   判据是这个名字在真实配色工作里出现得多不多，不是色彩学属性——「红」既可能是「大红」
   也可能是「firebrick」，两者色相相同、使用频率天差地别，只能按「名」分档。分三档：
   0 = 基础色（HTML/CSS 的 16 个基础色 + 各文化最通用的名字）、1 = 常见色、2 = 其余。
   为什么要这张表：族内先出常用名，「找那个红」就从「翻半屏」变成「看前几行」
   （名单口径见 DESIGN.md §3.1c）。 */
const COLOR_POP_T0 = [
  /* —— CSS 命名色：基础 16 色 + 真正的高频名（其余 CSS 名由 colorPopOf 兜底为 1 档） —— */
  'black', 'silver', 'gray', 'grey', 'white', 'red', 'maroon', 'purple', 'fuchsia',
  'green', 'lime', 'olive', 'yellow', 'navy', 'blue', 'teal', 'aqua', 'orange', 'pink',
  'brown', 'gold', 'cyan', 'magenta', 'violet', 'indigo', 'crimson', 'coral', 'salmon',
  'tomato', 'khaki', 'tan', 'beige', 'ivory', 'turquoise', 'lavender', 'plum',
  'skyblue', 'royalblue', 'steelblue', 'firebrick', 'hotpink', 'deeppink', 'orangered',
  'darkgreen', 'lightgreen', 'forestgreen',
  /* —— 中国传统色：最常被引用的那批 —— */
  '大红', '朱红', '胭脂红', '珊瑚红', '樱桃红', '枫叶红', '秋海棠红', '山茶红', '海棠红',
  '月白', '象牙白', '雪白', '石绿', '群青', '靛青', '海军蓝', '天蓝', '碧青', '海青',
  '藕荷', '粉红', '桃红', '咖啡', '驼色', '米色', '葱绿',
  '杏黄', '枇杷黄', '姜黄', '藤黄', '蜜黄', '姚黄', '翠绿', '孔雀绿',
  '檀紫', '玫瑰紫', '玫瑰红', '山梗紫', '薄荷绿',
  /* —— xkcd：口语化但真的常用的那批 —— */
  'brown', 'tan', 'cream', 'mint', 'mint green', 'peach', 'ruby', 'emerald',
  'sapphire', 'caramel', 'coffee', 'lemon', 'banana', 'rose', 'cherry', 'mustard',
  'burgundy', 'wine', 'forest green', 'grass green', 'sea green', 'seafoam',
  'baby blue', 'powder blue', 'steel blue', 'royal blue', 'sky blue', 'jade',
  'sage', 'charcoal', 'gunmetal', 'ocean', 'deep green', 'light blue', 'light green',
  'dark blue', 'dark green', 'hot pink',
];
const COLOR_POP_T1 = [
  /* 0 档里已有的名字不再重复列（同名的不同来源落在同一档，见 COLOR_POP_MAP） */
  /* —— 中国传统色：常见但不是头牌 —— */
  '银灰', '烟红', '铁水红', '蟹壳红', '虾壳青', '苔绿', '艾绿', '嫩菊绿',
  '竹绿', '橄榄绿', '秋葵黄', '谷黄', '品蓝', '青灰', '月影白', '乳白', '银白',
  '苍绿', '苍蓝', '暮云灰', '枣红', '殷红', '草莓红', '覆盆子红',
  '榴花红', '落霞红', '芙蓉红',
  '牡丹粉红', '葡萄紫', '茄皮紫', '石竹红', '橘橙', '橙皮黄', '琥珀黄',
  '象牙黄', '茶褐', '栗棕', '古铜褐', '肉色', '玫瑰粉', '瓜瓤红', '鸡蛋黄',
  '向日葵黄', '油菜花黄', '柠檬黄', '芒果黄', '茉莉黄', '香蕉黄', '麦秆黄',
  '橄榄黄绿', '苹果绿', '荷叶绿', '宝石绿', '淡绿', '粉绿', '鲜绿',
  /* 从 0 档降下来的五个「查资料才用得上」的名字 */
  '豆沙', '竹篁绿', '银朱', '乌梅紫', '藤萝紫',
  '孔雀蓝', '海天蓝', '清水蓝', '湖水蓝', '蔚蓝', '蓝绿', '灰蓝', '铜绿',
  '翠蓝', '钴蓝', '花青', '柏林蓝', '晴山蓝', '景泰蓝', '淡蓝灰',
  '云山蓝', '秋波蓝', '远天蓝',
  '桔梗紫', '槿紫', '魏紫', '青莲', '豆蔻紫', '品红', '紫荆红', '葡萄酒红', '霞光红', '莲瓣红',
  '芍药耕红', '中灰', '深灰', '浅灰', '瓦灰', '铅灰', '粉白', '明灰', '灰绿', '可可棕',
  /* —— xkcd：常见口语名 —— */
  'dark grey', 'light grey', 'cool grey', 'warm grey', 'slate grey', 'charcoal grey',
  'cement', 'dusty pink', 'dusty rose', 'pastel pink', 'bubblegum pink', 'barbie pink',
  'mauve', 'blush', 'cerise', 'mulberry', 'merlot', 'bordeaux', 'rouge',
  'raspberry', 'watermelon', 'scarlet', 'vermillion', 'fire engine red', 'mahogany',
  'butterscotch', 'cinnamon', 'cocoa', 'mocha', 'bronze', 'copper', 'rust', 'russet',
  'ochre', 'sienna', 'umber', 'tan brown', 'camel', 'chestnut', 'apricot', 'mango',
  'pumpkin', 'mustard brown', 'butter', 'butter yellow', 'egg shell', 'eggshell',
  'ecru', 'parchment', 'sand', 'stone', 'straw', 'hazel', 'canary', 'marigold',
  'sunflower', 'amber', 'emerald green', 'seafoam green', 'olive green',
  'moss green', 'moss', 'fern', 'leaf green', 'apple green', 'lime green',
  'spring green', 'hunter green', 'military green', 'bottle green', 'jungle green',
  'avocado', 'celery', 'celadon', 'navy blue', 'midnight blue',
  'denim', 'periwinkle', 'cerulean', 'cobalt', 'ultramarine', 'azure', 'tiffany blue',
  'aquamarine', 'cornflower blue', 'slate blue', 'indigo blue', 'lilac',
  'wisteria', 'amethyst', 'plum purple', 'grape', 'eggplant', 'hot magenta',
  'dark magenta', 'cranberry', 'strawberry', 'carnation', 'orchid',
  'lavender pink',
  /* 「设计圈口头禅但库里排不进去」的名字：dusty blue / muted blue / dusk / twilight
     出现在大量现代配色方案里，robin's egg blue 是欧美插画与 UI 的高频起点色，
     terracotta 是陶土色系的通用词。 */
  'dusty blue', 'muted blue', 'dusk', 'twilight', 'robin egg blue', "robin's egg blue",
  'terracotta',
  /* 「名闻已久却落在长尾里」的名字提进 1 档：月季红 / 柿红 / 鱼肚白是日常真会说的名字；
     taupe / slate 等中性词是现代 UI 与品牌设计里的高频词。 */
  '月季红', '柿红', '鱼肚白',
  'taupe', 'slate', 'off white', 'peacock blue', 'cobalt blue', 'dodger blue',
  'blush pink', 'coral pink', 'shocking pink', 'electric blue', 'indian red',
];

/* ===== 「基础色」带（band）：排在全表最前的那一撮标准色 =====
   判据：这批名字是全世界最常被叫出来的颜色名——38 个 CSS 标准色名，表里的次序就是常用度
   次序（越靠前越常被叫到），不是字母序。成员只取 CSS 命名色那一份（一个名字只出现一次，
   同 HEX 的别名只收一个）。注意：这 38 个名字每一个都必须在 DATA.css 里真的存在
   （tools/check_taxonomy.py 守着这一条）——写错一个字母就静默不生效。 */
const COLOR_BASE = [
  'white', 'black', 'gray', 'red', 'blue', 'green', 'orange', 'yellow',
  'purple', 'pink', 'navy', 'teal', 'cyan', 'silver', 'magenta', 'gold',
  'brown', 'maroon', 'olive', 'lime', 'indigo', 'violet', 'crimson', 'coral',
  'salmon', 'tomato', 'khaki', 'tan', 'beige', 'ivory', 'turquoise', 'plum',
  'lavender', 'hotpink', 'azure', 'chartreuse', 'wheat', 'linen',
];
const COLOR_BASE_RANK = new Map(COLOR_BASE.map((n, i) => [n, i]));

/* CSS 标准色名全集（CSS Color 4 的 148 个命名色）：这些名字在 Web 里是标准，
   任何来源用同一个名字都该落在同一档——见 colorPopOf 的「同名同档」规则。 */
const CSS_COLOR_NAMES = new Set((DATA.css || []).map(it => it.name));

/* 常用度查表：名字 → 档位（0 最常用 / 1 常见 / 2 其余）。同名的不同来源共用一档。
   CSS 命名色的 148 个名字是 Web 标准色名，没进上面两张表的兜底为 1 档；
   传统色与生僻的 xkcd 口语名默认 2 档。表里的名字与库对不上就当普通色，不报错。 */
const COLOR_POP_MAP = (() => {
  const m = new Map();
  COLOR_POP_T0.forEach(n => m.set(n, 0));
  COLOR_POP_T1.forEach(n => { if (!m.has(n)) m.set(n, 1); });
  return m;
})();
const colorPopOf = (name, src) => {
  if (COLOR_POP_MAP.has(name)) return COLOR_POP_MAP.get(name);
  /* 同名同档：这个名字是 CSS 标准色名 → 任何来源的同名单色都算「常见」，
     不能因为来源不同就把 xkcd 的 wheat / chartreuse 扔进长尾。 */
  if (CSS_COLOR_NAMES.has(name)) return 1;
  return src === 'css' ? 1 : 2;
};
/* 来源的次级排序：同档时传统色在前（本站的母语语境），其次 CSS 命名色，
   最后 xkcd（名字最口语、长尾最多）。 */
const COLOR_SRC_RANK = {trad: 0, css: 1, xkcd: 2};

/* 名字的排序键：中文名按拼音，英文名按字母——直接用库里带的拼音字段（data.js 的 pinyin）。
   不用 localeCompare(zh-Hans-CN)：ICU 取的读音与库里记的不一样（茄 既 qié 又 jiā），
   结果与站内按拼音检索的承诺对不上，且随浏览器的 ICU 版本变。 */
const colorNameKey = it => (it.sub ? it.sub : it.name).toLowerCase();

/* 单色的排序方式（筛选面板「排序」下拉，FACET.colSort）。
   'pop' = 推荐顺序（默认）：基础色带 → 常用度 → 色系族序 → 来源 → 名字；
   'fam' = 只按色系族分块（族内常用名优先）；其余六种是属性排序——整张表按该属性排。 */
const COLOR_SORT_LABEL = {
  pop: '推荐顺序（常用优先）',
  fam: '按色系族（红 → 蓝 → 绿…）',
  name: '按名称（拼音 / 字母序）',
  light: '明度 亮 → 暗',
  dark: '明度 暗 → 亮',
  vivid: '鲜艳度 艳 → 淡',
  contrast: '对白底对比度 高 → 低',
  hue: '色相环（红 → 紫 → 红）',
};
/* 每个排法一句话说明（挂在下拉的 option 上）——与多色组合页（SORT_TITLE）、
   色阶页（RAMP_SORT_TITLE）同一套写法：三页的排序下拉都有逐档说明。 */
const COLOR_SORT_TITLE = {
  pop: '基础色带（white / black / red …）→ 常用度 → 色系族 → 来源 → 名字：最常用的那些名字排在最前',
  fam: '整张表按色系族分块（红 → 蓝 → 绿 → 橙棕 → 黄 → 紫 → 青 → 粉紫 → 灰 → 白 → 黑），族内常用名优先',
  name: '中文按「拼音」、英文按字母，混在同一把字母尺上（不用 localeCompare 的笔画序）',
  light: '整张表按 Oklch 明度 L 从亮到暗排（不再按色系分块）',
  dark: '整张表按 Oklch 明度 L 从暗到亮排（不再按色系分块）',
  vivid: '整张表按 Oklch 彩度 C 从艳到淡排',
  contrast: '整张表按对「纯白底」的对比度从高到低排（白底上最「压得住」的那批在前）',
  hue: '按 Oklch 色相角转一圈，起点是 CSS red（29.2°）：红 → 橙 → 黄 → 绿 → 青 → 蓝 → 紫 → 粉紫 → 红；中性色没有色相，排在环外',
};
/* 比较器：每个模式的首键都是同类型的，可以直接比大小；
   次键一律用名字键，保证同属性时次序可预期（不会随数据顺序抖动）。 */
const cmpKey = (x, y) => (x < y ? -1 : (x > y ? 1 : 0));
function colorCmp(a, b, mode) {
  /* 名字键相同时（CSS 的 pink 与 xkcd 的 pink 同名）按来源序分先后 */
  if (mode === 'name') return cmpKey(a.nk, b.nk) || (a.sr - b.sr);
  if (mode === 'light') return b.L - a.L || cmpKey(a.nk, b.nk);
  if (mode === 'dark') return a.L - b.L || cmpKey(a.nk, b.nk);
  if (mode === 'vivid') return b.C - a.C || cmpKey(a.nk, b.nk);
  if (mode === 'contrast') return b.cw - a.cw || cmpKey(a.nk, b.nk);
  /* 色相环：按 Oklch 色相角从小到大（0°=红侧 → 320°=紫红侧）。
     中性色（灰 / 白 / 黑）没有色相，it.h 给的是 999 —— 排在环的末尾，
     不跟彩色色抢位置。 */
  if (mode === 'hue') return cmpKey(a.h, b.h) || cmpKey(a.nk, b.nk);
  /* 'fam' = 纯色系族分块：族 → 常用度 → 来源 → 名字——「按色系连着逛」的入口，
     不必为了「常用的排前面」把族序整个丢掉。 */
  if (mode === 'fam') return (a.fi - b.fi) || (a.pop - b.pop) || (a.sr - b.sr) || cmpKey(a.nk, b.nk);
  /* 'pop' = 推荐顺序：基础色带 → 常用度 → 色系族 → 来源 → 名字。
     基础色带（it.bd）是全表最常用的那批标准色（见 COLOR_BASE）；
     常用度分档之后才轮到色系族，白 / 黑 / 灰不必等族序走完才露面。 */
  return (a.bd - b.bd) || (a.pop - b.pop) || (a.fi - b.fi) || (a.sr - b.sr) || cmpKey(a.nk, b.nk);
}

/* ===== 类型: 单色 =====
   三套来源同属「单色」粒度：传统色（含拼音）、CSS 命名色（含中文名）、xkcd 命名色。
   来源差异下沉为「来源」分面（#colSrc），色系筛选三者通用（#colHue）。 */
const COL_SRC_LABEL = { trad: '中国传统色', css: 'CSS 命名色', xkcd: 'xkcd 命名色' };
const srcLabel = k => COL_SRC_LABEL[k] || k;

/* ===== 面板按钮上的文字：由 JS 的 label 表统一落定 =====
   label 表是真值，按钮文字在启动时按表落一遍；HTML 里那份只当首帧的占位（首帧与落定后
   的文字必须一致，由 tools/check_consistency.py 核对）。只改文本节点，不动徽标与色样。 */
function syncFacetLabels() {
  const axes = [
    /* 多色组合页没有风格轴：它与「用途」轴是同一套切法，两根同义的轴并排
       只会让人不知道该点哪个。风格词仍能搜（搜「学术」命中 142 张学术来源色板）。
       这里不再有 #curStyle 这一行。 */
    ['#curTone', TONE_ZH],
    ['#curCount', COUNT_LABEL],
    ['#colSrc', COL_SRC_LABEL],
    ['#colLight', LIGHT_ZH],
    ['#colChroma', CHROMA_ZH],
  ];
  axes.forEach(([sel, table]) => {
    const root = $(sel);
    if (!root) return;
    root.querySelectorAll('.fbtn[data-v]').forEach(b => {
      const t = table[b.dataset.v];
      if (!t) return;
      const txt = Array.from(b.childNodes).find(n => n.nodeType === 3);
      if (txt && txt.nodeValue.trim() !== t) txt.nodeValue = t;
    });
  });
}

/* 来源的旧名与别名：改名后仍要搜得到（与色阶来源轴 GR_CAT_ALIAS 同一套办法）。旧显示名
   「CSS / X11」与文档里的「CSS·X11」都留着，搜得到那 148 个色——它们就是 CSS Color 4
   的官方名单，与 matplotlib 的 CSS4_COLORS 完全相等（含 rebeccapurple）。 */
const COL_SRC_ALIAS = {
  trad: ['传统色', 'zhongguose'],
  css: ['CSS / X11', 'CSS·X11', 'CSS/X11', 'X11', 'CSS4', 'CSS Color 4'],
  xkcd: ['xkcd 社区命名色'],
};
const CFG_COLOR = {
  type: 'color',
  items: (() => {
    const items = [];
    Object.values(DATA.zhongguose).forEach(arr => arr.forEach(it =>
      items.push({name: it.name, hex: it.hex, sub: it.pinyin, pinyin: it.pinyin, py: it.pinyin, src: 'trad'})));
    /* CSS 与 xkcd 的中文名也带拼音（tools/build_pinyin.py 生成），拼音只进搜索域（qb），
       不进 chip 的显示——CSS / xkcd 的主名本来就是英文（crimson / aliceblue），
       底下再压一行拼音反而挤。 */
    DATA.css.forEach(it => items.push({name: it.name, hex: it.hex, zh: it.zh, py: it.py, src: 'css'}));
    Object.values(DATA.xkcd).forEach(arr => arr.forEach(it => items.push({name: it.name, hex: it.hex, zh: it.zh, py: it.py, src: 'xkcd'})));
    /* 每条色值在建表时算好排序属性，渲染 / 计数时不再重算：fam = 色系族、
       fi = 族序（HUE_ORDER 下标）、L/C = Oklch 明度 / 彩度、lb = 明度档（浅 / 中 / 深）、
       cb = 鲜艳度档（淡 / 适中 / 艳）、cw = 对白底对比度（固定白底，不随主题变）、
       h = 色相角（中性色 999，排环外）、nk = 名字排序键（中文按拼音）、sr = 来源序。
       明度与对比度现算的话，1623 条 × 每次按键就是一次全量 Oklch 转换。 */
    items.forEach(it => {
      it.pop = colorPopOf(it.name, it.src);
      /* bd = 基础色带的下标（见 COLOR_BASE）：进了带的（且是 CSS 命名色那份）
         按表里的次序排在全表最前；其余给一个大数，靠后。 */
      it.bd = (it.src === 'css' && COLOR_BASE_RANK.has(it.name)) ? COLOR_BASE_RANK.get(it.name) : 999;
      it.sr = COLOR_SRC_RANK[it.src];
      it.nk = colorNameKey(it);
      it.fam = hueFamilyOf(it.hex, it.name);
      it.fi = Math.max(0, HUE_ORDER.indexOf(it.fam));
      const [L, C, H] = hexToOklch(it.hex);
      it.L = L; it.C = C;
      it.lb = lightBucketOf(L);
      it.cb = chromaBucketOf(C);
      /* 中性色（灰 / 白 / 黑）没有色相可言：色相角是噪声，给 999 排到末尾。
         有彩色的按色相环排：以 CSS red #FF0000 的色相角 29.2° 为起点旋转，
         于是环上的次序读起来就是「红 → 橙 → 黄 → 绿 → 青 → 蓝 → 紫 → 粉紫 → 红」。 */
      it.h = (it.fam === 'gray' || it.fam === 'white' || it.fam === 'black')
        ? 999 : (H - 29.2 + 360) % 360;
      /* 对纯白底的对比度（排序用；固定白底，不随主题变——深色主题下 chip 上那个
         数是随主题的，排序不能跟着抖）。白底取 --paper token（= --p-gray-0），
         不写死 '#FFFFFF'：守门脚本（token 之外不许有颜色字面量）拿它没办法。 */
      it.cw = contrastRatio(it.hex, paperColor());
      /* qb = 搜索索引：这条色所有可搜字段的小写化拼接（见 colMatchQ）。字段间用 \u0000
         隔开（单行输入框里 query 不会有这个字符），跨字段误命中不会发生；注意：拼音有
         两个字段（sub = 传统色那份、py = CSS / xkcd 那份），两个都要进域，否则搜不到。 */
      it.qb = [it.name, it.hex, it.sub, it.py, it.zh, it.src, srcLabel(it.src)]
        .concat(COL_SRC_ALIAS[it.src] || [])
        .concat([LIGHT_ZH[it.lb], CHROMA_ZH[it.cb], HUE_ZH[it.fam]])
        .filter(Boolean)
        .map(v => String(v).toLowerCase())
        .join('\u0000');
    });
    /* 建表时的次序 = 推荐顺序（'pop'），与 colorCmp 的 'pop' 档逐键一致
       （同一把尺子，两处不许漂）：族内先出常用名，同档内来源顺序不变。
       末位按名字排是为了「可预期」——找某个中文色名不必凭记忆扫。 */
    items.sort((a, b) => colorCmp(a, b, 'pop'));
    return items;
  })(),
  srcKey: 'colSrc', hueKey: 'colHue', lightKey: 'colLight', sortKey: 'colSort',
  chromaKey: 'colChroma', readKey: 'colReadable',
  srcBtns: '#colSrc', hueBtns: '#colHue', lightBtns: '#colLight',
  chromaBtns: '#colChroma', readBtn: '#colReadableBtn',
  groupsId: 'colGroups', cntId: null,
};
var COLOR = null;   /* var：06 的计数刷新要读它，避免 TDZ */

/* ===== 分区: 渐变色 ===== */
/* 类型标注来自各来源库自带的分类表（见 tools/build_palettes.py），不靠人工判断。
   other 这一档的显示名是「彩虹型」：与预览区体检区（05-preview.js）同一个词，
   也与顺序 / 发散 / 定性 / 循环这一排「什么形」对齐。 */
const TYPE_ZH = {seq:'顺序', div:'发散', qual:'定性', cyc:'循环', other:'彩虹型', ds:'设计系统'};
const TYPE_ORDER = ['seq', 'div', 'qual', 'cyc', 'other', 'ds'];
/* 类型按钮的悬停说明整句写死，每档一句话，说清「什么形 + 边界在哪 + 慎用与否」。 */
const TYPE_TITLE = {
  seq: '顺序型：数值由浅到深，一眼看出大小——连续量（浓度 / 表达量 / 概率）该用的形状。含 viridis / Blues / magma 等',
  div: '发散型：以中点为界、正负两极（发散量），中点必须是中性色或白、两端对称。含 coolwarm / RdBu / vik / Balance 等',
  qual: '定性型：色相之间没有大小顺序，只用来区分类别（如 Crameri 的 *S 系列）。直接映射连续量会误导读者',
  cyc: '循环型：首尾相接，量本身是环形的（相位 / 周期）。含 cmocean 的 Phase 与 Crameri 的 *O 系列',
  other: '彩虹型：明度非单调的彩虹 / 地形 / 传统色阶（jet / rainbow / turbo / terrain…）——人眼会在中段看到假边界，连续量与正负值慎用（matplotlib 官方不建议）；只作旧图复现对照或需要强装饰时用',
  ds: '设计系统型：前端框架自带的设计系统色阶（仅来自「前端框架色阶」这一组）。',
};
/* 设计系统色阶（Bootstrap 5 / Material Design / Tailwind）并入同一份扁平列表：
   来源 = 「设计系统色阶」，类型 = 「设计系统」，筛选面板里没有「藏在别处」的内容。 */
const DS_CAT = '设计系统色阶';
/* ===== 色阶的「来源」轴：6 个桶 =====
   桶宁缺毋薄（每桶最少 9 条），语义切片不单列——「什么形」由类型轴顶着。
   六桶：感知均匀（推荐）9 / matplotlib·官方内置 59 / Crameri·科学色图 63 /
   cmocean·海洋地理 18 / Plotly·扩展色阶 38 / 前端框架色阶 47。
   **组 key（data.js 的出处分组）一律不动**，折算只在筛选层：GR_CAT_FOLD 折到桶 key，
   老链接经 grBucket()、老搜索词经 GR_CAT_ALIAS 折回来——不折就是「老链接静默失效」。 */
var GR_CAT_FOLD = {
  '感知均匀（推荐）': '感知均匀（推荐）',
  'seaborn 感知色阶': '感知均匀（推荐）',
  '单色渐变': 'matplotlib 官方内置',
  '发散型（正负对比）': 'matplotlib 官方内置',
  '循环型（首尾相接）': 'matplotlib 官方内置',
  '其他常用': 'matplotlib 官方内置',
  '经典/传统': 'matplotlib 官方内置',
  '科学色图（Crameri）': '科学色图（Crameri）',
  '海洋与地理（cmocean）': '海洋与地理（cmocean）',
  'Plotly 扩展色阶': 'Plotly 扩展色阶',
  '设计系统色阶': '设计系统色阶',
};
/* 一个组 key 落在哪个桶：折算表里没有的组（将来新增的库）自成一桶——
   没登记就整组消失，是不能接受的静默丢数据。 */
const grBucket = g => (Object.prototype.hasOwnProperty.call(GR_CAT_FOLD, g) ? GR_CAT_FOLD[g] : g);
/* 来源显示名 / 悬停说明：key（= 桶 key）不动——筛选、hash、chip 都按 key 走。
   按钮只显示短名 + 条数，完整语义放 title；GR_CAT_LABEL 也被 06-palettes 的条件条 chip
   复用（var 提升跨文件引用）。口径：来源 = 哪来的，类型 = 什么形（跨全部来源聚合）。 */
/* 名字口径：多个来源时写成「来源 · 内容」；只有一个来源且本身就是一整个概念时
   直接写概念名（感知均匀（推荐）/ 前端框架色阶）。空词一律取消，与类型轴撞名的
   改名（判断留给悬停说明）。 */
var GR_CAT_LABEL = {
  '感知均匀（推荐）': '感知均匀（推荐）',
  'matplotlib 官方内置': 'matplotlib · 官方内置',
  '科学色图（Crameri）': 'Crameri · 科学色图',
  '海洋与地理（cmocean）': 'cmocean · 海洋地理',
  'Plotly 扩展色阶': 'Plotly · 扩展色阶',
  '设计系统色阶': '前端框架色阶',
};
/* 桶级别名：搜「matplotlib」要拿到全部 64 条 matplotlib 色阶（含「感知均匀」那 5 条），
   搜「Crameri」「cmocean」「Plotly」同理。组级别名另记一份（GR_CAT_ALIAS，按组 key），
   搜「彩虹慎用」仍旧只命中经典彩虹那 12 条，不会把整桶 59 条都拖出来。 */
var GR_BUCKET_ALIAS = {
  '感知均匀（推荐）': ['感知均匀'],
  'matplotlib 官方内置': ['matplotlib', 'matplotlib 官方', 'matplotlib 官方内置', 'matplotlib 色阶'],
  '科学色图（Crameri）': ['Crameri'],
  '海洋与地理（cmocean）': ['cmocean'],
  'Plotly 扩展色阶': ['Plotly'],
  '设计系统色阶': ['前端框架色阶', '设计系统'],
};
/* 改名后旧名仍要搜得到（搜「彩虹慎用」「其它」还能命中那两组）。
   这些别名只进搜索域，不进按钮与条件条；**按组 key 记**（en.cat = 出处分组）。 */
var GR_CAT_ALIAS = {
  '感知均匀（推荐）': ['matplotlib 感知均匀', 'matplotlib · 感知均匀', 'matplotlib 感知均匀（推荐）', 'matplotlib · 感知均匀（推荐）'],
  '单色渐变': ['matplotlib 色族渐变', 'matplotlib · 色族渐变', '单色渐变'],
  '发散型（正负对比）': ['matplotlib 发散', 'matplotlib · 发散', '正负对比'],
  '循环型（首尾相接）': ['matplotlib 循环', 'matplotlib · 循环', '循环色阶'],
  '其他常用': ['matplotlib 其它', 'matplotlib · 其它', '其它'],
  '经典/传统': ['matplotlib 彩虹慎用', 'matplotlib · 彩虹慎用', '彩虹慎用'],
  '科学色图（Crameri）': ['Crameri 科学色图'],
  '海洋与地理（cmocean）': ['cmocean 海洋地理'],
  'Plotly 扩展色阶': ['Plotly 扩展色阶'],
  'seaborn 感知色阶': ['seaborn 感知色阶', 'seaborn 色阶'],
  '设计系统色阶': ['设计系统色阶', '设计系统'],
};
var GR_CAT_TITLE = {
  '感知均匀（推荐）': '感知均匀的顺序色阶 9 条：matplotlib 的 viridis / plasma / inferno / magma / cividis（van der Walt 系）+ seaborn 的 rocket / mako / flare / crest。连续量的默认推荐——名字里的「（推荐）」指的就是这一组。Crameri 的均匀色阶在「Crameri · 科学色图」类；全库顺序色阶请筛「类型 = 顺序」',
  'matplotlib 官方内置': 'matplotlib 自带的色阶 59 条（不含上一类的感知均匀一组）：ColorBrewer 色族渐变 18 条（Blues / Greens / YlOrRd…）、正负对比 12 条（RdBu / coolwarm / seismic…）、热度与四季 15 条（hot / bone / spring…）、经典彩虹 12 条（jet / rainbow / terrain…）、循环 2 条（twilight / twilight_shifted）。这一类里彩虹型（jet / rainbow / turbo）明度非单调，连续量与正负值慎用（matplotlib 官方建议）。只要 matplotlib 自带的 12 条发散：类型选「发散」+ 来源选本类；只要 ColorBrewer 顺序色阶：类型选「顺序」+ 来源选本类',
  '科学色图（Crameri）': '科学色图（Crameri）：batlow / hawaii 等感知均匀色阶与 broc / vik 一族发散色阶。注意 berlin 与 vanimo 两条与 matplotlib 3.11 同名但定义不同（本站取自 cmcrameri）——在 matplotlib 里写 colormaps["berlin"] 得到的颜色与这里不同；oleron / bukavu / fes 为多段顺序色阶（两段顺序渐变首尾相接、中段明度跳变，官方第四类），按命名并入「顺序」类型',
  '海洋与地理（cmocean）': 'cmocean：海洋可视化专用色阶（类型以 Thyng et al. 2016 官方 typology 为准：14 顺序 / 3 发散 / 1 循环）。按物理量设计——Thermal 温度、Haline 盐度、Density 密度、Phase 相位（循环）等。注意 Oxy 的明度在末端回落（官方按溶氧峰值设计），连续量优先用 Thermal / Haline 这类单调色阶',
  'Plotly 扩展色阶': 'Plotly 内置色阶。类型以 plotly 官方成员表 + 本站判据（顺序 = L* 单调、发散 = 有中点极值）为准：Electric / Plotly3 是明度单调的顺序色阶，Picnic 中点近白、两端高饱和属发散；仅 Bluered（L* V 形、两端不对称）归「彩虹型」；Blackbody 的明度在 7 成处见顶后回落，连续量慎用（理由见 DESIGN.md §3.2）',
  '设计系统色阶': '前端框架官方色阶 47 条：Bootstrap 5 / Material Design / Tailwind，每族 9–11 档由浅到深，按框架变量原样收录（前端可直接对应 --bs-blue-500 / blue-500 等）。类型标「设计系统」，与科学色阶的语义轴分开',
};
/* 桶的展示顺序：常用的、先被想到的来源在前。感知均匀（推荐）是论文热图的默认答案，
   matplotlib 官方内置次之；Crameri / cmocean / Plotly 是专业来源；前端框架色阶面向
   前端，与科研色阶语义不同，垫底。未列出的新桶按原数据顺序跟在已列出的桶之后。 */
var GR_CAT_ORDER = [
  '感知均匀（推荐）', 'matplotlib 官方内置', '科学色图（Crameri）', '海洋与地理（cmocean）',
  'Plotly 扩展色阶', DS_CAT,
];
/* 桶内的「常用色阶」优先表：列出的按此次序排前，未列出的保持官方库顺序。
   只动列表顺序；色标本身的先后是渐变定义的一部分，绝不重排。
   按**桶**记（来源轴按桶筛，类内常用度也随之按桶排）。 */
const CMAP_FIRST = {
  '感知均匀（推荐）': ['viridis', 'plasma', 'inferno', 'magma', 'cividis', 'rocket', 'mako', 'flare', 'crest'],
  /* matplotlib 官方内置桶的名单按语义切片次序接龙：色族渐变 → 正负对比 → 循环 → 热度与四季 → 经典彩虹 */
  'matplotlib 官方内置': [
    'Blues', 'Greens', 'Reds', 'Oranges', 'Purples', 'Greys',
    'YlOrRd', 'YlGnBu', 'YlOrBr', 'PuBuGn', 'BuGn', 'GnBu',
    'RdBu', 'coolwarm', 'seismic', 'bwr', 'RdYlBu', 'RdYlGn', 'Spectral',
    'BrBG', 'PiYG', 'PRGn', 'PuOr', 'RdGy',
    'twilight', 'twilight_shifted',
    'turbo', 'hot', 'copper', 'bone', 'afmhot', 'gist_heat', 'pink', 'pink_r', 'gray', 'cool',
    'jet', 'rainbow', 'hsv', 'terrain', 'CMRmap', 'cubehelix',
  ],
  '科学色图（Crameri）': [
    'batlow', 'vik', 'broc', 'hawaii', 'roma', 'oleron', 'bukavu', 'fes',
    'oslo', 'davos', 'lapaz', 'tokyo',
  ],
  '海洋与地理（cmocean）': [
    'Thermal', 'Haline', 'Matter', 'Ice', 'Deep', 'Speed', 'Tempo', 'Amp',
    'Dense', 'Turbid', 'Solar', 'Algae', 'Oxy', 'cmocean · Gray', 'Phase',
    'Balance', 'Delta', 'Curl',
  ],
  'Plotly 扩展色阶': [
    'Electric', 'Plotly3', 'Picnic', 'Blackbody', 'Earth', 'Geyser', 'Portland',
    'Temps', 'Armyrose', 'Tealrose', 'Tropic', 'Fall', 'Bluered', 'Sunset',
  ],
};
const cmapRank = (cat, name) => {
  const list = CMAP_FIRST[cat];
  if (!list) return 100;
  const i = list.indexOf(name);
  return i < 0 ? 100 : i;
};
/* 设计系统色阶：品牌与色相族都按前端常见度排。
   Tailwind 前置；每个品牌内部先出 blue / red / green 等常用族，
   slate / gray 等中性族靠后。族内 50→900 的色档顺序是有意义的，保持原样。 */
const DS_BRANDS = [
  ['Tailwind', DATA.ds.tw3 || {}, [
    'blue', 'red', 'green', 'orange', 'amber', 'yellow', 'teal', 'cyan', 'sky',
    'indigo', 'violet', 'purple', 'pink', 'rose', 'emerald', 'lime', 'fuchsia',
    'slate', 'gray', 'zinc', 'neutral', 'stone',
  ]],
  ['Bootstrap 5', DATA.ds.bs5 || {}, [
    'blue', 'red', 'green', 'orange', 'yellow', 'cyan', 'teal', 'purple', 'pink',
    'indigo', 'gray',
  ]],
  ['Material', DATA.ds.material || {}, [
    'blue', 'red', 'green', 'orange', 'purple', 'teal', 'cyan', 'pink', 'indigo',
    'yellow', 'amber', 'lime', 'brown', 'grey',
  ]],
];
// 全部 colormap 摊平：{name, cat, bucket, type, colors}——按桶常用度 + 桶内常用度展开
/* cat = data.js 里的**出处分组**（不动：改名、折算都不碰它）；bucket = 筛选轴上的
   桶（grBucket 折算来的）——面板按钮、hash、计数一律按 bucket 走。 */
const GRAD_ALL = [];
/* 组在桶内的先后 = 折算表的登记顺序（即各来源的展示序）；折算表里没有的新组
   排在最后，各自成一桶（不登记就整组消失是绝不能有的静默丢数据）。 */
const DATA_CMAP_GROUPS = Object.keys(DATA.cmaps);
const grGroups = Object.keys(GR_CAT_FOLD).filter(g => Object.prototype.hasOwnProperty.call(DATA.cmaps, g))
  .concat(DATA_CMAP_GROUPS.filter(g => !Object.prototype.hasOwnProperty.call(GR_CAT_FOLD, g)));
/* 桶清单 = 排序表里有的（且库里有货的）+ 未登记的组各自成桶 */
const grCats = GR_CAT_ORDER.filter(c => c === DS_CAT || grGroups.some(g => grBucket(g) === c))
  .concat(grGroups.filter(g => !Object.prototype.hasOwnProperty.call(GR_CAT_FOLD, g)));
/* hash 里的 gc 值 → 桶 key。gc 存的是桶；出处分组经 grBucket() 折过来
   （不折 = 已分享的链接静默失效）。非法值一律回 'all'
   ——hash 是不可信输入，面板与结果区必须始终一致。 */
function grCatFromHash(v) {
  if (!v || v === 'all') return 'all';
  const b = grBucket(v);
  return grCats.includes(b) ? b : 'all';
}
grCats.forEach(c => {
  if (c === DS_CAT) return;   // 设计系统在下方单独展开
  const entries = [];
  grGroups.forEach(g => {
    if (grBucket(g) !== c) return;
    (DATA.cmaps[g] || []).forEach(en => entries.push({ g: g, name: en[0], colors: en[1] }));
  });
  entries.sort((a, b) => cmapRank(c, a.name) - cmapRank(c, b.name));  // 稳定排序：同档保留官方顺序
  entries.forEach(en => {
    GRAD_ALL.push({name: en.name, cat: en.g, bucket: c, type: (DATA.cmapTypes || {})[en.name] || 'other', colors: en.colors});
  });
});
DS_BRANDS.forEach(([brand, obj, familyOrder]) => {
  const keys = Object.keys(obj);
  keys.sort((a, b) => {
    const ia = familyOrder.indexOf(a), ib = familyOrder.indexOf(b);
    return (ia < 0 ? 100 : ia) - (ib < 0 ? 100 : ib);  // 稳定排序：未列出的族保持原序
  });
  keys.forEach(k => {
    const vals = obj[k];
    if (Array.isArray(vals) && vals.length) {
      GRAD_ALL.push({name: brand + ' · ' + k, cat: DS_CAT, bucket: DS_CAT, type: 'ds', colors: vals});
    }
  });
});
/* 原始次序（= 推荐顺序）的下标：属性排序的**次键**统一用它兜底——
   同属性同分时次序可预期，不随数据顺序抖动（与单色页 colorCmp 的名字键同一约定）。 */
GRAD_ALL.forEach((en, i) => { en._i = i; });

/* ===== 色阶的排序（FACET.grSort） =====
   契约与单色页（FACET.colSort）完全同一套：默认 'pop' = 推荐顺序，其余是属性排序（整张表
   一起排，不按来源分块）；排序不改命中集合，但算一个条件：条件条出 chip、底栏计数、
   可单独撤销。属性指标在第一次用到时才算（记在条目上）——「色盲安全优先」要跑三种色觉
   模拟 × 45 个非相邻色对，首屏就全算是白烧预算。 */
const RAMP_SORT_LABEL = {
  pop: '推荐顺序（常用优先）',
  name: '按名称（拼音 / 字母序）',
  type: '按类型（顺序 → 发散 → 循环）',
  span: '明度跨度 大 → 小',
  sep: '级间色距 大 → 小',
  cvd: '色盲安全优先',
};
/* 每个排法一句话说明（挂在下拉的 option 上）：
   与多色组合页的排序下拉同一写法（标题解释「这一档排的是什么」）。 */
const RAMP_SORT_TITLE = {
  pop: '来源分区常用度 + 类内常用度：感知均匀（推荐）/ matplotlib 官方内置 / Crameri / cmocean 在前，类内 viridis / RdBu / Blues 等常用色阶优先',
  name: '按色阶名字的字母序（色阶名都是拉丁字母名；设计系统色阶的族名也按字母）',
  type: '按类型分组：顺序 → 发散 → 定性 → 循环 → 彩虹型 → 设计系统（与「类型」筛选轴同一口径）',
  span: '整条色阶的明度跨度（CIELAB L* 的极差）：跨度越大，映射连续量时可用的层次越足',
  sep: '相邻两级的最小 ΔE2000：越大越不会在色阶里出现两级几乎同色的重复档位',
  cvd: '通过色盲安全审计的排前面（红 / 绿 / 蓝色盲模拟下非相邻档位的最小 ΔE2000 ≥ ' +
    (typeof CVD_MIN_DE !== 'undefined' ? CVD_MIN_DE : 5) + '），同档内再按最差色对的 ΔE 从大到小——与多色组合页的「色盲安全优先」同一口径',
};
/* 一条色阶的排序指标（懒算 + 缓存到条目上）：span = 明度跨度（CIELAB L* 的极差）、
   sep = 相邻两级的最小 ΔE2000、cvd = 三种色觉模拟下**非相邻**档位之间的最小 ΔE2000。
   cvd 判「非相邻」：色阶是连续渐变，相邻两级本来就该接近（见 pairPairs 的
   skipAdjacent）；循环型色阶（hsv / Phase）首尾两级在环上是邻居，一并排除。 */
function rampMetric(en, key) {
  if (!en._m) en._m = {};
  if (en._m[key] !== undefined) return en._m[key];
  const cols = en.colors || [];
  let v = 0;
  if (key === 'span') {
    const Ls = cols.map(c => hexToLab(c)[0]);
    v = Ls.length ? Math.max.apply(null, Ls) - Math.min.apply(null, Ls) : 0;
    /* hexToLab 对非法 HEX 返回 [NaN,…] → 极值也是 NaN。NaN 会被缓存进 en._m
       并永久返回，比较器拿到 NaN 后次序未定义 → 排序结果抖动。
       与下面 sep / cvd 同一口径：不是有限值就当 0。 */
    if (!isFinite(v)) v = 0;
  } else if (key === 'sep') {
    let m = Infinity;
    for (let i = 1; i < cols.length; i++) m = Math.min(m, deltaE2000(cols[i - 1], cols[i]));
    v = isFinite(m) ? m : 0;
  } else if (key === 'cvd') {
    let m = Infinity;
    ['protan', 'deutan', 'tritan'].forEach(mode => {
      const r = pairPairs(cols, mode, true, en.type === 'cyc');
      if (isFinite(r.min)) m = Math.min(m, r.min);
    });
    v = isFinite(m) ? m : 0;
  }
  en._m[key] = v;
  return v;
}
/* 色阶的比较器：首键是本档位的属性，同分用原始次序兜底。 */
function rampCmp(a, b, mode) {
  const ord = a._i - b._i;
  if (mode === 'name') return a.name.localeCompare(b.name, 'en') || ord;
  if (mode === 'type') {
    const ta = TYPE_ORDER.indexOf(a.type), tb = TYPE_ORDER.indexOf(b.type);
    return (ta < 0 ? 99 : ta) - (tb < 0 ? 99 : tb) || ord;
  }
  if (mode === 'span') return rampMetric(b, 'span') - rampMetric(a, 'span') || ord;
  if (mode === 'sep') return rampMetric(b, 'sep') - rampMetric(a, 'sep') || ord;
  if (mode === 'cvd') {
    /* 与多色组合页的「色盲安全优先」**同一口径**：通过审计的排前面，
       同档内再按最差色对的 ΔE 从大到小（那边是两两，这里是非相邻档位）。 */
    const pa = rampMetric(a, 'cvd') >= CVD_MIN_DE ? 0 : 1;
    const pb = rampMetric(b, 'cvd') >= CVD_MIN_DE ? 0 : 1;
    return (pa - pb) || (rampMetric(b, 'cvd') - rampMetric(a, 'cvd')) || ord;
  }
  return ord;   // 'pop'：保持推荐次序
}
/* 一条色阶的「次字段」搜索域：出处组 key（en.cat）+ 桶显示名 + 组级别名 + 桶级别名。
   界面上看得见的字都进域——面板上的来源钮写「matplotlib · 官方内置」，搜「matplotlib」
   就该命中；改名前的旧名也进域（GR_CAT_ALIAS 按组 key，GR_BUCKET_ALIAS 按桶）。
   搜索域只写一份：排序（rampSearchRank）与判定（rampMatchQ）共用它。 */
function rampCatWords(en) {
  const bucket = en.bucket || en.cat;
  const groupAlias = GR_CAT_ALIAS[en.cat] || [];
  const bucketAlias = GR_BUCKET_ALIAS[bucket] || [];
  const label = GR_CAT_LABEL[bucket] || '';
  return [en.cat, label, ...groupAlias, ...bucketAlias];
}
/* 搜索的相关度（与单色页 colorSearchRank 同一约定：有搜索词时它是**第一排序键**，
   当前排法降为次键——排序不是被搜索顶掉，而是被搜索降为次键）。
   搜「blue」时，完全同名的 Blues 应排在只「包含」blue 的条目之前。 */
function rampSearchRank(en, q) {
  /* 三页共用的 searchRank（见 01-color-science.js）：主字段 = 色阶名。
     类别 key / 类别显示名 / 类别别名 / 类型名 / 场景词只管**能不能命中**
     （过滤层），不参与排序。档数与色板页、单色页一致（0 完全同名 / 1 词首 / 2 只是包含）。 */
  return searchRank([en.name], q);
}

/* 色阶的搜索判定：名称 + 类别（来源库名 + 显示名 + 别名）+ 场景名。类别进搜索域：面板上有
   「cmocean · 海洋地理」这个类别钮，搜「海洋」却 0 命中不对；显示名、别名、类型名、旧名
   同样进域——这些都是界面上看得见的字。内容渲染 / 按钮计数 / 初轮计数 / 全局命中数
   四处调用必须用同一个判定。 */
function rampMatchQ(en, qRaw) {
  const q = (qRaw || '').trim().toLowerCase();
  if (!q) return true;
  const scn = CMAP_SCENE_WORDS[en.name] || [];
  /* 类型名也进搜索域：搜「彩虹型」得能命中那 13 条，搜「顺序」得能拿到全部 104 条
     顺序色阶——类型名写在筛选按钮上，看得见却搜不到。 */
  const typeZh = TYPE_ZH[en.type] || '';
  /* 改名后的旧名也进搜索域：搜「Gray」仍要能命中「cmocean · Gray」。
     反查表在 02 的 RAMP_RENAME 里，这里按「现名 → 旧名」取。 */
  const oldName = RAMP_OLDNAME_OF[en.name] || '';
  /* 类别词（出处组 key / 桶显示名 / 组级别名 / 桶级别名）——搜索域只写一份（rampCatWords），
     排序与判定共用，不会一处加了另一处没加。 */
  const catWords = rampCatWords(en);
  return en.name.toLowerCase().includes(q)
    || catWords.some(w => String(w).toLowerCase().includes(q))
    || String(typeZh).toLowerCase().includes(q)
    || String(oldName).toLowerCase().includes(q)
    || scn.some(w => w.includes(q));
}

/* 类别 / 类型按钮由 buildFacets() 统一建在筛选面板，状态存 FACET.grCat / grType；
   本函数只画内容 + 回填按钮计数 */
/* 一条色阶的 DOM：标题行（名字 + 类型徽标 + 操作组）+ 色标条。色阶列表与收藏视图共用这一份。
   类型徽标：色阶的「什么形」（顺序 / 发散 / 定性 / 循环 / 彩虹型 / 设计系统）是这一页
   的两根筛选轴之一，卡片上不写就只剩一个光秃秃的名字——多色组合卡有分类角标，
   色阶卡也该有一枚，扫一眼就知道这条能不能拿来画连续量。 */
function cmapBlock(name, vals, type) {
  const d = document.createElement('div');
  const active = !!(state.preview && state.preview.kind === 'cmap' && state.preview.name === name);
  d.className = 'cmb' + (active ? ' on' : '');
  d.dataset.cmap = name;
  if (active) d.setAttribute('aria-current', 'true');
  d.title = '点色标 = 应用该色 · 点名字行 = 应用整条色阶';
  const favOn = isRampFavName(name);
  /* 类型徽标：查不到类型就不画（不留空壳），徽标里的字就是类型名本身 */
  const typeZh = TYPE_ZH[type] || '';
  d.innerHTML = '<div class="cmrow"><span class="cmn">' + esc(name) + '</span>' +
    (typeZh ? '<span class="badge cmtype">' + esc(typeZh) + '</span>' : '') +
    /* 操作组（★ 收藏 / ⧉ 复制）贴在色阶条的右上角，与色板卡、单色 chip 同一套：
       三类条目的「就这一项」操作一样齐。 */
    '<span class="ops">' +
      '<button class="fav' + (favOn ? ' on' : '') + '" tabindex="-1" aria-pressed="' + favOn + '" title="' + (favOn ? '取消收藏' : '收藏这条色阶') + '" aria-label="' + (favOn ? '取消收藏这条色阶 ' : '收藏这条色阶 ') + esc(name) + '">' + (favOn ? '★' : '☆') + '</button>' +
      '<button class="cp" tabindex="-1" title="复制整条色阶（' + vals.length + ' 个色标）" aria-label="复制整条色阶 ' + esc(name) + '"></button>' +
    '</span></div>' +
    '<div class="strip">' +
    vals.map(c => '<i class="s" tabindex="-1" role="button" style="background:' + c + '" data-hex="' + c + '" aria-keyshortcuts="Enter Space Shift+Enter Shift+Space C F" aria-label="色标 ' + c.toUpperCase() + '，回车应用该色，Shift+回车应用整条色阶，右键或菜单键打开复制菜单" title="' + c.toUpperCase() + ' · 左键应用该色 · Shift+左键应用整条色阶 · 右键复制"></i>').join('') +
    '</div>';
  /* 两枚行动钮都退出 Tab 序：色阶有 234 条，每条两个按钮 → 468 个停靠点。
     色阶网格本身只占一个 Tab 停靠点，键盘用户用方向键在色标间走；
     收藏 / 复制改由「色标获得焦点后按 F / C」触发（见本文件下方的色标键盘处理）。 */
  const favBtn = d.querySelector('.fav');
  favBtn.addEventListener('click', e => {
    e.stopPropagation();
    const on = toggleRampFav(name);
    favBtn.classList.toggle('on', on);
    favBtn.setAttribute('aria-pressed', String(on));
    favBtn.textContent = on ? '★' : '☆';
    favBtn.title = on ? '取消收藏' : '收藏这条色阶';
    /* 可及名跟着收藏态走（名字里带色阶名——234 条色阶的收藏键同名，
       读屏的按钮列表里根本分不清哪一个是哪一个） */
    favBtn.setAttribute('aria-label', (on ? '取消收藏这条色阶 ' : '收藏这条色阶 ') + name);
  });
  d.querySelector('.cp').addEventListener('click', e => {
    e.stopPropagation();
    copyText('cmap = [' + vals.map(c => "'" + c.toUpperCase() + "'").join(', ') + ']', name + ' 色标', 'palette');
  });
  /* 色阶卡的两种「应用」：点**单个色标** = 应用该色，点**卡片其它位置**（名字行）= 应用
     整条色阶——与多色组合完全同一套契约。色标是看得见、点得准的最小单位，单击就该落在
     它身上；Shift/Alt+点色标（键盘 Shift+回车）也留着，触屏没有修饰键也不丢入口。 */
  d.addEventListener('click', e => {
    if (e.target.closest('button')) return;   // ★ / ⧉ 只做自己的事
    const seg = e.target.closest('.s');
    if (seg) {
      e.stopPropagation();
      if (e.shiftKey || e.altKey) previewCmapCard(d);   // Shift/Alt = 整条色阶
      else colorLeftClick(seg.dataset.hex, '');          // 默认 = 该单个颜色
      return;
    }
    previewCmapCard(d);
  });
  return d;
}
/* 整条色阶预览的唯一入口：键盘处理与卡片点击共用。
   色值直接从 DOM 里的色标取，避免再维护一份闭包 / 名称索引。 */
function previewCmapCard(card) {
  if (!card || !card.dataset.cmap) return;
  const colors = Array.from(card.querySelectorAll('.strip .s[data-hex]'))
    .map(s => s.dataset.hex);
  if (!colors.length) return;
  setPreview({ kind: 'cmap', name: card.dataset.cmap, colors });
}
function renderGrad() {
  const wrap = $('#grWrap');
  const catEl = $('#grCat');
  const typeEl = $('#grType');
  let lastTotal = 0;
  /* 容器不在时不要抛错：抛错会一路冒到 setContent（切标签页那条路没有 try/catch），
     结果区一片空白：没有空态、#curCnt 还留着上一页的条数。容器不在的情形真实存在
     （离线缓存里的 index.html 与脚本可以差好几版）。这里给一个「什么都不画、
     但如实汇报 0 条」的引擎。 */
  if (!wrap || !catEl || !typeEl) {
    return {
      render() {
        if (typeof renderResultCnt === 'function') renderResultCnt(0, countUnit('ramp'));
        if (typeof reportEmptyState === 'function') reportEmptyState('ramp', 0);
      },
      updateCounts() {},
      get total() { return 0; }
    };
  }

  function block(name, vals, type) {
    return cmapBlock(name, vals, type);
  }
  function render(qRaw) {
    const q = (qRaw || '').trim().toLowerCase();
    const cat = FACET.grCat, type = FACET.grType;
    wrap.innerHTML = '';
    let total = 0;
    /* 先过筛（来源 × 类型 × 搜索词），再排序：
       排序改的是**次序**，不改命中集合——所以徽标与命中数与排序无关。 */
    const hits = GRAD_ALL.filter(en => rampPass(en, { cat: cat, type: type, cvd: FACET.grCvd, q: q }));
    /* 排序（FACET.grSort）：默认 'pop' 保持推荐次序；属性排序时整张表一起排
       （按来源分块会让「按明度跨度排」只在块内生效，与字面意思不符）。
       有搜索词时相关度是第一键、当前排法降为次键（与单色页同一约定）。 */
    const mode = FACET.grSort || 'pop';
    const rank = q ? rampSearchRank : null;
    hits.sort((a, b) => (rank ? rank(a, q) - rank(b, q) : 0) || rampCmp(a, b, mode));
    hits.forEach(en => {
      total++;
      wrap.appendChild(block(en.name, en.colors, en.type));
    });
    // 234 条色阶 × 9–11 个色标 = 2400+ 个可聚焦元素——全部留在 Tab 序里，
    // 键盘用户要按上千次才能越过结果区。整个色阶列表只占一个停靠点，
    // ←→ 在条内移动、↑↓ 在相邻色阶条之间跳（见 09-shell 的方向键导航）。
    initRovingStop(wrap, '.strip .s');
    // 分面计数：类别按钮在「当前类型 + 关键词」下的分布；类型按钮在「当前类别 + 关键词」下的分布
    updateCounts(q);
    // 命中数由结果区抬头统一显示（#curCnt），这里不再另起一处计数
    lastTotal = total;
    // 命中数只显示当前类型的（结果区抬头 #curCnt）
    if (typeof renderResultCnt === 'function' && contentType === 'ramp') renderResultCnt(total, countUnit('ramp'));
    // 空态统一由 #curEmpty 出（06 的 renderEmptyState）：引擎不带内联空态块，
    // 否则与全局空态同屏叠加（两处各带一个「清空搜索」按钮，语义还不一致）
    if (typeof reportEmptyState === 'function') reportEmptyState('ramp', total);
  }
  /* 按钮计数回填（内容渲染也要调；分区还没渲染时 buildFacets 直接调它）。
     口径与 06 分面约定一致：「全部」= 清掉本维度（其它条件保持）的命中数；
     选中的选项也照样显示徽标，0 命中变暗（与类型轴同一规则）。 */
  function updateCounts(q) {
    const cat = FACET.grCat, type = FACET.grType;
    catEl.querySelectorAll('.fbtn').forEach(x => {
      const on = x.dataset.v === cat;
      /* 类别按钮 = 「若改选这个类别还剩多少」：类型与搜索保持，清掉类别限制 */
      const n = GRAD_ALL.filter(en => rampPass(en, {
        cat: x.dataset.v, type: type, cvd: FACET.grCvd, q: q
      })).length;
      setBtnCount(x, n, countUnit('ramp'));
      dimIfZero(x, on, n, x.dataset.v);
    });
    typeEl.querySelectorAll('.fbtn').forEach(x => {
      const on = x.dataset.v === type;
      const n = GRAD_ALL.filter(en => rampPass(en, {
        cat: cat, type: x.dataset.v, cvd: FACET.grCvd, q: q
      })).length;
      setBtnCount(x, n, countUnit('ramp'));
      dimIfZero(x, on, n, x.dataset.v);
    });
    /* 「色盲安全 ✓」开关的徽标 = 「只留这一类时还剩多少条」
       （与单色页「白底可读 ✓」的徽标同一口径：开关也是分面的一种） */
    const gcBtn = $('#grCvdBtn');
    if (gcBtn) {
      const n = GRAD_ALL.filter(en => rampPass(en, {
        cat: cat, type: type, cvd: true, q: q
      })).length;
      setBtnCount(gcBtn, n, countUnit('ramp'));
    }
  }
  updateCounts(curState.q);

  // 设计系统色阶并入 GRAD_ALL（类别「设计系统色阶」），不单独渲染
  // 暴露 render + total（全局搜索 / 分区导航用），render 的 q 由全局搜索统一喂
  return { render, updateCounts, get total() { return lastTotal; } };
}

/* ===== chips 交互（事件委托） =====
   色阶条的点击由 cmapBlock 自己处理：点色标 = 应用该色 / Shift+点 = 应用整条。 */
document.addEventListener('click', e => {
  const chip = e.target.closest('.chip');
  if (chip && chip.dataset.hex) {
    // chip 右上角 ★：收藏/取消收藏该单色（传统色 / 命名色 tab 与收藏页通用）
    // toggleColorFav 内部已同步重绘收藏页；集合页 chip 就地更新星标样式
    const fv = e.target.closest('.unfav');
    if (fv && chip.contains(fv)) {
      const added = toggleColorFav(chip.dataset.label, chip.dataset.hex);
      /* 星标状态统一由 syncColorFavChips() 写——右键菜单里的「收藏该色」也走它：
         同一个色可能在「传统色」「CSS」「xkcd」「收藏页」出现多次，
         各写各的会出现一处亮着 ★、另一处还是 ☆ 的分裂状态。 */
      syncColorFavChips(chip.dataset.hex, added);
      return;
    }
    /* chip 右上角 ⧉ = 复制这个色的 HEX，与右键菜单第一项「复制 HEX」同一动作，
       给触屏用户一条够得着的路。 */
    const cp = e.target.closest('.cp');
    if (cp && chip.contains(cp)) {
      copyText(String(chip.dataset.hex).toUpperCase(), chip.dataset.label, 'color', chip.dataset.hex);
      return;
    }
    // 左键 = 预览该色的明度阶；
    // 复制（HEX / RGB / 名称 / 查近似色）走右键菜单（触屏长按同一菜单）
    colorLeftClick(chip.dataset.hex, chip.dataset.label);
    return;
  }
});

/* ===== chip / 色标的键盘可达性 =====
   单色 chip 与渐变色标都可聚焦（tabindex=0 + Enter / 空格）：1623 个单色的键盘用户既不
   能预览也不能打开复制菜单，整个「单色」类型对键盘是关死的；复制走已有的 contextmenu
   （菜单键 / Shift+F10 在 focus 元素上触发）。键盘与鼠标同一套契约：chip 回车 / 空格 =
   预览明度阶，复制只在菜单里；色阶条回车 / 空格 = 应用该色（5 级明度阶），Shift/Alt+回车
   = 应用整条色阶（Tab 经济性由方向键接管）。 */
document.addEventListener('keydown', e => {
  const chip = e.target.closest && e.target.closest('.chip[data-hex]');
  if (chip) {
    // chip 内的 ☆ 收藏钮是真按钮：它自己处理 Enter/Space（原生 click），
    // 这里不能顺手再预览一次（否则一次按键既收藏又切预览）
    if (e.target !== chip && e.target.closest && e.target.closest('button')) return;
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); colorLeftClick(chip.dataset.hex, chip.dataset.label); return; }
    /* F = 收藏/取消收藏：chip 内的 ☆ 按钮退出 Tab 序后（否则 1623 枚 chip 要按上千次 Tab），
       收藏改由焦点所在 chip 上的 F 键触发；鼠标路径仍是点右上角 ☆。
       走真实按钮的 click 而不是自己改状态——收藏的落盘 / 重绘逻辑只写在那一条路径上。 */
    if (e.key === 'f' || e.key === 'F') {
      e.preventDefault();
      const fv = chip.querySelector('.unfav');
      if (fv) fv.click();
      return;
    }
    return;
  }
  const seg = e.target.closest && e.target.closest('.strip .s[data-hex]');
  if (seg) {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      /* 与鼠标同一契约——回车 / 空格 = 应用该色（5 级明度阶），
         Shift/Alt+回车 = 应用整条色阶。 */
      if (e.shiftKey || e.altKey) previewCmapCard(seg.closest('.cmb'));
      else colorLeftClick(seg.dataset.hex, '');
      return;
    }
    /* C = 复制整条色阶：色阶条右上角的 ⧉ 按钮退出 Tab 序后（234 条 × 2 枚 → 468 个停靠点），
       改由焦点所在色标上的 C 键触发；鼠标路径仍是点条上的 ⧉。 */
    if (e.key === 'c' || e.key === 'C') {
      e.preventDefault();
      const btn = seg.closest('.cmb') && seg.closest('.cmb').querySelector('.cp');
      if (btn) btn.click();
      return;
    }
    /* F = 收藏/取消收藏这条色阶：与色板卡、单色 chip 同一套键位。 */
    if (e.key === 'f' || e.key === 'F') {
      e.preventDefault();
      const btn = seg.closest('.cmb') && seg.closest('.cmb').querySelector('.fav');
      if (btn) btn.click();
      return;
    }
  }
});

/* ===== 分区专属分面：统一构建进「筛选」面板 =====
   按钮 DOM 在这里一次性建好，状态写 FACET（02-store），内容渲染仍是各分区引擎的职责
   （未渲染就先只记状态 + 刷计数，滚动到分区时 ensureRendered 按 FACET 首渲）。
   数据在解析期已就绪，这里只是 ~40 个按钮的构建与一轮计数。 */
function buildFacets() {
  /* —— 单色：色系（色样 + 族名 + 数量）——
     色系这一轴用与面板里其它分面同一套按钮语言（.fbtn + 数量徽标 .fc）：
     颜色是色系的身份线索，圆点缩成按钮里的一个色样，族名写在旁边——一眼可读，不必悬停。 */
  const hueSpec = [
    { el: '#colHue', key: 'colHue', items: CFG_COLOR.items, eng: () => COLOR },
  ];
  hueSpec.forEach(spec => {
    const hueEl = $(spec.el);
    if (!hueEl) return;
    const fams = HUE_ORDER.filter(f => spec.items.some(it => it.fam === f));
    const mkHueBtn = (v, label, title) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'fbtn hsl';
      b.dataset.v = v;
      b.textContent = label;
      b.title = title;
      /* 说明文字另存一份：计数刷新时要把数字缀到说明**末尾**，
         直接在 title 上拼会越拼越长（「红——只显示这一族（12）（15）」）。 */
      b.dataset.desc = title;
      b.setAttribute('role', 'radio');
      b.setAttribute('aria-checked', 'false');
      /* 单选组语义：点已选中的那个仍是选中（不切换）。复位入口是组里的第一枚
         「全部色系」按钮，明摆着——再保留切换反而会坑人：方向键从蓝回到红时，
         红刚被选中就被「切」没了，单选组不再是单选组。 */
      b.addEventListener('click', () => {
        FACET[spec.key] = v;
        syncFacetButtons();
        renderAfterFacet(spec.eng());
      });
      return b;
    };
    // 「全部色系」显式复位：组里第一枚按钮，不限色系
    hueEl.appendChild(mkHueBtn('all', '全部色系', '取消色系筛选，显示所有色系'));
    fams.forEach(f => {
      const b = mkHueBtn(f, HUE_ZH[f], HUE_ZH[f] + '——只显示这一族');
      /* 色样：色系的身份线索（红点就是红族）。色值取自 --hue-* token——
         深色主题指向 -d 档（明度调一档，色相彩度不动），见 tokens.css。 */
      const sw = document.createElement('i');
      sw.className = 'hsw';
      sw.style.background = hueDot(f);
      sw.setAttribute('aria-hidden', 'true');
      b.insertBefore(sw, b.firstChild);
      hueEl.appendChild(b);
    });
  });

  /* —— 单色：明度档（浅色 / 中间调 / 深色）——
     与色系正交的一维：色系答「什么颜色」，明度答「多亮多深」——
     选色进论文时「白底上画不画得出来」是最常问的一句，只有色系轴时答不了。 */
  const lightEl = $('#colLight');
  if (lightEl) {
    const LIGHT_TITLE = {
      all: '不限制明度，显示全部',
      light: '浅色（Oklch 明度 L ≥ 0.75）——白底上偏淡，适合大面积填充',
      mid: '中间调（0.45 < L < 0.75）——线条与文字最常用的中段',
      deep: '深色（L ≤ 0.45）——白底上对比度足，适合细线与小标记',
    };
    lightEl.querySelectorAll('.fbtn').forEach(b => {
      const v = b.dataset.v;
      b.title = LIGHT_TITLE[v] || LIGHT_TITLE.all;
      b.addEventListener('click', () => {
        FACET.colLight = v;
        syncFacetButtons();
        renderAfterFacet(COLOR);
      });
    });
  }

  /* —— 单色：鲜艳度档（淡 / 适中 / 艳）——
     与明度正交的一维：明度答「多亮多深」，鲜艳度答「多艳」——金 #FFD700 与暗金
     #B8860B 明度差一大截，彩度却差不多。三档互斥且覆盖全库（见 01 的 CHROMA_ZH）。 */
  const chromaEl = $('#colChroma');
  if (chromaEl) {
    const CHROMA_TITLE = {
      all: '不限制鲜艳度，显示全部',
      soft: '淡（Oklch 彩度 C* < 0.08）——低彩度：粉、灰调、莫兰迪那一类',
      mid: '适中（0.08 ≤ C* < 0.14）——日常配色最常用的彩度区间',
      vivid: '艳（C* ≥ 0.14）——高彩度：图表里最抓眼，也最容易在投影上刺眼',
    };
    chromaEl.querySelectorAll('.fbtn').forEach(b => {
      const v = b.dataset.v;
      b.title = CHROMA_TITLE[v] || CHROMA_TITLE.all;
      b.addEventListener('click', () => {
        FACET.colChroma = v;
        syncFacetButtons();
        renderAfterFacet(COLOR);
      });
    });
  }

  /* —— 单色：「白底可读」开关（对纯白底对比度 ≥ 4.5）——
     与「色盲安全 ✓」同一类：不是一档一档的轴，而是一个「只要这一类」的开关。
     问的是「这个色画在白底的论文图里看不看得清」。 */
  const readBtn = $('#colReadableBtn');
  if (readBtn) {
    readBtn.addEventListener('click', () => {
      FACET.colReadable = !FACET.colReadable;
      syncFacetButtons();
      renderAfterFacet(COLOR);
    });
  }

  /* —— 色阶：「色盲安全 ✓」开关 ——
     与另两页的同类开关一样是「只要这一类」的质量闸门：判据 = 三种色觉模拟下**非相邻**
     档位之间的最小 ΔE2000 ≥ CVD_MIN_DE（相邻档位本就接近——与预览区体检同一把尺）。 */
  const grCvdBtn = $('#grCvdBtn');
  if (grCvdBtn) {
    grCvdBtn.addEventListener('click', () => {
      FACET.grCvd = !FACET.grCvd;
      syncFacetButtons();
      renderAfterFacet(GRAD);
    });
  }

  /* —— 渐变色：来源（全部 + 各来源组）+ 类型（全部 + 六种：seq/div/qual/cyc/other/ds）——
     「全部」独立创建；否则第一个类目（感知均匀·推荐）会被吞成「全部」而无法筛选 */
  const catEl = $('#grCat'), typeEl = $('#grType');
  const mkBtn = (el, label, v, title) => {
    const b = document.createElement('button');
    b.className = 'fbtn';
    b.dataset.v = v;
    b.textContent = label;
    b.title = title;
    b.setAttribute('role', 'radio');
    b.setAttribute('aria-checked', 'false');
    b.addEventListener('click', () => {
      FACET[el === catEl ? 'grCat' : 'grType'] = v;
      syncFacetButtons();
      renderAfterFacet(GRAD);
    });
    el.appendChild(b);
  };
  if (catEl && typeEl) {
    mkBtn(catEl, '全部', 'all', '全部 colormap');
    grCats.forEach(c => {
      /* 设计系统那组也走 GR_CAT_LABEL：显示名与说明统一在两处维护 */
      mkBtn(catEl, GR_CAT_LABEL[c] || c.replace(/（.*?）/, ''), c, GR_CAT_TITLE[c] || c);
    });
    mkBtn(typeEl, '全部', 'all', '全部类型');
    TYPE_ORDER.forEach(t => mkBtn(typeEl, TYPE_ZH[t], t,
      (TYPE_TITLE[t] || TYPE_ZH[t]) +
        // 类型轴是语义轴——跨全部来源聚合，不受来源轴语义切片限制。
        // 用户筛了「来源 = matplotlib · 正负对比」再看类型时，必须知道这里还剩别的来源。
        (t === 'ds' ? '' : '；本维度跨全部来源聚合，包含 Crameri / cmocean / Plotly 等来源里的同类色阶')));
  }

  /* —— 收藏：类型（全部 / 色板 / 单色 / 色阶）—— */
  $$('#fvKind .fbtn').forEach(b => {
    b.addEventListener('click', () => {
      FACET.favKind = b.dataset.v;
      syncFacetButtons();
      renderAfterFacet(null, 'fav');
    });
  });

  /* —— 色阶：排序方式（原生 select，与多色组合 / 单色的「排序」同一控件）——
     排序不改命中集合，但会改顺序，所以它算一个**条件**：
     条件条里出「排序：…」chip、底栏计入已启用条件数、可单独撤销。 */
  const grSortEl = $('#grSort');
  if (grSortEl) {
    /* 选项由 RAMP_SORT_LABEL 生成——标签只有一份（面板下拉与条件条 chip 共用），
       不会出现「下拉写 A、条件条写 B」（与单色页 COLOR_SORT_LABEL 同一约定）。
       每个选项另带一句说明（title）：这一档排的到底是什么。 */
    grSortEl.innerHTML = Object.keys(RAMP_SORT_LABEL)
      .map(k => '<option value="' + k + '" title="' + esc(RAMP_SORT_TITLE[k] || '') + '">'
        + RAMP_SORT_LABEL[k] + '</option>').join('');
    grSortEl.value = FACET.grSort || 'pop';
    grSortEl.addEventListener('change', e => {
      FACET.grSort = e.target.value;
      syncFacetButtons();
      renderAfterFacet(GRAD);
    });
  }

  /* —— 单色：来源按钮（传统色 / CSS 命名色 / xkcd 命名色），HTML 里只留静态钮，这里接事件 —— */
  /* 顶层绑定一律用 bindOn()（元素不在就跳过绑定，不抛错）：这里若用裸的
     addEventListener，元素不在时抛的 TypeError 会把 buildFacets() 的后半段
     一起带走（初始的徽标填数 + 随后的 syncFacetLabels()），分面按钮就没有条数徽标。 */
  bindOn('#colSrc', 'click', e => {
    const b = e.target.closest('.fbtn'); if (!b) return;
    FACET.colSrc = b.dataset.v;
    syncFacetButtons();
    renderAfterFacet(COLOR);
  });

  /* —— 单色：排序方式（原生 select，与多色组合的「排序」同一控件）——
     排序不改命中集合，但会改顺序，所以它算一个**条件**：
     条件条里出「排序：…」chip、底栏计入已启用条件数、可单独撤销。 */
  const colSortEl = $('#colSort');
  if (colSortEl) {
    /* 选项由 COLOR_SORT_LABEL 生成——标签只有一份（面板下拉与条件条 chip 共用），
       不会出现「下拉写 A、条件条写 B」。 */
    colSortEl.innerHTML = Object.keys(COLOR_SORT_LABEL)
      .map(k => '<option value="' + k + '" title="' + esc(COLOR_SORT_TITLE[k] || '') + '">'
        + COLOR_SORT_LABEL[k] + '</option>').join('');
    colSortEl.value = FACET.colSort || 'pop';
    colSortEl.addEventListener('change', e => {
      FACET.colSort = e.target.value;
      syncFacetButtons();
      renderAfterFacet(COLOR);
    });
  }

  /* 初轮回填：按钮选中态 + 各按钮分面计数。引擎多半还没渲染（分区懒加载），grad / 收藏
     两组的计数直接按 GRAD_ALL / FAVS 实算，保证未渲染时徽标就有数。口径与 06 分面约定
     一致：「全部」= 清掉本维度（其它条件保持）的命中数，选中的选项也照样显示徽标。 */
  syncFacetButtons();
  refreshFacetCounts();
  const q0 = curState.q;
  if (catEl && typeEl) {
    catEl.querySelectorAll('.fbtn').forEach(x => {
      const on = FACET.grCat === x.dataset.v;
      const n = GRAD_ALL.filter(en => rampPass(en, {
        cat: x.dataset.v, type: FACET.grType, cvd: FACET.grCvd, q: q0
      })).length;
      setBtnCount(x, n, countUnit('ramp'));
      dimIfZero(x, on, n, x.dataset.v);
    });
    typeEl.querySelectorAll('.fbtn').forEach(x => {
      const on = FACET.grType === x.dataset.v;
      const n = GRAD_ALL.filter(en => rampPass(en, {
        cat: FACET.grCat, type: x.dataset.v, cvd: FACET.grCvd, q: q0
      })).length;
      setBtnCount(x, n, countUnit('ramp'));
      dimIfZero(x, on, n, x.dataset.v);
    });
  }
  /* 收藏计数与 renderFavs 用同一套判定（favMatchQ + favDrawable）：
     搜「莫兰迪」这类只写在色板说明里的词，初次填充的徽标才与渲染后的徽标对得上。 */
  syncFavKindCounts(favCounts((q0 || '').trim().toLowerCase()), FACET.favKind);
}

/* 分面点击后的统一出口：分区引擎已存在就按新 FACET 重渲内容（渲染里会刷按钮计数）；
   还没渲染就只刷一轮计数——滚动到分区时 ensureRendered 会按 FACET 首渲，不会丢条件 */
function renderAfterFacet(eng, fav) {
  /* 分面计数只刷一次：引擎的 render() 内部已经刷过自己那份
     （COLOR.render → updateCounts、GRAD.render → updateCounts），
     再刷一遍就是把同一批判定白跑一遍——单色页一次 updateCounts 要跑 24 遍 colorPass。 */
  let engineRendered = false;
  if (fav === 'fav') {
    if (rendered.fav) renderFavs();
  } else if (eng) {
    eng.render(curState.q);
    engineRendered = true;
  }
  if (!engineRendered && typeof refreshFacetCounts === 'function') refreshFacetCounts();
  if (typeof refreshNavCounts === 'function') refreshNavCounts();
  if (typeof renderActiveFilters === 'function') renderActiveFilters();
  if (typeof syncFilterButtons === 'function') syncFilterButtons();
  if (typeof scheduleHash === 'function') scheduleHash();
}

/* 按 FACET 回填按钮选中态（.on；aria-checked 由 syncRovingTabindex 统一写）；不含计数 */
function syncFacetButtons() {
  /* 色系与其它分面（来源 / 明度 / 色阶来源 / 色阶类型 / 收藏类型）走同一套
     「选中态 = .on」的写法——两处状态容易打架。 */
  [['#colHue', 'colHue'], ['#colLight', 'colLight'], ['#colChroma', 'colChroma'],
   ['#grCat', 'grCat'], ['#grType', 'grType'], ['#colSrc', 'colSrc'], ['#fvKind', 'favKind']]
    .forEach(([sel, key]) => {
      $$(sel + ' .fbtn').forEach(x => {
        const on = x.dataset.v === FACET[key];
        x.classList.toggle('on', on);
      });
    });
  /* 「白底可读」「色盲安全 ✓」是独立开关（不是单选组的一档）：用 aria-pressed，与「只看收藏」
     同一套写法。三页各有一个这样的质量闸门：多色组合 = 色盲安全 ✓（两两 ΔE）、单色 =
     白底可读 ✓（对白底对比度）、色阶 = 色盲安全 ✓（非相邻档位 ΔE）。 */
  const cr = $('#colReadableBtn');
  if (cr) {
    cr.classList.toggle('on', !!FACET.colReadable);
    cr.setAttribute('aria-pressed', String(!!FACET.colReadable));
  }
  const gc = $('#grCvdBtn');
  if (gc) {
    gc.classList.toggle('on', !!FACET.grCvd);
    gc.setAttribute('aria-pressed', String(!!FACET.grCvd));
  }
  // 单色排序：下拉的值跟随状态（hash 还原 / 清空全部后都要回写）
  const cso = $('#colSort');
  if (cso) cso.value = FACET.colSort || 'pop';
  // 色阶排序：同一套写法（hash 还原 / 清空全部 / 撤销 chip 后都要回写）
  const gso = $('#grSort');
  if (gso) gso.value = FACET.grSort || 'pop';
  // 「只看收藏」开关（跨类型的独立开关，不属于任何粒度）——独立开关用 aria-pressed
  const fo = $('#favOnlyBtn');
  if (fo) {
    fo.classList.toggle('on', !!curState.favOnly);
    fo.setAttribute('aria-pressed', String(!!curState.favOnly));
  }
  // 这些组都是单选组：roving 位置与 aria-checked 跟着 .on 走
  syncRovingTabindex();
}

/* 各引擎按钮的分面计数（选项显示「其它条件保持下」的命中数，分面约定不变）。
   分区已渲染 → 引擎.render 已顺带刷过；这里处理未渲染分区与「只动计数不动内容」的时机 */
function refreshFacetCounts() {
  const q = curState.q;
  // GRAD 在 02-store 声明（初始 null）；COLOR 是本文件的引擎句柄，未创建时为 undefined。
  if (typeof COLOR !== 'undefined' && COLOR) COLOR.updateCounts(q);
  if (GRAD) GRAD.updateCounts(q);
}

/* 某分区在当前 FACET + 全局搜索词下的命中总数——不渲染内容，只算数。
   供分区导航 / 全局计数在分区未渲染前用真实筛选结果兜底。 */
function sectionTotal(k, q) {
  q = (q || '').trim().toLowerCase();
  /* 多色组合：与结果区同一套判定（passFilter）。这里若直接 return 0，
     「换个类型看看」的空态入口就不会给出多色组合这一项——
     明明有 272 张卡，却只提示「在色阶中查看」。 */
  if (k === 'pal') {
    // 与 palHits 同一入口；q 由调用方显式传入（传别的词会算错）。
    return palHits(q);
  }
  if (k === 'color') {
    return CFG_COLOR.items.filter(it => colorPass(it, {
      src: FACET.colSrc, hue: FACET.colHue, light: FACET.colLight,
      chroma: FACET.colChroma, readable: !!FACET.colReadable, q: q
    })).length;
  }
  if (k === 'ramp') {
    return GRAD_ALL.filter(en => rampPass(en, {
      cat: FACET.grCat, type: FACET.grType, cvd: FACET.grCvd, q: q
    })).length;
  }
  if (k === 'fav') {
    const fc = favCounts(q);
    return FACET.favKind === 'pal' ? fc.pal
      : FACET.favKind === 'color' ? fc.col
      : FACET.favKind === 'ramp' ? fc.ramp
      : fc.pal + fc.col + fc.ramp;
  }
  return 0;
}

/* 分区条件复位（06-palettes 的 resetFacet/clearAllFilters 运行期调用，故带守卫） */
function resetSectionFacet(k) {
  const map = { colHue: '#colHue', colLight: '#colLight', colChroma: '#colChroma', grCat: '#grCat', grType: '#grType', colSrc: '#colSrc', favKind: '#fvKind' };
  /* 分支里已经重渲过的那台引擎不必再刷一次计数——render() 自己已经调过 updateCounts。
     只有**没被重渲**的那台（例如在单色页上复位色阶轴）才需要单独刷，
     用 didRender 记号说清这件事。 */
  let didRender = false;
  /* 排序不是「不限」而是「推荐顺序」——复位值与其它维度不同（'pop' 而非 'all'）。 */
  if (k === 'colSort') {
    FACET.colSort = 'pop';
    syncFacetButtons();
    if (COLOR) { COLOR.render(curState.q); didRender = true; }
    if (!didRender) refreshFacetCounts();
    return;
  }
  /* 色阶排序：同一口径 */
  if (k === 'grSort') {
    FACET.grSort = 'pop';
    syncFacetButtons();
    if (GRAD) { GRAD.render(curState.q); didRender = true; }
    if (!didRender) refreshFacetCounts();
    return;
  }
  /* 色阶「色盲安全 ✓」是开关不是一档：复位 = 关掉（与单色的「白底可读」同一口径） */
  if (k === 'grCvd') {
    FACET.grCvd = false;
    syncFacetButtons();
    if (GRAD) { GRAD.render(curState.q); didRender = true; }
    if (!didRender) refreshFacetCounts();
    return;
  }
  /* 「白底可读」是开关不是一档：复位 = 关掉 */
  if (k === 'colReadable') {
    FACET.colReadable = false;
    syncFacetButtons();
    if (COLOR) { COLOR.render(curState.q); didRender = true; }
    if (!didRender) refreshFacetCounts();
    return;
  }
  if (!(k in map)) return;
  FACET[k] = 'all';
  syncFacetButtons();
  if (k === 'favKind') { if (rendered.fav) renderFavs(); }
  else if ((k === 'colHue' || k === 'colLight' || k === 'colChroma' || k === 'colSrc') && COLOR) { COLOR.render(curState.q); didRender = true; }
  else if (k === 'grCat' && GRAD) { GRAD.render(curState.q); didRender = true; }
  else if (k === 'grType' && GRAD) { GRAD.render(curState.q); didRender = true; }
  if (!didRender) refreshFacetCounts();
}

// 脚本尾部执行：DOM 已就绪（classic script 在 </body> 前），FACET/数据均可用
buildFacets();
// 面板按钮上的文字按 JS 的 label 表落定（HTML 里那份只是首帧占位）
syncFacetLabels();

