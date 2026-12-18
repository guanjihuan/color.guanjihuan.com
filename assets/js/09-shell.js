/* 壳层：内容类型（页面级标签栏 #typeTabs）与 URL hash 状态
   （刷新/分享可恢复）、最近复制条、主题切换、打印、全局键盘（Esc/'/'/←→）、
   分栏拖拽（applySplit/initSplit）、init 入口。
   必须最后加载——init 会调用前面模块 */
/* ================= 内容类型（按粒度分：多色组合 / 色阶 / 单色） =================
   「中国传统色」「CSS 命名色」「xkcd 命名色」都是单色，合并成一个「单色」类型（来源作分面）；
   「渐变色」是色阶（一条连续渐变），单列；「色板」是多色组合。
   「只看收藏」跨粒度，单独一个开关（curState.favOnly），不属于类型轴。 */
/* contentType / rendered / GRAD 是 06/07/09 共用的视图状态，统一定义在 02-store */
const CONTENT_TYPES = ['pal', 'ramp', 'color'];
/* 类型的显示名 / 计量单位在 02-store.js（TYPE_LABEL / TYPE_UNIT / COUNT_UNIT）——
   06/07 在**加载时**就要用到（buildFacets 那段是顶层 IIFE），
   放在 09-shell.js 里会「countUnit is not defined」。 */
/* 用户是否要求减少动效。CSS 侧已在 prefers-reduced-motion 下关掉过渡与
   html{scroll-behavior}，但 JS 里显式写的 scrollIntoView({behavior:'smooth'})
   会**盖过**那条 CSS 规则——两处必须同一个判据，滚动才会一起停下来。 */
const reducedMotion = () => !!(window.matchMedia &&
  window.matchMedia('(prefers-reduced-motion: reduce)').matches);
/* 全局搜索词喂给当前类型的引擎；在这里统一防抖，各引擎自己只管 render(q) */
let searchTimer;
/* GRAD 句柄统一定义在 02-store（let GRAD）：06/07 的计数刷新也要读它。
   这里只负责在首次渲染色阶时赋值，不能再 var 声明一次——
   经典脚本共享全局词法环境，let 与 var 同名会直接 SyntaxError，整页脚本停摆。 */

/* 引擎按需创建：切到该类型时建一次，之后复用。
   引擎只建不画——内容统一由 renderCurrentType() 触发，避免建完再画一遍。
   rendered[k] 在**构造成功后**才置位：构造抛错时（renderGrad 里 $('#grWrap') 为空之类），
   rendered.ramp 已是 true、GRAD 却还是 null——每次重渲都走空分支，结果区永远静默空白。
   构造失败就保持「未建成」以便下次重试，并**就地降级**（报 0 条 + 出空态），不往上抛。 */
function ensureRendered(k) {
  if (rendered[k]) return;
  /* 构造失败时**不再往上抛**：就地降级为如实汇报 0 条 + 画出空态，并留一条日志。
     「本次错误向上抛给调用方兜住」只在 init() 那条路成立（那里有 try/catch，
     会弹一句 toast）；**切标签页**（setContent）那条路没有兜底，异常一路冒到
     点击处理器，结果区**一片空白**：没有空态、#curCnt 还留着上一页的条数
     （在色阶页显示「272 组」），用户只会以为功能坏了。
     rendered 不置位 → 下次重渲会再试一次（可能只是慢了一拍，元素后来到位了）。 */
  try {
    if (k === 'ramp') { GRAD = renderGrad(); rendered[k] = true; }
    if (k === 'color') { COLOR = makeCollection(CFG_COLOR); rendered[k] = true; }
  } catch (err) {
    console.error('[render] ' + k + ' 引擎构造失败：', err);
    if (typeof renderResultCnt === 'function') {
      renderResultCnt(0, countUnit(k));
    }
    if (typeof reportEmptyState === 'function') reportEmptyState(k, 0);
  }
}

/* 重渲当前类型的结果区：搜索词 / 筛选条件变化后的唯一出口。
   空态与已选条件条由这里统一刷新——各引擎只管画自己的内容。
   opts.keepPreview：搜索时为 true —— 搜索不该把用户正在看的预览换掉
   （见 06-palettes.js 的 renderPals）。 */
function renderCurrentType(opts) {
  /* 类型轴的三个徽标（多色组合 / 色阶 / 单色各要数一遍全库）由 syncFilterButtons
     末尾统一调一次 renderTypeCounts()。
     ⚠ 下面三条分支**都**会走到 syncFilterButtons，这条依赖不能断：
       收藏视图 → 09:55；色板 → renderPals 内部（06:1103）；
       色阶 / 单色 → 09:65。 */
  if (curState.favOnly) {
    // 收藏视图跨粒度：色板收藏 + 单色收藏平铺（收藏类型条件 #fvKind 决定看哪边）；
    // rendered.fav 标记「收藏视图已渲染过」，renderAfterFacet 等处靠它决定要不要重画——
    // 这个标记必须在这里就置位，否则从 #fav=1 进来的用户再点「收藏类型 → 单色」时列表不重画。
    rendered.fav = true;
    renderFavs();          // 收藏视图自带空态汇报（reportEmptyState('fav', n)）
    renderActiveFilters();
    if (typeof syncFilterButtons === 'function') syncFilterButtons();
    if (typeof refreshNavCounts === 'function') refreshNavCounts();
    return;
  }
  if (contentType === 'pal') { renderPals(opts); return; }   // renderPals 自带空态/条件条/计数
  // 色阶 / 单色：引擎渲染时各自汇报命中数（reportEmptyState），空态只此一处出口
  // 引擎**没有**时两条分支各自兜底——什么都不做的话既不画空态也不更新计数，
  // #curCnt 留着上一页的条数（在色阶页显示「272 组」），结果区一片空白。
  if (contentType === 'ramp') {
    if (GRAD) GRAD.render(curState.q);
    else {
      if (typeof renderResultCnt === 'function') renderResultCnt(0, countUnit('ramp'));
      if (typeof reportEmptyState === 'function') reportEmptyState('ramp', 0);
    }
  } else if (contentType === 'color') {
    if (COLOR) COLOR.render(curState.q);
    else {
      if (typeof renderResultCnt === 'function') renderResultCnt(0, countUnit('color'));
      if (typeof reportEmptyState === 'function') reportEmptyState('color', 0);
    }
  }
  renderActiveFilters();
  // 筛选按钮上的条件数徽标按当前类型重算（每个类型的条件各自独立）
  if (typeof syncFilterButtons === 'function') syncFilterButtons();
  if (typeof refreshNavCounts === 'function') refreshNavCounts();
}

/* ===== URL hash 状态：#tab=…&pal=…|c=…|cm=…&q=…（刷新/分享可恢复） =====
   预览的三种形态互斥：palette 写 pal=色板名，ramp 写 c=HEX，cmap 写 cm=colormap 名
   tab= 语义 =「当前内容类型」；无 tab= 参数 = 色板（默认类型）。
   旧分享链接 #tab=grad&cm=viridis 原样可用；旧的 tab=all 落到默认类型。 */
/* 状态改动之间的合并窗口：这一段时间内的连续改动算「同一轮操作」，
   只在最后留一条历史条目。800ms 是个经验值——足够覆盖「连点几个分面」
   与「打完一串字」，又短到用户能明确感觉到「这是一次新的操作」。 */
const HISTORY_COALESCE_MS = 800;
let lastHashWrite = 0;
/* 初始化期间**不留历史条目**。
   启动时结果区会「自动选首卡」（setPreview → writeHash），hash 由空变成「#pal=…」——
   那是一次**状态同步**，不是用户换了一屏；此刻若 push，页面上就多出一条
   与当前 URL 相同的历史条目，用户按一次「后退」什么也没退掉。
   （实测：直接打开站点，history.length 3 而非 2；后退一下停在原地。）
   初始化结束（下面 init() 的末尾）才允许 push。 */
