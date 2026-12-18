#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sw.js 的行为体检（离线缓存的失败路径）。

**为什么需要它**：sw.js 里有两处「失败了就整站打不开」的路，
而它们都不会在正常网络下显形，CI 里也没有别的检查盯着：

① **写缓存失败会连累这次网络响应**。
   链条是 ``fetch(...).then(async resp => { ...; await c.put(...); return resp; })
   .catch(() => null)``：c.put 抛错（浏览器存储配额满 / 响应是 206 部分响应 /
   Vary:* / clone 失败）会让整个 then 回调 reject，末尾那句 ``.catch(() => null)``
   于是把 network 变成 null；而 respondWith 里是
   ``const resp = await network; if (resp) return resp;`` ——
   拿不到响应就直接落到 Response.error()：
   **网络明明是好的，只因为缓存没写成，整站资源全部加载失败。**
   配额满是常见情形（用户浏览器存储写满），后果是站点直接打不开。

② **预缓存清单里少了某个文件** → install 阶段整体失败 → SW 永不激活 →
   离线能力彻底失效。这个 install 阶段已经改用 allSettled 逐条兜底，
   本检查顺带守住它没被改回去。

**怎么测**：不重写一遍 sw.js 的逻辑（重写就是「另写一份，
两边一起漂」的老毛病），而是**把真的 sw.js 拿进 node 里跑**：
用 vm 造一套假的浏览器 API（self / caches / fetch / Response），
把 sw.js 原样求值一遍，然后驱动它注册出来的 fetch 事件处理器。
测的是**发布出去的那份代码**，不是一份仿制品。

判据（每条都是「具体输入 → 具体结果」，不是恒真断言）：
  A. 正常路径：缓存写成功 → 页面拿到网络响应。
  B. 写缓存抛错（配额满）→ 页面**仍然**拿到网络响应（不是 Response.error()）。
  C. 响应是 206（Range 请求的部分响应）→ 不写缓存，但响应照常返回。
  D. 网络失败 + 导航请求 → 回落到缓存里的 index.html。
  E. 网络失败 + 非导航请求 → Response.error()（不返回 HTML 冒充样式表）。
  F. install 阶段：预缓存清单里缺一个文件 → install **不失败**（allSettled 兜底）。

用法：
    python tools/check_sw.py            # 缺 node 即不通过（CI 口径）
    python tools/check_sw.py --allow-no-node   # 本机没装 node 时放行（CI 里不许）
"""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

# Windows 的控制台默认是 GBK，输出 ✓ / ✗ 会抛 UnicodeEncodeError。
# 与 tools/ 下其它脚本同一口径：把 stdout 换成 UTF-8。
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parent.parent
SW = ROOT / "sw.js"

# ---- node 里跑的那套假浏览器：把 sw.js 原样求值，驱动它注册出来的事件处理器 ----
HARNESS = r"""
const fs = require('fs');
const vm = require('vm');
const path = require('path');

const SW_PATH = process.argv[2];
const src = fs.readFileSync(SW_PATH, 'utf8');

/* 假响应：够 sw.js 用（ok / type / status / clone） */
function makeResp(opts) {
  const r = {
    ok: opts.ok !== undefined ? opts.ok : true,
    type: opts.type || 'basic',
    status: opts.status || 200,
    body: opts.body || 'BODY',
    clone() { return makeResp(opts); },
  };
  return r;
}

const ERR = Symbol('Response.error()');

