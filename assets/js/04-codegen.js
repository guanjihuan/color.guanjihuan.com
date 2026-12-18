/* 多格式代码生成（29 种）+ 代码区语法高亮（highlightCode，只影响显示）。
   铁律（DESIGN.md §4.4）：输出必须「粘上就能跑」——绘图类自带示例数据、常量类给
   全量色值。cm/cmb 字段同时供各语言首行注释与语法高亮使用，避免两处分叉。 */
/* ===== 多格式代码生成 ===== */
function hexToMatlabTriple(hex) {
  const [r, g, b] = hexToRgb(hex);
  return r + ' ' + g + ' ' + b;
}
// tag 不可信：导入收藏的单色名任意 ≤60 字符（parseFavImport 只限长度），
// 带「星号+斜杠」会提前闭合 CSS 注释、带连续两个横杠会让 XML 注释非法——必须剪掉。
// 注意：这段只能用 // 行注释，块注释里出现那两个字符的组合会把注释提前闭合。
function codeHead(tag, n, style) {
  let t = tag ? tag + '（共 ' + n + ' 色）' : '共 ' + n + ' 色';
  if (style === 'block') t = t.replace(/\*\//g, '*\\/');
  /* XML 注释内容不能以 '-' 结尾（`<!-- x- -->` 非法）：文案恒以「（共 N 色）」
     收尾、碰不到，但这是所有格式共用的出口，文案一改就可能产出非法注释。 */
  if (style === 'xml') t = t.replace(/--+/g, '-').replace(/-$/, '');
  if (style === 'block') return '/* ' + t + ' */';
  if (style === 'xml') return '<!-- ' + t + ' -->';
  return style + ' ' + t;
}
/* 列表体：每个色值一行——一行塞 11 个色值在窄面板里会横向裁切 */
function codeList(up, indent, q) {
  return up.map(c => indent + q + c + q + ',').join('\n');
}
/* 尾逗号有的语言不收（YAML 块式、R 的 c()、MATLAB 矩阵）：分开写 */
function codeListNoTrail(up, indent, q) {
  return up.map((c, i) => indent + q + c + q + (i < up.length - 1 ? ',' : '')).join('\n');
}
/* 关键字高亮用一张跨语言并集表：逐语言各配一套会让文件体积翻几倍，
   而并集的误伤只发生在「代码区里恰好叫这些词」的位置，代价可接受。 */
const CODE_KW = new Set((
  'import export from as def class return function var let const val public private protected internal ' +
  'static final abstract sealed override partial virtual readonly record using namespace package module ' +
  'struct enum interface extends implements new delete typeof instanceof async await yield in of not and or ' +
  'if else elif elsif unless case switch break continue try catch finally throw throws raise except pass ' +
  'ensure rescue repeat begin do while for goto sizeof typedef unsigned signed friend template typename ' +
  'require require_relative library ggplot aes geom_line geom_bar geom_point geom_area geom_col ' +
  'scale_fill_manual scale_colour_manual scale_color_manual values palette theme labs aesthetic ' +
  'definecolor providecommand usepackage newcommand ' +
  'true false True False TRUE FALSE None none null undefined nil NaN Inf ' +
  'fn func lambda type trait impl mut pub crate mod use defer chan ' +
  'self Self this super base global nonlocal local export declare source read set echo puts printf println ' +
  'end then fi esac elif done until where'
).split(' ').filter(Boolean));

/* ===== 格式规格表 =====
   id / label / group（选择器分组）/ cm+cmb（注释符）/ str（字符串引号）/ build；
   build 收到（大写 HEX 数组、已压平的色板名），返回可直接粘贴运行的代码。
   数组顺序 = 下拉里的顺序（按常用程度排），加新格式时先定它的组与组内位置。 */
const CODE_FORMATS = [
  /* ===== 数据与配置（最常用：拿到色值先落成结构化数据） ===== */
  { id:'json', label:'JSON', group:'数据与配置', cm:null,
    build:(up, tag) => JSON.stringify({ name: tag || null, colors: up }, null, 2) },
  { id:'yaml', label:'YAML', group:'数据与配置', cm:'#',
    build:(up, tag) => [
      codeHead(tag, up.length, '#'),
      'colors:',
      up.map(c => '  - "' + c + '"').join('\n'),
    ].join('\n') },
  { id:'toml', label:'TOML', group:'数据与配置', cm:'#',
    build:(up, tag) => [
      codeHead(tag, up.length, '#'),
      'colors = [',
      codeList(up, '  ', '"'),
      ']',
    ].join('\n') },

  /* ===== 绘图与科研 ===== */
  { id:'matplotlib', label:'matplotlib', group:'绘图与科研', cm:'#',
    build:(up, tag) => [
      'import matplotlib.pyplot as plt',
      'import numpy as np',
      '',
      codeHead(tag, up.length, '#'),
      'colors = [',
      codeList(up, "  ", "'"),
      ']',
      '',
      '# ↓ 示例数据，替换成你自己的',
      'x = np.arange(10)',
      'y = np.linspace(0, 1, 10)',
      '',
      '# 多系列折线（每条线一个色，色数不够时循环取色）',
      'for k, c in enumerate(colors):',
      '    plt.plot(x, y + k * .1, color=c, lw=2, label="y" + str(k + 1))',
      '',
      'plt.legend()',
      'plt.show()',
      '',
      '# 分类柱状同理：plt.bar(x, y, color=colors, width=.6)',
    ].join('\n') },
  { id:'seaborn', label:'seaborn', group:'绘图与科研', cm:'#',
    build:(up, tag) => [
      'import seaborn as sns',
      'import matplotlib.pyplot as plt',
      'import pandas as pd',
      '',
      codeHead(tag, up.length, '#'),
      'colors = [',
      codeList(up, "  ", "'"),
      ']',
      '',
      '# ↓ 示例数据，替换成你自己的',
      '# 分类数 = 色数：seaborn 会警告「palette 比需要的分类多」',
      'df = pd.DataFrame({',
      '    "group": ["A", "B"] * len(colors),',
      '    "kind": ["y" + str(i + 1) for i in range(len(colors))] * 2,',
      '    "y": list(range(1, 2 * len(colors) + 1)),',
      '})',
      '',
      '# 方式一：设为默认循环色板',
      'sns.set_palette(colors)',
      '',
      '# 方式二：单图指定（seaborn 的 palette 需配合 hue）',
      'my_palette = sns.color_palette(colors)',
      'sns.barplot(data=df, x="group", y="y", hue="kind", palette=my_palette)',
      'plt.show()',
    ].join('\n') },
  { id:'ggplot', label:'ggplot2', group:'绘图与科研', cm:'#',
    build:(up, tag) => [
      codeHead(tag, up.length, '#'),
      'library(ggplot2)',
      '',
      'values <- c(',
      codeListNoTrail(up, '  ', '"'),
      ')',
      '',
      /* 组数：1 色 → 1 组，≥2 色 → 2 组（min(2, …)），**不是**「组数 = 色数」——
         写死 2 组时单色色板会撞 R 的报错「values must be length 2」。
         示例数据只演示 1~2 条系列，多出来的色值仍留在 values 里。 */
      '# ↓ 示例数据，替换成你自己的（1 色 1 组，≥2 色 2 组）',
      /* max(1, …)：空色板时 ng = 0 会让 10 / ng = Inf，R 报「invalid 'times'」。 */
      'ng <- max(1, min(2, length(values)))',
      'df <- data.frame(',
      '  x = 1:10,',
      '  y = c(1, 2, 3, 2, 4, 3, 5, 4, 6, 5),',
      '  group = factor(rep(seq_len(ng), each = 10 / ng))',
      ')',
      '',
      '# 折线 / 散点（colour）',
      'ggplot(df, aes(x, y, colour = group)) +',
      '  geom_line() +',
      '  scale_colour_manual(values = values)',
      '',
      '# 柱状 / 填充（fill）',
      'ggplot(df, aes(x, fill = group)) +',
      '  geom_bar(position = "dodge") +',
      '  scale_fill_manual(values = values)',
    ].join('\n') },
  { id:'r', label:'R', group:'绘图与科研', cm:'#',
    build:(up, tag) => [
      codeHead(tag, up.length, '#'),
      'colors <- c(',
      codeListNoTrail(up, '  ', '"'),
      ')',
      '',
      '# 用法：barplot(c(3, 5, 4), col = colors)',
    ].join('\n') },
  { id:'matlab', label:'MATLAB', group:'绘图与科研', cm:'%',
    build:(up, tag) => [
      codeHead(tag, up.length, '%'),
      '% MATLAB：n×3 RGB 矩阵（0-255）',
      'colors = [',
      up.map((c, i) => '    ' + hexToMatlabTriple(c) + (i < up.length - 1 ? ';' : '')).join('\n'),
      '];',
      '',
      '% 用法：plot(x, y1, "Color", colors(1,:) / 255)   % 第 1 条线',
      '%      或 bar(x, h, "CData", colors)                % h 为 m×3，每列一条系列',
    ].join('\n') },
  { id:'tikz', label:'TikZ', group:'绘图与科研', cm:'%',
    build:(up, tag) => {
      /* cycle list 直接写，不要套 .style：套了会让 key「cycle list」自我递归
         （style 的内容又去设置「cycle list」），pgfplots 手册的全局写法即直接赋值。 */
      const out = [codeHead(tag, up.length, '%'),
        '% 需要导言区有 \\usepackage{pgfplots}（非默认宏包，缺了会报 Undefined control sequence）',
        '% 导言区：定义颜色'];
      up.forEach((c, i) => out.push('\\definecolor{c' + (i + 1) + '}{HTML}{' + c.slice(1) + '}'));
      out.push('', '% 绘图：使用循环列表', '\\pgfplotsset{cycle list={');
      /* 末项不带逗号：pgfplots 的逗号表里尾逗号会多出一个空条目
         （第 n+1 条曲线拿到空样式），同 codeListNoTrail */
      up.forEach((c, i) => out.push('  {c' + (i + 1) + '}' + (i < up.length - 1 ? ',' : '')));
      out.push('}}');
      return out.join('\n');
    } },
  /* Origin 放本组最后：它没有代码接口，产出是「照着填」的数值清单而非可运行代码 */
  { id:'origin', label:'Origin', group:'绘图与科研', cm:'%',
    build:(up, tag) => {
      const lines = [codeHead(tag, up.length, '%'),
        '% Origin：逐色填入 RGB 值（Color → Custom → RGB）'];
      up.forEach((c, i) => {
        const [r, g, b] = hexToRgb(c);
        lines.push('% 色' + (i + 1) + ':  R=' + r + '  G=' + g + '  B=' + b + '   (' + c + ')');
      });
      return lines.join('\n');
    } },

  /* ===== 网页与前端 ===== */
  { id:'css', label:'CSS 变量', group:'网页与前端', cm:null, cmb:['/*','*/'],
    build:(up, tag) => [
      codeHead(tag, up.length, 'block'),
      ':root {',
      up.map((c, i) => '  --c' + (i + 1) + ': ' + c + ';').join('\n'),
      '}',
    ].join('\n') },
  { id:'javascript', label:'JavaScript', group:'网页与前端', cm:'//', cmb:['/*','*/'], str:['"',"'",'`'],
    build:(up, tag) => [
      codeHead(tag, up.length, '//'),
      'const colors = [',
      codeList(up, '  ', "'"),
      '];',
    ].join('\n') },
  { id:'typescript', label:'TypeScript', group:'网页与前端', cm:'//', cmb:['/*','*/'], str:['"',"'",'`'],
    build:(up, tag) => [
      codeHead(tag, up.length, '//'),
      'export const colors = [',
      codeList(up, '  ', "'"),
      '] as const;',
    ].join('\n') },
  { id:'scss', label:'SCSS', group:'网页与前端', cm:'//', cmb:['/*','*/'],
    build:(up, tag) => [
      codeHead(tag, up.length, '//'),
      up.map((c, i) => '$c' + (i + 1) + ': ' + c + ';').join('\n'),
    ].join('\n') },
  { id:'tailwind', label:'Tailwind', group:'网页与前端', cm:'//', cmb:['/*','*/'],
    build:(up, tag) => [
      codeHead(tag, up.length, '//'),
      '// tailwind.config.js',
      'module.exports = {',
      '  theme: {',
      '    extend: {',
      '      colors: {',
      up.map((c, i) => "        c" + (i + 1) + ": '" + c + "',").join('\n'),
      '      },',
      '    },',
      '  },',
      '};',
    ].join('\n') },
  { id:'svg', label:'SVG', group:'网页与前端', cm:'<!--',
    build:(up, tag) => {
      const w = up.length * 60;
      return [
        codeHead(tag, up.length, 'xml'),
        '<svg xmlns="http://www.w3.org/2000/svg" width="' + w + '" height="40">',
        up.map((c, i) => '  <rect x="' + i * 60 + '" y="0" width="60" height="40" fill="' + c + '"/>').join('\n'),
        '</svg>',
      ].join('\n');
    } },

  /* ===== 后端与脚本 ===== */
  { id:'python', label:'Python', group:'后端与脚本', cm:'#',
    build:(up, tag) => [
      codeHead(tag, up.length, '#'),
      'colors = [',
      codeList(up, '    ', "'"),
      ']',
    ].join('\n') },
  { id:'go', label:'Go', group:'后端与脚本', cm:'//',
    build:(up, tag) => [
      codeHead(tag, up.length, '//'),
      'package main',
      '',
      'import "fmt"',
      '',
      'var Colors = []string{',
      codeList(up, '\t', '"'),
      '}',
      '',
      'func main() {',
      '\tfor _, c := range Colors {',
      '\t\tfmt.Println(c)',
      '\t}',
      '}',
    ].join('\n') },
  { id:'bash', label:'Shell', group:'后端与脚本', cm:'#',
    /* bash 数组以空白分隔，逗号是值的一部分：带逗号会让 colors[0] 变成
       "#1F77B4,"，不报错但不可用。这里逐行裸值、无逗号。 */
    build:(up, tag) => [
      codeHead(tag, up.length, '#'),
      'colors=(',
      up.map(c => "  '" + c + "'").join('\n'),
      ')',
      '',
      '# 用法：for c in "${colors[@]}"; do echo "$c"; done',
    ].join('\n') },
  { id:'cpp', label:'C / C++', group:'后端与脚本', cm:'//', cmb:['/*','*/'],
    build:(up, tag) => [
      codeHead(tag, up.length, '//'),
      'const char *COLORS[] = {',
      codeList(up, '    ', '"'),
      '};',
    ].join('\n') },
  { id:'rust', label:'Rust', group:'后端与脚本', cm:'//', cmb:['/*','*/'],
    build:(up, tag) => [
      codeHead(tag, up.length, '//'),
      'const COLORS: [&str; ' + up.length + '] = [',
      codeList(up, '    ', '"'),
      '];',
      '',
      'fn main() {',
      '    for c in COLORS.iter() {',
      '        println!("{}", c);',
      '    }',
      '}',
    ].join('\n') },
  { id:'php', label:'PHP', group:'后端与脚本', cm:'//', cmb:['/*','*/'],
    build:(up, tag) => [
      '<?php',
      codeHead(tag, up.length, '//'),
      '$colors = [',
      codeList(up, '    ', "'"),
      '];',
    ].join('\n') },
  { id:'ruby', label:'Ruby', group:'后端与脚本', cm:'#',
    build:(up, tag) => [
      codeHead(tag, up.length, '#'),
      'COLORS = [',
      codeList(up, '  ', "'"),
      ']',
    ].join('\n') },
  { id:'lua', label:'Lua', group:'后端与脚本', cm:'--',
    build:(up, tag) => [
      codeHead(tag, up.length, '--'),
      'local colors = {',
      codeList(up, '  ', "'"),
      '}',
    ].join('\n') },  /* ===== 移动与桌面 ===== */
  { id:'swift', label:'Swift', group:'移动与桌面', cm:'//', cmb:['/*','*/'],
    build:(up, tag) => [
      codeHead(tag, up.length, '//'),
      'import SwiftUI',
      '',
      'extension Color {',
      '    init(hex: UInt32) {',
      '        self.init(',
      '            .sRGB,',
      '            red: Double((hex >> 16) & 0xFF) / 255,',
      '            green: Double((hex >> 8) & 0xFF) / 255,',
      '            blue: Double(hex & 0xFF) / 255,',
      '            opacity: 1',
      '        )',
      '    }',
      '}',
      '',
      'let colors: [Color] = [',
      up.map(c => '    Color(hex: 0x' + c.slice(1) + '),').join('\n'),
      ']',
    ].join('\n') },
  { id:'kotlin', label:'Kotlin', group:'移动与桌面', cm:'//', cmb:['/*','*/'],
    build:(up, tag) => [
      codeHead(tag, up.length, '//'),
      'import androidx.compose.ui.graphics.Color',
      '',
      'val colors = listOf(',
      up.map(c => '    Color(0xFF' + c.slice(1) + '),').join('\n'),
      ')',
    ].join('\n') },
  { id:'dart', label:'Dart', group:'移动与桌面', cm:'//', cmb:['/*','*/'],
    build:(up, tag) => [
      codeHead(tag, up.length, '//'),
      "import 'package:flutter/material.dart';",
      '',
      'const colors = [',
      up.map(c => '  Color(0xFF' + c.slice(1) + '),').join('\n'),
      '];',
    ].join('\n') },
  { id:'java', label:'Java', group:'移动与桌面', cm:'//', cmb:['/*','*/'],
    build:(up, tag) => [
      codeHead(tag, up.length, '//'),
      'final class Palette {',
      '    static final String[] COLORS = {',
      codeList(up, '        ', '"'),
      '    };',
      '}',
    ].join('\n') },
  { id:'csharp', label:'C#', group:'移动与桌面', cm:'//', cmb:['/*','*/'],
    build:(up, tag) => [
      codeHead(tag, up.length, '//'),
      'public static class Palette',
      '{',
      '    public static readonly string[] Colors =',
      '    {',
      codeList(up, '        ', '"'),
      '    };',
      '}',
    ].join('\n') },


];

/* 原型链要断：键来自 localStorage（pal.codeFmt）与外部调用方，都是不可信输入。普通
   对象下 CODE_FMT_BY_ID['toString'] 命中原型链、truthy，能骗过 id 检查，buildCode
   拿到没有 .build 的规格就抛 TypeError，页面全白。Object.create(null) 没有原型。 */
const CODE_FMT_BY_ID = Object.create(null);
CODE_FORMATS.forEach(f => { CODE_FMT_BY_ID[f.id] = f; });
/* 格式 id → 显示名（如 'ggplot' → 'ggplot2'）。
   注意：键是 id、值才是 label——外部脚本与测试按这个方向取
   （05-preview.js 与 tools/smoke_test.py 都取 CODE_FMT_LABEL.ggplot）。 */
const CODE_FMT_LABEL = Object.create(null);
CODE_FORMATS.forEach(f => { CODE_FMT_LABEL[f.id] = f.label; });
const CODE_FMT_GROUP = [];
CODE_FORMATS.forEach(f => {
  if (CODE_FMT_GROUP.indexOf(f.group) < 0) CODE_FMT_GROUP.push(f.group);
});

function buildCode(fmt, colors, name) {
  // 容错：条目可能是 [label, hex] 形式（fun 系列 / 护眼色），统一取 HEX
  const up = normHexes(colors).map(h => h.toUpperCase());
  /* 代码名进注释前先清洗成一行：换行会把后面的代码整段注释掉，控制字符也会
     让产物解析不了（YAML / TOML / XML 各有各的报错）。这些字符只可能来自外部
     输入（导入收藏的单色名任意 ≤60 字符），清洗必须在这里做——唯一的出口。 */
  const tag = String(name || '')
    .replace(/[\u0000-\u001f\u007f-\u009f\u2028\u2029]/g, ' ')
    .trim();
  const spec = CODE_FMT_BY_ID[fmt];
  if (!spec) return '';
  return spec.build(up, tag);
}

/* ===== 代码区轻量语法高亮 =====
   只影响显示；复制仍取 buildCode 原始字符串。
   扫描顺序：字符串先于注释，否则 'rgb(1, 2, 3)' 与 CSS 的 #RRGGBB 会被当成注释。 */
function highlightCode(src, fmt) {
  const spec = CODE_FMT_BY_ID[fmt] || {};
  const lineCm = spec.cm || null;
  const blockCm = spec.cmb || null;
  const strs = spec.str || ['"', "'"];
  /* 用全局 esc（01-color-science.js）而不是本地再写一份：本地那份漏了引号转义，
     两处迟早分叉——高亮结果直接进 innerHTML，漏转义就是一处注入口。 */
  return src.split('\n').map(line => {
    let html = '', buf = '', i = 0;
    const flush = () => { if (buf) { html += hlKeywords(buf); buf = ''; } };
    while (i < line.length) {
      // 块注释 /* … */（同一行内闭合；跨行块注释不在本模块输出范围内）
      if (blockCm && line.startsWith(blockCm[0], i)) {
        flush();
        const end = line.indexOf(blockCm[1], i + blockCm[0].length);
        const stop = end < 0 ? line.length : end + blockCm[1].length;
        html += '<span class="cm">' + esc(line.slice(i, stop)) + '</span>';
        i = stop;
        continue;
      }
      // 行注释（# // -- % <!--）
      if (lineCm && line.startsWith(lineCm, i)) {
        flush();
        html += '<span class="cm">' + esc(line.slice(i)) + '</span>';
        i = line.length;
        continue;
      }
      // 字符串：整段吃掉，内部的 # // 不会误判成注释
      const q = strs.find(s => line.startsWith(s, i));
      if (q) {
        flush();
        let j = i + q.length;
        while (j < line.length) {
          if (line[j] === '\\') { j += 2; continue; }
          if (line.startsWith(q, j)) { j += q.length; break; }
          j++;
        }
        html += '<span class="st">' + esc(line.slice(i, j)) + '</span>';
        i = j;
        continue;
      }
      buf += line[i];
      i++;
    }
    flush();
    return html;
  }).join('\n');
}
/* 关键字高亮：先切词再转义——直接对转义后的文本做正则，
   &amp; 里的 "amp" 会被当词切出来。 */
/* 关键字扫描用的正则**提到模块级**：写在 hlKeywords 里每次调用都新建 RegExp，
   而每次改预览、切格式都要重高亮一遍。lastIndex 显式归零：/g 正则带状态。 */
const HL_WORD_RE = /[A-Za-z_][A-Za-z0-9_]*/g;
function hlKeywords(text) {
  let out = '', last = 0, m;
  const re = HL_WORD_RE;
  re.lastIndex = 0;
  while ((m = re.exec(text))) {
    if (!CODE_KW.has(m[0])) continue;
    out += esc(text.slice(last, m.index));
    out += '<span class="kw">' + esc(m[0]) + '</span>';
    last = m.index + m[0].length;
  }
  return out + esc(text.slice(last));
}
