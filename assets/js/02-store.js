/* 全局状态与本地存储：state/PAMAP/regPal + 收藏/最近复制（localStorage）。
   renderFavs（收藏页渲染）在 07-collections.js；此处只管数据与计数同步。
   （state 被 01/03 里的 ctx 菜单等运行时读取——顶层 let 提升无碍） */
/* ===== 内容类型的名与单位（三页共用）=====
   放在这里而不是 09-shell.js：07-collections.js 的 buildFacets 是**顶层 IIFE**，
   加载时就要用到单位词——常量定义在后面的脚本里，那一段会直接
   「countUnit is not defined」把整页打空。 */
/* 类型的显示名（结果区抬头、空态文案用） */
const TYPE_LABEL = { pal: '多色组合', ramp: '色阶', color: '单色' };
/* 类型的**计量单位**：这一类东西叫什么（配色 / 色阶 / 颜色） */
const TYPE_UNIT  = { pal: '配色', ramp: '色阶', color: '颜色' };
const typeLabel = k => TYPE_LABEL[k] || k;
const typeUnitName = k => TYPE_UNIT[k] || '内容';
/* **计数**的单位：数出来的东西该叫什么（组 / 条 / 种颜色 / 条收藏 / 项）。
   与 typeUnitName 是两套词——那套说「这一类东西叫什么」，这套说「数出来几个」时后面跟什么。
   全站唯一出处：06 / 07 / 09 都从这里取，漏一处就会出现「272 组」与「272 条」并存。 */
const COUNT_UNIT = { pal: '组', ramp: '条', color: '种颜色', fav: '条收藏', all: '项' };
const countUnit = k => COUNT_UNIT[k] || '项';

/* ===== 全局状态 ===== */
/* codeFmt 默认 json：默认格式随「最常用组」走（数据与配置首位）；
   用户选过之后以 localStorage 的 pal.codeFmt 为准。 */
const state = { selName: null, vision: 'normal', codeFmt: 'json', chartType: null, preview: null };
/* 原型链要断：PAMAP 的键来自 URL hash 与收藏导入，都是不可信输入。普通对象上
   PAMAP['__proto__'] / PAMAP['constructor'] 命中的是 Object.prototype —— truthy，
   会被当成「一组颜色」传进预览，随后 colors.map 抛错把整页打空（#pal=__proto__ 即崩）。 */
const PAMAP = Object.create(null);   // palette name -> colors（所有可作案例的色板）
/* 色板改名兼容表：老名 → 现名。色板名是会外发的持久化标识——localStorage 收藏里存的
   就是它、分享链接的 #pal= 带的就是它、导出的收藏文件里也是它，改名前的名字已经发到
   用户那边，收不回来；读这些外部来源时统一折算到现名，否则老收藏会「查无此板」而从
   收藏页消失、老分享链接会落回默认预览。
   改名时在这里登记一行即可（用无原型对象：普通对象上 PAL_RENAME['__proto__']
   命中原型链，不是改名）。 */
const PAL_RENAME = Object.create(null);
PAL_RENAME['物理 Fermi 面常用'] = '高区分度四色';
/* 同色不同署名的合并：8 个旧名全部折算到 4 条双署名的新名（页面上是 4 张卡，
   不是 8 张一模一样的）。已存的收藏、已分享的链接、导出的收藏文件里存的都是旧名，
   折算不过去就等于这些用户的色板凭空消失。 */
PAL_RENAME['Tableau 10'] = 'tab10 · Tableau 10';
PAL_RENAME['tab10 · 默认循环色'] = 'tab10 · Tableau 10';
PAL_RENAME['Tableau 20'] = 'tab20 · Tableau 20';
PAL_RENAME['tab20 · 20 色'] = 'tab20 · Tableau 20';
PAL_RENAME['tab20b · 20 色'] = 'tab20b · D3 category20b';
PAL_RENAME['D3 category20b'] = 'tab20b · D3 category20b';
PAL_RENAME['tab20c · 20 色'] = 'tab20c · D3 category20c';
PAL_RENAME['D3 category20c'] = 'tab20c · D3 category20c';
/* 外部来源的色板名 → 现名；不在表里原样返回（非字符串也原样返回）。 */
const canonPal = n => (typeof n === 'string' && Object.prototype.hasOwnProperty.call(PAL_RENAME, n)) ? PAL_RENAME[n] : n;
/* 反查：现名 → **旧名列表**。搜索域要用——改名后搜**旧名**仍要能命中那张色板。
   与色阶侧的 RAMP_OLDNAME_OF 同一套道理（DESIGN §3.1 的约定：
   「改名必配 PAL_RENAME / RAMP_RENAME 折算、旧名进搜索域」）。
   这里存**列表**而不是单个旧名：一张色板可能折算过不止一个旧名
   （'tab10 · Tableau 10' ← 'Tableau 10' 与 'tab10 · 默认循环色' 两条），
   只留一条就等于让另一条旧名搜不到。 */