/* 造一套假浏览器 API。opts 控制这一次测试的场景。 */
function makeEnv(opts) {
  const listeners = {};
  const putCalls = [];
  const cache = {
    async put(req, resp) {
      putCalls.push({ key: String(req && req.url), status: resp && resp.status });
      if (opts.putThrows) throw new Error('QuotaExceededError: 配额满');
    },
    async match(req) {
      const key = String(req && req.url !== undefined ? req.url : req);
      if (opts.cachedIndex && key.indexOf('index.html') >= 0) return makeResp({ body: 'CACHED_INDEX' });
      return undefined;
    },
    async add(u) { if (opts.addThrows) throw new Error('404 ' + u); },
  };
  const caches = {
    async open() { return cache; },
    async keys() { return []; },
    async delete() { return true; },
  };
  const self = {
    addEventListener(type, fn) { (listeners[type] = listeners[type] || []).push(fn); },
    async skipWaiting() {},
    clients: { async claim() {} },
    location: { origin: 'https://example.test' },
  };
  const fetchImpl = async () => {
    if (opts.fetchFails) throw new Error('network down');
    return makeResp({ status: opts.status || 200, body: 'NET' });
  };
  const ctx = {
    self, caches, fetch: fetchImpl, console,
    URL, Promise, Response: { error: () => ERR },
    setTimeout, clearTimeout,
  };
  ctx.globalThis = ctx;
  vm.createContext(ctx);
  vm.runInContext(src, ctx, { filename: SW_PATH });
  return { listeners, putCalls, cache };
}

/* 造一个假的 fetch 事件，驱动 sw.js 的处理器，取回 respondWith 拿到的响应 */
async function runFetch(env, reqOpts) {
  const req = {
    method: 'GET',
    url: reqOpts.url,
    mode: reqOpts.mode || 'no-cors',
  };
  let responded = null;
  let respondedCalled = false;
  const e = {
    request: req,
    waitUntil(p) { if (p && p.catch) p.catch(() => {}); },
    respondWith(p) { respondedCalled = true; responded = p; },
  };
  const handlers = env.listeners['fetch'] || [];
  for (const h of handlers) h(e);
  if (!respondedCalled) return { skipped: true, value: undefined };
  const value = await responded;
  return { skipped: false, value };
}

function describe(v) {
  if (v === ERR) return 'Response.error()';
  if (v === undefined) return 'undefined';
  if (v && v.body) return 'body=' + v.body;
  return String(v);
}

const results = [];
function rec(name, ok, detail) { results.push({ name, ok, detail }); }