let historyPushAllowed = false;
function writeHash(opts) {
  const params = new URLSearchParams();
  if (contentType !== 'pal') params.set('tab', contentType);
  if (curState.favOnly) params.set('fav', '1');
  const pv = currentPreview();
  /* 会话临时色板（图片取色）不写进 URL：它的名字形如「图片取色 12:34:56」，
     刷新后 PAMAP 里查不到（会话色板不落盘），链接必然解析不出来——
     而 hash 会被 restorePreviewFromHash 静默改写成默认色板，
     于是「复制出去的链接」和「打开后的样子」对不上，且用户永远看不到这个错配。
     这里直接不写 pal= 参数（保留其它参数），链接至少是可复现的。 */
  const isSessionPal = pv.kind === 'palette' && pv.name &&
    typeof SESSION_PALS !== 'undefined' && SESSION_PALS.some(s => s.name === pv.name);
  if (pv.kind === 'palette' && pv.name && !isSessionPal) params.set('pal', pv.name);
  else if (pv.kind === 'ramp' && pv.hex) params.set('c', pv.hex.replace(/^#/, ''));
  else if (pv.kind === 'cmap' && pv.name) params.set('cm', pv.name);
  const inp = $('#curSearch');
  /* 搜索词限长：用户可能粘进一整段日志，URL 编码后翻几倍，
     既是条没意义的分享链接，也会把 URL 撑到浏览器的上限
     （history.replaceState 在 URL 超限时直接抛 SecurityError，
     而这个调用没有 try/catch —— 异常会从 writeHash 冒到 setContent / setPreview，
     把一次筛选变成整页报错）。 */
  if (inp && inp.value.trim()) params.set('q', inp.value.trim().slice(0, 100));
  // 色板筛选状态进 URL：刷新 / 分享能还原同一屏
  /* 分类轴（用途）写 cat=；旧链接的 src= / scn= 只在「自定义（旧链接）」
     状态下才会出现（那条路是精确还原的老语义，不能被 cat 覆盖）。 */
  if (curState.cat && curState.cat !== 'all' && curState.cat !== 'custom') {
    params.set('cat', curState.cat);
  } else {
    if (curState.source !== 'all') params.set('src', curState.source);
    if (curState.scene !== 'all') params.set('scn', curState.scene);
  }
  if (curState.count !== 'all') params.set('cnt', curState.count);
  /* 不写 sty=：风格轴并进了「用途」分类轴。
     链接里的 sty= 由 applyHashFilters 折算成 cat= 还原。 */
  if (curState.tone !== 'all') params.set('ton', curState.tone);
  if (curState.cvdSafe) params.set('cvd', '1');
  if (curState.sort !== 'pop') params.set('sort', curState.sort);
  // 视觉模拟：非「正常」才写。分享链接要能还原「对方看到的那张图」
  if (state.vision && state.vision !== 'normal') params.set('vis', state.vision);
  // 分区专属分面：th=传统色色系 / gc=渐变类别 / gt=渐变类型 / ns=颜色名来源 /
  // nh=颜色名色系 / fk=收藏类型；类型专属分面：cs=单色来源 / ch=单色色系 /
  // gc=色阶类别 / gt=色阶类型 / fk=收藏类型（都是非默认值才写）
  if (FACET.colSrc !== 'all') params.set('cs', FACET.colSrc);
  if (FACET.colHue !== 'all') params.set('ch', FACET.colHue);
  /* 单色的明度档与排序方式也进 hash——刷新 / 分享能还原同一屏 */
  if (FACET.colLight !== 'all') params.set('clight', FACET.colLight);
  /* 鲜艳度档与「白底可读」开关同样进 hash */
  if (FACET.colChroma && FACET.colChroma !== 'all') params.set('cchroma', FACET.colChroma);
  if (FACET.colReadable) params.set('cread', '1');
  if (FACET.colSort && FACET.colSort !== 'pop') params.set('csort', FACET.colSort);
  if (FACET.grCat !== 'all') params.set('gc', FACET.grCat);
  if (FACET.grType !== 'all') params.set('gt', FACET.grType);
  /* 色阶的排序方式也进 hash——刷新 / 分享能还原同一屏（与 csort 同一口径） */
  if (FACET.grSort && FACET.grSort !== 'pop') params.set('gsort', FACET.grSort);
  /* 色阶的「色盲安全 ✓」开关同样进 hash（与 cread 同一口径，只认 '1'） */
  if (FACET.grCvd) params.set('grcvd', '1');
  if (FACET.favKind !== 'all') params.set('fk', FACET.favKind);
  const h = '#' + params.toString();
  /* replaceState 在 URL 超过浏览器上限时**抛 SecurityError**（不抛别的）。
     这里兜住：写不进地址栏只是一次「状态没进 URL」，不该把调用方
     （setContent / setPreview / 筛选处理器）一起带崩——整页报错太不值。 */
  /* ⚠ 比较的对象是 `location.hash || '#'`：按 URL 规范，片段为空时 location.hash
     返回的是**空串**（不是 '#'）。拿 '#'（无参数时的 h）去比空串，两者永远不等 →
     每调一次 writeHash 就真的写一次历史：历史里攒下多条**片段完全相同**的条目，
     按后退时新旧片段一致、浏览器**不触发 hashchange**（只触发 popstate，而站内
     没监听它）→ 后退键像是坏了，页面也不还原。 */
  if (h !== (location.hash || '#')) {
    /* 历史条目——浏览器前进/后退要能还原站内状态。
       用户**显式改动状态**时留一条历史，后退回到上一屏；全程 replaceState 的话
       站内**从不产生**历史条目，后退一下直接离开站点，hashchange 那套还原逻辑
       站内自己走不到。
       ⚠ 连续改动要合并：同一轮操作（间隔在 HISTORY_COALESCE_MS 内）只保留最后一条，
       安静下来之后的第一次再改动才新开一条。 */
    const now = Date.now();
    const doPush = !!(opts && opts.push) && historyPushAllowed
      && (now - lastHashWrite > HISTORY_COALESCE_MS);
    try {
      if (doPush) history.pushState(null, '', h);
      else history.replaceState(null, '', h);
    }
    catch (e) { /* 地址栏写不进去就算了：页面状态本身是对的 */ }
    lastHashWrite = now;
  }
}
/* 类型 id 是 pal / ramp / color；链接里的旧写法按语义映射——
   「精选配色」= 多色组合，「渐变色」= 色阶，
   「中国传统色 / 颜色名」= 单色（前者额外带上来源=传统色），「收藏」= 只看收藏。
   无原型对象 + hasOwnProperty 双重把关：hash 是不可信输入，
   裸属性访问 `LEGACY_TAB['constructor']` / `['__proto__']` 会命中继承来的原生
   函数（truthy），读出来的不是字符串而是函数/对象（见下面 DATA.cmaps 的取值）。 */
const LEGACY_TAB = Object.assign(Object.create(null), { curated: 'pal', grad: 'ramp', trad: 'color', named: 'color', fav: 'pal' });
function readHash() {
  const p = new URLSearchParams(location.hash.slice(1));
  const raw = p.get('tab');
  const tab = CONTENT_TYPES.includes(raw) ? raw
    : (Object.prototype.hasOwnProperty.call(LEGACY_TAB, raw) ? LEGACY_TAB[raw] : 'pal');
  return {
    tab: tab,
    /* 色板名与色阶名都**限长**。hash 是不可信输入：#pal= 与 #cm= 的值不封顶，
       一个 1 MB 的链接会被原样带进预览对象名、代码生成器的注释（每渲一次就带一遍）。
       导入收藏那条路上名字是限长的（80 字），这里也用同一个上限，两条入口同一把尺。 */
    pal: (p.get('pal') || '').slice(0, 80) || null,
    /* 色值也限长（写回端产出的是 6 位十六进制、不带 '#'，留一位容 '#'）：
       hash 是不可信输入，一个 1 MB 的 #c= 会整段被带进预览对象、每次重渲复制一遍。
       上限按写回端的实际形态取——7 位，够写 '#RRGGBB'，多出来的直接截掉。 */
    c: (p.get('c') || '').slice(0, 7) || null,
    cm: (p.get('cm') || '').slice(0, 80) || null,
    /* 搜索词也限长，与写回时同一把尺（writeHash 里 slice(0, 100)）。
       两端必须一致：用户输入 124 字 → 地址栏只留 100 字 →
       刷新或分享出去后还原的是**另一个**查询，「刷新/分享能还原同一屏」失守。 */
    q: (p.get('q') || '').slice(0, 100),
    src: p.get('src') || 'all',
    scn: p.get('scn') || 'all',
    // cat = 合并后的「用途」分类轴（来源与场景并成一根轴）
    cat: p.get('cat') || 'all',
    cnt: p.get('cnt') || 'all',
    /* sty= 是风格轴并进分类轴之前的参数，读它是为了折算成 cat=（已分享的链接不失效） */
    sty: p.get('sty') || 'all',
    ton: p.get('ton') || 'all',
    cvd: p.get('cvd') === '1',
    /* 排序的默认键统一成 'pop'（三页同一套：pop / csort=pop / gsort=pop）。
       旧链接写的是 sort=default——按同一语义折算，不让老链接静默失效。 */
    sort: (p.get('sort') === 'default' ? 'pop' : p.get('sort')) || 'pop',
    // 视觉模拟。**没带参数时返回 null**，不在这里兜底成 'normal'——hashchange 路径靠
    // 「h.vis 是否存在」判断「链接有没有表达模拟状态」，兜底成 'normal' 会让
    // 「没有 vis= 的任何 hash 变化」把用户开着的模拟静默重置掉（init 路径回落存储值）。
    vis: p.get('vis'),
    // 类型专属分面（cs/ch = 单色的来源与色系；旧 th/nh/ns 按语义兼容）
    cs: p.get('cs') || (p.get('ns') || 'all'),
    ch: p.get('ch') || (p.get('th') || p.get('nh') || 'all'),
    // 单色的明度档与排序方式
    clight: p.get('clight') || 'all',
    csort: p.get('csort') || 'pop',
    // 单色的鲜艳度档与「白底可读」开关
    cchroma: p.get('cchroma') || 'all',
    cread: p.get('cread') === '1',
    gc: p.get('gc') || 'all',
    gt: p.get('gt') || 'all',
    // 色阶的排序方式（默认值 'pop' = 推荐顺序）与「色盲安全」开关
    gsort: p.get('gsort') || 'pop',
    grcvd: p.get('grcvd') === '1',
    fk: p.get('fk') || 'all',
    // 只看收藏（跨类型开关）
    fav: p.get('fav') === '1' || raw === 'fav',
    // 旧 tab=trad 额外带上「来源=中国传统色」
    legacySrc: raw === 'trad' ? 'trad' : null,
  };
}
/* 把 hash 里的筛选状态灌进 curState + FACET（初始化与 hashchange 共用） */
function applyHashFilters(h) {
  const before = JSON.stringify(curState);
  const facBefore = JSON.stringify(FACET);
  curState.source = h.src || 'all';
  curState.scene = h.scn || 'all';
  /* cat= 是分类轴（用途），src= / scn= 是旧链接那条精确还原的路。
     两者互斥：给了 cat 就以它为准（旧参数清掉），只给旧参数就落进
     「自定义（旧链接）」状态——界面如实显示那条状态，不假装它是某个分类。
     非法值回落 'all'：hash 是不可信输入，面板与结果区必须始终一致。 */
  const rawCat = h.cat || 'all';
  /* 折算项（'legacy-academic' / 'legacy-modern'）不在 SCOPE_CATS 里，
     但**要认**：分享出去的链接会被写成 cat=legacy-academic / cat=legacy-modern，
     不认它等于「复制链接 → 粘到新标签页 → 筛选没了」。
     ⚠ 这里认的是**整个 LEGACY_CAT_KEYS 名单**，不是写死一个键——
     写死 'legacy-academic' 会漏掉 'legacy-modern'：实测站内写出去的
     cat=legacy-modern 链接全新打开时筛选全丢（272 张）。新增折算项忘了同步就又是一次。 */
  const isLegacyCat = (typeof LEGACY_CAT_KEYS !== 'undefined')
    && LEGACY_CAT_KEYS.indexOf(rawCat) >= 0;
  curState.cat = (SCOPE_CATS.some(c => c.key === rawCat) || isLegacyCat) ? rawCat : 'all';
  curState.count = h.cnt || 'all';
  curState.tone = h.ton || 'all';
  curState.cvdSafe = !!h.cvd;
  curState.sort = h.sort || 'pop';
  // 色板侧的条件也要校验（FACET 侧下面已经校验过）：hash 是不可信输入，
  // 非法值照单全收会让「来源」下拉找不到对应 option 而显示空白，
  // 面板与结果区就此对不上。校验后非法值回落 'all'，两边始终一致。
  /* 来源 / 场景是粗粒度分组（SOURCE_GROUPS / SCENE_GROUPS），
     旧链接里存的是细项名——coarseSourceKey() / coarseSceneKey() 把它映射到
     所属粗组，旧链接照样还原到同一批色板（细项已并进粗组，语义不丢），
     认不出来的值才回落 'all'。 */
  curState.source = coarseSourceKey(curState.source);
  curState.scene = coarseSceneKey(curState.scene);
  /* 分类轴与旧参数互斥：给了 cat 就清掉旧参数（否则两套条件叠加，多半是空结果）；
     只给了旧参数（老链接）就标成「自定义（旧链接）」——下拉如实显示那条状态。 */
  if (curState.cat !== 'all') {
    curState.source = 'all';
    curState.scene = 'all';
  } else if (curState.source !== 'all' || curState.scene !== 'all') {
    curState.cat = 'custom';
  }
  /* 链接里的 sty= 折算成等价的用途分类
     （LEGACY_STY_TO_CAT，见 06-palettes.js）。cat= 优先于 sty=：
     两者给同一个值时以 cat= 为准。 */
  if (curState.cat === 'all' && h.sty && h.sty !== 'all') {
    /* hash 是不可信输入：h.sty 可能是 'constructor' / '__proto__' / 'toString' ——
       这些名字在 Object.prototype 上，LEGACY_STY_TO_CAT[h.sty] 若直接查表会拿到
       继承来的原生函数（truthy）→ curState.cat 变成一个函数对象：用途下拉没有
       对应选项（selectedIndex=-1）、结果区空掉，函数源码还会被印进空态文字与地址栏
       （实测 #sty=constructor → 页面出现「当前 function Object() { [native code] }」）。
       这里显式按「自有属性」查，与本文件其它不可信 hash 查表同一口径。 */
    const mapped = Object.prototype.hasOwnProperty.call(LEGACY_STY_TO_CAT, h.sty)
      ? LEGACY_STY_TO_CAT[h.sty] : null;
    if (mapped) {
      curState.cat = mapped;
      curState.source = 'all';
      curState.scene = 'all';
    }
  }
  if (!COUNT_BUCKETS.some(b => b.v === curState.count)) curState.count = 'all';
  if (!Object.prototype.hasOwnProperty.call(TONE_ZH, curState.tone)) curState.tone = 'all';
  /* 非法值回落 'pop'（推荐顺序）——hash 是不可信输入，面板与结果区必须始终一致。
     旧链接的 sort=default 在 readHash 里已折算成 pop，这里再兜一层。 */
  if (curState.sort === 'default') curState.sort = 'pop';
  if (!Object.prototype.hasOwnProperty.call(SORT_LABEL, curState.sort)) curState.sort = 'pop';
  // 类型专属条件，非法值回退 all（数据更新过 / 手改 URL 不至于全空）
  const hz = Object.keys(HUE_ZH);
  FACET.colHue = hz.includes(h.ch) ? h.ch : 'all';
  FACET.colSrc = (h.cs === 'trad' || h.cs === 'css' || h.cs === 'xkcd') ? h.cs : 'all';
  /* 明度档与排序方式同样按白名单校验——hash 是不可信输入 */
  FACET.colLight = (h.clight === 'light' || h.clight === 'mid' || h.clight === 'deep') ? h.clight : 'all';
  /* 鲜艳度档按白名单校验；「白底可读」只认 '1' */
  FACET.colChroma = (h.cchroma === 'soft' || h.cchroma === 'mid' || h.cchroma === 'vivid') ? h.cchroma : 'all';
  FACET.colReadable = !!h.cread;
  FACET.colSort = (typeof COLOR_SORT_LABEL !== 'undefined' &&
    Object.prototype.hasOwnProperty.call(COLOR_SORT_LABEL, h.csort)) ? h.csort : 'pop';
  if (h.legacySrc) FACET.colSrc = 'trad';
  /* gc 是不可信输入：必须按白名单判存在，不能用 DATA.cmaps[h.gc]——
     裸属性访问会让 '__proto__' / 'constructor' 命中 Object.prototype（truthy），
     于是「一个不存在的类别」被当成合法筛选：结果区 0 条，而面板上没有任何
     按钮处于选中态（状态与界面不一致）。同 PAMAP / seen 的处理。
     gc 存的是**桶**（6 个来源）；老链接存的是出处分组（11 个来源），
     经 grBucket() 折到桶——不折的话老链接静默失效（面板无选中项、结果区空着）。 */
  FACET.grCat = grCatFromHash(h.gc);
  FACET.grType = TYPE_ORDER.includes(h.gt) ? h.gt : 'all';
  /* 色阶排序按白名单校验——hash 是不可信输入，
     非法值回落 'pop'（面板下拉与结果区始终一致，不会出现空选项）。 */
  FACET.grSort = (typeof RAMP_SORT_LABEL !== 'undefined' &&
    Object.prototype.hasOwnProperty.call(RAMP_SORT_LABEL, h.gsort)) ? h.gsort : 'pop';
  /* 色阶「色盲安全」开关只认 '1'（与 cread 同一口径） */
  FACET.grCvd = !!h.grcvd;
  FACET.favKind = (h.fk === 'pal' || h.fk === 'color' || h.fk === 'ramp') ? h.fk : 'all';
  curState.favOnly = !!h.fav;
  // 「变了没有」要拿改前 / 改后比——按「有任一条件非默认值」判定的话，
  // 「从 #tab=trad&cs=trad 跳到 #tab=color」时条件确实变了，但 changed 仍算 false
  // （改后的值是默认值 'all'），结果区不重绘——面板写着「全部」、列表还是 526 条。
  const changed = JSON.stringify(curState) !== before || JSON.stringify(FACET) !== facBefore;
  if (typeof syncFacetButtons === 'function') syncFacetButtons();
  // fav=1（含旧 tab=fav）恢复/退出收藏视图时，结果区容器显隐与面板作用域必须跟着走——
  // hashchange 路径没有 setContent 的 favOnly 选项兜底（漏了会停在旧类型的容器上）
  applyTypeVisibility();
  if (typeof syncPopoverScopes === 'function') syncPopoverScopes();
  return changed;
}
/* 按 hash 恢复预览形态（只改状态，不重绘 —— 由调用方决定何时 updateCase）。
   pal= 色板 > cm= 色阶 > c= 单色阶，三者互斥 */
function restorePreviewFromHash(h) {
  if (h.pal) {
    // 折算到现名（改名兼容，见 PAL_RENAME）：改名之前分享出去的链接带的是老名，
    // 不折算就查不到色板，链接会静默落回默认预览。
    const pal = canonPal(h.pal);
    const src = DATA.curated.find(p => p.name === pal);
    // pal 来自 URL，是不可信输入：只认 PAMAP 自己的键，且必须是颜色数组。
    // 否则 #pal=__proto__ 会拿到 Object.prototype（truthy），
    // 当成「一组颜色」传下去，colors.map 抛错把整页打空。
    const own = Object.prototype.hasOwnProperty.call(PAMAP, pal);
    const raw = (own ? PAMAP[pal] : null) || (src && src.colors) || null;
    /* 归一成纯 HEX：DATA.curated 的 colors 可能是 [label, hex] 形式，
       直接塞进 state.preview 会让下游按字符串处理的代码（整组复制、色点绘制）
       在 c.toUpperCase() 上抛错。setPreview 是预览的唯一入口，这里绕过了它，
       所以同样的归一必须在这里也做一遍（见 01-color-science 的 normHexes）。 */
    const colors = normHexes(raw);
    if (!colors.length) return false;   // 色板名不存在（数据更新过？）→ 保持默认预览
    state.preview = { kind: 'palette', name: pal, colors };
    state.selName = pal;
    return true;
  }
  if (h.cm) {
    /* 查 GRAD_ALL 而不是只翻 DATA.cmaps：设计系统色阶（Bootstrap 5 · blue 等）
       点名称也进 cmap 预览并写 cm=，但它只存在于 GRAD_ALL——只查 cmaps 的话
       这类链接刷新后预览静默回落默认色板，其余参数都在，呈「链接部分失效」。
       旧名折算到现名（见 RAMP_RENAME）：改过名的色阶，老链接照样能打开。 */
    const cmName = canonRamp(h.cm);
    const en = GRAD_ALL.find(g => g.name === cmName);
    if (en) {
      state.preview = { kind: 'cmap', name: cmName, colors: en.colors.slice() };
      state.selName = null;
      return true;
    }
  }
  if (h.c) {
    const hex = (h.c.charAt(0) === '#' ? h.c : '#' + h.c).toUpperCase();
    if (/^#[0-9A-F]{6}$/.test(hex)) {
      state.preview = { kind: 'ramp', name: nameLookup(hex) || hex, colors: rampFromHex(hex, 5), hex };
      state.selName = null;
      return true;
    }
  }
  return false;
}

/* 内容类型切换：id = pal / ramp / color（按粒度：多色组合 / 色阶 / 单色）。
   类型轴是筛选面板上方的页面级标签栏 #typeTabs——选哪个 tab，结果区就只渲染哪类，
   其余类型的容器整段隐藏。
   「只看收藏」是跨粒度的独立开关（curState.favOnly），打开时结果区显示全部收藏，
   类型标签让位（收藏跨粒度，粒度对它没有意义）。
   activateTab 保留为别名：场景方案/图片取色等调用点与测试无需改动。 */
function setContent(id, opts) {
  if (!CONTENT_TYPES.includes(id)) id = 'pal';
  contentType = id;
  /* 收藏视图是跨粒度的：切粒度时默认退出收藏视图（除非显式保留）。
     没显式传 favOnly 就一律退出——否则图片取色里的 activateTab('pal')
     停在收藏视图不动，用户点了「相近色板」，列表还是收藏，刚选中的配色看不见。 */
  curState.favOnly = (opts && 'favOnly' in opts) ? !!opts.favOnly : false;
  $$('#typeBtns .fbtn').forEach(b => {
    const on = b.dataset.v === id;
    b.classList.toggle('on', on);
  });
  syncRovingTabindex();   // 类型轴是单选组：切类型后 roving 位置要跟着选中态走
  applyTypeVisibility();
  if (typeof syncPopoverScopes === 'function') syncPopoverScopes();   // 面板只显示该类型的条件
  ensureRendered(id);
  renderCurrentType();
  if (opts && opts.q !== undefined && opts.q !== null) {
    const inp = $('#curSearch');
    if (inp && inp.value !== opts.q) { inp.value = opts.q; inp.dispatchEvent(new Event('input')); }
  }
  if (!opts || !opts.keepScroll) {
    if (window.scrollY > 140) window.scrollTo({top: 0});
  }
  /* push 只给「用户显式切类型」这条路径（见 typeBtns 的点击处理器）——
     初始化与 hashchange 的还原都走 replaceState：
     初始化不该凭空多出一条历史（后退一下会退到「还没初始化」的地址），
     hashchange 里的写回只是把清洗过的 URL 归一化，不是新的一屏。 */
  writeHash({ push: !!(opts && opts.push) });
}
const activateTab = setContent;

/* 结果区容器显隐 + 结果条标题：
   收藏视图（跨粒度）用 #tab-fav，其余用当前粒度的容器；两者互斥。 */
function applyTypeVisibility() {
  ['pal', 'ramp', 'color'].forEach(k => {
    const el = $('#tab-' + k);
    if (el) el.hidden = curState.favOnly || (k !== contentType);
  });
  const favSec = $('#tab-fav');
  if (favSec) favSec.hidden = !curState.favOnly;
  const rt = $('#resTypeBtn');
  if (rt) rt.textContent = (curState.favOnly ? '收藏' : typeLabel(contentType)) + ' ▴';
}

/* 内容类型标签（在 #typeTabs 标签栏里）：点击 = 换一个粒度；收藏视图下先退出收藏视图 */
bindOn('#typeBtns', 'click', e => {
  const b = e.target.closest('.fbtn');
  if (!b) return;
  /* 收藏视图里点「当前类型」也要退出收藏视图：
     收藏是跨粒度的视图，contentType 仍是底下的粒度，
     「同类型就 return」会让这一下点击毫无反应，用户只能去关「只看收藏」。 */
  if (b.dataset.v === contentType && !curState.favOnly) return;
  /* push：切内容类型是「换了一屏」，后退应该能回到上一屏 */
  setContent(b.dataset.v, {favOnly: false, push: true });
});
/* 「只看收藏」开关：跨粒度的独立开关，打开后结果区显示全部收藏。
   开关与条件条上的「× 撤销」共用这一个函数——两条路径必须换同样的东西
   （结果区容器 / 面板作用域 / 结果条标题），否则会出现
   「计数说 272 组、屏幕上却是收藏列表」的不一致。 */
function setFavOnly(on) {
  curState.favOnly = !!on;
  if (curState.favOnly) rendered.fav = true;
  applyTypeVisibility();
  if (typeof syncPopoverScopes === 'function') syncPopoverScopes();
  if (typeof syncFilterButtons === 'function') syncFilterButtons();
  renderCurrentType();
  scheduleHash();
}
bindOn('#favOnlyBtn', 'click', () => setFavOnly(!curState.favOnly));
/* 结果条上的类型名：点它回到页面顶部的内容类型标签栏（标签与面板都常驻，这里只做定位 + 聚焦）。
   收藏视图下焦点给「只看收藏」开关——此时类型标签整排让位，聚焦它们没有意义 */
bindOn('#resTypeBtn', 'click', () => {
  const bar = $('#typeTabs');
  if (!bar) return;
  bar.scrollIntoView({behavior: reducedMotion() ? 'auto' : 'smooth', block: 'start'});
  const target = curState.favOnly ? $('#favOnlyBtn') : $('#typeBtns .fbtn.on');
  if (target) target.focus({preventScroll: true});
});
/* 「投稿配色规范 10 条」的入口与回程：这 10 条钉在整页底部，结果越长离它越远，
   页面上又没有别的地方链到它——不点这一下，那一节等于不存在。
   点入口滚到底部并把焦点交给规范区里的「回到结果」钮（键盘用户不能只滚视图、
   不换焦点）；回程再把焦点送回结果区，URL 一个字不动。 */
bindOn('#rulesLinkBtn', 'click', () => {
  const sec = $('#rulesSec');
  if (!sec) return;
  sec.scrollIntoView({behavior: reducedMotion() ? 'auto' : 'smooth', block: 'start'});
  const back = $('#rulesBackBtn');
  if (back) back.focus({preventScroll: true});
});
bindOn('#rulesBackBtn', 'click', () => {
  const res = $('#results');
  if (!res) return;
  res.scrollIntoView({behavior: reducedMotion() ? 'auto' : 'smooth', block: 'start'});
  res.focus({preventScroll: true});
});

/* 跳过链接（页首第一个可 Tab 元素）：**不能靠 href 的默认跳转**。
   整站状态都存在 hash 的参数里（#tab=ramp&pal=…&q=…），跳到 #results 会触发
   hashchange → readHash() 读不到参数就一律回落默认值 → 用户的搜索词 / 筛选 /
   当前内容类型被静默清空，地址栏还被 writeHash() 改写掉（回退键也救不回来）。
   实测：搜 viridis + 风格=学术 + 切到色阶页后点它，hash 变成 #pal=…，三样全丢。
   所以拦下默认行为、自己把焦点送进结果区，URL 一个字都不动。 */
/* 元素可能不在：**别让这一行把整个脚本带崩**——离线缓存里的 index.html
   可能还没有这枚链接（stale-while-revalidate 会先给旧的 HTML、再后台换新）。
   $('#skipLink') 取到 null 时直接跳过，后面 init() 那一大段照常跑。 */
const skipLink = $('#skipLink');
if (skipLink) skipLink.addEventListener('click', e => {
  e.preventDefault();
  const t = document.getElementById('results');
  if (!t) return;
  /* focus() 先于 scrollIntoView：focus 默认会把元素滚进视口，
     但滚动位置由 scrollIntoView 说了算，两件事顺序反了会出现
     「先跳到中间再被拉回顶部」的抖动。 */
  try { t.focus({preventScroll: true}); } catch (err) { t.focus(); }
  t.scrollIntoView({behavior: reducedMotion() ? 'auto' : 'smooth', block: 'start'});
});

/* 品牌区（页头图标 + 标题）=「返回首页」：浏览器对「去掉 hash 的同址链接」会走完整
   导航——白屏重载、图片取色的会话色板直接没了。所以照 #skipLink 的先例拦下默认行为，
   改成清空 hash，让下面 hashchange 的回落分支把搜索词 / 筛选 / 收藏视图 / 内容类型
   归默认，URL 由 writeHash() 重新归一化，不整页重载。
   中键 / Ctrl+点击不拦：那是「新开标签回首页」，浏览器默认行为正合适。
   元素可能不在——离线缓存里的旧 index.html 还没有这枚链接（同 #skipLink 的顾虑）。 */
const brandLink = $('.brand');
if (brandLink) brandLink.addEventListener('click', e => {
  if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey ||
      e.defaultPrevented) return;
  e.preventDefault();
  if (location.hash && location.hash !== '#') location.hash = '';
  /* 回首页 = 回到页顶：只换内容不清滚动的话，用户停在几屏深的位置，
     看着不像「回到了首页」（hashchange 路径是 keepScroll，这里显式滚上去）。 */
  window.scrollTo({top: 0, behavior: reducedMotion() ? 'auto' : 'smooth'});
});

/* 全局搜索：只作用于当前内容类型（结果区一次只显示一类，搜索也是）——
   搜不到的东西不该在别的类型里偷偷命中。
   中文输入法组字期间（isComposing）不重渲：拼音串（"moshandi"）不是用户想搜的内容，
   组字过程的每个 input 事件都会触发一次全库扫描 + 结果重绘，中文搜索时列表跟着闪。
   组字结束（compositionend）才按最终文本搜索。 */
function applySearch(q) {
  curState.q = q;
  /* keepPreview —— 搜索不抢预览。搜索是「找东西」的动作，用户多半正看着
     右栏某张卡的预览；搜索结果不含当前预览时若自动把预览换成第一张命中卡片
     （连 hash 一起改），清空搜索也回不去。 */
  renderCurrentType({ keepPreview: true });
  scheduleHash();
}
bindOn('#curSearch', 'input', e => {
  if (e.isComposing) return;          // 组字中：等 compositionend
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    applySearch(e.target.value.trim().toLowerCase());
  }, 250);
});
/* 结束组字：部分内核在 compositionend 后不再补一次 input，这里显式补一次，
   保证「组完字立刻能看到结果」，且不会与随后的 input 事件重复渲染（防抖会合并）。 */