const PAL_OLDNAMES_OF = Object.create(null);
Object.keys(PAL_RENAME).forEach(old => {
  const now = PAL_RENAME[old];
  (PAL_OLDNAMES_OF[now] = PAL_OLDNAMES_OF[now] || []).push(old);
});
/* 色阶改名兼容表：旧名 → 现名。与 PAL_RENAME 同一套道理——色阶名也是会外发的持久化
   标识（收藏里存 {cmap: 名}、分享链接带 #cm=名）。cmocean 的灰阶原名「Gray」与
   matplotlib 的「gray」只差大小写，页面上是两条几乎一样的灰阶、用户搜 gray 命中两条。
   现名「cmocean · Gray」（与设计系统色阶的「Tailwind · blue」同一写法）。
   旧名已经发到用户那边，收不回来——不折算的话，已存的收藏与链接里的
   「Gray」会查无此条阶、悄悄消失。 */
const RAMP_RENAME = Object.create(null);
RAMP_RENAME['Gray'] = 'cmocean · Gray';
/* 外部来源的色阶名 → 现名；不在表里原样返回（非字符串也原样返回）。 */
const canonRamp = n => (typeof n === 'string' && Object.prototype.hasOwnProperty.call(RAMP_RENAME, n)) ? RAMP_RENAME[n] : n;
/* 反查：现名 → 旧名。搜索域要用——改名后搜**旧名**仍要能命中那条色阶
   （搜「Gray」命中「cmocean · Gray」）。 */
const RAMP_OLDNAME_OF = Object.create(null);
Object.keys(RAMP_RENAME).forEach(old => { RAMP_OLDNAME_OF[RAMP_RENAME[old]] = old; });
/* 收藏条目的**名字长度上限**——全站一把尺（80），与 09-shell.js readHash 的导入入口
   同一把尺。定义放在本文件（最先加载），02 的读写端与 07 的导入端共用同一个常量，
   免得日后只改一处又漂开。
   注意：**色板名同样限长**——一条超长的色板名能从 localStorage 读出来、导出也写得出去，
   导入时却因超限被判成「无效条目」整条丢掉，「导出 → 再导入」这一圈走下来，
   一条收藏凭空消失，而文件本身看不出哪里不对。 */
const FAV_NAME_MAX = 80;
/* 类型专属分面的唯一真值：02 定义（最先加载），06/07 读写，hash 持久化（cs/ch/gc/gt/fk）。
   按钮 DOM 在 07-collections.js 的 buildFacets() 统一构建；与 curState 平行——它管色板筛选，
   FACET 管其余类型的分面：colSrc/colHue（来源与色系）、colLight（明度档）、colChroma（鲜艳度
   档）、colReadable（白底可读开关，对纯白底对比度 ≥ 4.5）、colSort（排序，'pop' = 推荐顺序；
   **不是** 'all'——排序没有「不限」这一说）、grCat/grType（色阶的来源与类型）、grSort（色阶
   排序，与 colSort 同一契约）、grCvd（色盲安全开关）、favKind（收藏视图的「色板 / 单色」）。 */
const FACET = { colSrc: 'all', colHue: 'all', colLight: 'all', colChroma: 'all', colReadable: false, colSort: 'pop', grCat: 'all', grType: 'all', grSort: 'pop', grCvd: false, favKind: 'all' };
/* 跨文件的视图状态也放这里（02 最先加载）：06/07/09 都要读写——声明放在最后的
   09-shell 会让 06/07 的顶层初始化读到 TDZ 而 ReferenceError。
   GRAD 是色阶引擎句柄（09 创建，06/07 的计数与重渲读取），null = 尚未创建。 */