/* A. 正常路径 */
(async () => {
{
  const env = makeEnv({});
  const r = await runFetch(env, { url: 'https://example.test/assets/css/base.css' });
  rec('A 正常路径返回网络响应', !r.skipped && r.value && r.value.body === 'NET', describe(r.value));
  rec('A2 正常路径写了缓存', env.putCalls.length === 1, 'put 调用 ' + env.putCalls.length + ' 次');
}

/* B. 写缓存抛错（配额满）—— 页面仍必须拿到网络响应 */
{
  const env = makeEnv({ putThrows: true });
  const r = await runFetch(env, { url: 'https://example.test/assets/css/base.css' });
  rec('B 写缓存失败仍返回网络响应', !r.skipped && r.value && r.value.body === 'NET',
      describe(r.value) + '（修复前这里是 Response.error()：整站资源全部失败）');
}

/* B2. 写缓存抛错 + 网络也失败 → 回落到缓存里的 index.html（导航请求） */
{
  const env = makeEnv({ putThrows: true, fetchFails: true, cachedIndex: true });
  const r = await runFetch(env, { url: 'https://example.test/', mode: 'navigate' });
  rec('B2 网络失败时回落缓存的 index.html', !r.skipped && r.value && r.value.body === 'CACHED_INDEX',
      describe(r.value));
}

/* C. 206 部分响应：不写缓存，但响应照常返回 */
{
  const env = makeEnv({ status: 206 });
  const r = await runFetch(env, { url: 'https://example.test/icons/icon-192.png' });
  rec('C 206 响应照常返回', !r.skipped && r.value && r.value.body === 'NET', describe(r.value));
  rec('C2 206 响应不写缓存', env.putCalls.length === 0, 'put 调用 ' + env.putCalls.length + ' 次');
}

/* D. 网络失败 + 导航请求 → 回落缓存 */
{
  const env = makeEnv({ fetchFails: true, cachedIndex: true });
  const r = await runFetch(env, { url: 'https://example.test/', mode: 'navigate' });
  rec('D 离线时导航回落 index.html', !r.skipped && r.value && r.value.body === 'CACHED_INDEX',
      describe(r.value));
}

/* E. 网络失败 + 非导航请求 → Response.error()（不拿 HTML 冒充样式表） */
{
  const env = makeEnv({ fetchFails: true });
  const r = await runFetch(env, { url: 'https://example.test/assets/css/base.css' });
  rec('E 离线时非导航请求报真实错误', !r.skipped && r.value === ERR, describe(r.value));
}

/* F. install 阶段：某个文件缺失不能让整体 install 失败 */
{
  const env = makeEnv({ addThrows: true });
  let installFailed = false;
  const p = new Promise(async (resolve) => {
    for (const h of (env.listeners['install'] || [])) {
      const e = { waitUntil(pr) { pr.then(resolve, () => { installFailed = true; resolve(); }); } };
      h(e);
    }
  });
  await p;
  rec('F 预缓存缺文件不致 install 失败', !installFailed, installFailed ? 'install 失败了' : 'install 通过');
}

/* 还要验一件事：真的 sw.js 里「响应丢了」那条路已经不存在了。
   直接读源码确认写盘被关在 try 里（源码级复查，防止有人把 try 删了）。 */
{
  const hasTry = /catch\s*\(\s*err\s*\)\s*\{[\s\S]{0,400}?c\.put\(/.test(src)
             || /try\s*\{[\s\S]{0,400}?c\.put\([\s\S]{0,400}?\}\s*catch/.test(src);
  rec('F2 源码里写盘被 try 包住', hasTry, hasTry ? '找到 try/catch' : '没找到——写盘不在 try 里');
}

process.stdout.write(JSON.stringify(results));
})();
"""


def main() -> int:
    ap = argparse.ArgumentParser(description="sw.js 行为体检")
    ap.add_argument("--allow-no-node", action="store_true",
                    help="本机没装 node 时放行（CI 里不许用这个开关）")
    args = ap.parse_args()

    if not SW.exists():
        print(f"✗ 找不到 {SW}")
        return 1

    try:
        subprocess.run(["node", "--version"], capture_output=True, check=True)
    except Exception:
        if args.allow_no_node:
            print("· 本机没有 node，跳过 sw.js 体检（--allow-no-node）")
            return 0
        print("✗ 缺 node：sw.js 体检跑不了（判定为不通过）。")
        print("  装一个 node，或加 --allow-no-node 放行（CI 里不许）。")
        return 1

    with tempfile.TemporaryDirectory() as td:
        harness = Path(td) / "sw_harness.cjs"
        harness.write_text(HARNESS, encoding="utf-8")
        try:
            r = subprocess.run(
                ["node", str(harness), str(SW)],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=120,
            )
        except subprocess.TimeoutExpired:
            print("✗ node 跑 sw.js 体检超时（120s）")
            return 1

    if r.returncode != 0:
        print("✗ sw.js 体检的 node 跑挂了：")
        print(r.stdout[-2000:] if r.stdout else "")
        print(r.stderr[-2000:] if r.stderr else "")
        return 1

    try:
        results = json.loads(r.stdout)
    except Exception as exc:
        print(f"✗ 解析 node 的输出失败：{exc}")
        print(r.stdout[:2000])
        return 1

    if not results:
        print("✗ sw.js 体检一条判据都没跑到（体检本身失效了）")
        return 1

    bad = [x for x in results if not x["ok"]]
    for x in results:
        print(("✓ " if x["ok"] else "✗ ") + x["name"] + ("" if x["ok"] else "  —— " + x["detail"]))
    if bad:
        print(f"\n✗ {len(bad)} 条判据不通过")
        return 1
    print(f"\n全部通过：sw.js 的 {len(results)} 条行为判据")
    return 0


if __name__ == "__main__":
    sys.exit(main())