bindOn('#curSearch', 'compositionend', e => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    applySearch(e.target.value.trim().toLowerCase());
  }, 250);
});

window.addEventListener('hashchange', () => {
  /* **纯片段的 hash 不是状态**：页内锚点（如 #results）跳过去时，
     readHash() 读不到任何参数 → 每项都回落默认值 → 用户的搜索词 / 筛选 /
     当前内容类型被静默清空，末尾的 writeHash() 还把地址栏改写掉。
     判据：writeHash() 写出来的 hash 一定是参数形式（含 '='），纯片段没有。
     所以没有 '=' 的 hash 一律当作片段跳转——不碰状态，只让浏览器滚过去。
     （跳过链接本身另有处理：它连 hash 都不改，见上面的 #skipLink。） */
  const rawHash = location.hash || '';
  if (rawHash && rawHash.indexOf('=') < 0) return;
  const h = readHash();
  /* 顺序很重要：先把 hash 里的状态全部灌进 curState / FACET / 搜索框，
     再切内容类型。setContent 末尾会 writeHash()——若那时状态还是旧的，
     刚收到的参数（src / sty / q …）会被旧状态覆盖回去，
     于是「分享出去的链接」少了参数，刷新后筛选条件就丢了。 */
  // ① 搜索词：直接灌状态并重渲（不走 input 事件，避免再触发防抖定时器）
  //    变更判定必须**在写 curState.q 之前**算：写完再比，两边已经相等，
  //    qChanged 恒为 false，于是「只改了 hash 里的 q」这条路径不会触发重渲。
  const inp = $('#curSearch');
  // trim 是必须的（hash 里的 " red " 不该显示成带空格的词），但**显示保留原大小写**、
  // 比较才小写——与 init 路径（写 h.q.trim() 原样进输入框）和用户手输时的显示
  // 同形；否则同一链接「刷新」显示 #1F77B4、「站内跳转」显示 #1f77b4，两副面孔。
  const qDisp = (h.q || '').trim();
  const qTarget = qDisp.toLowerCase();
  const qChanged = curState.q !== qTarget;
  if (inp && inp.value !== qDisp) inp.value = qDisp;
  if (qChanged) curState.q = qTarget;
  // ② 色板筛选状态（src / scn / cnt / sty / ton / cvd / sort）与类型专属分面
  const filtersChanged = applyHashFilters(h);
  // ③ 视觉模拟：hash **显式带了 vis=** 才切（没带就保持当前，不动用户刚选的状态）。
  //    h.vis 现在可能是 null（链接没写 vis=）——只有存在且与当前不同才套用。
  if (h.vis != null && h.vis !== state.vision) { applyVisionMode(h.vis); updateCase(); }
  // ③ 预览形态：先于 setContent，否则 setContent 内的 writeHash 会把
  //    刚收到的预览参数又覆写回旧值（例：外链 #tab=trad&c=… 被 clobber 成 cm=…）
  if (restorePreviewFromHash(h)) { syncSelection(); updateCase(); }
  // ④ 切内容类型（keepScroll；favOnly 已由 applyHashFilters 按 hash 恢复，
  //    这里要**显式传回去**——setContent 默认会退出收藏视图）
  if (h.tab !== contentType) {
    setContent(h.tab, {keepScroll: true, favOnly: curState.favOnly});
  } else if (filtersChanged || qChanged) {
    syncFilterButtons();
    renderCurrentType();
  }
  /* 把清洗后的状态写回地址栏：hash 里的非法值（sort=bogus / cnt=999 /
     gc=__proto__）已经被上面的校验挡掉、状态回落成默认值，
     但地址栏还留着那些垃圾参数——分享出去的链接带着无效参数，
     打开的人看到的是「被清洗过」的页面，链接本身却自相矛盾。
     写回用 replaceState（不触发 hashchange，不会自激）。
     旧链接的 #tab=grad 也会在这里被规范成 #tab=ramp。 */
  writeHash();
});