const rendered = { pal: true, ramp: false, color: false, fav: false };
let contentType = 'pal';
let GRAD = null;
function regPal(name, colors) {
  // PAMAP 统一存纯 HEX 列表：带名称的条目（[label, hex]，如 fun 系列 / 护眼色）
  // 只用于卡片色块的悬浮标签；案例面板、代码生成、图表绘制一律按纯 HEX 处理
  PAMAP[name] = normHexes(colors);
  return name;
}


/* ===== 收藏 / 最近复制（localStorage） =====
   收藏分三类，统一存 pal.favs（数组，按收藏时间正序）：色板收藏 = 字符串（色板名，PAMAP 可查到
   HEX 列表）；单色收藏 = 对象 {name, hex}（传统色 / CSS / xkcd / 任意色块）；色阶收藏 = 对象
   {cmap: 色阶名}——色阶是「一串色标」，既不是色板（多色分类）也不是单色，得自己一种形状。
   色阶名存 GRAD_ALL 里的色阶名（色阶库在 07 里才建好，02 加载时还查不到），库里没有这个
   名字的条目在渲染时跳过。 */
const store = {
  get(key, dflt) {
    try {
      const v = JSON.parse(localStorage.getItem(key));
      // 形状校验：localStorage 里的东西可能被用户手改，也可能被写坏的数据存进去。
      // 拿到非数组就当没有——否则 FAVS.push / RECENT.filter 会直接抛 TypeError，
      // 把所有收藏按钮一起拖垮。
      if (Array.isArray(dflt) && !Array.isArray(v)) return dflt;
      // 存到了但值是 false / 0 / '' / null 时**照样算数**：只把 null / undefined 当「没存」，
      // 否则「存了 false」与「没存」无法区分（09 的 initTheme 为此特意绕过 store
      // 直接读 localStorage）。
      return (v === undefined || v === null) ? dflt : v;
    } catch(e) { return dflt; }
  },
  /* 写失败要说话：隐私模式（Safari 私密浏览会抛 QuotaExceededError）
     或配额已满时，收藏「看起来存上了」但刷新即丢——用户毫无察觉。
     返回 false，让调用方能提示一句。 */
  set(key, val) {
    try { localStorage.setItem(key, JSON.stringify(val)); return true; }
    catch(e) { return false; }
  },
};
/* 收藏里的色板名折算到现名（见 canonPal）。只动字符串条目——单色收藏是 {name, hex}
   对象，name 是颜色名不是色板名。
   顺带做条目级校验（store.get 只挡了「非数组」）：消费点直接 x.hex.toUpperCase()、
   把 hex 拼进 data-hex / style 属性——手改过的脏对象会让收藏视图整列 TypeError 空白。
   规则：色值条目必须能落成合法 #RRGGBB（大小写、省 # 都宽容收编，统一规范成大写带 #），
   name 只认字符串；不合格的整条丢弃——画不出色的收藏留着只是悬空徽标。 */
/* 收藏条目的解析（读盘 / 跨标签页同步两处共用一份）：
     · 字符串 = 色板名（折算到现名，见 canonPal）；但 '#1F77B4' 这样的**裸 HEX 串**
       不是色板名——导入路径按单色收的（见 07 的 parseFavImport），读盘却一律当色板名
       留下，PAMAP 查不到 → favDrawable 为 false，「徽标说 1 条、列表 0 条」。
     · {name, hex} = 单色；hex 必须能落成合法 #RRGGBB，名字限长 FAV_NAME_MAX。
     · {cmap}     = 色阶；名字限长 FAV_NAME_MAX（超长的色板 / 色阶整条丢弃）。 */
