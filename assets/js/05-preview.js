/* 预览与案例面板：预览形态状态机(setPreview/previewCharts/syncSelection)、
   per-card 示意图(demoSvg)、色对检测(pairPairs/cvdAudit)、updateCase 渲染主链、
   面板底部体检区(renderVisInfo)、面板折叠 / 代码抽屉交互 */
/* ===== 预览状态：palette / ramp / cmap =====
   预览面板是全站唯一的预览出口：palette = 精选 / 收藏 / 取色的色板，
   ramp = 由该色派生的明度阶，cmap = 渐变色页的 colormap。
   state.preview = { kind, name, colors:[hex…], hex? } */
function defaultPreview() {
  const p = DATA.curated[0];
  /* 归一在入口做（见 setPreview 的说明）：currentPreview 是 setPreview 的下游，
     走 setPreview 会回调 updateCase 造成递归，直接按同一口径归一即可。 */
  return { kind: 'palette', name: p.name, colors: normHexes(p.colors) };
}
function currentPreview() {
  if (!state.preview) state.preview = defaultPreview();
  return state.preview;
}
/* 切换预览。palette 形态顺带把 state.selName 镜像过去（精选页高亮 + hash 的 pal= 参数）；
   ramp / cmap 没有"选中的色板"，selName 置空，避免精选页误高亮。colors 在这里归一成纯
   HEX 数组——预览色值形态的唯一入口，下游一律按字符串处理。 */
function setPreview(pv) {
  const hexes = normHexes(pv.colors);
  state.preview = Object.assign({}, pv, { colors: hexes });
  state.selName = pv.kind === 'palette' ? pv.name : null;
  syncSelection();
  updateCase();
  revealCaseChart();
  /* 预览换了对象，hash 里的 pal= / cm= 也要跟着换；push: true —— 点卡片换预览
     也算「换了一屏」，留一条历史，后退能回到上一个预览对象。 */
  writeHash({ push: true });
}
/* 换预览对象后把面板滚回能看见图的位置：面板内 .case 是独立滚动容器，用户滚到
   代码块时再点下一张卡片，新图整个在可视区外，看上去像"点击没反应"。只在图已经
   滚出可视区时回到顶部，用户本来就停在图上时不打断。 */
function revealCaseChart() {
  const cs = document.querySelector('.curSide .case');
  const fig = document.querySelector('.casefigs figure');
  if (!cs || !fig) return;
  const fr = fig.getBoundingClientRect(), cr = cs.getBoundingClientRect();
  if (fr.top < cr.top || fr.bottom > cr.bottom) cs.scrollTop = 0;
  /* 桌面面板是「图固定 + 代码区内部滚动」，.case 通常不滚动，
     但代码区自己可能停在上一份代码的中段——换预览对象就回到新代码开头 */
  const cb = $('#codeBody');
  if (cb) cb.scrollTop = 0;
}
/* 当前预览的主图类型：**只由用户决定**（用户选过就用他选的，否则默认折线）。
   按内容推导（色板自带 demo 图型 / 明度阶→柱状 / 色阶→热图）会让「图表类型」这个
   **控件**的选中态跟着配色自己跳：点一张自带 demo:'bar' 的色板，图型条自己从
   「折线」变成「柱状」——用户没碰它，控件却自己改了状态。
   控件的选中态只能因用户操作而变；配色自带的推荐图型降级成面板里的一行提示
   （见 demoTypeOf / #demoHint）：建议归建议，要不要用由用户点。 */
function previewCharts(pv) {
  const t = state.chartType;
  /* 白名单校验：state.chartType 可能来自 localStorage（用户可手改），
     不认的值一律回落折线，不能让未知图型名流进 demoSvg（画不出东西）。 */
  const primary = (t && DEMO_TYPES.includes(t)) ? t : 'line';
  return { primary };
}
/* 当前预览的**推荐**图型（只作提示，不决定主图）：
   色板取自带的 demo 字段，明度阶柱状、色阶热图。
   demo 要去**统一索引**里取，不能只看 DATA.curated：curated 只有 29 套策展色板，
   PAL_INDEX 里声明 demo:'bar' 的在 curated 里查不到 → 回落成 'line'，声明的图形
   类型被静默丢掉。PAL_INDEX 由 06-palettes.js 在加载后建好。
   'line' 是兜底值（库里的色板大多没有真推荐），不算推荐——不提示。 */
function demoTypeOf(pv) {
  if (!pv) return null;
  if (pv.kind === 'ramp') return 'bar';
  if (pv.kind === 'cmap') return 'heatmap';
  const p = DATA.curated.find(x => x.name === pv.name) ||
    (typeof PAL_INDEX !== 'undefined' ? PAL_INDEX.find(x => x.name === pv.name) : null);
  const d = p && p.demo;
  return (d && d !== 'line' && DEMO_TYPES.includes(d)) ? d : null;
}
/* 卡片高亮：palette 形态高亮色板卡，cmap 形态高亮色阶条
   （精选页与收藏页一起同步；单色明度阶不属于任何一张卡）。 */
function syncSelection() {
  const pv = state.preview;
  const nm = (pv && pv.kind === 'palette') ? pv.name : null;
  $$('.pal[data-sel]').forEach(x => {
    const on = !!nm && x.dataset.sel === nm;
    x.classList.toggle('on', on);
    x.setAttribute('aria-pressed', String(on));
  });
  const cmName = (pv && pv.kind === 'cmap') ? pv.name : null;
  $$('.cmb[data-cmap]').forEach(x => {
    const on = !!cmName && x.dataset.cmap === cmName;
    x.classList.toggle('on', on);
    if (on) x.setAttribute('aria-current', 'true');
    else x.removeAttribute('aria-current');
  });
}