/* ===== 最近复制条 ===== */
bindOn('#recentList', 'click', e => {
  const b = e.target.closest('.rchip[data-val]');
  /* 最近复制条不是「颜色面」，是复制历史的快捷重放：左键 = 再复制一次这条记录
     （全站契约是「左键预览、复制只在右键」，这一条例外——
     它的语义本来就是「我复制过它，再来一次」，右键 / 长按 = 菜单（复制该记录 / 查近似色）。
     只认带 data-val 的 chip：导入预览里那些纯展示的 .rchip 段落不该被复制。 */
  if (b) copyText(b.dataset.val, '', 'color', b.dataset.hex || firstHexOf(b.dataset.val) || '');
});
bindOn('#recentClear', 'click', () => {
  RECENT = [];
  /* 写盘失败要说话（与 02-store.js 的写入路径同一套约定）：
     清空只清在内存里、刷新后又回来，用户会以为没清掉。 */
  if (!store.set('pal.recent', RECENT)) warnNoStorage();
  renderRecent();
  // 「清空」按钮随整条最近复制栏一起隐藏，焦点转给搜索框而不是掉回 body
  const search = $('#curSearch');
  if (search) search.focus();
});

/* ================= 主题切换（深色 / 浅色 / 跟随系统，存 localStorage） =================
   首帧之前的初始判定在 index.html <head> 内联脚本（防闪白，判据与本处一致）；
   这里只负责运行时：跟随系统变化 + 按钮三态循环 + theme-color meta 同步。 */
