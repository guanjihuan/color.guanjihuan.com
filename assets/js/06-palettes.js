/* 精选配色页（多色组合）：色板卡片渲染 palCard、索引 PAL_INDEX 与筛选体系、
   结果区渲染 renderPals。筛选条件常驻 #filterBar 面板（无弹层开关），
   用途轴见 SCOPE_CATS（设计取舍见 DESIGN.md §3.1d）。 */
/* ===== 卡片渲染 ===== */
function palCard(opts) {
  // opts: {name, colors, desc, badges:[html], demo, badgeLabel, descCount}
  const name = regPal(opts.name, opts.colors);
  const card = document.createElement('div');
  // 色数很多（如 IGV 51 色）时隐藏色块内的 HEX 标签，否则一行挤不下。
  card.className = 'pal' + (state.selName === name ? ' on' : '') + (opts.colors.length > 20 ? ' dense' : '');
  card.dataset.sel = name;
  card.tabIndex = -1;   // 网格只占一个 Tab 停靠点（见 01 的 rovingStop / initRovingStop）
  card.setAttribute('role', 'button');
  card.setAttribute('aria-pressed', String(state.selName === name));
  /* aria-keyshortcuts：卡片内三枚行动钮（≋ / ★ / ⧉）是 role=button 的后代，
     对辅助技术呈 presentational（读屏用户看不到），故把卡片上的键盘通路
     S / F / C 显式声明出来。 */
  card.setAttribute('aria-keyshortcuts', 'Enter S F C P');
  /* 无障碍名里带上角标与用途说明：role=button + aria-label 会让 AT 只念这个名字，
     desc 只在 title 里、读屏听不到；角标文字由调用方传（opts.badgeLabel），
     卡片显示哪枚角标，名字里就带哪枚（WCAG 2.5.3 Label in Name）。 */
  const descTxt = (opts.desc || '').trim();
  const badgeTxt = (opts.badgeLabel || styleName[opts.style] || '').trim();
  const countTxt = (opts.descCount || '').trim();
  card.setAttribute('aria-label',
    '配色：' + opts.name
    + (badgeTxt ? '（' + badgeTxt + '）' : '')
    + (descTxt ? '。' + descTxt : '')
    + (countTxt ? '。' + countTxt : '')
    + '。回车或点击设为预览案例；S 查近似色，F 收藏，C 复制整组；'
    + 'P 把焦点移到预览色点（可逐色打开复制菜单）');
  const favOn = FAVS.includes(name);
  // 色盲安全 ✓ 徽标：三种 CVD 全通过才显示；点击即选中该卡片（与卡片主体同效）。
  /* 尺子按色板类型给：顺序盘（SEQ_PALETTES 名单里的 7 张）只判非相邻档位，
     其余两两判；与预览面板（simNote）同一把尺。 */
  const audit = cvdAudit(opts.colors, isSeqPalette(opts.name));
  const cvdBadge = audit.pass
    ? '<button class="badge cvdok" title="色盲安全：红/绿/蓝色盲下两两最小 ΔE2000 ≥ ' + CVD_MIN_DE + '（实测最小 ' + (audit.min == null ? '—' : audit.min.toFixed(1)) + '）。点击设为预览案例" aria-label="色盲安全，点击设为预览案例">色盲安全 ✓</button> '
    : '';
  const sws = opts.colors.map(c => swatchHTML(c)).join('');
  card.innerHTML =
    /* 卡片顶栏独立成一行（.pal .top）：左＝分类徽标，右＝操作按钮组；
       名字独占下一行（.pal .head），对应 CSS 在 components.css。
       同排一行时 226px 的卡片放不下名字（徽标 + 六字名就要 130px）。 */
    '<div class="top">' +
      '<span class="tags">' + (opts.badges || []).join('') + cvdBadge + '</span>' +
      '<span class="ops">' +
        '<button class="sim" title="查找这组色的近似命名色" aria-label="查找近似色 ' + esc(opts.name) + '">≋</button>' +
        '<button class="fav' + (favOn ? ' on' : '') + '" aria-pressed="' + favOn + '" title="' + (favOn ? '取消收藏' : '收藏该配色') + '" aria-label="' + (favOn ? '取消收藏 ' : '收藏 ') + esc(opts.name) + '">' + (favOn ? '★' : '☆') + '</button>' +
        '<button class="cp" title="复制整组颜色" aria-label="复制整组颜色 ' + esc(opts.name) + '"></button></span>' +
    '</div>' +
    '<div class="head">' +
      '<span class="nm">' + esc(opts.name) + '</span>' +
    '</div>' +
    ((opts.desc || opts.descCount) ? '<div class="desc"' + (opts.desc ? ' title="' + esc(opts.desc) + '"' : '') + '>' +
      (opts.desc ? '<span class="dt">' + esc(opts.desc) + '</span>' : '<span class="dt"></span>') +
      (opts.descCount ? '<span class="dn">' + esc(opts.descCount) + '</span>' : '') +
    '</div>' : '') +
    '<div class="sw">' + sws + '</div>';
  const cvdBtn = card.querySelector('.cvdok');
  if (cvdBtn) cvdBtn.addEventListener('click', e => { e.stopPropagation(); card.click(); });
  // 卡片内的行动按钮（≋ / ★ / ⧉ 复制）退出 Tab 序：网格只占一个停靠点，
  // 它们改由「卡片获得焦点后按 S / F / C」触发（见本函数末尾的 keydown）。
  demoteInnerActions(card);
  /* 第一色的 HEX 给「查近似色」按钮：colors 为空数组、或首元素只有名字没有色值时，
     opts.colors[0][1] 与下一行的 .toUpperCase() 都会抛 TypeError，把整页渲染打断；
     取不到就不挂那个按钮（没有近似色可查）。 */
  const first = (opts.colors && opts.colors[0]) || null;
  const firstHex = typeof first === 'string' ? first : ((first && first[1]) || '');
  const simBtn = card.querySelector('.sim');
  if (simBtn && firstHex) simBtn.addEventListener('click', e => {
    e.stopPropagation();
    // 触屏上无法右键，用卡片级按钮打开第一色的近似色浮层；
    // 想查某一块：右键（或长按）该色块 → 菜单「查近似色」
    openSimilar(firstHex.toUpperCase(), opts.name);
  });
  const favBtn = card.querySelector('.fav');
  const toggleFavBtn = () => {
    const on = toggleFav(name);   // 会话临时色板的色值快照由 toggleFav 统一随带（见 02）
    favBtn.classList.toggle('on', on);
    favBtn.setAttribute('aria-pressed', String(on));
    favBtn.textContent = on ? '★' : '☆';
    favBtn.title = on ? '取消收藏' : '收藏该配色';
    /* 可及名跟着收藏态走（名字里带卡片名，读屏才分得清是哪一张的收藏键） */
    favBtn.setAttribute('aria-label', (on ? '取消收藏 ' : '收藏 ') + name);
    if (typeof renderCurrentType === 'function') renderCurrentType();
    /* 收藏后结果区整列重绘、原卡片被替换，焦点会随之丢失（键盘用户按完 F
       就「掉出」结果区）；重新聚焦同一张卡片并把停靠点带回去。 */
    const again = document.querySelector('#curGrid .pal[data-sel="' + CSS.escape(name) + '"]');
    if (again) { again.focus({preventScroll: true}); rovingStop(again, document.getElementById('curGrid')); }
  };
  favBtn.addEventListener('click', e => { e.stopPropagation(); toggleFavBtn(); });
  const copyAll = () => {
    const list = normHexes(opts.colors).map(h => h.toUpperCase());
    /* 标签要带**色板名**：最近复制条上一行只有标签与值，标签只写「整组」的话，
       两套色板复制出来两行长得一模一样，分不出谁是谁。
       右键菜单那条走的也是这个名字（03-clipboard.js 的 copyRecent）。 */
    copyText('colors = [' + list.map(c => "'" + c + "'").join(', ') + ']', opts.name + ' 整组', 'palette');
  };
  card.querySelector('.cp').addEventListener('click', e => { e.stopPropagation(); copyAll(); });
  /* 色块左键 = 预览该色的明度阶（全站统一语义）；复制走右键菜单。
     事件不冒泡到卡片：点色块是「细看这一个色」，不是「把整张卡片设为全局预览」；
     点卡片其它地方（标题 / 说明）仍设为整组预览。 */
  card.querySelector('.sw').addEventListener('click', e => {
    const c = e.target.closest('.c');
    if (!c) return;
    e.stopPropagation();
    colorLeftClick(c.dataset.hex, opts.name);
  });
  // 点卡片 = 设为全局预览（右侧预览栏全站常驻，不需要再跳页/滚动）
  const pick = () => setPreview({ kind: 'palette', name, colors: PAMAP[name] });
  card.addEventListener('click', pick);
  card.addEventListener('keydown', e => {
    if (e.target !== card) return;   // 焦点在卡片内部按钮上时不算
    // role=button 的键盘契约是 Enter 与 Space 都触发；div 上 Space 不会原生来一次 click
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(); return; }
    /* 卡片内按钮退出 Tab 序后，它们的操作改由这里的快捷键承担：
       S = 查近似色 · F = 收藏/取消收藏 · C = 复制整组。
       （对应鼠标路径：卡片右上角的 ≋ / ★ / ⧉） */
    if (e.key === 's' || e.key === 'S') { e.preventDefault(); openSimilar(firstHex.toUpperCase(), opts.name); return; }
    if (e.key === 'f' || e.key === 'F') { e.preventDefault(); toggleFavBtn(); return; }
    if (e.key === 'c' || e.key === 'C') { e.preventDefault(); copyAll(); return; }
    /* P = 把焦点送进预览面板的**色点行**：卡片是 role=button，其后代对辅助技术呈
       presentational，做不成可聚焦的色块按钮；色点行本就是独立 role=button（回车预览、
       Shift+F10 开「这一色 + 整组」两段菜单）。面板收起时先展开，否则 focus 会落空。 */
    if (e.key === 'p' || e.key === 'P') {
      e.preventDefault();
      pick();
      const layout = $('#appLayout');
      if (layout && layout.classList.contains('sideclosed')) setSideOpen(true);
      const dot = document.querySelector('#demoDots i[data-hex]');
      if (dot) dot.focus();
      return;
    }
  });
  return card;
}


/* ===== 精选配色 ===== */
/* 内容类型按粒度分（多色组合 / 色阶 / 单色），「只看收藏」是跨类型的独立开关。 */
/* 风格轴不在筛选之列：style 字段与 styleName 仍留着，只当**搜索词**用（搜「学术 / 国风 /
   现代」命中相应来源的色板）。链接里的 sty= 由 09-shell.js 映射到等价的 cat=
   （见 LEGACY_STY_TO_CAT，详见 DESIGN.md §3.1d）。 */
/* curState：cat = 用途分类轴（SCOPE_CATS 的 key）；source / scene 只服务**精确还原**
   （src= / scn= 走的那条路，界面上没有对应控件）。cat = 'custom' 表示状态来自
   src= / scn=，下拉显示「自定义（旧链接）」，不假装它是某个分类。style 只作**搜索词**。 */
const curState = { q: '', cat: 'all', source: 'all', scene: 'all', count: 'all', tone: 'all', cvdSafe: false, sort: 'pop', favOnly: false };
const styleName = {academic:'学术', guofeng:'国风', modern:'现代'};
/* 会话级临时色板（图片取色「应用到预览」产生）：不写 localStorage，刷新即逝 */
const SESSION_PALS = [];

/* 分区的通俗显示名：内部 key（= DATA.pals 组名）不动——收藏、场景方案、hash、测试都按 key 走，
   只有界面上读这一层。没配到的分区回落原 key。 */
const PAL_SEC_LABEL = {
  '期刊色板 · ggsci': '期刊图表配色',
  /* ColorBrewer / Paul Tol / seaborn 不代俗称：色板名前缀就是工具名，
     显示名必须能对上卡片，否则来源下拉与角标各说各话。 */
  'Tableau 官方色板': 'Tableau 官方',
  'CARTO Colors': 'CARTO 地图色',
  'Plotly 分类色': 'Plotly 图表色',
  '生物信息学与工具': '生信与工具惯例色',
  '通用与无障碍': '无障碍与通用色',
  'Matplotlib / D3 / 色盲安全': 'Python/JS 默认色',
  'MATLAB 默认色': 'MATLAB 默认色',
  '主题与影视色板': '主题与影视色',
  /* 七个来源分区 */
  '主流图表库默认色': '图表库默认色',
  'UI 框架主题色': 'UI 框架主题色',
  '开发者主题配色': '开发者主题色',
  'Wes Anderson 电影配色': '电影配色',
  'MetBrewer 美术馆配色': '美术馆配色',
  'khroma 定性色盘': 'khroma 色觉友好盘',
  '最大可分辨度色盘': '最大可分辨度盘',
};
const secLabel = g => PAL_SEC_LABEL[g] || g;

/* 分区的搜索别名 + 悬停说明：俗称（天文 / 地学、统计图…）不在分区名里，
   别名表把它们补回来，搜这些词照样命中整组；说明表给来源下拉的 option 挂 title。
   显示名（secLabel）+ 原组名 + 别名三路都进搜索域（palMatchQ）。 */
