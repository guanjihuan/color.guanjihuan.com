/* PWA：https / localhost 下注册离线缓存；file:// 双击打开时静默跳过。独立成文件便于统一缓存 */
if ('serviceWorker' in navigator && (location.protocol === 'https:' || location.hostname === 'localhost' || location.hostname === '127.0.0.1')) {
  /* 注册时机：load 事件**可能已经过去了**（脚本被异步注入 / 页面从 bfcache 恢复 /
     加载很慢时脚本在 load 之后才执行）——那样 addEventListener('load') 永远不会触发，
     service worker 静默地没注册，离线能力没了且没有任何提示。
     readyState 已经是 complete 时直接注册，否则等 load。 */
  const reg = () => navigator.serviceWorker.register('sw.js').catch(() => {});
  if (document.readyState === 'complete') reg();
  else addEventListener('load', reg, { once: true });
}