(function initTheme() {
  const KEY = 'pal.theme';
  /* 默认主题是浅色——新访客（没存过偏好）直接进亮色。
     存过的三态：'dark' / 'light' / 'auto'（跟随系统）。
     存成 '' 的按 auto 读，别让老用户的选择失效。 */
  const DEFAULT = 'light';
  const norm = (v) => (v === '' || v === 'auto') ? 'auto'
    : (v === 'light' || v === 'dark') ? v : DEFAULT;
  /* ⚠ 这里不用 store.get，直接读 localStorage：
     要分得开「存下的 ''（『跟随系统』）」与「没存过（= 默认浅色）」，
     而 <head> 里的防闪白内联脚本在本模块加载前就跑了（它拿不到 store），
     两处判据必须同口径，所以这里也走裸的 localStorage。 */
  const pref = () => {
    let v = null;
    try { v = JSON.parse(localStorage.getItem(KEY)); } catch (e) {}
    return norm(v);
  };
  const mq = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;
  const apply = () => {
    const t = pref();
    const dark = t === 'dark' || (t === 'auto' && mq && mq.matches);
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
    // 同步 color-scheme meta：它管的是 UA 原生控件 / 画布的默认配色，
    // CSS 里的 color-scheme 已经随主题块切换，这里保持 meta 与之一致。
    const cs = document.querySelector('meta[name="color-scheme"]');
    if (cs) cs.setAttribute('content', dark ? 'dark' : 'light');
    // 令牌缓存是按主题取的，换主题必须作废，否则读到的是上一套主题的颜色
    clearTokenCache();
    /* 移动端浏览器地址栏跟随主题色（取解析后的 sRGB，浏览器框认 hex 不认 oklch 串）。
       head 里只有**一条**不带 media 的 theme-color，浏览器取的就是它
       （浏览器取「第一条 media 匹配的」——不带 media 的恒匹配），
       所以脚本改的就是浏览器实际用的那一条，地址栏颜色跟着页面主题走。
       head 内联脚本改的也是同一条，两处口径一致。 */
    const tc = document.querySelector('meta[name="theme-color"]');
    if (tc) tc.setAttribute('content', tokenColor('--bg') || getComputedStyle(document.documentElement).getPropertyValue('--bg').trim());
  };
  apply();
  /* 系统主题变化（auto 模式下用户切了系统深浅色）也要重绘：
     示意图是 SVG，底色/网格/坐标轴是 JS 从 CSS 变量读出来拼进 innerHTML 的，
     不重绘就会留着上一套主题的颜色——页面其余部分已经变了，只有图没变。
     （手动切换按钮那条路径原本就有 updateCase()，这里是同一个道理） */
  if (mq && mq.addEventListener) mq.addEventListener('change', () => {
    /* 只有「跟随系统」才需要跟着系统变。偏好写死成 dark / light 时，
       系统换主题与本站无关——却照样触发一次整图重绘（白做功，还闪一下）。 */
    if (pref() !== 'auto') return;
    apply(); updateCase();
  });
  const btn = $('#themeBtn');
  /* 三态循环：浅色 → 深色 → 跟随系统 → 浅色。
     默认是浅色，所以第一跳给「深色」——想换主题的用户点一下就得到明确的深色，
     而不是「跟随系统」（在浅色系统上看起来跟没点一样）。
     循环按**偏好值**（pal.theme：'dark' / 'light' / 'auto'）走，
     不是按解析后的 dataset.theme——后者永远只有两值，判不出「当前是不是跟随系统」。 */
  const NEXT = { light: 'dark', dark: 'auto', auto: 'light' };
  const LABEL = { dark: '深色', light: '浅色', auto: '自动（跟随系统）' };
  const paintBtn = () => {
    if (!btn) return;
    const cur = pref();
    btn.setAttribute('aria-label', '切换颜色主题（当前：' + LABEL[cur] + '，点击切换到：' + LABEL[NEXT[cur]] + '）');
    btn.title = '切换颜色主题（当前：' + LABEL[cur] + ' → ' + LABEL[NEXT[cur]] + '）';
    btn.dataset.mode = cur;
  };
  if (btn) {
    btn.addEventListener('click', () => {
      const cur = pref();
      if (!store.set(KEY, NEXT[cur] || DEFAULT)) warnNoStorage();
      apply();
      paintBtn();
      // 主题变化影响 SVG 配图底色，重绘案例
      updateCase();
    });
    paintBtn();
  }
})();