/* ===== demo charts (per-card mini + case panel) ===== */
/* 确定性伪随机：同样的种子每次渲染结果一致 */
function mulberry32(seed) {
  return function() {
    seed |= 0; seed = seed + 0x6D2B79F5 | 0;
    let t = Math.imul(seed ^ seed >>> 15, 1 | seed);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}

/* ===== 系列区分编码：颜色之外的第二层线索 =====
   站内文案一路在说「务必叠线型 / 标记点，别让颜色承担全部区分负担」——预览自己
   得先做到，否则是「嘴上教人、图上没做」。折线用线型、散点用标记形状，两者都按
   系列序号 k % 4 轮换，图例画的也是**该系列真正的编码**。 */
function dashOf(k) {
  const m = k % 4;
  return m === 0 ? ''
       : m === 1 ? ' stroke-dasharray="5 3"'
       : m === 2 ? ' stroke-dasharray="1.5 2.5"'
                 : ' stroke-dasharray="7 2 1.5 2"';
}
/* 标记形状：圆 → 方 → 三角 → 菱形。尺寸按半径 r，视觉重量与圆点一致。 */
function markerSVG(k, x, y, r, fill, op) {
  const o = op === undefined ? 1 : op;
  const px = x.toFixed(1), py = y.toFixed(1);
  const attr = ' fill="' + fill + '" fill-opacity="' + o + '"';
  switch (k % 4) {
    case 1:
      return '<rect x="' + (x - r).toFixed(1) + '" y="' + (y - r).toFixed(1) +
             '" width="' + (r * 2).toFixed(1) + '" height="' + (r * 2).toFixed(1) + '"' + attr + '/>';
    case 2:
      return '<polygon points="' + px + ',' + (y - r * 1.25).toFixed(1) + ' ' +
             (x + r * 1.15).toFixed(1) + ',' + (y + r * 0.9).toFixed(1) + ' ' +
             (x - r * 1.15).toFixed(1) + ',' + (y + r * 0.9).toFixed(1) + '"' + attr + '/>';
    case 3:
      return '<polygon points="' + px + ',' + (y - r * 1.25).toFixed(1) + ' ' +
             (x + r * 1.25).toFixed(1) + ',' + py + ' ' + px + ',' + (y + r * 1.25).toFixed(1) + ' ' +
             (x - r * 1.25).toFixed(1) + ',' + py + '"' + attr + '/>';
    default:
      return '<circle cx="' + px + '" cy="' + py + '" r="' + r.toFixed(1) + '"' + attr + '/>';
  }
}

/* 图表取色：SVG 无法引用 CSS 变量，统一从 tokens.css 的 --chart-* 取值再解析成 sRGB。
   注意 getComputedStyle 给的是「指定值」，tokens.css 用 @supports 覆盖过 oklch()，
   直接当 hex 用会得到 NaN——走 cssColorToHex() 借 canvas 解析一遍。 */
const CHART_TOKENS = {};
function chartColors() {
  const read = n => tokenColor(n) || getComputedStyle(document.documentElement).getPropertyValue(n).trim();
  CHART_TOKENS.ink = read('--chart-ink');
  CHART_TOKENS.grid = read('--chart-grid');
  CHART_TOKENS.axis = read('--chart-axis');
  CHART_TOKENS.bg = read('--chart-bg');
  CHART_TOKENS.panel = read('--chart-panel');
  return CHART_TOKENS;
}

/* 画预览示意图。kind = 预览形态（palette / ramp / cmap）：热图按形态决定「插值」
   还是「就近取真实色」——定性色板插值会调出不存在的颜色。 */
function demoSvg(type, colors, name, kind) {
  // 容错：条目可能是 [label, hex] 形式（fun 系列 / 护眼色），统一取 HEX 再画图
  colors = normHexes(colors);
  const W = 330, H = 185;
  const tk = chartColors();
  const ink = tk.ink, grid = tk.grid, axis = tk.axis, bgFill = tk.bg, panel = tk.panel;
  let seed = 0;
  for (const ch of name) seed = (seed * 31 + ch.charCodeAt(0)) | 0;
  const rnd = mulberry32(seed);
  let s = '<rect width="' + W + '" height="' + H + '" fill="' + bgFill + '"/>';
  /* PNG 导出：根 svg 显式 fill="none"。SVG 的 fill 初始值是 black，内联在 HTML 里时
     折线继承页面的 fill:none 看着正常，但「⬇ PNG」把 SVG 序列化成独立文档再栅格化，
     继承链没了 → 折线被填成黑色。需要填充的元素都各自写了 fill 属性。 */
  const svgTag = 'viewBox="0 0 ' + W + ' ' + H + '" xmlns="http://www.w3.org/2000/svg" fill="none"';

  if (type === 'line' || type === 'scatter' || type === 'area' || !type) {
    const n = colors.length;
    /* 多系列图最多画 MAX_SERIES(8) 条——见 MAX_SERIES 处的理由。n 仍是色板的**全部**
       颜色数：图例的「+43」与图注的「色板 51 色」都按它算，读者知道还有多少色没画出来。 */
    const drawn = colors.slice(0, MAX_SERIES);
    const sn = drawn.length;
    // 论文式右列图例：标签 y1…yN 与 buildCode 的变量名一致；>8 项截断为 +n
    const hasLegend = n >= 2;
    const LGW = hasLegend ? 64 : 0;
    const ML = 34, MR = 8 + LGW, MT = 12, MB = 22;
    const pw = W - ML - MR, ph = H - MT - MB;
    const xs = Array.from({length: 9}, (_, i) => i * 0.5 - 2);
    const X = i => ML + i / (xs.length - 1) * pw;
    const Y = v => MT + (1 - v) * ph;
    for (let v = 0; v <= 1.0001; v += 0.25)
      s += '<line x1="' + ML + '" y1="' + Y(v) + '" x2="' + (W-MR) + '" y2="' + Y(v) + '" stroke="' + grid + '"/>';
    s += '<rect x="' + ML + '" y="' + MT + '" width="' + pw + '" height="' + ph + '" fill="none" stroke="' + axis + '" stroke-width="1"/>';
    // 轴刻度：x −2…2（整数位），y 0.25…1，主题自适应色
    for (let i = 0; i < xs.length; i += 2) {
      s += '<line x1="' + X(i) + '" y1="' + (MT+ph) + '" x2="' + X(i) + '" y2="' + (MT+ph+2.5) + '" stroke="' + axis + '" stroke-width="1"/>';
      s += '<text x="' + X(i) + '" y="' + (MT+ph+11) + '" font-size="7.5" fill="' + ink + '" text-anchor="middle">' + xs[i] + '</text>';
    }
    for (let v = 0.25; v <= 1.0001; v += 0.25)
      s += '<text x="' + (ML-4) + '" y="' + (Y(v)+2.5) + '" font-size="7.5" fill="' + ink + '" text-anchor="end">' + v + '</text>';
    if (hasLegend) {
      /* 图例列的必须是**画出来的那一批**（drawn = colors.slice(0, MAX_SERIES)）——
         写死 8 的话改了 MAX_SERIES，图例会列出比画出来的系列还多的条目。 */
      const shown = colors.slice(0, MAX_SERIES), extra = n - shown.length;
      const lgX = W - LGW + 12, lgTx = lgX + 16;
      shown.forEach((c, k) => {
        const ly = MT + 10 + k * 14;
        /* 图例画的必须是**该系列真正的区分编码**：散点用标记形状、折线用线型——
           图例是读者对照系列的唯一依据，不能一律画实线短杠。 */
        if (type === 'scatter') {
          s += markerSVG(k, lgX + 6, ly - 3, 3.2, c, 1);
        } else {
          s += '<line x1="' + lgX + '" y1="' + (ly-3) + '" x2="' + (lgX+12) + '" y2="' + (ly-3) +
               '" stroke="' + c + '" stroke-width="2.6"' +
               (type === 'line' || type === 'area' ? dashOf(k) : '') + '/>';
        }
        s += '<text x="' + lgTx + '" y="' + ly + '" font-size="8" fill="' + ink + '">y' + (k+1) + '</text>';
      });
      if (extra > 0) s += '<text x="' + lgTx + '" y="' + (MT + 10 + shown.length * 14) + '" font-size="8" fill="' + ink + '">+' + extra + '</text>';
    }
    // 面积图逐层叠加：先画最高的层、再画更低的层（低层压在上层之上）
    if (type === 'area') {
      /* drawn = 画出来的那些颜色（最多 MAX_SERIES 条）；areaPts = 每条线的顶点表。
         两个名字别混：这一块里的 series 指的是顶点表，外面的 series 指的是颜色，
         串了的话 polygon 的 fill 会拿到一个数组。 */
      const bases = drawn.map((c, k) => 0.14 + 0.62 * (1 - k / Math.max(sn - 1, 1)));
      const areaPts = drawn.map((c, k) => xs.map((x, i) => {
        const v = bases[k] + 0.11 * Math.sin((x + k * 1.7) * 1.4) + (rnd() - 0.5) * 0.08;
        return Math.min(Math.max(v, 0.03), 0.97);
      }));
      /* 各层都从基线(y=0)填充、由高到低依次画（低的压在高之上）：都从基线填会让最高
         那层盖住下面几层，等于少了一个颜色。填充不透明，保证显示的是色板原色。 */
      for (let k = 0; k < sn; k++) {
        const pts = xs.map((x, i) => X(i).toFixed(1) + ',' + Y(areaPts[k][i]).toFixed(1)).join(' ');
        s += '<polygon points="' + ML + ',' + (MT + ph) + ' ' + pts + ' ' + (W-MR) + ',' + (MT + ph) +
          '" fill="' + drawn[k] + '"/>';
        /* 面积图的轮廓线也要带线型：各层互相叠着，颜色之外没有别的线索，
           而折线与散点都有第二层编码（线型 / 标记形状）。 */
        s += '<polyline points="' + pts + '" stroke="' + drawn[k] + '" stroke-width="1.4" fill="none"' +
          dashOf(k) + '/>';
      }
    } else drawn.forEach((c, k) => {
      const base = 0.25 + 0.6 * (1 - k / Math.max(sn - 1, 1));
      if (type === 'scatter') {
        let pts = '';
        for (let i = 0; i < 18; i++) {
          /* 横向抖动会溢出坐标框——夹进绘图区 */
          const x = Math.min(W - MR, Math.max(ML, X(i % xs.length) + (rnd() - 0.5) * 9));
          const y = Y(Math.min(Math.max(base + (rnd() - 0.5) * 0.34, 0.04), 0.96));
          /* 标记形状按系列轮换（圆/方/三角/菱形）——散点图尤其依赖位置与形状区分，
             全是圆点时，色觉障碍用户看到的只是一堆同形点。 */
          pts += markerSVG(k, x, y, 3, c, 0.85);
        }
        s += pts;
      } else {
        const pts = xs.map((x, i) => {
          const v = base + 0.13 * Math.sin((x + k * 1.7) * 1.4) + (rnd() - 0.5) * 0.10;
          return X(i).toFixed(1) + ',' + Y(Math.min(Math.max(v, 0.04), 0.96)).toFixed(1);
        }).join(' ');
        s += '<polyline points="' + pts + '" stroke="' + c + '" stroke-width="1.8" fill="none"' + dashOf(k) + '/>';
        const arr = pts.split(' ');
        /* 每个顶点一个圆点：pts 已是 "x,y" 字符串的列表（9 个顶点），按顶点逐个画，
           别按坐标数组的步长隔点画——那样折线的采样点会隔一个缺一个。 */
        for (let i = 0; i < arr.length; i++) {
          const p = arr[i].split(',');
          s += '<circle cx="' + p[0] + '" cy="' + p[1] + '" r="2" fill="' + c + '"/>';
        }
      }
    });
  }

  if (type === 'bar') {
    const n = colors.length;
    const hasLegend = n >= 2;
    const LGW = hasLegend ? 64 : 0;
    const ML = 34, MR = 8 + LGW, MT = 12, MB = 22;
    const pw = W - ML - MR, ph = H - MT - MB;
    const groups = 6, per = n;
    const bw = pw / groups * 0.78 / per;
    const Y = v => MT + (1 - v) * ph;
    for (let v = 0; v <= 1.0001; v += 0.25)
      s += '<line x1="' + ML + '" y1="' + Y(v) + '" x2="' + (W-MR) + '" y2="' + Y(v) + '" stroke="' + grid + '"/>';
    s += '<rect x="' + ML + '" y="' + MT + '" width="' + pw + '" height="' + ph + '" fill="none" stroke="' + axis + '" stroke-width="1"/>';
    for (let v = 0.25; v <= 1.0001; v += 0.25)
      s += '<text x="' + (ML-4) + '" y="' + (Y(v)+2.5) + '" font-size="7.5" fill="' + ink + '" text-anchor="end">' + v + '</text>';
    for (let g = 0; g < groups; g++) {
      colors.forEach((c, k) => {
        const v = 0.22 + rnd() * 0.68;
        const x = ML + (g + 0.11 + k * 0.78 / per) * (pw / groups);
        s += '<rect x="' + x.toFixed(1) + '" y="' + Y(v).toFixed(1) + '" width="' + bw.toFixed(1) + '" height="' + (v * ph).toFixed(1) + '" fill="' + c + '"/>';
      });
      // 组标签 g1…g6
      s += '<text x="' + (ML + (g + 0.5) * (pw / groups)).toFixed(1) + '" y="' + (MT+ph+11) + '" font-size="7.5" fill="' + ink + '" text-anchor="middle">g' + (g+1) + '</text>';
    }
    if (hasLegend) {
      /* 柱状图画出**全部**颜色（每一色都占一块位置），只有图例列前 LEGEND_MAX 项 + 「+n」。 */
      const shown = colors.slice(0, LEGEND_MAX), extra = n - shown.length;
      const lgX = W - LGW + 12, lgTx = lgX + 16;
      shown.forEach((c, k) => {
        const ly = MT + 10 + k * 14;
        s += '<rect x="' + lgX + '" y="' + (ly-7) + '" width="9" height="9" rx="2" fill="' + c + '"/>';
        s += '<text x="' + lgTx + '" y="' + ly + '" font-size="8" fill="' + ink + '">y' + (k+1) + '</text>';
      });
      if (extra > 0) s += '<text x="' + lgTx + '" y="' + (MT + 10 + shown.length * 14) + '" font-size="8" fill="' + ink + '">+' + extra + '</text>';
    }
  }

  if (type === 'pie') {
    // 环形图：百分比标注、起笔固定（种子随机只影响数据），黑细描边保证灰度下也可辨
    /* 扇区最多 LEGEND_MAX 块：多于 8 块就读不出来（截掉的以「+n」标出，见下）。 */
    const n = Math.min(colors.length, LEGEND_MAX);
    /* 权重只抽一次：total 与 frac 各自抽 rnd() 时两组随机数不相等，各扇区比例之和
       ≠ 1，圆环顶部会凭空缺一块。先抽权重再归一。 */
    const wts = colors.slice(0, n).map(() => 0.6 + rnd() * 1.6);
    const total = wts.reduce((a, v) => a + v, 0);
    const CX = W * 0.38, CY = H / 2 - 4, R = Math.min(W, H) * 0.335, r0 = R * 0.55;
    let a0 = -Math.PI / 2;
    const lgX = W * 0.68, lgY = CY - (n - 1) * 9;
    /* 单色特例：整圆 = 一段 360° 的弧，SVG 对「起点 = 终点」的弧直接不画
       （零长度弧按规范丢弃）——单色饼图会渲染成一块空白。
       只有画两个 180° 半圆才能拼出整圆（导入收藏可自带 1 色的临时色板）。 */
    if (n === 1) {
      const c = colors[0];
      const xi1 = CX + r0 * Math.cos(-Math.PI / 2), yi1 = CY + r0 * Math.sin(-Math.PI / 2);
      /* 两个半环各接一个**自己那一侧**的内点：右半环接 (CX+r0, CY)，左半环接
         (CX-r0, CY)。共用右边的内点时左半环的直线段连到了右侧，内弧（sweep=1、
         large-arc=0）端点对不上，浏览器会**放大半径去凑**，左半就不是半环。 */
      const xi2r = CX + r0, xi2l = CX - r0, yi2 = CY;
      s += '<path d="M' + CX + ' ' + (CY - R) +
        ' A' + R.toFixed(1) + ' ' + R.toFixed(1) + ' 0 0 1 ' + CX + ' ' + (CY + R).toFixed(1) +
        ' L' + xi2r.toFixed(1) + ' ' + yi2.toFixed(1) +
        ' A' + r0.toFixed(1) + ' ' + r0.toFixed(1) + ' 0 0 0 ' + xi1.toFixed(1) + ' ' + yi1.toFixed(1) +
        ' Z" fill="' + c + '" stroke="' + panel + '" stroke-width="1.5"/>';
      s += '<path d="M' + CX + ' ' + (CY - R) +
        ' A' + R.toFixed(1) + ' ' + R.toFixed(1) + ' 0 0 0 ' + CX + ' ' + (CY + R).toFixed(1) +
        ' L' + xi2l.toFixed(1) + ' ' + yi2.toFixed(1) +
        ' A' + r0.toFixed(1) + ' ' + r0.toFixed(1) + ' 0 0 1 ' + xi1.toFixed(1) + ' ' + yi1.toFixed(1) +
        ' Z" fill="' + c + '" stroke="' + panel + '" stroke-width="1.5"/>';
      s += '<rect x="' + lgX.toFixed(1) + '" y="' + (lgY - 7).toFixed(1) + '" width="9" height="9" rx="2" fill="' + c + '"/>';
      s += '<text x="' + (lgX + 14).toFixed(1) + '" y="' + (lgY + 1.5).toFixed(1) + '" font-size="8.5" fill="' + ink + '">y1 100%</text>';
    } else colors.slice(0, n).forEach((c, k) => {
      const frac = wts[k] / total;
      const a1 = a0 + frac * Math.PI * 2;
      const large = frac > 0.5 ? 1 : 0;
      const x0 = CX + R * Math.cos(a0), y0 = CY + R * Math.sin(a0);
      const x1 = CX + R * Math.cos(a1), y1 = CY + R * Math.sin(a1);
      const xi1 = CX + r0 * Math.cos(a1), yi1 = CY + r0 * Math.sin(a1);
      const xi0 = CX + r0 * Math.cos(a0), yi0 = CY + r0 * Math.sin(a0);
      s += '<path d="M' + x0.toFixed(1) + ' ' + y0.toFixed(1) +
        ' A' + R.toFixed(1) + ' ' + R.toFixed(1) + ' 0 ' + large + ' 1 ' + x1.toFixed(1) + ' ' + y1.toFixed(1) +
        ' L' + xi1.toFixed(1) + ' ' + yi1.toFixed(1) +
        ' A' + r0.toFixed(1) + ' ' + r0.toFixed(1) + ' 0 ' + large + ' 0 ' + xi0.toFixed(1) + ' ' + yi0.toFixed(1) +
        ' Z" fill="' + c + '" stroke="' + panel + '" stroke-width="1.5"/>';
      // 图例（右侧，逐项）：y1…yN 与代码变量名一致，附百分比
      const ly = lgY + k * 18;
      s += '<rect x="' + lgX.toFixed(1) + '" y="' + (ly - 7).toFixed(1) + '" width="9" height="9" rx="2" fill="' + c + '"/>';
      s += '<text x="' + (lgX + 14).toFixed(1) + '" y="' + (ly + 1.5).toFixed(1) + '" font-size="8.5" fill="' + ink + '">y' + (k+1) + ' ' +
        Math.round(frac * 100) + '%</text>';
      a0 = a1;
    });
    /* >8 色截断提示：折线 / 柱状图例都带「+n」，饼图也要带——10 色色板只画前 8 扇区
       且占比归一到 100%，看着像这块色板只有 8 色，而复制的代码仍是全量。 */
    const pieExtra = colors.length - n;
    if (pieExtra > 0) {
      s += '<text x="' + (lgX + 14).toFixed(1) + '" y="' + (lgY + n * 18) + '" font-size="8.5" fill="' + ink + '">+' + pieExtra + '</text>';
    }
  }

  if (type === 'heatmap') {
    const L = 10, T = 10;
    const cw = (W - L * 2) / 12, ch = (H - T * 2 - 16) / 7;   // 底部留 16px 给色标条，避免遮挡
    const lerp = (a, b, t) => a.map((v, i) => Math.round(v + (b[i] - v) * t));
    const stops = colors.map(hexToRgb);
    /* 单色 / 少于两档时补一个端点，避免 stops[i+1] 越界。panel 是 --chart-panel
       解析出的 sRGB 值。注意：hexToRgb 对非法串返回「NaN 数组」——truthy，
       `|| 兜底` 永不触发，必须逐个验证是有限数才采用，否则补进来的端点本身就是坏的。 */
    if (stops.length < 2) {
      const pb = hexToRgb(panel);
      const end = pb && pb.every(Number.isFinite) ? pb : [255, 255, 255];
      /* 补到**两档**为止：一个色都没有时 stops 是空的，只补一个仍是 1 档，
         下面 lerp(stops[i], stops[i+1]) 会读到 undefined → a.map 抛错，
         整个预览面板打空。 */
      while (stops.length < 2) stops.push(end);
    }
    /* 定性色板（kind==='palette'）不插值——插值会调出色板里根本没有的浑浊色，与
       「预览里每个颜色都必须真实存在于色板」相悖；改为就近取真实颜色（Lab ΔE76），
       色标条也画成离散色块。注意：不按 colors.length >= 2 开关，1 色的色板也一律离散。 */
    const discrete = (kind === 'palette');
    const palLabs = discrete ? colors.map(hexToLab) : null;
    const rgbHex = rgb => '#' + rgb.map(v =>
      Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0')).join('');
    const nearestPal = rgb => {
      const lab = hexToLab(rgbHex(rgb));
      let bi = 0, bd = Infinity;
      for (let i = 0; i < palLabs.length; i++) {
        const dL = lab[0] - palLabs[i][0], da = lab[1] - palLabs[i][1], db = lab[2] - palLabs[i][2];
        const d = dL * dL + da * da + db * db;
        if (d < bd) { bd = d; bi = i; }
      }
      return stops[bi];
    };
    const cell = (r, c0) => {
      const t = Math.min(Math.max(rnd() * 0.9 + (c0 / 12) * 0.35 - 0.1, 0), 1);
      const p = t * (stops.length - 1);
      const i = Math.max(0, Math.min(Math.floor(p), stops.length - 2));
      let rgb = lerp(stops[i], stops[i + 1], p - i);
      if (discrete) rgb = nearestPal(rgb);
      return '<rect x="' + (L + c0 * cw).toFixed(1) + '" y="' + (T + r * ch).toFixed(1) + '" width="' + (cw + 0.5).toFixed(1) + '" height="' + (ch + 0.5).toFixed(1) + '" fill="rgb(' + rgb[0] + ',' + rgb[1] + ',' + rgb[2] + ')"/>';
    };
    for (let r = 0; r < 7; r++) for (let c0 = 0; c0 < 12; c0++) s += cell(r, c0);
    const barW = W - L * 2, barY = H - 15;
    if (discrete) {
      // 离散色块：色板里真实存在的颜色（宽度按色数均分）
      const n = colors.length, bw = barW / n;
      for (let i = 0; i < n; i++) {
        const c = stops[i];
        s += '<rect x="' + (L + i * bw).toFixed(1) + '" y="' + barY + '" width="' + (bw + 0.5).toFixed(1) + '" height="6" fill="rgb(' + c[0] + ',' + c[1] + ',' + c[2] + ')"/>';
      }
    } else {
      for (let i = 0; i < 60; i++) {
        const p = i / 59 * (stops.length - 1);
        const idx = Math.min(Math.floor(p), stops.length - 2);
        const [rr, gg, bb] = lerp(stops[idx], stops[idx + 1], p - idx);
        s += '<rect x="' + (L + i / 59 * barW).toFixed(1) + '" y="' + barY + '" width="' + (barW / 59 + 0.5).toFixed(1) + '" height="6" fill="rgb(' + rr + ',' + gg + ',' + bb + ')"/>';
      }
    }
    s += '<text x="' + L + '" y="' + (barY - 2.5) + '" font-size="7" fill="' + ink + '">low</text>';
    s += '<text x="' + (L + barW) + '" y="' + (barY - 2.5) + '" font-size="7" fill="' + ink + '" text-anchor="end">high</text>';
  }
  /* aria-hidden + focusable="false"：示意图是纯装饰（图型与配色在旁边的文字里
     已经说清），否则它在读屏里是一个**无名称的 graphics document**——
     读屏会念出一堆坐标轴 / 色标的路径信息，纯噪音。 */
  return '<svg aria-hidden="true" focusable="false" ' + svgTag + '>' + s + '</svg>';
}

const demoLabel = {line:'折线图', bar:'柱状图', scatter:'散点图', heatmap:'热图', area:'面积图', pie:'饼图'};
const DEMO_TYPES = ['line', 'bar', 'scatter', 'area', 'pie', 'heatmap'];
/* 多系列图（折线 / 散点 / 面积）最多画 MAX_SERIES 条系列——《投稿配色规范》第 01 条：
   折线不超过 8 条，超过就该分面或换编码方式，一味加色只会让读者放弃追踪。
   柱状 / 热图不截：它们不是「追踪同一条线」的图型，每一色都占一块位置
   （饼图截——扇区多于 8 块就读不出来，截掉的以「+n」标出）。 */
const MAX_SERIES = 8;
/* 图例 / 饼图最多列几项：与 MAX_SERIES 同值但**不是同一件事**（柱状图画出全部
   颜色、只是图例列前 8 项加「+n」），所以这里单起一个名字。 */
const LEGEND_MAX = 8;
/* 图注：图型名 + （必要时）截断说明。两处用（面板与全屏浮层），同一口径。 */
function chartCaption(type, n) {
  const base = demoLabel[type] || '折线图';
  const multi = type === 'line' || type === 'scatter' || type === 'area';
  if (multi && n > MAX_SERIES)
    return base + '（色板 ' + n + ' 色，预览只画前 ' + MAX_SERIES + ' 条——折线超过 ' + MAX_SERIES + ' 条读者无法追踪，见《投稿配色规范》第 01 条）';
  return base;
}

/* ===== 案例面板 ===== */
/* 色觉模拟后的「两两可分」阈值 ΔE2000 = 5：≥5 已是「并排就能分清」（<1 才是 JND）。
   校准样本 230 套标准色板里公认无障碍的 5/5 全过审、公认不安全的 0/5 全不过审
   （间隔带 3.2 < 5 ≤ 5.4），依据与证据见 DESIGN.md §7.1。 */
const CVD_MIN_DE = 5;
/* 两两色对可辨识度检测（共享核心）：返回混淆色对 [i,j]（1 基）与最差值 min。灰度判
   ΔL* < 10；CVD 对模拟后的颜色判 ΔE2000 < CVD_MIN_DE——只查 ΔL* 会漏报「明度差大但
   色盲下塌缩成同色」的色对。skipAdjacent / wrap 供连续色阶、循环色阶排除本就不该区分的色对。 */
function pairPairs(colors, mode, skipAdjacent, wrap) {
  const norm = normHexes(colors);
  const pairs = [];
  let min = Infinity;
  /* skipAdjacent：连续色阶（明度阶 / 色阶 / 顺序色盘）专用——相邻档位本就该接近，
     既不参与判定也不参与最小值统计。wrap：循环型色阶首尾两级在环上相邻，
     同样不算「需要区分的一对」。 */
  const adj = (i, j) => skipAdjacent &&
    (j === i + 1 || (wrap && i === 0 && j === norm.length - 1));
  if (mode === 'gray') {
    const Ls = norm.map(c => hexToLab(c)[0]);
    for (let i = 0; i < Ls.length; i++)
      for (let j = i + 1; j < Ls.length; j++) {
        if (adj(i, j)) continue;
        const d = Math.abs(Ls[i] - Ls[j]);
        if (d < min) min = d;
        if (d < 10) pairs.push([i + 1, j + 1, d]);
      }
    return { pairs, metric: 'ΔL*', min, threshold: 10 };
  }
  const sim = norm.map(c => applyVision(c, mode));
  for (let i = 0; i < sim.length; i++)
    for (let j = i + 1; j < sim.length; j++) {
      if (adj(i, j)) continue;
      const de = deltaE2000(sim[i], sim[j]);
      if (de < min) min = de;
      if (de < CVD_MIN_DE) pairs.push([i + 1, j + 1, de]);
    }
  return { pairs, metric: 'ΔE', min, threshold: CVD_MIN_DE };
}
/* 色盲安全审计：三种 CVD（红/绿/蓝色盲）下任意两色 ΔE2000 均 ≥ CVD_MIN_DE 才算通过。
   结果按色值串记忆——首页 ~60 张卡片每次重绘都算会卡，只有首次真算 */
const cvdAuditCache = new Map();
/* skipAdjacent：连续量盘专用——只判**非相邻**档位（相邻档位本就该接近，
   拿定性盘的两两尺子去判它们是误报，见 README:234）。尺子由调用方按色板类型
   传入，卡片徽标与预览面板用的是同一把，两处结论不会相反。 */
function cvdAudit(colors, skipAdjacent) {
  const norm = normHexes(colors);
  const key = (skipAdjacent ? 'seq:' : 'all:') + norm.join(',');
  if (cvdAuditCache.has(key)) return cvdAuditCache.get(key);
  /* 「至少两色才算得出来」判的是**归一后**的条数，不是原数组的长度：
     一条色值非法时（导入的脏数据）norm 只剩 1 条，一个色对都算不出来，
     min 停在 Infinity 而 pass 仍为 true——卡片会打出没验证过的「色盲安全 ✓」。 */
  let pass = norm.length >= 2;
  let min = Infinity;
  let broken = false;          // 有色对算不出 ΔE → 无法验证 → 一律不通过
  ['protan', 'deutan', 'tritan'].forEach(m => {
    // 必须先解包 [名称, HEX]：直接喂数组会让 applyVision 算出 '#NaNNaNNaN'，
    // 而 NaN < CVD_MIN_DE 恒为 false → 这组配色被无条件判成「色盲安全」，
    // 等于给用户发了一张没经过检查的通行证（fun / 护眼色等带名色值就中过此招）。
    const sim = norm.map(c => applyVision(c, m));
    /* Lab 预先算好再比：ΔE 的内核要吃两端的 Lab，不预计算的话同一个色会被
       反反复复算 (n-1) 次（51 色那一组是 1275 个色对 × 2 次转换）。转一次就够。 */
    const simLab = sim.map(c => hexToLab(c));
    /* 「判定」与「统计最小值」必须解耦：某个模式下出现 ΔE<阈值也不 break，
       三种色盲一律算完——min 取全局最小，pass 取「是否存在 ΔE<阈值的色对」。
       中途 break 会让 min 只覆盖「第一个失败模式之前」的色对，徽标数值与排序都偏。 */
    for (let i = 0; i < sim.length; i++)
      for (let j = i + 1; j < sim.length; j++) {
        /* 连续量盘：相邻档位不参与判定，也不参与最小值统计 */
        if (skipAdjacent && j === i + 1) continue;
        const de = deltaE2000Lab(simLab[i], simLab[j]);
        // 算不出数值时按「不通过」处理：宁可不给徽标，也不给一个没验证过的承诺
        if (!isFinite(de)) { broken = true; continue; }
        if (de < min) min = de;
        if (de < CVD_MIN_DE) pass = false;
      }
  });
  if (broken) pass = false;
  const res = { pass, min: (isFinite(min) && !broken) ? min : null };
  cvdAuditCache.set(key, res);
  return res;
}
/* 明度阶预览的**出处**（来自哪张色板 / 图片取色）：标题本身认的是「这一颗色」
   （见 01-color-science.js 的 previewRamp），出处另起一段小字说明——两者混在一起会
   出现「标题写着色板名、面板显示的是另一颗色」的矛盾。与标题重复时不重复显示。 */
function rampFromLabel(pv, name) {
  const from = (pv && pv.from) || '';
  if (!from || from === name) return '';
  return '（来自 ' + from + '）';
}
function updateCase() {
  const pv = currentPreview();
  const name = pv.name;
  const colors = pv.colors;
  const { primary } = previewCharts(pv);
  const vis = state.vision;
  const vc = visColors(colors, vis);
  /* 面板的六块内容**各自**判空：sw.js 会缓存 index.html，旧缓存里的 HTML 可能少一两个节点，
     少一个就直接抛 TypeError，把整条渲染链（连同 setPreview 里的 writeHash）一起带崩——
     用户看到的是「点了卡片什么都不发生」。缺哪块就只跳过哪块，其余照常渲染。 */
  const demoName = $('#demoName'), caseA = $('#caseA'), capA = $('#capA');
  const demoDots = $('#demoDots'), demoCode = $('#demoCode'), codeMeta = $('#codeMeta');
  if (demoName) demoName.textContent = pv.kind === 'ramp' ? name + ' · 明度阶' + rampFromLabel(pv, name)
      : pv.kind === 'cmap' ? name + ' · 色阶' : name;
  // 固定单图（对照图功能已移除），无需再切显隐
  if (caseA) caseA.innerHTML = demoSvg(primary, vc, name, pv.kind);   // kind 决定热图是插值还是取真实色
  if (capA) capA.textContent = chartCaption(primary, colors.length);
  // 两处图型切换条与当前状态同步
  $$('#typeToggle button').forEach(x => {
    const on = x.dataset.v === primary;
    x.classList.toggle('on', on);
  });
  // 两处图型条始终与当前图型同步（浮层那条在打开前也保持一致，
  // 否则它的 aria-checked 会落在「第一项」上，像是被选中了）
  $$('#typeToggleB button').forEach(x => {
    const on = x.dataset.v === primary;
    x.classList.toggle('on', on);
  });
  // 图型条是单选组（radiogroup）：roving 位置与 aria-checked 跟着选中态走
  syncRovingTabindex();
  /* 配色自带的推荐图型：只提示，不改主图（改了就又变成「控件自己跳」）。
     推荐与当前图型相同时不提示——没什么可建议的。当前图型不是推荐值时，
     才给一行「推荐图型：柱状图（点击切换）」：要点才切。 */
  const hint = $('#demoHint');
  if (hint) {
    const rec = demoTypeOf(pv);
    const show = !!rec && rec !== primary;
    hint.hidden = !show;
    if (show) {
      hint.textContent = '推荐图型：' + (demoLabel[rec] || rec) + '（点击切换）';
      hint.dataset.v = rec;
      hint.title = '当前配色推荐的图型：' + (demoLabel[rec] || rec) + '。点击即切换主图类型';
    }
  }
  /* 色点整段重建 → 被聚焦的那一枚 <i> 会被销毁，焦点掉回 <body>，键盘用户
     「在色点上按一下回车就丢失位置」。先记住焦点所在的那枚色值，重建后还回去。 */
  const dotFocus = (document.activeElement && document.activeElement.closest &&
    document.activeElement.closest('#demoDots')) ? document.activeElement.dataset.hex : null;
  if (demoDots) {
    demoDots.innerHTML = colors.slice(0, 12).map((c, k) => {
      const v = vc[k] || c;
      return '<i style="background:' + v + '" data-hex="' + c + '" title="左键预览明度阶 · 右键复制" role="button" tabindex="0" aria-haspopup="menu" aria-label="色值 ' + c.toUpperCase() + '，回车预览明度阶，菜单键或右键打开复制菜单"></i>';
    }).join('') +
      (colors.length > 12 ? '<span style="font-size:11px;color:var(--muted)">+' + (colors.length - 12) + '</span>' : '');
    if (dotFocus) {
      const again = Array.from(demoDots.querySelectorAll('i[data-hex]'))
        .find(el => el.dataset.hex === dotFocus);
      if (again) again.focus({ preventScroll: true });
    }
  }
  // 混淆提示统一放到面板底部（见 renderVisInfo）：图附近只留图，
  // 数值与结论在用户点完「视觉模拟」后才出现在底部一块里
  // 代码抽屉：正文与行数用同一份生成结果（buildCode 不便宜，别算两遍）
  const code = buildCode(state.codeFmt, colors, name);
  if (demoCode) demoCode.innerHTML = highlightCode(code, state.codeFmt);
  // 行数写进条头行（格式名由下拉本身显示，不再另起一处文字——两处都写会不同步）
  if (codeMeta) codeMeta.textContent = code.split('\n').length + ' 行';
  const reopen = $('#sideReopen');
  /* 可见文字与可及名保持一致（WCAG 2.5.3 Label in Name）：可及名必须**包含
     整段可见文字**（不只是那个色板名），否则语音控制念出来对不上
     （axe 的 label-content-name-mismatch）。现在可及名 = 说明 + 完整可见文字。 */
  if (reopen) {
    const vis = '‹ 预览 · ' + name;
    reopen.textContent = vis;
    reopen.setAttribute('aria-label', '展开实时预览面板：' + vis);
  }
  renderVisInfo(pv);
  /* zoomOpen 声明在 08-overlays.js（后加载的文件）里，用 typeof 守卫：
     直接写 zoomOpen，在 08 没跑到时是 TDZ ReferenceError，会让整条渲染链崩掉。
     05 里其它跨文件的引用（PAL_INDEX / GRAD_ALL / isSeqPalette）都是这么写的。 */
  if (typeof zoomOpen !== 'undefined' && zoomOpen) renderZoomFigs(name, colors, vc, primary);
}
/* ===== 面板底部「可读性体检」区 =====
   按显示时机收敛：正常模式下色板什么都不显示（卡片上的「色盲安全 ✓」徽标已覆盖
   常态体检），明度阶 / 色阶的形态检查（跨度、步距、级数、类型）与色觉无关、常驻底部；
   选了某种视觉模拟才给出该模式的可辨识度分析——结论 + 混淆色对 + 数值/阈值 + 建议。 */
function vchip(ok, label, num, title) {
  return '<span class="vchip ' + (ok ? 'ok' : 'warn') + '" title="' + title + '">' +
    (ok ? '✓ ' : '⚠ ') + label + ' <span class="vnum">' + num + '</span></span>';
}
/* 明度阶 / 色阶的形态检查：对象本身的结构指标，与色觉无关，静态展示（不是按钮） */
function structChecks(pv, kind, norm) {
  if (norm.length < 2) return '';
  /* 明度阶：跨度 / 最小步距 ΔL* / 隔级 ΔE。隔级色距判的是**非相邻**两级——
     明度阶是单向渐变，相邻两级本来就该接近，拿定性色板的两两 ΔE ≥ 12 去判它是误报。
     注意：这一项叫「**隔级**色距」，与色阶的「级间色距」（相邻两级的最小 ΔE2000）区分开。 */
  if (kind === 'ramp') {
    const Ls = norm.map(c => hexToLab(c)[0]);
    const span = Math.max.apply(null, Ls) - Math.min.apply(null, Ls);
    let minDL = Infinity, minDE = Infinity;
    for (let i = 0; i < norm.length; i++)
      for (let j = i + 1; j < norm.length; j++) {
        minDL = Math.min(minDL, Math.abs(Ls[i] - Ls[j]));
        if (j === i + 1) continue;                  // 相邻级本就接近，不参与隔级色距
        minDE = Math.min(minDE, deltaE2000(norm[i], norm[j]));
      }
    return '<div class="vicheck">' +
      vchip(span >= 40, '明度跨度', 'ΔL* ' + span.toFixed(1),
        '整阶的明度跨度（≥40 通过：一端够亮、一端够暗，才能当连续色阶用）') +
      vchip(minDL >= 10, '最小步距', 'ΔL* ' + minDL.toFixed(1),
        '相邻两级的明度差（≥10 通过：灰度打印下相邻级仍能分辨）') +
      /* minDE 可能一直是 Infinity：只有两级的阶（唯一一对相邻，被 continue 跳过）
         就会这样。**判定**也要兜底，不只是显示——Infinity >= 12 恒为真，只兜显示端会
         让它拿到一颗绿的「✓ 隔级色距」却印不出数值。无值可判时应「不判」，不是「通过」。 */
      vchip(isFinite(minDE) && minDE >= 12, '隔级色距', isFinite(minDE) ? 'ΔE ' + minDE.toFixed(1) : 'ΔE —',
        '非相邻两级的 ΔE2000（≥12 通过：隔了一级的两级仍能分清；相邻级本就接近，不参与此判据）') + '</div>';
  }
  /* 色阶：级数 / 类型 / 相邻 ΔE。类型优先查 DATA.cmapTypes（构建时逐条核对过的官方
     分类表，187/187 覆盖；DS 色阶 type='ds'）：seq / div / cyc 算通过，qual 定性 /
     other 彩虹打 ⚠。不在色阶库里才退回 L* 启发式，发散判据是「非单调 + 两端明度接近」。 */
  if (kind === 'cmap') {
    const Ls = norm.map(c => hexToLab(c)[0]);
    /* 级间色距只判**相邻**两级：色阶是连续渐变，相邻两级本来就该接近；拿「任意
       两级」去判，发散型色阶两端撞在一起会被误报，而那是设计本意、不是缺陷。
       只看相邻级后的报警都是真缺陷：相邻两级 ΔE 均 < 3，读数时确实分不出。 */
    let minDE = Infinity;
    for (let i = 0; i < norm.length - 1; i++)
      minDE = Math.min(minDE, deltaE2000(norm[i], norm[i + 1]));
    const en = (typeof GRAD_ALL !== 'undefined')
      ? GRAD_ALL.find(x => x.name === pv.name) : null;
    const tp = en ? en.type : null;
    let type, ok;
    if (tp === 'seq')      { type = '顺序型'; ok = true; }
    else if (tp === 'div') { type = '发散型'; ok = true; }
    else if (tp === 'cyc') { type = '循环型'; ok = true; }
    else if (tp === 'qual'){ type = '定性';   ok = false; }
    else if (tp === 'other'){ type = '彩虹型'; ok = false; }
    else {
      // 启发式 fallback（design-system 等无官方类型的色阶）
      let mono = true, dir = 0;
      for (let i = 1; i < Ls.length; i++) {
        const d = Ls[i] - Ls[i - 1];
        if (Math.abs(d) < 0.5) continue;
        if (dir === 0) dir = d > 0 ? 1 : -1;
        else if (Math.sign(d) !== dir) { mono = false; break; }
      }
      if (mono) { type = '顺序型'; ok = true; }
      else if (Math.abs(Ls[0] - Ls[Ls.length - 1]) < 20) { type = '发散型'; ok = true; }
      else { type = '自定义'; ok = false; }
    }
    return '<div class="vicheck">' +
      vchip(norm.length >= 5, '级数', norm.length + ' 级',
        '色阶的级数（≥5 通过：级数太少看不出连续变化）') +
      vchip(ok, '类型', type,
        tp === 'qual' ? '定性色阶：无内在顺序，直接映射连续量会误导读者——建议改用顺序型色阶'
        : tp === 'other' ? '彩虹型（jet 一类）：明度非单调，人眼会在中段看到假边界，学术出版慎用'
        : '顺序 / 发散 / 循环型适合连续量：分类取自各来源库的官方类型表（构建时核对）') +
      vchip(minDE >= 3, '级间色距', 'ΔE ' + minDE.toFixed(1),
        '相邻两级的最小 ΔE2000（≥3 通过：相邻两级几乎同色时色阶会出现重复档位）') + '</div>';
  }
  return '';
}
/* 顺序型色板 = 明度单调的连续渐变盘（地质分层 / 江南烟雨 / 美拉德…）。
   这类盘子的相邻色**本来就该接近**，拿定性色板的「两两 ΔE ≥ 12」去判它是误报：
   正确判据是**非相邻色对**要可区分。 */
function isLMonotoneRamp(colors) {
  if (colors.length < 3) return false;
  const Ls = colors.map(c => hexToLab(c)[0]);
  let dir = 0;
  for (let i = 1; i < Ls.length; i++) {
    const d = Ls[i] - Ls[i - 1];
    if (Math.abs(d) < 1.5) continue;          // 允许一档内的小抖动
    if (dir === 0) dir = d > 0 ? 1 : -1;
    else if (Math.sign(d) !== dir) return false;
  }
  return dir !== 0;
}
/* 连续色阶（明度阶 / 色阶）与顺序色盘一样：**相邻档位本就该接近**，拿定性色板的
   判据去判它们是误报。所以这三类都按「非相邻色对」判，唯一定性色盘用「两两都判」。
   循环型色阶（hsv / Phase / Crameri *O）首尾两级在环上本就是邻居，一并排除。 */
function isCyclicCmap(name) {
  if (!name || typeof DATA === 'undefined' || !DATA.cmapTypes) return false;
  return DATA.cmapTypes[name] === 'cyc';
}
/* 视觉模拟分析：所选模式（色盲 / 灰度）下的可辨识度结论 */
function simNote(norm, vis, kind, objName) {
  if (norm.length < 2) return '';
  /* 「这是不是连续量盘」看名单（isSeqPalette，见 06-palettes.js 的 SEQ_PALETTES），
     不靠**明度单调**判断——明度单调只是必要条件：MetBrewer / khroma / ColorBrewer 等
     一大批**定性**色板恰好也明度单调（实测 26 张），当成顺序盘会让两处结论相反。 */
  const isSeq = kind === 'palette' && typeof isSeqPalette === 'function' && isSeqPalette(objName);
  const isScale = kind === 'ramp' || kind === 'cmap';
  const { pairs, metric, min, threshold } =
    pairPairs(norm, vis, isSeq || isScale, kind === 'cmap' && isCyclicCmap(objName));
  const MAX_SHOW = 6;
  const warn = pairs.length > 0;
  const name = (vis === 'gray' ? '灰度打印' : VISION_ZH[vis]) + '模拟';
  const unit = kind === 'palette' ? '色' : '级';   // 色阶 / 明度阶说的是「级」，不是「色」
  const numTxt = isFinite(min) ? metric + ' ' + min.toFixed(1) : metric + ' —';
  /* 色阶（colormap）的**官方类型**决定这句话怎么说（DATA.cmapTypes，构建时按各来源库
     的官方 typology 逐条核对过）：coolwarm / RdBu 是发散型、定性色不是连续渐变、
     彩虹型明度非单调，都不能说「明度单调的连续色阶」。 */
  const cmType = (kind === 'cmap' && typeof DATA !== 'undefined' && DATA.cmapTypes)
      ? (DATA.cmapTypes[objName] || null) : null;
  const WORD = {
    seq:   { verdict: '顺序色阶', desc: '明度单调的连续色阶',
             hint: '这类盘子用于连续量 / 渐变；若要当分类色板用，请换成定性色盘（Okabe-Ito、tab10 · Tableau 10 等）' },
    div:   { verdict: '发散色阶', desc: '发散型色阶（两端暗、中间亮，亮度并不单调）',
             hint: '发散色阶靠的是<b>中点位置</b>，不是两端；两端颜色相近是设计使然（都表示「远离中点」那一侧）' },
    cyc:   { verdict: '循环色阶', desc: '循环型色阶（首尾相接）',
             hint: '首尾两级是环上的邻居，不参与区分度判定' },
    qual:  { verdict: '定性色板', desc: '定性色板（每档一个独立类别，没有内在顺序）',
             hint: '定性色没有内在顺序：它是拿来做分类的，不是拿来做连续量的；相邻两档也常常挨着出现' },
    other: { verdict: '彩虹型色阶', desc: '彩虹型色阶（明度非单调）',
             hint: '彩虹型（jet 一类）在中段会让人看到假的边界，学术出版慎用' },
  };
  let body, hint, verdict;
  if (isSeq || isScale) {
    /* 连续色阶：结论说的是「非相邻档位之间是否还分得开」 */
    const w = (kind === 'cmap' && cmType && WORD[cmType]) ? WORD[cmType]
            : { verdict: '顺序色阶', desc: '明度单调的连续色阶',
                hint: '这类盘子用于连续量 / 渐变；若要当分类色板用，请换成定性色盘（Okabe-Ito、tab10 · Tableau 10 等）' };
    verdict = warn ? w.verdict + '·档位偏近' : w.verdict;
    body = warn
      ? w.desc + '：相邻档位本就接近，<b>非相邻</b>色对里还有 ' +
        pairs.length + ' 对分不开 —— 最差色对 ' + numTxt + '（阈值 ' + threshold + '）'
      : w.desc + '：相邻档位接近是设计使然，非相邻色对全部可区分（最差色对 ' +
        numTxt + '，阈值 ' + threshold + '）';
    hint = w.hint;
  } else {
    if (warn) {
      const shown = pairs.slice(0, MAX_SHOW).map(p => '第 ' + p[0] + '、' + p[1] + ' ' + unit);
      const more = pairs.length > MAX_SHOW ? ' 等共 ' + pairs.length + ' 对' : '';
      body = '可能混淆：<b>' + shown.join('、') + '</b>' + more +
        ' —— 最差色对 ' + numTxt + '（阈值 ' + threshold + '）';
    } else {
      body = '各' + unit + '可区分度良好 —— 最差色对 ' + numTxt + '（阈值 ' + threshold + '）';
    }
    verdict = warn ? '可能混淆' : '可区分';
    hint = warn
      ? (vis === 'gray'
        ? '建议拉开明度差，或改用线型 / 标记等非颜色编码'
        : '建议叠加不同线型或标记区分，或换用色盲安全配色')
      : '该模式下无需额外处理';
  }
  const title = pairs.length > MAX_SHOW
    ? '全部 ' + pairs.length + ' 对：' + pairs.map(p => p[0] + '–' + p[1]).join('、')
    : '';
  return '<div class="visim ' + (warn ? 'warn' : 'ok') + '"' + (title ? ' title="' + title + '"' : '') + '>' +
    '<div class="vihead"><span class="vitag">' + name + '</span>' +
    '<span class="viverdict">' + verdict + '</span></div>' +
    '<p class="vibody">' + body + '</p>' +
    '<p class="vihint">' + hint + '（此提示不改变复制内容）</p></div>';
}
/* 底部体检区：形态检查（色阶 / 明度阶）+ 视觉模拟分析（选了模拟时才有） */
function renderVisInfo(pv) {
  const box = $('#visInfo');
  if (!box) return;
  const kind = (pv && pv.kind) || 'palette';
  const colors = (pv && pv.colors) || [];
  const norm = normHexes(colors);
  const parts = [];
  const sc = structChecks(pv, kind, norm);
  if (sc) parts.push(sc);
  if (state.vision !== 'normal') {
    const sn = simNote(norm, state.vision, kind, pv.name);
    if (sn) parts.push(sn);
  }
  if (!parts.length) { box.innerHTML = ''; box.hidden = true; return; }
  box.innerHTML = parts.join('');
  box.hidden = false;
}
/* 主图类型：记忆用户选择 */
bindOn('#typeToggle', 'click', e => {
  const b = e.target.closest('button'); if (!b) return;
  state.chartType = b.dataset.v;
  /* 写失败要说话（与收藏同一约定）：隐私模式 / 配额满时，
     用户改了主图类型、刷新后却又变回默认，界面却毫无提示。 */
  if (!store.set('pal.chartType', state.chartType)) warnNoStorage();
  updateCase();
});
/* 提示行里的「推荐图型」：点了才切——推荐是建议，不是设置。
   走与图型条同一条路（同一个 state.chartType、同一份 localStorage、同一个
   updateCase），所以图型条与提示行永远说同一件事，不会各说各话。 */
bindOn('#demoHint', 'click', () => {
  const h = $('#demoHint');
  const v = h && h.dataset.v;
  if (!v || !DEMO_TYPES.includes(v)) return;
  state.chartType = v;
  if (!store.set('pal.chartType', state.chartType)) warnNoStorage();
  updateCase();
});
/* 设视觉模拟并同步按钮选中态。
   从 URL / localStorage 恢复时要用它——HTML 里按钮的初始 .on 是写死的
   「正常」，不改按钮的话，预览已经是绿色盲、按钮却还亮着「正常」。 */
function applyVisionMode(v) {
  if (!Object.prototype.hasOwnProperty.call(VISION_ZH, v)) v = 'normal';
  state.vision = v;
  $$('#visToggle button').forEach(x => x.classList.toggle('on', x.dataset.v === v));
  syncRovingTabindex();
}
bindOn('#visToggle', 'click', e => {
  const b = e.target.closest('button'); if (!b) return;
  /* 按同一个白名单校验模式名（与 applyVisionMode 同一把尺）：
     data-v 认不出来时不能直接写进 state.vision——下游 applyVision 会拿它查矩阵，
     查不到就当成「没有这个模式」，宁可保持当前视图，也不让整条渲染链崩掉。 */
  if (!Object.prototype.hasOwnProperty.call(VISION_ZH, b.dataset.v)) return;
  state.vision = b.dataset.v;
  /* 视觉模拟是「此刻我在看什么」的一部分，写进 URL：设成绿色盲再把链接发给
     同事，对方看到的应该就是绿色盲下的那张图，而不是毫无提示的正常模式。
     同时落到 localStorage（与 chartType / codeFmt 同口径）。 */
  if (!store.set('pal.vision', state.vision)) warnNoStorage();
  scheduleHash();
  $$('#visToggle button').forEach(x => {
    const on = x === b;
    x.classList.toggle('on', on);
  });
  syncRovingTabindex();
  updateCase();
});
/* 代码格式下拉：按用途分组（数据与配置 / 绘图与科研 / 网页与前端 / 后端与脚本 /
   移动与桌面）。选项由 CODE_FORMATS 生成——加一种语言只改 04-codegen.js 一处，
   HTML 不动；分组顺序 = CODE_FORMATS 里各组首次出现的顺序。 */
(function initCodeFmtSelect() {
  const sel = $('#codeFmt');
  if (!sel) return;
  CODE_FMT_GROUP.forEach(g => {
    const og = document.createElement('optgroup');
    og.label = g;
    CODE_FORMATS.filter(f => f.group === g).forEach(f => {
      const o = document.createElement('option');
      o.value = f.id;
      o.textContent = f.label;
      og.appendChild(o);
    });
    sel.appendChild(og);
  });
  /* 恢复上次选的格式：localStorage 里的值可能被手改，不是已知 id 就回落默认，否则
     下拉会停在不存在的选项上（空白）。判定用 hasOwnProperty 而不是真值判断——后者会
     放过 'toString' 这类原型链上的键，让 buildCode 抛错、把整页打空。 */
  const saved = store.get('pal.codeFmt', 'json');   // 默认 = JSON（最常用组首位）
  const knownFmt = Object.prototype.hasOwnProperty.call(CODE_FMT_BY_ID, saved)
    && typeof CODE_FMT_BY_ID[saved].build === 'function';
  state.codeFmt = knownFmt ? saved : 'json';
  sel.value = state.codeFmt;
})();
bindOn('#codeFmt', 'change', e => {
  state.codeFmt = e.target.value;
  if (!store.set('pal.codeFmt', state.codeFmt)) warnNoStorage();
  updateCase();
});
bindOn('#cpColors', 'click', () => {
  const { name, colors } = currentPreview();
  copyText(buildCode(state.codeFmt, colors, name), CODE_FMT_LABEL[state.codeFmt] + ' 代码', 'code');
});
/* 标题行整组快捷复制：HEX / RGB 双格式，与代码格式选择器互不影响。标识符跟**卡片上的
   ⧉ 按钮**同一口径：色板给 colors = [...]，色阶给 cmap = [...]（matplotlib 的 cmap
   才是色阶该用的名字）——同一份数据不能因为按了哪个按钮就给出两个 Python 标识符。 */
function groupCopyPrefix(kind) {
  return kind === 'palette' ? 'colors' : 'cmap';
}
bindOn('#cpAllHex', 'click', () => {
  const { name, colors, kind } = currentPreview();
  copyText(groupCopyPrefix(kind) + ' = [' + colors.map(c => "'" + c.toUpperCase() + "'").join(', ') + ']', name + ' 整组 HEX', 'palette');
});
bindOn('#cpAllRgb', 'click', () => {
  const { name, colors, kind } = currentPreview();
  copyText(groupCopyPrefix(kind) + ' = [' + colors.map(c => { const [r,g,b] = hexToRgb(c); return "'rgb(" + r + ', ' + g + ', ' + b + ")'"; }).join(', ') + ']', name + ' 整组 RGB', 'palette');
});
/* 预览面板色点：左键 / 回车 = 预览该色的明度阶（全站统一契约），
   右键同一菜单（复制 HEX / RGB / 名称 / 查近似色）。
   模拟状态只影响显示色，预览与复制的始终是原色 */
bindOn('#demoDots', 'click', e => {
  const i = e.target.closest('i[data-hex]');
  if (i) colorLeftClick(i.dataset.hex, currentPreview().name);
});
bindOn('#demoDots', 'keydown', e => {
  const i = e.target.closest('i[data-hex]');
  if (!i) return;
  if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); colorLeftClick(i.dataset.hex, currentPreview().name); }
});