const SEC_SEARCH_ALIAS = {
  '期刊色板 · ggsci': '期刊 投稿 审稿',
  'ColorBrewer 分类色': 'R 经典分类色 分类色 brewer',
  'Paul Tol 系列': '天文 地学 天文学 SRON 推荐',
  'seaborn 系列': '统计图 统计 python 绘图',
  'Tableau 官方色板': '官方 商业智能',
  'CARTO Colors': '地图 地理',
  'Plotly 分类色': '图表 仪表盘',
  '生物信息学与工具': '生信 基因 工具 浏览器 uchicago 芝加哥大学 locuszoom cosmic 肿瘤 染色体',
  '通用与无障碍': '无障碍 通用',
  'Matplotlib / D3 / 色盲安全': '默认 色盲安全',
  'MATLAB 默认色': 'matlab 默认 绘图 matlab r2014b r2025a gem 工程 物理 信号',
  '主题与影视色板': '主题 影视 舒适 护眼 辛普森 飞出个未来 星际迷航 瑞克和莫蒂 扁平 flat ui',
  '主流图表库默认色': 'echarts antv g2 highcharts 前端 图表 画图库 网页',
  'UI 框架主题色': 'antd ant design material 界面 中后台 品牌色 前端',
  '开发者主题配色': 'catppuccin nord dracula 编辑器 终端 代码 暗色 主题',
  'Wes Anderson 电影配色': 'wes 韦斯 电影 调色盘 复古 插画',
  'MetBrewer 美术馆配色': 'metbrewer 博物馆 画作 印象派 数据插画',
  'khroma 定性色盘': 'khroma crameri 色觉友好 定性 色盲 land nightfall soil',
  '最大可分辨度色盘': 'kelly glasbey polychrome 类别多 区分度 分类',
};
const SEC_SEARCH_TITLE = {
  '精选策展': '手挑的 29 组：学术场景常用 + 国风 + 现代流行色，新手从这里看起',
  '期刊色板 · ggsci': 'ggsci 从 NPG / AAAS / NEJM / Lancet 等期刊图表提炼的风格色板——常见但非官方标准，投稿要求以作者指南为准',
  'ColorBrewer 分类色': 'R 的 ColorBrewer 定性色，学术绘图里最常见的一组',
  'Paul Tol 系列': 'SRON 天文学家 Paul Tol 的方案，天文 / 地学论文通用',
  'seaborn 系列': 'Python 统计绘图库默认色板，与 matplotlib 风格协调',
  'Tableau 官方色板': 'Tableau 默认色与官方色盲安全方案',
  'CARTO Colors': 'CARTO 地图配色，分类 10 色一组',
  'Plotly 分类色': 'Plotly 默认分类色，仪表盘与网页数据可视化常见',
  '生物信息学与工具': 'UCSC / GSEA / IGV / LocusZoom / COSMIC 基因组与生信工具的惯例色 + GitHub / Atlassian / 芝加哥大学 等机构惯例色',
  '通用与无障碍': 'IBM 色盲安全 5 色 + ggplot2 默认色',
  'Matplotlib / D3 / 色盲安全': 'Python / JS 生态的默认色与推荐色（含 Okabe-Ito）',
  'MATLAB 默认色': 'MATLAB 不显式设色时的官方默认颜色顺序：R2014b–R2024b 的 7 色' +
                   '与 R2025a 起的 gem 7 色——工程 / 物理 / 信号处理类论文里最常见的「MATLAB 配色」',
  '主题与影视色板': 'Flat UI 扁平界面色、影视与流行文化主题色（辛普森 / 飞出个未来 / 星际迷航…）、舒适色与护眼色',
  '主流图表库默认色': 'ECharts / AntV G2 / Highcharts 三家图表库的官方默认色板——' +
                     '中文前端与 BI 圈最常见的「随手取色」来源；类别不多时直接用它们的默认值最省事',
  'UI 框架主题色': 'Ant Design 与 Material Design 的官方主题主色：中后台产品与移动端的品牌色系，' +
                   '做界面配色时直接对号入座',
  '开发者主题配色': 'Catppuccin / Nord / Dracula 三套编辑器与终端主题色：低饱和、耐看，' +
                   '深色底截图里最常见；当作图表色板用时注意它们偏「界面色」而非「数据色」',
  'Wes Anderson 电影配色': 'Wes Anderson 电影的视觉基调（palettable 的 wesanderson 组）：' +
                          '饱和与撞色明显，适合插画式图表与专题封面',
  'MetBrewer 美术馆配色': '大都会艺术博物馆藏画的取色盘（MetBrewer 包，56 套）：' +
                         '柔和有题材感，适合数据插画与专题图',
  'khroma 定性色盘': 'khroma 包的定性色盘（Fabio Crameri）：为色觉友好重排过色相与明度，' +
                     '黑白打印与色盲友好场景的首选之一',
  '最大可分辨度色盘': 'Kelly / Glasbey / Polychrome 三套「两两尽量不像」的分类色盘：' +
                     '类别超过 10 个时的现实解，色相铺得开但并不保证美观',
};

/* 场景的下拉显示名：内部 key（= DATA.schemes.scene）不动——hash scn、筛选判定、测试
   全部按 key 走，只有下拉的选项文本读这一层。显示名砍掉括号里的举例（下拉 200px 宽
   放不下，后缀说清用途）；没配到的场景回落原 key。 */
const SCENE_LABEL = {
  '多系列折线图（3–8 条）': '多系列折线图',
  '分组柱状图 / 类别对比': '分组柱状图',
  '分类散点图（多簇）': '分类散点图',
  '相关性矩阵 / 正负值热图': '相关矩阵 · 热图',
  '连续强度（浓度 / 表达量 / 概率）': '连续强度 · 推荐用色阶',
  '有序类别（≤7 档，如剂量梯度）': '有序类别 · 剂量梯度',
  '黑白打印 / 低成本复印': '黑白打印',
  '大面积填充（面积图 / 堆叠图 / 地图）': '大面积填充 · 地图',
  '两组对照（处理 vs 对照）': '两组对照',
  '医学 / 临床类论文': '医学 · 临床论文',
  '生物信息学（基因 / 富集 / 通路）': '生物信息学 · 基因富集',
  '科普 / 报告 / 海报（非论文）': '科普 · 报告海报',
  '国风 / 传统文化主题图': '国风 · 传统文化',
  '演示与大屏（投影 / 远距离观看）': '演示 · 大屏投影',
};
const scnLabel = k => SCENE_LABEL[k] || k;

/* ===== 来源粗组 ===== */
/* 「来源」「场景」两个下拉只列粗组：细来源按**同一个轴**归组，细项没丢——卡片角标仍
   显示精确来源，下拉选项的 title 列出它覆盖哪些细来源。key 一律用 ASCII 短码（要进
   URL hash）；链接里存的细项名由 coarseSourceKey() / coarseSceneKey() 映射，不失效。 */
const SOURCE_GROUPS = [
  { key:'curated',  label:'精选策展',      members:['精选策展'] },
  { key:'academic', label:'学术图表库',    members:['ColorBrewer 分类色','seaborn 系列','Matplotlib / D3 / 色盲安全','MATLAB 默认色','Paul Tol 系列','khroma 定性色盘','最大可分辨度色盘'] },
  { key:'journal',  label:'期刊 / 生信',   members:['期刊色板 · ggsci','生物信息学与工具'] },
  { key:'platform', label:'可视化平台',    members:['Tableau 官方色板','Plotly 分类色','CARTO Colors','主流图表库默认色'] },
  { key:'a11y',     label:'通用 / 无障碍', members:['通用与无障碍'] },
  { key:'theme',    label:'主题 / 影视',   members:['主题与影视色板','Wes Anderson 电影配色','MetBrewer 美术馆配色','UI 框架主题色','开发者主题配色'] },
];
/* 场景分组：multi / heat / dist / net 是**图形类型**（画什么图 → 用哪套色），其余是
   **内容主题**（什么题材 → 用哪套色）。「两组对照」并进「折线 / 柱状 / 散点」（它本就
   是折线图的特例）；「连续强度」并进「热图与连续量」（只有色阶，单列命中恒为 0）。 */
const SCENE_GROUPS = [
  { key:'multi',   label:'折线 / 柱状 / 散点', members:['多系列折线图（3–8 条）','分组柱状图 / 类别对比','分类散点图（多簇）','两组对照（处理 vs 对照）'] },
  { key:'heat',    label:'热图与连续量',       members:['相关性矩阵 / 正负值热图','连续强度（浓度 / 表达量 / 概率）','有序类别（≤7 档，如剂量梯度）'] },
  /* 分布 / 误差 / 多维 与 网络 / 流程 / 关系 两组的难点与前面不同：
     分布图的分组靠位置不靠颜色、森林图每行一色是噪声、
     网络图的节点色只该编码节点类别。 */
  { key:'dist',    label:'分布 / 误差 / 多维', members:['分布图比较（箱线 / 小提琴 / 蜂箱）','森林图 / 生存分析（点估计 + 置信区间）','雷达图 / 平行坐标（多维对比）'] },
  { key:'net',     label:'网络 / 流程 / 关系', members:['网络图 / 流程图 / 关系图'] },
  { key:'area',    label:'大面积 / 地图',      members:['大面积填充（面积图 / 堆叠图 / 地图）'] },
  { key:'print',   label:'黑白打印',           members:['黑白打印 / 低成本复印'] },
  { key:'medical', label:'医学 / 临床',        members:['医学 / 临床类论文'] },
  { key:'bio',     label:'生物信息学',         members:['生物信息学（基因 / 富集 / 通路）'] },
  { key:'pop',     label:'科普 / 海报',        members:['科普 / 报告 / 海报（非论文）'] },
  { key:'guofeng', label:'国风 / 传统文化',    members:['国风 / 传统文化主题图'] },
  { key:'stage',   label:'演示 / 大屏',        members:['演示与大屏（投影 / 远距离观看）'] },
];
/* 细来源分区 → 粗组 key；细场景名 → 粗组 key。两张表都用无原型对象：键名来自
   data.js（外部数据），普通对象上 '__proto__' / 'constructor' 命中继承来的
   东西（truthy），会把「不存在的来源」当成合法分组。 */
const SOURCE_GROUP_OF = Object.create(null);
const SOURCE_GROUP_LABEL = Object.create(null);
SOURCE_GROUPS.forEach(g => {
  SOURCE_GROUP_LABEL[g.key] = g.label;
  g.members.forEach(m => { SOURCE_GROUP_OF[m] = g.key; });
});
const SCENE_GROUP_OF = Object.create(null);
const SCENE_GROUP_LABEL = Object.create(null);
SCENE_GROUPS.forEach(g => {
  SCENE_GROUP_LABEL[g.key] = g.label;
  g.members.forEach(m => { SCENE_GROUP_OF[m] = g.key; });
});
/* src= / scn= 里存的是细项名 → 映射到粗组 key；
   已经是粗组 key 就原样返回，认不出来的一律回落到「全部」。
   来源与场景各一张表、判据完全相同——判据只写一份，两个入口都走它。 */
function coarseKey(v, labelMap, ofMap) {
  if (!v || v === 'all') return 'all';
  return labelMap[v] ? v : (ofMap[v] || 'all');
}
function coarseSourceKey(v) { return coarseKey(v, SOURCE_GROUP_LABEL, SOURCE_GROUP_OF); }
function coarseSceneKey(v) { return coarseKey(v, SCENE_GROUP_LABEL, SCENE_GROUP_OF); }
/* 场景的「用法说明」文案：各细场景的一句 why 是唯一不重复的信息，它并进
   **下拉选项的悬停说明**与**已生效条件 chip 的 title**（见 DESIGN.md §3.1）。
   why 已在建索引时按粗组汇总好（SCENE_WHY_OF_GROUP），这里只做查表。 */
function sceneGuide(key) {
  if (!key || key === 'all') return '';
  const g = SCENE_GROUPS.find(x => x.key === key);
  if (!g) return '';
  const whys = SCENE_WHY_OF_GROUP[key] || [];
  return '包含：' + g.members.join('、') + (whys.length ? '｜' + whys.join('｜') : '');
}
/* 某张色板落在哪个粗来源组：不在表里的分区（将来新增的）回落自身 key，
   免得整组色板在任何来源下拉里都筛不出来 */
const sourceGroupOf = g => SOURCE_GROUP_OF[g] || g;
/* 自检：细项漏归组的后果是**静默消失**——漏一条来源，那组色板在任何来源下拉里
   都选不到；漏一条场景，它的推荐色板在「场景」下拉里谁都捞不出来。
   两张表都是手写的，这里各加一道告警，改表时立刻能看见。 */
(function checkGroupCoverage() {
  const srcs = ['精选策展'].concat(Object.keys(DATA.pals || {})).concat(['主题与影视色板']);
  srcs.forEach(g => {
    if (!SOURCE_GROUP_OF[g]) console.warn('[palettes] 来源分区未归入任何粗组：' + g);
  });
  (DATA.schemes || []).forEach(sc => {
    if (!SCENE_GROUP_OF[sc.scene]) console.warn('[palettes] 场景未归入任何粗组：' + sc.scene);
  });
})();

/* ===== 用途分类（SCOPE_CATS）===== */
/* 「来源」与「场景」合并成一根「用途」轴：每个分类收编来源库的色板、场景方案推荐的
   色板（scenes）与策展区精选色板（names）；tips 只带用法说明。
   分类可重叠，但并集必须覆盖全部 272 张色板（smoke_test_filter.py 守着）；
   已分享链接的 src= / scn= 仍按原语义还原。
   注意：分类宁缺毋薄——成员个位数的分类合并进近邻（开发者主题并入「网页与开发主题」，
   打印 / 演示类的成员本就散在图表类分类里），撤下的分类留在 RETIRED_CATS 还原已分享的链接。 */
const SCOPE_CATS = [
  { key:'paper', label:'论文与期刊图表',
    sections:['期刊色板 · ggsci'],
    names:['经典科研四色','Nature 期刊风','Science 期刊风','正负发散对照','热力图发散','冷色多线',
           '高区分度四色','地质分层','灰度打印友好','色盲友好 Okabe-Ito','NEJM 医学风','Lancet 医学风','JAMA 柔和风'],
    scenes:[], tips:['multi','medical'] },
  { key:'chart', label:'统计与通用图表',
    sections:['ColorBrewer 分类色','seaborn 系列','Matplotlib / D3 / 色盲安全','MATLAB 默认色','Paul Tol 系列','通用与无障碍',
              'khroma 定性色盘','最大可分辨度色盘'],
    /* 收编的场景都推荐图表色板（dist / net / stage / print），
       这些色板本来就在这一类的来源库里，按场景一并收进来。 */
    names:[], scenes:['dist','net','stage','print'], tips:['multi','heat','area'] },
  { key:'dash', label:'仪表盘与地图',
    sections:['Tableau 官方色板','Plotly 分类色','CARTO Colors'],
    names:[], scenes:[], tips:['area'] },
  /* 网页与产品界面 + 开发者与终端主题合并成一格：图表库默认色与 UI 框架主题色
     服务的是「同一套界面里既要图表又要按钮」的场景；GitHub Primer 与 Atlassian 八色是
     **产品界面的设计系统色**（与 Ant Design / Material Design 同类）；Catppuccin /
     Nord / Dracula 是编辑器与终端主题色——同样是「界面上的颜色」，但当数据色板用要留意
     「界面色 ≠ 数据色」。这一格因此改叫「网页与开发主题」。 */
  { key:'web', label:'网页与开发主题',
    sections:['主流图表库默认色','UI 框架主题色','开发者主题配色'],
    names:['GitHub Primer 17','Atlassian 分类八色'], scenes:[], tips:[] },
  { key:'medbio', label:'医学与生信',
    sections:[],
    names:['UCSC Genome Browser 26','GSEA Broad 12','IGV 基因组浏览器 51 色',
           'UChicago 芝加哥大学','LocusZoom','COSMIC 癌症特征',
           'COSMIC 十大特征 · 暗色版','COSMIC 突变特征替换签名'],
    scenes:['medical','bio'], tips:[] },
  { key:'guofeng', label:'国风与传统文化',
    sections:[],
    names:['故宫红墙','青花瓷','水墨丹青','千里江山','颐和春色','江南烟雨','敦煌壁画','漆器'],
    scenes:['guofeng'], tips:[] },
  /* 现代 / 电影 / 美术馆三格：一格一个来源库——现代流行色 18 + 电影 34 + 美术馆 56
     = 108 张，三种互不相干的东西各占一格，检索路径不混在一起。
     链接里的 cat=modern 落到「现代与流行色」，语义没丢只是范围变窄。 */
  { key:'modern', label:'现代与流行色',
    sections:['主题与影视色板'],
    names:['莫兰迪低饱和','舒适色精选','马卡龙','多巴胺','美拉德','复古油墨','冷色渐变','莫兰迪五色'],
    scenes:[], tips:['pop'] },
  { key:'film', label:'电影与插画配色',
    sections:['Wes Anderson 电影配色'], names:[], scenes:[], tips:[] },
  { key:'museum', label:'美术馆藏画配色',
    sections:['MetBrewer 美术馆配色'], names:[], scenes:[], tips:[] },
];
/* 撤下但**成员表留着**的分类：不进常规选项，但已分享的链接（cat=print / cat=dev /
   cat=stage）仍按原语义还原到那几张，只在「旧链接状态」下作为下拉里的一项出现
   （与「自定义（旧链接）」同一套路）。`words` 是分类名——用户认识这个名字，
   搜索必须认。 */