/* ===== 打印 =====
   打印当前标签页。页面里没有 <details> 元素（结果区已扁平化），
   所以不需要「打印前展开、打印后还原」那一套。 */
(function () {
  const btn = $('#printBtn');
  if (btn) btn.addEventListener('click', () => window.print());
})();


/* ===== Esc：清空搜索 / 关闭浮层；'/' 聚焦搜索 ===== */
/* 浮层的关闭顺序按**层叠顺序**（最上面那层先关），不是固定顺序：
   旧写法按 zoom → sim → imp → pick 的硬编码顺序关，
   「取色浮层里再开近似色」时 Esc 会先去关**底层**的取色浮层，
   顶层原封不动留在屏幕上——用户按 Esc 看着什么都没发生。 */
const OVERLAY_CLOSERS = {
  '#zoomWrap': () => closeZoom(),
  '#pickWrap': () => closePick(),
  '#impWrap': () => closeImport(),
  '#simWrap': () => closeSimilar(),
  '#aboutWrap': () => closeAbout(),
};
function closeTopOverlay() {
  if (typeof topmostOverlay !== 'function') return false;
  const top = topmostOverlay();
  if (!top) return false;
  const id = '#' + top.id;
  const fn = OVERLAY_CLOSERS[id];
  if (fn) { fn(); return true; }
  return false;
}
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') {
    if (closeTopOverlay()) return;
    const a = document.activeElement;
    if (a && a.tagName === 'INPUT' && a.type === 'search') {
      if (a.value) { a.value = ''; a.dispatchEvent(new Event('input')); }
      a.blur();
    }
    return;
  }
  if (e.key !== '/') return;
  /* 别在「正在输入」的场景抢焦点：文本框 / 下拉框 / 可编辑区域里，
     `/` 是一个普通字符；浮层打开时更不能抢——浮层是 aria-modal，
     焦点被困在里面，把焦点甩到浮层背后的搜索框等于破了模态。 */
  const a = document.activeElement;
  if (a && (/INPUT|TEXTAREA|SELECT/.test(a.tagName) || a.isContentEditable)) return;
  if (typeof topmostOverlay === 'function' && topmostOverlay()) return;
  /* 复制菜单（#ctxMenu）不在 OVERLAY_SEL 里，上一条拦不住它——
     菜单开着时按 `/` 会把焦点甩到搜索框：菜单还在（没关），但里面
     一个可聚焦项都没有，↑↓ 导航随之失灵（items.indexOf(activeElement) = -1，
     ↓ 直接跳到第一项）。菜单开着就别抢焦点。 */
  if (typeof ctxOpen !== 'undefined' && ctxOpen) return;
  const inp = $('#curSearch');
  if (inp) { e.preventDefault(); inp.focus(); }
});

/* ================= 单选组的键盘行为（radio group） =================
   实现放在 01-color-science.js（syncRovingTabindex）与此处的事件委托。
   事件挂在 document 上：全站所有 .roving 单选组（筛选面板各条件组、
   预览面板的图表类型 / 视觉模拟、代码格式）共用同一套行为。 */
document.addEventListener('keydown', e => {
  const dir = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
  if (!dir) return;
  const grp = e.target.closest && e.target.closest('.roving');
  if (!grp) return;
  const btns = rovingButtons(grp);
  const i = btns.indexOf(e.target);
  if (i < 0) return;
  e.preventDefault();     // 同时挡住结果区的卡片导航（它见到 defaultPrevented 就让路）
  const next = btns[(i + dir + btns.length) % btns.length];
  next.focus();
  next.click();          // 方向键即选中（与 radio group 一致）
});

/* ===== 键盘导航：←/→（↑/↓）在结果区条目间移动并同步预览 ===== */
/* 三类条目共用一套网格导航：色板卡片（.pal）、单色 chip（.chip）、
   色阶色标条内的 .strip .s（上下键在相邻色标条间跳，左右键在条内移动）。
   chip / 色标可聚焦后必须给方向键——
   否则键盘用户只能 Tab 穿过 1623 枚 chip，Tab 经济性崩塌。 */
