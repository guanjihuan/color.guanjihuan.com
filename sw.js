/* GUAN 学术配色指南 — service worker（stale-while-revalidate 离线缓存）
 * 更新方式：改 CACHE_VERSION 后旧缓存在 activate 阶段自动清理；
 * 而日常改 CSS / JS 时不必改版本号——下次打开页面，
 * 命中缓存的同时会在后台重新拉一份并写回缓存（见 fetch 处理器的 stale-while-revalidate），
 * 用户再刷新一次就拿到新资源。 */
const CACHE_VERSION = 'v4.45.0';
/* 缓存名带站点前缀：activate 阶段只清「自己前缀 + 非当前版本」的那几个。
   判据不能是 caches.keys().filter(k => k !== CACHE_VERSION)——那会把**同源**所有
   其它缓存一并删了（同一域名下别的路径若也注册了 SW，它的缓存会被这里误伤）。 */
const CACHE_PREFIX = 'academic-palette-';
const CACHE_NAME = CACHE_PREFIX + CACHE_VERSION;
const PRECACHE = [
  /* ⚠ 不要放 './'：目录没有索引页时它会 404，而 cache.addAll 是**全有全无**——
     一个条目失败整个 Promise reject → install 失败 → SW 永不激活、离线能力
     彻底失效，且用户毫无提示。'./index.html' 已在清单里，够用了。
     （现在 install 改用 allSettled 逐条兜底，见下。） */
  './index.html',
  './data.js',
  './manifest.webmanifest',
  './favicon.ico',
  './icons/icon-192.png',
  './icons/icon-512.png',
  './icons/icon-192-maskable.png',
  './icons/icon-512-maskable.png',
  './icons/icon-512-monochrome.png',
  './icons/apple-touch-icon.png',
  // 样式与脚本拆分为多文件（仍是零构建，直接引用），全部纳入离线缓存
  './assets/css/tokens.css',
  './assets/css/base.css',
  './assets/css/layout.css',
  './assets/css/components.css',
  './assets/css/pages.css',
  './assets/css/print.css',
  './assets/js/01-color-science.js',
  './assets/js/02-store.js',
  './assets/js/03-clipboard.js',
  './assets/js/04-codegen.js',
  './assets/js/05-preview.js',
  './assets/js/06-palettes.js',
  './assets/js/07-collections.js',
  './assets/js/08-overlays.js',
  './assets/js/09-shell.js',
  './assets/js/pwa.js',
];