/* ===== 面板折叠与代码抽屉 ===== */
/* 面板折叠：五 tab 共享一份开合状态（pal.sideOpen，默认开）。收起后点卡片不自动展开
   ——折叠是用户的显式选择，预览对象照常更新（把手文案跟随），展开即见当前选中 */
function setSideOpen(open, opts) {
  const layout = $('#appLayout'), toggle = $('#sideToggle'), reopen = $('#sideReopen');
  if (!layout || !toggle || !reopen) return;
  layout.classList.toggle('sideclosed', !open);
  reopen.hidden = open;
  toggle.setAttribute('aria-expanded', String(open));
  toggle.textContent = open ? '⇥ 收起' : '⇤ 展开';
  if (!open && !(opts && opts.skipFocus)) {
    // 收起瞬间把手接住焦点（面板 display:none，里面的按钮不可聚焦），展开后还原
    toggle.dataset.focusBack = '1';
    reopen.focus();
  } else if (open && toggle.dataset.focusBack) {
    delete toggle.dataset.focusBack;
    toggle.focus();
  } else if (open) {
    /* 从**展开把手**（#sideReopen）打开时，焦点不能掉到 body：把手展开后被 hidden 掉，
       而 toggle.dataset.focusBack 只在「收起」路径上设过。现在把焦点交给 #sideToggle
       ——展开后它变成「收起」钮，正是这一轮操作该落的位置。 */
    delete toggle.dataset.focusBack;
    toggle.focus();
  }
  if (!store.set('pal.sideOpen', open ? '1' : '0')) warnNoStorage();
}
bindOn('#sideToggle', 'click', () => setSideOpen($('#appLayout').classList.contains('sideclosed')));
bindOn('#sideReopen', 'click', () => setSideOpen(true));
/* 代码抽屉：会话级开合，**默认展开**——代码是这块面板的第二价值，藏着等于没有。
   「额外滚轮」靠版面解决：桌面面板纵向 flex，代码区吃剩余高度并在内部滚动
   （见 layout.css min-width:1001 媒体块），面板不出滚轮；格式下拉与「复制」在折叠区外。 */
function setCodeOpen(open) {
  $('#codeDrawer').classList.toggle('open', open);
  $('#codeHead').setAttribute('aria-expanded', String(open));
  const sr = $('#codeHead .sr-only');
  if (sr) sr.textContent = open ? '收起代码' : '展开代码';
}
bindOn('#codeHead', 'click', () => setCodeOpen(!$('#codeDrawer').classList.contains('open')));