const RETIRED_CATS = [
  { key:'print', label:'打印与色盲安全（旧分类）',
    /* 打印与色盲安全：成员统一是**专为打印 / 色盲安全做的**色板（Okabe-Ito /
       IBM / Tableau colorblind / seaborn colorblind / Paul Tol high-contrast /
       灰度打印友好）；khroma 从来就不在这一格里。 */
    sections:[],
    names:['灰度打印友好','色盲友好 Okabe-Ito','Okabe-Ito（色盲友好·推荐）','Tableau 色盲安全 10',
           'IBM 色盲安全 5','Paul Tol · high-contrast','seaborn · colorblind','seaborn · colorblind6'],
    scenes:['print'], tips:[], words:['打印与色盲安全'] },
  { key:'dev', label:'开发者与终端主题（旧分类）',
    sections:['开发者主题配色'], names:[], scenes:[], tips:[], words:['开发者与终端主题'] },
  { key:'stage', label:'演示与传播（旧分类）',
    sections:[], names:[], scenes:['stage','pop'], tips:[], words:['演示与传播'] },
];
/* 退役分类的悬停说明：说清它去了哪儿、为什么撤（用户点开这类链接时看到的是这一句）。 */
const RETIRED_CAT_NOTE = {
  print: '旧分类：这 8 张都是专为打印 / 色盲安全做的色板，' +
         '本来就落在「论文与期刊图表」「统计与通用图表」「仪表盘与地图」里；' +
         '「色盲安全」另有专门的分面开关。这一格只服务已分享出去的链接。',
  dev: '旧分类：6 张编辑器 / 终端主题色已并入「网页与开发主题」。这一格只服务已分享出去的链接。',
  stage: '旧分类：演示大屏与科普海报用的色板已散在「统计与通用图表」' +
         '与「现代与流行色」里。这一格只服务已分享出去的链接。',
};
const CAT_LABEL = Object.create(null);
/* 分类 → 色板名集合（CAT_MEMBERS）：建表放在 PAL_INDEX / SCENE_OF_PAL 之后，
   分类成员要按「来源分区」与「场景方案」两路去取，数据都在那里。 */

/* 通俗别名：用户嘴里说的名字 → 色板名（搜索匹配用；卡片 desc 以「别名 · 说明」显示）。
   真要改名，去 02-store.js 的 PAL_RENAME 登记旧名 → 新名（已存的收藏 / 已分享的链接才能继续
   命中），并把旧名补进新行的别名里；同色不同署名的 4 对已合并成一条、名字带两个出处。 */
/* 无原型对象：键是色板名（来自数据）。普通对象上 PAL_NICK['constructor'] /
   ['toString'] 命中原型链、truthy，于是 `nick.split(...)` 在函数对象上抛错——
   一张名为「constructor」的卡就能把整个色板列表打空。 */
const PAL_NICK = Object.assign(Object.create(null), {
  '经典科研四色': 'matplotlib 默认 python 默认 最常用 tableau10 前四色',
  'Nature 期刊风': 'nature 投稿 审稿',
  'Science 期刊风': 'science 投稿',
  'NEJM 医学风': '新英格兰 医学',
  'Lancet 医学风': '柳叶刀 医学',
  'JAMA 柔和风': '医学 柔和',
  '色盲友好 Okabe-Ito': '无障碍 色盲安全 八色 nature methods',
  '灰度打印友好': '黑白打印 灰阶 黑白',
  '冷色多线': '多线 曲线 蓝绿',
  '热力图发散': '热图 红蓝',
  '正负发散对照': '正负 红蓝 相关',
  '高区分度四色': '凝聚态 相图 散点 费米面 fermi 物理',
  '地质分层': '土质 地层',
  '故宫红墙': '红黄 宫墙',
  '青花瓷': '蓝白',
  '水墨丹青': '黑白 水墨 墨色',
  '千里江山': '石青 石绿 青绿山水',
  '敦煌壁画': '土红 石绿 莫高窟',
  '江南烟雨': '淡雅 灰蓝',
  '颐和春色': '春色 桃红柳绿',
  '漆器': '朱红 黑色',
  '莫兰迪低饱和': '高级灰 灰调 muted',
  '莫兰迪五色': '高级灰 灰调',
  '舒适色精选': '舒服 护眼',
  '冷色渐变': '蓝 渐变',
  '马卡龙': '粉彩 pastel 甜美',
  '多巴胺': '高饱和 撞色 鲜艳',
  '美拉德': '棕色 大地色 秋天 复古',
  '复古油墨': '印刷 复古 沉稳',
  'tab10 · Tableau 10': 'tab10 tableau matplotlib 默认 python 默认循环色',
  'tab20 · Tableau 20': 'tab20 tableau matplotlib 20色',
  'tab20b · D3 category20b': 'tab20b d3 category20b 20色',
  'tab20c · D3 category20c': 'tab20c d3 category20c 20色',
  'seaborn · colorblind': '色盲安全',
  'seaborn · colorblind6': '色盲安全',
  'Tableau 色盲安全 10': '色盲安全',
  'IBM 色盲安全 5': '色盲安全',
  'Paul Tol · high-contrast': '高对比 三色',
  'ColorBrewer Set2': '柔和 分类',
  'ColorBrewer Set3': '12色 类别多',
  'ColorBrewer Paired': '深浅成对 分组',
  'ggplot2 默认五色': 'R 默认',
  'MATLAB 默认色（R2014b–R2024b）': 'matlab 默认 matlab配色 蓝橙 工程 物理 经典',
  'MATLAB gem（R2025a+ 默认）': 'matlab gem 新版 默认 2025',
  'COSMIC 十大特征 · 暗色版': 'cosmic 癌症 特征 肿瘤 暗色',
  'COSMIC 突变特征替换签名': 'cosmic 突变 特征 签名 肿瘤 基因组',
});
/* 分区顺序：策展在前，其后按「目标用户实际会用到的频率」排——期刊与 ColorBrewer
   是论文配色的主力，seaborn / matplotlib 是 Python 绘图默认，主题影视长尾垫底。
   这份顺序同时决定来源下拉、分面计数枚举与「推荐顺序」下扁平网格的先后。 */
const PAL_SEC_ORDER = [
  '精选策展', '期刊色板 · ggsci', 'ColorBrewer 分类色', 'seaborn 系列',
  'Matplotlib / D3 / 色盲安全', 'MATLAB 默认色', 'Tableau 官方色板', '通用与无障碍', 'Paul Tol 系列',
  'Plotly 分类色', 'CARTO Colors', '生物信息学与工具',
  /* 图表库 / UI 框架 / 开发者主题三组是「前端与 BI 圈最常用的默认色」，放在生信之后、
     影视之前——使用频率高于影视长尾，但不如学术主力。 */
  '主流图表库默认色', 'UI 框架主题色', '开发者主题配色',
  'khroma 定性色盘', '最大可分辨度色盘',
  '主题与影视色板', 'Wes Anderson 电影配色', 'MetBrewer 美术馆配色',
];
/* 组内的「常用色板」优先表：列出的名字按此顺序排在本组最前，未列出的
   （多为 3/4 色切片、6 色变体）保持数据文件里的原有顺序跟在后面。
   只影响展示顺序，不改色值、不改名字、不影响收藏与 hash。 */
const PAL_WITHIN_FIRST = {
  /* 精选策展：29 组全部点名。学术段在前（本站主场景），色盲安全与黑白打印是
     投稿的两项硬要求紧随其后，窄门题材（高区分度四色、地质分层）挪到学术段末尾；
     国风段按「最先被想到的那张」排，现代段以莫兰迪与舒适色打头。 */
  '精选策展': [
    '经典科研四色', 'Nature 期刊风', 'Science 期刊风', 'NEJM 医学风', 'Lancet 医学风',
    '色盲友好 Okabe-Ito', 'JAMA 柔和风', '灰度打印友好', '正负发散对照', '热力图发散',
    '冷色多线', '高区分度四色', '地质分层',
    '故宫红墙', '青花瓷', '水墨丹青', '千里江山', '颐和春色', '江南烟雨', '敦煌壁画', '漆器',
    '莫兰迪低饱和', '舒适色精选', '马卡龙', '多巴胺', '美拉德', '复古油墨', '冷色渐变', '莫兰迪五色',
  ],
  /* 期刊色板：投稿指南里出现频率最高的一批排前，BMJ / JCO / Frontiers 依次靠后。 */
  '期刊色板 · ggsci': [
    'NPG · Nature', 'AAAS · Science', 'NEJM', 'Lancet', 'JAMA', 'BMJ', 'JCO', 'Frontiers',
  ],
  /* Tableau 官方：Tableau 10 / 20 与 matplotlib tab10 / tab20 已合并成
     「tab10 · Tableau 10」「tab20 · Tableau 20」，本组只剩色盲安全十色一条。 */
  'Tableau 官方色板': ['Tableau 色盲安全 10'],
  'ColorBrewer 分类色': [
    'ColorBrewer Set1', 'ColorBrewer Set2', 'ColorBrewer Paired', 'ColorBrewer Dark2',
    'ColorBrewer Set3', 'ColorBrewer Pastel1', 'ColorBrewer Pastel2', 'ColorBrewer Accent',
  ],
  'seaborn 系列': [
    'seaborn · deep', 'seaborn · colorblind', 'seaborn · muted', 'seaborn · bright',
    'seaborn · pastel', 'seaborn · dark', 'seaborn · husl',
  ],
  'Matplotlib / D3 / 色盲安全': [
    'tab10 · Tableau 10', 'Okabe-Ito（色盲友好·推荐）', 'tab20 · Tableau 20', 'Observable 10',
    'tab20b · D3 category20b', 'tab20c · D3 category20c',
  ],
  '通用与无障碍': ['ggplot2 默认五色', 'IBM 色盲安全 5'],
  /* MATLAB：R2014b–R2024b 的官方默认七色是老论文里最常见的一套，
     排在 R2025a 起的 gem 之前。 */
  'MATLAB 默认色': ['MATLAB 默认色（R2014b–R2024b）', 'MATLAB gem（R2025a+ 默认）'],
  'Paul Tol 系列': [
    'Paul Tol · bright', 'Paul Tol · muted', 'Paul Tol · high-contrast',
    'Paul Tol · vibrant', 'Paul Tol · light', 'Paul Tol · dark',
  ],
  'Plotly 分类色': [
    'Plotly Plotly', 'Plotly G10', 'Plotly T10', 'Plotly Alphabet',
    'Plotly Dark24', 'Plotly Light24',
  ],
  'CARTO Colors': [
    'CARTO Bold', 'CARTO Vivid', 'CARTO Prism', 'CARTO Pastel', 'CARTO Safe', 'CARTO Antique',
  ],
  /* 生信与工具：GitHub Primer 是前端仪表盘里用得最多的工具色，提到组首；
     UCSC / GSEA 是生信论文里被引最多的两套惯例色，紧随其后；
     Atlassian 与 IGV（51 色）用得少，垫底。 */
  '生物信息学与工具': [
    'GitHub Primer 17', 'UCSC Genome Browser 26', 'GSEA Broad 12',
    'COSMIC 十大特征 · 暗色版', 'COSMIC 突变特征替换签名',
    'Atlassian 分类八色', 'IGV 基因组浏览器 51 色',
  ],
  /* 主题与影视：Flat UI 是 Web 设计里最常用的一套界面色，护眼 / 舒适色是中文用户的高频
     需求；UChicago / LocusZoom / COSMIC 是学术与生信真在用的三套；影视主题（辛普森一家 /
     飞出个未来 / 瑞克和莫蒂 / 星际迷航 / 创：战纪）是长尾，整段垫底。 */
  '主题与影视色板': [
    'Flat UI', 'Flat UI · Flattastic', 'Flat UI · Aussie',
    '舒适十色', '护眼色',
    'UChicago 芝加哥大学', 'LocusZoom', 'COSMIC 癌症特征',
    '辛普森一家', '飞出个未来', '瑞克和莫蒂', '星际迷航', '创：战纪',
  ],
  /* 组内次序原则与上面几组一致：「最常被搜到的那套」排组首，长尾靠后——
     ECharts 在中文圈最常见，AntV G2 次之；Ant Design 排前、Material 垫底；
     Mocha 用得最多，Nord 次之；电影 / 美术馆配色是长尾，按数据顺序跟在其后。 */
  '主流图表库默认色': [
    'ECharts 默认色', 'AntV G2 分类十色', 'AntV G2 分类二十色', 'Highcharts 默认十色',
  ],
  'UI 框架主题色': ['Ant Design 主题色', 'Material Design 主色'],
  '开发者主题配色': [
    'Catppuccin Mocha', 'Nord 十六色', 'Catppuccin Macchiato', 'Catppuccin Frappé',
    'Catppuccin Latte', 'Dracula 官方色板',
  ],
  'khroma 定性色盘': [
    'land', 'nightfall', 'soil', 'pale', 'mediumcontrast', 'incandescent', 'discreterainbow',
  ],
  '最大可分辨度色盘': ['Kelly 最大对比 22 色', 'Glasbey 32 色', 'Polychrome 36 色'],
};
const PAL_SEC_RANK = Object.create(null);
PAL_SEC_ORDER.forEach((g, i) => { PAL_SEC_RANK[g] = i; });
const PAL_WITHIN_RANK = Object.create(null);
Object.entries(PAL_WITHIN_FIRST).forEach(([g, names]) => {
  const m = Object.create(null);
  names.forEach((n, i) => { m[n] = i; });
  PAL_WITHIN_RANK[g] = m;
});
const FLAT_SUB = {default: '', flattastic: 'Flattastic', aussie: 'Aussie'};
const FUN_NAME = {uchicago:'UChicago 芝加哥大学', cosmic:'COSMIC 癌症特征', locuszoom:'LocusZoom',
  simpsons:'辛普森一家', futurama:'飞出个未来', rickandmorty:'瑞克和莫蒂', startrek:'星际迷航', tron:'创：战纪'};

/* 来源分区 → 风格（学术 / 国风 / 现代）。这张表只管来源库那 243 张；
   策展区的 29 张仍以 data.js 里的 style 字段为准。 */
const STYLE_OF_GROUP = {
  '期刊色板 · ggsci': 'academic',
  'ColorBrewer 分类色': 'academic',
  'Paul Tol 系列': 'academic',
  'seaborn 系列': 'academic',
  'Tableau 官方色板': 'academic',
  'CARTO Colors': 'academic',
  'Plotly 分类色': 'academic',
  '生物信息学与工具': 'academic',
  '通用与无障碍': 'academic',
  'Matplotlib / D3 / 色盲安全': 'academic',
  'MATLAB 默认色': 'academic',
  'khroma 定性色盘': 'academic',
  '最大可分辨度色盘': 'academic',
  '主流图表库默认色': 'modern',
  'UI 框架主题色': 'modern',
  '开发者主题配色': 'modern',
  'Wes Anderson 电影配色': 'modern',
  'MetBrewer 美术馆配色': 'modern',
  '主题与影视色板': 'modern',
};
/* 风格是**分区级别**的判据，但例外表给气质不同的单开一个口子：
   GitHub Primer 与 Atlassian 分类八色是**产品界面**的设计系统色（与 Ant Design /
   Material Design 同类），不该按分区算成「学术」。键必须是真存在的色板名。 */
const STYLE_OVERRIDE = {
  'GitHub Primer 17': 'modern',
  'Atlassian 分类八色': 'modern',
};
/* 没配到的分区不猜：回落 'academic'（多色组合页的主体）并在控制台报一声——
   兜底敢这么粗，是因为下面那道自检会提前拦下「忘了登记」的情形（新分区必然
   要进某个用途分类的 sections，而 sections 必须在这里有登记）。 */