self.addEventListener('install', e => {
  /* 逐条 add、逐条兜底：一个文件缺失（或某台机器上目录索引不存在）
     不再让整个安装失败——离线能力「有缺口」远好过「完全没有」。
     缺哪几条在控制台留一行，便于发现。 */
  e.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    const results = await Promise.allSettled(PRECACHE.map(u => cache.add(u)));
    const failed = results.map((r, i) => (r.status === 'rejected' ? PRECACHE[i] : null)).filter(Boolean);
    if (failed.length) console.warn('[sw] 预缓存失败（不影响已缓存的部分）：', failed.join(', '));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', e => {
  e.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.map(k => {
      /* 只清自己的缓存：带前缀且非当前版本；另外清一次本站的无前缀缓存名。
         ⚠ 判据是**形状**（v主.次.修订），不是 `k === CACHE_VERSION`：
         无前缀的缓存名就是版本号本身（v4.27.0 / v4.22.0 …），
         与当前版本号字符串**永远不相等**——只比字符串的话，
         用户机器上的无前缀缓存永远删不掉（越攒越多）。
         按形状匹配才能真正清掉它们，也不会误伤同源其它站点的缓存。 */
      if (k === CACHE_NAME) return null;
      /* 那条正则只清**本站的历史版本号**（v4.x）：/^v4\.\d+\.\d+$/。
         凡是用 /^v\d+\.\d+\.\d+$/ 的话，同源上形如 v1.2.3 的缓存
         （同一域名下别的路径注册的另一个应用）都会被删掉，
         每次本站部署都顺手清一次别人的缓存。
         本站的无前缀缓存名就是版本号本身（v4.0.0 … v4.27.x，都是 v4 开头），
         按 v4 收窄既能清干净自己的历史缓存，又碰不到别人的。 */
      if (k.startsWith(CACHE_PREFIX) || /^v4\.\d+\.\d+$/.test(k)) return caches.delete(k);
      return null;
    }));
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET') return;
  const url = new URL(e.request.url);
  if (url.origin !== self.location.origin) return;   // 只缓存同源
  /* 导航请求与 index.html 都按「忽略查询串」匹配：
     本站用 hash 路由，查询串不影响资源本身。 */
  const navLike = e.request.mode === 'navigate'
    || url.pathname.endsWith('index.html') || url.pathname === '/';

  /* stale-while-revalidate：无论命中与否都发起一次网络请求。
     命中时先返回缓存（快），网络回来的新版本写回缓存，
     下次打开就是新的——不必 bump 版本号也能把改动推给用户。 */
  const network = fetch(e.request).then(async resp => {
    /* 写缓存**单独兜住**——写失败只是少一层离线缓存，绝不能把这次网络响应一起丢掉。
       c.put 与 resp 若在同一条链上：c.put 抛错（配额满 / 206 部分响应 /
       Vary:* / clone 失败）会让整个 then 回调 reject，末尾 `.catch(() => null)`
       于是把 network 变成 null，respondWith 里 `if (resp) return resp` 拿不到响应，
       直接落到 Response.error()：**网络明明是好的，只因为缓存没写成，整站资源全失败。**
       所以写盘关进自己的 try：抛错只记一行日志，响应照常发给页面。 */
    if (resp && resp.ok && resp.type !== 'opaque' && resp.status !== 206) {
      try {
        const copy = resp.clone();
        const c = await caches.open(CACHE_NAME);
        await c.put(e.request, copy);
      } catch (err) {
        /* 206（Range 请求的部分响应）Cache API 拒收；配额满也会抛。
           两种都不该影响本次响应——离线能力打个缺口远好过整站打不开。 */
        console.warn('[sw] 缓存写入失败（响应仍照常返回）：', err);
      }
    }
    return resp;
  }).catch(() => null);

  /* ⚠ 必须**同步**把后台更新挂到 event.waitUntil：waitUntil 只能在事件
     仍处于活动状态时调用（放在 respondWith 的 promise 里属于事后调用，
     各家实现会抛 InvalidStateError）。不挂的话 respondWith 一返回，
     浏览器就可能终止 SW，这个 promise 被连带丢弃——
     「改了 CSS 却没生效」的老问题原样复发（Chrome 多半能撑住，但那是运气）。 */
  e.waitUntil(network.catch(() => {}));

  e.respondWith((async () => {
    /* 只在本 SW 自己的缓存里找：caches.match 是**全局**的，
       会跨 Service Worker 命中同源其它缓存；写回用的是 CACHE_NAME，
       读也该用同一个缓存实例。 */
    const cache = await caches.open(CACHE_NAME);
    /* 导航请求（HTML 文档）走**网络优先**，资源请求仍旧 stale-while-revalidate：
       SWR 是「先给旧的、后台再更新」，而已安装的应用从桌面图标启动没有
       「再刷新一次」这个动作——每次打开看到的都是上一次部署的 HTML。
       文档很小（48KB）又是「这次部署新不新」的入口，让它等一次网络最划算；
       资源（近 1MB）仍旧走 SWR。⚠ 代价：新 HTML + 旧资源的混搭只出现在
       部署后的第一次打开；离线时照旧回落到缓存里的 index.html（下面那条）。 */
    if (navLike) {
      const resp = await network;
      if (resp) return resp;
      /* 离线兜底只对**导航请求**返回 index.html——非导航请求直接失败，
         让浏览器给出「资源加载失败」的真实原因。若所有失败都拿 HTML 顶上，
         一个 CSS 加载失败会拿到一份 HTML，浏览器把它当样式表解析，
         报出一堆看不懂的语法错，真正的错误现场反而被掩盖了。 */
      const fallback = await cache.match('./index.html', { ignoreSearch: true });
      if (fallback) return fallback;
      return Response.error();
    }
    const cached = await cache.match(e.request, { ignoreSearch: navLike });
    if (cached) return cached;
    const resp = await network;
    if (resp) return resp;
    return Response.error();
  })());
});