document.addEventListener('keydown', e => {
  const dir = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
  const vdir = { ArrowDown: 1, ArrowUp: -1 }[e.key];
  if (!dir && !vdir) return;
  if (e.defaultPrevented) return;                 // 单选组已经用掉了这次方向键
  /* 浮层开着时让路：近似色 / 全屏预览 / 图片取色三层里，方向键属于浮层自己，
     不该顺手把结果区的选中项挪到浮层背后（simOpen / zoomOpen / pickOpen
     三个浮层各有一份开关，见 08-overlays.js）。 */
  if (/INPUT|TEXTAREA/.test(document.activeElement.tagName) || simOpen || zoomOpen || pickOpen) return;
  // 分隔条自己用 ←/→ 调宽度：这里必须让路，否则焦点会被抢到第一张卡片上
  const ae = document.activeElement;
  if (ae && (ae.id === 'splitter' || ae.getAttribute('role') === 'separator')) return;
  /* 方向键只服务于「结果区条目」：焦点在别处（筛选面板 / 预览面板的分段控件 /
     代码格式钮）时必须让路，否则在控件里按 ←→ 会顺手把焦点抢到
     第一张卡片上并改掉预览——控件自己的方向键语义被外层劫持了。 */
  if (ae && ae !== document.body && !ae.closest('.pal') && !ae.closest('.chip') && !ae.closest('.cmb')) return;
  /* 收藏视图里三个类型容器全是 hidden、内容画在 #tab-fav：
     导航范围要跟着当前可见的容器走——否则收藏页里 Tab 能进网格、
     方向键却全部无效（renderFavs 建好了 roving 停靠点，按 ←→ 没反应）。 */
  const sec = $(curState.favOnly ? '#tab-fav' : '#tab-' + contentType);
  if (!sec || sec.hidden) return;
  let next = -1;
  if (ae && ae.closest('.cmb .strip')) {
    // 色标条内：←/→ 移动色标，↑/↓ 跳到相邻色标条的同位色标
    const strip = ae.closest('.strip');
    const segs = Array.from(strip.querySelectorAll('.s'));
    const i = segs.indexOf(ae);
    if (dir) {
      next = Math.max(0, Math.min(segs.length - 1, i + dir));
      if (next === i) return;
      segs[next].focus();
      rovingStop(segs[next], sec);   // Tab 停靠点跟着焦点走（网格整体只占一个停靠点）
      e.preventDefault();
      return;
    }
    const strips = Array.from(sec.querySelectorAll('.strip'));
    const si = strips.indexOf(strip);
    const target = strips[si + vdir];
    if (!target) return;
    const tSegs = target.querySelectorAll('.s');
    const el = tSegs[Math.min(i, tSegs.length - 1)];
    if (el) { el.focus(); rovingStop(el, sec); e.preventDefault(); }
    return;
  }
  if (ae && ae.closest('.chip')) {
    // 单色 chip：←/→ 一枚，↑/↓ 按 .chips 网格的实际列数换行
    const gridEl = ae.closest('.chips');
    const chips = Array.from(gridEl.querySelectorAll('.chip'));
    const i = chips.indexOf(ae);
    if (dir) next = i + dir;
    else {
      // 列数 = 第一行第一枚 chip 的 offsetLeft 与第二枚的差 + 1（content-visibility 下布局照常）
      let cols = 1;
      for (let k = 1; k < chips.length; k++) {
        if (chips[k].offsetLeft <= chips[0].offsetLeft) { cols = k; break; }
        cols = k + 1;
        if (k > 64) break;   // 保险丝：极端布局下不再数下去
      }
      next = i + vdir * cols;
    }
    if (next < 0 || next >= chips.length) return;
    chips[next].focus();
    rovingStop(chips[next], gridEl);
    e.preventDefault();
    return;
  }
  // 色板卡片（及无焦点时从第一枚开始）：←/→ 移动并同步预览
  const isCardCtx = !ae || ae === document.body || ae.closest('.pal');
  if (isCardCtx && (dir || vdir)) {
    let cards = [];
    if (!sec.hidden) cards = Array.from(sec.querySelectorAll('.pal'));
    if (!cards.length) return;
    const ci = cards.indexOf(ae);
    next = (ci < 0) ? 0 : Math.max(0, Math.min(cards.length - 1, ci + (dir || vdir)));
    if (ci === next && ci >= 0) return;
    cards[next].focus();
    rovingStop(cards[next], sec);
    cards[next].click();
    e.preventDefault();
    return;
  }
});

/* 鼠标点进网格里的一枚 chip / 卡片 / 色标时，把 Tab 停靠点也移过去——
   否则用户点的是第 800 枚 chip，按 Tab 却从网格第一枚重新开始。 */
document.addEventListener('focusin', e => {
  const item = e.target.closest && e.target.closest('.pal, .chip, .strip .s');
  if (!item) return;
  const grid = item.closest('.palgrid, .chips, .cmgrid, #fvBody');
  if (grid) rovingStop(item, grid);
});

/* ===== init ===== */
/* ================= 分栏比例：可拖拽分隔条 + 导航条高度测量 =================
   预览面板宽度由 --split 决定（默认 38%），可拖拽 / 方向键调节，本地记忆 */
const SPLIT_MIN = 25, SPLIT_MAX = 75, SPLIT_DEFAULT = 38;
function applySplit(pct, persist) {
  const v = Math.min(SPLIT_MAX, Math.max(SPLIT_MIN, Math.round(pct)));
  /* 分隔比例只用 --split-n（无单位整数）——layout.css 只读它。 */
  document.documentElement.style.setProperty('--split-n', String(v / 100));
  const sp = $('#splitter');
  if (sp) {
    sp.setAttribute('aria-valuenow', String(v));
    sp.setAttribute('aria-valuetext', '预览面板占 ' + v + '%');
  }
  /* 「恢复默认宽度」按钮跟着比例走——已在默认比例时置 aria-disabled，
     按钮变灰且不可用（不用 disabled 属性：那会把焦点从按钮上扔回 body）。 */
  const rb = $('#splitReset');
  if (rb) {
    const atDefault = v === SPLIT_DEFAULT;
    rb.setAttribute('aria-disabled', atDefault ? 'true' : 'false');
    rb.title = atDefault
      ? '已是默认宽度（内容 62% / 预览 38%）'
      : '恢复默认宽度（内容 62% / 预览 38%）';
  }
  if (persist && !store.set('pal.split', v)) warnNoStorage();
  return v;
}
(function initSplit() {
  const sp = $('#splitter');
  const layout = $('#appLayout');
  if (!sp || !layout) return;
  const saved = parseFloat(store.get('pal.split', SPLIT_DEFAULT));
  applySplit(Number.isFinite(saved) ? saved : SPLIT_DEFAULT, false);

  /* 吸顶高度 → --head-h（页头）、--nav-h（工具栏）、--resbar-h（结果条）：
     页头只在桌面端吸顶（窄屏它随页面滚走），不吸顶时 --head-h 归零，
     吸顶区总高（--stack-h = --head-h + --nav-h）就只剩工具栏。
     结果条只在**自己真的吸顶**时才占位：窄屏它改成 static，吸顶位让给预览面板；
     矮横屏 CSS 又把它恢复成 sticky——按 innerWidth 一刀切会让横屏的 --resbar-h 仍是 0。
     判据统一是「实测 position 是否为 sticky」，与 CSS 的实际形态对齐。 */
  function measureNav() {
    const head = document.querySelector('header.top');
    if (head) {
      const pinned = getComputedStyle(head).position === 'sticky';
      const hh = pinned ? Math.round(head.getBoundingClientRect().height) : 0;
      document.documentElement.style.setProperty('--head-h', hh + 'px');
    }
    const bar = document.getElementById('topBar');
    if (bar) {
      document.documentElement.style.setProperty('--nav-h', Math.round(bar.getBoundingClientRect().height) + 'px');
    }
    const rb = document.getElementById('resBar');
    const sticky = rb && getComputedStyle(rb).position === 'sticky';
    const h = sticky ? Math.round(rb.getBoundingClientRect().height) : 0;
    document.documentElement.style.setProperty('--resbar-h', h + 'px');
  }
  measureNav();
  /* resize 会连着来几十次，每次都同步量两次布局——用 rAF 合并成一帧一次。 */
  let navRaf = 0;
  addEventListener('resize', () => {
    if (navRaf) return;
    navRaf = requestAnimationFrame(() => { navRaf = 0; measureNav(); });
  });
  // 工具栏 / 结果条换行都会改变高度：用 ResizeObserver 兜底（不支持就只靠 resize）
  if (window.ResizeObserver) {
    const ro = new ResizeObserver(measureNav);
    const head = document.querySelector('header.top');
    if (head) ro.observe(head);
    const tb = document.getElementById('topBar');
    if (tb) ro.observe(tb);
    const rb = document.getElementById('resBar');
    if (rb) ro.observe(rb);
  }

  const pctFromX = clientX => {
    /* 分隔条在面板左缘：把指针位置换算成「预览面板占多少」（扣掉两栏之间的 12px 缝隙）。
       还要再扣半个把手宽（6px）：把手画在缝隙的正中，它的**中心**正好落在两栏的
       分界线上，所以「抓着手把中心不动」应当得到抓之前的比例。
       少扣这 6px —— 手心离把手指哪边，就悄悄把比例顶高 600/(内容宽) 个百分点
       （1600px 视口 ≈ +0.4 点，窄栏 ≈ +1.5 点），而且这个偏置值会被存进 pal.split，
       刷新后比例与拖之前对不上。 */
    const r = layout.getBoundingClientRect();
    const w = r.width - 12;
    if (w <= 0) return 50;
    return ((r.right - clientX - 6) / w) * 100;
  };
  let dragging = false;
  let dragRaf = 0;
  let lastX = 0;
  /* 拖拽期间的取值用 rAF 合并成一帧一次：
     pctFromX 读 getBoundingClientRect（强制重排），applySplit 立刻改 --split-n
     又会让布局变——两个强制重排夹在一次 pointermove 里，
     120Hz 的指针下每帧多两轮重排（同一文件的 resize 路径早就用 rAF 合并了）。
     endDrag 用的是**最后一次算出的值**，不是事件里的 clientX。 */
  const scheduleSplit = clientX => {
    lastX = clientX;
    if (dragRaf) return;
    dragRaf = requestAnimationFrame(() => {
      dragRaf = 0;
      if (dragging) applySplit(pctFromX(lastX), false);
    });
  };
  sp.addEventListener('pointerdown', e => {
    /* 只认主键：右键按下也进入拖拽模式的话，弹出右键菜单时光标会被
       body.splitting 的 col-resize 改写、全局禁止选中，菜单一带就乱。 */
    if (e.button !== 0 || e.isPrimary === false) return;
    dragging = true;
    sp.classList.add('dragging');
    document.body.classList.add('splitting');
    try { sp.setPointerCapture(e.pointerId); } catch (_) {}
    /* 指针按下默认会把焦点给分隔条，但下面这行 preventDefault() 把它压掉了——
       拖完焦点仍停在原处，键盘用户接着按 ←/→ 会作用到别的元素上，
       要继续用键盘调宽得先 Tab 回分隔条。这里显式给焦点。 */
    e.preventDefault();
    try { sp.focus({ preventScroll: true }); } catch (_) {}
  });
  sp.addEventListener('pointermove', e => {
    if (!dragging) return;
    scheduleSplit(e.clientX);
  });
  const endDrag = e => {
    if (!dragging) return;
    dragging = false;
    sp.classList.remove('dragging');
    document.body.classList.remove('splitting');
    if (dragRaf) { cancelAnimationFrame(dragRaf); dragRaf = 0; }
    /* 落盘用**最后一次算出的值**（lastX），不是事件里的 clientX——
       与上面那段注释写的一致，也与 pointercancel 那条路径同口径：
       屏幕上停着的比例与存进 pal.split 的比例必须是同一个，
       否则「拖到 62% 松手、刷新后变成 60%」。 */
    applySplit(pctFromX(lastX), true);
  };
  sp.addEventListener('pointerup', endDrag);
  sp.addEventListener('pointercancel', () => {
    /* 拖拽被系统打断（手离开屏幕 / 浏览器接管手势）：
       屏幕上已经停在新的宽度上，就把它存下来——不存的话刷新就退回旧比例，
       「拖了却没生效」比「拖到一半被打断」更让人困惑。 */
    dragging = false;
    sp.classList.remove('dragging');
    document.body.classList.remove('splitting');
    if (dragRaf) { cancelAnimationFrame(dragRaf); dragRaf = 0; }
    const cur = parseFloat(sp.getAttribute('aria-valuenow'));
    if (Number.isFinite(cur)) applySplit(cur, true);
  });
  /* 键盘：←/→ 调 2%，Shift 加速到 10%，Home/End 到两端 */
  sp.addEventListener('keydown', e => {
    const now = parseFloat(sp.getAttribute('aria-valuenow')) || 50;
    const step = e.shiftKey ? 10 : 2;
    let v = null;
    /* 方向 = 分隔条移动的方向（role="separator" 的惯例，也与拖拽一致）：
       右键 = 手柄往右移 = 预览面板变窄（占比 v 变小）。
       直接对「预览占比」加减会让 ArrowRight 反把手柄推向左边，与鼠标拖拽相反。
       Home / End 同理：Home = 手柄到最左（预览最宽），End = 手柄到最右（预览最窄）。 */
    if (e.key === 'ArrowLeft') v = now + step;
    else if (e.key === 'ArrowRight') v = now - step;
    else if (e.key === 'Home') v = SPLIT_MAX;
    else if (e.key === 'End') v = SPLIT_MIN;
    if (v === null) return;
    e.preventDefault();
    applySplit(v, true);
  });

  /* 一键回到默认比例。分隔条能拖不能复位——手动调歪之后想回 62/38，
     只能一格格按方向键（←/→ 2%，Shift 10%），从 25% 走回 38% 要按 7 次。
     这里给一个直接的复位入口；已在默认比例时按钮是 aria-disabled（灰的）。 */
  const rb = $('#splitReset');
  if (rb) rb.addEventListener('click', () => {
    /* 已在默认比例时按钮是 aria-disabled（灰的）——就不要再响应：
       读屏播报「不可用」而实际还能点，两边说法不一致。 */
    if (rb.getAttribute('aria-disabled') === 'true') return;
    applySplit(SPLIT_DEFAULT, true);
  });
})();