function styleOfGroup(grp) {
  const s = STYLE_OF_GROUP[grp];
  if (s) return s;
  console.warn('[palettes] 来源分区未登记风格（按 academic 处理）：' + grp);
  return 'academic';
}

/* ===== 顺序型色板名单（连续渐变盘）===== */
/* 判定「一张色板是定性盘还是连续量盘」的唯一依据：定性盘两两判（ΔE2000 ≥ 5），连续
   渐变盘只判**非相邻**档位（相邻档位本就该接近，拿定性盘的尺子判它们是误报）。全库连续
   渐变盘只有策展区这 7 张，其余 265 张是分类用色板；名单宁可少写（漏登记是从严）。 */
const SEQ_PALETTES = new Set([
  '灰度打印友好',   // 明度等距四档（L*≈0/25/50/75），黑白打印的分档盘
  '地质分层',       // 地层图常用的土质色带，连续渐变分档
  '青花瓷',         // 青花瓷釉色的深浅层次
  '水墨丹青',       // 墨分五色，浓淡相宜
  '江南烟雨',       // 粉墙黛瓦，低饱和单色渐变
  '冷色渐变',       // 由深蓝到浅青，适合表示强度递增
  '美拉德',         // 秋日棕橘系，复古温润的单色渐变
]);
/* 这张色板是不是「连续量盘」——决定用哪把尺子判色觉可区分度。
   顺序盘 → 非相邻档位；其余 → 两两任意两色。 */
function isSeqPalette(name) {
  return SEQ_PALETTES.has(name);
}
/* 自检：**每个被用途分类收编的来源分区都必须登记了风格**——风格还决定角标上的词与搜
   「学术 / 国风 / 现代」能命中谁，忘了登记 = 新来源库顶着「学术」的标签。
   「是否被分类收编」不能只看 sections（分类可用 names 点名收编），否则会误报。 */
(function checkStyleCoverage() {
  const sections = new Set();
  const named = new Set();
  SCOPE_CATS.forEach(c => {
    (c.sections || []).forEach(g => sections.add(g));
    (c.names || []).forEach(n => named.add(n));
  });
  sections.forEach(g => {
    if (!STYLE_OF_GROUP[g]) {
      console.warn('[palettes] 来源分区已进用途分类但未登记风格：' + g +
        '（STYLE_OF_GROUP 里补一行，否则它的色板会被当成「学术」）');
    }
  });
  /* 分区被分类收编 = 它在某个分类的 sections 里，或它的色板被某个分类点名 */
  const covered = g => {
    if (sections.has(g)) return true;
    const items = (DATA.pals || {})[g];
    if (!items) return g === '主题与影视色板';   // 主题与影视是前端拼出来的分区，不在 DATA.pals
    return Object.keys(items).some(n => named.has(n));
  };
  Object.keys(STYLE_OF_GROUP).forEach(g => {
    if (!covered(g)) {
      console.warn('[palettes] STYLE_OF_GROUP 里的分区没被任何用途分类收编：' + g);
    }
  });
})();