function parseFavs(raw) {
  const list = (Array.isArray(raw) ? raw : []).map(x => {
    if (typeof x === 'string') {
      if (/^#?[0-9a-fA-F]{6}$/.test(x.trim())) {
        const hex = '#' + x.trim().replace(/^#/, '').toUpperCase();
        return { name: hex, hex: hex };
      }
      /* 色板名也限长（与导入路径、写盘端同一把尺，见 FAV_NAME_MAX）：超长的**整条丢弃**
         而不是截断——库里最长的色板名只有 26 字，截断出来的名字 PAMAP 查不到，
         悬空收藏（徽标说 1 条、列表 0 条）；不丢弃则超长名字能导出、导入时又被丢掉。 */
      const nm = canonPal(x.trim());
      if (!nm || nm.length > FAV_NAME_MAX) return null;
      return nm;
    }
    if (x && typeof x === 'object' && typeof x.hex === 'string') {
      const m = x.hex.trim().match(/^#?([0-9a-fA-F]{6})$/);
      if (m) {
        const hex = '#' + m[1].toUpperCase();
        /* 名字也要限长（与导入路径同一把尺，见 FAV_NAME_MAX）：
           localStorage 里的东西可能被手改过，超长名字会把收藏视图撑变形。 */
        const nm = (typeof x.name === 'string' && x.name.trim()) ? x.name : hex;
        return { name: nm.slice(0, FAV_NAME_MAX), hex: hex };
      }
    }
    /* 色阶收藏 {cmap: 'viridis'}——只认非空字符串名字。色阶在库里存不存在，渲染时再判
       （GRAD_ALL 在 07 里才建好，02 加载时查不到）：查不到的条目整条跳过，不画悬空的收藏。
       旧名折算到现名（见 RAMP_RENAME）——与色板收藏的 canonPal 同一套做法。 */
    if (x && typeof x === 'object' && typeof x.cmap === 'string' && x.cmap.trim()) {
      /* 超长的**整条丢弃**而不是截断（与色板收藏同一口径，见上面的理由）：
         截断出来的色阶名 GRAD_ALL 查不到 → 悬空收藏。 */
      const rn = canonRamp(x.cmap.trim());
      if (!rn || rn.length > FAV_NAME_MAX) return null;
      return { cmap: rn };
    }
    return null;
  }).filter(Boolean);
  /* 去重：同一条收藏在盘上只留一份。map + filter 之后直接返回，同一条能出现两次：
       · '#1f77b4' 与 '#1F77B4' 两个**字符串** → 都折成 {name:'#1F77B4',hex:'#1F77B4'}
       · 'tab20c · 20 色' 与 'D3 category20c' → canonPal 折成同一个现名
     于是收藏视图里同一张卡**画两遍**、徽标数说 2，而点一次取消只去掉一条。
     去重键用 favKey——它本来就是「是不是同一条」的唯一口径
     （导入 / 导出 / 合并三处都用它）。 */
  const seen = new Set();
  const out = [];
  for (const x of list) {
    const k = favKey(x);
    if (seen.has(k)) continue;
    seen.add(k);
    out.push(x);
  }
  return out;
}
let FAVS = parseFavs(store.get('pal.favs', []));
/* 最近复制条：同样从 localStorage 来，逐条校验。形如
   {"val":"x","hex":"red;background-image:url(...)"} 的条目会把 hex 原样拼进
   <i style="background:…">——style 属性里的内容不经 esc 转义，于是盘里的一段字符串
   能变成一条 CSS 声明（实测可注入 background-image:url(…)）。
   规则：val 必须是字符串；hex 必须是合法的 #RRGGBB，否则从 val 里反解。 */
/* 单条记录的长度上限（写入端与读取端共用这一个数）：4000。
   够装下库里最长的那一种（51 色板的 svg = 3293 字），又远小于 localStorage 配额。
   注意：上限要按「复制代码」的常见产物定——太紧时「复制成功、提示也弹了，
   最近复制条里却永远没有这一条」，用户想再取一次只能重新点一遍菜单。 */
const RECENT_MAX = 4000;
/* 最近复制的清洗（启动读盘 / 跨标签页同步两处共用一份）：必须是对象、val 必须是字符串
   且不超长；kind / label 补齐缺省；hex 只在能落成合法 #RRGGBB 时才带上。
   注意：入口必须是数组——盘里的东西可能被手改过（存进去一个对象或字符串），
   而这行在**文件顶层**执行：抛错 = 本文件后面的顶层语句全不执行
   （classic 脚本里一个顶层 throw 会带崩整个文件，见 DESIGN §7.0′）。 */
function parseRecent(raw) {
  return (Array.isArray(raw) ? raw : []).filter(x => {
    return x && typeof x === 'object' && typeof x.val === 'string' && x.val.length <= RECENT_MAX;
  }).map(x => {
    const rec = { kind: x.kind || 'color', label: typeof x.label === 'string' ? x.label : '', val: x.val };
    const h = typeof x.hex === 'string' && HEX_RE.test(x.hex.trim()) ? x.hex.trim() : null;
    if (h) rec.hex = h;
    return rec;
  });
}
let RECENT = parseRecent(store.get('pal.recent', []));
/* localStorage 写不进去时的统一提示（隐私模式 / 配额已满）。
   只提示一次，免得连续点收藏被同一条消息刷屏。
   toast 定义在 03-clipboard.js（后加载），这里是运行期调用，加 typeof 守卫。 */
let storageWarned = false;
function warnNoStorage() {
  if (storageWarned) return;
  storageWarned = true;
  if (typeof toast === 'function') toast('本地存储不可用（隐私模式或空间已满），本次更改不会被保存', 'err');
}
/* ===== 会话临时色板的收藏快照（pal.sessFavs） =====
   图片取色「应用到预览」登记的临时色板按设计不写存储、刷新即逝；但用户一旦给它点了 ★，名字
   就永久进了 pal.favs——刷新后 PAMAP 查无此板，收藏视图按 favDrawable 静默跳过：星标亮过之后
   收藏「凭空消失」，换设备导入更是整条丢弃。
   收藏承诺的是持久，那就把色值一起持久：收藏临时色板时快照色值到这里，启动时回填 PAMAP
   （库里已有的名字以库为准，见 09 init），导出收藏随行；格式 {名字: [大写 #RRGGBB, …]}。 */
function sessFavGet() {
  const raw = store.get('pal.sessFavs', null);
  const out = Object.create(null);
  if (raw && typeof raw === 'object' && !Array.isArray(raw)) {
    Object.keys(raw).forEach(k => {
      const v = raw[k];
      /* 大小写宽容 + 统一转大写：只认大写色值的话，一处自造色或小写缩写就能让整条
         快照被丢弃（收藏过的会话色板「凭空消失」）。 */
      if (k && k.length <= FAV_NAME_MAX && Array.isArray(v) && v.length && v.length <= 64 &&
          v.every(c => typeof c === 'string' && /^#[0-9a-fA-F]{6}$/.test(c))) out[k] = v.map(c => c.toUpperCase());
    });
  }
  return out;
}
/* colors 传 null = 删除该名字的快照（取消收藏后不留孤本） */
function sessFavSet(name, colors) {
  const map = sessFavGet();
  /* 写入端统一大写：读取端只认 /^#[0-9A-F]{6}$/（大写），而写进去的是 PAMAP 里的
     原样色值——只要有一处（导入的自造色、小写缩写）是小写，下次启动整条快照就被丢弃，
     「收藏过的会话色板凭空消失」——正是这个快照要解决的问题本身。 */
  if (colors && colors.length) {
    map[name] = colors.slice(0, 64).map(c => String(c).toUpperCase());
  } else delete map[name];
  if (!store.set('pal.sessFavs', map)) warnNoStorage();
}
const favKeyOf = (name, hex) => hex ? 'c:' + hex.toUpperCase() : 'p:' + name;   // 去重键：单色按 HEX，色板按名
function isPalFav(x) { return typeof x === 'string'; }
/* 色阶收藏 {cmap: 名}。色阶既不是色板也不是单色，
   判别与增删都单独一份（isPalFav 只认字符串）。 */
function isRampFav(x) { return !!(x && typeof x === 'object' && typeof x.cmap === 'string'); }
/* 按**色阶名**判收藏状态：色阶条上只有名字，没有收藏条目本身。
   两侧都折算到现名（见 RAMP_RENAME）——否则改名后的色阶条永远显示「未收藏」，
   而它其实在收藏里。 */
function isRampFavName(name) {
  const nm = canonRamp(name);
  return FAVS.some(x => isRampFav(x) && canonRamp(x.cmap) === nm);
}
/* 按**HEX**判单色收藏状态（与 isRampFavName 同一份判定的思路）：右键菜单里的「收藏该色」
   要用它显示当前状态（已收藏 / 未收藏），判定放在这里，菜单与 chip 上的 ★ 共用同一份口径。
   色板（字符串）与色阶（{cmap}）都不是单色条目，一律排除。 */
function isColorFav(hex) {
  const h = String(hex || '').toUpperCase();
  if (!h) return false;
  return FAVS.some(x => x && typeof x === 'object' && !isRampFav(x)
    && String(x.hex || '').toUpperCase() === h);
}
/* 一条收藏的去重键：色板按名、单色按 HEX、色阶按名。
   导入 / 导出 / 合并三处都用它算「是不是同一条」。 */
function favKey(x) {
  if (isPalFav(x)) return 'p:' + x;
  if (isRampFav(x)) return 'r:' + canonRamp(x.cmap);
  return 'c:' + String((x && x.hex) || '').toUpperCase();
}
/* 收藏写盘：**读-改-写**，不拿内存快照整数组覆写。两个标签页同时开着时整数组覆写会丢条目：
   A 页收藏 X（盘上 [X]）→ B 页还没收到 storage 事件（事件是异步派发的，窗口虽窄但真实
   存在）→ B 页收藏 Y（B 的内存 FAVS 还是 []）→ B 写盘 [Y] → **X 被抹掉**。
   storage 事件只修好「星星显示不同步」，修不了「数据丢失」：增删必须以盘上的最新内容为基准。
   基数为空有两种含义：盘上**根本没有**这个键（首次收藏 / 存储被禁）→ 退回内存快照；盘上就是
   个空数组（都被取消了）→ 以盘为准，不能退回内存（否则「取消最后一条收藏」会被内存快照复活）。 */
function favsDisk() {
  try {
    const raw = localStorage.getItem('pal.favs');
    if (raw == null) return null;
    const v = JSON.parse(raw);
    return Array.isArray(v) ? parseFavs(v) : null;
  } catch(e) { return null; }
}
/* 以盘上最新内容为基准做一次增删，返回 {list, hit, saved}：
   hit = 这次操作命中了「已存在」的条目（true 表示取消掉了）；
   saved = 这次**写盘成功**了（false = 隐私模式 / 配额满，内存里改了、盘上没改）。
   saved 要透出去：调用方（如导入收藏）得能对用户说「没存上」，
   不能只靠 warnNoStorage 弹一句泛泛的提示。 */
function favsMutate(mutator) {
  const disk = favsDisk();
  const base = (disk === null) ? FAVS.slice() : disk;
  let hit = false;
  const next = mutator(base, v => { hit = v; });
  FAVS = next;
  const saved = store.set('pal.favs', FAVS);
  if (!saved) warnNoStorage();
  return { list: next, hit: hit, saved: saved };
}
function toggleFav(name) {
  /* 名字先折算到现名（canonPal）——与 parseFavs / parseFavImport / toggleRampFav 同一口径。
     拿**原样**名字去 base.indexOf(name) 时，一旦传进来的是旧名（手改过的
     localStorage / 哪条路没走 canonPal），就会**再存一条**而不是取消那一条——
     收藏视图里同一张卡出现两次，徽标数说 2，而点一次取消只去掉一条。 */
  const nm = canonPal(name);
  const r = favsMutate((base, mark) => {
    const i = base.indexOf(nm);
    if (i >= 0) { mark(true); base.splice(i, 1); }
    else base.push(nm);
    return base;
  });
  /* 会话临时色板（图片取色）的收藏连色值一起落快照（见上方 sessFavGet 的说明）。
     放在这里而不是各按钮层：收藏入口有网格 ★、卡片 F 键、收藏页 ★ 与程序化调用，
     判定必须只有一份；取消收藏（hit 分支）顺手删快照，存储不涨孤本。
     与下面的 renderFavs 一样引用后加载模块的全局——运行期才调用，无碍。 */
  if (typeof SESSION_PALS !== 'undefined' && SESSION_PALS.some(sp => sp.name === name)) {
    sessFavSet(name, r.hit ? null : PAMAP[name]);
  }
  /* 收藏视图**正在显示时**才同步重绘。判据是 curState.favOnly（= 收藏视图当前是否可见）：
     可见时必须重绘；不可见时不必——用户下次打开收藏视图时，setFavOnly →
     renderCurrentType 会重画。
     不用 rendered.fav 判：那个标志在收藏视图**第一次**渲染后就一直为真，
     于是此后每点一次 ★（哪怕当前停在「多色组合」页）都要把整个收藏视图重建一遍，
     而那个视图此刻根本不在屏幕上。 */
  if (typeof curState !== 'undefined' && curState.favOnly) renderFavs();
  return FAVS.includes(nm);
}
function toggleColorFav(name, hex) {
  /* 写盘端与读盘端同一把尺：色值必须能落成合法 #RRGGBB、名字限长 FAV_NAME_MAX。
     不合规的条目一旦当场存进 localStorage，下次加载就被读盘端整条丢弃，
     用户看到「收藏刷新后凭空消失」。 */
  const h = hexOf(hex);
  if (!h) return false;
  const H = h.toUpperCase();
  const key = favKeyOf(name, H);
  const r = favsMutate((base, mark) => {
    const i = base.findIndex(x => !isPalFav(x) && !isRampFav(x) && favKeyOf(x.name, x.hex) === key);
    if (i >= 0) { mark(true); base.splice(i, 1); }
    else base.push({ name: (typeof name === 'string' && name.trim() ? name : H).slice(0, FAV_NAME_MAX), hex: H });
    return base;
  });
  if (typeof curState !== 'undefined' && curState.favOnly) renderFavs();
  return !r.hit;
}
/* 收藏 / 取消收藏一条色阶（存 {cmap: 名}）。与色板、单色同一套语义：写盘、去重、
   收藏视图同步重绘。写盘前折算到现名（见 RAMP_RENAME），读盘时也折算一遍
   （parseFavs）——两头都折，老数据才折得到。 */
function toggleRampFav(name) {
  const nm = canonRamp(name);
  const r = favsMutate((base, mark) => {
    const i = base.findIndex(x => isRampFav(x) && x.cmap === nm);
    if (i >= 0) { mark(true); base.splice(i, 1); }
    else base.push({ cmap: nm });
    return base;
  });
  if (typeof curState !== 'undefined' && curState.favOnly) renderFavs();
  return !r.hit;
}
function pushRecent(entry) {
  /* entry: {kind:'color'|'palette', label, val, hex?}
     hex 在这里再校验一次：载入路径（下方 RECENT 的 map）已经按 #RRGGBB 校验过，
     但运行期写入的这条没查过，而 renderRecent 会把它直接拼进 style 属性——
     同一个信任边界上不能「读时严、写时松」。不合格就丢掉这个字段，渲染时会从 val 里反解。
     长度同理：读盘端与写盘端都只收 ≤ RECENT_MAX，超长的当场存进盘、
     下次加载就被读盘端丢掉。 */
  const e = {
    kind: entry.kind || 'color',
    label: typeof entry.label === 'string' ? entry.label : '',
    val: String(entry.val == null ? '' : entry.val),
  };
  if (e.val.length > RECENT_MAX) return;
  if (typeof entry.hex === 'string' && HEX_RE.test(entry.hex.trim())) e.hex = entry.hex.trim();
  RECENT = RECENT.filter(x => x.val !== e.val);
  RECENT.unshift(e);
  RECENT = RECENT.slice(0, 8);
  /* 写失败要说话（与 toggleFav 等同一约定）：隐私模式 / 配额已满时，
     「已复制」的提示照常弹、列表在内存里照常显示，但刷新即丢——
     只复制不收藏的用户也该看到这条一次性存储告警。 */
  if (!store.set('pal.recent', RECENT)) warnNoStorage();
  renderRecent();
}
function firstHexOf(val) {
  const s = String(val);
  const m = s.match(/#([0-9a-fA-F]{6})/);
  if (m) return '#' + m[1];
  // rgb(r, g, b) 反解为 HEX，让最近复制条能显示色块图标
  const r = s.match(/^rgb\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)$/);
  if (r) {
    const [rr, gg, bb] = [r[1], r[2], r[3]].map(Number);
    if (rr <= 255 && gg <= 255 && bb <= 255)
      return '#' + [rr, gg, bb].map(v => v.toString(16).padStart(2, '0')).join('').toUpperCase();
  }
  return null;
}
function renderRecent() {
  const bar = $('#recentBar'), list = $('#recentList');
  /* list 也要查：renderRecent 由 pushRecent 调用（复制完成的回调），只判 bar 的话，
     #recentList 缺失时 list.contains / list.innerHTML 直接抛 TypeError，
     把整个复制完成流程打断（用户看到「复制成功」但后续步骤全断）。 */
  if (!bar || !list) return;
  /* 焦点在复制条里时，重建后要把焦点还回去。03 的 fallbackCopy 是「先还焦点、
     再调 done()→pushRecent→renderRecent」——重建 innerHTML 恰好把刚接住焦点的节点销毁，
     键盘用户在 chip 上回车复制一次就掉回 <body>。按 data-val 找回同一枚 chip；
     找不回就算了，不掉分。 */
  const af = document.activeElement;
  const keepVal = (af && af.classList && af.classList.contains('rchip') && list.contains(af))
    ? af.dataset.val : null;
  bar.hidden = RECENT.length === 0;
  list.innerHTML = RECENT.map(r => {
    /* 色块小图标：优先用记录自带的 hex——复制的是名称 / RGB 串时值里没有 #RRGGBB，
       光解析字符串取不到色（名称记录因此显示不出色块）。r.hex 已在载入时按 #RRGGBB
       校验过（见上），firstHexOf 也只吐合法值——这里的 hex 一定是纯色值，
       可以直接进 style 属性。 */
    const hex = r.hex || firstHexOf(r.val);
    /* 标签前缀：值本身已经以标签开头时不重复（复制「名称」时值就是颜色名，
       再前缀一次会显示成「丽春红 丽春红 · lichunhong」）——规则与复制提示共用
       labelPrefix()，两处不会走岔。 */
    const val = String(r.val);
    const lab = labelPrefix(r.label, val);
    /* 整组复制（HEX / RGB / 代码）的值是长代码串，标签已经说清是什么了——再叠一段
       截断的代码片段会被 CSS 再截一次，显示成「经典科研四色 整组 HEX colors =
       ['#1F77B4', '#FF7…」（两处省略号互相打架）。
       有标签时只显示标签；没标签才显示截断后的值（完整值在 title 与右键菜单里）。 */
    const body = val.length > 26 ? (lab ? '' : val.slice(0, 26) + '…') : val;
    return '<button class="rchip" data-val="' + esc(r.val) + '"' +
      (hex ? ' data-hex="' + esc(hex) + '"' : '') +
      ' title="左键再复制一次 · 右键打开菜单：' + esc(r.val) + '">' +
      (hex ? '<i style="background:' + esc(hex) + '"></i>' : '') +
      '<span>' + esc(lab + body) + '</span></button>';
  }).join('');
  /* 重建会销毁当前聚焦的 chip：按 data-val 找回同一条记录并归还焦点。
     不能用 CSS 属性选择器拼 data-val（值里可能有引号/反斜杠），逐条比较。 */
  if (keepVal !== null) {
    const again = Array.from(list.querySelectorAll('.rchip'))
      .find(b => b.dataset.val === keepVal);
    if (again) again.focus();
  }
}
/* ===== 跨标签页同步：storage 事件 =====
   FAVS / RECENT 各自只在脚本求值时读一次盘，别的标签页改了盘，这里重读一遍 + 重画，
   星星才不会一边亮一边不亮。storage 事件只在**其它**标签页触发（写的那一页不会收到），
   所以在这里重读盘不会自激。
   注意：这层只解决「显示不同步」，**不解决数据丢失**——写盘路径自己改成读-改-写
   （见上方 favsMutate），两件事各管一头。 */
if (typeof window !== 'undefined' && window.addEventListener) {
  window.addEventListener('storage', e => {
    if (!e || !e.key) return;
    if (e.key === 'pal.favs') {
      FAVS = parseFavs(store.get('pal.favs', []));
      /* 重画当前视图：色板卡 / 单色 chip 上的 ★ 是在**渲染时**按 FAVS 落的，
         不重画就还是旧状态（另一页收藏了，这页的 ☆ 不亮）。
         keepPreview：重画不该把用户正在看的预览换掉。 */
      if (typeof renderCurrentType === 'function') renderCurrentType({ keepPreview: true });
      else if (rendered.fav) renderFavs();
    } else if (e.key === 'pal.recent') {
      RECENT = parseRecent(store.get('pal.recent', []));
      renderRecent();
    }
  });
}