(function init() {
  /* 收藏过的会话临时色板：把 pal.sessFavs 的色值快照回填进 PAMAP（见 02 sessFavGet），
     必须早于下面的 hash 还原——老收藏 / 老分享链接带的快照名要在 restore 时就查得到。
     此刻 06/07 的解析期 regPal 全部完成，库里已有的真名以真数据为准，快照只补空位。
     顺手剪掉不再被收藏引用的名字：取消收藏若走的不是色板卡片那条按钮路径
     （收藏页的 ★），快照不主动删就会一直长大——启动清一次，存储不会只进不出。 */
  const sessSnaps = sessFavGet();
  const favNames = new Set(FAVS.filter(isPalFav));
  let snapsDirty = false;
  Object.keys(sessSnaps).forEach(nm => {
    if (!favNames.has(nm)) { delete sessSnaps[nm]; snapsDirty = true; return; }
    if (!Object.prototype.hasOwnProperty.call(PAMAP, nm)) regPal(nm, sessSnaps[nm]);
  });
  if (snapsDirty && !store.set('pal.sessFavs', sessSnaps)) warnNoStorage();
  // 面板折叠状态（pal.sideOpen，'0' = 收起）；initSplit 已设好分栏比例
  if (store.get('pal.sideOpen', '1') === '0') setSideOpen(false, { skipFocus: true });

  // 预览主图图型偏好（localStorage）；无记录时用默认折线
  // （图型只由用户决定：配色自带的 demo 图型只作提示，见 05-preview.js 的 demoTypeOf）
  const savedType = store.get('pal.chartType', null);
  if (savedType && DEMO_TYPES.includes(savedType)) {
    state.chartType = savedType;
    $$('#typeToggle button').forEach(x => {
      const on = x.dataset.v === savedType;
      x.classList.toggle('on', on);
    });
  }

  // 从 URL hash 恢复状态（内容类型 / 预览 / 搜索词 / 筛选条件）
  const h = readHash();
  // 先定下预览形态，再渲染卡片：否则渲染时"自动选首卡"会把 hash 指定的预览覆盖掉
  restorePreviewFromHash(h);
  initFilterControls();
  applyHashFilters(h);
  /* 搜索词：#curSearch 是全站**唯一一处没有空值保护**的 DOM 取值
     （其余七处都是 bindOn 或 if (inp)）——元素不在时 .value 直接抛 TypeError。
     而这一行排在下面 init() 的三段 try/catch **之前**：抛错会让 init() 整体中断，
     结果区永远不渲染、没有空态、#curCnt 还留着上一页的条数——用户只看到「功能坏了」。
     元素不在的情形是真实存在的：离线缓存里的 index.html 与脚本可以差好几版。
     与 smoke_test_regression.py 里那几条同一口径：这里也补上保护。 */
  if (h.q) {
    const q0 = h.q.trim();
    const inp = $('#curSearch');
    if (inp) inp.value = q0;
    curState.q = q0.toLowerCase();
  }
  syncSelection();
  /* 视觉模拟：URL 优先，其次本机记忆（pal.vision）。
     两处都不可信，applyVisionMode 内部按 VISION_ZH 的键校验，认不出就落回「正常」。 */
  applyVisionMode(h.vis != null ? h.vis : (store.get('pal.vision', 'normal') || 'normal'));

  /* ===== 启动的顺序与错误边界 =====
     这里是全站唯一同时渲染「结果区」与「预览面板」的地方，两边都是纯函数式的
     「读状态 → 写 DOM」，但仍可能因为一条坏数据抛错。
     顺序：syncSelection → renderRecent → setContent（结果区，主任务）→ updateCase（预览），
     且 updateCase 单独 try/catch 兜住：预览侧的一次异常（坏色板、被污染的 pal.codeFmt）
     不该中断 init()，让唯一渲染结果区的 setContent 不执行——一个局部故障不该把整页带走。 */
  const contentType0 = h.tab || 'pal';
  // 内容类型决定结果区渲染哪一类（hash 指定 = 旧 tab 链接；默认「色板」）。
  // setContent 内部会 ensureRendered + 重渲 + writeHash
  try {
    setContent(contentType0, {q: h.q.trim(), keepScroll: true, favOnly: curState.favOnly});
  } catch (err) {
    console.error('[init] 结果区渲染失败：', err);
    toast('结果区渲染出错，已尽量保留其余功能', 'err');
  }
  try {
    updateCase();
  } catch (err) {
    console.error('[init] 预览面板渲染失败：', err);
  }
  try {
    renderRecent();
  } catch (err) {
    console.error('[init] 最近复制条渲染失败：', err);
  }
  /* 初始化完成：从这一刻起，用户显式改动状态才留历史条目。
     放在最后——上面任何一段渲染都可能触发 writeHash（自动选首卡会），
     那些都是「把状态同步进 URL」，不是「换了一屏」。 */
  historyPushAllowed = true;
})();

/* 全站没有「复制格式」开关（#fmtToggle / FMT / pal.fmt 都不存在）。
   格式选择权完全交给右键复制菜单（复制 HEX / 复制 RGB / 复制 名称），
   色块上显示的值固定为 HEX。
   localStorage 里可能还留着 pal.fmt 偏好，顺手清掉，
   免得下次再加开关时读到陈旧的 'rgb'/'name'。 */
try { localStorage.removeItem('pal.fmt'); } catch(e) { /* 隐私模式：忽略 */ }