/* 把全站色板摊平成统一结构：{name, colors, desc, demo, style, group} */
function buildPaletteIndex() {
  const list = [];
  // 同时预登记进 PAMAP：筛选把卡片藏起来时，收藏页仍能按名取到色值
  const push = (name, colors, desc, demo, style, group) => {
    regPal(name, colors);
    list.push({name, colors, desc, demo, style, group});
  };
  DATA.curated.forEach(p => push(p.name, p.colors, p.desc, p.demo, p.style, '精选策展'));
  Object.entries(DATA.pals || {}).forEach(([grp, items]) => {
    Object.entries(items).forEach(([name, v]) =>
      push(name, v.c, v.d, 'line', STYLE_OVERRIDE[name] || styleOfGroup(grp), grp));
  });
  /* flatui / fun / comfy 三段按**每一套自己的来路**分组，不按 data.js 的段名走：
     UChicago / COSMIC / LocusZoom 归「生物信息学与工具」（与 UCSC / GSEA / IGV 同族），
     辛普森一家等流行文化主题色才留「主题与影视色板」。 */
  const THEME_GROUP = '主题与影视色板';
  const FUN_GROUP = {
    uchicago: '生物信息学与工具', cosmic: '生物信息学与工具', locuszoom: '生物信息学与工具',
  };
  Object.entries(DATA.ds.flatui || {}).forEach(([k, v]) => {
    push(k === 'default' ? 'Flat UI' : 'Flat UI · ' + (FLAT_SUB[k] || k), v, '', 'bar',
      styleOfGroup(THEME_GROUP), THEME_GROUP);
  });
  Object.entries(DATA.fun).forEach(([k, pairs]) => {
    // fun 系列在 data.js 中存裸 HEX（无 #）——此处统一归一，下游一律见带 # 的 HEX
    const grp = FUN_GROUP[k] || THEME_GROUP;
    push(FUN_NAME[k] || k, pairs.map(pr => [pr[0], '#' + String(pr[1]).replace(/^#/, '').toUpperCase()]),
      '', 'bar', styleOfGroup(grp), grp);
  });
  Object.entries(DATA.comfy).forEach(([k, v]) =>
    push(k, v, '', 'line', styleOfGroup(THEME_GROUP), THEME_GROUP));
  /* 色板名是站内的主键（PAMAP / PAL_META / SCENE_OF_PAL 都按名字索引）：重名会让
     两个色板共用一份元数据（色数 / 色调 / 场景），表现是「徽标说 N 条、筛出 M 条」。
     这里再报一次重名，覆盖 fun 系列（名字来自 JS 侧映射，不在 data.js 里）。 */
  const seenName = Object.create(null);
  list.forEach(p => {
    if (seenName[p.name]) {
      console.warn('[palettes] 色板重名：' + p.name + '（' + seenName[p.name] + ' / ' + p.group + '）');
    }
    seenName[p.name] = p.group;
  });
  return list;
}
const PAL_INDEX = buildPaletteIndex();
/* 例外表也守一道：STYLE_OVERRIDE 的键必须是真存在的色板名——
   改名后忘了改这里，那套配色会静默地落回分区的风格值（没人会看见）。 */
(function checkStyleOverride() {
  Object.keys(STYLE_OVERRIDE).forEach(n => {
    if (!PAL_INDEX.some(p => p.name === n)) {
      console.warn('[palettes] STYLE_OVERRIDE 里的色板名不存在：' + n);
    }
  });
})();
/* 顺序盘名单也守一道：登记的色板必须真的存在，且真的明度单调。
   写错名字（改名后忘了同步）会让这张盘悄悄退化成「按两两判」——
   那是安全的一侧，但结论与文案会对不上；明度不单调则说明登记本身错了。 */
(function checkSeqPaletteCoverage() {
  /* isLMonotoneRamp 住在 05-preview.js（本文件在它之前加载）：只加载本文件的检查脚本
     （check_registry.py 的 node 壳）里没有它，这时跳过「明度单调」这一项，但「色板名
     存在」照查——直接调用会 ReferenceError 把整个脚本打断。 */
  const hasMono = typeof isLMonotoneRamp === 'function';
  SEQ_PALETTES.forEach(n => {
    const p = PAL_INDEX.find(x => x.name === n);
    if (!p) { console.warn('[palettes] 顺序盘名单里的色板在库里不存在：' + n); return; }
    if (hasMono && !isLMonotoneRamp(p.colors))
      console.warn('[palettes] 顺序盘名单里的色板明度并不单调（判据可能写错了）：' + n);
  });
})();
/* 「推荐顺序」的唯一排序口径：先按来源分区的常用度（PAL_SEC_ORDER），再按组内常用
   色板表（PAL_WITHIN_FIRST），最后用数据原始顺序稳定兜底。 */
PAL_INDEX.forEach((p, i) => { p._dataOrder = i; });
const palSecRank = g => Object.prototype.hasOwnProperty.call(PAL_SEC_RANK, g) ? PAL_SEC_RANK[g] : 99;
const palWithinRank = p => {
  const m = PAL_WITHIN_RANK[p.group];
  return (m && Object.prototype.hasOwnProperty.call(m, p.name)) ? m[p.name] : 100;
};
PAL_INDEX.sort((a, b) =>
  palSecRank(a.group) - palSecRank(b.group) ||
  palWithinRank(a) - palWithinRank(b) ||
  a._dataOrder - b._dataOrder);
/* ===== 色数分档 ===== */
/* 真实分布跨 3…51 色，固定档位比「6 色+」更可预期。 */
const COUNT_BUCKETS = [
  {v:'3',    label:'3 色',    test:n=>n===3},
  {v:'4',    label:'4 色',    test:n=>n===4},
  {v:'5',    label:'5 色',    test:n=>n===5},
  {v:'6-8',  label:'6–8 色',  test:n=>n>=6&&n<=8},
  {v:'9-10', label:'9–10 色', test:n=>n>=9&&n<=10},
  {v:'11+',  label:'11 色+',  test:n=>n>=11},
];
/* 落在哪一档。认不出来时返回 **null**，不是硬塞进「3 色」：库里最少的色板也有 3 色，
   认不出只可能是**会话临时色板**（图片取色）只剩 1–2 个主色——硬标成「3 色」会让它
   在「3 色」这一档冒出来，而卡片脚注写着「2 色」。与 toneOf 的分档规矩一致。 */
function countBucket(n) { const b = COUNT_BUCKETS.find(b => b.test(n)); return b ? b.v : null; }
const COUNT_LABEL = {}; COUNT_BUCKETS.forEach(b => COUNT_LABEL[b.v] = b.label);
/* 多色组合的排序方式（筛选面板「排序」下拉，curState.sort），标签与单色页
   （COLOR_SORT_LABEL）、色阶页（RAMP_SORT_LABEL）**同一套写法**：默认档叫「推荐顺序
   （常用优先）」、键一律 'pop'；属性档是「属性名 + 方向」，具体口径写在 option 的 title 里。 */
const SORT_LABEL = {pop:'推荐顺序（常用优先）', 'n-asc':'色数 少 → 多', 'n-desc':'色数 多 → 少', name:'按名称（拼音 / 字母序）', cvd:'色盲安全优先'};

/* 场景方案反向索引：色板名 → 出现在哪些场景里。存的是**粗组 key**（下拉只有粗组
   这一层）；同一粗组里的多个细方案只算一次，否则分面计数会多计，徽标数与实际
   命中数对不上（契约：徽标 = 点它之后看到的条数）。 */
const SCENE_OF_PAL = Object.create(null);
/* 场景名进搜索域：搜「剂量梯度」要能命中推荐它的色板，搜「热图」要能命中热图那一组。
   收三样：粗组名（SCENE_GROUP_LABEL，下拉里看得见的那个）、细场景全名
   （DATA.schemes 的 scene）、细场景短名（SCENE_LABEL）。 */
const SCENE_WORDS_OF_PAL = Object.create(null);
/* 同一套场景名也给色阶用：场景方案里推荐的色阶（「连续强度」→ viridis/magma/
   cividis/Blues）也是界面上看得见的名字——搜「浓度」应当找得到它们。
   色阶类型的搜索口径在 07-collections.js 的 rampMatchQ()，它读这张表。 */
const CMAP_SCENE_WORDS = Object.create(null);
/* 粗组 key → 该组各细场景的用法说明：一句 why 的唯一去处是「场景」下拉选项与
   已生效条件 chip 的悬停提示。与上面几张表同源同一次遍历。 */
const SCENE_WHY_OF_GROUP = Object.create(null);
(DATA.schemes || []).forEach(sc => {
  const g = SCENE_GROUP_OF[sc.scene] || sc.scene;
  const words = (SCENE_GROUP_LABEL[g] || '') + ' ' + sc.scene + ' ' + (SCENE_LABEL[sc.scene] || '');
  (sc.pals || []).forEach(n => {
    const arr = (SCENE_OF_PAL[n] = SCENE_OF_PAL[n] || []);
    if (arr.indexOf(g) < 0) arr.push(g);
    (SCENE_WORDS_OF_PAL[n] = SCENE_WORDS_OF_PAL[n] || []).push(words.toLowerCase());
  });
  (sc.maps || []).forEach(m => {
    (CMAP_SCENE_WORDS[m] = CMAP_SCENE_WORDS[m] || []).push(words.toLowerCase());
  });
  if (sc.why) {
    const arr = (SCENE_WHY_OF_GROUP[g] = SCENE_WHY_OF_GROUP[g] || []);
    arr.push(scnLabel(sc.scene) + '：' + sc.why);
  }
});

/* PAL_META：每张色板的色数、色数档、所属场景、色调、原始序号——一次算好，筛选时直接查 */
const PAL_META = Object.create(null);
PAL_INDEX.forEach((p, i) => {
  PAL_META[p.name] = {
    n: p.colors.length,
    bucket: countBucket(p.colors.length),
    scenes: (SCENE_OF_PAL[p.name] || []).slice(),
    tone: toneOf(p.colors),
    i: i,
  };
});

/* 分类成员表：来源分区 ∪ 具名色板 ∪ 场景方案推荐色板。建表放在 PAL_INDEX /
   SCENE_OF_PAL / PAL_META 之后（分类成员要按「来源分区」与「场景方案」两路去取）。
   分类之间允许重叠，但**并集必须覆盖全部色板**：漏掉一张 = 那张色板再也筛不出来。 */
const CAT_MEMBERS = Object.create(null);
/* 分类名 → 命中它的色板（搜索用：下拉里看得见的名字，搜索必须认） */
const CAT_WORDS_OF_PAL = Object.create(null);
/* 在用分类与退役分类共用同一套建表逻辑：退役分类的成员表必须与它撤下时**一模一样**，
   否则已分享的链接还原出来的就不是那几张（链接没报错，内容却变了——更难察觉）。 */
[SCOPE_CATS, RETIRED_CATS].forEach(list => list.forEach(c => {
  CAT_LABEL[c.key] = c.label;
  const set = new Set();
  c.sections.forEach(g => {
    PAL_INDEX.forEach(p => { if (p.group === g) set.add(p.name); });
  });
  c.names.forEach(n => {
    if (PAMAP[n]) set.add(n);
    else console.warn('[palettes] 分类「' + c.label + '」点名了不存在的色板：' + n);
  });
  c.scenes.forEach(s => {
    PAL_INDEX.forEach(p => {
      const sc = PAL_META[p.name] ? PAL_META[p.name].scenes : [];
      if (sc.indexOf(s) >= 0) set.add(p.name);
    });
  });
  CAT_MEMBERS[c.key] = set;
  /* 分类名进搜索域：下拉里看得见的名字，搜索必须认。退役分类用它的分类名
     建词——「打印与色盲安全」这样的词仍要能搜到。 */
  (c.words || [c.label]).forEach(w => {
    const lw = w.toLowerCase();
    set.forEach(n => {
      const arr = (CAT_WORDS_OF_PAL[n] = CAT_WORDS_OF_PAL[n] || []);
      arr.push(lw);
    });
  });
}));
/* 自检：并集必须覆盖每一张色板——分类轴是唯一能整批筛掉色板的轴，
   漏一张就是静默的功能缺失（用户只在少结果时才发现）。
   只算**在用分类**：退役分类与两个 legacy 折算项都是并集，把它们算进来会让这条
   核对恒真（在用分类漏一张，legacy 项照样兜住）——那样的守门等于没有守门。 */
(function checkCatCoverage() {
  const covered = new Set();
  SCOPE_CATS.forEach(c => CAT_MEMBERS[c.key].forEach(n => covered.add(n)));
  PAL_INDEX.forEach(p => {
    if (!covered.has(p.name)) console.warn('[palettes] 色板未归入任何分类：' + p.name);
  });
  /* 退役分类也不能留下孤儿：撤下一个分类若顺手把它的色板也从所有在用分类里撤走，
     那批色板在下拉里就再也筛不出来了（用户只看到「全都不对」）。 */
  RETIRED_CATS.forEach(c => CAT_MEMBERS[c.key].forEach(n => {
    if (!covered.has(n)) {
      console.warn('[palettes] 退役分类「' + c.label + '」里的色板不在任何在用分类里：' + n);
    }
  }));
})();
/* 链接里的 sty= → 等价的用途分类键，已分享的链接不能就此失灵：sty=guofeng → 'guofeng'；
   sty=modern → 'legacy-modern'（现代 ∪ 电影 ∪ 美术馆 ∪ 网页与开发主题，122 张）；
   sty=academic → 'legacy-academic'（跨四格，按「学术」的**意图**还原——这层语义本身是错的）。 */
/* 无原型对象：键名来自链接（不可信输入），普通对象上 '__proto__' / 'constructor'
   命中的是继承来的东西（truthy），会把「不存在的风格名」当成合法折算值。
   与本文件其它来源表（SOURCE_GROUP_OF / SCENE_GROUP_OF）同一口径。 */
const LEGACY_STY_TO_CAT = Object.assign(Object.create(null), {
  academic: 'legacy-academic', guofeng: 'guofeng', modern: 'legacy-modern'
});
const LEGACY_ACADEMIC_CATS = ['paper', 'chart', 'dash', 'medbio'];
const LEGACY_MODERN_CATS = ['modern', 'film', 'museum', 'web'];
/* 两个折算键的成员表：取在用分类的并集（不去重——同一张色板在几个分类里
   都出现，正是分类之间允许重叠的原义）。
   注意：**两个集合的张数必须不变**（144 / 122）——撤格只挪成员、不减成员，
   还原出来的才是那批色板。 */
[['legacy-academic', LEGACY_ACADEMIC_CATS], ['legacy-modern', LEGACY_MODERN_CATS]]
  .forEach(([key, cats]) => {
    const s = new Set();
    cats.forEach(k => (CAT_MEMBERS[k] || new Set()).forEach(n => s.add(n)));
    CAT_MEMBERS[key] = s;
  });
CAT_LABEL['legacy-academic'] = '学术（旧链接）';
CAT_LABEL['legacy-modern'] = '现代（旧链接）';
/* 只在旧链接状态下存在、不进下拉常规选项的分类键：两个 legacy 折算项 +
   三个退役分类（cat=print / dev / stage 的链接仍要能还原）。 */
const LEGACY_CAT_KEYS = ['legacy-academic', 'legacy-modern', 'print', 'dev', 'stage'];
/* 分类的悬停说明：它收编了哪些来源分区 / 场景方案，各细场景的用法说明也一并列出
   （那句 why 的去处就在这里）。 */
function catGuide(key) {
  if (!key || key === 'all' || key === 'custom') return '';
  /* sty=academic 落到 'legacy-academic' 上——它不在 SCOPE_CATS 里，说明单独写
     （它不是「用途」的一个常规分类，是一次性还原状态）。 */
  if (key === 'legacy-academic') {
    return 'sty=academic 的等价还原：论文与期刊图表 ∪ 统计与通用图表 ∪ 仪表盘与地图 ∪ 医学与生信（' +
           (CAT_MEMBERS[key] ? CAT_MEMBERS[key].size : 0) + ' 张）';
  }
  if (key === 'legacy-modern') {
    return 'sty=modern 的等价还原：现代与流行色 ∪ 电影与插画配色 ∪ 美术馆藏画配色 ∪ 网页与开发主题（' +
           (CAT_MEMBERS[key] ? CAT_MEMBERS[key].size : 0) + ' 张）';
  }
  /* 退役分类：说清它去了哪儿（用户点开这类链接时看到的是这一句）。 */
  const retired = RETIRED_CATS.find(x => x.key === key);
  if (retired) {
    return RETIRED_CAT_NOTE[key] + '（' + (CAT_MEMBERS[key] ? CAT_MEMBERS[key].size : 0) + ' 张）';
  }
  const c = SCOPE_CATS.find(x => x.key === key);
  if (!c) return '';
  const parts = [];
  if (c.sections.length) parts.push('来源：' + c.sections.map(s => secLabel(s)).join('、'));
  if (c.names.length) parts.push('精选：' + c.names.join('、'));
  /* 场景说明 = 收编的场景组（scenes，带成员）+ 只挂说明的提示组（tips）——
     两组的用法说明（why）都列出来，14 条方案的说法一条不落。 */
  const sceneKeys = (c.scenes || []).concat(c.tips || []);
  if (sceneKeys.length) {
    const whys = [];
    sceneKeys.forEach(s => { (SCENE_WHY_OF_GROUP[s] || []).forEach(w => whys.push(w)); });
    parts.push('场景：' + sceneKeys.map(s => SCENE_GROUP_LABEL[s] || s).join('、') +
               (whys.length ? '｜' + whys.join('｜') : ''));
  }
  const n = CAT_MEMBERS[key] ? CAT_MEMBERS[key].size : 0;
  return parts.join('｜') + '｜共 ' + n + ' 张色板（分类之间有重叠）';
}

/* 统一筛选：用途 / 来源 / 场景 / 色数 / 色调 / 色盲安全 / 搜索，各条件对全部分区同时生效。
   skip 用于分面计数：算某个维度的分面时跳过该维度本身。会话临时色板（图片取色）与来源 /
   场景 / 用途 / 色盲审计无关，一律跳过；色数 / 色调 / 搜索是色值属性，照常生效。 */
function passFilter(p, isSession, skip, qOverride) {
  const n = p.colors.length;
  /* 分类轴（用途）：会话临时色板（图片取色）不受它约束——取来的颜色没有出处也没有
     用途，套上分类只会把它藏掉。旧链接状态（cat='custom'）走下面 source / scene
     那两条精确还原的路。风格轴不在筛选之列，这里没有 style 条件。 */
  if (!isSession && skip !== 'cat' && curState.cat !== 'all' && curState.cat !== 'custom') {
    const set = CAT_MEMBERS[curState.cat];
    if (!set || !set.has(p.name)) return false;
  }
  /* 来源 / 场景这两条精确还原的路只由链接里的 src= / scn= 带着，在**算「用途」这一维的分面数时也要跳过**：选一个
     用途分类 = 同时清掉来源与场景（见 #curScope 的 change 处理器），徽标若还按旧约束算，
     就会「徽标写 8、点下去看到 21」——徽标 = 点它之后真实看到的条数。 */
  if (!isSession && skip !== 'source' && skip !== 'cat' && curState.source !== 'all' && sourceGroupOf(p.group) !== curState.source) return false;
  /* 场景是**推荐关系**（这套色适合画什么），不是分类：272 张色板里只有 40 张被方案
     引用过，选任一场景时另外 232 张都不出现——方案没推荐过的色板本就不该被
     「适合本场景」捞出来。「全部场景」仍是 272，11 个粗组徽标加起来只有 57。 */
  if (!isSession && skip !== 'scene' && skip !== 'cat' && curState.scene !== 'all') {
    const sc = PAL_META[p.name] ? PAL_META[p.name].scenes : [];
    if (sc.indexOf(curState.scene) < 0) return false;
  }
  if (skip !== 'count' && curState.count !== 'all') {
    const b = PAL_META[p.name] ? PAL_META[p.name].bucket : countBucket(n);
    if (b !== curState.count) return false;
  }
  if (skip !== 'tone' && curState.tone !== 'all') {
    const t = PAL_META[p.name] ? PAL_META[p.name].tone : toneOf(p.colors);
    if (t !== curState.tone) return false;
  }
  if (skip !== 'cvd' && !isSession && curState.cvdSafe && !cvdAudit(p.colors, isSeqPalette(p.name)).pass) return false;
  // qOverride 供 sectionTotal() 这类「按指定搜索词实算」的调用使用；
  // 不传（undefined）时仍读当前全局搜索词， facetCounts 的既有调用无需改动。
  const q = qOverride === undefined ? curState.q : qOverride;
  if (skip !== 'q' && q && !palMatchQ(p, q)) return false;
  return true;
}

/* 色板的搜索判定：名称 / 说明 / 来源名 / **粗来源组名** / 通俗别名 / 色调词 / **场景名**
   （搜「剂量梯度」命中推荐它的色板）/ HEX 反查——界面上看得见的名字，搜索必须认。
   passFilter 与类型轴条数（renderTypeCounts）共用同一套判定，两处口径不能分叉。 */
function palMatchQ(p, qRaw) {
  const q = (qRaw || '').trim().toLowerCase();
  if (!q) return true;
  const meta = PAL_META[p.name] || {};
  const nick = PAL_NICK[p.name] || '';
  const toneWord = TONE_ZH[meta.tone] || '';
  const grp = p.group || '';
  const grpAlias = grp ? (SEC_SEARCH_ALIAS[grp] || '') : '';
  /* 粗来源组名也在搜索域里：下拉里写着「学术图表库」，搜这个词就该有结果——
     界面上看得见的名字，搜索必须认。 */
  const grpCoarse = grp ? (SOURCE_GROUP_LABEL[sourceGroupOf(grp)] || '') : '';
  const sceneWords = SCENE_WORDS_OF_PAL[p.name] || [];
  /* 分类名（用途）也在搜索域里——下拉里写着「国风与传统文化」，搜这个词就该有结果
     （与来源粗组名同一条规矩：界面上看得见的名字，搜索必须认）。 */
  const catWords = CAT_WORDS_OF_PAL[p.name] || [];
  /* 面板上**看得见**的分面名都要能搜到——「学术 / 国风 / 现代」「3 色 / 6–8 色」…
     这些字就写在按钮上，搜不到它们，用户只会以为功能坏了。 */
  const styleWord = styleName[p.style] || '';
  const countWord = COUNT_LABEL[meta.bucket] || '';
  /* 改名前的名字也在搜索域里（DESIGN §3.1 的约定：改名必配 PAL_RENAME 折算、
     **旧名进搜索域**）。色阶侧有 RAMP_OLDNAME_OF 这一套，色板侧缺这一套：
     折算表能保住老收藏与老链接，却保不住老名字的**搜索**——
     搜「物理 Fermi 面常用」0 命中，而那张卡明明还在库里、也还在用户的收藏里。
     旧名从 PAL_RENAME 反查得到（PAL_OLDNAMES_OF，见 02-store.js），改名时不必
     再手工往别名表里补一遍。 */
  const oldNames = PAL_OLDNAMES_OF[p.name] || [];
  const hitText = p.name.toLowerCase().includes(q) ||
    (p.desc || '').toLowerCase().includes(q) ||
    nick.toLowerCase().includes(q) ||
    oldNames.some(n => n.toLowerCase().includes(q)) ||
    (grp ? (secLabel(grp).toLowerCase().includes(q) || grp.toLowerCase().includes(q)) : false) ||
    grpAlias.toLowerCase().includes(q) ||
    grpCoarse.toLowerCase().includes(q) ||
    sceneWords.some(w => w.includes(q)) ||
    catWords.some(w => w.includes(q)) ||
    toneWord.includes(q) ||
    styleWord.includes(q) ||
    countWord.includes(q);
  const hitHex = /^#?[0-9a-f]{6}$/.test(q) &&
    p.colors.some(c => (hexOf(c) || '').slice(1).toLowerCase() === q.replace(/^#/, ''));
  return hitText || hitHex;
}

/* 多色组合的命中数：全库色板 + 会话临时色板（图片取色）。
   类型轴徽标、分面计数、结果区计数三处必须同一个数——临时色板三处都要算进去。 */
function palHits(qOverride) {
  return PAL_INDEX.filter(p => passFilter(p, false, undefined, qOverride)).length +
    SESSION_PALS.filter(p => passFilter(p, true, undefined, qOverride)).length;
}

/* 分面计数与「全部」徽标的取数范围：全库色板 + 会话临时色板。
   临时色板是结果区真实显示的一部分（渲染时排在最前），只数 PAL_INDEX 会与结果区
   对不上。这里统一走一遍两条来源，两处计数与结果区恒等。 */
function palPool() {
  return PAL_INDEX.map(p => [p, false]).concat(SESSION_PALS.map(p => [p, true]));
}

/* 类型轴上的条数：**切到那一类会看到多少条**（该类自己的条件 + 当前搜索词）。
   口径与结果区一致——按钮上的数字就是点进去之后的命中数，不必点进去才知道。
   零命中的一类变暗：一眼看出「这边没有，去那边」。 */
function renderTypeCounts() {
  const q = (curState.q || '').trim().toLowerCase();
  const hits = {
    pal: palHits(),
    ramp: (typeof GRAD_ALL !== 'undefined')
      ? GRAD_ALL.filter(en => rampPass(en, { cat: FACET.grCat, type: FACET.grType, cvd: FACET.grCvd, q: q })).length
      : 0,
    color: (typeof CFG_COLOR !== 'undefined')
      ? CFG_COLOR.items.filter(it => colorPass(it, {
          src: FACET.colSrc, hue: FACET.colHue, light: FACET.colLight,
          chroma: FACET.colChroma, readable: !!FACET.colReadable, q: q
        })).length
      : 0,
  };
  $$('#typeBtns .fbtn').forEach(b => {
    const n = hits[b.dataset.v];
    if (n === undefined) return;
    /* 单位按这一类东西本身：多色组合=组色板 / 色阶=条 / 单色=种颜色。
       与结果区抬头同一套词（countUnit 的 '组' / '条' / '种颜色'）。 */
    const unit = countUnit(b.dataset.v);
    setBtnCount(b, n, unit);
    b.classList.toggle('zero', n === 0);
  });
}

/* 分面计数：算出每个维度各选项的「若改选这个选项，还剩多少张」。
   取数范围 = palPool()（全库 + 会话临时色板）；计数语义 = 点它之后结果区**实际显示**多少张。
   会话临时色板不受来源 / 场景筛选影响，这两维的每个选项都要算它，色调 / 色数按自己的值归档。 */
function facetCounts() {
  const fc = {cat:{}, count:{}, tone:{}};
  const bump = (o, k) => { o[k] = (o[k] || 0) + 1; };
  const pool = palPool();
  const lib = pool.filter(([, sess]) => !sess);
  const sess = pool.filter(([, s]) => s);
  /* 分类轴（用途）：一张色板可同时属于多个分类（既论文又大屏），所以它会被计进它所属的
     **每一个**分类——徽标口径仍是「点它之后看到的条数」，分类之间重叠不改变这一点。 */
  lib.forEach(([p]) => {
    if (!passFilter(p, false, 'cat')) return;
    Object.keys(CAT_MEMBERS).forEach(k => {
      if (CAT_MEMBERS[k].has(p.name)) bump(fc.cat, k);
    });
  });
  lib.forEach(([p]) => {
    if (!passFilter(p, false, 'count')) return;
    /* 档位为 null 的色板（只有会话临时色板会这样，库里最少的也有 3 色）
       不进任何一档——bump 一个 null 键会造出一个界面上根本不存在的档。 */
    const b = PAL_META[p.name].bucket;
    if (b) bump(fc.count, b);
  });
  lib.forEach(([p]) => {
    if (passFilter(p, false, 'tone')) {
      const t = PAL_META[p.name].tone;
      if (t) bump(fc.tone, t);
    }
  });
  // 临时色板：不受来源 / 场景筛选影响 → 这两维的**每个**选项下都算它；
  // 用途 / 色调 / 色数按自己的值归档（它确实受这几个筛选约束）。
  /* 选项值按**面板全集**枚举（SCOPE_CATS 的 9 个在用分类，外加只在旧链接态下才会
     出现的退役分类与 legacy 折算项——它们的选项同样会渲染出来），不是「库里当前
     还有存活者的值」：按存活键补数会让零命中的选项键根本不存在（徽标显示 0 并变暗），
     而结果区在该选项下照样渲染临时色板——契约是「徽标 = 点它之后看到的条数」。 */
  const sessSurvives = dim => sess.filter(([p]) => passFilter(p, true, dim)).length;
  const nCat = sessSurvives('cat');
  /* ⚠ 三张表拼起来的键**要去重**：三个退役分类（print / dev / stage）既在
     RETIRED_CATS 里、又在 LEGACY_CAT_KEYS 里各出现一次——不去重的话，
     这三个分类的徽标把临时色板数加两遍（徽标写 10、点下去只看到 9），
     坏了「徽标 = 点它之后真实看到的条数」这条契约。 */
  const catOptKeys = Array.from(new Set(SCOPE_CATS.map(c => c.key)
    .concat(RETIRED_CATS.map(c => c.key), LEGACY_CAT_KEYS)));
  catOptKeys.forEach(k => { fc.cat[k] = (fc.cat[k] || 0) + nCat; });
  sess.forEach(([p]) => {
    if (!passFilter(p, true, 'count')) return;
    /* 1–2 色的临时色板没有档位（见 countBucket 的注释）→ 不进任何一档 */
    const b = countBucket(p.colors.length);
    if (b) bump(fc.count, b);
  });
  sess.forEach(([p]) => {
    if (!passFilter(p, true, 'tone')) return;
    const t = toneOf(p.colors);
    if (t) bump(fc.tone, t);
  });
  return fc;
}

/* 「全部」选项的徽标口径 = 其它条件保持、清掉本维度后的命中数
   （与分面计数同一 passFilter skip 语义，也等于点「全部」后真实看到的结果数）。
   取数范围同样是 palPool()：临时色板在结果区里，「全部」就必须把它算进去。 */
function passAllBut(dim) {
  return palPool().filter(([p, sess]) => passFilter(p, sess, dim)).length;
}

/* 搜索相关度：完全同名 → 名字 / 别名以词开头 → 只是包含。
   与单色页的 colorSearchRank（07）、色阶页的 rank（07）同一套口径：0 = 完全同名，
   1 = 词首命中，2 = 只是包含——同一个搜索动作在三页上给出同样的排序。 */
function palSearchRank(p, q) {
  /* 用三页共用的 searchRank（见 01-color-science.js）：主字段 = 名字与别名。
     说明 / 来源组 / 场景词 / 分类词 / 色调词 / 风格词 / 色数词只管**能不能命中**
     （过滤层），不参与排序——命中它们只说明「它属于某一类」。
     ⚠ 别名（PAL_NICK 的值）是**空格分隔的一整串**：整串当成一个字段的话，
     「词首命中」这一档对别名**永久失效**（搜「python」时只能落到「只是包含」那档）。
     所以别名要**拆成一个个词**再交给 searchRank（整串也留着，多词短语照样能命中）。 */
  const nick = PAL_NICK[p.name] || '';
  const words = nick ? nick.split(/\s+/).filter(Boolean) : [];
  return searchRank([p.name].concat(words, nick ? [nick] : []), q);
}

/* 排序：搜索词存在时相关度是第一键，当前排序方式降为次键，最后按数据原序兜底。 */
function sortItems(items) {
  const arr = items.slice();
  const idx = p => PAL_META[p.name].i;
  /* 当前排序方式的比较器（**次键**）：同档内按它排，
     搜索不会把用户选好的排序整个顶掉——与另两页同一口径。 */
  const cmp = (a, b) => {
    if (curState.sort === 'n-asc') return PAL_META[a.name].n - PAL_META[b.name].n || idx(a) - idx(b);
    if (curState.sort === 'n-desc') return PAL_META[b.name].n - PAL_META[a.name].n || idx(a) - idx(b);
    if (curState.sort === 'name') return a.name.localeCompare(b.name, 'zh-Hans-CN') || idx(a) - idx(b);
    if (curState.sort === 'cvd') {
      const ca = cvdAudit(a.colors, isSeqPalette(a.name)), cb = cvdAudit(b.colors, isSeqPalette(b.name));
      if (ca.pass !== cb.pass) return ca.pass ? -1 : 1;              // 通过审计的排前面
      const ma = ca.min == null ? -1 : ca.min, mb = cb.min == null ? -1 : cb.min;
      return mb - ma || idx(a) - idx(b);                            // 再按最小色差从大到小
    }
    return idx(a) - idx(b);                                         // 推荐顺序 = 数据原序（策展 + 常用度）
  };
  const q = (curState.q || '').trim().toLowerCase();
  if (!q) {
    if (curState.sort === 'pop') return items;   // 推荐顺序 = 数据原序，直接给原数组
    arr.sort(cmp);
    return arr;
  }
  /* 有搜索词时相关度是**第一键**，当前排序方式降为次键
     （与单色页 / 色阶页的口径一致：搜 red 时先给完全同名的 red）。 */
  const ranks = new Map();
  items.forEach(p => ranks.set(p, palSearchRank(p, q)));
  arr.sort((a, b) => (ranks.get(a) - ranks.get(b)) || cmp(a, b));
  return arr;
}

/* 色板结果区是一条扁平网格：没有二级分区，也没有 <details> 折叠；来源信息下沉到
   每张卡片的角标（palBadge），顺序沿用 PAL_INDEX（策展 → 标准库 → 主题与影视）。 */
function palBadge(p) {
  if (p.group === '精选策展') {
    /* style 来自 data.js 的策展段（手写维护的数据，不是机器生成的）：
       拼进 class 属性与文本前一律走 esc()——同一函数下面那条分支对来源名
       就是这么做的，两条分支不该一个转一个不转。 */
    return '<span class="badge ' + esc(p.style || '') + '">' + esc(styleName[p.style] || p.style || '') + '</span>';
  }
  /* 「这组是干什么的」说明（SEC_SEARCH_TITLE）挂在**卡片角标**的 title 上——
     角标显示的正是细来源名，说明挂在它自己身上才对得上号；
     下拉的 title 改说「这一组覆盖哪些细来源」。 */
  return '<span class="badge src" title="' + esc(SEC_SEARCH_TITLE[p.group] || p.group) + '">' +
    esc(secLabel(p.group)) + '</span>';
}

/* 卡片角标上的**文字**（给无障碍名用）：策展色板显示风格（学术 / 国风 / 现代），
   库里其它色板显示来源分组名（ColorBrewer 分类色…）——
   与角标上看得见的字一一对应，不另编一套说法。 */
function palBadgeLabel(p) {
  if (p.group === '精选策展') return styleName[p.style] || p.style || '';
  return secLabel(p.group) || '';
}

/* 渲染精选配色页：会话临时色板置顶，其后是全库色板（扁平网格）。
   opts.keepPreview：搜索时为 true —— 搜索是「找东西」的动作，
   不该把用户正在看的预览换掉（见下方「当前案例不在筛选结果中」那段）。 */
function renderPals(opts) {
  const grid = $('#curGrid');
  const keepPreview = !!(opts && opts.keepPreview);
  /* 网格容器不在时不抛错（抛错 → setContent 没有兜底 → 结果区一片空白、
     #curCnt 留着上一页的条数），降级成「如实汇报 0 条」+ 空态。
     容器不在的情形与 07 的 renderGrad 相同：离线缓存里的 index.html 与脚本不是同一版。 */
  if (!grid) {
    renderResultCnt(0, countUnit('pal'));
    reportEmptyState('pal', 0);
    return;
  }
  grid.innerHTML = '';
  let shown = 0, firstName = null, selVisible = false;

  const addCard = (p, badges, descOverride, badgeLabel) => {
    shown++;
    if (!firstName) firstName = p.name;
    if (p.name === state.selName) selVisible = true;
    // 通俗别名以「别名 · 说明」形式缀在 desc 前：搜索域（passFilter 里的 nick
    // 匹配）与阅读都有这条通道
    const nick = PAL_NICK[p.name];
    const desc = descOverride || (nick ? nick.split(' ')[0] + ' · ' + (p.desc || '') : p.desc);
    const card = palCard({
      name: p.name, colors: p.colors, desc, demo: p.demo,
      descCount: p.colors.length + ' 色', badges: badges,
      /* 角标文字进无障碍名：卡片上显示哪枚角标，名字里就带哪枚
         （策展色板是风格，库里其它色板是来源名；会话临时色板由调用方给「图片」）。 */
      badgeLabel: badgeLabel != null ? badgeLabel : palBadgeLabel(p),
    });
    return card;
  };

  // 1) 会话临时色板（图片取色）置顶，不受来源 / 场景 / 用途筛选影响
  SESSION_PALS.forEach(p => {
    if (!passFilter(p, true)) return;
    grid.appendChild(addCard(p, ['<span class="badge modern">图片</span>'], '从图片提取的主色（会话内有效）', '图片'));
  });

  // 2) 全库色板：过滤 → 排序 → 扁平铺开
  const items = PAL_INDEX.filter(p => passFilter(p, false));
  sortItems(items).forEach(p => {
    grid.appendChild(addCard(p, [palBadge(p)]));
  });

  // 272 张卡片只占一个 Tab 停靠点（←→ 在卡片间走，见 09-shell 的方向键导航）
  initRovingStop(grid, '.pal');

  syncFilterButtons();
  renderActiveFilters();
  reportEmptyState('pal', shown);
  PAL_SHOWN = shown;
  renderResultCnt(shown, countUnit('pal'));

  // 当前案例不在筛选结果中时，自动切换到第一张卡片（只对 palette 预览生效：ramp / cmap
  // 预览不该被筛选结果顶掉；会话临时色板也例外——保持预览不动）。
  // 注意：搜索**不**触发这次自动切换——搜索是「找东西」的动作；筛选条件才触发。
  const curPv = currentPreview();
  const isSessionPreview = curPv.kind === 'palette' &&
    SESSION_PALS.some(p => p.name === curPv.name);
  if (!keepPreview && !selVisible && firstName && curPv.kind === 'palette' && !isSessionPreview) {
    setPreview({ kind: 'palette', name: firstName, colors: PAMAP[firstName] || [] });
  }
}

/* 按钮上的数量徽标；n 为空串时隐藏（正常路径都会给出数字：选中的选项也照常显示）。
   数字与按钮名在文本层直接相连会粘成一段（「CSS / X11148」），故补一条显式的
   aria-label：「名称，N 单位」；unit 由调用方按各轴口径给（组 / 条 / 种颜色）。 */
function setBtnCount(btn, n, unit) {
  let s = btn.querySelector('.fc');
  if (!s) { s = document.createElement('span'); s.className = 'fc'; btn.appendChild(s); }
  s.textContent = n;
  s.hidden = (n === '' || n == null);
  const label = btnOwnText(btn);
  if (!label) return;
  btn.setAttribute('aria-label',
    (n === '' || n == null) ? label : label + '，' + n + (unit ? ' ' + unit : ''));
}

/* 分面选项「0 命中就变暗」——**「全部」那一档永不变暗**：它是这一维的**复位按钮**，
   一变暗看着就像点不动了。选中项也不变暗（它正被用着）。
   三页统一走这一个出口：on = 该项是否正被选中，v = 该项的取值，n = 该项的命中数。 */
function dimIfZero(btn, on, n, v) {
  btn.classList.toggle('zero', !on && v !== 'all' && n === 0);
}

/* 按钮自身的文字（不含数量徽标）：徽标是后加的 span，直接读 textContent 会把数字
   也读进来（于是「名称」与「数字」粘成一段）。跳过 .fc 徽标，其余子节点（文字或
   元素）的文字都算进去——名字就是按钮上看得见的那几个字，不能漏。 */
function btnOwnText(btn) {
  let t = '';
  for (const nd of btn.childNodes) {
    if (nd.nodeType === 1 && nd.classList.contains('fc')) continue;
    t += nd.textContent;
  }
  return t.replace(/\s+/g, ' ').trim();
}

/* 「收藏类型」这一维的名字（色板 / 单色 / 色阶）：面板按钮（index.html 的 #fvKind）
   是唯一真值，条件条上的 chip 名从那里读——两处各写一份映射必然对不上。 */
function favKindLabel(v) {
  const b = document.querySelector('#fvKind .fbtn[data-v="' + v + '"]');
  return b ? btnOwnText(b) : String(v);
}

/* 同步筛选按钮的按下态 + 各选项的分面计数（改 curState 后统一调用）。
   分面计数 = 「若改选这个选项，还剩多少张」；「全部」也是同一口径（清掉本维度后的
   命中数），选中项也照样显示徽标——徽标 = 点它之后真实看到的条数。 */
function syncFilterButtons() {
  const fc = facetCounts();
  /* 没有风格轴：#curStyle 不渲染分面徽标。 */
  $$('#curTone .fbtn').forEach(x => {
    const on = x.dataset.v === curState.tone;
    x.classList.toggle('on', on);
    const v = x.dataset.v;
    setBtnCount(x, v === 'all' ? passAllBut('tone') : (fc.tone[v] || 0), countUnit('pal'));
    dimIfZero(x, on, fc.tone[v] || 0, v);
  });
  $$('#curCount .fbtn').forEach(x => {
    const on = x.dataset.v === curState.count;
    x.classList.toggle('on', on);
    const v = x.dataset.v;
    setBtnCount(x, v === 'all' ? passAllBut('count') : (fc.count[v] || 0), countUnit('pal'));
    dimIfZero(x, on, fc.count[v] || 0, v);
  });
  // 这一行要有 null 保护（本函数里别的元素都有）：元素不在（离线缓存里存着
  // index.html、脚本已是新版）时，裸取的 TypeError 会把后面全部逻辑一起带走——
  // renderTypeCounts()、renderActiveFilters()、空态与计数全都出不来。
  const b = $('#cvdSafeBtn');
  if (b) {
    b.classList.toggle('on', curState.cvdSafe);
    b.setAttribute('aria-pressed', String(curState.cvdSafe));
    // 开关与其它单选项同一口径：显示「若打开它还剩多少」；选中时同样显示；
    // 0 命中变暗（点了必然空结果）。取数范围同 palPool()：临时色板不受色盲安全
    // 筛选约束（图片提取的颜色无从审计），打开开关后它照样在结果区里。
    const nCvd = palPool().filter(([p, sess]) =>
      passFilter(p, sess, 'cvd') && (sess || cvdAudit(p.colors, isSeqPalette(p.name)).pass)).length;
    setBtnCount(b, nCvd, countUnit('pal'));
    b.classList.toggle('zero', !curState.cvdSafe && nCvd === 0);
  }
  // 一个「用途」下拉。选项太多 chip 放不下，直接把数量写进选项文本
  //（「全部」= 清掉分类限制后的命中数）。
  const sc0 = $('#curScope');
  if (sc0) {
    syncCustomOption(sc0);
    $$('option', sc0).forEach(o => {
      const v = o.value;
      if (v === 'custom') return;                       // 文案固定（写明这两个条件）
      o.textContent = (v === 'all' ? '全部用途' : (CAT_LABEL[v] || v)) +
        '（' + (v === 'all' ? passAllBut('cat') : (fc.cat[v] || 0)) + '）';
    });
    sc0.value = curState.cat;
  }
  const so = $('#curSort');
  if (so) so.value = curState.sort;
  /* 面板底栏的生效条件数：条件全默认时隐藏，有筛选才亮；
     只数当前内容类型的条件——别的类型的条件此刻不作用于任何东西，不该计数 */
  const nActive = activeFilterCount();
  const fcnt = $('#filterCnt');
  if (fcnt) { fcnt.hidden = nActive === 0; fcnt.textContent = '已启用 ' + nActive + ' 个条件'; }
  const fclr = $('#fpClear');
  if (fclr) fclr.hidden = nActive === 0;   // 没有条件时「清空全部」是空按钮，藏掉
  /* 底栏整条一起藏：它只剩「已启用 N 个条件」与「清空全部」两件，没有条件时
     两件都隐藏，剩下一条空的分隔线（fbfoot 自带 border-top），像是漏了内容。 */
  const ffoot = $('.fbfoot');
  if (ffoot) ffoot.hidden = nActive === 0;
  // 分区分面按钮的选中态也在筛选面板里，跟其它按钮同一处同步
  if (typeof syncFacetButtons === 'function') syncFacetButtons();
  // 类型轴上的条数跟着条件走（条件变了 → 各类型的命中数重算）
  if (typeof renderTypeCounts === 'function') renderTypeCounts();
  // 单选组的可 Tab 位置跟着选中态走（方向键在组内移动，Tab 只跨组）
  if (typeof syncRovingTabindex === 'function') syncRovingTabindex();
}

/* 当前内容类型生效的条件数（筛选按钮徽标 / 空态文案共用）。各类型的条件是各自
   独立的一套：切到别的类型不改变这里的计数，切回来时原条件仍在。
   口径必须与条件条（renderActiveFilters）的 chip 一一对应：chip 有几枚，这里就数几个。 */
function activeFilterCount() {
  /* 直接数条件条清单：不在这里另写一份 if 列表——两份清单走散就会出现
     「底栏 0 个条件却看得到 chip」。新增条件只需改 activeFilterChips() 一处。 */
  return activeFilterChips().length;
}

/* 撤销单个条件 / 一键清空 */
function resetFacet(k) {
  if (k === 'q') { curState.q = ''; const i = $('#curSearch'); if (i) i.value = ''; }
  else if (k === 'cat') { curState.cat = 'all'; curState.source = 'all'; curState.scene = 'all'; }
  else if (k === 'source') { curState.source = 'all'; curState.cat = (curState.scene !== 'all') ? 'custom' : 'all'; }
  else if (k === 'scene') { curState.scene = 'all'; curState.cat = (curState.source !== 'all') ? 'custom' : 'all'; }
  else if (k === 'count') curState.count = 'all';
  else if (k === 'tone') curState.tone = 'all';
  else if (k === 'cvdSafe') curState.cvdSafe = false;
  else if (k === 'sort') curState.sort = 'pop';   // 复位值 = 推荐顺序（三页统一，不是 'all'）
  else if (k === 'favOnly') curState.favOnly = false;
  else if (k in FACET) {
    // 分区专属条件（FACET 键）→ 07-collections 的复位器（运行期守卫，跨文件）
    if (typeof resetSectionFacet === 'function') resetSectionFacet(k);
  }
}
function clearAllFilters() {
  curState.q = ''; curState.cat = 'all'; curState.source = 'all'; curState.scene = 'all';
  curState.count = 'all'; curState.tone = 'all'; curState.cvdSafe = false; curState.sort = 'pop';
  curState.favOnly = false;
  // 分区专属条件一并清空（传统色 / 渐变色 / 颜色名 / 收藏的分面）。
  // 状态复位逐键按**各自的默认值**判定（colSort / grSort 默认 'pop'，colReadable
  // 默认 false，其余 'all'），复位期间不重渲（batch 模式），末尾统一画一次。
  const dfltOf = k => (k === 'colSort' || k === 'grSort') ? 'pop'
    : (k === 'colReadable' || k === 'grCvd') ? false : 'all';
  let touched = false;
  Object.keys(FACET).forEach(k => {
    const dflt = dfltOf(k);
    if (FACET[k] !== dflt) { FACET[k] = dflt; touched = true; }
  });
  if (touched && typeof syncFacetButtons === 'function') syncFacetButtons();
  // 面板上的分面徽标（色系 / 明度 / 鲜艳度 / 来源 / 色阶来源 / 色阶类型）
  // 属于**每一类自己的**条件：当前不在单色页时，色系徽标也要跟着这次清空更新。
  // refreshFacetCounts 只刷计数、不重画内容（单色页一遍分桶，很便宜）。
  if (touched && typeof refreshFacetCounts === 'function') refreshFacetCounts();
  const i = $('#curSearch'); if (i) i.value = '';
  syncFilterButtons();
  // 清空也会退出收藏视图：结果区容器 / 面板作用域要跟着换回来
  if (typeof applyTypeVisibility === 'function') applyTypeVisibility();
  if (typeof syncPopoverScopes === 'function') syncPopoverScopes();
  // 清空后重渲当前类型（结果区一次只显示一类）
  if (typeof renderCurrentType !== 'function') return;
  renderCurrentType();
}

/* ===== 撤销条件后的焦点归还 ===== */
/* 条件条 / 空态每次重绘都会销毁被点的按钮；不主动接回焦点，键盘用户按一次
   Enter 就掉回 <body>。优先留在条件条里（同位置的下一枚 ×），没有剩余 chip 时
   回到该条件在筛选面板里的控件。 */
const FACET_FOCUS_TARGET = {
  q: '#curSearch', cat: '#curScope',
  /* 来源 / 场景的 chip 只在旧链接状态下出现，焦点回到同一个下拉 */
  source: '#curScope', scene: '#curScope',
  count: '#curCount', tone: '#curTone', cvdSafe: '#cvdSafeBtn', sort: '#curSort',
  favOnly: '#favOnlyBtn', favKind: '#fvKind', colSrc: '#colSrc', colHue: '#colHue',
  colLight: '#colLight', colSort: '#colSort',
  /* 单色页的鲜艳度与白底可读也要能精准回到自己：撤销它们时若焦点掉回面板最顶端的
     「来源·全部」（fallback 是文档序第一个控件），键盘用户会以为控件被清空了。 */
  colChroma: '#colChroma', colReadable: '#colReadableBtn',
  grCat: '#grCat', grType: '#grType', grSort: '#grSort', grCvd: '#grCvdBtn'
};
function focusFacetControl(k) {
  const root = FACET_FOCUS_TARGET[k] ? $(FACET_FOCUS_TARGET[k]) : null;
  if (!root) return false;
  const target = root.matches('input, select, button') ? root
    : root.querySelector('.fbtn.on, .fbtn, button, select, input');
  if (target && !target.hidden && target.getClientRects().length) {
    target.focus();
    return true;
  }
  return false;
}
function focusFirstFacetControl() {
  const scope = document.querySelector('.fpscope:not([hidden])');
  const target = scope && scope.querySelector('select, input, .fbtn.on, .fbtn');
  if (target) { target.focus(); return true; }
  return false;
}
function restoreChipFocus(index, k) {
  const bs = $$('#curActive button');
  if (bs.length) {
    const b = bs[Math.min(index, bs.length - 1)];
    if (b) { b.focus(); return; }
  }
  if (!focusFacetControl(k)) focusFirstFacetControl();
}

/* 当前生效条件的唯一清单：条件条 chip 与底栏计数都从这里取。
   只列当前内容类型真正生效的条件——别的类型的条件此刻不起作用，摆出来只会让人
   以为筛选失灵。排序与「只看收藏」也计入（chip 里看得到，计数就必须包含）。 */
function activeFilterChips() {
  const t = contentType;
  const chips = [];
  if (curState.q) chips.push({k:'q', label:'搜索「' + curState.q + '」'});
  if (curState.favOnly) chips.push({k:'favOnly', label:'只看收藏'});
  if (curState.favOnly) {
    /* 收藏类型的名字**从面板按钮上读**（index.html 的 #fvKind 是唯一真值），
       不在这里再写一份「色板 / 单色 / 色阶」——两份一旦漂移，
       条件条上写「类型：色板」而面板按钮写「色板组」，用户会以为认错了。 */
    if (FACET.favKind !== 'all') chips.push({k:'favKind', label:'类型：' + favKindLabel(FACET.favKind)});
  } else if (t === 'pal') {
    /* 分类（用途）是唯一的一枚；旧链接状态（cat='custom'）才退回来源 / 场景两枚 chip——
       它们对应的是精确还原的条件。 */
    if (curState.cat !== 'all' && curState.cat !== 'custom') {
      chips.push({k:'cat', label:'用途：' + (CAT_LABEL[curState.cat] || curState.cat),
        title: catGuide(curState.cat)});
    }
    if (curState.cat === 'custom') {
      if (curState.source !== 'all') chips.push({k:'source', label:'来源：' + (SOURCE_GROUP_LABEL[curState.source] || curState.source)});
      if (curState.scene !== 'all') chips.push({k:'scene', label:'场景：' + (SCENE_GROUP_LABEL[curState.scene] || curState.scene),
        title: sceneGuide(curState.scene)});
    }
    if (curState.count !== 'all') chips.push({k:'count', label:'色数：' + (COUNT_LABEL[curState.count] || curState.count)});
    if (curState.tone !== 'all') chips.push({k:'tone', label:'色调：' + (TONE_ZH[curState.tone] || curState.tone)});
    if (curState.cvdSafe) chips.push({k:'cvdSafe', label:'色盲安全'});
    if (curState.sort !== 'pop') chips.push({k:'sort', label:'排序：' + (SORT_LABEL[curState.sort] || curState.sort)});
  } else if (t === 'ramp') {
    if (FACET.grCat !== 'all') chips.push({k:'grCat', label:'来源：' + (GR_CAT_LABEL[FACET.grCat] || String(FACET.grCat).replace(/（.*?）/, ''))});
    if (FACET.grType !== 'all') chips.push({k:'grType', label:'类型：' + (TYPE_ZH[FACET.grType] || FACET.grType)});
    /* 「色盲安全 ✓」开关计入条件（与多色组合的同名开关、单色的「白底可读」同一口径） */
    if (FACET.grCvd) chips.push({k:'grCvd', label:'色盲安全'});
    /* 排序也计入条件（与多色组合 / 单色的排序同一口径）：chip 里看得到，就得有全局撤销的出口 */
    if (FACET.grSort && FACET.grSort !== 'pop') chips.push({k:'grSort', label:'排序：' + (RAMP_SORT_LABEL[FACET.grSort] || FACET.grSort)});
  } else if (t === 'color') {
    if (FACET.colSrc !== 'all') chips.push({k:'colSrc', label:'来源：' + srcLabel(FACET.colSrc)});
    if (FACET.colHue !== 'all') chips.push({k:'colHue', label:'色系：' + (HUE_ZH[FACET.colHue] || FACET.colHue)});
    if (FACET.colLight !== 'all') chips.push({k:'colLight', label:'明度：' + (LIGHT_ZH[FACET.colLight] || FACET.colLight)});
    /* 鲜艳度档与「白底可读」开关同样计入条件 */
    if (FACET.colChroma && FACET.colChroma !== 'all') chips.push({k:'colChroma', label:'鲜艳度：' + (CHROMA_ZH[FACET.colChroma] || FACET.colChroma)});
    if (FACET.colReadable) chips.push({k:'colReadable', label:'白底可读'});
    /* 排序也计入条件（与多色组合的排序同一口径）：chip 里看得到，就得有全局撤销的出口 */
    if (FACET.colSort && FACET.colSort !== 'pop') chips.push({k:'colSort', label:'排序：' + (COLOR_SORT_LABEL[FACET.colSort] || FACET.colSort)});
  }
  return chips;
}

/* 已选条件条：把 activeFilterChips() 摊开成可逐条撤销的 chip。 */
function renderActiveFilters() {
  const bar = $('#curActive');
  if (!bar) return;
  const chips = activeFilterChips();
  bar.innerHTML = '';
  /* 不切 hidden：#curActive 是 live region（role=status），元素必须从页面加载起就在无障碍树里、
     且是**已渲染**状态，否则「从不可见变成可见且有内容」多数读屏不播报。 */
  chips.forEach(c => {
    const el = document.createElement('span');
    el.className = 'ac';
    if (c.title) el.title = c.title;   // 场景 chip 悬停即见该场景的用法说明
    const t2 = document.createElement('b');
    t2.textContent = c.label;
    el.appendChild(t2);
    const x = document.createElement('button');
    x.type = 'button';
    x.textContent = '×';
    x.setAttribute('aria-label', '移除条件 ' + c.label);
    x.addEventListener('click', () => {
      const chipIndex = Array.from(bar.querySelectorAll('.ac')).indexOf(el);
      resetFacet(c.k);
      // 「只看收藏」被撤销时，结果区要从收藏容器切回当前类型的容器，
      // 面板作用域也要跟着换——只改状态不换视图会留下「计数说 272 组、
      // 屏幕上却是收藏列表」的不一致
      if (typeof applyTypeVisibility === 'function') applyTypeVisibility();
      if (typeof syncPopoverScopes === 'function') syncPopoverScopes();
      renderCurrentType();
      scheduleHash();
      restoreChipFocus(chipIndex, c.k);
    });
    el.appendChild(x);
    bar.appendChild(el);
  });
}

/* 结果区计数：只显示当前内容类型的命中数（浏览层一个数字，不把各分区的命中数加起来）。
   未渲染的分区用总数兜底（搜索词命中未知 = 有潜在结果，不计入总数，避免误报「无匹配」）。 */
function renderResultCnt(n, unit) {
  const el = $('#curCnt');
  if (!el) return;
  el.innerHTML = '<b>' + n + '</b> ' + unit;
}

/* 空态的统一出口：内容渲染方报命中数，由 #curEmpty 统一呈现——引擎不自带「无匹配」内联块，
   两处空态同屏会让人以为是两个问题，且各有一个「清空搜索」按钮、语义还不一致。
   只有拥有当前视图的一方能报：引擎在别处被调用时不该覆盖当前视图的空态。 */
function reportEmptyState(type, n) {
  const owner = curState.favOnly ? 'fav' : contentType;
  if (type !== owner) return;
  renderEmptyState(n);
}

/* 空态：说清当前条件，并给出几条「放宽一步」的建议；再给出「别的类型有命中」的
   一键切换（结果区一次只显示一类，换个类型就能看见——否则用户只会以为全库都没有）。 */
function renderEmptyState(shown) {
  const box = $('#curEmpty');
  if (!box) return;
  box.innerHTML = '';
  box.hidden = shown > 0;
  if (shown > 0) return;
  const relax = [];
  if (curState.favOnly) {
    if (FACET.favKind !== 'all') relax.push({k:'favKind', t:'类型不限'});
  } else if (contentType === 'pal') {
    /* 分类（用途）是唯一的一枚；旧链接状态下才退回来源 / 场景两条 */
    if (curState.cat !== 'all' && curState.cat !== 'custom') {
      relax.push({k:'cat', t:'用途不限（当前 ' + (CAT_LABEL[curState.cat] || curState.cat) + '）'});
    }
    if (curState.cat === 'custom') {
      if (curState.source !== 'all') relax.push({k:'source', t:'清掉来源限制（' + (SOURCE_GROUP_LABEL[curState.source] || curState.source) + '）'});
      if (curState.scene !== 'all') relax.push({k:'scene', t:'清掉场景限制（' + (SCENE_GROUP_LABEL[curState.scene] || curState.scene) + '）'});
    }
    if (curState.count !== 'all') relax.push({k:'count', t:'色数不限（当前 ' + (COUNT_LABEL[curState.count] || '') + '）'});
    if (curState.tone !== 'all') relax.push({k:'tone', t:'色调不限（当前 ' + (TONE_ZH[curState.tone] || '') + '）'});
    if (curState.cvdSafe) relax.push({k:'cvdSafe', t:'不限于色盲安全'});
  } else if (contentType === 'ramp') {
    if (FACET.grCat !== 'all') relax.push({k:'grCat', t:'来源不限'});
    if (FACET.grType !== 'all') relax.push({k:'grType', t:'类型不限'});
    /* 色觉闸门也是能打空结果的一维：闸门开着 + 来源/类型 → 0 命中时，
       没有出口就等于把用户卡死在空态里。多色组合页的 cvdSafe 一直有这一条。 */
    if (FACET.grCvd) relax.push({k:'grCvd', t:'不限于色盲安全'});
  } else if (contentType === 'color') {
    if (FACET.colSrc !== 'all') relax.push({k:'colSrc', t:'来源不限'});
    if (FACET.colHue !== 'all') relax.push({k:'colHue', t:'色系不限'});
    if (FACET.colLight !== 'all') relax.push({k:'colLight', t:'明度不限（当前 ' + (LIGHT_ZH[FACET.colLight] || '') + '）'});
    /* 鲜艳度与白底可读同样能打空结果——但**单靠一维打不空**，要两维叠加：实测来源 × 鲜艳度
       12 种组合全都还有命中，真正打空的是「来源=传统色 + 鲜艳度=艳 + 明度=深」这类叠加。
       漏了这两条，用户在空态里既看不到出口、也猜不出是哪一维筛过头了。 */
    if (FACET.colChroma && FACET.colChroma !== 'all') relax.push({k:'colChroma', t:'鲜艳度不限（当前 ' + (CHROMA_ZH[FACET.colChroma] || '') + '）'});
    if (FACET.colReadable) relax.push({k:'colReadable', t:'不限于白底可读'});
  }
  if (curState.q) relax.push({k:'q', t:'清掉搜索词「' + curState.q + '」'});
  const inner = document.createElement('div');
  inner.className = 'empty';
  const msg = document.createElement('div');
  // 收藏视图跨粒度，单位是「条收藏」而不是当前粒度的「配色/色阶/颜色」——
  // 收藏页里两种粒度都有，用粒度单位会让人以为只看的是其中一类
  const unit = curState.favOnly ? countUnit('fav') : typeUnitName(contentType);
  msg.textContent = (curState.favOnly && FAVS.length === 0)
    ? '还没有收藏 —— 色板卡片右上角 ☆、单色 chip 右上角 ☆ 即可收藏，数据保存在本机浏览器'
    : '当前筛选没有命中任何' + unit + '。';
  inner.appendChild(msg);
  const acts = document.createElement('div');
  acts.className = 'eacts';
  if (curState.favOnly && FAVS.length === 0) {
    /* 收藏视图空着时，正文写「还没有收藏 —— 去卡片右上角点 ☆」，唯一那颗按钮却是
       「清空全部筛选」——点下去会把 favOnly 置 false、把用户**踢出收藏视图**，
       与文案引导的方向正好相反。这里换成「去色板页收藏」。 */
    const go = document.createElement('button');
    go.type = 'button';
    go.textContent = '去色板页收藏';
    go.addEventListener('click', () => { setContent('pal', { favOnly: false }); });
    acts.appendChild(go);
  } else {
    const clr = document.createElement('button');
    clr.type = 'button';
    clr.textContent = '清空全部筛选';
    clr.addEventListener('click', () => { clearAllFilters(); scheduleHash(); focusFirstFacetControl(); });
    acts.appendChild(clr);
  }
  relax.slice(0, 3).forEach(r => {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = r.t;
    b.addEventListener('click', () => {
      resetFacet(r.k); renderCurrentType(); scheduleHash();
      if (!focusFacetControl(r.k)) focusFirstFacetControl();
    });
    acts.appendChild(b);
  });
  inner.appendChild(acts);
  // 别的类型有命中 → 给一键切换（sectionTotal 按当前条件实算，不依赖是否已渲染）
  const others = ['pal', 'ramp', 'color']
    .filter(t => t !== contentType && !curState.favOnly)
    .map(t => ({ t: t, n: sectionTotal(t, curState.q) }))
    .filter(x => x.n > 0);
  if (others.length) {
    const sw = document.createElement('div');
    sw.className = 'eacts';
    others.forEach(o => {
      const b = document.createElement('button');
      b.type = 'button';
      b.textContent = '在' + typeLabel(o.t) + '中查看（' + o.n + '）';
      b.addEventListener('click', () => {
      setContent(o.t); scheduleHash();
      const tab = $('#typeBtns .fbtn.on');
      if (tab) tab.focus();
    });
      sw.appendChild(b);
    });
    inner.appendChild(sw);
  }
  box.appendChild(inner);
}

/* 没有分区导航条（#secNav）：内容类型由筛选决定，结果区一次只显示一类。
   PAL_SHOWN 保留：色板命中数，供计数刷新复用。 */
let PAL_SHOWN = 0;             // 最近一次 renderPals 的色板命中数

/* 引擎渲染完成后的计数补齐：把当前类型的命中数刷成真实值 */
function refreshNavCounts() {
  if (curState.favOnly) renderResultCnt(FAV_TOTAL >= 0 ? FAV_TOTAL : sectionTotal('fav', curState.q), countUnit('fav'));
  else if (contentType === 'pal') renderResultCnt(PAL_SHOWN, countUnit('pal'));
  else if (contentType === 'ramp' && typeof GRAD !== 'undefined' && GRAD) renderResultCnt(GRAD.total, countUnit('ramp'));
  else if (contentType === 'color' && typeof COLOR !== 'undefined' && COLOR) renderResultCnt(COLOR.total, countUnit('color'));
}

/* 填充「用途」下拉（来源与场景合并后的唯一分类轴）：「全部用途」+ 各分类；
   每个选项的 title 说清它收编了哪些来源分区 / 精选色板 / 场景方案，
   以及各细场景的用法说明（sceneGuide 的 why 并入此处）。 */
function initFilterControls() {
  const sel = $('#curScope');
  if (sel && !sel.options.length) {
    const o0 = document.createElement('option');
    o0.value = 'all'; o0.textContent = '全部用途';
    sel.appendChild(o0);
    SCOPE_CATS.forEach(c => {
      const o = document.createElement('option');
      o.value = c.key; o.textContent = c.label;
      o.title = catGuide(c.key);
      sel.appendChild(o);
    });
  }
}
/* 「自定义（旧链接）」这一项只在旧链接状态（cat='custom'）下存在：它不是给用户选的新分类，
   而是把「src= / scn= 这条精确还原的路」如实显示出来——没有它，下拉会显示成「全部用途」而结果区
   只有几张。sty=academic / sty=modern 走同类路径，同样只在该状态下存在。 */
function syncCustomOption(sel) {
  /* sty=academic / sty=modern 的还原项——同样只在该状态下存在。 */
  LEGACY_CAT_KEYS.forEach(key => {
    const hasL = !!sel.querySelector('option[value="' + key + '"]');
    if (curState.cat === key && !hasL) {
      const o = document.createElement('option');
      o.value = key;
      o.textContent = CAT_LABEL[key];
      o.title = catGuide(key);
      sel.appendChild(o);
    } else if (curState.cat !== key && hasL) {
      const o = sel.querySelector('option[value="' + key + '"]');
      if (o) o.remove();
    }
  });
  const has = !!sel.querySelector('option[value="custom"]');
  if (curState.cat === 'custom' && !has) {
    const o = document.createElement('option');
    o.value = 'custom';
    o.textContent = '自定义（旧链接）';
    o.title = '当前条件来自链接里的 src= / scn= 参数：' + legacyStateText();
    /* 插在**末尾**而不是最前面：插在最前时它与「全部用途」并列，
       用户会以为「全部用途」被降级了——「自定义（旧链接）」讲的是
       *当前这一次筛选*的状态，不是与其它分类并列的一类。 */
    sel.appendChild(o);
  } else if (curState.cat !== 'custom' && has) {
    const o = sel.querySelector('option[value="custom"]');
    if (o) o.remove();
  }
}
function legacyStateText() {
  const parts = [];
  if (curState.source !== 'all') parts.push('来源：' + (SOURCE_GROUP_LABEL[curState.source] || curState.source));
  if (curState.scene !== 'all') parts.push('场景：' + (SCENE_GROUP_LABEL[curState.scene] || curState.scene));
  return parts.join('　') || '（无）';
}

/* 来源 / 场景 / 排序 三组 .mselg 静态写进筛选面板 #mrowSel（index.html）：
   工具栏任何宽度恒定两件套（搜索 / 取色），筛选面板是这些下拉的唯一住所。 */

/* 按名字选中配色（场景方案 chip / 图片取色相近结果用）：
   卡片可能在筛选外、甚至当前类型的结果区里没渲染时，仍要能预览 */
function selectPalByName(name, scrollTo) {
  // 该色板不在当前类型的结果区里 → 先切到「色板」，再看它
  if (contentType !== 'pal') setContent('pal', {keepScroll: true});
  const sel = '#tab-pal .pal[data-sel="' + CSS.escape(name) + '"]';
  let el = document.querySelector(sel);
  if (!el) {
    // 当前筛选把该色板藏起来了：清空筛选重绘，保证「点了就能看见、就能用」
    clearAllFilters();
    el = document.querySelector(sel);
  }
  setPreview({ kind: 'palette', name, colors: PAMAP[name] || [] });
  /* behavior 跟随 reducedMotion()：显式的 'smooth' 会盖过 base.css 里
     prefers-reduced-motion 下的 html{scroll-behavior:auto}（与 09 的 #resTypeBtn 同一判据），
     否则「减少动效」的用户点场景 chip / 取色结果仍会被平滑滚一段。 */
  if (scrollTo && el) el.scrollIntoView({ behavior: reducedMotion() ? 'auto' : 'smooth', block: 'center' });
}


let hashTimer;
/* 分面 / 排序改动也往浏览器历史里留一条（push），后退能回到上一屏；连续改动由 writeHash
   里的合并窗口（800ms）收敛成一条，连点几个分面不会退 5 次才退得出去。 */
function scheduleHash() { clearTimeout(hashTimer); hashTimer = setTimeout(() => writeHash({ push: true }), 400); }
/* 全局搜索统一由 09-shell 的防抖监听处理（那里按当前内容类型重渲），
   这里不重复挂即时监听——同一个 input 事件会触发两次渲染。 */
bindOn('#curTone', 'click', e => {
  const b = e.target.closest('.fbtn'); if (!b) return;
  curState.tone = b.dataset.v;
  renderPals();
  scheduleHash();
});

bindOn('#curCount', 'click', e => {
  const b = e.target.closest('.fbtn'); if (!b) return;
  curState.count = b.dataset.v;
  renderPals();
  scheduleHash();
});
/* 色盲安全筛选：开关型，与色数 / 色调筛选正交叠加 */
bindOn('#cvdSafeBtn', 'click', () => {
  curState.cvdSafe = !curState.cvdSafe;
  renderPals();
  scheduleHash();
});
/* 「用途」下拉取代来源 / 场景两个下拉。选一个分类 = 同时设定「来源侧的成员」与
   「场景侧的成员」，所以 source / scene 那两条状态在这里一并清掉——
   它们与分类互斥，同时生效只会得到一个空结果。 */
bindOn('#curScope', 'change', e => {
  const v = e.target.value;
  curState.cat = (v && v !== 'custom') ? v : 'all';
  curState.source = 'all';
  curState.scene = 'all';
  renderPals();
  scheduleHash();
});
/* 排序下拉的选项由 SORT_LABEL 生成，标签只有一份（面板下拉与条件条 chip 共用），
   说明文字另存 SORT_TITLE；与单色页（COLOR_SORT_LABEL）、色阶页（RAMP_SORT_LABEL）
   同一写法。 */
/* 排序说明（逐档 title）。末尾那句「图片取色的临时色板始终置顶、不参与排序」是
   因为结果区把会话临时色板排在最前：不说清楚的话，用户选了「色数 少 → 多」却
   看到一张 5 色的临时色板压在 3 色的库内色板上面，会以为排序没生效。 */
const SORT_SESS_NOTE = '（图片取色的临时色板始终置顶，不参与排序）';
const SORT_TITLE = {
  pop: '策展优先，其后按来源与色板的常用程度排序' + SORT_SESS_NOTE,
  'n-asc': '色数最少的排前面——先看简单的' + SORT_SESS_NOTE,
  'n-desc': '色数最多的排前面——类别多时用' + SORT_SESS_NOTE,
  name: '按色板名称的拼音/字母序（中文按拼音、英文按字母，混在同一把字母尺上）' + SORT_SESS_NOTE,
  cvd: '通过色盲安全审计的排前面（红/绿/蓝色盲下两两最小 ΔE2000 ≥ ' +
    (typeof CVD_MIN_DE !== 'undefined' ? CVD_MIN_DE : 5) + '），再按最小色差从大到小' + SORT_SESS_NOTE,
};
(function initSortOptions() {
  const el = $('#curSort');
  if (!el) return;
  el.innerHTML = Object.keys(SORT_LABEL)
    .map(k => '<option value="' + k + '" title="' + esc(SORT_TITLE[k] || '') + '">' + SORT_LABEL[k] + '</option>').join('');
  el.value = curState.sort;
})();
bindOn('#curSort', 'change', e => {
  curState.sort = e.target.value;
  renderPals();
  scheduleHash();
});

/* ===== 筛选条件常驻展开 ===== */
/* 面板 #filterBar 一直显示在结果区上方；内容类型在面板上方的标签栏（#typeTabs），
   切换类型只换掉面板里的「一组条件」（.fpscope[data-scope]），清空全部等控件始终可见。 */
bindOn('#fpClear', 'click', () => {
  clearAllFilters();
  scheduleHash();
  focusFirstFacetControl();   // 按钮自身随底栏隐藏，不能把焦点留在被销毁的节点上
});

/* 面板作用域：内容类型是单选，面板里同一时刻只显示该类型的那一组条件
   （多色组合 → 用途/色调/色数/色盲；色阶 → 来源/类型；单色 → 来源/色系；
   收藏视图 → 收藏类型）。收藏视图跨粒度，类型按钮此时淡出。 */
function syncPopoverScopes() {
  const bar = $('#filterBar');
  if (!bar) return;
  const scope = curState.favOnly ? 'fav' : contentType;
  $$('[data-scope]', bar).forEach(el => {
    el.hidden = (el.dataset.scope !== scope);
  });
  const tb = $('#typeBtns');
  if (tb) tb.classList.toggle('dim', !!curState.favOnly);
}

