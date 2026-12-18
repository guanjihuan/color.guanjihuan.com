/* data.js —— 站内唯一的颜色数据源。
 *
 * 各段的来历：
 *   curated / zhongguose / css / xkcd / fun / comfy / schemes —— 手写维护
 *   pals / cmaps / ds / cmapTypes —— 由 tools/build_palettes.py 从各官方库采样生成
 *
 * zhongguose / xkcd 两段的分组键 = 站内色系判据（hueFamilyOf，见
 * assets/js/01-color-science.js），判据是**两层**：
 *   ① 感知层：按 **Oklch 感知色相**分 11 族（红→橙棕→黄→绿→青→蓝→紫→粉紫→
 *      灰→白→黑）——感知彩度 C*<0.040 判中性（白/灰/黑），棕（深橙，
 *      L*<0.55 且 30°≤h<110°）归「橙棕」，红/橙两档里 L*≥0.78 且 C*≤0.10
 *      且色相在红侧（h<60°）的粉底改判「粉紫」。
 *   ② 名讳层：名字里最后一个颜色词就是它自己的族声明（中文传统色取最后一个
 *      颜色名词，英文取最后一个独立颜色词），与感知层冲突时以声明为准——
 *      棕 vs 红、紫 vs 粉紫这两族本来就分不开（CSS purple 与 magenta 的色相角
 *      都是 328.4°），靠的是名字不是色相；暗色与低彩度时色相角不稳，也靠名字
 *      兜底。近中性色（C*<0.040）不校正，仍按感知层归灰/白/黑。
 * 分组键与 UI 的「色系」筛选完全一致——感知层按 Oklch 切（HSL 的色相角在
 * 低明度/低彩度时会漂移，饱和度也不是感知量，见 01-color-science.js 的注释），
 * 名讳层与感知层同源一份表（不是两套各写一份的分组）。
 *
 * 改完请跑：
 *   python tools/build_data.py --check        # HEX 合法性 / 与官方数据一致
 *   python tools/build_palettes.py --check    # 色板库 / 色阶 / 场景引用
 *   python tools/check_hue_families.py        # 分组键与色系判据三方一致
 *
 * 格式：const DATA = <JSON>;，缩进 1 空格、一个色值一行。
 * 这么排是为了让 git diff 能看出「改了哪几个色」——整份数据挤在一行的话，
 * 任何改动都显示成「1 行替换 1 行」，diff 与 blame 都失去意义。
 *
 * 行尾：本文件刻意用 CRLF（.gitattributes 里标了 `-text`），
 * 按字节替换它时不会整文件 diff；tools/data_format.py 的 write()
 * 会沿用目标文件现状的行尾，换台机器重建也不会翻成 LF。
 *
 * 许可：随仓库按 MIT 发布（见 LICENSE）。色值来自第三方来源，
 * 上游各自的许可证继续有效——出处见 README「数据来源与核对」。 */
const DATA = {
 "curated": [
  {
   "name": "经典科研四色",
   "style": "academic",
   "demo": "line",
   "desc": "蓝橙绿红，matplotlib 默认循环前四色，最通用的论文默认配色",
   "colors": [
    "#1F77B4",
    "#FF7F0E",
    "#2CA02C",
    "#D62728"
   ]
  },
  {
   "name": "Nature 期刊风",
   "style": "academic",
   "demo": "line",
   "desc": "NPG 常用前四色，砖红与深蓝的沉稳组合",
   "colors": [
    "#E64B35",
    "#4DBBD5",
    "#00A087",
    "#3C5488"
   ]
  },
  {
   "name": "Science 期刊风",
   "style": "academic",
   "demo": "line",
   "desc": "AAAS 深色系，饱和度高，线条图清晰",
   "colors": [
    "#3B4992",
    "#EE0000",
    "#008B45",
    "#631879"
   ]
  },
  {
   "name": "NEJM 医学风",
   "style": "academic",
   "demo": "bar",
   "desc": "新英格兰医学杂志，砖红、海蓝、橙黄，分组柱状图常用",
   "colors": [
    "#BC3C29",
    "#0072B5",
    "#E18727",
    "#20854E"
   ]
  },
  {
   "name": "Lancet 医学风",
   "style": "academic",
   "demo": "line",
   "desc": "柳叶刀杂志，深蓝与正红的经典对比",
   "colors": [
    "#00468B",
    "#ED0000",
    "#42B540",
    "#0099B4"
   ]
  },
  {
   "name": "JAMA 柔和风",
   "style": "academic",
   "demo": "bar",
   "desc": "灰绿、土黄、青蓝，低调有质感，适合分组柱图",
   "colors": [
    "#374E55",
    "#DF8F44",
    "#00A1D5",
    "#B24745"
   ]
  },
  {
   "name": "正负发散对照",
   "style": "academic",
   "demo": "bar",
   "desc": "ColorBrewer RdBu 四档，相关系数、正负值双组数据",
   "colors": [
    "#2166AC",
    "#67A9CF",
    "#EF8A62",
    "#B2182B"
   ]
  },
  {
   "name": "高区分度四色",
   "style": "academic",
   "demo": "scatter",
   "desc": "蓝红橙绿四色，两两最小 ΔE 38.9 为全库四色组最高；红绿在色盲与灰度下并色，务必叠 marker 区分",
   "colors": [
    "#1F77B4",
    "#D62728",
    "#FFA500",
    "#008000"
   ]
  },
  {
   "name": "色盲友好 Okabe-Ito",
   "style": "academic",
   "demo": "line",
   "desc": "Nature Methods 推荐的无障碍配色，投稿优先；本站严格门槛下橙与粉紫在蓝色盲中 ΔE≈11（<12），务必叠线型；完整 8 色见下方工具区",
   "colors": [
    "#E69F00",
    "#56B4E9",
    "#009E73",
    "#F0E442",
    "#0072B2",
    "#D55E00",
    "#CC79A7"
   ]
  },
  {
   "name": "灰度打印友好",
   "style": "academic",
   "demo": "line",
   "desc": "明度等距四档（L*≈0/25/50/75），黑白打印分明；配合不同线型更稳",
   "colors": [
    "#000000",
    "#3B3B3B",
    "#777777",
    "#B9B9B9"
   ]
  },
  {
   "name": "冷色多线",
   "style": "academic",
   "demo": "line",
   "desc": "蓝青绿为主八线，明度层次分明；注意本站体检下浅青 #ABD9E9 与 #17BECF 在红色盲中 ΔE 仅 8.3，务必叠线型与标记点",
   "colors": [
    "#253494",
    "#ABD9E9",
    "#17BECF",
    "#006D2C",
    "#41AB5D",
    "#1F77B4",
    "#252525",
    "#636363"
   ]
  },
  {
   "name": "热力图发散",
   "style": "academic",
   "demo": "heatmap",
   "desc": "RdBu 发散端点色，适合相关矩阵、正负值热图",
   "colors": [
    "#053061",
    "#4393C3",
    "#F7F7F7",
    "#D6604D",
    "#67001F"
   ]
  },
  {
   "name": "地质分层",
   "style": "academic",
   "demo": "heatmap",
   "desc": "地层图常用的土质色带，连续渐变分档",
   "colors": [
    "#E3C083",
    "#C89F5C",
    "#A87F3E",
    "#8C6239",
    "#5E4630"
   ]
  },
  {
   "name": "故宫红墙",
   "style": "guofeng",
   "demo": "bar",
   "desc": "宫墙红、琉璃黄——故宫建筑的经典对比",
   "colors": [
    "#7E1F22",
    "#CE3B32",
    "#E8B662",
    "#F5E3B3"
   ]
  },
  {
   "name": "青花瓷",
   "style": "guofeng",
   "demo": "line",
   "desc": "青花瓷釉色的深浅层次，蓝白分明",
   "colors": [
    "#1B315E",
    "#2E59A7",
    "#6EA0C8",
    "#B8CFE5"
   ]
  },
  {
   "name": "水墨丹青",
   "style": "guofeng",
   "demo": "line",
   "desc": "墨分五色，浓淡相宜，黑白印刷极稳",
   "colors": [
    "#1C1C1C",
    "#4A4A4A",
    "#7E7E7E",
    "#B5B5B5",
    "#E6E6E6"
   ]
  },
  {
   "name": "千里江山",
   "style": "guofeng",
   "demo": "heatmap",
   "desc": "取《千里江山图》石青石绿意象的配色（非画作原样采样）",
   "colors": [
    "#2B5F75",
    "#4E8A9E",
    "#79B3A8",
    "#BFD8B8",
    "#F5EFDC"
   ]
  },
  {
   "name": "敦煌壁画",
   "style": "guofeng",
   "demo": "scatter",
   "desc": "取土红、石绿、赭石的莫高窟矿彩意象（非壁画实测色），散点图很出彩",
   "colors": [
    "#A6543C",
    "#C9873F",
    "#5E8C61",
    "#31465B",
    "#E5D5B5"
   ]
  },
  {
   "name": "江南烟雨",
   "style": "guofeng",
   "demo": "heatmap",
   "desc": "粉墙黛瓦、烟雨朦胧，低饱和单色渐变",
   "colors": [
    "#5D6C79",
    "#8FA3B0",
    "#AEBDC4",
    "#CBD5D6",
    "#E3E4DE"
   ]
  },
  {
   "name": "颐和春色",
   "style": "guofeng",
   "demo": "bar",
   "desc": "桃红柳绿，春日园林，柔和分类色",
   "colors": [
    "#C75B6F",
    "#E39CAC",
    "#5F9E86",
    "#BCD0C5",
    "#D9B85C"
   ]
  },
  {
   "name": "漆器",
   "style": "guofeng",
   "demo": "line",
   "desc": "大漆的朱与黑，高对比东方感",
   "colors": [
    "#B03A30",
    "#56282B",
    "#1A1A1A",
    "#C8A05C",
    "#EFE4CE"
   ]
  },
  {
   "name": "莫兰迪低饱和",
   "style": "modern",
   "demo": "bar",
   "desc": "取自 NPG 色板的四个柔和色，并非莫兰迪官方配色；灰调低饱和，多线图不刺眼",
   "colors": [
    "#8491B4",
    "#91D1C2",
    "#F39B7F",
    "#B09C85"
   ]
  },
  {
   "name": "莫兰迪五色",
   "style": "modern",
   "demo": "line",
   "desc": "仿莫兰迪灰调的五色（非官方色值），明度有层次，适合组图统一风格",
   "colors": [
    "#93A7BC",
    "#B9A896",
    "#C9BCAB",
    "#DED4C8",
    "#71818F"
   ]
  },
  {
   "name": "舒适色精选",
   "style": "modern",
   "demo": "line",
   "desc": "网络流传「科学上最令人舒服的十色」中精选四色",
   "colors": [
    "#19CAAD",
    "#BEEDC7",
    "#D1BA74",
    "#F4606C"
   ]
  },
  {
   "name": "冷色渐变",
   "style": "modern",
   "demo": "heatmap",
   "desc": "由深蓝到浅青，适合表示强度递增",
   "colors": [
    "#31456E",
    "#54749E",
    "#7FA0BC",
    "#A9CCD9"
   ]
  },
  {
   "name": "马卡龙",
   "style": "modern",
   "demo": "bar",
   "desc": "高明度低饱和的甜美色，科普海报常用",
   "colors": [
    "#F6A8BC",
    "#FFE2A8",
    "#BFE3C4",
    "#8FBFE8",
    "#EBC49B"
   ]
  },
  {
   "name": "多巴胺",
   "style": "modern",
   "demo": "scatter",
   "desc": "高饱和撞色，活力醒目，适合分类散点",
   "colors": [
    "#FF4B6E",
    "#FFB02E",
    "#00C2A8",
    "#2E6FE0",
    "#5F0F40"
   ]
  },
  {
   "name": "美拉德",
   "style": "modern",
   "demo": "heatmap",
   "desc": "秋日棕橘系，复古温润的单色渐变",
   "colors": [
    "#7A4A2B",
    "#A96F44",
    "#C08A4E",
    "#D9B98F",
    "#F0E3C8"
   ]
  },
  {
   "name": "复古油墨",
   "style": "modern",
   "demo": "bar",
   "desc": "旧印刷的沉稳四色，海报与图例友好",
   "colors": [
    "#2F4B3C",
    "#8C7A5B",
    "#B0552E",
    "#E2C08A"
   ]
  }
 ],
 "zhongguose": {
  "red": [
   {
    "name": "丽春红",
    "hex": "#EB261A",
    "pinyin": "lichunhong"
   },
   {
    "name": "唐菖蒲红",
    "hex": "#DE1C31",
    "pinyin": "tangchangpuhong"
   },
   {
    "name": "夕阳红",
    "hex": "#DE2A18",
    "pinyin": "xiyanghong"
   },
   {
    "name": "大红",
    "hex": "#F04B22",
    "pinyin": "dahong"
   },
   {
    "name": "尖晶玉红",
    "hex": "#CC163A",
    "pinyin": "jianjingyuhong"
   },
   {
    "name": "山茶红",
    "hex": "#ED556A",
    "pinyin": "shanchahong"
   },
   {
    "name": "山黎豆红",
    "hex": "#C27C88",
    "pinyin": "shanlidouhong"
   },
   {
    "name": "春梅红",
    "hex": "#F1939C",
    "pinyin": "chunmeihong"
   },
   {
    "name": "暗紫苑红",
    "hex": "#82202B",
    "pinyin": "anziyuanhong"
   },
   {
    "name": "曲红",
    "hex": "#F05A46",
    "pinyin": "quhong"
   },
   {
    "name": "朱红",
    "hex": "#ED5126",
    "pinyin": "zhuhong"
   },
   {
    "name": "极光红",
    "hex": "#F33B1F",
    "pinyin": "jiguanghong"
   },
   {
    "name": "枣红",
    "hex": "#7C1823",
    "pinyin": "zaohong"
   },
   {
    "name": "枫叶红",
    "hex": "#C21F30",
    "pinyin": "fengyehong"
   },
   {
    "name": "枸枢红",
    "hex": "#ED3333",
    "pinyin": "goushuhong"
   },
   {
    "name": "柿红",
    "hex": "#F2481B",
    "pinyin": "shihong"
   },
   {
    "name": "桂红",
    "hex": "#F25A47",
    "pinyin": "guihong"
   },
   {
    "name": "榴子红",
    "hex": "#F1908C",
    "pinyin": "liuzihong"
   },
   {
    "name": "榴花红",
    "hex": "#F34718",
    "pinyin": "liuhuahong"
   },
   {
    "name": "樱桃红",
    "hex": "#ED3321",
    "pinyin": "yingtaohong"
   },
   {
    "name": "殷红",
    "hex": "#82111F",
    "pinyin": "yanhong"
   },
   {
    "name": "海棠红",
    "hex": "#F03752",
    "pinyin": "haitanghong"
   },
   {
    "name": "淡曙红",
    "hex": "#EE2746",
    "pinyin": "danshuhong"
   },
   {
    "name": "淡罂粟红",
    "hex": "#EEA08C",
    "pinyin": "danyingsuhong"
   },
   {
    "name": "淡茜红",
    "hex": "#E77C8E",
    "pinyin": "danqianhong"
   },
   {
    "name": "淡菽红",
    "hex": "#ED4845",
    "pinyin": "danshuhong"
   },
   {
    "name": "淡蕊香红",
    "hex": "#EE4866",
    "pinyin": "danruixianghong"
   },
   {
    "name": "满江红",
    "hex": "#A7535A",
    "pinyin": "manjianghong"
   },
   {
    "name": "烟红",
    "hex": "#894E54",
    "pinyin": "yanhong"
   },
   {
    "name": "玉红",
    "hex": "#C04851",
    "pinyin": "yuhong"
   },
   {
    "name": "珊瑚红",
    "hex": "#F04A3A",
    "pinyin": "shanhuhong"
   },
   {
    "name": "石竹红",
    "hex": "#EE4863",
    "pinyin": "shizhuhong"
   },
   {
    "name": "秋海棠红",
    "hex": "#EC2B24",
    "pinyin": "qiuhaitanghong"
   },
   {
    "name": "粉团花红",
    "hex": "#EC9BAD",
    "pinyin": "fentuanhuahong"
   },
   {
    "name": "红汞红",
    "hex": "#F23E23",
    "pinyin": "honggonghong"
   },
   {
    "name": "胭脂红",
    "hex": "#F03F24",
    "pinyin": "yanzhihong"
   },
   {
    "name": "舌红",
    "hex": "#F19790",
    "pinyin": "shehong"
   },
   {
    "name": "艳红",
    "hex": "#ED5A65",
    "pinyin": "yanhong"
   },
   {
    "name": "苋菜红",
    "hex": "#A61B29",
    "pinyin": "xiancaihong"
   },
   {
    "name": "苹果红",
    "hex": "#F15642",
    "pinyin": "pingguohong"
   },
   {
    "name": "茶花红",
    "hex": "#EE3F4D",
    "pinyin": "chahuahong"
   },
   {
    "name": "草茉莉红",
    "hex": "#EF475D",
    "pinyin": "caomolihong"
   },
   {
    "name": "草莓红",
    "hex": "#EF6F48",
    "pinyin": "caomeihong"
   },
   {
    "name": "莓红",
    "hex": "#C45A65",
    "pinyin": "meihong"
   },
   {
    "name": "萝卜红",
    "hex": "#F13C22",
    "pinyin": "luobohong"
   },
   {
    "name": "蜻蜓红",
    "hex": "#F1441D",
    "pinyin": "qingtinghong"
   },
   {
    "name": "覆盆子红",
    "hex": "#AC1F18",
    "pinyin": "fupenzihong"
   },
   {
    "name": "谷鞘红",
    "hex": "#F17666",
    "pinyin": "guqiaohong"
   },
   {
    "name": "豆沙",
    "hex": "#481E1C",
    "pinyin": "dousha"
   },
   {
    "name": "铁水红",
    "hex": "#F5391C",
    "pinyin": "tieshuihong"
   },
   {
    "name": "银朱",
    "hex": "#F43E06",
    "pinyin": "yinzhu"
   },
   {
    "name": "锦葵红",
    "hex": "#BF3553",
    "pinyin": "jinkuihong"
   },
   {
    "name": "香叶红",
    "hex": "#F07C82",
    "pinyin": "xiangyehong"
   },
   {
    "name": "高粱红",
    "hex": "#C02C38",
    "pinyin": "gaolianghong"
   },
   {
    "name": "鱼鳃红",
    "hex": "#ED3B2F",
    "pinyin": "yusaihong"
   },
   {
    "name": "鹅冠红",
    "hex": "#D11A2D",
    "pinyin": "eguanhong"
   },
   {
    "name": "鹅血石红",
    "hex": "#AB372F",
    "pinyin": "exueshihong"
   },
   {
    "name": "鹤顶红",
    "hex": "#D42517",
    "pinyin": "hedinghong"
   },
   {
    "name": "落霞红",
    "hex": "#CF4813",
    "pinyin": "luoxiahong"
   },
   {
    "name": "兔眼红",
    "hex": "#EC4E8A",
    "pinyin": "tuyanhong"
   },
   {
    "name": "凤仙花红",
    "hex": "#EA7293",
    "pinyin": "fengxianhuahong"
   },
   {
    "name": "喜蛋红",
    "hex": "#EC2C64",
    "pinyin": "xidanhong"
   },
   {
    "name": "夹竹桃红",
    "hex": "#EB507E",
    "pinyin": "jiazhutaohong"
   },
   {
    "name": "嫩菱红",
    "hex": "#DE3F7C",
    "pinyin": "nenlinghong"
   },
   {
    "name": "扁豆花红",
    "hex": "#EF498B",
    "pinyin": "biandouhuahong"
   },
   {
    "name": "报春红",
    "hex": "#EC8AA4",
    "pinyin": "baochunhong"
   },
   {
    "name": "月季红",
    "hex": "#CE5777",
    "pinyin": "yuejihong"
   },
   {
    "name": "松叶牡丹红",
    "hex": "#EB3C70",
    "pinyin": "songyemudanhong"
   },
   {
    "name": "榲桲红",
    "hex": "#ED2F6A",
    "pinyin": "wenpohong"
   },
   {
    "name": "淡绛红",
    "hex": "#EC7696",
    "pinyin": "danjianghong"
   },
   {
    "name": "白芨红",
    "hex": "#DE7897",
    "pinyin": "baijihong"
   },
   {
    "name": "紫荆红",
    "hex": "#EE2C79",
    "pinyin": "zijinghong"
   },
   {
    "name": "莲瓣红",
    "hex": "#EA517F",
    "pinyin": "lianbanhong"
   },
   {
    "name": "菠根红",
    "hex": "#D13C74",
    "pinyin": "bogenhong"
   },
   {
    "name": "葡萄酒红",
    "hex": "#62102E",
    "pinyin": "putaojiuhong"
   },
   {
    "name": "藏花红",
    "hex": "#EC2D7A",
    "pinyin": "canghuahong"
   },
   {
    "name": "酢酱草红",
    "hex": "#C5708B",
    "pinyin": "cujiangcaohong"
   },
   {
    "name": "霞光红",
    "hex": "#EF82A0",
    "pinyin": "xiaguanghong"
   },
   {
    "name": "余烬红",
    "hex": "#CF7543",
    "pinyin": "yujinhong"
   },
   {
    "name": "晨曦红",
    "hex": "#EA8958",
    "pinyin": "chenxihong"
   },
   {
    "name": "法螺红",
    "hex": "#EE8055",
    "pinyin": "faluohong"
   },
   {
    "name": "火砖红",
    "hex": "#CD6227",
    "pinyin": "huozhuanhong"
   },
   {
    "name": "燕颔红",
    "hex": "#FC6315",
    "pinyin": "yanhanhong"
   },
   {
    "name": "瓜瓤红",
    "hex": "#F68C60",
    "pinyin": "guaranghong"
   },
   {
    "name": "绀红",
    "hex": "#A6522C",
    "pinyin": "ganhong"
   },
   {
    "name": "芙蓉红",
    "hex": "#F9723D",
    "pinyin": "furonghong"
   },
   {
    "name": "莓酱红",
    "hex": "#FA5D19",
    "pinyin": "meijianghong"
   },
   {
    "name": "菠萝红",
    "hex": "#FC7930",
    "pinyin": "boluohong"
   },
   {
    "name": "蟹壳红",
    "hex": "#F27635",
    "pinyin": "xiekehong"
   },
   {
    "name": "蟹蝥红",
    "hex": "#B14B28",
    "pinyin": "xiemaohong"
   },
   {
    "name": "野蔷薇红",
    "hex": "#FB9968",
    "pinyin": "yeqiangweihong"
   },
   {
    "name": "陶瓷红",
    "hex": "#E16723",
    "pinyin": "taocihong"
   },
   {
    "name": "鲑鱼红",
    "hex": "#F09C5A",
    "pinyin": "guiyuhong"
   },
   {
    "name": "龙睛鱼红",
    "hex": "#EF632B",
    "pinyin": "longjingyuhong"
   },
   {
    "name": "润红",
    "hex": "#F7CDBC",
    "pinyin": "runhong"
   },
   {
    "name": "淡藏花红",
    "hex": "#F6AD8F",
    "pinyin": "dancanghuahong"
   },
   {
    "name": "合欢红",
    "hex": "#F0A1A8",
    "pinyin": "hehuanhong"
   },
   {
    "name": "姜红",
    "hex": "#EEB8C3",
    "pinyin": "jianghong"
   },
   {
    "name": "无花果红",
    "hex": "#EFAFAD",
    "pinyin": "wuhuaguohong"
   },
   {
    "name": "晶红",
    "hex": "#EEA6B7",
    "pinyin": "jinghong"
   },
   {
    "name": "水红",
    "hex": "#F1C4CD",
    "pinyin": "shuihong"
   },
   {
    "name": "洋水仙红",
    "hex": "#F4C7BA",
    "pinyin": "yangshuixianhong"
   },
   {
    "name": "淡绯",
    "hex": "#F2CAC9",
    "pinyin": "danfei"
   },
   {
    "name": "石蕊红",
    "hex": "#F0C9CF",
    "pinyin": "shiruihong"
   },
   {
    "name": "颊红",
    "hex": "#EEAA9C",
    "pinyin": "jiahong"
   },
   {
    "name": "鼠鼻红",
    "hex": "#E3B4B8",
    "pinyin": "shubihong"
   },
   {
    "name": "丹紫红",
    "hex": "#D2568C",
    "pinyin": "danzihong"
   },
   {
    "name": "初荷红",
    "hex": "#E16C96",
    "pinyin": "chuhehong"
   },
   {
    "name": "吊钟花红",
    "hex": "#CE5E8A",
    "pinyin": "diaozhonghuahong"
   },
   {
    "name": "电气石红",
    "hex": "#C35691",
    "pinyin": "dianqishihong"
   },
   {
    "name": "芍药耕红",
    "hex": "#EBA0B3",
    "pinyin": "shaoyaogenghong"
   },
   {
    "name": "菱锰红",
    "hex": "#D276A3",
    "pinyin": "lingmenghong"
   },
   {
    "name": "豇豆红",
    "hex": "#ED9DB2",
    "pinyin": "jiangdouhong"
   },
   {
    "name": "龙须红",
    "hex": "#CC5595",
    "pinyin": "longxuhong"
   }
  ],
  "orange": [
   {
    "name": "暗驼棕",
    "hex": "#592620",
    "pinyin": "antuozong"
   },
   {
    "name": "栗棕",
    "hex": "#5C1E19",
    "pinyin": "lizong"
   },
   {
    "name": "火山棕",
    "hex": "#482522",
    "pinyin": "huoshanzong"
   },
   {
    "name": "酱棕",
    "hex": "#5A1F1B",
    "pinyin": "jiangzong"
   },
   {
    "name": "可可棕",
    "hex": "#652B1C",
    "pinyin": "kekezong"
   },
   {
    "name": "柞叶棕",
    "hex": "#692A1B",
    "pinyin": "zhayezong"
   },
   {
    "name": "橡树棕",
    "hex": "#773D31",
    "pinyin": "xiangshuzong"
   },
   {
    "name": "淡栗棕",
    "hex": "#673424",
    "pinyin": "danlizong"
   },
   {
    "name": "火岩棕",
    "hex": "#863020",
    "pinyin": "huoyanzong"
   },
   {
    "name": "赭石",
    "hex": "#862617",
    "pinyin": "zheshi"
   },
   {
    "name": "丁香棕",
    "hex": "#71361D",
    "pinyin": "dingxiangzong"
   },
   {
    "name": "凋叶棕",
    "hex": "#E7A23F",
    "pinyin": "diaoyezong"
   },
   {
    "name": "古铜褐",
    "hex": "#5C3719",
    "pinyin": "gutonghe"
   },
   {
    "name": "咖啡",
    "hex": "#753117",
    "pinyin": "kafei"
   },
   {
    "name": "山鸡褐",
    "hex": "#986524",
    "pinyin": "shanjihe"
   },
   {
    "name": "岩石棕",
    "hex": "#964D22",
    "pinyin": "yanshizong"
   },
   {
    "name": "桂皮淡棕",
    "hex": "#C09351",
    "pinyin": "guipidanzong"
   },
   {
    "name": "椰壳棕",
    "hex": "#883A1E",
    "pinyin": "yekezong"
   },
   {
    "name": "槟榔综",
    "hex": "#C1651A",
    "pinyin": "binglangzong"
   },
   {
    "name": "橘橙",
    "hex": "#F97D1C",
    "pinyin": "jucheng"
   },
   {
    "name": "海螺橙",
    "hex": "#F0945D",
    "pinyin": "hailuocheng"
   },
   {
    "name": "淡可可棕",
    "hex": "#B7511D",
    "pinyin": "dankekezong"
   },
   {
    "name": "淡咖啡",
    "hex": "#945833",
    "pinyin": "dankafei"
   },
   {
    "name": "淡橘橙",
    "hex": "#FBA414",
    "pinyin": "danjucheng"
   },
   {
    "name": "淡豆沙",
    "hex": "#873D24",
    "pinyin": "dandousha"
   },
   {
    "name": "淡赭",
    "hex": "#BE7E4A",
    "pinyin": "danzhe"
   },
   {
    "name": "火泥棕",
    "hex": "#AA6A4C",
    "pinyin": "huonizong"
   },
   {
    "name": "筍皮棕",
    "hex": "#732E12",
    "pinyin": "sunpizong"
   },
   {
    "name": "美人焦橙",
    "hex": "#FA7E23",
    "pinyin": "meirenjiaocheng"
   },
   {
    "name": "肉色",
    "hex": "#F7C173",
    "pinyin": "rouse"
   },
   {
    "name": "芒果棕",
    "hex": "#954416",
    "pinyin": "mangguozong"
   },
   {
    "name": "茶褐",
    "hex": "#5D3D21",
    "pinyin": "chahe"
   },
   {
    "name": "醉瓜肉",
    "hex": "#DB8540",
    "pinyin": "zuiguarou"
   },
   {
    "name": "金莲花橙",
    "hex": "#F86B1D",
    "pinyin": "jinlianhuacheng"
   },
   {
    "name": "金驼",
    "hex": "#E46828",
    "pinyin": "jintuo"
   },
   {
    "name": "铁棕",
    "hex": "#D85916",
    "pinyin": "tiezong"
   },
   {
    "name": "驼色",
    "hex": "#66462A",
    "pinyin": "tuose"
   },
   {
    "name": "鹿皮褐",
    "hex": "#D99156",
    "pinyin": "lupihe"
   },
   {
    "name": "鹿角棕",
    "hex": "#E3BD8D",
    "pinyin": "lujiaozong"
   },
   {
    "name": "麂棕",
    "hex": "#DE7622",
    "pinyin": "jizong"
   }
  ],
  "yellow": [
   {
    "name": "万寿菊黄",
    "hex": "#FB8B05",
    "pinyin": "wanshoujuhuang"
   },
   {
    "name": "北瓜黄",
    "hex": "#FC8C23",
    "pinyin": "beiguahuang"
   },
   {
    "name": "杏黄",
    "hex": "#F28E16",
    "pinyin": "xinghuang"
   },
   {
    "name": "枇杷黄",
    "hex": "#FCA106",
    "pinyin": "pipahuang"
   },
   {
    "name": "榴萼黄",
    "hex": "#F9A633",
    "pinyin": "liuehuang"
   },
   {
    "name": "橙皮黄",
    "hex": "#FCA104",
    "pinyin": "chengpihuang"
   },
   {
    "name": "淡土黄",
    "hex": "#8C4B31",
    "pinyin": "dantuhuang"
   },
   {
    "name": "玳瑁黄",
    "hex": "#DAA45A",
    "pinyin": "daimaohuang"
   },
   {
    "name": "苍黄",
    "hex": "#806332",
    "pinyin": "canghuang"
   },
   {
    "name": "莱阳梨黄",
    "hex": "#815F25",
    "pinyin": "laiyanglihuang"
   },
   {
    "name": "蛋壳黄",
    "hex": "#F8C387",
    "pinyin": "dankehuang"
   },
   {
    "name": "蜜黄",
    "hex": "#FBB957",
    "pinyin": "mihuang"
   },
   {
    "name": "软木黄",
    "hex": "#DE9E44",
    "pinyin": "ruanmuhuang"
   },
   {
    "name": "金叶黄",
    "hex": "#FFA60F",
    "pinyin": "jinyehuang"
   },
   {
    "name": "金莺黄",
    "hex": "#F4A83A",
    "pinyin": "jinyinghuang"
   },
   {
    "name": "金黄",
    "hex": "#F26B1F",
    "pinyin": "jinhuang"
   },
   {
    "name": "雄黄",
    "hex": "#FF9900",
    "pinyin": "xionghuang"
   },
   {
    "name": "风帆黄",
    "hex": "#DC9123",
    "pinyin": "fengfanhuang"
   },
   {
    "name": "龟背黄",
    "hex": "#826B48",
    "pinyin": "guibeihuang"
   },
   {
    "name": "初熟杏黄",
    "hex": "#F8BC31",
    "pinyin": "chushuxinghuang"
   },
   {
    "name": "土黄",
    "hex": "#D6A01D",
    "pinyin": "tuhuang"
   },
   {
    "name": "山鸡黄",
    "hex": "#B78B26",
    "pinyin": "shanjihuang"
   },
   {
    "name": "栀子黄",
    "hex": "#EBB10D",
    "pinyin": "zhizihuang"
   },
   {
    "name": "沙石黄",
    "hex": "#E5B751",
    "pinyin": "shashihuang"
   },
   {
    "name": "浅烙黄",
    "hex": "#F9BD10",
    "pinyin": "qianlaohuang"
   },
   {
    "name": "浅驼色",
    "hex": "#E2C17C",
    "pinyin": "qiantuose"
   },
   {
    "name": "淡密黄",
    "hex": "#F9D367",
    "pinyin": "danmihuang"
   },
   {
    "name": "淡肉色",
    "hex": "#F8E0B0",
    "pinyin": "danrouse"
   },
   {
    "name": "炒米黄",
    "hex": "#F4CE69",
    "pinyin": "chaomihuang"
   },
   {
    "name": "琥珀黄",
    "hex": "#FEBA07",
    "pinyin": "hupohuang"
   },
   {
    "name": "甘草黄",
    "hex": "#F3BF4C",
    "pinyin": "gancaohuang"
   },
   {
    "name": "篾黄",
    "hex": "#F7DE98",
    "pinyin": "miehuang"
   },
   {
    "name": "米色",
    "hex": "#F9E9CD",
    "pinyin": "mise"
   },
   {
    "name": "芥黄",
    "hex": "#D9A40E",
    "pinyin": "jiehuang"
   },
   {
    "name": "虎皮黄",
    "hex": "#EAAD1A",
    "pinyin": "hupihuang"
   },
   {
    "name": "豆汁黄",
    "hex": "#F8E8C1",
    "pinyin": "douzhihuang"
   },
   {
    "name": "象牙黄",
    "hex": "#F0D695",
    "pinyin": "xiangyahuang"
   },
   {
    "name": "酪黄",
    "hex": "#F6DEAD",
    "pinyin": "laohuang"
   },
   {
    "name": "香水玫瑰黄",
    "hex": "#F7DA94",
    "pinyin": "xiangshuimeiguihuang"
   },
   {
    "name": "鲛青",
    "hex": "#87723E",
    "pinyin": "jiaoqing"
   },
   {
    "name": "鸡蛋黄",
    "hex": "#FBB612",
    "pinyin": "jidanhuang"
   },
   {
    "name": "鹅掌黄",
    "hex": "#FBB929",
    "pinyin": "ezhanghuang"
   },
   {
    "name": "鹦鹉冠黄",
    "hex": "#F6C430",
    "pinyin": "yingwuguanhuang"
   },
   {
    "name": "麦芽糖黄",
    "hex": "#F9D27D",
    "pinyin": "maiyatanghuang"
   },
   {
    "name": "鼬黄",
    "hex": "#FCB70A",
    "pinyin": "youhuang"
   },
   {
    "name": "乳鸭黄",
    "hex": "#FFC90C",
    "pinyin": "ruyahuang"
   },
   {
    "name": "佛手黄",
    "hex": "#FED71A",
    "pinyin": "foshouhuang"
   },
   {
    "name": "向日葵黄",
    "hex": "#FECC11",
    "pinyin": "xiangrikuihuang"
   },
   {
    "name": "大豆黄",
    "hex": "#FBCD31",
    "pinyin": "dadouhuang"
   },
   {
    "name": "姜黄",
    "hex": "#E2C027",
    "pinyin": "jianghuang"
   },
   {
    "name": "木瓜黄",
    "hex": "#F9C116",
    "pinyin": "muguahuang"
   },
   {
    "name": "杏仁黄",
    "hex": "#F7E8AA",
    "pinyin": "xingrenhuang"
   },
   {
    "name": "柚黄",
    "hex": "#F1CA17",
    "pinyin": "youhuang"
   },
   {
    "name": "柠檬黄",
    "hex": "#FCD337",
    "pinyin": "ningmenghuang"
   },
   {
    "name": "油菜花黄",
    "hex": "#FBDA41",
    "pinyin": "youcaihuahuang"
   },
   {
    "name": "淡茧黄",
    "hex": "#F9D770",
    "pinyin": "danjianhuang"
   },
   {
    "name": "硫华黄",
    "hex": "#F2CE2B",
    "pinyin": "liuhuahuang"
   },
   {
    "name": "秋葵黄",
    "hex": "#EED045",
    "pinyin": "qiukuihuang"
   },
   {
    "name": "素馨黄",
    "hex": "#FCCB16",
    "pinyin": "suxinhuang"
   },
   {
    "name": "芒果黄",
    "hex": "#DDC871",
    "pinyin": "mangguohuang"
   },
   {
    "name": "茉莉黄",
    "hex": "#F8DF72",
    "pinyin": "molihuang"
   },
   {
    "name": "草黄",
    "hex": "#D2B42C",
    "pinyin": "caohuang"
   },
   {
    "name": "葵扇黄",
    "hex": "#F8D86A",
    "pinyin": "kuishanhuang"
   },
   {
    "name": "蒿黄",
    "hex": "#DFC243",
    "pinyin": "haohuang"
   },
   {
    "name": "藤黄",
    "hex": "#FFD111",
    "pinyin": "tenghuang"
   },
   {
    "name": "蝶黄",
    "hex": "#E2D849",
    "pinyin": "diehuang"
   },
   {
    "name": "谷黄",
    "hex": "#E8B004",
    "pinyin": "guhuang"
   },
   {
    "name": "金瓜黄",
    "hex": "#FCD217",
    "pinyin": "jinguahuang"
   },
   {
    "name": "金盏黄",
    "hex": "#FCC307",
    "pinyin": "jinzhanhuang"
   },
   {
    "name": "雅梨黄",
    "hex": "#FBC82F",
    "pinyin": "yalihuang"
   },
   {
    "name": "香蕉黄",
    "hex": "#E4BF11",
    "pinyin": "xiangjiaohuang"
   },
   {
    "name": "麦秆黄",
    "hex": "#F8DF70",
    "pinyin": "maiganhuang"
   },
   {
    "name": "黄连黄",
    "hex": "#FCC515",
    "pinyin": "huanglianhuang"
   },
   {
    "name": "姚黄",
    "hex": "#D0DEAA",
    "pinyin": "yaohuang"
   }
  ],
  "green": [
   {
    "name": "古铜绿",
    "hex": "#533C1B",
    "pinyin": "gutonglv"
   },
   {
    "name": "暗海水绿",
    "hex": "#584717",
    "pinyin": "anhaishuilv"
   },
   {
    "name": "棕榈绿",
    "hex": "#5B4913",
    "pinyin": "zonglvlv"
   },
   {
    "name": "灰绿",
    "hex": "#8A6913",
    "pinyin": "huilv"
   },
   {
    "name": "焦茶绿",
    "hex": "#553B18",
    "pinyin": "jiaochalv"
   },
   {
    "name": "粽叶绿",
    "hex": "#876818",
    "pinyin": "zongyelv"
   },
   {
    "name": "蜴蜊绿",
    "hex": "#835E1D",
    "pinyin": "yililv"
   },
   {
    "name": "蟹壳绿",
    "hex": "#513C20",
    "pinyin": "xiekelv"
   },
   {
    "name": "橄榄绿",
    "hex": "#5E5314",
    "pinyin": "ganlanlv"
   },
   {
    "name": "潭水绿",
    "hex": "#645822",
    "pinyin": "tanshuilv"
   },
   {
    "name": "枯绿",
    "hex": "#B78D12",
    "pinyin": "kulv"
   },
   {
    "name": "新禾绿",
    "hex": "#D2B116",
    "pinyin": "xinhelv"
   },
   {
    "name": "槐花黄绿",
    "hex": "#D2D97A",
    "pinyin": "huaihuahuanglv"
   },
   {
    "name": "橄榄黄绿",
    "hex": "#BEC936",
    "pinyin": "ganlanhuanglv"
   },
   {
    "name": "海沫绿",
    "hex": "#E2E7BF",
    "pinyin": "haimolv"
   },
   {
    "name": "淡灰绿",
    "hex": "#AD9E5F",
    "pinyin": "danhuilv"
   },
   {
    "name": "碧螺春绿",
    "hex": "#867018",
    "pinyin": "biluochunlv"
   },
   {
    "name": "苔绿",
    "hex": "#887322",
    "pinyin": "tailv"
   },
   {
    "name": "草灰绿",
    "hex": "#8E804B",
    "pinyin": "caohuilv"
   },
   {
    "name": "嘉陵水绿",
    "hex": "#ADD5A2",
    "pinyin": "jialingshuilv"
   },
   {
    "name": "孔雀绿",
    "hex": "#229453",
    "pinyin": "kongquelv"
   },
   {
    "name": "宝石绿",
    "hex": "#41AE3C",
    "pinyin": "baoshilv"
   },
   {
    "name": "宫殿绿",
    "hex": "#20894D",
    "pinyin": "gongdianlv"
   },
   {
    "name": "明绿",
    "hex": "#9ECCAB",
    "pinyin": "minglv"
   },
   {
    "name": "松霜绿",
    "hex": "#83A78D",
    "pinyin": "songshuanglv"
   },
   {
    "name": "橄榄石绿",
    "hex": "#B2CF87",
    "pinyin": "ganlanshilv"
   },
   {
    "name": "毛绿",
    "hex": "#66C18C",
    "pinyin": "maolv"
   },
   {
    "name": "水绿",
    "hex": "#8CC269",
    "pinyin": "shuilv"
   },
   {
    "name": "油绿",
    "hex": "#253D24",
    "pinyin": "youlv"
   },
   {
    "name": "浪花绿",
    "hex": "#92B3A5",
    "pinyin": "langhualv"
   },
   {
    "name": "淡绿",
    "hex": "#61AC85",
    "pinyin": "danlv"
   },
   {
    "name": "淡翠绿",
    "hex": "#C6DFC8",
    "pinyin": "dancuilv"
   },
   {
    "name": "玉簪绿",
    "hex": "#A4CAB6",
    "pinyin": "yuzanlv"
   },
   {
    "name": "玉髓绿",
    "hex": "#41B349",
    "pinyin": "yusuilv"
   },
   {
    "name": "田园绿",
    "hex": "#68B88E",
    "pinyin": "tianyuanlv"
   },
   {
    "name": "竹篁绿",
    "hex": "#B9DEC9",
    "pinyin": "zhuhuanglv"
   },
   {
    "name": "粉绿",
    "hex": "#83CBAC",
    "pinyin": "fenlv"
   },
   {
    "name": "翠绿",
    "hex": "#20A162",
    "pinyin": "cuilv"
   },
   {
    "name": "芦苇绿",
    "hex": "#B7D07A",
    "pinyin": "luweilv"
   },
   {
    "name": "芽绿",
    "hex": "#96C24E",
    "pinyin": "yalv"
   },
   {
    "name": "苹果绿",
    "hex": "#BACF65",
    "pinyin": "pingguolv"
   },
   {
    "name": "草原远绿",
    "hex": "#9ABEAF",
    "pinyin": "caoyuanyuanlv"
   },
   {
    "name": "荷叶绿",
    "hex": "#1A6840",
    "pinyin": "heyelv"
   },
   {
    "name": "葱绿",
    "hex": "#40A070",
    "pinyin": "conglv"
   },
   {
    "name": "蔻梢绿",
    "hex": "#5DBE8A",
    "pinyin": "koushaolv"
   },
   {
    "name": "薄荷绿",
    "hex": "#207F4C",
    "pinyin": "bohelv"
   },
   {
    "name": "蛋白石绿",
    "hex": "#579572",
    "pinyin": "danbaishilv"
   },
   {
    "name": "蛙绿",
    "hex": "#45B787",
    "pinyin": "walv"
   },
   {
    "name": "蟾绿",
    "hex": "#3C9566",
    "pinyin": "chanlv"
   },
   {
    "name": "鲜绿",
    "hex": "#43B244",
    "pinyin": "xianlv"
   },
   {
    "name": "鹦鹉绿",
    "hex": "#5BAE23",
    "pinyin": "yingwulv"
   },
   {
    "name": "麦苗绿",
    "hex": "#55BB8A",
    "pinyin": "maimiaolv"
   },
   {
    "name": "铜绿",
    "hex": "#2BAE85",
    "pinyin": "tonglv"
   },
   {
    "name": "瓦松绿",
    "hex": "#6E8B74",
    "pinyin": "wasonglv"
   },
   {
    "name": "亚丁绿",
    "hex": "#428675",
    "pinyin": "yadinglv"
   },
   {
    "name": "梧枝绿",
    "hex": "#69A794",
    "pinyin": "wuzhilv"
   },
   {
    "name": "海王绿",
    "hex": "#248067",
    "pinyin": "haiwanglv"
   },
   {
    "name": "深海绿",
    "hex": "#1A3B32",
    "pinyin": "shenhailv"
   },
   {
    "name": "石绿",
    "hex": "#57C3C2",
    "pinyin": "shilv"
   },
   {
    "name": "竹绿",
    "hex": "#1BA784",
    "pinyin": "zhulv"
   },
   {
    "name": "美蝶绿",
    "hex": "#12AA9C",
    "pinyin": "meidielv"
   },
   {
    "name": "蓝绿",
    "hex": "#12A182",
    "pinyin": "lanlv"
   },
   {
    "name": "青矾绿",
    "hex": "#2C9678",
    "pinyin": "qingfanlv"
   },
   {
    "name": "飞泉绿",
    "hex": "#497568",
    "pinyin": "feiquanlv"
   }
  ],
  "cyan": [
   {
    "name": "碧青",
    "hex": "#5CB3CC",
    "pinyin": "biqing"
   },
   {
    "name": "霁青",
    "hex": "#63BBD0",
    "pinyin": "jiqing"
   }
  ],
  "blue": [
   {
    "name": "孔雀蓝",
    "hex": "#0EB0C9",
    "pinyin": "kongquelan"
   },
   {
    "name": "晚波蓝",
    "hex": "#648E93",
    "pinyin": "wanbolan"
   },
   {
    "name": "樫鸟蓝",
    "hex": "#1491A8",
    "pinyin": "jianniaolan"
   },
   {
    "name": "清水蓝",
    "hex": "#93D5DC",
    "pinyin": "qingshuilan"
   },
   {
    "name": "湖水蓝",
    "hex": "#B0D5DF",
    "pinyin": "hushuilan"
   },
   {
    "name": "瀑布蓝",
    "hex": "#51C4D3",
    "pinyin": "pubulan"
   },
   {
    "name": "玉鈫蓝",
    "hex": "#126E82",
    "pinyin": "yuqinlan"
   },
   {
    "name": "甸子蓝",
    "hex": "#10AEC2",
    "pinyin": "dianzilan"
   },
   {
    "name": "翠蓝",
    "hex": "#1E9EB3",
    "pinyin": "cuilan"
   },
   {
    "name": "胆矾蓝",
    "hex": "#0F95B0",
    "pinyin": "danfanlan"
   },
   {
    "name": "蔚蓝",
    "hex": "#29B7CB",
    "pinyin": "weilan"
   },
   {
    "name": "蜻蜓蓝",
    "hex": "#3B818C",
    "pinyin": "qingtinglan"
   },
   {
    "name": "闪蓝",
    "hex": "#7CABB1",
    "pinyin": "shanlan"
   },
   {
    "name": "云山蓝",
    "hex": "#2F90B9",
    "pinyin": "yunshanlan"
   },
   {
    "name": "海青",
    "hex": "#22A2C3",
    "pinyin": "haiqing"
   },
   {
    "name": "涧石蓝",
    "hex": "#66A9C9",
    "pinyin": "jianshilan"
   },
   {
    "name": "秋波蓝",
    "hex": "#8ABCD1",
    "pinyin": "qiubolan"
   },
   {
    "name": "苍蓝",
    "hex": "#134857",
    "pinyin": "canglan"
   },
   {
    "name": "釉蓝",
    "hex": "#1781B5",
    "pinyin": "youlan"
   },
   {
    "name": "钴蓝",
    "hex": "#1A94BC",
    "pinyin": "gulan"
   },
   {
    "name": "鸢尾蓝",
    "hex": "#158BB8",
    "pinyin": "yuanweilan"
   },
   {
    "name": "品蓝",
    "hex": "#2B73AF",
    "pinyin": "pinlan"
   },
   {
    "name": "天蓝",
    "hex": "#1677B3",
    "pinyin": "tianlan"
   },
   {
    "name": "安安蓝",
    "hex": "#3170A7",
    "pinyin": "ananlan"
   },
   {
    "name": "宝石蓝",
    "hex": "#2486B9",
    "pinyin": "baoshilan"
   },
   {
    "name": "尼罗蓝",
    "hex": "#2474B5",
    "pinyin": "niluolan"
   },
   {
    "name": "搪磁蓝",
    "hex": "#11659A",
    "pinyin": "tangcilan"
   },
   {
    "name": "星蓝",
    "hex": "#93B5CF",
    "pinyin": "xinglan"
   },
   {
    "name": "景泰蓝",
    "hex": "#2775B6",
    "pinyin": "jingtailan"
   },
   {
    "name": "晴山蓝",
    "hex": "#8FB2C9",
    "pinyin": "qingshanlan"
   },
   {
    "name": "柏林蓝",
    "hex": "#126BAE",
    "pinyin": "bolinlan"
   },
   {
    "name": "海军蓝",
    "hex": "#346C9C",
    "pinyin": "haijunlan"
   },
   {
    "name": "海涛蓝",
    "hex": "#15559A",
    "pinyin": "haitaolan"
   },
   {
    "name": "潮蓝",
    "hex": "#2983BB",
    "pinyin": "chaolan"
   },
   {
    "name": "牵牛花蓝",
    "hex": "#1177B0",
    "pinyin": "qianniuhualan"
   },
   {
    "name": "睛蓝",
    "hex": "#5698C3",
    "pinyin": "jinglan"
   },
   {
    "name": "群青",
    "hex": "#1772B4",
    "pinyin": "qunqing"
   },
   {
    "name": "羽扇豆蓝",
    "hex": "#619AC3",
    "pinyin": "yushandoulan"
   },
   {
    "name": "花青",
    "hex": "#2376B7",
    "pinyin": "huaqing"
   },
   {
    "name": "虹蓝",
    "hex": "#2177B8",
    "pinyin": "honglan"
   },
   {
    "name": "蝶翅蓝",
    "hex": "#4E7CA1",
    "pinyin": "diechilan"
   },
   {
    "name": "靛青",
    "hex": "#1661AB",
    "pinyin": "dianqing"
   },
   {
    "name": "飞燕草蓝",
    "hex": "#0F59A4",
    "pinyin": "feiyancaolan"
   },
   {
    "name": "鷃蓝",
    "hex": "#144A74",
    "pinyin": "yanlan"
   }
  ],
  "purple": [
   {
    "name": "卵石紫",
    "hex": "#30161C",
    "pinyin": "luanshizi"
   },
   {
    "name": "暗玉紫",
    "hex": "#5C2223",
    "pinyin": "anyuzi"
   },
   {
    "name": "李紫",
    "hex": "#2B1216",
    "pinyin": "lizi"
   },
   {
    "name": "栗紫",
    "hex": "#5A191B",
    "pinyin": "lizi"
   },
   {
    "name": "猪肝紫",
    "hex": "#541E24",
    "pinyin": "zhuganzi"
   },
   {
    "name": "甘蔗紫",
    "hex": "#621624",
    "pinyin": "ganzhezi"
   },
   {
    "name": "石竹紫",
    "hex": "#63071C",
    "pinyin": "shizhuzi"
   },
   {
    "name": "茄皮紫",
    "hex": "#2D0C13",
    "pinyin": "qiepizi"
   },
   {
    "name": "葡萄紫",
    "hex": "#4C1F24",
    "pinyin": "putaozi"
   },
   {
    "name": "葡萄酱紫",
    "hex": "#5A1216",
    "pinyin": "putaojiangzi"
   },
   {
    "name": "貂紫",
    "hex": "#5D3131",
    "pinyin": "diaozi"
   },
   {
    "name": "酱紫",
    "hex": "#4D1018",
    "pinyin": "jiangzi"
   },
   {
    "name": "金鱼紫",
    "hex": "#500A16",
    "pinyin": "jinyuzi"
   },
   {
    "name": "墨紫",
    "hex": "#310F1B",
    "pinyin": "mozi"
   },
   {
    "name": "火鹅紫",
    "hex": "#33141E",
    "pinyin": "huoezi"
   },
   {
    "name": "菜头紫",
    "hex": "#951C48",
    "pinyin": "caitouzi"
   },
   {
    "name": "鹞冠紫",
    "hex": "#621D34",
    "pinyin": "yaoguanzi"
   },
   {
    "name": "山梗紫",
    "hex": "#61649F",
    "pinyin": "shangengzi"
   },
   {
    "name": "晶石紫",
    "hex": "#1F2040",
    "pinyin": "jingshizi"
   },
   {
    "name": "满天星紫",
    "hex": "#2E317C",
    "pinyin": "mantianxingzi"
   },
   {
    "name": "藤萝紫",
    "hex": "#8076A3",
    "pinyin": "tengluozi"
   },
   {
    "name": "螺甸紫",
    "hex": "#74759B",
    "pinyin": "luodianzi"
   },
   {
    "name": "野菊紫",
    "hex": "#525288",
    "pinyin": "yejuzi"
   },
   {
    "name": "野葡萄紫",
    "hex": "#302F4B",
    "pinyin": "yeputaozi"
   },
   {
    "name": "槿紫",
    "hex": "#806D9E",
    "pinyin": "jinzi"
   },
   {
    "name": "蕈紫",
    "hex": "#815C94",
    "pinyin": "xunzi"
   },
   {
    "name": "桔梗紫",
    "hex": "#813C85",
    "pinyin": "jiegengzi"
   },
   {
    "name": "凤信紫",
    "hex": "#C8ADC4",
    "pinyin": "fengxinzi"
   },
   {
    "name": "扁豆紫",
    "hex": "#A35C8F",
    "pinyin": "biandouzi"
   },
   {
    "name": "牵牛紫",
    "hex": "#681752",
    "pinyin": "qianniuzi"
   },
   {
    "name": "芓紫",
    "hex": "#894276",
    "pinyin": "zizi"
   },
   {
    "name": "芥花紫",
    "hex": "#983680",
    "pinyin": "jiehuazi"
   },
   {
    "name": "葛巾紫",
    "hex": "#7E2065",
    "pinyin": "gejinzi"
   },
   {
    "name": "青莲",
    "hex": "#8B2671",
    "pinyin": "qinglian"
   },
   {
    "name": "魏紫",
    "hex": "#7E1671",
    "pinyin": "weizi"
   },
   {
    "name": "古铜紫",
    "hex": "#440E25",
    "pinyin": "gutongzi"
   },
   {
    "name": "樱草紫",
    "hex": "#C06F98",
    "pinyin": "yingcaozi"
   },
   {
    "name": "檀紫",
    "hex": "#381924",
    "pinyin": "tanzi"
   },
   {
    "name": "洋葱紫",
    "hex": "#A8456B",
    "pinyin": "yangcongzi"
   },
   {
    "name": "海象紫",
    "hex": "#4B1E2F",
    "pinyin": "haixiangzi"
   },
   {
    "name": "玫瑰紫",
    "hex": "#BA2F7B",
    "pinyin": "meiguizi"
   },
   {
    "name": "绀紫",
    "hex": "#461629",
    "pinyin": "ganzi"
   },
   {
    "name": "苋菜紫",
    "hex": "#9B1E64",
    "pinyin": "xiancaizi"
   },
   {
    "name": "荸荠紫",
    "hex": "#411C35",
    "pinyin": "biqizi"
   },
   {
    "name": "萝兰紫",
    "hex": "#C08EAF",
    "pinyin": "luolanzi"
   },
   {
    "name": "豆蔻紫",
    "hex": "#AD6598",
    "pinyin": "doukouzi"
   },
   {
    "name": "青蛤壳紫",
    "hex": "#BC84A8",
    "pinyin": "qinghakezi"
   },
   {
    "name": "龙睛鱼紫",
    "hex": "#4E2A40",
    "pinyin": "longjingyuzi"
   }
  ],
  "magenta": [
   {
    "name": "品红",
    "hex": "#EF3473",
    "pinyin": "pinhong"
   },
   {
    "name": "玫瑰粉",
    "hex": "#F8B37F",
    "pinyin": "meiguifen"
   },
   {
    "name": "瓜瓤粉",
    "hex": "#F9CB8B",
    "pinyin": "guarangfen"
   },
   {
    "name": "牡丹粉红",
    "hex": "#EEA2A4",
    "pinyin": "mudanfenhong"
   },
   {
    "name": "介壳淡粉红",
    "hex": "#F7CFBA",
    "pinyin": "jiekedanfenhong"
   },
   {
    "name": "玉粉红",
    "hex": "#E8B49A",
    "pinyin": "yufenhong"
   },
   {
    "name": "藕荷",
    "hex": "#EDC3AE",
    "pinyin": "ouhe"
   },
   {
    "name": "桃红",
    "hex": "#F0ADA0",
    "pinyin": "taohong"
   },
   {
    "name": "淡桃红",
    "hex": "#F6CEC1",
    "pinyin": "dantaohong"
   },
   {
    "name": "粉红",
    "hex": "#F2B9B2",
    "pinyin": "fenhong"
   },
   {
    "name": "玫瑰红",
    "hex": "#D2357D",
    "pinyin": "meiguihong"
   }
  ],
  "gray": [
   {
    "name": "玫瑰灰",
    "hex": "#4B2E2B",
    "pinyin": "meiguihui"
   },
   {
    "name": "中灰驼",
    "hex": "#603D30",
    "pinyin": "zhonghuituo"
   },
   {
    "name": "中红灰",
    "hex": "#8B614D",
    "pinyin": "zhonghonghui"
   },
   {
    "name": "橄榄灰",
    "hex": "#503E2A",
    "pinyin": "ganlanhui"
   },
   {
    "name": "淡玫瑰灰",
    "hex": "#B89485",
    "pinyin": "danmeiguihui"
   },
   {
    "name": "猴毛灰",
    "hex": "#97846C",
    "pinyin": "houmaohui"
   },
   {
    "name": "珠母灰",
    "hex": "#64483D",
    "pinyin": "zhumuhui"
   },
   {
    "name": "蟹壳灰",
    "hex": "#695E45",
    "pinyin": "xiekehui"
   },
   {
    "name": "尘灰",
    "hex": "#B6A476",
    "pinyin": "chenhui"
   },
   {
    "name": "月灰",
    "hex": "#B7AE8F",
    "pinyin": "yuehui"
   },
   {
    "name": "斑鸠灰",
    "hex": "#482936",
    "pinyin": "banjiuhui"
   },
   {
    "name": "紫灰",
    "hex": "#5D3F51",
    "pinyin": "zihui"
   },
   {
    "name": "海报灰",
    "hex": "#483332",
    "pinyin": "haibaohui"
   },
   {
    "name": "淡铁灰",
    "hex": "#5B423A",
    "pinyin": "dantiehui"
   },
   {
    "name": "石板灰",
    "hex": "#624941",
    "pinyin": "shibanhui"
   },
   {
    "name": "苍蝇灰",
    "hex": "#36282B",
    "pinyin": "cangyinghui"
   },
   {
    "name": "鼠背灰",
    "hex": "#73575C",
    "pinyin": "shubeihui"
   },
   {
    "name": "初桃粉红",
    "hex": "#F6DCCE",
    "pinyin": "chutaofenhong"
   },
   {
    "name": "晓灰",
    "hex": "#D4C4B7",
    "pinyin": "xiaohui"
   },
   {
    "name": "松鼠灰",
    "hex": "#4F4032",
    "pinyin": "songshuhui"
   },
   {
    "name": "浅灰",
    "hex": "#DAD4CB",
    "pinyin": "qianhui"
   },
   {
    "name": "海鸥灰",
    "hex": "#9A8878",
    "pinyin": "haiouhui"
   },
   {
    "name": "淡松烟",
    "hex": "#4D4030",
    "pinyin": "dansongyan"
   },
   {
    "name": "淡银灰",
    "hex": "#C1B2A3",
    "pinyin": "danyinhui"
   },
   {
    "name": "燕羽灰",
    "hex": "#685E48",
    "pinyin": "yanyuhui"
   },
   {
    "name": "珍珠灰",
    "hex": "#E4DFD7",
    "pinyin": "zhenzhuhui"
   },
   {
    "name": "百灵鸟灰",
    "hex": "#B4A992",
    "pinyin": "bailingniaohui"
   },
   {
    "name": "蛛网灰",
    "hex": "#B7A091",
    "pinyin": "zhuwanghui"
   },
   {
    "name": "银灰",
    "hex": "#918072",
    "pinyin": "yinhui"
   },
   {
    "name": "银鼠灰",
    "hex": "#B5AA90",
    "pinyin": "yinshuhui"
   },
   {
    "name": "鹤灰",
    "hex": "#4A4035",
    "pinyin": "hehui"
   },
   {
    "name": "云杉绿",
    "hex": "#15231B",
    "pinyin": "yunshanlv"
   },
   {
    "name": "艾绿",
    "hex": "#CAD3C3",
    "pinyin": "ailv"
   },
   {
    "name": "云峰白",
    "hex": "#D8E3E7",
    "pinyin": "yunfengbai"
   },
   {
    "name": "井天蓝",
    "hex": "#C3D7DF",
    "pinyin": "jingtianlan"
   },
   {
    "name": "海天蓝",
    "hex": "#C6E6E8",
    "pinyin": "haitianlan"
   },
   {
    "name": "深灰蓝",
    "hex": "#132C33",
    "pinyin": "shenhuilan"
   },
   {
    "name": "灰蓝",
    "hex": "#21373D",
    "pinyin": "huilan"
   },
   {
    "name": "穹灰",
    "hex": "#C4D7D6",
    "pinyin": "qionghui"
   },
   {
    "name": "绿灰",
    "hex": "#314A43",
    "pinyin": "lvhui"
   },
   {
    "name": "苍绿",
    "hex": "#223E36",
    "pinyin": "canglv"
   },
   {
    "name": "莽丛绿",
    "hex": "#141E1B",
    "pinyin": "mangconglv"
   },
   {
    "name": "远天蓝",
    "hex": "#D0DFE6",
    "pinyin": "yuantianlan"
   },
   {
    "name": "鸥蓝",
    "hex": "#C7D2D4",
    "pinyin": "oulan"
   },
   {
    "name": "云水蓝",
    "hex": "#BACCD9",
    "pinyin": "yunshuilan"
   },
   {
    "name": "战舰灰",
    "hex": "#495C69",
    "pinyin": "zhanjianhui"
   },
   {
    "name": "暗蓝",
    "hex": "#101F30",
    "pinyin": "anlan"
   },
   {
    "name": "暗蓝紫",
    "hex": "#131124",
    "pinyin": "anlanzi"
   },
   {
    "name": "暗龙胆紫",
    "hex": "#22202E",
    "pinyin": "anlongdanzi"
   },
   {
    "name": "淡蓝灰",
    "hex": "#5E7987",
    "pinyin": "danlanhui"
   },
   {
    "name": "淡蓝紫",
    "hex": "#A7A8BD",
    "pinyin": "danlanzi"
   },
   {
    "name": "燕颔蓝",
    "hex": "#131824",
    "pinyin": "yanhanlan"
   },
   {
    "name": "钢蓝",
    "hex": "#0F1423",
    "pinyin": "ganglan"
   },
   {
    "name": "钢青",
    "hex": "#142334",
    "pinyin": "gangqing"
   },
   {
    "name": "青灰",
    "hex": "#2B333E",
    "pinyin": "qinghui"
   },
   {
    "name": "鲸鱼灰",
    "hex": "#475164",
    "pinyin": "jingyuhui"
   },
   {
    "name": "鸽蓝",
    "hex": "#1C2938",
    "pinyin": "gelan"
   },
   {
    "name": "淡牵牛紫",
    "hex": "#D1C2D3",
    "pinyin": "danqianniuzi"
   },
   {
    "name": "乌梅紫",
    "hex": "#1E131D",
    "pinyin": "wumeizi"
   },
   {
    "name": "深牵牛紫",
    "hex": "#1C0D1A",
    "pinyin": "shenqianniuzi"
   },
   {
    "name": "芝兰紫",
    "hex": "#E9CCD3",
    "pinyin": "zhilanzi"
   },
   {
    "name": "蓟粉红",
    "hex": "#E6D2D5",
    "pinyin": "jifenhong"
   },
   {
    "name": "丁香淡紫",
    "hex": "#E9D7DF",
    "pinyin": "dingxiangdanzi"
   },
   {
    "name": "古鼎灰",
    "hex": "#36292F",
    "pinyin": "gudinghui"
   },
   {
    "name": "暮云灰",
    "hex": "#4F383E",
    "pinyin": "muyunhui"
   },
   {
    "name": "淡青紫",
    "hex": "#E0C8D1",
    "pinyin": "danqingzi"
   },
   {
    "name": "磨石紫",
    "hex": "#382129",
    "pinyin": "moshizi"
   },
   {
    "name": "隐红灰",
    "hex": "#B598A1",
    "pinyin": "yinhonghui"
   },
   {
    "name": "中灰",
    "hex": "#A49C93",
    "pinyin": "zhonghui"
   },
   {
    "name": "冰山蓝",
    "hex": "#A4ACA7",
    "pinyin": "bingshanlan"
   },
   {
    "name": "剑锋紫",
    "hex": "#3E3841",
    "pinyin": "jianfengzi"
   },
   {
    "name": "垩灰",
    "hex": "#737C7B",
    "pinyin": "ehui"
   },
   {
    "name": "夏云灰",
    "hex": "#617172",
    "pinyin": "xiayunhui"
   },
   {
    "name": "夜灰",
    "hex": "#847C74",
    "pinyin": "yehui"
   },
   {
    "name": "大理石灰",
    "hex": "#C4CBCF",
    "pinyin": "dalishihui"
   },
   {
    "name": "嫩灰",
    "hex": "#74787A",
    "pinyin": "nenhui"
   },
   {
    "name": "明灰",
    "hex": "#8A988E",
    "pinyin": "minghui"
   },
   {
    "name": "星灰",
    "hex": "#B2BBBE",
    "pinyin": "xinghui"
   },
   {
    "name": "月影白",
    "hex": "#C0C4C3",
    "pinyin": "yueyingbai"
   },
   {
    "name": "槲寄生绿",
    "hex": "#2B312C",
    "pinyin": "hujishenglv"
   },
   {
    "name": "水牛灰",
    "hex": "#2F2F35",
    "pinyin": "shuiniuhui"
   },
   {
    "name": "沙鱼灰",
    "hex": "#35333C",
    "pinyin": "shayuhui"
   },
   {
    "name": "河豚灰",
    "hex": "#393733",
    "pinyin": "hetunhui"
   },
   {
    "name": "淡绿灰",
    "hex": "#70887D",
    "pinyin": "danlvhui"
   },
   {
    "name": "深灰",
    "hex": "#81776E",
    "pinyin": "shenhui"
   },
   {
    "name": "牛角灰",
    "hex": "#2D2E36",
    "pinyin": "niujiaohui"
   },
   {
    "name": "狼烟灰",
    "hex": "#5D655F",
    "pinyin": "langyanhui"
   },
   {
    "name": "玛瑙灰",
    "hex": "#CFCCC9",
    "pinyin": "manaohui"
   },
   {
    "name": "瓦灰",
    "hex": "#867E76",
    "pinyin": "wahui"
   },
   {
    "name": "瓦罐灰",
    "hex": "#47484C",
    "pinyin": "waguanhui"
   },
   {
    "name": "田螺绿",
    "hex": "#5E665B",
    "pinyin": "tianluolv"
   },
   {
    "name": "白屈菜绿",
    "hex": "#485B4D",
    "pinyin": "baiqucailv"
   },
   {
    "name": "芡食白",
    "hex": "#E2E1E4",
    "pinyin": "qianshibai"
   },
   {
    "name": "芦灰",
    "hex": "#856D72",
    "pinyin": "luhui"
   },
   {
    "name": "芦穗灰",
    "hex": "#BDAEAD",
    "pinyin": "lusuihui"
   },
   {
    "name": "苷蓝绿",
    "hex": "#1F2623",
    "pinyin": "ganlanlv"
   },
   {
    "name": "蒽油绿",
    "hex": "#373834",
    "pinyin": "enyoulv"
   },
   {
    "name": "虾壳青",
    "hex": "#869D9D",
    "pinyin": "xiakeqing"
   },
   {
    "name": "远山紫",
    "hex": "#CCCCD6",
    "pinyin": "yuanshanzi"
   },
   {
    "name": "铅灰",
    "hex": "#BBB5AC",
    "pinyin": "qianhui"
   },
   {
    "name": "银鱼白",
    "hex": "#CDD1D3",
    "pinyin": "yinyubai"
   },
   {
    "name": "锌灰",
    "hex": "#7A7374",
    "pinyin": "xinhui"
   },
   {
    "name": "镍灰",
    "hex": "#9FA39A",
    "pinyin": "niehui"
   },
   {
    "name": "长石灰",
    "hex": "#363433",
    "pinyin": "changshihui"
   },
   {
    "name": "雁灰",
    "hex": "#80766E",
    "pinyin": "yanhui"
   },
   {
    "name": "鱼尾灰",
    "hex": "#5E616D",
    "pinyin": "yuweihui"
   },
   {
    "name": "黄昏灰",
    "hex": "#474B4C",
    "pinyin": "huanghunhui"
   },
   {
    "name": "龙葵紫",
    "hex": "#322F3B",
    "pinyin": "longkuizi"
   }
  ],
  "white": [
   {
    "name": "莲子白",
    "hex": "#E5D3AA",
    "pinyin": "lianzibai"
   },
   {
    "name": "菊蕾白",
    "hex": "#E9DDB6",
    "pinyin": "juleibai"
   },
   {
    "name": "汉白玉",
    "hex": "#F8F4ED",
    "pinyin": "hanbaiyu"
   },
   {
    "name": "淡米粉",
    "hex": "#FBEEE2",
    "pinyin": "danmifen"
   },
   {
    "name": "粉白",
    "hex": "#FBF2E3",
    "pinyin": "fenbai"
   },
   {
    "name": "草珠红",
    "hex": "#F8EBE6",
    "pinyin": "caozhuhong"
   },
   {
    "name": "荔肉白",
    "hex": "#F2E6CE",
    "pinyin": "liroubai"
   },
   {
    "name": "荷花白",
    "hex": "#FBECDE",
    "pinyin": "hehuabai"
   },
   {
    "name": "落英淡粉",
    "hex": "#F9E8D0",
    "pinyin": "luoyingdanfen"
   },
   {
    "name": "蚌肉白",
    "hex": "#F9F1DB",
    "pinyin": "bangroubai"
   },
   {
    "name": "鱼肚白",
    "hex": "#F7F4ED",
    "pinyin": "yudubai"
   },
   {
    "name": "乳白",
    "hex": "#F9F4DC",
    "pinyin": "rubai"
   },
   {
    "name": "银白",
    "hex": "#F1F0ED",
    "pinyin": "yinbai"
   },
   {
    "name": "嫩菊绿",
    "hex": "#F0F5E5",
    "pinyin": "nenjulv"
   },
   {
    "name": "月白",
    "hex": "#EEF7F2",
    "pinyin": "yuebai"
   },
   {
    "name": "艾背绿",
    "hex": "#DFECD5",
    "pinyin": "aibeilv"
   },
   {
    "name": "淡藤萝紫",
    "hex": "#F2E7E5",
    "pinyin": "dantengluozi"
   },
   {
    "name": "马鞭草紫",
    "hex": "#EDE3E7",
    "pinyin": "mabiancaozi"
   },
   {
    "name": "海参灰",
    "hex": "#FFFEFA",
    "pinyin": "haishenhui"
   },
   {
    "name": "象牙白",
    "hex": "#FFFEF8",
    "pinyin": "xiangyabai"
   },
   {
    "name": "雪白",
    "hex": "#FFFEF9",
    "pinyin": "xuebai"
   }
  ]
 },
 "css": [
  {
   "name": "aliceblue",
   "hex": "#F0F8FF",
   "zh": "爱丽丝蓝",
   "py": "ailisilan"
  },
  {
   "name": "antiquewhite",
   "hex": "#FAEBD7",
   "zh": "古董白",
   "py": "gudongbai"
  },
  {
   "name": "aqua",
   "hex": "#00FFFF",
   "zh": "青色",
   "py": "qingse"
  },
  {
   "name": "aquamarine",
   "hex": "#7FFFD4",
   "zh": "碧绿",
   "py": "bilv"
  },
  {
   "name": "azure",
   "hex": "#F0FFFF",
   "zh": "天青",
   "py": "tianqing"
  },
  {
   "name": "beige",
   "hex": "#F5F5DC",
   "zh": "米色",
   "py": "mise"
  },
  {
   "name": "bisque",
   "hex": "#FFE4C4",
   "zh": "浓汤色",
   "py": "nongtangse"
  },
  {
   "name": "black",
   "hex": "#000000",
   "zh": "纯黑",
   "py": "chunhei"
  },
  {
   "name": "blanchedalmond",
   "hex": "#FFEBCD",
   "zh": "杏仁白",
   "py": "xingrenbai"
  },
  {
   "name": "blue",
   "hex": "#0000FF",
   "zh": "蓝色",
   "py": "lanse"
  },
  {
   "name": "blueviolet",
   "hex": "#8A2BE2",
   "zh": "蓝紫",
   "py": "lanzi"
  },
  {
   "name": "brown",
   "hex": "#A52A2A",
   "zh": "褐色",
   "py": "hese"
  },
  {
   "name": "burlywood",
   "hex": "#DEB887",
   "zh": "原木色",
   "py": "yuanmuse"
  },
  {
   "name": "cadetblue",
   "hex": "#5F9EA0",
   "zh": "军校蓝",
   "py": "junxiaolan"
  },
  {
   "name": "chartreuse",
   "hex": "#7FFF00",
   "zh": "查特酒绿",
   "py": "chatejiulv"
  },
  {
   "name": "chocolate",
   "hex": "#D2691E",
   "zh": "巧克力色",
   "py": "qiaokelise"
  },
  {
   "name": "coral",
   "hex": "#FF7F50",
   "zh": "珊瑚色",
   "py": "shanhuse"
  },
  {
   "name": "cornflowerblue",
   "hex": "#6495ED",
   "zh": "矢车菊蓝",
   "py": "shichejulan"
  },
  {
   "name": "cornsilk",
   "hex": "#FFF8DC",
   "zh": "玉米丝",
   "py": "yumisi"
  },
  {
   "name": "crimson",
   "hex": "#DC143C",
   "zh": "猩红",
   "py": "xinghong"
  },
  {
   "name": "cyan",
   "hex": "#00FFFF",
   "zh": "青色",
   "py": "qingse"
  },
  {
   "name": "darkblue",
   "hex": "#00008B",
   "zh": "深蓝",
   "py": "shenlan"
  },
  {
   "name": "darkcyan",
   "hex": "#008B8B",
   "zh": "暗青",
   "py": "anqing"
  },
  {
   "name": "darkgoldenrod",
   "hex": "#B8860B",
   "zh": "深金菊黄",
   "py": "shenjinjuhuang"
  },
  {
   "name": "darkgray",
   "hex": "#A9A9A9",
   "zh": "深灰",
   "py": "shenhui"
  },
  {
   "name": "darkgreen",
   "hex": "#006400",
   "zh": "深绿",
   "py": "shenlv"
  },
  {
   "name": "darkgrey",
   "hex": "#A9A9A9",
   "zh": "深灰",
   "py": "shenhui"
  },
  {
   "name": "darkkhaki",
   "hex": "#BDB76B",
   "zh": "暗卡其",
   "py": "ankaqi"
  },
  {
   "name": "darkmagenta",
   "hex": "#8B008B",
   "zh": "深品红",
   "py": "shenpinhong"
  },
  {
   "name": "darkolivegreen",
   "hex": "#556B2F",
   "zh": "暗橄榄绿",
   "py": "anganlanlv"
  },
  {
   "name": "darkorange",
   "hex": "#FF8C00",
   "zh": "深橙",
   "py": "shencheng"
  },
  {
   "name": "darkorchid",
   "hex": "#9932CC",
   "zh": "深兰花紫",
   "py": "shenlanhuazi"
  },
  {
   "name": "darkred",
   "hex": "#8B0000",
   "zh": "暗红",
   "py": "anhong"
  },
  {
   "name": "darksalmon",
   "hex": "#E9967A",
   "zh": "深鲑鱼红",
   "py": "shenguiyuhong"
  },
  {
   "name": "darkseagreen",
   "hex": "#8FBC8F",
   "zh": "深海绿",
   "py": "shenhailv"
  },
  {
   "name": "darkslateblue",
   "hex": "#483D8B",
   "zh": "暗石板蓝",
   "py": "anshibanlan"
  },
  {
   "name": "darkslategray",
   "hex": "#2F4F4F",
   "zh": "深石板灰",
   "py": "shenshibanhui"
  },
  {
   "name": "darkslategrey",
   "hex": "#2F4F4F",
   "zh": "深石板灰",
   "py": "shenshibanhui"
  },
  {
   "name": "darkturquoise",
   "hex": "#00CED1",
   "zh": "深绿松石",
   "py": "shenlvsongshi"
  },
  {
   "name": "darkviolet",
   "hex": "#9400D3",
   "zh": "深紫罗兰",
   "py": "shenziluolan"
  },
  {
   "name": "deeppink",
   "hex": "#FF1493",
   "zh": "深粉红",
   "py": "shenfenhong"
  },
  {
   "name": "deepskyblue",
   "hex": "#00BFFF",
   "zh": "深天蓝",
   "py": "shentianlan"
  },
  {
   "name": "dimgray",
   "hex": "#696969",
   "zh": "暗灰",
   "py": "anhui"
  },
  {
   "name": "dimgrey",
   "hex": "#696969",
   "zh": "暗灰",
   "py": "anhui"
  },
  {
   "name": "dodgerblue",
   "hex": "#1E90FF",
   "zh": "道奇蓝",
   "py": "daoqilan"
  },
  {
   "name": "firebrick",
   "hex": "#B22222",
   "zh": "砖红",
   "py": "zhuanhong"
  },
  {
   "name": "floralwhite",
   "hex": "#FFFAF0",
   "zh": "花卉白",
   "py": "huahuibai"
  },
  {
   "name": "forestgreen",
   "hex": "#228B22",
   "zh": "森林绿",
   "py": "senlinlv"
  },
  {
   "name": "fuchsia",
   "hex": "#FF00FF",
   "zh": "紫红",
   "py": "zihong"
  },
  {
   "name": "gainsboro",
   "hex": "#DCDCDC",
   "zh": "庚斯博罗灰",
   "py": "gengsiboluohui"
  },
  {
   "name": "ghostwhite",
   "hex": "#F8F8FF",
   "zh": "幽灵白",
   "py": "youlingbai"
  },
  {
   "name": "gold",
   "hex": "#FFD700",
   "zh": "金色",
   "py": "jinse"
  },
  {
   "name": "goldenrod",
   "hex": "#DAA520",
   "zh": "金菊黄",
   "py": "jinjuhuang"
  },
  {
   "name": "gray",
   "hex": "#808080",
   "zh": "灰",
   "py": "hui"
  },
  {
   "name": "green",
   "hex": "#008000",
   "zh": "绿色",
   "py": "lvse"
  },
  {
   "name": "greenyellow",
   "hex": "#ADFF2F",
   "zh": "绿黄",
   "py": "lvhuang"
  },
  {
   "name": "grey",
   "hex": "#808080",
   "zh": "灰",
   "py": "hui"
  },
  {
   "name": "honeydew",
   "hex": "#F0FFF0",
   "zh": "蜜露",
   "py": "milu"
  },
  {
   "name": "hotpink",
   "hex": "#FF69B4",
   "zh": "亮粉",
   "py": "liangfen"
  },
  {
   "name": "indianred",
   "hex": "#CD5C5C",
   "zh": "印度红",
   "py": "yinduhong"
  },
  {
   "name": "indigo",
   "hex": "#4B0082",
   "zh": "靛蓝",
   "py": "dianlan"
  },
  {
   "name": "ivory",
   "hex": "#FFFFF0",
   "zh": "象牙白",
   "py": "xiangyabai"
  },
  {
   "name": "khaki",
   "hex": "#F0E68C",
   "zh": "卡其",
   "py": "kaqi"
  },
  {
   "name": "lavender",
   "hex": "#E6E6FA",
   "zh": "薰衣草",
   "py": "xunyicao"
  },
  {
   "name": "lavenderblush",
   "hex": "#FFF0F5",
   "zh": "淡紫红",
   "py": "danzihong"
  },
  {
   "name": "lawngreen",
   "hex": "#7CFC00",
   "zh": "草绿",
   "py": "caolv"
  },
  {
   "name": "lemonchiffon",
   "hex": "#FFFACD",
   "zh": "柠檬绸",
   "py": "ningmengchou"
  },
  {
   "name": "lightblue",
   "hex": "#ADD8E6",
   "zh": "浅蓝",
   "py": "qianlan"
  },
  {
   "name": "lightcoral",
   "hex": "#F08080",
   "zh": "浅珊瑚",
   "py": "qianshanhu"
  },
  {
   "name": "lightcyan",
   "hex": "#E0FFFF",
   "zh": "浅青",
   "py": "qianqing"
  },
  {
   "name": "lightgoldenrodyellow",
   "hex": "#FAFAD2",
   "zh": "浅金菊黄",
   "py": "qianjinjuhuang"
  },
  {
   "name": "lightgray",
   "hex": "#D3D3D3",
   "zh": "浅灰",
   "py": "qianhui"
  },
  {
   "name": "lightgreen",
   "hex": "#90EE90",
   "zh": "浅绿",
   "py": "qianlv"
  },
  {
   "name": "lightgrey",
   "hex": "#D3D3D3",
   "zh": "浅灰",
   "py": "qianhui"
  },
  {
   "name": "lightpink",
   "hex": "#FFB6C1",
   "zh": "浅粉",
   "py": "qianfen"
  },
  {
   "name": "lightsalmon",
   "hex": "#FFA07A",
   "zh": "浅鲑鱼红",
   "py": "qianguiyuhong"
  },
  {
   "name": "lightseagreen",
   "hex": "#20B2AA",
   "zh": "浅海绿",
   "py": "qianhailv"
  },
  {
   "name": "lightskyblue",
   "hex": "#87CEFA",
   "zh": "浅天蓝",
   "py": "qiantianlan"
  },
  {
   "name": "lightslategray",
   "hex": "#778899",
   "zh": "浅石板灰",
   "py": "qianshibanhui"
  },
  {
   "name": "lightslategrey",
   "hex": "#778899",
   "zh": "浅石板灰",
   "py": "qianshibanhui"
  },
  {
   "name": "lightsteelblue",
   "hex": "#B0C4DE",
   "zh": "浅钢蓝",
   "py": "qianganglan"
  },
  {
   "name": "lightyellow",
   "hex": "#FFFFE0",
   "zh": "浅黄",
   "py": "qianhuang"
  },
  {
   "name": "lime",
   "hex": "#00FF00",
   "zh": "亮绿",
   "py": "lianglv"
  },
  {
   "name": "limegreen",
   "hex": "#32CD32",
   "zh": "莱姆绿",
   "py": "laimulv"
  },
  {
   "name": "linen",
   "hex": "#FAF0E6",
   "zh": "亚麻",
   "py": "yama"
  },
  {
   "name": "magenta",
   "hex": "#FF00FF",
   "zh": "品红",
   "py": "pinhong"
  },
  {
   "name": "maroon",
   "hex": "#800000",
   "zh": "栗色",
   "py": "lise"
  },
  {
   "name": "mediumaquamarine",
   "hex": "#66CDAA",
   "zh": "中碧绿",
   "py": "zhongbilv"
  },
  {
   "name": "mediumblue",
   "hex": "#0000CD",
   "zh": "中蓝",
   "py": "zhonglan"
  },
  {
   "name": "mediumorchid",
   "hex": "#BA55D3",
   "zh": "中兰花紫",
   "py": "zhonglanhuazi"
  },
  {
   "name": "mediumpurple",
   "hex": "#9370DB",
   "zh": "中紫",
   "py": "zhongzi"
  },
  {
   "name": "mediumseagreen",
   "hex": "#3CB371",
   "zh": "中海绿",
   "py": "zhonghailv"
  },
  {
   "name": "mediumslateblue",
   "hex": "#7B68EE",
   "zh": "中石板蓝",
   "py": "zhongshibanlan"
  },
  {
   "name": "mediumspringgreen",
   "hex": "#00FA9A",
   "zh": "中春绿",
   "py": "zhongchunlv"
  },
  {
   "name": "mediumturquoise",
   "hex": "#48D1CC",
   "zh": "中绿松石",
   "py": "zhonglvsongshi"
  },
  {
   "name": "mediumvioletred",
   "hex": "#C71585",
   "zh": "中紫罗兰红",
   "py": "zhongziluolanhong"
  },
  {
   "name": "midnightblue",
   "hex": "#191970",
   "zh": "午夜蓝",
   "py": "wuyelan"
  },
  {
   "name": "mintcream",
   "hex": "#F5FFFA",
   "zh": "薄荷奶油",
   "py": "bohenaiyou"
  },
  {
   "name": "mistyrose",
   "hex": "#FFE4E1",
   "zh": "雾玫瑰",
   "py": "wumeigui"
  },
  {
   "name": "moccasin",
   "hex": "#FFE4B5",
   "zh": "鹿皮色",
   "py": "lupise"
  },
  {
   "name": "navajowhite",
   "hex": "#FFDEAD",
   "zh": "纳瓦霍白",
   "py": "nawahuobai"
  },
  {
   "name": "navy",
   "hex": "#000080",
   "zh": "海军蓝",
   "py": "haijunlan"
  },
  {
   "name": "oldlace",
   "hex": "#FDF5E6",
   "zh": "旧蕾丝",
   "py": "jiuleisi"
  },
  {
   "name": "olive",
   "hex": "#808000",
   "zh": "橄榄色",
   "py": "ganlanse"
  },
  {
   "name": "olivedrab",
   "hex": "#6B8E23",
   "zh": "橄榄褐",
   "py": "ganlanhe"
  },
  {
   "name": "orange",
   "hex": "#FFA500",
   "zh": "橙色",
   "py": "chengse"
  },
  {
   "name": "orangered",
   "hex": "#FF4500",
   "zh": "橙红",
   "py": "chenghong"
  },
  {
   "name": "orchid",
   "hex": "#DA70D6",
   "zh": "兰花紫",
   "py": "lanhuazi"
  },
  {
   "name": "palegoldenrod",
   "hex": "#EEE8AA",
   "zh": "淡金菊黄",
   "py": "danjinjuhuang"
  },
  {
   "name": "palegreen",
   "hex": "#98FB98",
   "zh": "淡绿",
   "py": "danlv"
  },
  {
   "name": "paleturquoise",
   "hex": "#AFEEEE",
   "zh": "淡绿松石",
   "py": "danlvsongshi"
  },
  {
   "name": "palevioletred",
   "hex": "#DB7093",
   "zh": "浅紫罗兰红",
   "py": "qianziluolanhong"
  },
  {
   "name": "papayawhip",
   "hex": "#FFEFD5",
   "zh": "番木瓜",
   "py": "fanmugua"
  },
  {
   "name": "peachpuff",
   "hex": "#FFDAB9",
   "zh": "蜜桃色",
   "py": "mitaose"
  },
  {
   "name": "peru",
   "hex": "#CD853F",
   "zh": "秘鲁色",
   "py": "biluse"
  },
  {
   "name": "pink",
   "hex": "#FFC0CB",
   "zh": "粉色",
   "py": "fense"
  },
  {
   "name": "plum",
   "hex": "#DDA0DD",
   "zh": "李子色",
   "py": "lizise"
  },
  {
   "name": "powderblue",
   "hex": "#B0E0E6",
   "zh": "粉末蓝",
   "py": "fenmolan"
  },
  {
   "name": "purple",
   "hex": "#800080",
   "zh": "紫色",
   "py": "zise"
  },
  {
   "name": "rebeccapurple",
   "hex": "#663399",
   "zh": "丽贝卡紫",
   "py": "libeikazi"
  },
  {
   "name": "red",
   "hex": "#FF0000",
   "zh": "红色",
   "py": "hongse"
  },
  {
   "name": "rosybrown",
   "hex": "#BC8F8F",
   "zh": "玫瑰褐",
   "py": "meiguihe"
  },
  {
   "name": "royalblue",
   "hex": "#4169E1",
   "zh": "宝蓝",
   "py": "baolan"
  },
  {
   "name": "saddlebrown",
   "hex": "#8B4513",
   "zh": "马鞍棕",
   "py": "maanzong"
  },
  {
   "name": "salmon",
   "hex": "#FA8072",
   "zh": "鲑鱼红",
   "py": "guiyuhong"
  },
  {
   "name": "sandybrown",
   "hex": "#F4A460",
   "zh": "沙棕",
   "py": "shazong"
  },
  {
   "name": "seagreen",
   "hex": "#2E8B57",
   "zh": "海绿",
   "py": "hailv"
  },
  {
   "name": "seashell",
   "hex": "#FFF5EE",
   "zh": "海贝白",
   "py": "haibeibai"
  },
  {
   "name": "sienna",
   "hex": "#A0522D",
   "zh": "赭石",
   "py": "zheshi"
  },
  {
   "name": "silver",
   "hex": "#C0C0C0",
   "zh": "银灰",
   "py": "yinhui"
  },
  {
   "name": "skyblue",
   "hex": "#87CEEB",
   "zh": "天蓝",
   "py": "tianlan"
  },
  {
   "name": "slateblue",
   "hex": "#6A5ACD",
   "zh": "石板蓝",
   "py": "shibanlan"
  },
  {
   "name": "slategray",
   "hex": "#708090",
   "zh": "石板灰",
   "py": "shibanhui"
  },
  {
   "name": "slategrey",
   "hex": "#708090",
   "zh": "石板灰",
   "py": "shibanhui"
  },
  {
   "name": "snow",
   "hex": "#FFFAFA",
   "zh": "雪色",
   "py": "xuese"
  },
  {
   "name": "springgreen",
   "hex": "#00FF7F",
   "zh": "春绿",
   "py": "chunlv"
  },
  {
   "name": "steelblue",
   "hex": "#4682B4",
   "zh": "钢蓝",
   "py": "ganglan"
  },
  {
   "name": "tan",
   "hex": "#D2B48C",
   "zh": "棕褐色",
   "py": "zonghese"
  },
  {
   "name": "teal",
   "hex": "#008080",
   "zh": "鸭绿色",
   "py": "yalvse"
  },
  {
   "name": "thistle",
   "hex": "#D8BFD8",
   "zh": "蓟色",
   "py": "jise"
  },
  {
   "name": "tomato",
   "hex": "#FF6347",
   "zh": "番茄红",
   "py": "fanqiehong"
  },
  {
   "name": "turquoise",
   "hex": "#40E0D0",
   "zh": "绿松石",
   "py": "lvsongshi"
  },
  {
   "name": "violet",
   "hex": "#EE82EE",
   "zh": "紫罗兰",
   "py": "ziluolan"
  },
  {
   "name": "wheat",
   "hex": "#F5DEB3",
   "zh": "小麦色",
   "py": "xiaomaise"
  },
  {
   "name": "white",
   "hex": "#FFFFFF",
   "zh": "纯白",
   "py": "chunbai"
  },
  {
   "name": "whitesmoke",
   "hex": "#F5F5F5",
   "zh": "烟白",
   "py": "yanbai"
  },
  {
   "name": "yellow",
   "hex": "#FFFF00",
   "zh": "黄色",
   "py": "huangse"
  },
  {
   "name": "yellowgreen",
   "hex": "#9ACD32",
   "zh": "黄绿",
   "py": "huanglv"
  }
 ],
 "xkcd": {
  "red": [
   {
    "name": "blood",
    "hex": "#770001",
    "zh": "血红",
    "py": "xuehong"
   },
   {
    "name": "blood red",
    "hex": "#980002"
   },
   {
    "name": "bright red",
    "hex": "#FF000D"
   },
   {
    "name": "carmine",
    "hex": "#9D0216"
   },
   {
    "name": "carnation",
    "hex": "#FD798F"
   },
   {
    "name": "cherry",
    "hex": "#CF0234",
    "zh": "樱桃红",
    "py": "yingtaohong"
   },
   {
    "name": "cherry red",
    "hex": "#F7022A"
   },
   {
    "name": "claret",
    "hex": "#680018",
    "zh": "深酒红",
    "py": "shenjiuhong"
   },
   {
    "name": "crimson",
    "hex": "#8C000F",
    "zh": "绯红",
    "py": "feihong"
   },
   {
    "name": "dark maroon",
    "hex": "#3C0008"
   },
   {
    "name": "dark red",
    "hex": "#840000"
   },
   {
    "name": "dark salmon",
    "hex": "#C85A53"
   },
   {
    "name": "darkish red",
    "hex": "#A90308"
   },
   {
    "name": "deep red",
    "hex": "#9A0200"
   },
   {
    "name": "dried blood",
    "hex": "#4B0101"
   },
   {
    "name": "dull red",
    "hex": "#BB3F3F"
   },
   {
    "name": "dusty red",
    "hex": "#B9484E"
   },
   {
    "name": "faded red",
    "hex": "#D3494E"
   },
   {
    "name": "fire engine red",
    "hex": "#FE0002",
    "zh": "消防车红",
    "py": "xiaofangchehong"
   },
   {
    "name": "grapefruit",
    "hex": "#FD5956"
   },
   {
    "name": "light maroon",
    "hex": "#A24857"
   },
   {
    "name": "light red",
    "hex": "#FF474C"
   },
   {
    "name": "light salmon",
    "hex": "#FEA993"
   },
   {
    "name": "lightish red",
    "hex": "#FE2F4A"
   },
   {
    "name": "lipstick red",
    "hex": "#C0022F"
   },
   {
    "name": "mahogany",
    "hex": "#4A0100",
    "zh": "桃花心木色",
    "py": "taohuaxinmuse"
   },
   {
    "name": "melon",
    "hex": "#FF7855"
   },
   {
    "name": "neon red",
    "hex": "#FF073A"
   },
   {
    "name": "orange red",
    "hex": "#FD411E"
   },
   {
    "name": "orangered",
    "hex": "#FE420F"
   },
   {
    "name": "orangey red",
    "hex": "#FA4224"
   },
   {
    "name": "orangish red",
    "hex": "#F43605"
   },
   {
    "name": "pale red",
    "hex": "#D9544D"
   },
   {
    "name": "pastel red",
    "hex": "#DB5856"
   },
   {
    "name": "pinkish",
    "hex": "#D46A7E",
    "zh": "粉调",
    "py": "fendiao"
   },
   {
    "name": "pinkish red",
    "hex": "#F10C45"
   },
   {
    "name": "pinky red",
    "hex": "#FC2647"
   },
   {
    "name": "red",
    "hex": "#E50000",
    "zh": "红色",
    "py": "hongse"
   },
   {
    "name": "reddish",
    "hex": "#C44240"
   },
   {
    "name": "rosa",
    "hex": "#FE86A4"
   },
   {
    "name": "salmon",
    "hex": "#FF796C",
    "zh": "鲑鱼红",
    "py": "guiyuhong"
   },
   {
    "name": "scarlet",
    "hex": "#BE0119",
    "zh": "猩红",
    "py": "xinghong"
   },
   {
    "name": "strawberry",
    "hex": "#FB2943"
   },
   {
    "name": "tomato",
    "hex": "#EF4026"
   },
   {
    "name": "tomato red",
    "hex": "#EC2D01"
   },
   {
    "name": "vermillion",
    "hex": "#F4320C",
    "zh": "朱红",
    "py": "zhuhong"
   },
   {
    "name": "watermelon",
    "hex": "#FD4659"
   },
   {
    "name": "berry",
    "hex": "#990F4B"
   },
   {
    "name": "bordeaux",
    "hex": "#7B002C"
   },
   {
    "name": "burgundy",
    "hex": "#610023",
    "zh": "勃艮第红",
    "py": "bogendihong"
   },
   {
    "name": "cerise",
    "hex": "#DE0C62"
   },
   {
    "name": "cranberry",
    "hex": "#9E003A"
   },
   {
    "name": "light burgundy",
    "hex": "#A8415B"
   },
   {
    "name": "lipstick",
    "hex": "#D5174E"
   },
   {
    "name": "maroon",
    "hex": "#650021",
    "zh": "栗红",
    "py": "lihong"
   },
   {
    "name": "merlot",
    "hex": "#730039"
   },
   {
    "name": "pink red",
    "hex": "#F5054F",
    "zh": "粉红",
    "py": "fenhong"
   },
   {
    "name": "pinky",
    "hex": "#FC86AA"
   },
   {
    "name": "purple red",
    "hex": "#990147",
    "zh": "深紫红",
    "py": "shenzihong"
   },
   {
    "name": "purplish red",
    "hex": "#B0054B",
    "zh": "紫调红",
    "py": "zidiaohong"
   },
   {
    "name": "raspberry",
    "hex": "#B00149"
   },
   {
    "name": "red wine",
    "hex": "#8C0034",
    "zh": "红葡萄酒",
    "py": "hongputaojiu"
   },
   {
    "name": "rose red",
    "hex": "#BE013C",
    "zh": "玫瑰红",
    "py": "meiguihong"
   },
   {
    "name": "rouge",
    "hex": "#AB1239"
   },
   {
    "name": "ruby",
    "hex": "#CA0147",
    "zh": "红宝石",
    "py": "hongbaoshi"
   },
   {
    "name": "violet red",
    "hex": "#A50055",
    "zh": "紫罗兰红",
    "py": "ziluolanhong"
   },
   {
    "name": "wine",
    "hex": "#80013F",
    "zh": "酒红",
    "py": "jiuhong"
   },
   {
    "name": "wine red",
    "hex": "#7B0323",
    "zh": "深玫酒红",
    "py": "shenmeijiuhong"
   },
   {
    "name": "brick red",
    "hex": "#8F1402"
   },
   {
    "name": "brownish red",
    "hex": "#9E3623"
   },
   {
    "name": "burnt red",
    "hex": "#9F2305"
   },
   {
    "name": "indian red",
    "hex": "#850E04"
   },
   {
    "name": "rust red",
    "hex": "#AA2704"
   },
   {
    "name": "rusty red",
    "hex": "#AF2F0D"
   },
   {
    "name": "brown red",
    "hex": "#922B05"
   }
  ],
  "orange": [
   {
    "name": "coral",
    "hex": "#FC5A50",
    "zh": "珊瑚红",
    "py": "shanhuhong"
   },
   {
    "name": "dark coral",
    "hex": "#CF524E"
   },
   {
    "name": "pinkish brown",
    "hex": "#B17261"
   },
   {
    "name": "pinkish orange",
    "hex": "#FF724C"
   },
   {
    "name": "purple brown",
    "hex": "#673A3F"
   },
   {
    "name": "purplish brown",
    "hex": "#6B4247"
   },
   {
    "name": "red orange",
    "hex": "#FD3C06"
   },
   {
    "name": "reddish orange",
    "hex": "#F8481C"
   },
   {
    "name": "blood orange",
    "hex": "#FE4B03"
   },
   {
    "name": "brick",
    "hex": "#A03623"
   },
   {
    "name": "deep brown",
    "hex": "#410200"
   },
   {
    "name": "red brown",
    "hex": "#8B2E16"
   },
   {
    "name": "reddy brown",
    "hex": "#6E1005"
   },
   {
    "name": "adobe",
    "hex": "#BD6C48"
   },
   {
    "name": "apricot",
    "hex": "#FFB16D",
    "zh": "杏色",
    "py": "xingse"
   },
   {
    "name": "auburn",
    "hex": "#9A3001"
   },
   {
    "name": "brick orange",
    "hex": "#C14A09"
   },
   {
    "name": "bright orange",
    "hex": "#FF5B00"
   },
   {
    "name": "brown",
    "hex": "#653700",
    "zh": "棕色",
    "py": "zongse"
   },
   {
    "name": "brown orange",
    "hex": "#B96902"
   },
   {
    "name": "brownish",
    "hex": "#9C6D57"
   },
   {
    "name": "brownish orange",
    "hex": "#CB7723"
   },
   {
    "name": "browny orange",
    "hex": "#CA6B02"
   },
   {
    "name": "burnt orange",
    "hex": "#C04E01"
   },
   {
    "name": "burnt siena",
    "hex": "#B75203"
   },
   {
    "name": "burnt sienna",
    "hex": "#B04E0F"
   },
   {
    "name": "burnt umber",
    "hex": "#A0450E"
   },
   {
    "name": "butterscotch",
    "hex": "#FDB147",
    "zh": "奶油糖色",
    "py": "naiyoutangse"
   },
   {
    "name": "caramel",
    "hex": "#AF6F09",
    "zh": "焦糖色",
    "py": "jiaotangse"
   },
   {
    "name": "chestnut",
    "hex": "#742802",
    "zh": "栗棕",
    "py": "lizong"
   },
   {
    "name": "chocolate",
    "hex": "#3D1C02"
   },
   {
    "name": "chocolate brown",
    "hex": "#411900"
   },
   {
    "name": "cinnamon",
    "hex": "#AC4F06",
    "zh": "肉桂色",
    "py": "rouguise"
   },
   {
    "name": "clay",
    "hex": "#B66A50"
   },
   {
    "name": "clay brown",
    "hex": "#B2713D"
   },
   {
    "name": "cocoa",
    "hex": "#875F42"
   },
   {
    "name": "coffee",
    "hex": "#A6814C",
    "zh": "咖啡色",
    "py": "kafeise"
   },
   {
    "name": "copper",
    "hex": "#B66325",
    "zh": "铜色",
    "py": "tongse"
   },
   {
    "name": "dark brown",
    "hex": "#341C02"
   },
   {
    "name": "dark orange",
    "hex": "#C65102"
   },
   {
    "name": "dark peach",
    "hex": "#DE7E5D"
   },
   {
    "name": "dark taupe",
    "hex": "#7F684E"
   },
   {
    "name": "deep orange",
    "hex": "#DC4D01"
   },
   {
    "name": "dirt",
    "hex": "#8A6E45"
   },
   {
    "name": "dirt brown",
    "hex": "#836539"
   },
   {
    "name": "dirty orange",
    "hex": "#C87606",
    "zh": "脏橙",
    "py": "zangcheng"
   },
   {
    "name": "dull brown",
    "hex": "#876E4B"
   },
   {
    "name": "dull orange",
    "hex": "#D8863B"
   },
   {
    "name": "dusty orange",
    "hex": "#F0833A"
   },
   {
    "name": "earth",
    "hex": "#A2653E"
   },
   {
    "name": "faded orange",
    "hex": "#F0944D"
   },
   {
    "name": "golden brown",
    "hex": "#B27A01"
   },
   {
    "name": "greyish brown",
    "hex": "#7A6A4F"
   },
   {
    "name": "leather",
    "hex": "#AC7434"
   },
   {
    "name": "light brown",
    "hex": "#AD8150"
   },
   {
    "name": "light orange",
    "hex": "#FDAA48"
   },
   {
    "name": "light peach",
    "hex": "#FFD8B1"
   },
   {
    "name": "mango",
    "hex": "#FFA62B"
   },
   {
    "name": "medium brown",
    "hex": "#7F5112"
   },
   {
    "name": "milk chocolate",
    "hex": "#7F4E1E"
   },
   {
    "name": "mocha",
    "hex": "#9D7651",
    "zh": "摩卡色",
    "py": "mokase"
   },
   {
    "name": "mud brown",
    "hex": "#60460F"
   },
   {
    "name": "mushroom",
    "hex": "#BA9E88"
   },
   {
    "name": "orange",
    "hex": "#F97306",
    "zh": "橙色",
    "py": "chengse"
   },
   {
    "name": "orange brown",
    "hex": "#BE6400"
   },
   {
    "name": "orangeish",
    "hex": "#FD8D49"
   },
   {
    "name": "orangey brown",
    "hex": "#B16002"
   },
   {
    "name": "orangish",
    "hex": "#FC824A"
   },
   {
    "name": "orangish brown",
    "hex": "#B25F03"
   },
   {
    "name": "pale brown",
    "hex": "#B1916E"
   },
   {
    "name": "pale orange",
    "hex": "#FFA756"
   },
   {
    "name": "pastel orange",
    "hex": "#FF964F"
   },
   {
    "name": "peach",
    "hex": "#FFB07C",
    "zh": "蜜桃",
    "py": "mitao"
   },
   {
    "name": "pinkish tan",
    "hex": "#D99B82"
   },
   {
    "name": "poo brown",
    "hex": "#885F01",
    "zh": "浓屎棕",
    "py": "nongshizong"
   },
   {
    "name": "poop",
    "hex": "#7F5E00",
    "zh": "粪褐",
    "py": "fenhe"
   },
   {
    "name": "poop brown",
    "hex": "#7A5901",
    "zh": "粪棕",
    "py": "fenzong"
   },
   {
    "name": "puce",
    "hex": "#A57E52",
    "zh": "暗粉褐",
    "py": "anfenhe"
   },
   {
    "name": "pumpkin",
    "hex": "#E17701"
   },
   {
    "name": "pumpkin orange",
    "hex": "#FB7D07"
   },
   {
    "name": "raw sienna",
    "hex": "#9A6200"
   },
   {
    "name": "raw umber",
    "hex": "#A75E09"
   },
   {
    "name": "reddish brown",
    "hex": "#7F2B0A"
   },
   {
    "name": "russet",
    "hex": "#A13905",
    "zh": "赤褐",
    "py": "chihe"
   },
   {
    "name": "rust",
    "hex": "#A83C09",
    "zh": "铁锈",
    "py": "tiexiu"
   },
   {
    "name": "rust brown",
    "hex": "#8B3103"
   },
   {
    "name": "rust orange",
    "hex": "#C45508"
   },
   {
    "name": "rusty orange",
    "hex": "#CD5909"
   },
   {
    "name": "sepia",
    "hex": "#985E2B"
   },
   {
    "name": "shit",
    "hex": "#7F5F00",
    "zh": "屎褐",
    "py": "shihe"
   },
   {
    "name": "shit brown",
    "hex": "#7B5804",
    "zh": "屎棕",
    "py": "shizong"
   },
   {
    "name": "sienna",
    "hex": "#A9561E",
    "zh": "熟褐",
    "py": "shuhe"
   },
   {
    "name": "tan brown",
    "hex": "#AB7E4C"
   },
   {
    "name": "tangerine",
    "hex": "#FF9408"
   },
   {
    "name": "taupe",
    "hex": "#B9A281"
   },
   {
    "name": "terra cotta",
    "hex": "#C9643B"
   },
   {
    "name": "terracota",
    "hex": "#CB6843"
   },
   {
    "name": "terracotta",
    "hex": "#CA6641",
    "zh": "陶土色",
    "py": "taotuse"
   },
   {
    "name": "umber",
    "hex": "#B26400",
    "zh": "赭褐",
    "py": "zhehe"
   },
   {
    "name": "warm brown",
    "hex": "#964E02"
   },
   {
    "name": "yellowish orange",
    "hex": "#FFAB0F"
   },
   {
    "name": "green brown",
    "hex": "#544E03",
    "zh": "绿棕",
    "py": "lvzong"
   },
   {
    "name": "greenish brown",
    "hex": "#696112",
    "zh": "绿调棕",
    "py": "lvdiaozong"
   },
   {
    "name": "greeny brown",
    "hex": "#696006",
    "zh": "橄榄调棕",
    "py": "ganlandiaozong"
   },
   {
    "name": "mud",
    "hex": "#735C12"
   },
   {
    "name": "muddy brown",
    "hex": "#886806",
    "zh": "泥棕",
    "py": "nizong"
   },
   {
    "name": "olive brown",
    "hex": "#645403",
    "zh": "橄榄棕",
    "py": "ganlanzong"
   },
   {
    "name": "ugly brown",
    "hex": "#7D7103",
    "zh": "丑棕",
    "py": "chouzong"
   },
   {
    "name": "very dark brown",
    "hex": "#1D0200"
   },
   {
    "name": "dark beige",
    "hex": "#AC9362"
   },
   {
    "name": "dark tan",
    "hex": "#AF884A"
   },
   {
    "name": "grey brown",
    "hex": "#7F7053"
   },
   {
    "name": "mustard brown",
    "hex": "#AC7E04"
   },
   {
    "name": "pale peach",
    "hex": "#FFE5AD"
   },
   {
    "name": "sand brown",
    "hex": "#CBA560"
   },
   {
    "name": "sandy brown",
    "hex": "#C4A661"
   },
   {
    "name": "tan",
    "hex": "#D1B26F",
    "zh": "棕褐色",
    "py": "zonghese"
   },
   {
    "name": "very light brown",
    "hex": "#D3B683"
   },
   {
    "name": "yellow orange",
    "hex": "#FCB001"
   },
   {
    "name": "baby shit brown",
    "hex": "#AD900D",
    "zh": "婴儿屎棕",
    "py": "yingershizong"
   },
   {
    "name": "beige",
    "hex": "#E6DAA6",
    "zh": "米色",
    "py": "mise"
   },
   {
    "name": "greenish beige",
    "hex": "#C9D179",
    "zh": "绿调米色",
    "py": "lvdiaomise"
   },
   {
    "name": "light beige",
    "hex": "#FFFEB6"
   },
   {
    "name": "light tan",
    "hex": "#FBEEAC"
   },
   {
    "name": "puke brown",
    "hex": "#947706",
    "zh": "呕吐棕",
    "py": "outuzong"
   },
   {
    "name": "yellow brown",
    "hex": "#B79400",
    "zh": "黄棕",
    "py": "huangzong"
   },
   {
    "name": "yellow tan",
    "hex": "#FFE36E"
   },
   {
    "name": "yellowish brown",
    "hex": "#9B7A01",
    "zh": "黄调棕",
    "py": "huangdiaozong"
   },
   {
    "name": "yellowish tan",
    "hex": "#FCFC81"
   },
   {
    "name": "yellowy brown",
    "hex": "#AE8B0C",
    "zh": "浅黄调棕",
    "py": "qianhuangdiaozong"
   },
   {
    "name": "greenish tan",
    "hex": "#BCCB7A"
   }
  ],
  "yellow": [
   {
    "name": "orange yellow",
    "hex": "#FFAD01"
   },
   {
    "name": "amber",
    "hex": "#FEB308"
   },
   {
    "name": "bronze",
    "hex": "#A87900",
    "zh": "青铜色",
    "py": "qingtongse"
   },
   {
    "name": "camel",
    "hex": "#C69F59",
    "zh": "驼色",
    "py": "tuose"
   },
   {
    "name": "dark sand",
    "hex": "#A88F59"
   },
   {
    "name": "desert",
    "hex": "#CCAD60"
   },
   {
    "name": "dust",
    "hex": "#B2996E"
   },
   {
    "name": "fawn",
    "hex": "#CFAF7B",
    "zh": "浅黄褐",
    "py": "qianhuanghe"
   },
   {
    "name": "golden rod",
    "hex": "#F9BC08"
   },
   {
    "name": "macaroni and cheese",
    "hex": "#EFB435"
   },
   {
    "name": "ochre",
    "hex": "#BF9005",
    "zh": "赭黄",
    "py": "zhehuang"
   },
   {
    "name": "orangey yellow",
    "hex": "#FDB915"
   },
   {
    "name": "putty",
    "hex": "#BEAE8A",
    "zh": "油灰",
    "py": "youhui"
   },
   {
    "name": "saffron",
    "hex": "#FEB209"
   },
   {
    "name": "sandstone",
    "hex": "#C9AE74",
    "zh": "砂岩色",
    "py": "shayanse"
   },
   {
    "name": "squash",
    "hex": "#F2AB15"
   },
   {
    "name": "toupe",
    "hex": "#C7AC7D"
   },
   {
    "name": "baby poo",
    "hex": "#AB9004",
    "zh": "婴儿屎黄",
    "py": "yingershihuang"
   },
   {
    "name": "baby poop",
    "hex": "#937C00",
    "zh": "婴儿粪黄",
    "py": "yingerfenhuang"
   },
   {
    "name": "banana",
    "hex": "#FFFF7E",
    "zh": "香蕉黄",
    "py": "xiangjiaohuang"
   },
   {
    "name": "banana yellow",
    "hex": "#FAFE4B"
   },
   {
    "name": "bile",
    "hex": "#B5C306",
    "zh": "胆汁黄绿",
    "py": "danzhihuanglv"
   },
   {
    "name": "bland",
    "hex": "#AFA88B"
   },
   {
    "name": "bright yellow",
    "hex": "#FFFD01"
   },
   {
    "name": "brown yellow",
    "hex": "#B29705",
    "zh": "棕黄",
    "py": "zonghuang"
   },
   {
    "name": "brownish yellow",
    "hex": "#C9B003",
    "zh": "棕调黄",
    "py": "zongdiaohuang"
   },
   {
    "name": "buff",
    "hex": "#FEF69E",
    "zh": "浅黄",
    "py": "qianhuang"
   },
   {
    "name": "burnt yellow",
    "hex": "#D5AB09"
   },
   {
    "name": "butter",
    "hex": "#FFFF81"
   },
   {
    "name": "butter yellow",
    "hex": "#FFFD74"
   },
   {
    "name": "canary",
    "hex": "#FDFF63"
   },
   {
    "name": "canary yellow",
    "hex": "#FFFE40"
   },
   {
    "name": "cream",
    "hex": "#FFFFC2",
    "zh": "奶油色",
    "py": "naiyouse"
   },
   {
    "name": "creme",
    "hex": "#FFFFB6"
   },
   {
    "name": "custard",
    "hex": "#FFFD78"
   },
   {
    "name": "dandelion",
    "hex": "#FEDF08"
   },
   {
    "name": "dark cream",
    "hex": "#FFF39A"
   },
   {
    "name": "dark gold",
    "hex": "#B59410"
   },
   {
    "name": "dark khaki",
    "hex": "#9B8F55"
   },
   {
    "name": "dark mustard",
    "hex": "#A88905"
   },
   {
    "name": "dark yellow",
    "hex": "#D5B60A"
   },
   {
    "name": "diarrhea",
    "hex": "#9F8303",
    "zh": "腹泻黄",
    "py": "fuxiehuang"
   },
   {
    "name": "dirty yellow",
    "hex": "#CDC50A",
    "zh": "脏黄",
    "py": "zanghuang"
   },
   {
    "name": "drab",
    "hex": "#828344"
   },
   {
    "name": "dull yellow",
    "hex": "#EEDC5B"
   },
   {
    "name": "ecru",
    "hex": "#FEFFCA",
    "zh": "本白",
    "py": "benbai"
   },
   {
    "name": "egg shell",
    "hex": "#FFFCC4"
   },
   {
    "name": "eggshell",
    "hex": "#FFFFD4",
    "zh": "蛋壳色",
    "py": "dankese"
   },
   {
    "name": "faded yellow",
    "hex": "#FEFF7F"
   },
   {
    "name": "gold",
    "hex": "#DBB40C",
    "zh": "金色",
    "py": "jinse"
   },
   {
    "name": "golden",
    "hex": "#F5BF03"
   },
   {
    "name": "golden yellow",
    "hex": "#FEC615"
   },
   {
    "name": "goldenrod",
    "hex": "#FAC205"
   },
   {
    "name": "hazel",
    "hex": "#8E7618"
   },
   {
    "name": "ivory",
    "hex": "#FFFFCB",
    "zh": "象牙白",
    "py": "xiangyabai"
   },
   {
    "name": "khaki",
    "hex": "#AAA662",
    "zh": "卡其",
    "py": "kaqi"
   },
   {
    "name": "lemon",
    "hex": "#FDFF52",
    "zh": "柠檬黄",
    "py": "ningmenghuang"
   },
   {
    "name": "lemon yellow",
    "hex": "#FDFF38"
   },
   {
    "name": "light gold",
    "hex": "#FDDC5C"
   },
   {
    "name": "light khaki",
    "hex": "#E6F2A2"
   },
   {
    "name": "light mustard",
    "hex": "#F7D560"
   },
   {
    "name": "light yellow",
    "hex": "#FFFE7A"
   },
   {
    "name": "maize",
    "hex": "#F4D054"
   },
   {
    "name": "manilla",
    "hex": "#FFFA86"
   },
   {
    "name": "marigold",
    "hex": "#FCC006",
    "zh": "金盏黄",
    "py": "jinzhanhuang"
   },
   {
    "name": "muddy yellow",
    "hex": "#BFAC05"
   },
   {
    "name": "mustard",
    "hex": "#CEB301",
    "zh": "芥末黄",
    "py": "jiemohuang"
   },
   {
    "name": "mustard yellow",
    "hex": "#D2BD0A"
   },
   {
    "name": "ocher",
    "hex": "#BF9B0C"
   },
   {
    "name": "ocre",
    "hex": "#C69C04"
   },
   {
    "name": "off yellow",
    "hex": "#F1F33F"
   },
   {
    "name": "olive",
    "hex": "#6E750E",
    "zh": "橄榄绿",
    "py": "ganlanlv"
   },
   {
    "name": "olive drab",
    "hex": "#6F7632",
    "zh": "橄榄褐",
    "py": "ganlanhe"
   },
   {
    "name": "olive yellow",
    "hex": "#C2B709",
    "zh": "橄榄黄",
    "py": "ganlanhuang"
   },
   {
    "name": "pale",
    "hex": "#FFF9D0"
   },
   {
    "name": "pale gold",
    "hex": "#FDDE6C"
   },
   {
    "name": "pale yellow",
    "hex": "#FFFF84"
   },
   {
    "name": "parchment",
    "hex": "#FEFCAF"
   },
   {
    "name": "pastel yellow",
    "hex": "#FFFE71"
   },
   {
    "name": "pea soup",
    "hex": "#929901"
   },
   {
    "name": "piss yellow",
    "hex": "#DDD618"
   },
   {
    "name": "poo",
    "hex": "#8F7303",
    "zh": "屎黄",
    "py": "shihuang"
   },
   {
    "name": "puke",
    "hex": "#A5A502",
    "zh": "呕黄",
    "py": "ouhuang"
   },
   {
    "name": "puke yellow",
    "hex": "#C2BE0E",
    "zh": "亮呕黄",
    "py": "liangouhuang"
   },
   {
    "name": "sand",
    "hex": "#E2CA76",
    "zh": "沙色",
    "py": "shase"
   },
   {
    "name": "sand yellow",
    "hex": "#FCE166"
   },
   {
    "name": "sandy",
    "hex": "#F1DA7A"
   },
   {
    "name": "sandy yellow",
    "hex": "#FDEE73"
   },
   {
    "name": "snot",
    "hex": "#ACBB0D",
    "zh": "鼻涕黄绿",
    "py": "bitihuanglv"
   },
   {
    "name": "stone",
    "hex": "#ADA587"
   },
   {
    "name": "straw",
    "hex": "#FCF679"
   },
   {
    "name": "sun yellow",
    "hex": "#FFDF22"
   },
   {
    "name": "sunflower",
    "hex": "#FFC512",
    "zh": "向日葵黄",
    "py": "xiangrikuihuang"
   },
   {
    "name": "sunflower yellow",
    "hex": "#FFDA03"
   },
   {
    "name": "sunny yellow",
    "hex": "#FFF917"
   },
   {
    "name": "sunshine yellow",
    "hex": "#FFFD37"
   },
   {
    "name": "ugly yellow",
    "hex": "#D0C101",
    "zh": "丑黄",
    "py": "chouhuang"
   },
   {
    "name": "vomit",
    "hex": "#A2A415",
    "zh": "呕吐黄",
    "py": "outuhuang"
   },
   {
    "name": "vomit yellow",
    "hex": "#C7C10C",
    "zh": "亮呕吐黄",
    "py": "liangoutuhuang"
   },
   {
    "name": "wheat",
    "hex": "#FBDD7E"
   },
   {
    "name": "yellow",
    "hex": "#FFFF14",
    "zh": "黄色",
    "py": "huangse"
   },
   {
    "name": "yellow ochre",
    "hex": "#CB9D06"
   },
   {
    "name": "yellowish",
    "hex": "#FAEE66"
   },
   {
    "name": "green/yellow",
    "hex": "#B5CE08",
    "zh": "浓黄绿",
    "py": "nonghuanglv"
   },
   {
    "name": "sickly yellow",
    "hex": "#D0E429",
    "zh": "病恹恹黄",
    "py": "bingyanyanhuang"
   },
   {
    "name": "green yellow",
    "hex": "#C9FF27",
    "zh": "亮黄绿",
    "py": "lianghuanglv"
   },
   {
    "name": "greenish yellow",
    "hex": "#CDFD02",
    "zh": "嫩黄绿",
    "py": "nenhuanglv"
   },
   {
    "name": "greeny yellow",
    "hex": "#C6F808",
    "zh": "鲜黄绿",
    "py": "xianhuanglv"
   },
   {
    "name": "lime yellow",
    "hex": "#D0FE1D",
    "zh": "青柠黄",
    "py": "qingninghuang"
   },
   {
    "name": "neon yellow",
    "hex": "#CFFF04",
    "zh": "霓虹黄",
    "py": "nihonghuang"
   }
  ],
  "green": [
   {
    "name": "brown green",
    "hex": "#706C11",
    "zh": "棕绿",
    "py": "zonglv"
   },
   {
    "name": "browny green",
    "hex": "#6F6C0A",
    "zh": "棕调绿",
    "py": "zongdiaolv"
   },
   {
    "name": "baby poop green",
    "hex": "#8F9805",
    "zh": "浓婴儿屎绿",
    "py": "nongyingershilv"
   },
   {
    "name": "baby puke green",
    "hex": "#B6C406",
    "zh": "婴儿呕吐绿",
    "py": "yingeroutulv"
   },
   {
    "name": "brownish green",
    "hex": "#6A6E09",
    "zh": "橄榄调绿",
    "py": "ganlandiaolv"
   },
   {
    "name": "mud green",
    "hex": "#606602",
    "zh": "泥绿",
    "py": "nilv"
   },
   {
    "name": "mustard green",
    "hex": "#A8B504",
    "zh": "芥末绿",
    "py": "jiemolv"
   },
   {
    "name": "shit green",
    "hex": "#758000",
    "zh": "屎橄榄绿",
    "py": "shiganlanlv"
   },
   {
    "name": "baby shit green",
    "hex": "#889717",
    "zh": "婴儿屎绿",
    "py": "yingershilv"
   },
   {
    "name": "barf green",
    "hex": "#94AC02",
    "zh": "反胃橄榄绿",
    "py": "fanweiganlanlv"
   },
   {
    "name": "dark olive",
    "hex": "#373E02",
    "zh": "深橄榄绿",
    "py": "shenganlanlv"
   },
   {
    "name": "murky green",
    "hex": "#6C7A0E",
    "zh": "暗绿",
    "py": "anlv"
   },
   {
    "name": "olive green",
    "hex": "#677A04",
    "zh": "黄橄榄绿",
    "py": "huangganlanlv"
   },
   {
    "name": "pea soup green",
    "hex": "#94A617",
    "zh": "豌豆汤绿",
    "py": "wandoutanglv"
   },
   {
    "name": "poop green",
    "hex": "#6F7C00",
    "zh": "粪橄榄绿",
    "py": "fenganlanlv"
   },
   {
    "name": "puke green",
    "hex": "#9AAE07",
    "zh": "呕吐绿",
    "py": "outulv"
   },
   {
    "name": "swamp green",
    "hex": "#748500",
    "zh": "沼泽绿",
    "py": "zhaozelv"
   },
   {
    "name": "vomit green",
    "hex": "#89A203",
    "zh": "呕吐橄榄绿",
    "py": "outuganlanlv"
   },
   {
    "name": "acid green",
    "hex": "#8FFE09",
    "zh": "荧光绿",
    "py": "yingguanglv"
   },
   {
    "name": "algae",
    "hex": "#54AC68"
   },
   {
    "name": "algae green",
    "hex": "#21C36F"
   },
   {
    "name": "apple",
    "hex": "#6ECB3C"
   },
   {
    "name": "apple green",
    "hex": "#76CD26",
    "zh": "苹果绿",
    "py": "pingguolv"
   },
   {
    "name": "aqua green",
    "hex": "#12E193"
   },
   {
    "name": "army green",
    "hex": "#4B5D16",
    "zh": "陆军绿",
    "py": "lujunlv"
   },
   {
    "name": "asparagus",
    "hex": "#77AB56"
   },
   {
    "name": "avocado",
    "hex": "#90B134",
    "zh": "牛油果绿",
    "py": "niuyouguolv"
   },
   {
    "name": "avocado green",
    "hex": "#87A922"
   },
   {
    "name": "baby green",
    "hex": "#8CFF9E"
   },
   {
    "name": "bluey green",
    "hex": "#2BB179"
   },
   {
    "name": "booger",
    "hex": "#9BB53C",
    "zh": "鼻屎黄绿",
    "py": "bishihuanglv"
   },
   {
    "name": "booger green",
    "hex": "#96B403",
    "zh": "鼻屎绿",
    "py": "bishilv"
   },
   {
    "name": "boring green",
    "hex": "#63B365",
    "zh": "无聊绿",
    "py": "wuliaolv"
   },
   {
    "name": "bottle green",
    "hex": "#044A05"
   },
   {
    "name": "bright green",
    "hex": "#01FF07"
   },
   {
    "name": "bright light green",
    "hex": "#2DFE54"
   },
   {
    "name": "bright lime",
    "hex": "#87FD05"
   },
   {
    "name": "bright lime green",
    "hex": "#65FE08"
   },
   {
    "name": "bright olive",
    "hex": "#9CBB04"
   },
   {
    "name": "bright sea green",
    "hex": "#05FFA6"
   },
   {
    "name": "bright yellow green",
    "hex": "#9DFF00"
   },
   {
    "name": "british racing green",
    "hex": "#05480D"
   },
   {
    "name": "camo",
    "hex": "#7F8F4E"
   },
   {
    "name": "camo green",
    "hex": "#526525"
   },
   {
    "name": "camouflage green",
    "hex": "#4B6113"
   },
   {
    "name": "celadon",
    "hex": "#BEFDB7"
   },
   {
    "name": "celery",
    "hex": "#C1FD95"
   },
   {
    "name": "chartreuse",
    "hex": "#C1F80A"
   },
   {
    "name": "cool green",
    "hex": "#33B864"
   },
   {
    "name": "dark forest green",
    "hex": "#002D04"
   },
   {
    "name": "dark grass green",
    "hex": "#388004"
   },
   {
    "name": "dark green",
    "hex": "#033500"
   },
   {
    "name": "dark lime",
    "hex": "#84B701"
   },
   {
    "name": "dark lime green",
    "hex": "#7EBD01"
   },
   {
    "name": "dark mint",
    "hex": "#48C072"
   },
   {
    "name": "dark mint green",
    "hex": "#20C073"
   },
   {
    "name": "dark olive green",
    "hex": "#3C4D03"
   },
   {
    "name": "dark pastel green",
    "hex": "#56AE57"
   },
   {
    "name": "dark sage",
    "hex": "#598556"
   },
   {
    "name": "dark sea green",
    "hex": "#11875D"
   },
   {
    "name": "dark seafoam",
    "hex": "#1FB57A"
   },
   {
    "name": "dark seafoam green",
    "hex": "#3EAF76"
   },
   {
    "name": "dark yellow green",
    "hex": "#728F02",
    "zh": "深黄绿",
    "py": "shenhuanglv"
   },
   {
    "name": "darkgreen",
    "hex": "#054907"
   },
   {
    "name": "darkish green",
    "hex": "#287C37"
   },
   {
    "name": "deep green",
    "hex": "#02590F"
   },
   {
    "name": "dirty green",
    "hex": "#667E2C",
    "zh": "脏绿",
    "py": "zanglv"
   },
   {
    "name": "drab green",
    "hex": "#749551"
   },
   {
    "name": "dull green",
    "hex": "#74A662"
   },
   {
    "name": "dusty green",
    "hex": "#76A973"
   },
   {
    "name": "easter green",
    "hex": "#8CFD7E"
   },
   {
    "name": "electric green",
    "hex": "#21FC0D"
   },
   {
    "name": "electric lime",
    "hex": "#A8FF04",
    "zh": "电光青柠",
    "py": "dianguangqingning"
   },
   {
    "name": "emerald",
    "hex": "#01A049",
    "zh": "祖母绿",
    "py": "zumulv"
   },
   {
    "name": "emerald green",
    "hex": "#028F1E",
    "zh": "翠绿",
    "py": "cuilv"
   },
   {
    "name": "evergreen",
    "hex": "#05472A"
   },
   {
    "name": "faded green",
    "hex": "#7BB274"
   },
   {
    "name": "fern",
    "hex": "#63A950",
    "zh": "蕨绿",
    "py": "juelv"
   },
   {
    "name": "fern green",
    "hex": "#548D44"
   },
   {
    "name": "flat green",
    "hex": "#699D4C"
   },
   {
    "name": "fluorescent green",
    "hex": "#08FF08"
   },
   {
    "name": "fluro green",
    "hex": "#0AFF02"
   },
   {
    "name": "foam green",
    "hex": "#90FDA9"
   },
   {
    "name": "forest",
    "hex": "#0B5509"
   },
   {
    "name": "forest green",
    "hex": "#06470C",
    "zh": "森林绿",
    "py": "senlinlv"
   },
   {
    "name": "forrest green",
    "hex": "#154406"
   },
   {
    "name": "fresh green",
    "hex": "#69D84F"
   },
   {
    "name": "frog green",
    "hex": "#58BC08"
   },
   {
    "name": "grass",
    "hex": "#5CAC2D"
   },
   {
    "name": "grass green",
    "hex": "#3F9B0B",
    "zh": "草地绿",
    "py": "caodilv"
   },
   {
    "name": "grassy green",
    "hex": "#419C03"
   },
   {
    "name": "green",
    "hex": "#15B01A",
    "zh": "绿色",
    "py": "lvse"
   },
   {
    "name": "green apple",
    "hex": "#5EDC1F"
   },
   {
    "name": "greenblue",
    "hex": "#23C48B"
   },
   {
    "name": "greenish",
    "hex": "#40A368"
   },
   {
    "name": "grey green",
    "hex": "#789B73"
   },
   {
    "name": "grey/green",
    "hex": "#86A17D",
    "zh": "灰绿",
    "py": "huilv"
   },
   {
    "name": "greyish green",
    "hex": "#82A67D"
   },
   {
    "name": "gross green",
    "hex": "#A0BF16",
    "zh": "恶心绿",
    "py": "exinlv"
   },
   {
    "name": "highlighter green",
    "hex": "#1BFC06"
   },
   {
    "name": "hospital green",
    "hex": "#9BE5AA"
   },
   {
    "name": "hot green",
    "hex": "#25FF29"
   },
   {
    "name": "hunter green",
    "hex": "#0B4008",
    "zh": "猎人绿",
    "py": "lierenlv"
   },
   {
    "name": "icky green",
    "hex": "#8FAE22",
    "zh": "倒胃口绿",
    "py": "daoweikoulv"
   },
   {
    "name": "irish green",
    "hex": "#019529"
   },
   {
    "name": "jade",
    "hex": "#1FA774",
    "zh": "翡翠",
    "py": "feicui"
   },
   {
    "name": "jade green",
    "hex": "#2BAF6A",
    "zh": "翡翠绿",
    "py": "feicuilv"
   },
   {
    "name": "jungle green",
    "hex": "#048243"
   },
   {
    "name": "kelley green",
    "hex": "#009337"
   },
   {
    "name": "kelly green",
    "hex": "#02AB2E",
    "zh": "凯利绿",
    "py": "kaililv"
   },
   {
    "name": "kermit green",
    "hex": "#5CB200",
    "zh": "科米特绿",
    "py": "kemitelv"
   },
   {
    "name": "key lime",
    "hex": "#AEFF6E"
   },
   {
    "name": "khaki green",
    "hex": "#728639"
   },
   {
    "name": "kiwi",
    "hex": "#9CEF43"
   },
   {
    "name": "kiwi green",
    "hex": "#8EE53F"
   },
   {
    "name": "lawn green",
    "hex": "#4DA409"
   },
   {
    "name": "leaf",
    "hex": "#71AA34"
   },
   {
    "name": "leaf green",
    "hex": "#5CA904"
   },
   {
    "name": "leafy green",
    "hex": "#51B73B"
   },
   {
    "name": "lemon green",
    "hex": "#ADF802"
   },
   {
    "name": "lemon lime",
    "hex": "#BFFE28"
   },
   {
    "name": "lichen",
    "hex": "#8FB67B"
   },
   {
    "name": "light aquamarine",
    "hex": "#7BFDC7"
   },
   {
    "name": "light blue green",
    "hex": "#7EFBB3"
   },
   {
    "name": "light bluish green",
    "hex": "#76FDA8"
   },
   {
    "name": "light bright green",
    "hex": "#53FE5C"
   },
   {
    "name": "light forest green",
    "hex": "#4F9153"
   },
   {
    "name": "light grass green",
    "hex": "#9AF764"
   },
   {
    "name": "light green",
    "hex": "#96F97B"
   },
   {
    "name": "light grey green",
    "hex": "#B7E1A1"
   },
   {
    "name": "light light green",
    "hex": "#C8FFB0"
   },
   {
    "name": "light lime",
    "hex": "#AEFD6C"
   },
   {
    "name": "light lime green",
    "hex": "#B9FF66"
   },
   {
    "name": "light mint",
    "hex": "#B6FFBB"
   },
   {
    "name": "light mint green",
    "hex": "#A6FBB2"
   },
   {
    "name": "light moss green",
    "hex": "#A6C875"
   },
   {
    "name": "light neon green",
    "hex": "#4EFD54"
   },
   {
    "name": "light olive",
    "hex": "#ACBF69"
   },
   {
    "name": "light olive green",
    "hex": "#A4BE5C"
   },
   {
    "name": "light pastel green",
    "hex": "#B2FBA5"
   },
   {
    "name": "light pea green",
    "hex": "#C4FE82"
   },
   {
    "name": "light sage",
    "hex": "#BCECAC"
   },
   {
    "name": "light sea green",
    "hex": "#98F6B0"
   },
   {
    "name": "light seafoam",
    "hex": "#A0FEBF"
   },
   {
    "name": "light seafoam green",
    "hex": "#A7FFB5"
   },
   {
    "name": "light yellow green",
    "hex": "#CCFD7F"
   },
   {
    "name": "light yellowish green",
    "hex": "#C2FF89"
   },
   {
    "name": "lighter green",
    "hex": "#75FD63"
   },
   {
    "name": "lightgreen",
    "hex": "#76FF7B"
   },
   {
    "name": "lightish green",
    "hex": "#61E160"
   },
   {
    "name": "lime",
    "hex": "#AAFF32",
    "zh": "亮绿",
    "py": "lianglv"
   },
   {
    "name": "lime green",
    "hex": "#89FE05"
   },
   {
    "name": "medium green",
    "hex": "#39AD48"
   },
   {
    "name": "mid green",
    "hex": "#50A747"
   },
   {
    "name": "military green",
    "hex": "#667C3E",
    "zh": "军绿色",
    "py": "junlvse"
   },
   {
    "name": "mint",
    "hex": "#9FFEB0",
    "zh": "薄荷色",
    "py": "bohese"
   },
   {
    "name": "mint green",
    "hex": "#8FFF9F",
    "zh": "薄荷绿",
    "py": "bohelv"
   },
   {
    "name": "minty green",
    "hex": "#0BF77D"
   },
   {
    "name": "moss",
    "hex": "#769958",
    "zh": "苔藓绿",
    "py": "taixianlv"
   },
   {
    "name": "moss green",
    "hex": "#658B38",
    "zh": "苔绿",
    "py": "tailv"
   },
   {
    "name": "mossy green",
    "hex": "#638B27"
   },
   {
    "name": "muddy green",
    "hex": "#657432"
   },
   {
    "name": "muted green",
    "hex": "#5FA052"
   },
   {
    "name": "nasty green",
    "hex": "#70B23F"
   },
   {
    "name": "navy green",
    "hex": "#35530A"
   },
   {
    "name": "neon green",
    "hex": "#0CFF0C"
   },
   {
    "name": "ocean green",
    "hex": "#3D9973"
   },
   {
    "name": "off green",
    "hex": "#6BA353"
   },
   {
    "name": "pale green",
    "hex": "#C7FDB5"
   },
   {
    "name": "pale light green",
    "hex": "#B1FC99"
   },
   {
    "name": "pale lime",
    "hex": "#BEFD73"
   },
   {
    "name": "pale lime green",
    "hex": "#B1FF65"
   },
   {
    "name": "pale olive",
    "hex": "#B9CC81"
   },
   {
    "name": "pale olive green",
    "hex": "#B1D27B"
   },
   {
    "name": "pastel green",
    "hex": "#B0FF9D"
   },
   {
    "name": "pea",
    "hex": "#A4BF20"
   },
   {
    "name": "pea green",
    "hex": "#8EAB12"
   },
   {
    "name": "pear",
    "hex": "#CBF85F"
   },
   {
    "name": "pine",
    "hex": "#2B5D34"
   },
   {
    "name": "pine green",
    "hex": "#0A481E"
   },
   {
    "name": "pistachio",
    "hex": "#C0FA8B"
   },
   {
    "name": "poison green",
    "hex": "#40FD14"
   },
   {
    "name": "racing green",
    "hex": "#014600"
   },
   {
    "name": "radioactive green",
    "hex": "#2CFA1F"
   },
   {
    "name": "sage",
    "hex": "#87AE73"
   },
   {
    "name": "sage green",
    "hex": "#88B378"
   },
   {
    "name": "sap green",
    "hex": "#5C8B15"
   },
   {
    "name": "sea green",
    "hex": "#53FCA1",
    "zh": "海绿",
    "py": "hailv"
   },
   {
    "name": "seafoam",
    "hex": "#80F9AD",
    "zh": "海沫绿",
    "py": "haimolv"
   },
   {
    "name": "seafoam green",
    "hex": "#7AF9AB"
   },
   {
    "name": "seaweed",
    "hex": "#18D17B"
   },
   {
    "name": "seaweed green",
    "hex": "#35AD6B"
   },
   {
    "name": "shamrock",
    "hex": "#01B44C"
   },
   {
    "name": "shamrock green",
    "hex": "#02C14D",
    "zh": "三叶草绿",
    "py": "sanyecaolv"
   },
   {
    "name": "sick green",
    "hex": "#9DB92C",
    "zh": "病态绿",
    "py": "bingtailv"
   },
   {
    "name": "sickly green",
    "hex": "#94B21C",
    "zh": "病恹恹绿",
    "py": "bingyanyanlv"
   },
   {
    "name": "slate green",
    "hex": "#658D6D"
   },
   {
    "name": "slime green",
    "hex": "#99CC04"
   },
   {
    "name": "snot green",
    "hex": "#9DC100",
    "zh": "鼻涕绿",
    "py": "bitilv"
   },
   {
    "name": "soft green",
    "hex": "#6FC276"
   },
   {
    "name": "spearmint",
    "hex": "#1EF876"
   },
   {
    "name": "spring green",
    "hex": "#A9F971"
   },
   {
    "name": "spruce",
    "hex": "#0A5F38"
   },
   {
    "name": "swamp",
    "hex": "#698339"
   },
   {
    "name": "tan green",
    "hex": "#A9BE70"
   },
   {
    "name": "tea",
    "hex": "#65AB7C"
   },
   {
    "name": "tea green",
    "hex": "#BDF8A3"
   },
   {
    "name": "teal green",
    "hex": "#25A36F",
    "zh": "青绿",
    "py": "qinglv"
   },
   {
    "name": "tealish green",
    "hex": "#0CDC73",
    "zh": "青调绿",
    "py": "qingdiaolv"
   },
   {
    "name": "toxic green",
    "hex": "#61DE2A"
   },
   {
    "name": "tree green",
    "hex": "#2A7E19"
   },
   {
    "name": "true green",
    "hex": "#089404"
   },
   {
    "name": "turquoise green",
    "hex": "#04F489",
    "zh": "绿松石绿",
    "py": "lvsongshilv"
   },
   {
    "name": "turtle green",
    "hex": "#75B84F"
   },
   {
    "name": "ugly green",
    "hex": "#7A9703",
    "zh": "丑绿",
    "py": "choulv"
   },
   {
    "name": "very dark green",
    "hex": "#062E03"
   },
   {
    "name": "very light green",
    "hex": "#D1FFBD"
   },
   {
    "name": "very pale green",
    "hex": "#CFFDBC"
   },
   {
    "name": "vibrant green",
    "hex": "#0ADD08"
   },
   {
    "name": "viridian",
    "hex": "#1E9167"
   },
   {
    "name": "vivid green",
    "hex": "#2FEF10"
   },
   {
    "name": "washed out green",
    "hex": "#BCF5A6"
   },
   {
    "name": "weird green",
    "hex": "#3AE57F",
    "zh": "怪绿",
    "py": "guailv"
   },
   {
    "name": "wintergreen",
    "hex": "#20F986"
   },
   {
    "name": "yellow green",
    "hex": "#C0FB2D",
    "zh": "酸黄绿",
    "py": "suanhuanglv"
   },
   {
    "name": "yellow/green",
    "hex": "#C8FD3D",
    "zh": "绿黄",
    "py": "lvhuang"
   },
   {
    "name": "yellowgreen",
    "hex": "#BBF90F"
   },
   {
    "name": "yellowish green",
    "hex": "#B0DD16"
   },
   {
    "name": "yellowy green",
    "hex": "#BFF128"
   },
   {
    "name": "bluish green",
    "hex": "#10A674"
   },
   {
    "name": "blue green",
    "hex": "#137E6D",
    "zh": "蓝绿",
    "py": "lanlv"
   },
   {
    "name": "blue/green",
    "hex": "#0F9B8E",
    "zh": "亮蓝绿",
    "py": "lianglanlv"
   },
   {
    "name": "dark blue green",
    "hex": "#005249",
    "zh": "深蓝绿",
    "py": "shenlanlv"
   }
  ],
  "cyan": [
   {
    "name": "green teal",
    "hex": "#0CB577",
    "zh": "绿青",
    "py": "lvqing"
   },
   {
    "name": "greenish cyan",
    "hex": "#2AFEB7"
   },
   {
    "name": "greenish teal",
    "hex": "#32BF84",
    "zh": "绿调青",
    "py": "lvdiaoqing"
   },
   {
    "name": "light teal",
    "hex": "#90E4C1",
    "zh": "浅青绿",
    "py": "qianqinglv"
   },
   {
    "name": "pale turquoise",
    "hex": "#A5FBD5",
    "zh": "淡绿松石",
    "py": "danlvsongshi"
   },
   {
    "name": "greenish turquoise",
    "hex": "#00FBB0"
   },
   {
    "name": "light turquoise",
    "hex": "#7EF4CC",
    "zh": "浅绿松石",
    "py": "qianlvsongshi"
   },
   {
    "name": "pale teal",
    "hex": "#82CBB2",
    "zh": "淡青绿",
    "py": "danqinglv"
   },
   {
    "name": "aqua",
    "hex": "#13EAC9",
    "zh": "水蓝",
    "py": "shuilan"
   },
   {
    "name": "aqua marine",
    "hex": "#2EE8BB"
   },
   {
    "name": "aquamarine",
    "hex": "#04D8B2"
   },
   {
    "name": "bluegreen",
    "hex": "#017A79",
    "zh": "暗蓝绿",
    "py": "anlanlv"
   },
   {
    "name": "bright aqua",
    "hex": "#0BF9EA"
   },
   {
    "name": "bright cyan",
    "hex": "#41FDFE"
   },
   {
    "name": "bright teal",
    "hex": "#01F9C6"
   },
   {
    "name": "bright turquoise",
    "hex": "#0FFEF9"
   },
   {
    "name": "cyan",
    "hex": "#00FFFF",
    "zh": "纯青",
    "py": "chunqing"
   },
   {
    "name": "dark aqua",
    "hex": "#05696B"
   },
   {
    "name": "dark aquamarine",
    "hex": "#017371"
   },
   {
    "name": "dark cyan",
    "hex": "#0A888A"
   },
   {
    "name": "dark teal",
    "hex": "#014D4E"
   },
   {
    "name": "dark turquoise",
    "hex": "#045C5A"
   },
   {
    "name": "deep aqua",
    "hex": "#08787F"
   },
   {
    "name": "deep teal",
    "hex": "#00555A"
   },
   {
    "name": "deep turquoise",
    "hex": "#017374"
   },
   {
    "name": "dull teal",
    "hex": "#5F9E8F"
   },
   {
    "name": "dusty teal",
    "hex": "#4C9085"
   },
   {
    "name": "grey teal",
    "hex": "#5E9B8A"
   },
   {
    "name": "greyish teal",
    "hex": "#719F91"
   },
   {
    "name": "ice",
    "hex": "#D6FFFA"
   },
   {
    "name": "light aqua",
    "hex": "#8CFFDB"
   },
   {
    "name": "light cyan",
    "hex": "#ACFFFC"
   },
   {
    "name": "ocean",
    "hex": "#017B92"
   },
   {
    "name": "pale aqua",
    "hex": "#B8FFEB"
   },
   {
    "name": "pale cyan",
    "hex": "#B7FFFA"
   },
   {
    "name": "petrol",
    "hex": "#005F6A"
   },
   {
    "name": "robin's egg",
    "hex": "#6DEDFD"
   },
   {
    "name": "sea",
    "hex": "#3C9992"
   },
   {
    "name": "teal",
    "hex": "#029386",
    "zh": "蓝绿色",
    "py": "lanlvse"
   },
   {
    "name": "tealish",
    "hex": "#24BCA8"
   },
   {
    "name": "topaz",
    "hex": "#13BBAF",
    "zh": "蓝黄玉",
    "py": "lanhuangyu"
   },
   {
    "name": "turquoise",
    "hex": "#06C2AC",
    "zh": "绿松石",
    "py": "lvsongshi"
   }
  ],
  "blue": [
   {
    "name": "light green blue",
    "hex": "#56FCA2"
   },
   {
    "name": "light greenish blue",
    "hex": "#63F7B4"
   },
   {
    "name": "green blue",
    "hex": "#06B48B",
    "zh": "绿蓝",
    "py": "lvlan"
   },
   {
    "name": "green/blue",
    "hex": "#01C08D",
    "zh": "亮绿蓝",
    "py": "lianglvlan"
   },
   {
    "name": "aqua blue",
    "hex": "#02D8E9",
    "zh": "青蓝",
    "py": "qinglan"
   },
   {
    "name": "bright light blue",
    "hex": "#26F7FD",
    "zh": "亮浅蓝",
    "py": "liangqianlan"
   },
   {
    "name": "dark green blue",
    "hex": "#1F6357",
    "zh": "深绿蓝",
    "py": "shenlvlan"
   },
   {
    "name": "duck egg blue",
    "hex": "#C3FBF4",
    "zh": "鸭蛋蓝",
    "py": "yadanlan"
   },
   {
    "name": "eggshell blue",
    "hex": "#C4FFF7",
    "zh": "蛋壳蓝",
    "py": "dankelan"
   },
   {
    "name": "greenish blue",
    "hex": "#0B8B87",
    "zh": "绿调蓝",
    "py": "lvdiaolan"
   },
   {
    "name": "greeny blue",
    "hex": "#42B395",
    "zh": "亮绿调蓝",
    "py": "lianglvdiaolan"
   },
   {
    "name": "ice blue",
    "hex": "#D7FFFE",
    "zh": "冰蓝",
    "py": "binglan"
   },
   {
    "name": "light light blue",
    "hex": "#CAFFFB",
    "zh": "极浅蓝",
    "py": "jiqianlan"
   },
   {
    "name": "light sky blue",
    "hex": "#C6FCFF",
    "zh": "浅天蓝",
    "py": "qiantianlan"
   },
   {
    "name": "neon blue",
    "hex": "#04D9FF",
    "zh": "霓虹蓝",
    "py": "nihonglan"
   },
   {
    "name": "pale blue",
    "hex": "#D0FEFE",
    "zh": "淡蓝",
    "py": "danlan"
   },
   {
    "name": "pale sky blue",
    "hex": "#BDF6FE",
    "zh": "淡天蓝",
    "py": "dantianlan"
   },
   {
    "name": "really light blue",
    "hex": "#D4FFFF",
    "zh": "浅青白",
    "py": "qianqingbai"
   },
   {
    "name": "robin egg blue",
    "hex": "#8AF1FE",
    "zh": "鸟蛋蓝",
    "py": "niaodanlan"
   },
   {
    "name": "robin's egg blue",
    "hex": "#98EFF9",
    "zh": "知更鸟蛋蓝",
    "py": "zhigengniaodanlan"
   },
   {
    "name": "seafoam blue",
    "hex": "#78D1B6",
    "zh": "海沫蓝",
    "py": "haimolan"
   },
   {
    "name": "teal blue",
    "hex": "#01889F",
    "zh": "蓝青",
    "py": "lanqing"
   },
   {
    "name": "tiffany blue",
    "hex": "#7BF2DA",
    "zh": "蒂芙尼蓝",
    "py": "difunilan"
   },
   {
    "name": "turquoise blue",
    "hex": "#06B1C4",
    "zh": "绿松石蓝",
    "py": "lvsongshilan"
   },
   {
    "name": "very light blue",
    "hex": "#D5FFFF",
    "zh": "极浅青白",
    "py": "jiqianqingbai"
   },
   {
    "name": "very pale blue",
    "hex": "#D6FFFE",
    "zh": "极淡蓝",
    "py": "jidanlan"
   },
   {
    "name": "bright sky blue",
    "hex": "#02CCFE",
    "zh": "亮天蓝",
    "py": "liangtianlan"
   },
   {
    "name": "dirty blue",
    "hex": "#3F829D",
    "zh": "脏蓝",
    "py": "zanglan"
   },
   {
    "name": "greyblue",
    "hex": "#77A1B5",
    "zh": "灰蓝",
    "py": "huilan"
   },
   {
    "name": "ocean blue",
    "hex": "#03719C",
    "zh": "深海蓝",
    "py": "shenhailan"
   },
   {
    "name": "peacock blue",
    "hex": "#016795",
    "zh": "孔雀蓝",
    "py": "kongquelan"
   },
   {
    "name": "sea blue",
    "hex": "#047495",
    "zh": "海蓝",
    "py": "hailan"
   },
   {
    "name": "azul",
    "hex": "#1D5DEC"
   },
   {
    "name": "azure",
    "hex": "#069AF3"
   },
   {
    "name": "baby blue",
    "hex": "#A2CFFE",
    "zh": "婴儿蓝",
    "py": "yingerlan"
   },
   {
    "name": "blue",
    "hex": "#0343DF",
    "zh": "蓝色",
    "py": "lanse"
   },
   {
    "name": "blue blue",
    "hex": "#2242C7"
   },
   {
    "name": "bluish",
    "hex": "#2976BB"
   },
   {
    "name": "bright blue",
    "hex": "#0165FC"
   },
   {
    "name": "cadet blue",
    "hex": "#4E7496"
   },
   {
    "name": "carolina blue",
    "hex": "#8AB8FE"
   },
   {
    "name": "cerulean",
    "hex": "#0485D1"
   },
   {
    "name": "cerulean blue",
    "hex": "#056EEE"
   },
   {
    "name": "clear blue",
    "hex": "#247AFD"
   },
   {
    "name": "cloudy blue",
    "hex": "#ACC2D9"
   },
   {
    "name": "cobalt",
    "hex": "#1E488F"
   },
   {
    "name": "cobalt blue",
    "hex": "#030AA7"
   },
   {
    "name": "cool blue",
    "hex": "#4984B8"
   },
   {
    "name": "cornflower",
    "hex": "#6A79F7"
   },
   {
    "name": "cornflower blue",
    "hex": "#5170D7"
   },
   {
    "name": "dark blue",
    "hex": "#00035B",
    "zh": "深蓝",
    "py": "shenlan"
   },
   {
    "name": "dark grey blue",
    "hex": "#29465B"
   },
   {
    "name": "dark navy",
    "hex": "#000435"
   },
   {
    "name": "dark navy blue",
    "hex": "#00022E"
   },
   {
    "name": "dark royal blue",
    "hex": "#02066F"
   },
   {
    "name": "dark sky blue",
    "hex": "#448EE4"
   },
   {
    "name": "dark slate blue",
    "hex": "#214761"
   },
   {
    "name": "darkblue",
    "hex": "#030764"
   },
   {
    "name": "darkish blue",
    "hex": "#014182"
   },
   {
    "name": "deep blue",
    "hex": "#040273"
   },
   {
    "name": "deep sea blue",
    "hex": "#015482"
   },
   {
    "name": "deep sky blue",
    "hex": "#0D75F8"
   },
   {
    "name": "denim",
    "hex": "#3B638C"
   },
   {
    "name": "denim blue",
    "hex": "#3B5B92"
   },
   {
    "name": "dodger blue",
    "hex": "#3E82FC"
   },
   {
    "name": "dull blue",
    "hex": "#49759C"
   },
   {
    "name": "dusk blue",
    "hex": "#26538D"
   },
   {
    "name": "dusky blue",
    "hex": "#475F94"
   },
   {
    "name": "dusty blue",
    "hex": "#5A86AD"
   },
   {
    "name": "electric blue",
    "hex": "#0652FF"
   },
   {
    "name": "faded blue",
    "hex": "#658CBB"
   },
   {
    "name": "flat blue",
    "hex": "#3C73A8"
   },
   {
    "name": "french blue",
    "hex": "#436BAD"
   },
   {
    "name": "grey blue",
    "hex": "#6B8BA4",
    "zh": "深青灰蓝",
    "py": "shenqinghuilan"
   },
   {
    "name": "greyish blue",
    "hex": "#5E819D"
   },
   {
    "name": "light blue",
    "hex": "#95D0FC",
    "zh": "浅蓝",
    "py": "qianlan"
   },
   {
    "name": "light grey blue",
    "hex": "#9DBCD4"
   },
   {
    "name": "light navy",
    "hex": "#155084"
   },
   {
    "name": "light navy blue",
    "hex": "#2E5A88"
   },
   {
    "name": "light royal blue",
    "hex": "#3A2EFE"
   },
   {
    "name": "lightblue",
    "hex": "#7BC8F6"
   },
   {
    "name": "lightish blue",
    "hex": "#3D7AFD"
   },
   {
    "name": "marine",
    "hex": "#042E60"
   },
   {
    "name": "marine blue",
    "hex": "#01386A"
   },
   {
    "name": "medium blue",
    "hex": "#2C6FBB"
   },
   {
    "name": "metallic blue",
    "hex": "#4F738E"
   },
   {
    "name": "mid blue",
    "hex": "#276AB3"
   },
   {
    "name": "midnight",
    "hex": "#03012D"
   },
   {
    "name": "midnight blue",
    "hex": "#020035"
   },
   {
    "name": "muted blue",
    "hex": "#3B719F"
   },
   {
    "name": "navy",
    "hex": "#01153E",
    "zh": "海军蓝",
    "py": "haijunlan"
   },
   {
    "name": "navy blue",
    "hex": "#001146",
    "zh": "深海军蓝",
    "py": "shenhaijunlan"
   },
   {
    "name": "nice blue",
    "hex": "#107AB0"
   },
   {
    "name": "night blue",
    "hex": "#040348"
   },
   {
    "name": "off blue",
    "hex": "#5684AE"
   },
   {
    "name": "pastel blue",
    "hex": "#A2BFFE"
   },
   {
    "name": "powder blue",
    "hex": "#B1D1FC",
    "zh": "粉蓝",
    "py": "fenlan"
   },
   {
    "name": "primary blue",
    "hex": "#0804F9"
   },
   {
    "name": "prussian blue",
    "hex": "#004577"
   },
   {
    "name": "pure blue",
    "hex": "#0203E2"
   },
   {
    "name": "rich blue",
    "hex": "#021BF9"
   },
   {
    "name": "royal",
    "hex": "#0C1793"
   },
   {
    "name": "royal blue",
    "hex": "#0504AA",
    "zh": "宝蓝",
    "py": "baolan"
   },
   {
    "name": "sapphire",
    "hex": "#2138AB",
    "zh": "蓝宝石",
    "py": "lanbaoshi"
   },
   {
    "name": "sky",
    "hex": "#82CAFC"
   },
   {
    "name": "sky blue",
    "hex": "#75BBFD",
    "zh": "天蓝",
    "py": "tianlan"
   },
   {
    "name": "slate blue",
    "hex": "#5B7C99"
   },
   {
    "name": "soft blue",
    "hex": "#6488EA"
   },
   {
    "name": "steel blue",
    "hex": "#5A7D9A",
    "zh": "钢蓝",
    "py": "ganglan"
   },
   {
    "name": "stormy blue",
    "hex": "#507B9C"
   },
   {
    "name": "strong blue",
    "hex": "#0C06F7"
   },
   {
    "name": "true blue",
    "hex": "#010FCC"
   },
   {
    "name": "twilight blue",
    "hex": "#0A437A"
   },
   {
    "name": "ugly blue",
    "hex": "#31668A",
    "zh": "丑蓝",
    "py": "choulan"
   },
   {
    "name": "ultramarine",
    "hex": "#2000B1"
   },
   {
    "name": "ultramarine blue",
    "hex": "#1805DB"
   },
   {
    "name": "very dark blue",
    "hex": "#000133"
   },
   {
    "name": "vibrant blue",
    "hex": "#0339F8"
   },
   {
    "name": "vivid blue",
    "hex": "#152EFF"
   },
   {
    "name": "warm blue",
    "hex": "#4B57DB"
   },
   {
    "name": "water blue",
    "hex": "#0E87CC"
   },
   {
    "name": "windows blue",
    "hex": "#3778BF"
   },
   {
    "name": "dark periwinkle",
    "hex": "#665FD1"
   },
   {
    "name": "indigo blue",
    "hex": "#3A18B1"
   },
   {
    "name": "lavender blue",
    "hex": "#8B88F8"
   },
   {
    "name": "light periwinkle",
    "hex": "#C1C6FC"
   },
   {
    "name": "periwinkle",
    "hex": "#8E82FE",
    "zh": "长春花蓝",
    "py": "changchunhualan"
   },
   {
    "name": "periwinkle blue",
    "hex": "#8F99FB"
   },
   {
    "name": "purple blue",
    "hex": "#632DE9"
   },
   {
    "name": "purpleish blue",
    "hex": "#6140EF"
   },
   {
    "name": "purpley blue",
    "hex": "#5F34E7"
   },
   {
    "name": "purplish blue",
    "hex": "#601EF9"
   },
   {
    "name": "purple/blue",
    "hex": "#5D21D0",
    "zh": "紫蓝",
    "py": "zilan"
   },
   {
    "name": "purply blue",
    "hex": "#661AEE",
    "zh": "亮紫蓝",
    "py": "liangzilan"
   },
   {
    "name": "violet blue",
    "hex": "#510AC9"
   }
  ],
  "purple": [
   {
    "name": "brownish purple",
    "hex": "#76424E"
   },
   {
    "name": "blue purple",
    "hex": "#5729CE"
   },
   {
    "name": "blue with a hint of purple",
    "hex": "#533CC6"
   },
   {
    "name": "blueberry",
    "hex": "#464196"
   },
   {
    "name": "bluey purple",
    "hex": "#6241C7"
   },
   {
    "name": "bluish purple",
    "hex": "#703BE7",
    "zh": "蓝紫",
    "py": "lanzi"
   },
   {
    "name": "blurple",
    "hex": "#5539CC",
    "zh": "深蓝紫",
    "py": "shenlanzi"
   },
   {
    "name": "burple",
    "hex": "#6832E3"
   },
   {
    "name": "dark indigo",
    "hex": "#1F0954"
   },
   {
    "name": "dusk",
    "hex": "#4E5481"
   },
   {
    "name": "iris",
    "hex": "#6258C4"
   },
   {
    "name": "light indigo",
    "hex": "#6D5ACF"
   },
   {
    "name": "perrywinkle",
    "hex": "#8F8CE7"
   },
   {
    "name": "twilight",
    "hex": "#4E518B"
   },
   {
    "name": "amethyst",
    "hex": "#9B5FC0",
    "zh": "紫水晶",
    "py": "zishuijing"
   },
   {
    "name": "baby purple",
    "hex": "#CA9BF7"
   },
   {
    "name": "blue violet",
    "hex": "#5D06E9"
   },
   {
    "name": "blue/purple",
    "hex": "#5A06EF",
    "zh": "浓蓝紫",
    "py": "nonglanzi"
   },
   {
    "name": "bright lavender",
    "hex": "#C760FF"
   },
   {
    "name": "bright lilac",
    "hex": "#C95EFB"
   },
   {
    "name": "bright purple",
    "hex": "#BE03FD"
   },
   {
    "name": "bright violet",
    "hex": "#AD0AFD"
   },
   {
    "name": "dark lavender",
    "hex": "#856798"
   },
   {
    "name": "dark lilac",
    "hex": "#9C6DA5"
   },
   {
    "name": "dark purple",
    "hex": "#35063E"
   },
   {
    "name": "dark violet",
    "hex": "#34013F"
   },
   {
    "name": "deep lavender",
    "hex": "#8D5EB7"
   },
   {
    "name": "deep lilac",
    "hex": "#966EBD"
   },
   {
    "name": "easter purple",
    "hex": "#C071FE"
   },
   {
    "name": "electric purple",
    "hex": "#AA23FF"
   },
   {
    "name": "faded purple",
    "hex": "#916E99"
   },
   {
    "name": "grey purple",
    "hex": "#826D8C"
   },
   {
    "name": "greyish purple",
    "hex": "#887191"
   },
   {
    "name": "heather",
    "hex": "#A484AC"
   },
   {
    "name": "heliotrope",
    "hex": "#D94FF5"
   },
   {
    "name": "hot purple",
    "hex": "#CB00F5"
   },
   {
    "name": "indigo",
    "hex": "#380282",
    "zh": "靛蓝",
    "py": "dianlan"
   },
   {
    "name": "lavender",
    "hex": "#C79FEF",
    "zh": "薰衣草紫",
    "py": "xunyicaozi"
   },
   {
    "name": "light lavendar",
    "hex": "#EFC0FE"
   },
   {
    "name": "light lavender",
    "hex": "#DFC5FE"
   },
   {
    "name": "light lilac",
    "hex": "#EDC8FF"
   },
   {
    "name": "light purple",
    "hex": "#BF77F6"
   },
   {
    "name": "light urple",
    "hex": "#B36FF6"
   },
   {
    "name": "light violet",
    "hex": "#D6B4FC"
   },
   {
    "name": "lighter purple",
    "hex": "#A55AF4"
   },
   {
    "name": "lightish purple",
    "hex": "#A552E6"
   },
   {
    "name": "lilac",
    "hex": "#CEA2FD",
    "zh": "淡紫",
    "py": "danzi"
   },
   {
    "name": "liliac",
    "hex": "#C48EFD"
   },
   {
    "name": "midnight purple",
    "hex": "#280137"
   },
   {
    "name": "neon purple",
    "hex": "#BC13FE"
   },
   {
    "name": "pale lavender",
    "hex": "#EECFFE"
   },
   {
    "name": "pale lilac",
    "hex": "#E4CBFF"
   },
   {
    "name": "pale purple",
    "hex": "#B790D4"
   },
   {
    "name": "pale violet",
    "hex": "#CEAEFA"
   },
   {
    "name": "pastel purple",
    "hex": "#CAA0FF"
   },
   {
    "name": "purple",
    "hex": "#7E1E9C",
    "zh": "紫色",
    "py": "zise"
   },
   {
    "name": "purpley",
    "hex": "#8756E4"
   },
   {
    "name": "purply",
    "hex": "#983FB2"
   },
   {
    "name": "royal purple",
    "hex": "#4B006E"
   },
   {
    "name": "soft purple",
    "hex": "#A66FB5"
   },
   {
    "name": "very dark purple",
    "hex": "#2A0134"
   },
   {
    "name": "vibrant purple",
    "hex": "#AD03DE"
   },
   {
    "name": "violet",
    "hex": "#9A0EEA",
    "zh": "紫罗兰",
    "py": "ziluolan"
   },
   {
    "name": "vivid purple",
    "hex": "#9900FA"
   },
   {
    "name": "wisteria",
    "hex": "#A87DC2"
   },
   {
    "name": "barney purple",
    "hex": "#A00498"
   },
   {
    "name": "darkish purple",
    "hex": "#751973"
   },
   {
    "name": "deep violet",
    "hex": "#490648"
   },
   {
    "name": "dull purple",
    "hex": "#84597E"
   },
   {
    "name": "dusty lavender",
    "hex": "#AC86A8"
   },
   {
    "name": "eggplant purple",
    "hex": "#430541"
   },
   {
    "name": "grape purple",
    "hex": "#5D1451"
   },
   {
    "name": "orchid",
    "hex": "#C875C4",
    "zh": "兰花紫",
    "py": "lanhuazi"
   },
   {
    "name": "pink purple",
    "hex": "#DB4BDA",
    "zh": "粉紫",
    "py": "fenzi"
   },
   {
    "name": "pink/purple",
    "hex": "#EF1DE7",
    "zh": "浓粉紫",
    "py": "nongfenzi"
   },
   {
    "name": "pinky purple",
    "hex": "#C94CBE",
    "zh": "粉调紫",
    "py": "fendiaozi"
   },
   {
    "name": "rich purple",
    "hex": "#720058"
   },
   {
    "name": "ugly purple",
    "hex": "#A442A0",
    "zh": "丑紫",
    "py": "chouzi"
   },
   {
    "name": "warm purple",
    "hex": "#952E8F"
   },
   {
    "name": "deep purple",
    "hex": "#36013F"
   },
   {
    "name": "dusty purple",
    "hex": "#825F87"
   },
   {
    "name": "medium purple",
    "hex": "#9E43A2"
   },
   {
    "name": "muted purple",
    "hex": "#805B87"
   },
   {
    "name": "pinkish purple",
    "hex": "#D648D7",
    "zh": "浓粉调紫",
    "py": "nongfendiaozi"
   },
   {
    "name": "plum purple",
    "hex": "#4E0550"
   },
   {
    "name": "very light purple",
    "hex": "#F6CEFC"
   },
   {
    "name": "dark plum",
    "hex": "#3F012C"
   },
   {
    "name": "dirty purple",
    "hex": "#734A65",
    "zh": "脏紫",
    "py": "zangzi"
   },
   {
    "name": "dusky purple",
    "hex": "#895B7B",
    "zh": "暗紫",
    "py": "anzi"
   },
   {
    "name": "light plum",
    "hex": "#9D5783"
   },
   {
    "name": "plum",
    "hex": "#580F41",
    "zh": "梅子色",
    "py": "meizise"
   },
   {
    "name": "red purple",
    "hex": "#820747",
    "zh": "红紫",
    "py": "hongzi"
   },
   {
    "name": "red violet",
    "hex": "#9E0168",
    "zh": "红紫罗兰",
    "py": "hongziluolan"
   },
   {
    "name": "reddish purple",
    "hex": "#910951",
    "zh": "红调紫",
    "py": "hongdiaozi"
   }
  ],
  "magenta": [
   {
    "name": "blush",
    "hex": "#F29E8E",
    "zh": "腮红",
    "py": "saihong"
   },
   {
    "name": "blush pink",
    "hex": "#FE828C"
   },
   {
    "name": "brownish pink",
    "hex": "#C27E79"
   },
   {
    "name": "coral pink",
    "hex": "#FF6163",
    "zh": "珊瑚粉",
    "py": "shanhufen"
   },
   {
    "name": "dark rose",
    "hex": "#B5485D"
   },
   {
    "name": "deep rose",
    "hex": "#C74767"
   },
   {
    "name": "dirty pink",
    "hex": "#CA7B80",
    "zh": "脏粉",
    "py": "zangfen"
   },
   {
    "name": "dusky pink",
    "hex": "#CC7A8B",
    "zh": "暗粉",
    "py": "anfen"
   },
   {
    "name": "dusky rose",
    "hex": "#BA6873"
   },
   {
    "name": "dusty pink",
    "hex": "#D58A94",
    "zh": "灰调粉",
    "py": "huidiaofen"
   },
   {
    "name": "dusty rose",
    "hex": "#C0737A"
   },
   {
    "name": "faded pink",
    "hex": "#DE9DAC",
    "zh": "褪色粉",
    "py": "tuishaifen"
   },
   {
    "name": "grey pink",
    "hex": "#C3909B",
    "zh": "灰粉",
    "py": "huifen"
   },
   {
    "name": "greyish pink",
    "hex": "#C88D94",
    "zh": "暗粉调",
    "py": "anfendiao"
   },
   {
    "name": "old pink",
    "hex": "#C77986",
    "zh": "旧粉",
    "py": "jiufen"
   },
   {
    "name": "old rose",
    "hex": "#C87F89"
   },
   {
    "name": "orange pink",
    "hex": "#FF6F52",
    "zh": "橙粉",
    "py": "chengfen"
   },
   {
    "name": "peachy pink",
    "hex": "#FF9A8A",
    "zh": "蜜桃粉",
    "py": "mitaofen"
   },
   {
    "name": "red pink",
    "hex": "#FA2A55"
   },
   {
    "name": "reddish pink",
    "hex": "#FE2C54",
    "zh": "红调粉",
    "py": "hongdiaofen"
   },
   {
    "name": "rose",
    "hex": "#CF6275",
    "zh": "淡玫瑰红",
    "py": "danmeiguihong"
   },
   {
    "name": "rose pink",
    "hex": "#F7879A"
   },
   {
    "name": "salmon pink",
    "hex": "#FE7B7C",
    "zh": "鲑鱼粉",
    "py": "guiyufen"
   },
   {
    "name": "ugly pink",
    "hex": "#CD7584",
    "zh": "丑粉",
    "py": "choufen"
   },
   {
    "name": "carnation pink",
    "hex": "#FF7FA7"
   },
   {
    "name": "dark hot pink",
    "hex": "#D90166"
   },
   {
    "name": "dark pink",
    "hex": "#CB416B"
   },
   {
    "name": "darkish pink",
    "hex": "#DA467D"
   },
   {
    "name": "deep pink",
    "hex": "#CB0162",
    "zh": "深粉",
    "py": "shenfen"
   },
   {
    "name": "dull pink",
    "hex": "#D5869D"
   },
   {
    "name": "mauve",
    "hex": "#AE7181",
    "zh": "藕荷",
    "py": "ouhe"
   },
   {
    "name": "medium pink",
    "hex": "#F36196"
   },
   {
    "name": "muted pink",
    "hex": "#D1768F"
   },
   {
    "name": "pig pink",
    "hex": "#E78EA5"
   },
   {
    "name": "rosy pink",
    "hex": "#F6688E"
   },
   {
    "name": "warm pink",
    "hex": "#FB5581"
   },
   {
    "name": "pale salmon",
    "hex": "#FFB19A"
   },
   {
    "name": "aubergine",
    "hex": "#3D0734",
    "zh": "茄紫",
    "py": "jiazi"
   },
   {
    "name": "bright magenta",
    "hex": "#FF08E8",
    "zh": "亮品红",
    "py": "liangpinhong"
   },
   {
    "name": "bruise",
    "hex": "#7E4071"
   },
   {
    "name": "candy pink",
    "hex": "#FF63E9",
    "zh": "糖果粉",
    "py": "tangguofen"
   },
   {
    "name": "eggplant",
    "hex": "#380835"
   },
   {
    "name": "fuchsia",
    "hex": "#ED0DD9",
    "zh": "紫红",
    "py": "zihong"
   },
   {
    "name": "grape",
    "hex": "#6C3461",
    "zh": "葡萄紫",
    "py": "putaozi"
   },
   {
    "name": "hot magenta",
    "hex": "#F504C9",
    "zh": "艳品红",
    "py": "yanpinhong"
   },
   {
    "name": "lavender pink",
    "hex": "#DD85D7",
    "zh": "薰衣草粉",
    "py": "xunyicaofen"
   },
   {
    "name": "light eggplant",
    "hex": "#894585"
   },
   {
    "name": "light magenta",
    "hex": "#FA5FF7",
    "zh": "浅品红",
    "py": "qianpinhong"
   },
   {
    "name": "pale mauve",
    "hex": "#FED0FC"
   },
   {
    "name": "purple pink",
    "hex": "#E03FD8",
    "zh": "紫粉",
    "py": "zifen"
   },
   {
    "name": "purpleish",
    "hex": "#98568D"
   },
   {
    "name": "purpleish pink",
    "hex": "#DF4EC8",
    "zh": "紫调粉",
    "py": "zidiaofen"
   },
   {
    "name": "purpley pink",
    "hex": "#C83CB9",
    "zh": "深紫调粉",
    "py": "shenzidiaofen"
   },
   {
    "name": "purplish",
    "hex": "#94568C"
   },
   {
    "name": "purplish pink",
    "hex": "#CE5DAE",
    "zh": "灰紫调粉",
    "py": "huizidiaofen"
   },
   {
    "name": "purply pink",
    "hex": "#F075E6",
    "zh": "亮紫调粉",
    "py": "liangzidiaofen"
   },
   {
    "name": "barney",
    "hex": "#AC1DB8"
   },
   {
    "name": "purple/pink",
    "hex": "#D725DE",
    "zh": "浓紫粉",
    "py": "nongzifen"
   },
   {
    "name": "violet pink",
    "hex": "#FB5FFC",
    "zh": "紫罗兰粉",
    "py": "ziluolanfen"
   },
   {
    "name": "baby pink",
    "hex": "#FFB7CE"
   },
   {
    "name": "barbie pink",
    "hex": "#FE46A5",
    "zh": "芭比粉",
    "py": "babifen"
   },
   {
    "name": "bright pink",
    "hex": "#FE01B1"
   },
   {
    "name": "bubble gum pink",
    "hex": "#FF69AF"
   },
   {
    "name": "bubblegum",
    "hex": "#FF6CB5"
   },
   {
    "name": "bubblegum pink",
    "hex": "#FE83CC",
    "zh": "泡泡糖粉",
    "py": "paopaotangfen"
   },
   {
    "name": "dark fuchsia",
    "hex": "#9D0759"
   },
   {
    "name": "dark magenta",
    "hex": "#960056"
   },
   {
    "name": "dark mauve",
    "hex": "#874C62"
   },
   {
    "name": "deep magenta",
    "hex": "#A0025C"
   },
   {
    "name": "electric pink",
    "hex": "#FF0490"
   },
   {
    "name": "hot pink",
    "hex": "#FF028D",
    "zh": "艳粉",
    "py": "yanfen"
   },
   {
    "name": "light mauve",
    "hex": "#C292A1"
   },
   {
    "name": "light pink",
    "hex": "#FFD1DF",
    "zh": "浅粉",
    "py": "qianfen"
   },
   {
    "name": "magenta",
    "hex": "#C20078",
    "zh": "品红",
    "py": "pinhong"
   },
   {
    "name": "mulberry",
    "hex": "#920A4E"
   },
   {
    "name": "neon pink",
    "hex": "#FE019A",
    "zh": "霓虹粉",
    "py": "nihongfen"
   },
   {
    "name": "pale magenta",
    "hex": "#D767AD"
   },
   {
    "name": "pale pink",
    "hex": "#FFCFDC"
   },
   {
    "name": "pastel pink",
    "hex": "#FFBACD",
    "zh": "粉彩粉",
    "py": "fencaifen"
   },
   {
    "name": "pink",
    "hex": "#FF81C0",
    "zh": "粉色",
    "py": "fense"
   },
   {
    "name": "powder pink",
    "hex": "#FFB2D0"
   },
   {
    "name": "shocking pink",
    "hex": "#FE02A2"
   },
   {
    "name": "strong pink",
    "hex": "#FF0789"
   },
   {
    "name": "velvet",
    "hex": "#750851"
   },
   {
    "name": "light rose",
    "hex": "#FFC5CB"
   },
   {
    "name": "pale rose",
    "hex": "#FDC1C5"
   },
   {
    "name": "soft pink",
    "hex": "#FDB0C0"
   }
  ],
  "gray": [
   {
    "name": "reddish grey",
    "hex": "#997570"
   },
   {
    "name": "brown grey",
    "hex": "#8D8468",
    "zh": "棕灰",
    "py": "zonghui"
   },
   {
    "name": "green grey",
    "hex": "#77926F"
   },
   {
    "name": "greenish grey",
    "hex": "#96AE8D"
   },
   {
    "name": "greeny grey",
    "hex": "#7EA07A"
   },
   {
    "name": "blue grey",
    "hex": "#607C8E",
    "zh": "蓝灰",
    "py": "lanhui"
   },
   {
    "name": "blue/grey",
    "hex": "#758DA3",
    "zh": "浅蓝灰",
    "py": "qianlanhui"
   },
   {
    "name": "dark blue grey",
    "hex": "#1F3B4D"
   },
   {
    "name": "light blue grey",
    "hex": "#B7C9E2"
   },
   {
    "name": "purplish grey",
    "hex": "#7A687F"
   },
   {
    "name": "purple grey",
    "hex": "#866F85",
    "zh": "紫灰",
    "py": "zihui"
   },
   {
    "name": "purpley grey",
    "hex": "#947E94"
   },
   {
    "name": "pinkish grey",
    "hex": "#C8ACA9",
    "zh": "粉调灰",
    "py": "fendiaohui"
   },
   {
    "name": "brownish grey",
    "hex": "#86775F"
   },
   {
    "name": "bluegrey",
    "hex": "#85A3B2",
    "zh": "淡蓝灰",
    "py": "danlanhui"
   },
   {
    "name": "bluey grey",
    "hex": "#89A0B0"
   },
   {
    "name": "bluish grey",
    "hex": "#748B97"
   },
   {
    "name": "dark",
    "hex": "#1B2431"
   },
   {
    "name": "grey/blue",
    "hex": "#647D8E",
    "zh": "暗青灰蓝",
    "py": "anqinghuilan"
   },
   {
    "name": "slate",
    "hex": "#516572"
   },
   {
    "name": "steel",
    "hex": "#738595",
    "zh": "钢灰蓝",
    "py": "ganghuilan"
   },
   {
    "name": "battleship grey",
    "hex": "#6B7C85",
    "zh": "军舰灰",
    "py": "junjianhui"
   },
   {
    "name": "cement",
    "hex": "#A5A391"
   },
   {
    "name": "charcoal",
    "hex": "#343837",
    "zh": "炭黑",
    "py": "tanhei"
   },
   {
    "name": "charcoal grey",
    "hex": "#3C4142",
    "zh": "炭灰",
    "py": "tanhui"
   },
   {
    "name": "cool grey",
    "hex": "#95A3A6",
    "zh": "冷灰",
    "py": "lenghui"
   },
   {
    "name": "dark grey",
    "hex": "#363737",
    "zh": "深灰",
    "py": "shenhui"
   },
   {
    "name": "grey",
    "hex": "#929591",
    "zh": "灰色",
    "py": "huise"
   },
   {
    "name": "greyish",
    "hex": "#A8A495",
    "zh": "灰调",
    "py": "huidiao"
   },
   {
    "name": "gunmetal",
    "hex": "#536267",
    "zh": "枪灰",
    "py": "qianghui"
   },
   {
    "name": "light grey",
    "hex": "#D8DCD6",
    "zh": "浅灰",
    "py": "qianhui"
   },
   {
    "name": "medium grey",
    "hex": "#7D7F7C",
    "zh": "中灰",
    "py": "zhonghui"
   },
   {
    "name": "silver",
    "hex": "#C5C9C7",
    "zh": "银灰",
    "py": "yinhui"
   },
   {
    "name": "slate grey",
    "hex": "#59656D",
    "zh": "石板灰",
    "py": "shibanhui"
   },
   {
    "name": "steel grey",
    "hex": "#6F828A",
    "zh": "钢灰",
    "py": "ganghui"
   },
   {
    "name": "warm grey",
    "hex": "#978A84",
    "zh": "暖灰",
    "py": "nuanhui"
   }
  ],
  "white": [
   {
    "name": "off white",
    "hex": "#FFFFE4"
   },
   {
    "name": "pale grey",
    "hex": "#FDFDFE",
    "zh": "淡灰",
    "py": "danhui"
   },
   {
    "name": "very light pink",
    "hex": "#FFF4F2"
   },
   {
    "name": "white",
    "hex": "#FFFFFF",
    "zh": "白色",
    "py": "baise"
   }
  ],
  "black": [
   {
    "name": "almost black",
    "hex": "#070D0D"
   },
   {
    "name": "black",
    "hex": "#000000",
    "zh": "黑色",
    "py": "heise"
   }
  ]
 },
 "cmaps": {
  "感知均匀（推荐）": [
   [
    "viridis",
    [
     "#440154",
     "#482475",
     "#414487",
     "#355F8D",
     "#2A788E",
     "#21918C",
     "#22A884",
     "#44BF70",
     "#7AD151",
     "#BDDF26",
     "#FDE725"
    ]
   ],
   [
    "plasma",
    [
     "#0D0887",
     "#41049D",
     "#6A00A8",
     "#8F0DA4",
     "#B12A90",
     "#CC4778",
     "#E16462",
     "#F2844B",
     "#FCA636",
     "#FCCE25",
     "#F0F921"
    ]
   ],
   [
    "inferno",
    [
     "#000004",
     "#160B39",
     "#420A68",
     "#6A176E",
     "#932667",
     "#BC3754",
     "#DD513A",
     "#F37819",
     "#FCA50A",
     "#F6D746",
     "#FCFFA4"
    ]
   ],
   [
    "magma",
    [
     "#000004",
     "#140E36",
     "#3B0F70",
     "#641A80",
     "#8C2981",
     "#B73779",
     "#DE4968",
     "#F7705C",
     "#FE9F6D",
     "#FECF92",
     "#FCFDBF"
    ]
   ],
   [
    "cividis",
    [
     "#00224E",
     "#083370",
     "#35456C",
     "#4F576C",
     "#666970",
     "#7D7C78",
     "#948E77",
     "#AEA371",
     "#C8B866",
     "#E5CF52",
     "#FEE838"
    ]
   ]
  ],
  "发散型（正负对比）": [
   [
    "coolwarm",
    [
     "#3B4CC0",
     "#5977E3",
     "#7B9FF9",
     "#9EBEFF",
     "#C0D4F5",
     "#DDDCDC",
     "#F2CBB7",
     "#F7AC8E",
     "#EE8468",
     "#D65244",
     "#B40426"
    ]
   ],
   [
    "RdBu",
    [
     "#67001F",
     "#B1182B",
     "#D6604D",
     "#F3A481",
     "#FDDBC7",
     "#F6F7F7",
     "#D1E5F0",
     "#90C4DD",
     "#4393C3",
     "#2065AB",
     "#053061"
    ]
   ],
   [
    "bwr",
    [
     "#0000FF",
     "#3232FF",
     "#6666FF",
     "#9898FF",
     "#CCCCFF",
     "#FFFEFE",
     "#FFCCCC",
     "#FF9898",
     "#FF6666",
     "#FF3232",
     "#FF0000"
    ]
   ],
   [
    "seismic",
    [
     "#00004C",
     "#000092",
     "#0000DB",
     "#3131FF",
     "#9999FF",
     "#FFFDFD",
     "#FF9999",
     "#FF3131",
     "#E60000",
     "#B20000",
     "#800000"
    ]
   ],
   [
    "RdYlBu",
    [
     "#A50026",
     "#D62F27",
     "#F46D43",
     "#FDAD60",
     "#FEE090",
     "#FEFFC0",
     "#E0F3F8",
     "#AAD8E9",
     "#74ADD1",
     "#4574B3",
     "#313695"
    ]
   ],
   [
    "RdYlGn",
    [
     "#A50026",
     "#D62F27",
     "#F46D43",
     "#FDAD60",
     "#FEE08B",
     "#FEFFBE",
     "#D9EF8B",
     "#A5D86A",
     "#66BD63",
     "#199750",
     "#006837"
    ]
   ],
   [
    "Spectral",
    [
     "#9E0142",
     "#D43D4F",
     "#F46D43",
     "#FDAD60",
     "#FEE08B",
     "#FFFFBE",
     "#E6F598",
     "#AADCA4",
     "#66C2A5",
     "#3387BC",
     "#5E4FA2"
    ]
   ],
   [
    "BrBG",
    [
     "#543005",
     "#8B500A",
     "#BF812D",
     "#DEC17B",
     "#F6E8C3",
     "#F4F5F5",
     "#C7EAE5",
     "#7FCCC0",
     "#35978F",
     "#01655D",
     "#003C30"
    ]
   ],
   [
    "PiYG",
    [
     "#8E0152",
     "#C41A7C",
     "#DE77AE",
     "#F1B5D9",
     "#FDE0EF",
     "#F7F7F6",
     "#E6F5D0",
     "#B7E085",
     "#7FBC41",
     "#4C9121",
     "#276419"
    ]
   ],
   [
    "PRGn",
    [
     "#40004B",
     "#752982",
     "#9970AB",
     "#C1A4CE",
     "#E7D4E8",
     "#F6F7F6",
     "#D9F0D3",
     "#A5DA9F",
     "#5AAE61",
     "#1A7736",
     "#00441B"
    ]
   ],
   [
    "PuOr",
    [
     "#7F3B08",
     "#B25706",
     "#E08214",
     "#FCB761",
     "#FEE0B6",
     "#F6F6F7",
     "#D8DAEB",
     "#B1AAD1",
     "#8073AC",
     "#532687",
     "#2D004B"
    ]
   ],
   [
    "RdGy",
    [
     "#67001F",
     "#B1182B",
     "#D6604D",
     "#F3A481",
     "#FDDBC7",
     "#FEFEFE",
     "#E0E0E0",
     "#B9B9B9",
     "#878787",
     "#4C4C4C",
     "#1A1A1A"
    ]
   ]
  ],
  "单色渐变": [
   [
    "Blues",
    [
     "#F7FBFF",
     "#E3EEF9",
     "#D0E1F2",
     "#B7D4EA",
     "#94C4DF",
     "#6AAED6",
     "#4A98C9",
     "#2E7EBC",
     "#1764AB",
     "#084A91",
     "#08306B"
    ]
   ],
   [
    "PuBu",
    [
     "#FFF7FB",
     "#F0EAF4",
     "#DBDAEB",
     "#C0C9E2",
     "#9CB9D9",
     "#73A9CF",
     "#4295C3",
     "#187CB6",
     "#0567A2",
     "#045382",
     "#023858"
    ]
   ],
   [
    "PuBuGn",
    [
     "#FFF7FB",
     "#F0E7F2",
     "#DBD8EA",
     "#C0C9E2",
     "#99B9D9",
     "#66A9CF",
     "#4095C3",
     "#16879F",
     "#027976",
     "#016451",
     "#014636"
    ]
   ],
   [
    "BuPu",
    [
     "#F7FCFD",
     "#E5EFF6",
     "#CCDDEC",
     "#B2CAE1",
     "#9AB4D6",
     "#8C95C6",
     "#8C74B5",
     "#8A51A5",
     "#852D90",
     "#760C71",
     "#4D004B"
    ]
   ],
   [
    "Purples",
    [
     "#FCFBFD",
     "#F2F0F7",
     "#E2E2EF",
     "#CECFE5",
     "#B6B6D8",
     "#9E9AC8",
     "#8683BD",
     "#7262AC",
     "#61409B",
     "#4F1F8B",
     "#3F007D"
    ]
   ],
   [
    "RdPu",
    [
     "#FFF7F3",
     "#FDE5E2",
     "#FCD0CC",
     "#FBB6BC",
     "#F994B1",
     "#F767A1",
     "#E23E99",
     "#C01588",
     "#99017B",
     "#6F0174",
     "#49006A"
    ]
   ],
   [
    "PuRd",
    [
     "#F7F4F9",
     "#EAE5F1",
     "#DCC9E2",
     "#D0ABD3",
     "#CD8BC2",
     "#DF64AF",
     "#E53592",
     "#D81B6A",
     "#B80B4E",
     "#8D003B",
     "#67001F"
    ]
   ],
   [
    "Greens",
    [
     "#F7FCF5",
     "#E9F7E5",
     "#D3EECD",
     "#B8E3B2",
     "#98D594",
     "#73C476",
     "#4BB062",
     "#2F974E",
     "#157F3B",
     "#006428",
     "#00441B"
    ]
   ],
   [
    "BuGn",
    [
     "#F7FCFD",
     "#E9F7FA",
     "#D6F0EE",
     "#B8E4DB",
     "#8FD4C2",
     "#65C2A3",
     "#48B27F",
     "#2F9858",
     "#157F3B",
     "#006428",
     "#00441B"
    ]
   ],
   [
    "GnBu",
    [
     "#F7FCF0",
     "#E5F5E0",
     "#D4EECE",
     "#BEE6BF",
     "#9FDAB8",
     "#7ACCC4",
     "#57B8D0",
     "#389BC6",
     "#1D7EB7",
     "#085FA3",
     "#084081"
    ]
   ],
   [
    "YlGnBu",
    [
     "#FFFFD9",
     "#F1FABA",
     "#D6EFB3",
     "#ABDEB7",
     "#73C8BD",
     "#40B5C4",
     "#2498C1",
     "#2072B1",
     "#234DA0",
     "#1F2F87",
     "#081D58"
    ]
   ],
   [
    "YlGn",
    [
     "#FFFFE5",
     "#F9FDC2",
     "#E5F5AC",
     "#C8E99B",
     "#A2D88A",
     "#77C679",
     "#4CB063",
     "#2F934D",
     "#15793E",
     "#006034",
     "#004529"
    ]
   ],
   [
    "Oranges",
    [
     "#FFF5EB",
     "#FEE9D4",
     "#FDD9B4",
     "#FDC38D",
     "#FDA762",
     "#FD8C3B",
     "#F3701B",
     "#E25508",
     "#C54102",
     "#9E3303",
     "#7F2704"
    ]
   ],
   [
    "YlOrBr",
    [
     "#FFFFE5",
     "#FFF9C5",
     "#FEEBA2",
     "#FED778",
     "#FEBB47",
     "#FE9829",
     "#F07818",
     "#D85A09",
     "#B84203",
     "#8E3104",
     "#662506"
    ]
   ],
   [
    "OrRd",
    [
     "#FFF7EC",
     "#FEEBD0",
     "#FDDCAF",
     "#FDCA94",
     "#FDB27B",
     "#FC8C59",
     "#F26D4B",
     "#E0442F",
     "#C91D13",
     "#A80000",
     "#7F0000"
    ]
   ],
   [
    "YlOrRd",
    [
     "#FFFFCC",
     "#FFF1A9",
     "#FEE187",
     "#FECA66",
     "#FEAB49",
     "#FD8C3C",
     "#FC5B2E",
     "#ED2E21",
     "#D41020",
     "#B00026",
     "#800026"
    ]
   ],
   [
    "Reds",
    [
     "#FFF5F0",
     "#FEE5D8",
     "#FDCAB5",
     "#FCAB8F",
     "#FC8A6A",
     "#FB694A",
     "#F14432",
     "#D92523",
     "#BC141A",
     "#980C13",
     "#67000D"
    ]
   ],
   [
    "Greys",
    [
     "#FFFFFF",
     "#F3F3F3",
     "#E2E2E2",
     "#CECECE",
     "#B5B5B5",
     "#959595",
     "#7A7A7A",
     "#5F5F5F",
     "#404040",
     "#1D1D1D",
     "#000000"
    ]
   ]
  ],
  "经典/传统": [
   [
    "jet",
    [
     "#000080",
     "#0000F1",
     "#004CFF",
     "#00B0FF",
     "#29FFCE",
     "#7DFF7A",
     "#CEFF29",
     "#FFC400",
     "#FF6800",
     "#F10800",
     "#800000"
    ]
   ],
   [
    "hsv",
    [
     "#FF0000",
     "#FF9400",
     "#D1FF00",
     "#3DFF00",
     "#00FF5C",
     "#00FFF6",
     "#0074FF",
     "#2500FF",
     "#B900FF",
     "#FF00AC",
     "#FF0018"
    ]
   ],
   [
    "rainbow",
    [
     "#8000FF",
     "#4E4DFC",
     "#1996F3",
     "#18CDE4",
     "#4DF3CE",
     "#80FFB4",
     "#B2F396",
     "#E6CD73",
     "#FF964F",
     "#FF4D27",
     "#FF0000"
    ]
   ],
   [
    "gist_rainbow",
    [
     "#FF0029",
     "#FF5E00",
     "#FFEA00",
     "#8DFF00",
     "#00FF00",
     "#00FF8C",
     "#00ECFF",
     "#005EFF",
     "#2A00FF",
     "#B700FF",
     "#FF00BF"
    ]
   ],
   [
    "terrain",
    [
     "#333399",
     "#1276DC",
     "#00B2B2",
     "#31D670",
     "#99EB85",
     "#FEFE98",
     "#CCBE7D",
     "#987B61",
     "#997C76",
     "#CDBFBC",
     "#FFFFFF"
    ]
   ],
   [
    "ocean",
    [
     "#008000",
     "#005A19",
     "#003333",
     "#000E4C",
     "#001A66",
     "#004080",
     "#006699",
     "#1B8DB3",
     "#66B3CC",
     "#B4DAE6",
     "#FFFFFF"
    ]
   ],
   [
    "gist_earth",
    [
     "#000000",
     "#112977",
     "#225E7C",
     "#32827B",
     "#3E915B",
     "#5EA04B",
     "#8EAC56",
     "#B7B65E",
     "#C4A46F",
     "#E1BFB0",
     "#FDFBFB"
    ]
   ],
   [
    "gist_stern",
    [
     "#000000",
     "#C81932",
     "#463366",
     "#4C4C98",
     "#6666CC",
     "#8080FD",
     "#999992",
     "#B3B324",
     "#CCCC3F",
     "#E6E6A1",
     "#FFFFFF"
    ]
   ],
   [
    "gnuplot",
    [
     "#000000",
     "#500093",
     "#7202F3",
     "#8B07F3",
     "#A11096",
     "#B52000",
     "#C63700",
     "#D65800",
     "#E48300",
     "#F2BB00",
     "#FFFF00"
    ]
   ],
   [
    "CMRmap",
    [
     "#000000",
     "#1E1E64",
     "#3D26A6",
     "#6A2BA7",
     "#AD366E",
     "#FF4126",
     "#EB7308",
     "#E6A710",
     "#E6CF42",
     "#EBEB9B",
     "#FFFFFF"
    ]
   ],
   [
    "cubehelix",
    [
     "#000000",
     "#1A142F",
     "#163D4E",
     "#1E6542",
     "#54792F",
     "#A1794A",
     "#D07E93",
     "#CF9DDB",
     "#C1CAF3",
     "#D3EEEF",
     "#FFFFFF"
    ]
   ],
   [
    "brg",
    [
     "#0000FF",
     "#3200CD",
     "#660099",
     "#980067",
     "#CC0033",
     "#FE0100",
     "#CC3300",
     "#986700",
     "#669900",
     "#32CD00",
     "#00FF00"
    ]
   ]
  ],
  "其他常用": [
   [
    "hot",
    [
     "#0B0000",
     "#4C0000",
     "#900000",
     "#D20000",
     "#FF1700",
     "#FF5C00",
     "#FF9D00",
     "#FFE100",
     "#FFFF36",
     "#FFFF9D",
     "#FFFFFF"
    ]
   ],
   [
    "afmhot",
    [
     "#000000",
     "#320000",
     "#660000",
     "#981800",
     "#CC4D00",
     "#FF8001",
     "#FFB233",
     "#FFE667",
     "#FFFF99",
     "#FFFFCD",
     "#FFFFFF"
    ]
   ],
   [
    "copper",
    [
     "#000000",
     "#1F140C",
     "#3F2819",
     "#5E3B26",
     "#7E5033",
     "#9E6440",
     "#BD784C",
     "#DD8C59",
     "#FC9F65",
     "#FFB472",
     "#FFC77F"
    ]
   ],
   [
    "bone",
    [
     "#000000",
     "#16161E",
     "#2D2D3E",
     "#42425D",
     "#595C79",
     "#707B90",
     "#869AA6",
     "#9DB9BC",
     "#B9D2D2",
     "#DDE9E9",
     "#FFFFFF"
    ]
   ],
   [
    "cool",
    [
     "#00FFFF",
     "#19E6FF",
     "#33CCFF",
     "#4CB3FF",
     "#6699FF",
     "#807FFF",
     "#9966FF",
     "#B34CFF",
     "#CC33FF",
     "#E619FF",
     "#FF00FF"
    ]
   ],
   [
    "spring",
    [
     "#FF00FF",
     "#FF19E6",
     "#FF33CC",
     "#FF4CB3",
     "#FF6699",
     "#FF807F",
     "#FF9966",
     "#FFB34C",
     "#FFCC33",
     "#FFE619",
     "#FFFF00"
    ]
   ],
   [
    "summer",
    [
     "#008066",
     "#198C66",
     "#339966",
     "#4CA666",
     "#66B266",
     "#80C066",
     "#99CC66",
     "#B3D966",
     "#CCE666",
     "#E6F266",
     "#FFFF66"
    ]
   ],
   [
    "autumn",
    [
     "#FF0000",
     "#FF1900",
     "#FF3300",
     "#FF4C00",
     "#FF6600",
     "#FF8000",
     "#FF9900",
     "#FFB300",
     "#FFCC00",
     "#FFE600",
     "#FFFF00"
    ]
   ],
   [
    "winter",
    [
     "#0000FF",
     "#0019F2",
     "#0033E6",
     "#004CD9",
     "#0066CC",
     "#0080BF",
     "#0099B2",
     "#00B3A6",
     "#00CC99",
     "#00E68C",
     "#00FF80"
    ]
   ],
   [
    "Wistia",
    [
     "#E4FF7A",
     "#EFF654",
     "#FAED2D",
     "#FFE015",
     "#FFCE0A",
     "#FFBD00",
     "#FFB100",
     "#FFA600",
     "#FE9900",
     "#FD8C00",
     "#FC7F00"
    ]
   ],
   [
    "pink",
    [
     "#1E0000",
     "#684141",
     "#915D5D",
     "#AF7272",
     "#C68B84",
     "#D0AC94",
     "#DAC6A1",
     "#E4DFAE",
     "#EDEDC6",
     "#F7F7E5",
     "#FFFFFF"
    ]
   ],
   [
    "pink_r",
    [
     "#FFFFFF",
     "#F7F7E5",
     "#EDEDC6",
     "#E4DFAE",
     "#DAC6A1",
     "#D0AB93",
     "#C68B84",
     "#AF7272",
     "#915D5D",
     "#684141",
     "#1E0000"
    ]
   ],
   [
    "gray",
    [
     "#000000",
     "#191919",
     "#333333",
     "#4C4C4C",
     "#666666",
     "#808080",
     "#999999",
     "#B3B3B3",
     "#CCCCCC",
     "#E6E6E6",
     "#FFFFFF"
    ]
   ],
   [
    "turbo",
    [
     "#30123B",
     "#4559CB",
     "#3E9BFE",
     "#19D5CD",
     "#46F884",
     "#A4FC3C",
     "#E1DD37",
     "#FEA431",
     "#F05B12",
     "#C32503",
     "#7A0403"
    ]
   ],
   [
    "gist_heat",
    [
     "#000000",
     "#260000",
     "#4D0000",
     "#720000",
     "#990000",
     "#C00100",
     "#E53300",
     "#FF6700",
     "#FF9933",
     "#FFCD9B",
     "#FFFFFF"
    ]
   ]
  ],
  "科学色图（Crameri）": [
   [
    "acton",
    [
     "#260D40",
     "#3B2B5B",
     "#4F4775",
     "#665E8A",
     "#85648E",
     "#A86690",
     "#CA7199",
     "#D892B4",
     "#E2B2CF",
     "#E9D1E7",
     "#F0EAFA"
    ]
   ],
   [
    "actonS",
    [
     "#2E214D",
     "#3E305B",
     "#D484AC",
     "#D7BDD4",
     "#B46896",
     "#D58FB3",
     "#43335F",
     "#D497B9",
     "#A96694",
     "#E0D7E6",
     "#6F5581"
    ]
   ],
   [
    "bam",
    [
     "#2B420E",
     "#5C6827",
     "#8A8B3F",
     "#B7B373",
     "#DFDDC1",
     "#FCF8F7",
     "#EBCBCE",
     "#D6969B",
     "#B06B77",
     "#84465B",
     "#541E3C"
    ]
   ],
   [
    "bamO",
    [
     "#382512",
     "#50461C",
     "#787133",
     "#9F9A58",
     "#CAC7A4",
     "#E3D6D2",
     "#E2B2B6",
     "#CC7A80",
     "#9E5556",
     "#63362E",
     "#382513"
    ]
   ],
   [
    "bamako",
    [
     "#003B47",
     "#0C4240",
     "#1B4C37",
     "#2E582B",
     "#47681C",
     "#637A0A",
     "#818800",
     "#A4940E",
     "#C6AE39",
     "#E5CB75",
     "#FFE5AD"
    ]
   ],
   [
    "bamakoS",
    [
     "#00404C",
     "#73880A",
     "#AB9C18",
     "#EAD06F",
     "#788A07",
     "#184E3F",
     "#2D5C32",
     "#627E13",
     "#0F4844",
     "#1C513D",
     "#D9BF4F"
    ]
   ],
   [
    "batlow",
    [
     "#011959",
     "#0F3C5F",
     "#185562",
     "#30685C",
     "#577647",
     "#828231",
     "#B38E2F",
     "#E19752",
     "#FBA689",
     "#FDB9C2",
     "#FACCFA"
    ]
   ],
   [
    "batlowK",
    [
     "#04050A",
     "#17273B",
     "#304D5D",
     "#47605C",
     "#61704D",
     "#86833C",
     "#B7953C",
     "#E5A160",
     "#F9AC92",
     "#FDBBC5",
     "#FACCFA"
    ]
   ],
   [
    "batlowKS",
    [
     "#04050A",
     "#91883A",
     "#F7AB8D",
     "#233B51",
     "#2E4A5C",
     "#101621",
     "#978A39",
     "#9B8B38",
     "#142031",
     "#C29840",
     "#FDBAC3"
    ]
   ],
   [
    "batlowO",
    [
     "#918AB3",
     "#596590",
     "#244960",
     "#184741",
     "#355A28",
     "#6B7817",
     "#A99123",
     "#E4A65E",
     "#F3B8A4",
     "#CFB1C4",
     "#938CB4"
    ]
   ],
   [
    "batlowS",
    [
     "#011959",
     "#FCBFD6",
     "#B18D2F",
     "#FDBAC4",
     "#C8913B",
     "#26635F",
     "#051F5A",
     "#4A724E",
     "#0C2E5D",
     "#144D62",
     "#FBA68C"
    ]
   ],
   [
    "batlowW",
    [
     "#011959",
     "#0F3C5F",
     "#175462",
     "#2D685E",
     "#53784C",
     "#7E8737",
     "#B1993A",
     "#DBA76D",
     "#F3B49E",
     "#FFDDDB",
     "#FFFEFE"
    ]
   ],
   [
    "batlowWS",
    [
     "#FFFEFE",
     "#9C9232",
     "#08255B",
     "#0F3B5F",
     "#A49434",
     "#5C7B47",
     "#4F774D",
     "#031C5A",
     "#989032",
     "#B1993A",
     "#F9C0B5"
    ]
   ],
   [
    "berlin",
    [
     "#D5DDFA",
     "#8EACD3",
     "#4F7FB0",
     "#2E577E",
     "#162A3C",
     "#090606",
     "#351C16",
     "#733F31",
     "#9A6960",
     "#C39794",
     "#F7D0D5"
    ]
   ],
   [
    "bilbao",
    [
     "#4C0001",
     "#702126",
     "#8E3F46",
     "#9E5A55",
     "#A46F5A",
     "#A9825E",
     "#AE9663",
     "#B9AF82",
     "#C4C0AC",
     "#D6D5D3",
     "#FFFFFF"
    ]
   ],
   [
    "bilbaoS",
    [
     "#F8F8F8",
     "#BAB08D",
     "#97524C",
     "#A77E62",
     "#B29E75",
     "#A88163",
     "#E9E9E8",
     "#5D1214",
     "#AD916B",
     "#F6F6F6",
     "#C9C6BA"
    ]
   ],
   [
    "broc",
    [
     "#402911",
     "#655228",
     "#8A7A3E",
     "#B1A461",
     "#D9D3B1",
     "#F7FAF7",
     "#BEE7EB",
     "#56C0C9",
     "#2D919D",
     "#186775",
     "#033C4D"
    ]
   ],
   [
    "brocO",
    [
     "#343530",
     "#534021",
     "#7E6C37",
     "#A79957",
     "#D5CDA8",
     "#E9F3EE",
     "#9FDBE0",
     "#3FA7B1",
     "#227986",
     "#1C4A56",
     "#343531"
    ]
   ],
   [
    "buda",
    [
     "#B302B3",
     "#B93993",
     "#CB4C81",
     "#DA5C72",
     "#E86B64",
     "#EE805D",
     "#ED975F",
     "#EBAC61",
     "#E9C163",
     "#E7DA65",
     "#FFFF66"
    ]
   ],
   [
    "budaS",
    [
     "#B301B3",
     "#D8AF74",
     "#E1D46B",
     "#D39A79",
     "#EAE767",
     "#BD528F",
     "#D7AC75",
     "#BA4992",
     "#E3DA69",
     "#CC8080",
     "#D29879"
    ]
   ],
   [
    "bukavu",
    [
     "#1C152B",
     "#2E2892",
     "#1569D9",
     "#19A5EC",
     "#3EDBE7",
     "#002321",
     "#044312",
     "#516D09",
     "#9A8A34",
     "#DCB68C",
     "#F2E8E7"
    ]
   ],
   [
    "cork",
    [
     "#002133",
     "#095265",
     "#138497",
     "#24B8CB",
     "#B0EAF0",
     "#F7FCF7",
     "#DBE7B6",
     "#A0C042",
     "#698D11",
     "#3F5E08",
     "#132E00"
    ]
   ],
   [
    "corkO",
    [
     "#162D20",
     "#0D3E4B",
     "#0F7083",
     "#239EB1",
     "#8CD1DB",
     "#D3DFD4",
     "#C1D091",
     "#85A62D",
     "#57790E",
     "#2D4A0B",
     "#162E1F"
    ]
   ],
   [
    "davos",
    [
     "#070717",
     "#18203C",
     "#2F3D67",
     "#4B5A84",
     "#66748F",
     "#78848D",
     "#879187",
     "#9FA485",
     "#C5C498",
     "#ECE9CA",
     "#FDFCF5"
    ]
   ],
   [
    "davosS",
    [
     "#00054A",
     "#9AAE88",
     "#FAFAE8",
     "#C1CC98",
     "#23498B",
     "#ABBB8C",
     "#17367A",
     "#2B5693",
     "#335F98",
     "#0F286D",
     "#B6C391"
    ]
   ],
   [
    "delphi",
    [
     "#1E272E",
     "#425058",
     "#637680",
     "#899AA3",
     "#BFC8CD",
     "#F2F1E9",
     "#D0C9A9",
     "#AA9F64",
     "#867A38",
     "#5F5620",
     "#352F06"
    ]
   ],
   [
    "devon",
    [
     "#121E19",
     "#1F3138",
     "#2F465C",
     "#425683",
     "#6168AE",
     "#8976B8",
     "#AF83BE",
     "#CDA1CD",
     "#E0C4E0",
     "#F1E5F1",
     "#FFFFFF"
    ]
   ],
   [
    "devonS",
    [
     "#2C1A4C",
     "#9599E5",
     "#3669AD",
     "#E6E4FA",
     "#2D609C",
     "#2B2558",
     "#275388",
     "#3468AA",
     "#386AB0",
     "#B5AFF0",
     "#CBC6F4"
    ]
   ],
   [
    "fes",
    [
     "#021F2D",
     "#1C4A71",
     "#327AAA",
     "#5FA5BF",
     "#94D5D1",
     "#1C1816",
     "#41403A",
     "#666860",
     "#878B85",
     "#B2B7B5",
     "#EAECEE"
    ]
   ],
   [
    "glasgow",
    [
     "#310136",
     "#431024",
     "#531F15",
     "#62360E",
     "#6A5318",
     "#717137",
     "#768A64",
     "#7EA397",
     "#98B8C2",
     "#BDC9E1",
     "#E9DAFF"
    ]
   ],
   [
    "glasgowS",
    [
     "#361338",
     "#687D4C",
     "#735905",
     "#609079",
     "#659F9D",
     "#C2C9ED",
     "#725E0A",
     "#6A7940",
     "#65855F",
     "#6CA5A8",
     "#5F9585"
    ]
   ],
   [
    "grayC",
    [
     "#000000",
     "#202020",
     "#383838",
     "#4E4E4E",
     "#636363",
     "#777777",
     "#8B8B8B",
     "#A3A3A3",
     "#BDBDBD",
     "#DCDCDC",
     "#FFFFFF"
    ]
   ],
   [
    "grayCS",
    [
     "#F9F9F9",
     "#C6C6C6",
     "#E0E0E0",
     "#363636",
     "#D2D2D2",
     "#828282",
     "#131313",
     "#A4A4A4",
     "#D0D0D0",
     "#EBEBEB",
     "#787878"
    ]
   ],
   [
    "hawaii",
    [
     "#8A0079",
     "#98335D",
     "#9F4B4A",
     "#A5603D",
     "#AB7832",
     "#B0962D",
     "#AFB93F",
     "#9FDA77",
     "#8BE9B7",
     "#93EAE3",
     "#AEE6FC"
    ]
   ],
   [
    "hawaiiS",
    [
     "#8C0273",
     "#96AA2B",
     "#73ECE2",
     "#93364F",
     "#5FE1B9",
     "#93AF32",
     "#902160",
     "#9B6C2A",
     "#6FEBDE",
     "#82EFEB",
     "#81C45D"
    ]
   ],
   [
    "imola",
    [
     "#1A33B3",
     "#2951A4",
     "#316A99",
     "#2C7B98",
     "#268D97",
     "#20A095",
     "#22B692",
     "#55C982",
     "#8EDA71",
     "#C7EC66",
     "#FFFF66"
    ]
   ],
   [
    "imolaS",
    [
     "#1A33B3",
     "#61937B",
     "#88BB71",
     "#99CC6D",
     "#A9D96A",
     "#2951A4",
     "#2C56A1",
     "#B2E068",
     "#93C66E",
     "#3D6F90",
     "#588A7D"
    ]
   ],
   [
    "lajolla",
    [
     "#191900",
     "#30210D",
     "#512D1E",
     "#7D3B35",
     "#B34947",
     "#D9604E",
     "#E38050",
     "#EA9E53",
     "#F0BD57",
     "#F9E384",
     "#FFFECB"
    ]
   ],
   [
    "lajollaS",
    [
     "#FFFFCC",
     "#FDF5AF",
     "#EBA454",
     "#C5574A",
     "#F6D36F",
     "#5C3124",
     "#EEB357",
     "#EBA254",
     "#E17D50",
     "#EA9D53",
     "#F7DA79"
    ]
   ],
   [
    "lapaz",
    [
     "#1F0B57",
     "#243278",
     "#285591",
     "#2C729E",
     "#378BA2",
     "#549F9D",
     "#7CAA8F",
     "#A5AF81",
     "#CFBD8B",
     "#F4DABF",
     "#FFF1F0"
    ]
   ],
   [
    "lapazS",
    [
     "#1A0C64",
     "#7097A0",
     "#1D176B",
     "#A8A895",
     "#4075A1",
     "#5789A4",
     "#315E99",
     "#4D81A3",
     "#F8E0D4",
     "#32609A",
     "#CEB99F"
    ]
   ],
   [
    "lipari",
    [
     "#031326",
     "#0F3455",
     "#3C5478",
     "#615E78",
     "#806070",
     "#A56267",
     "#CF695E",
     "#E98868",
     "#E6AA7F",
     "#EACDA5",
     "#FDF5DA"
    ]
   ],
   [
    "lipariS",
    [
     "#031326",
     "#E88265",
     "#E5B88C",
     "#97616A",
     "#E89E77",
     "#E9C99F",
     "#DE725F",
     "#DB705F",
     "#E47A61",
     "#E07460",
     "#5A5D7A"
    ]
   ],
   [
    "lisbon",
    [
     "#AA9C51",
     "#8A793D",
     "#6B572B",
     "#4B3518",
     "#25180A",
     "#010608",
     "#02242E",
     "#0B4B5B",
     "#1C6F7D",
     "#2E929E",
     "#42BBC4"
    ]
   ],
   [
    "managua",
    [
     "#FFCF67",
     "#E09F57",
     "#C17449",
     "#A0513E",
     "#773339",
     "#572949",
     "#4C3D73",
     "#5163A2",
     "#5F89C3",
     "#6FB6E2",
     "#81E7FF"
    ]
   ],
   [
    "navia",
    [
     "#031327",
     "#063058",
     "#105185",
     "#236C91",
     "#327C89",
     "#418A80",
     "#549B75",
     "#71B469",
     "#A7D278",
     "#DDE7AE",
     "#FCF4D9"
    ]
   ],
   [
    "naviaS",
    [
     "#031327",
     "#052546",
     "#062F56",
     "#78B968",
     "#28718F",
     "#448D7E",
     "#236C91",
     "#E8EBBC",
     "#F6F2D0",
     "#DCE7AC",
     "#83C068"
    ]
   ],
   [
    "nuuk",
    [
     "#1A495F",
     "#355C6F",
     "#506D7D",
     "#687880",
     "#7D8182",
     "#8D8D85",
     "#9C9C88",
     "#AFAE8D",
     "#C4C292",
     "#DEDC9B",
     "#F9F8BE"
    ]
   ],
   [
    "nuukS",
    [
     "#05598C",
     "#BCBB8B",
     "#BFBF88",
     "#497183",
     "#C1C187",
     "#AAAC96",
     "#BABA8D",
     "#CECE83",
     "#2B6383",
     "#6B848C",
     "#F0F09E"
    ]
   ],
   [
    "oleron",
    [
     "#121B3F",
     "#394576",
     "#616EA1",
     "#8894C7",
     "#BBC8F4",
     "#0E2A01",
     "#444E00",
     "#7F7422",
     "#B5985C",
     "#F3CEA3",
     "#FCFCE4"
    ]
   ],
   [
    "oslo",
    [
     "#010203",
     "#0E1C2A",
     "#133757",
     "#195387",
     "#296FB7",
     "#5A89CD",
     "#8A9CC9",
     "#ACA6C2",
     "#CEB7C4",
     "#F0DDDE",
     "#FFFEFE"
    ]
   ],
   [
    "osloS",
    [
     "#030609",
     "#E0E1E4",
     "#7091C9",
     "#215081",
     "#122F4B",
     "#3B6BAB",
     "#2A5B93",
     "#A2B0CA",
     "#D7D9DD",
     "#235285",
     "#0D1B29"
    ]
   ],
   [
    "roma",
    [
     "#7E1700",
     "#974D13",
     "#AC7726",
     "#C1A343",
     "#D2D484",
     "#C0EAC3",
     "#89DAD7",
     "#4BB2CE",
     "#2D88BE",
     "#1E5FAC",
     "#033198"
    ]
   ],
   [
    "romaO",
    [
     "#6C2B50",
     "#812C24",
     "#9D591A",
     "#B68D2E",
     "#D5D16A",
     "#CDF4CE",
     "#6EDADD",
     "#319FC7",
     "#206BB1",
     "#443C88",
     "#6B2B52"
    ]
   ],
   [
    "ston",
    [
     "#CED5D9",
     "#9AA3AA",
     "#707B84",
     "#4C5863",
     "#262F37",
     "#080804",
     "#272307",
     "#51491E",
     "#786E3C",
     "#A09359",
     "#D1C17E"
    ]
   ],
   [
    "tofino",
    [
     "#CDEEFF",
     "#5ACFE2",
     "#1095A5",
     "#0B6671",
     "#053136",
     "#070D05",
     "#232D06",
     "#4A5E0B",
     "#6D8C11",
     "#9CC540",
     "#D0FFB1"
    ]
   ],
   [
    "tokyo",
    [
     "#1C0E34",
     "#461E42",
     "#653A4D",
     "#6E5151",
     "#716152",
     "#747053",
     "#788555",
     "#7FA45D",
     "#95CB78",
     "#C7F0B2",
     "#EFFCDD"
    ]
   ],
   [
    "tokyoS",
    [
     "#1A0E34",
     "#63335F",
     "#9CBD95",
     "#572B58",
     "#D7F3BD",
     "#512754",
     "#A5CB9C",
     "#703F68",
     "#74446B",
     "#CCEDB6",
     "#835B77"
    ]
   ],
   [
    "turku",
    [
     "#040407",
     "#1E1F2C",
     "#3A3E4B",
     "#4D5456",
     "#5E675A",
     "#747D5E",
     "#939567",
     "#BAA776",
     "#D8AF8A",
     "#F0C2B2",
     "#FEE2E0"
    ]
   ],
   [
    "turkuS",
    [
     "#070707",
     "#D6A780",
     "#646447",
     "#B8A06D",
     "#F9BFB7",
     "#484839",
     "#F5B8AD",
     "#9D9360",
     "#6F6E4B",
     "#E3AA8E",
     "#464638"
    ]
   ],
   [
    "vanimo",
    [
     "#9E9947",
     "#727A2E",
     "#455A15",
     "#1D3701",
     "#0E1A00",
     "#030201",
     "#1E0B16",
     "#4A1A34",
     "#7C3850",
     "#AB5667",
     "#D8737D"
    ]
   ],
   [
    "vik",
    [
     "#020A27",
     "#243C5B",
     "#426B8A",
     "#6996B1",
     "#B0C8D6",
     "#F7F5F4",
     "#DABFB1",
     "#BB876D",
     "#925D48",
     "#5D3028",
     "#270408"
    ]
   ],
   [
    "vikO",
    [
     "#3D2330",
     "#2A324C",
     "#295A7A",
     "#4486A5",
     "#87B7CC",
     "#D0D7D8",
     "#E3C5B5",
     "#CC8D6F",
     "#A25D43",
     "#6B352C",
     "#3E232F"
    ]
   ]
  ],
  "海洋与地理（cmocean）": [
   [
    "Algae",
    [
     "#D7F9D0",
     "#B7E3AC",
     "#96CD8A",
     "#72BA6C",
     "#44A956",
     "#139450",
     "#097D4A",
     "#156641",
     "#1A5134",
     "#183925",
     "#122414"
    ]
   ],
   [
    "Amp",
    [
     "#F1EDEC",
     "#E5CFC9",
     "#DCB1A3",
     "#D3947F",
     "#CA775C",
     "#C0583B",
     "#B33827",
     "#9D1A26",
     "#7F0E29",
     "#5D0E20",
     "#3C0912"
    ]
   ],
   [
    "Deep",
    [
     "#FDFECC",
     "#CAEBB2",
     "#91D8A4",
     "#67C2A4",
     "#52A8A3",
     "#488E9D",
     "#417598",
     "#3E5B92",
     "#41417B",
     "#382D51",
     "#281A2C"
    ]
   ],
   [
    "Dense",
    [
     "#E6F1F1",
     "#BCDCE5",
     "#96C5E2",
     "#7CADE4",
     "#7490E3",
     "#7771D5",
     "#7954BB",
     "#733A98",
     "#682470",
     "#531546",
     "#360E24"
    ]
   ],
   [
    "cmocean · Gray",
    [
     "#000000",
     "#131212",
     "#2B2B2B",
     "#434242",
     "#595958",
     "#717170",
     "#8A8989",
     "#A4A4A3",
     "#BFBFBE",
     "#DEDEDD",
     "#FFFFFD"
    ]
   ],
   [
    "Haline",
    [
     "#2A186C",
     "#2729A0",
     "#0E4E97",
     "#19678C",
     "#2C7D89",
     "#3C9387",
     "#4BAA81",
     "#65C171",
     "#94D35F",
     "#D0E06D",
     "#FDEF9A"
    ]
   ],
   [
    "Ice",
    [
     "#040613",
     "#1B1A37",
     "#302F60",
     "#3D4489",
     "#3E5DA8",
     "#437BB7",
     "#5296C1",
     "#6AB1CB",
     "#8DCBD6",
     "#BDE4E7",
     "#EAFDFD"
    ]
   ],
   [
    "Matter",
    [
     "#FEEDB0",
     "#FACB8F",
     "#F6A773",
     "#EE845D",
     "#E26254",
     "#CE4356",
     "#B32E5F",
     "#942063",
     "#721A60",
     "#501652",
     "#2F0F3E"
    ]
   ],
   [
    "Oxy",
    [
     "#400505",
     "#6A060E",
     "#5C4243",
     "#676766",
     "#807F7F",
     "#9B9B9A",
     "#B7B6B5",
     "#D5D5D4",
     "#F0F2CF",
     "#E7D62C",
     "#DDAF19"
    ]
   ],
   [
    "Phase",
    [
     "#A8780D",
     "#C85E37",
     "#DB3C6F",
     "#D729B9",
     "#B54BEB",
     "#7D72EF",
     "#3B8BCA",
     "#169597",
     "#1B9A5E",
     "#708E16",
     "#A8780D"
    ]
   ],
   [
    "Solar",
    [
     "#331418",
     "#531D21",
     "#732724",
     "#8E351E",
     "#A44A17",
     "#B66513",
     "#C38015",
     "#CF9C1D",
     "#D8BA2A",
     "#DEDB3A",
     "#E1FD4B"
    ]
   ],
   [
    "Speed",
    [
     "#FFFDCD",
     "#EEDF97",
     "#D8C55F",
     "#B8B12F",
     "#8EA20C",
     "#5F920C",
     "#32801F",
     "#106B2A",
     "#10532C",
     "#193B23",
     "#172313"
    ]
   ],
   [
    "Tempo",
    [
     "#FFF6F4",
     "#DCDFD0",
     "#B5CAAF",
     "#8DB897",
     "#5EA886",
     "#2C937F",
     "#127D79",
     "#17656F",
     "#1C4D60",
     "#1A3552",
     "#151D44"
    ]
   ],
   [
    "Thermal",
    [
     "#042333",
     "#10316A",
     "#40359D",
     "#684496",
     "#8B528D",
     "#B15F82",
     "#D56C6B",
     "#F1834E",
     "#FBA53D",
     "#F7D046",
     "#E8FA5B"
    ]
   ],
   [
    "Turbid",
    [
     "#E9F6AB",
     "#DBD987",
     "#CFBB65",
     "#C3A04E",
     "#B58740",
     "#A1703B",
     "#8A5D3A",
     "#704D36",
     "#563E30",
     "#3B2F26",
     "#221F1B"
    ]
   ],
   [
    "Balance",
    [
     "#181C43",
     "#283E97",
     "#1B70BC",
     "#5B9CBB",
     "#A9C2CB",
     "#E6DFDF",
     "#DBB1A3",
     "#CA775C",
     "#B33928",
     "#7E0E28",
     "#3C0912"
    ]
   ],
   [
    "Curl",
    [
     "#151D44",
     "#1C4D60",
     "#147E79",
     "#5BA687",
     "#B5CBB0",
     "#F2E8E0",
     "#E6B7A3",
     "#D2766B",
     "#AF4060",
     "#751A5C",
     "#340D35"
    ]
   ],
   [
    "Delta",
    [
     "#112040",
     "#214394",
     "#2479A4",
     "#4FA6AF",
     "#ABCFC6",
     "#F0EDC7",
     "#D7C661",
     "#8BA110",
     "#35811E",
     "#10532B",
     "#172313"
    ]
   ]
  ],
  "Plotly 扩展色阶": [
   [
    "Aggrnyl",
    [
     "#245668",
     "#186672",
     "#0F787B",
     "#0D897F",
     "#1F9A80",
     "#3AAB7E",
     "#59BB78",
     "#7ACA71",
     "#9DD76A",
     "#C5E463",
     "#EDEF5D"
    ]
   ],
   [
    "Agsunset",
    [
     "#4B2991",
     "#6E2B9B",
     "#922EA1",
     "#B4349E",
     "#D14095",
     "#EA4F88",
     "#F4687D",
     "#F98277",
     "#F79F79",
     "#F2BD8B",
     "#EDD9A3"
    ]
   ],
   [
    "Blackbody",
    [
     "#000000",
     "#5A0000",
     "#B80000",
     "#E62800",
     "#E67E00",
     "#E6D202",
     "#F0E466",
     "#FAF6CE",
     "#ECF4FF",
     "#C5DEFF",
     "#A0C8FF"
    ]
   ],
   [
    "Bluered",
    [
     "#0000FF",
     "#1900E6",
     "#3300CC",
     "#4C00B3",
     "#660099",
     "#80007F",
     "#990066",
     "#B3004C",
     "#CC0033",
     "#E60019",
     "#FF0000"
    ]
   ],
   [
    "Blugrn",
    [
     "#C4E6C3",
     "#A9DAB1",
     "#8ECEA0",
     "#76C194",
     "#60B28B",
     "#4DA284",
     "#3F927E",
     "#338177",
     "#297170",
     "#225F68",
     "#1D4F60"
    ]
   ],
   [
    "Bluyl",
    [
     "#F7FEAE",
     "#D1F0A9",
     "#ABE1A4",
     "#88D1A3",
     "#66BFA1",
     "#45AEA0",
     "#219C9C",
     "#068996",
     "#02778E",
     "#026482",
     "#045275"
    ]
   ],
   [
    "Brwnyl",
    [
     "#EDE5CF",
     "#E5D0B5",
     "#DDBA9C",
     "#D6A48A",
     "#CC8D7B",
     "#C1766F",
     "#B16267",
     "#9E4E5E",
     "#883D56",
     "#6E2D4B",
     "#541F3F"
    ]
   ],
   [
    "Burg",
    [
     "#FFC6C4",
     "#F9B1B4",
     "#F19CA3",
     "#E78896",
     "#DA7489",
     "#CC607D",
     "#B95073",
     "#A64168",
     "#92345C",
     "#7C2950",
     "#672044"
    ]
   ],
   [
    "Burgyl",
    [
     "#FBE6C5",
     "#F7CCAB",
     "#F4B094",
     "#EF9487",
     "#E7807D",
     "#DC7176",
     "#D06270",
     "#BF5369",
     "#A54460",
     "#8A3655",
     "#70284A"
    ]
   ],
   [
    "Darkmint",
    [
     "#D2FBD4",
     "#B8E8C9",
     "#9DD5BE",
     "#84C3B4",
     "#6CAFA9",
     "#559C9E",
     "#458991",
     "#357584",
     "#286377",
     "#1C5168",
     "#123F5A"
    ]
   ],
   [
    "Electric",
    [
     "#000000",
     "#0F0031",
     "#1E0064",
     "#4A0064",
     "#780064",
     "#8C2E31",
     "#A05A00",
     "#C49200",
     "#E6C800",
     "#F3E170",
     "#FFFADC"
    ]
   ],
   [
    "Emrld",
    [
     "#D3F2A3",
     "#B0E89B",
     "#8EDA94",
     "#75C78D",
     "#5FB187",
     "#4B9B82",
     "#32877D",
     "#1D7375",
     "#136069",
     "#0C4F5C",
     "#074050"
    ]
   ],
   [
    "Magenta",
    [
     "#F3CBD3",
     "#EEB7C6",
     "#E7A2BA",
     "#E08FB0",
     "#D57CA6",
     "#CA699D",
     "#BB5894",
     "#AA488A",
     "#973A80",
     "#822D74",
     "#6C2167"
    ]
   ],
   [
    "Mint",
    [
     "#E4F1E1",
     "#C8E3D5",
     "#ABD4C8",
     "#92C5BB",
     "#7AB6AD",
     "#63A6A0",
     "#509693",
     "#3E8685",
     "#2E7778",
     "#1D676B",
     "#0D585F"
    ]
   ],
   [
    "Oryel",
    [
     "#ECDA9A",
     "#EECD8A",
     "#F0BF7A",
     "#F2B26E",
     "#F5A365",
     "#F7945D",
     "#F88559",
     "#F87657",
     "#F76856",
     "#F35A58",
     "#EE4D5A"
    ]
   ],
   [
    "Peach",
    [
     "#FDE0C5",
     "#FBD4B3",
     "#FAC7A1",
     "#F8BA91",
     "#F7AC81",
     "#F59E72",
     "#F38F65",
     "#F17F59",
     "#F06F4F",
     "#ED5D47",
     "#EB4A40"
    ]
   ],
   [
    "Pinkyl",
    [
     "#FEF6B5",
     "#FFE7A5",
     "#FFD896",
     "#FFC889",
     "#FFB780",
     "#FFA679",
     "#FC9577",
     "#F88477",
     "#F37379",
     "#EA627E",
     "#E15383"
    ]
   ],
   [
    "Plotly3",
    [
     "#0508B8",
     "#1F12DC",
     "#4F1AF4",
     "#851CFC",
     "#B71CFD",
     "#DD2CFD",
     "#F44DFE",
     "#FD75FD",
     "#FE99FD",
     "#FEBAFE",
     "#FEC3FE"
    ]
   ],
   [
    "Purp",
    [
     "#F3E0F7",
     "#EAD1F3",
     "#E0C2EF",
     "#D5B4EA",
     "#C7A6E4",
     "#B998DD",
     "#A98BD4",
     "#997ECA",
     "#8871BE",
     "#7564AF",
     "#63589F"
    ]
   ],
   [
    "Purpor",
    [
     "#F9DDDA",
     "#F5C8CD",
     "#EFB2C2",
     "#E89EBB",
     "#DC8BB7",
     "#CE78B3",
     "#BA69AF",
     "#A45BAA",
     "#8B4FA3",
     "#714496",
     "#573B88"
    ]
   ],
   [
    "Redor",
    [
     "#F6D2A9",
     "#F5C299",
     "#F4B28A",
     "#F2A280",
     "#EE9178",
     "#EA8171",
     "#E2726E",
     "#D9636B",
     "#CE5669",
     "#C04A66",
     "#B13F64"
    ]
   ],
   [
    "Sunset",
    [
     "#F3E79B",
     "#F7D28D",
     "#FABD83",
     "#F8A87F",
     "#F39381",
     "#EB7F86",
     "#DA708E",
     "#C46396",
     "#A95C9D",
     "#8457A2",
     "#5C53A5"
    ]
   ],
   [
    "Sunsetdark",
    [
     "#FCDE9C",
     "#FBBC86",
     "#F89A74",
     "#F27E70",
     "#EB656E",
     "#E34F6F",
     "#DF4274",
     "#D53578",
     "#C02979",
     "#A02275",
     "#7C1D6F"
    ]
   ],
   [
    "Teal",
    [
     "#D1EEEA",
     "#B9E3E0",
     "#A1D6D6",
     "#8CC9CC",
     "#79BAC2",
     "#68ABB8",
     "#599BAD",
     "#4B8AA1",
     "#3F7994",
     "#346784",
     "#2A5674"
    ]
   ],
   [
    "Tealgrn",
    [
     "#B0F2BC",
     "#99ECB3",
     "#82E5AB",
     "#6EDEA6",
     "#5CD3A4",
     "#4CC8A3",
     "#40BBA3",
     "#35ACA2",
     "#2E9DA1",
     "#298D9D",
     "#257D98"
    ]
   ],
   [
    "Armyrose",
    [
     "#798234",
     "#929B4F",
     "#ACB56F",
     "#C6CB94",
     "#E2E3BC",
     "#FDFAE4",
     "#F5DBD0",
     "#ECBBBC",
     "#E29CA9",
     "#DA8095",
     "#D46780"
    ]
   ],
   [
    "Earth",
    [
     "#A16928",
     "#B18145",
     "#C29B64",
     "#D1B482",
     "#DFCFA2",
     "#ECEAC2",
     "#CBD6BC",
     "#A8C1B5",
     "#85AEAE",
     "#589AA7",
     "#2887A1"
    ]
   ],
   [
    "Fall",
    [
     "#3D5941",
     "#5F7558",
     "#839270",
     "#A8AF88",
     "#CFCEA3",
     "#F6ECBC",
     "#F1CF9E",
     "#EAB180",
     "#E19464",
     "#D67547",
     "#CA562C"
    ]
   ],
   [
    "Geyser",
    [
     "#008080",
     "#42958C",
     "#7EAB98",
     "#A6C0A4",
     "#CED7B0",
     "#F6ECBC",
     "#F1CF9E",
     "#EAB180",
     "#E19464",
     "#D67547",
     "#CA562C"
    ]
   ],
   [
    "Picnic",
    [
     "#0000FF",
     "#3296FF",
     "#66CCFF",
     "#98CCFF",
     "#CCCCFF",
     "#FFFEFF",
     "#FFCCFF",
     "#FF98FE",
     "#FF66CC",
     "#FF6464",
     "#FF0000"
    ]
   ],
   [
    "Portland",
    [
     "#0C3383",
     "#0B5499",
     "#0A77AF",
     "#3796A1",
     "#95B56C",
     "#F2D238",
     "#F2B838",
     "#F29C38",
     "#ED7833",
     "#E34A28",
     "#D91E1E"
    ]
   ],
   [
    "Tealrose",
    [
     "#009392",
     "#43A19B",
     "#7FB0A5",
     "#A4C1AF",
     "#CBD5BB",
     "#F1E9C8",
     "#EACDB8",
     "#E2AFA8",
     "#DB9399",
     "#D5758B",
     "#D0587E"
    ]
   ],
   [
    "Temps",
    [
     "#009392",
     "#22A58A",
     "#4DB685",
     "#87C586",
     "#BBD48F",
     "#E9E19C",
     "#ECC687",
     "#EDAA77",
     "#E98E73",
     "#DE7276",
     "#CF597E"
    ]
   ],
   [
    "Tropic",
    [
     "#009B9E",
     "#27ABAE",
     "#56BDBE",
     "#92CDCE",
     "#C5DFE0",
     "#F1F0F1",
     "#E9D4E3",
     "#E1B7D4",
     "#D99BC6",
     "#D07CB8",
     "#C75DAB"
    ]
   ],
   [
    "Edge",
    [
     "#313131",
     "#3A0AC1",
     "#2B56FA",
     "#29CDF8",
     "#7FFDFC",
     "#F3F3EF",
     "#FCFD7A",
     "#F9C828",
     "#F9522B",
     "#BD083B",
     "#313131"
    ]
   ],
   [
    "IceFire",
    [
     "#000000",
     "#002D6D",
     "#1260AB",
     "#2D9BC6",
     "#70D3E5",
     "#E2E8CE",
     "#ECBF2E",
     "#D57700",
     "#B12D01",
     "#6B0000",
     "#000000"
    ]
   ],
   [
    "mrybm",
    [
     "#F884F7",
     "#F053A2",
     "#CA2240",
     "#BB3A08",
     "#D07804",
     "#CEAA29",
     "#75927F",
     "#285FCE",
     "#624BF7",
     "#AD73FC",
     "#F884F7"
    ]
   ],
   [
    "mygbm",
    [
     "#EF55F1",
     "#FB9CB4",
     "#FAD965",
     "#D0E71D",
     "#81CC0E",
     "#32AB2A",
     "#3F7D84",
     "#2944D0",
     "#5823F3",
     "#A73DFA",
     "#EF55F1"
    ]
   ]
  ],
  "循环型（首尾相接）": [
   [
    "twilight",
    [
     "#E2D9E2",
     "#A6BFCA",
     "#6D90C0",
     "#5F58B0",
     "#531E7C",
     "#2F1436",
     "#64194B",
     "#9F3C50",
     "#C0755E",
     "#D0B39E",
     "#E2D9E2"
    ]
   ],
   [
    "twilight_shifted",
    [
     "#301437",
     "#541E7E",
     "#5F59B1",
     "#6E91C0",
     "#A7C0CB",
     "#E2D9E2",
     "#D0B29C",
     "#C0745D",
     "#9E3B50",
     "#63184B",
     "#2F1436"
    ]
   ]
  ],
  "seaborn 感知色阶": [
   [
    "rocket",
    [
     "#03051A",
     "#251433",
     "#4C1D4B",
     "#751F58",
     "#A11A5B",
     "#CB1B4F",
     "#E83F3F",
     "#F3714D",
     "#F69C73",
     "#F7C6A6",
     "#FAEBDD"
    ]
   ],
   [
    "mako",
    [
     "#0B0405",
     "#251729",
     "#382A54",
     "#413F80",
     "#395D9C",
     "#357BA3",
     "#3497A9",
     "#3EB4AD",
     "#60CEAC",
     "#A9E1BD",
     "#DEF5E5"
    ]
   ],
   [
    "flare",
    [
     "#EDB081",
     "#EB9872",
     "#E77E63",
     "#E2655C",
     "#D64F5F",
     "#C14168",
     "#AA3A6E",
     "#923371",
     "#7A2E70",
     "#62296A",
     "#4B2362"
    ]
   ],
   [
    "crest",
    [
     "#A5CD90",
     "#89BF91",
     "#6DB290",
     "#57A490",
     "#44948F",
     "#33858D",
     "#24768B",
     "#1C6689",
     "#215584",
     "#28437B",
     "#2C3172"
    ]
   ]
  ]
 },
 "ds": {
  "flatui": {
   "default": [
    "#C0392B",
    "#D35400",
    "#F39C12",
    "#27AE60",
    "#16A085",
    "#2980B9",
    "#8E44AD",
    "#2C3E50",
    "#7F8C8D",
    "#BDC3C7"
   ],
   "flattastic": [
    "#DA4453",
    "#E95546",
    "#F6BA59",
    "#8BC163",
    "#34BC9D",
    "#3BB0D6",
    "#4B8AD6",
    "#977BD5",
    "#D870A9",
    "#E6E9ED",
    "#AAB2BC",
    "#434A53"
   ],
   "aussie": [
    "#F9CA24",
    "#F0932B",
    "#EB4D4B",
    "#6AB04C",
    "#C7ECEE",
    "#22A6B3",
    "#BE2EDD",
    "#4834D4",
    "#130F40",
    "#535C68"
   ]
  },
  "bs5": {
   "blue": [
    "#CFE2FF",
    "#9EC5FE",
    "#6EA8FE",
    "#3D8BFD",
    "#0D6EFD",
    "#0A58CA",
    "#084298",
    "#052C65",
    "#031633"
   ],
   "indigo": [
    "#E0CFFC",
    "#C29FFA",
    "#A370F7",
    "#8540F5",
    "#6610F2",
    "#520DC2",
    "#3D0A91",
    "#290661",
    "#140330"
   ],
   "purple": [
    "#E2D9F3",
    "#C5B3E6",
    "#A98EDA",
    "#8C68CD",
    "#6F42C1",
    "#59359A",
    "#432874",
    "#2C1A4D",
    "#160D27"
   ],
   "pink": [
    "#F7D6E6",
    "#EFADCE",
    "#E685B5",
    "#DE5C9D",
    "#D63384",
    "#AB296A",
    "#801F4F",
    "#561435",
    "#2B0A1A"
   ],
   "red": [
    "#F8D7DA",
    "#F1AEB5",
    "#EA868F",
    "#E35D6A",
    "#DC3545",
    "#B02A37",
    "#842029",
    "#58151C",
    "#2C0B0E"
   ],
   "orange": [
    "#FFE5D0",
    "#FECBA1",
    "#FEB272",
    "#FD9843",
    "#FD7E14",
    "#CA6510",
    "#984C0C",
    "#653208",
    "#331904"
   ],
   "yellow": [
    "#FFF3CD",
    "#FFE69C",
    "#FFDA6A",
    "#FFCD39",
    "#FFC107",
    "#CC9A06",
    "#997404",
    "#664D03",
    "#332701"
   ],
   "green": [
    "#D1E7DD",
    "#A3CFBB",
    "#75B798",
    "#479F76",
    "#198754",
    "#146C43",
    "#0F5132",
    "#0A3622",
    "#051B11"
   ],
   "teal": [
    "#D2F4EA",
    "#A6E9D5",
    "#79DFC1",
    "#4DD4AC",
    "#20C997",
    "#1AA179",
    "#13795B",
    "#0D503C",
    "#06281E"
   ],
   "cyan": [
    "#CFF4FC",
    "#9EEAF9",
    "#6EDFF6",
    "#3DD5F3",
    "#0DCAF0",
    "#0AA2C0",
    "#087990",
    "#055160",
    "#032830"
   ],
   "gray": [
    "#F8F9FA",
    "#E9ECEF",
    "#DEE2E6",
    "#CED4DA",
    "#ADB5BD",
    "#6C757D",
    "#495057",
    "#343A40",
    "#212529"
   ]
  },
  "material": {
   "red": [
    "#FFEBEE",
    "#FFCDD2",
    "#EF9A9A",
    "#E57373",
    "#EF5350",
    "#F44336",
    "#E53935",
    "#D32F2F",
    "#C62828",
    "#B71C1C"
   ],
   "pink": [
    "#FCE4EC",
    "#F8BBD0",
    "#F48FB1",
    "#F06292",
    "#EC407A",
    "#E91E63",
    "#D81B60",
    "#C2185B",
    "#AD1457",
    "#880E4F"
   ],
   "purple": [
    "#F3E5F5",
    "#E1BEE7",
    "#CE93D8",
    "#BA68C8",
    "#AB47BC",
    "#9C27B0",
    "#8E24AA",
    "#7B1FA2",
    "#6A1B9A",
    "#4A148C"
   ],
   "indigo": [
    "#E8EAF6",
    "#C5CAE9",
    "#9FA8DA",
    "#7986CB",
    "#5C6BC0",
    "#3F51B5",
    "#3949AB",
    "#303F9F",
    "#283593",
    "#1A237E"
   ],
   "blue": [
    "#E3F2FD",
    "#BBDEFB",
    "#90CAF9",
    "#64B5F6",
    "#42A5F5",
    "#2196F3",
    "#1E88E5",
    "#1976D2",
    "#1565C0",
    "#0D47A1"
   ],
   "cyan": [
    "#E0F7FA",
    "#B2EBF2",
    "#80DEEA",
    "#4DD0E1",
    "#26C6DA",
    "#00BCD4",
    "#00ACC1",
    "#0097A7",
    "#00838F",
    "#006064"
   ],
   "teal": [
    "#E0F2F1",
    "#B2DFDB",
    "#80CBC4",
    "#4DB6AC",
    "#26A69A",
    "#009688",
    "#00897B",
    "#00796B",
    "#00695C",
    "#004D40"
   ],
   "green": [
    "#E8F5E9",
    "#C8E6C9",
    "#A5D6A7",
    "#81C784",
    "#66BB6A",
    "#4CAF50",
    "#43A047",
    "#388E3C",
    "#2E7D32",
    "#1B5E20"
   ],
   "lime": [
    "#F9FBE7",
    "#F0F4C3",
    "#E6EE9C",
    "#DCE775",
    "#D4E157",
    "#CDDC39",
    "#C0CA33",
    "#AFB42B",
    "#9E9D24",
    "#827717"
   ],
   "yellow": [
    "#FFFDE7",
    "#FFF9C4",
    "#FFF59D",
    "#FFF176",
    "#FFEE58",
    "#FFEB3B",
    "#FDD835",
    "#FBC02D",
    "#F9A825",
    "#F57F17"
   ],
   "amber": [
    "#FFF8E1",
    "#FFECB3",
    "#FFE082",
    "#FFD54F",
    "#FFCA28",
    "#FFC107",
    "#FFB300",
    "#FFA000",
    "#FF8F00",
    "#FF6F00"
   ],
   "orange": [
    "#FFF3E0",
    "#FFE0B2",
    "#FFCC80",
    "#FFB74D",
    "#FFA726",
    "#FF9800",
    "#FB8C00",
    "#F57C00",
    "#EF6C00",
    "#E65100"
   ],
   "brown": [
    "#EFEBE9",
    "#D7CCC8",
    "#BCAAA4",
    "#A1887F",
    "#8D6E63",
    "#795548",
    "#6D4C41",
    "#5D4037",
    "#4E342E",
    "#3E2723"
   ],
   "grey": [
    "#FAFAFA",
    "#F5F5F5",
    "#EEEEEE",
    "#E0E0E0",
    "#BDBDBD",
    "#9E9E9E",
    "#757575",
    "#616161",
    "#424242",
    "#212121"
   ]
  },
  "tw3": {
   "slate": [
    "#F8FAFC",
    "#F1F5F9",
    "#E2E8F0",
    "#CBD5E1",
    "#94A3B8",
    "#64748B",
    "#475569",
    "#334155",
    "#1E293B",
    "#0F172A",
    "#020617"
   ],
   "gray": [
    "#F9FAFB",
    "#F3F4F6",
    "#E5E7EB",
    "#D1D5DB",
    "#9CA3AF",
    "#6B7280",
    "#4B5563",
    "#374151",
    "#1F2937",
    "#111827",
    "#030712"
   ],
   "zinc": [
    "#FAFAFA",
    "#F4F4F5",
    "#E4E4E7",
    "#D4D4D8",
    "#A1A1AA",
    "#71717A",
    "#52525B",
    "#3F3F46",
    "#27272A",
    "#18181B",
    "#09090B"
   ],
   "neutral": [
    "#FAFAFA",
    "#F5F5F5",
    "#E5E5E5",
    "#D4D4D4",
    "#A3A3A3",
    "#737373",
    "#525252",
    "#404040",
    "#262626",
    "#171717",
    "#0A0A0A"
   ],
   "stone": [
    "#FAFAF9",
    "#F5F5F4",
    "#E7E5E4",
    "#D6D3D1",
    "#A8A29E",
    "#78716C",
    "#57534E",
    "#44403C",
    "#292524",
    "#1C1917",
    "#0C0A09"
   ],
   "red": [
    "#FEF2F2",
    "#FEE2E2",
    "#FECACA",
    "#FCA5A5",
    "#F87171",
    "#EF4444",
    "#DC2626",
    "#B91C1C",
    "#991B1B",
    "#7F1D1D",
    "#450A0A"
   ],
   "orange": [
    "#FFF7ED",
    "#FFEDD5",
    "#FED7AA",
    "#FDBA74",
    "#FB923C",
    "#F97316",
    "#EA580C",
    "#C2410C",
    "#9A3412",
    "#7C2D12",
    "#431407"
   ],
   "amber": [
    "#FFFBEB",
    "#FEF3C7",
    "#FDE68A",
    "#FCD34D",
    "#FBBF24",
    "#F59E0B",
    "#D97706",
    "#B45309",
    "#92400E",
    "#78350F",
    "#451A03"
   ],
   "yellow": [
    "#FEFCE8",
    "#FEF9C3",
    "#FEF08A",
    "#FDE047",
    "#FACC15",
    "#EAB308",
    "#CA8A04",
    "#A16207",
    "#854D0E",
    "#713F12",
    "#422006"
   ],
   "lime": [
    "#F7FEE7",
    "#ECFCCB",
    "#D9F99D",
    "#BEF264",
    "#A3E635",
    "#84CC16",
    "#65A30D",
    "#4D7C0F",
    "#3F6212",
    "#365314",
    "#1A2E05"
   ],
   "green": [
    "#F0FDF4",
    "#DCFCE7",
    "#BBF7D0",
    "#86EFAC",
    "#4ADE80",
    "#22C55E",
    "#16A34A",
    "#15803D",
    "#166534",
    "#14532D",
    "#052E16"
   ],
   "emerald": [
    "#ECFDF5",
    "#D1FAE5",
    "#A7F3D0",
    "#6EE7B7",
    "#34D399",
    "#10B981",
    "#059669",
    "#047857",
    "#065F46",
    "#064E3B",
    "#022C22"
   ],
   "teal": [
    "#F0FDFA",
    "#CCFBF1",
    "#99F6E4",
    "#5EEAD4",
    "#2DD4BF",
    "#14B8A6",
    "#0D9488",
    "#0F766E",
    "#115E59",
    "#134E4A",
    "#042F2E"
   ],
   "cyan": [
    "#ECFEFF",
    "#CFFAFE",
    "#A5F3FC",
    "#67E8F9",
    "#22D3EE",
    "#06B6D4",
    "#0891B2",
    "#0E7490",
    "#155E75",
    "#164E63",
    "#083344"
   ],
   "sky": [
    "#F0F9FF",
    "#E0F2FE",
    "#BAE6FD",
    "#7DD3FC",
    "#38BDF8",
    "#0EA5E9",
    "#0284C7",
    "#0369A1",
    "#075985",
    "#0C4A6E",
    "#082F49"
   ],
   "blue": [
    "#EFF6FF",
    "#DBEAFE",
    "#BFDBFE",
    "#93C5FD",
    "#60A5FA",
    "#3B82F6",
    "#2563EB",
    "#1D4ED8",
    "#1E40AF",
    "#1E3A8A",
    "#172554"
   ],
   "indigo": [
    "#EEF2FF",
    "#E0E7FF",
    "#C7D2FE",
    "#A5B4FC",
    "#818CF8",
    "#6366F1",
    "#4F46E5",
    "#4338CA",
    "#3730A3",
    "#312E81",
    "#1E1B4B"
   ],
   "violet": [
    "#F5F3FF",
    "#EDE9FE",
    "#DDD6FE",
    "#C4B5FD",
    "#A78BFA",
    "#8B5CF6",
    "#7C3AED",
    "#6D28D9",
    "#5B21B6",
    "#4C1D95",
    "#2E1065"
   ],
   "purple": [
    "#FAF5FF",
    "#F3E8FF",
    "#E9D5FF",
    "#D8B4FE",
    "#C084FC",
    "#A855F7",
    "#9333EA",
    "#7E22CE",
    "#6B21A8",
    "#581C87",
    "#3B0764"
   ],
   "fuchsia": [
    "#FDF4FF",
    "#FAE8FF",
    "#F5D0FE",
    "#F0ABFC",
    "#E879F9",
    "#D946EF",
    "#C026D3",
    "#A21CAF",
    "#86198F",
    "#701A75",
    "#4A044E"
   ],
   "pink": [
    "#FDF2F8",
    "#FCE7F3",
    "#FBCFE8",
    "#F9A8D4",
    "#F472B6",
    "#EC4899",
    "#DB2777",
    "#BE185D",
    "#9D174D",
    "#831843",
    "#500724"
   ],
   "rose": [
    "#FFF1F2",
    "#FFE4E6",
    "#FECDD3",
    "#FDA4AF",
    "#FB7185",
    "#F43F5E",
    "#E11D48",
    "#BE123C",
    "#9F1239",
    "#881337",
    "#4C0519"
   ]
  }
 },
 "fun": {
  "locuszoom": [
   [
    "0.8to1.0",
    "D43F3A"
   ],
   [
    "0.6to0.8",
    "EEA236"
   ],
   [
    "0.4to0.6",
    "5CB85C"
   ],
   [
    "0.2to0.4",
    "46B8DA"
   ],
   [
    "0.0to0.2",
    "357EBD"
   ],
   [
    "LDRefVar",
    "9632B8"
   ],
   [
    "nodata",
    "B8B8B8"
   ]
  ],
  "uchicago": [
   [
    "Maroon",
    "800000"
   ],
   [
    "DarkGray",
    "767676"
   ],
   [
    "Yellow",
    "FFA319"
   ],
   [
    "LightGreen",
    "8A9045"
   ],
   [
    "Blue",
    "155F83"
   ],
   [
    "Orange",
    "C16622"
   ],
   [
    "Red",
    "8F3931"
   ],
   [
    "DarkGreen",
    "58593F"
   ],
   [
    "Violet",
    "350E20"
   ]
  ],
  "cosmic": [
   [
    "Invasion and Metastasis",
    "2E2A2B"
   ],
   [
    "Escaping Immune Response to Cancer",
    "CF4E9C"
   ],
   [
    "Change of Cellular Energetics",
    "8C57A2"
   ],
   [
    "Cell Replicative Immortality",
    "358DB9"
   ],
   [
    "Suppression of Growth",
    "82581F"
   ],
   [
    "Genome Instability and Mutations",
    "2F509E"
   ],
   [
    "Angiogenesis",
    "E5614C"
   ],
   [
    "Escaping Programmed Cell Death",
    "97A1A7"
   ],
   [
    "Proliferative Signaling",
    "3DA873"
   ],
   [
    "Tumour Promoting Inflammation",
    "DC9445"
   ]
  ],
  "simpsons": [
   [
    "HomerYellow",
    "FED439"
   ],
   [
    "HomerBlue",
    "709AE1"
   ],
   [
    "HomerGrey",
    "8A9197"
   ],
   [
    "HomerBrown",
    "D2AF81"
   ],
   [
    "BartOrange",
    "FD7446"
   ],
   [
    "MargeGreen",
    "D5E4A2"
   ],
   [
    "MargeBlue",
    "197EC0"
   ],
   [
    "LisaOrange",
    "F05C3B"
   ],
   [
    "NedGreen",
    "46732E"
   ],
   [
    "MaggieBlue",
    "71D0F5"
   ],
   [
    "BurnsPurple",
    "370335"
   ],
   [
    "BurnsGreen",
    "075149"
   ],
   [
    "DuffRed",
    "C80813"
   ],
   [
    "KentRed",
    "91331F"
   ],
   [
    "BobGreen",
    "1A9993"
   ],
   [
    "FrinkPink",
    "FD8CC1"
   ]
  ],
  "futurama": [
   [
    "FryOrange",
    "FF6F00"
   ],
   [
    "FryRed",
    "C71000"
   ],
   [
    "FryBlue",
    "008EA0"
   ],
   [
    "LeelaPurple",
    "8A4198"
   ],
   [
    "BenderIron",
    "5A9599"
   ],
   [
    "ZoidbergRed",
    "FF6348"
   ],
   [
    "ZoidbergBlue",
    "84D7E1"
   ],
   [
    "AmyPink",
    "FF95A8"
   ],
   [
    "HermesGreen",
    "3D3B25"
   ],
   [
    "ProfessorBlue",
    "ADE2D0"
   ],
   [
    "ScruffyGreen",
    "1A5354"
   ],
   [
    "LeelaGrey",
    "3F4041"
   ]
  ],
  "rickandmorty": [
   [
    "MortyYellow",
    "FAFD7C"
   ],
   [
    "MortyBrown",
    "82491E"
   ],
   [
    "MortyBlue",
    "24325F"
   ],
   [
    "RickBlue",
    "B7E4F9"
   ],
   [
    "BethRed",
    "FB6467"
   ],
   [
    "JerryGreen",
    "526E2D"
   ],
   [
    "SummerPink",
    "E762D7"
   ],
   [
    "SummerOrange",
    "E89242"
   ],
   [
    "BethYellow",
    "FAE48B"
   ],
   [
    "RickGreen",
    "A6EEE6"
   ],
   [
    "RickBrown",
    "917C5D"
   ],
   [
    "MeeseeksBlue",
    "69C8EC"
   ]
  ],
  "startrek": [
   [
    "Engineering",
    "CC0C00"
   ],
   [
    "Sciences",
    "5C88DA"
   ],
   [
    "Senior",
    "84BD00"
   ],
   [
    "Command",
    "FFCD00"
   ],
   [
    "Teal",
    "7C878E"
   ],
   [
    "Cerulean",
    "00B5E2"
   ],
   [
    "Jade",
    "00AF66"
   ]
  ],
  "tron": [
   [
    "BlackGuard",
    "FF410D"
   ],
   [
    "Sam",
    "6EE2FF"
   ],
   [
    "Clu",
    "F7C530"
   ],
   [
    "Underclass",
    "95CC5E"
   ],
   [
    "KevinFlynn",
    "D0DFE6"
   ],
   [
    "CluFollower",
    "F79D1E"
   ],
   [
    "Underclass2",
    "748AA6"
   ]
  ]
 },
 "comfy": {
  "舒适十色": [
   "#19CAAD",
   "#8CC7B5",
   "#A0EEE1",
   "#BEE7E9",
   "#BEEDC7",
   "#D6D5B7",
   "#D1BA74",
   "#E6CEAC",
   "#ECAD9E",
   "#F4606C"
  ],
  "护眼色": [
   [
    "豆沙绿",
    "#C7EDCC"
   ],
   [
    "杏仁黄",
    "#FAF9DE"
   ],
   [
    "秋叶褐",
    "#FFF2E2"
   ],
   [
    "胭脂红",
    "#FDE6E0"
   ],
   [
    "青草绿",
    "#E3EDCD"
   ],
   [
    "海天蓝",
    "#DCE2F1"
   ],
   [
    "葛巾紫",
    "#E9EBFE"
   ],
   [
    "极光灰",
    "#EAEAEF"
   ],
   [
    "苹果绿",
    "#B7E8BD"
   ]
  ]
 },
 "pals": {
  "期刊色板 · ggsci": {
   "NPG · Nature": {
    "c": [
     "#E64B35",
     "#4DBBD5",
     "#00A087",
     "#3C5488",
     "#F39B7F",
     "#8491B4",
     "#91D1C2",
     "#DC0000",
     "#7E6148",
     "#B09C85"
    ],
    "d": "NPG 期刊图表风格 10 色（ggsci 提炼，非官方标准）：Nature 系常见配色"
   },
   "AAAS · Science": {
    "c": [
     "#3B4992",
     "#EE0000",
     "#008B45",
     "#631879",
     "#008280",
     "#BB0021",
     "#5F559B",
     "#A20056",
     "#808180",
     "#1B1919"
    ],
    "d": "AAAS / Science 期刊图表风格 10 色（ggsci 提炼，非官方标准）：高饱和深色系"
   },
   "NEJM": {
    "c": [
     "#BC3C29",
     "#0072B5",
     "#E18727",
     "#20854E",
     "#7876B1",
     "#6F99AD",
     "#FFDC91",
     "#EE4C97"
    ],
    "d": "NEJM 期刊图表风格 8 色（ggsci 提炼，非官方标准）：常见医学论文配色"
   },
   "Lancet": {
    "c": [
     "#00468B",
     "#ED0000",
     "#42B540",
     "#0099B4",
     "#925E9F",
     "#FDAF91",
     "#AD002A",
     "#ADB6B6",
     "#1B1919"
    ],
    "d": "Lancet 期刊图表风格 9 色（ggsci 提炼，非官方标准）"
   },
   "JAMA": {
    "c": [
     "#374E55",
     "#DF8F44",
     "#00A1D5",
     "#B24745",
     "#79AF97",
     "#6A6599",
     "#80796B"
    ],
    "d": "JAMA 期刊图表风格 7 色（ggsci 提炼，非官方标准）：灰绿基调，柔和"
   },
   "BMJ": {
    "c": [
     "#2A6EBB",
     "#F0AB00",
     "#C50084",
     "#7D5CC6",
     "#E37222",
     "#69BE28",
     "#00B2A9",
     "#CD202C",
     "#747678"
    ],
    "d": "BMJ 期刊图表风格 9 色（ggsci 提炼，非官方标准）"
   },
   "JCO": {
    "c": [
     "#0073C2",
     "#EFC000",
     "#868686",
     "#CD534C",
     "#7AA6DC",
     "#003C67",
     "#8F7700",
     "#3B3B3B",
     "#A73030",
     "#4A6990"
    ],
    "d": "JCO 期刊图表风格 10 色（ggsci 提炼，非官方标准）"
   },
   "Frontiers": {
    "c": [
     "#D51317",
     "#F39200",
     "#EFD500",
     "#95C11F",
     "#007B3D",
     "#31B7BC",
     "#0094CD",
     "#164194",
     "#6F286A",
     "#706F6F"
    ],
    "d": "Frontiers 期刊图表风格 10 色（ggsci 提炼，非官方标准）"
   }
  },
  "ColorBrewer 分类色": {
   "ColorBrewer Set1": {
    "c": [
     "#E41A1C",
     "#377EB8",
     "#4DAF4A",
     "#984EA3",
     "#FF7F00",
     "#FFFF33",
     "#A65628",
     "#F781BF",
     "#999999"
    ],
    "d": "R ColorBrewer 分类色：高区分度定性盘，8 类以内适用"
   },
   "ColorBrewer Set2": {
    "c": [
     "#66C2A5",
     "#FC8D62",
     "#8DA0CB",
     "#E78AC3",
     "#A6D854",
     "#FFD92F",
     "#E5C494",
     "#B3B3B3"
    ],
    "d": "分类图常用的一套：柔和但彼此可分，R 的 ColorBrewer 体系里很受欢迎"
   },
   "ColorBrewer Set3": {
    "c": [
     "#8DD3C7",
     "#FFFFB3",
     "#BEBADA",
     "#FB8072",
     "#80B1D3",
     "#FDB462",
     "#B3DE69",
     "#FCCDE5",
     "#D9D9D9",
     "#BC80BD",
     "#CCEBC5",
     "#FFED6F"
    ],
    "d": "12 色 pastel 分类：类别多时的最后选择，配色偏淡需加描边"
   },
   "ColorBrewer Dark2": {
    "c": [
     "#1B9E77",
     "#D95F02",
     "#7570B3",
     "#E7298A",
     "#66A61E",
     "#E6AB02",
     "#A6761D",
     "#666666"
    ],
    "d": "深色高饱和分类盘：需要颜色在投影上跳出来时用"
   },
   "ColorBrewer Paired": {
    "c": [
     "#A6CEE3",
     "#1F78B4",
     "#B2DF8A",
     "#33A02C",
     "#FB9A99",
     "#E31A1C",
     "#FDBF6F",
     "#FF7F00",
     "#CAB2D6",
     "#6A3D9A",
     "#FFFF99",
     "#B15928"
    ],
    "d": "深浅成对：适合「每个大类下再分两小类」的分组结构"
   },
   "ColorBrewer Accent": {
    "c": [
     "#7FC97F",
     "#BEAED4",
     "#FDC086",
     "#FFFF99",
     "#386CB0",
     "#F0027F",
     "#BF5B17",
     "#666666"
    ],
    "d": "8 色强对比小盘：图例密集但类别不多时辨识度高"
   },
   "ColorBrewer Pastel1": {
    "c": [
     "#FBB4AE",
     "#B3CDE3",
     "#CCEBC5",
     "#DECBE4",
     "#FED9A6",
     "#FFFFCC",
     "#E5D8BD",
     "#FDDAEC",
     "#F2F2F2"
    ],
    "d": "粉彩分类：浅色底 / 儿童向科普图，浅底慎用"
   },
   "ColorBrewer Pastel2": {
    "c": [
     "#B3E2CD",
     "#FDCDAC",
     "#CBD5E8",
     "#F4CAE4",
     "#E6F5C9",
     "#FFF2AE",
     "#F1E2CC",
     "#CCCCCC"
    ],
    "d": "粉彩分类（蓝绿倾向）：比 Pastel1 更冷，海洋/科技主题常用"
   },
   "ColorBrewer Set1 · 3 类": {
    "c": [
     "#E41A1C",
     "#377EB8",
     "#4DAF4A"
    ],
    "d": "ColorBrewer Set1 的 3 类官方离散子集（R 端 brewer.pal(3, \"Set1\") 取的就是这 3 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Set1 · 4 类": {
    "c": [
     "#E41A1C",
     "#377EB8",
     "#4DAF4A",
     "#984EA3"
    ],
    "d": "ColorBrewer Set1 的 4 类官方离散子集（R 端 brewer.pal(4, \"Set1\") 取的就是这 4 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Set1 · 5 类": {
    "c": [
     "#E41A1C",
     "#377EB8",
     "#4DAF4A",
     "#984EA3",
     "#FF7F00"
    ],
    "d": "ColorBrewer Set1 的 5 类官方离散子集（R 端 brewer.pal(5, \"Set1\") 取的就是这 5 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Set1 · 6 类": {
    "c": [
     "#E41A1C",
     "#377EB8",
     "#4DAF4A",
     "#984EA3",
     "#FF7F00",
     "#FFFF33"
    ],
    "d": "ColorBrewer Set1 的 6 类官方离散子集（R 端 brewer.pal(6, \"Set1\") 取的就是这 6 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Set1 · 7 类": {
    "c": [
     "#E41A1C",
     "#377EB8",
     "#4DAF4A",
     "#984EA3",
     "#FF7F00",
     "#FFFF33",
     "#A65628"
    ],
    "d": "ColorBrewer Set1 的 7 类官方离散子集（R 端 brewer.pal(7, \"Set1\") 取的就是这 7 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Set1 · 8 类": {
    "c": [
     "#E41A1C",
     "#377EB8",
     "#4DAF4A",
     "#984EA3",
     "#FF7F00",
     "#FFFF33",
     "#A65628",
     "#F781BF"
    ],
    "d": "ColorBrewer Set1 的 8 类官方离散子集（R 端 brewer.pal(8, \"Set1\") 取的就是这 8 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Set2 · 3 类": {
    "c": [
     "#66C2A5",
     "#FC8D62",
     "#8DA0CB"
    ],
    "d": "ColorBrewer Set2 的 3 类官方离散子集（R 端 brewer.pal(3, \"Set2\") 取的就是这 3 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Set2 · 4 类": {
    "c": [
     "#66C2A5",
     "#FC8D62",
     "#8DA0CB",
     "#E78AC3"
    ],
    "d": "ColorBrewer Set2 的 4 类官方离散子集（R 端 brewer.pal(4, \"Set2\") 取的就是这 4 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Set2 · 5 类": {
    "c": [
     "#66C2A5",
     "#FC8D62",
     "#8DA0CB",
     "#E78AC3",
     "#A6D854"
    ],
    "d": "ColorBrewer Set2 的 5 类官方离散子集（R 端 brewer.pal(5, \"Set2\") 取的就是这 5 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Set2 · 6 类": {
    "c": [
     "#66C2A5",
     "#FC8D62",
     "#8DA0CB",
     "#E78AC3",
     "#A6D854",
     "#FFD92F"
    ],
    "d": "ColorBrewer Set2 的 6 类官方离散子集（R 端 brewer.pal(6, \"Set2\") 取的就是这 6 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Set2 · 7 类": {
    "c": [
     "#66C2A5",
     "#FC8D62",
     "#8DA0CB",
     "#E78AC3",
     "#A6D854",
     "#FFD92F",
     "#E5C494"
    ],
    "d": "ColorBrewer Set2 的 7 类官方离散子集（R 端 brewer.pal(7, \"Set2\") 取的就是这 7 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Set3 · 3 类": {
    "c": [
     "#8DD3C7",
     "#FFFFB3",
     "#BEBADA"
    ],
    "d": "ColorBrewer Set3 的 3 类官方离散子集（R 端 brewer.pal(3, \"Set3\") 取的就是这 3 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Set3 · 4 类": {
    "c": [
     "#8DD3C7",
     "#FFFFB3",
     "#BEBADA",
     "#FB8072"
    ],
    "d": "ColorBrewer Set3 的 4 类官方离散子集（R 端 brewer.pal(4, \"Set3\") 取的就是这 4 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Set3 · 5 类": {
    "c": [
     "#8DD3C7",
     "#FFFFB3",
     "#BEBADA",
     "#FB8072",
     "#80B1D3"
    ],
    "d": "ColorBrewer Set3 的 5 类官方离散子集（R 端 brewer.pal(5, \"Set3\") 取的就是这 5 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Set3 · 6 类": {
    "c": [
     "#8DD3C7",
     "#FFFFB3",
     "#BEBADA",
     "#FB8072",
     "#80B1D3",
     "#FDB462"
    ],
    "d": "ColorBrewer Set3 的 6 类官方离散子集（R 端 brewer.pal(6, \"Set3\") 取的就是这 6 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Set3 · 7 类": {
    "c": [
     "#8DD3C7",
     "#FFFFB3",
     "#BEBADA",
     "#FB8072",
     "#80B1D3",
     "#FDB462",
     "#B3DE69"
    ],
    "d": "ColorBrewer Set3 的 7 类官方离散子集（R 端 brewer.pal(7, \"Set3\") 取的就是这 7 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Set3 · 8 类": {
    "c": [
     "#8DD3C7",
     "#FFFFB3",
     "#BEBADA",
     "#FB8072",
     "#80B1D3",
     "#FDB462",
     "#B3DE69",
     "#FCCDE5"
    ],
    "d": "ColorBrewer Set3 的 8 类官方离散子集（R 端 brewer.pal(8, \"Set3\") 取的就是这 8 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Set3 · 9 类": {
    "c": [
     "#8DD3C7",
     "#FFFFB3",
     "#BEBADA",
     "#FB8072",
     "#80B1D3",
     "#FDB462",
     "#B3DE69",
     "#FCCDE5",
     "#D9D9D9"
    ],
    "d": "ColorBrewer Set3 的 9 类官方离散子集（R 端 brewer.pal(9, \"Set3\") 取的就是这 9 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Set3 · 10 类": {
    "c": [
     "#8DD3C7",
     "#FFFFB3",
     "#BEBADA",
     "#FB8072",
     "#80B1D3",
     "#FDB462",
     "#B3DE69",
     "#FCCDE5",
     "#D9D9D9",
     "#BC80BD"
    ],
    "d": "ColorBrewer Set3 的 10 类官方离散子集（R 端 brewer.pal(10, \"Set3\") 取的就是这 10 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Set3 · 11 类": {
    "c": [
     "#8DD3C7",
     "#FFFFB3",
     "#BEBADA",
     "#FB8072",
     "#80B1D3",
     "#FDB462",
     "#B3DE69",
     "#FCCDE5",
     "#D9D9D9",
     "#BC80BD",
     "#CCEBC5"
    ],
    "d": "ColorBrewer Set3 的 11 类官方离散子集（R 端 brewer.pal(11, \"Set3\") 取的就是这 11 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Dark2 · 3 类": {
    "c": [
     "#1B9E77",
     "#D95F02",
     "#7570B3"
    ],
    "d": "ColorBrewer Dark2 的 3 类官方离散子集（R 端 brewer.pal(3, \"Dark2\") 取的就是这 3 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Dark2 · 4 类": {
    "c": [
     "#1B9E77",
     "#D95F02",
     "#7570B3",
     "#E7298A"
    ],
    "d": "ColorBrewer Dark2 的 4 类官方离散子集（R 端 brewer.pal(4, \"Dark2\") 取的就是这 4 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Dark2 · 5 类": {
    "c": [
     "#1B9E77",
     "#D95F02",
     "#7570B3",
     "#E7298A",
     "#66A61E"
    ],
    "d": "ColorBrewer Dark2 的 5 类官方离散子集（R 端 brewer.pal(5, \"Dark2\") 取的就是这 5 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Dark2 · 6 类": {
    "c": [
     "#1B9E77",
     "#D95F02",
     "#7570B3",
     "#E7298A",
     "#66A61E",
     "#E6AB02"
    ],
    "d": "ColorBrewer Dark2 的 6 类官方离散子集（R 端 brewer.pal(6, \"Dark2\") 取的就是这 6 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Dark2 · 7 类": {
    "c": [
     "#1B9E77",
     "#D95F02",
     "#7570B3",
     "#E7298A",
     "#66A61E",
     "#E6AB02",
     "#A6761D"
    ],
    "d": "ColorBrewer Dark2 的 7 类官方离散子集（R 端 brewer.pal(7, \"Dark2\") 取的就是这 7 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Paired · 3 类": {
    "c": [
     "#A6CEE3",
     "#1F78B4",
     "#B2DF8A"
    ],
    "d": "ColorBrewer Paired 的 3 类官方离散子集（R 端 brewer.pal(3, \"Paired\") 取的就是这 3 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Paired · 4 类": {
    "c": [
     "#A6CEE3",
     "#1F78B4",
     "#B2DF8A",
     "#33A02C"
    ],
    "d": "ColorBrewer Paired 的 4 类官方离散子集（R 端 brewer.pal(4, \"Paired\") 取的就是这 4 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Paired · 5 类": {
    "c": [
     "#A6CEE3",
     "#1F78B4",
     "#B2DF8A",
     "#33A02C",
     "#FB9A99"
    ],
    "d": "ColorBrewer Paired 的 5 类官方离散子集（R 端 brewer.pal(5, \"Paired\") 取的就是这 5 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Paired · 6 类": {
    "c": [
     "#A6CEE3",
     "#1F78B4",
     "#B2DF8A",
     "#33A02C",
     "#FB9A99",
     "#E31A1C"
    ],
    "d": "ColorBrewer Paired 的 6 类官方离散子集（R 端 brewer.pal(6, \"Paired\") 取的就是这 6 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Paired · 7 类": {
    "c": [
     "#A6CEE3",
     "#1F78B4",
     "#B2DF8A",
     "#33A02C",
     "#FB9A99",
     "#E31A1C",
     "#FDBF6F"
    ],
    "d": "ColorBrewer Paired 的 7 类官方离散子集（R 端 brewer.pal(7, \"Paired\") 取的就是这 7 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Paired · 8 类": {
    "c": [
     "#A6CEE3",
     "#1F78B4",
     "#B2DF8A",
     "#33A02C",
     "#FB9A99",
     "#E31A1C",
     "#FDBF6F",
     "#FF7F00"
    ],
    "d": "ColorBrewer Paired 的 8 类官方离散子集（R 端 brewer.pal(8, \"Paired\") 取的就是这 8 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Paired · 9 类": {
    "c": [
     "#A6CEE3",
     "#1F78B4",
     "#B2DF8A",
     "#33A02C",
     "#FB9A99",
     "#E31A1C",
     "#FDBF6F",
     "#FF7F00",
     "#CAB2D6"
    ],
    "d": "ColorBrewer Paired 的 9 类官方离散子集（R 端 brewer.pal(9, \"Paired\") 取的就是这 9 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Paired · 10 类": {
    "c": [
     "#A6CEE3",
     "#1F78B4",
     "#B2DF8A",
     "#33A02C",
     "#FB9A99",
     "#E31A1C",
     "#FDBF6F",
     "#FF7F00",
     "#CAB2D6",
     "#6A3D9A"
    ],
    "d": "ColorBrewer Paired 的 10 类官方离散子集（R 端 brewer.pal(10, \"Paired\") 取的就是这 10 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Paired · 11 类": {
    "c": [
     "#A6CEE3",
     "#1F78B4",
     "#B2DF8A",
     "#33A02C",
     "#FB9A99",
     "#E31A1C",
     "#FDBF6F",
     "#FF7F00",
     "#CAB2D6",
     "#6A3D9A",
     "#FFFF99"
    ],
    "d": "ColorBrewer Paired 的 11 类官方离散子集（R 端 brewer.pal(11, \"Paired\") 取的就是这 11 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Accent · 3 类": {
    "c": [
     "#7FC97F",
     "#BEAED4",
     "#FDC086"
    ],
    "d": "ColorBrewer Accent 的 3 类官方离散子集（R 端 brewer.pal(3, \"Accent\") 取的就是这 3 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Accent · 4 类": {
    "c": [
     "#7FC97F",
     "#BEAED4",
     "#FDC086",
     "#FFFF99"
    ],
    "d": "ColorBrewer Accent 的 4 类官方离散子集（R 端 brewer.pal(4, \"Accent\") 取的就是这 4 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Accent · 5 类": {
    "c": [
     "#7FC97F",
     "#BEAED4",
     "#FDC086",
     "#FFFF99",
     "#386CB0"
    ],
    "d": "ColorBrewer Accent 的 5 类官方离散子集（R 端 brewer.pal(5, \"Accent\") 取的就是这 5 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Accent · 6 类": {
    "c": [
     "#7FC97F",
     "#BEAED4",
     "#FDC086",
     "#FFFF99",
     "#386CB0",
     "#F0027F"
    ],
    "d": "ColorBrewer Accent 的 6 类官方离散子集（R 端 brewer.pal(6, \"Accent\") 取的就是这 6 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Accent · 7 类": {
    "c": [
     "#7FC97F",
     "#BEAED4",
     "#FDC086",
     "#FFFF99",
     "#386CB0",
     "#F0027F",
     "#BF5B17"
    ],
    "d": "ColorBrewer Accent 的 7 类官方离散子集（R 端 brewer.pal(7, \"Accent\") 取的就是这 7 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Pastel1 · 3 类": {
    "c": [
     "#FBB4AE",
     "#B3CDE3",
     "#CCEBC5"
    ],
    "d": "ColorBrewer Pastel1 的 3 类官方离散子集（R 端 brewer.pal(3, \"Pastel1\") 取的就是这 3 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Pastel1 · 4 类": {
    "c": [
     "#FBB4AE",
     "#B3CDE3",
     "#CCEBC5",
     "#DECBE4"
    ],
    "d": "ColorBrewer Pastel1 的 4 类官方离散子集（R 端 brewer.pal(4, \"Pastel1\") 取的就是这 4 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Pastel1 · 5 类": {
    "c": [
     "#FBB4AE",
     "#B3CDE3",
     "#CCEBC5",
     "#DECBE4",
     "#FED9A6"
    ],
    "d": "ColorBrewer Pastel1 的 5 类官方离散子集（R 端 brewer.pal(5, \"Pastel1\") 取的就是这 5 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Pastel1 · 6 类": {
    "c": [
     "#FBB4AE",
     "#B3CDE3",
     "#CCEBC5",
     "#DECBE4",
     "#FED9A6",
     "#FFFFCC"
    ],
    "d": "ColorBrewer Pastel1 的 6 类官方离散子集（R 端 brewer.pal(6, \"Pastel1\") 取的就是这 6 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Pastel1 · 7 类": {
    "c": [
     "#FBB4AE",
     "#B3CDE3",
     "#CCEBC5",
     "#DECBE4",
     "#FED9A6",
     "#FFFFCC",
     "#E5D8BD"
    ],
    "d": "ColorBrewer Pastel1 的 7 类官方离散子集（R 端 brewer.pal(7, \"Pastel1\") 取的就是这 7 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Pastel1 · 8 类": {
    "c": [
     "#FBB4AE",
     "#B3CDE3",
     "#CCEBC5",
     "#DECBE4",
     "#FED9A6",
     "#FFFFCC",
     "#E5D8BD",
     "#FDDAEC"
    ],
    "d": "ColorBrewer Pastel1 的 8 类官方离散子集（R 端 brewer.pal(8, \"Pastel1\") 取的就是这 8 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Pastel2 · 3 类": {
    "c": [
     "#B3E2CD",
     "#FDCDAC",
     "#CBD5E8"
    ],
    "d": "ColorBrewer Pastel2 的 3 类官方离散子集（R 端 brewer.pal(3, \"Pastel2\") 取的就是这 3 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Pastel2 · 4 类": {
    "c": [
     "#B3E2CD",
     "#FDCDAC",
     "#CBD5E8",
     "#F4CAE4"
    ],
    "d": "ColorBrewer Pastel2 的 4 类官方离散子集（R 端 brewer.pal(4, \"Pastel2\") 取的就是这 4 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Pastel2 · 5 类": {
    "c": [
     "#B3E2CD",
     "#FDCDAC",
     "#CBD5E8",
     "#F4CAE4",
     "#E6F5C9"
    ],
    "d": "ColorBrewer Pastel2 的 5 类官方离散子集（R 端 brewer.pal(5, \"Pastel2\") 取的就是这 5 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Pastel2 · 6 类": {
    "c": [
     "#B3E2CD",
     "#FDCDAC",
     "#CBD5E8",
     "#F4CAE4",
     "#E6F5C9",
     "#FFF2AE"
    ],
    "d": "ColorBrewer Pastel2 的 6 类官方离散子集（R 端 brewer.pal(6, \"Pastel2\") 取的就是这 6 个值——定性色板的少类版本是满版的前缀，不做插值）"
   },
   "ColorBrewer Pastel2 · 7 类": {
    "c": [
     "#B3E2CD",
     "#FDCDAC",
     "#CBD5E8",
     "#F4CAE4",
     "#E6F5C9",
     "#FFF2AE",
     "#F1E2CC"
    ],
    "d": "ColorBrewer Pastel2 的 7 类官方离散子集（R 端 brewer.pal(7, \"Pastel2\") 取的就是这 7 个值——定性色板的少类版本是满版的前缀，不做插值）"
   }
  },
  "Paul Tol 系列": {
   "Paul Tol · bright": {
    "c": [
     "#4477AA",
     "#66CCEE",
     "#228833",
     "#CCBB44",
     "#EE6677",
     "#AA3377",
     "#BBBBBB"
    ],
    "d": "SRON Paul Tol 亮色 7 色：天文学/地学论文常用；黄与灰在灰度下接近，黑白打印需叠加线型"
   },
   "Paul Tol · muted": {
    "c": [
     "#332288",
     "#88CCEE",
     "#44AA99",
     "#117733",
     "#999933",
     "#DDCC77",
     "#CC6677",
     "#882255",
     "#AA4499"
    ],
    "d": "低饱和 9 色：多线图不刺眼、长时间阅读友好；曲线建议不超过 8 条，并叠线型"
   },
   "Paul Tol · high-contrast": {
    "c": [
     "#004488",
     "#DDAA33",
     "#BB5566"
    ],
    "d": "3 色极简高对比：只分三组时的稳妥选择，黑白复印后仍能区分"
   },
   "Paul Tol · light": {
    "c": [
     "#77AADD",
     "#99DDFF",
     "#44BB99",
     "#BBCC33",
     "#AAAA00",
     "#EEDD88",
     "#EE8866",
     "#FFAABB",
     "#DDDDDD"
    ],
    "d": "Paul Tol 官方浅色 9 色：专为浅底表格标注设计，也能当定性色盘用"
   },
   "Paul Tol · dark": {
    "c": [
     "#332288",
     "#0055AA",
     "#117733",
     "#882255",
     "#AA4499",
     "#DDCC77",
     "#44AA99",
     "#AA3377",
     "#BBBBBB"
    ],
    "d": "深色 9 色：深底或印刷偏暗的场景（如封面图、幻灯片）"
   },
   "Paul Tol · vibrant": {
    "c": [
     "#EE7733",
     "#0077BB",
     "#33BBEE",
     "#EE3377",
     "#CC3311",
     "#009988",
     "#BBBBBB"
    ],
    "d": "鲜艳 7 色：数据点密集、需要抓眼球的场景"
   }
  },
  "seaborn 系列": {
   "seaborn · deep": {
    "c": [
     "#4C72B0",
     "#DD8452",
     "#55A868",
     "#C44E52",
     "#8172B3",
     "#937860",
     "#DA8BC3",
     "#8C8C8C",
     "#CCB974",
     "#64B5CD"
    ],
    "d": "统计图柔和 10 色：默认深度，论文多系列图最省心"
   },
   "seaborn · muted": {
    "c": [
     "#4878D0",
     "#EE854A",
     "#6ACC64",
     "#D65F5F",
     "#956CB4",
     "#8C613C",
     "#DC7EC0",
     "#797979",
     "#D5BB67",
     "#82C6E2"
    ],
    "d": "更低饱和的 10 色：面积图、堆叠图、大面积填充"
   },
   "seaborn · pastel": {
    "c": [
     "#A1C9F4",
     "#FFB482",
     "#8DE5A1",
     "#FF9F9B",
     "#D0BBFF",
     "#DEBB9B",
     "#FAB0E4",
     "#CFCFCF",
     "#FFFEA3",
     "#B9F2F0"
    ],
    "d": "粉彩 10 色：科普与教学场景"
   },
   "seaborn · bright": {
    "c": [
     "#023EFF",
     "#FF7C00",
     "#1AC938",
     "#E8000B",
     "#8B2BE2",
     "#9F4800",
     "#F14CC1",
     "#A3A3A3",
     "#FFC400",
     "#00D7FF"
    ],
    "d": "高饱和 10 色：远距离观看 / 演示稿"
   },
   "seaborn · dark": {
    "c": [
     "#001C7F",
     "#B1400D",
     "#12711C",
     "#8C0800",
     "#591E71",
     "#592F0D",
     "#A23582",
     "#3C3C3C",
     "#B8850A",
     "#006374"
    ],
    "d": "深色 10 色：深色主题幻灯片"
   },
   "seaborn · colorblind": {
    "c": [
     "#0173B2",
     "#DE8F05",
     "#029E73",
     "#D55E00",
     "#CC78BC",
     "#CA9161",
     "#FBAFE4",
     "#949494",
     "#ECE133",
     "#56B4E9"
    ],
    "d": "seaborn 官方以色觉无障碍为目标的 10 色（Okabe-Ito 扩展）；色对较多时仍需叠加线型/标记"
   },
   "seaborn · husl": {
    "c": [
     "#F77189",
     "#BB9832",
     "#50B131",
     "#36ADA4",
     "#3BA3EC",
     "#E866F4"
    ],
    "d": "husl 均匀取色 6 色：需要临时凑一组好看且均匀的颜色时用"
   },
   "seaborn · deep6": {
    "c": [
     "#4C72B0",
     "#55A868",
     "#C44E52",
     "#8172B3",
     "#CCB974",
     "#64B5CD"
    ],
    "d": "seaborn deep 的 6 色版：3–6 个系列时比 10 色版更清爽"
   },
   "seaborn · muted6": {
    "c": [
     "#4878D0",
     "#6ACC64",
     "#D65F5F",
     "#956CB4",
     "#D5BB67",
     "#82C6E2"
    ],
    "d": "seaborn muted 的 6 色版：面积图 / 堆叠图用低饱和 6 色"
   },
   "seaborn · pastel6": {
    "c": [
     "#A1C9F4",
     "#8DE5A1",
     "#FF9F9B",
     "#D0BBFF",
     "#FFFEA3",
     "#B9F2F0"
    ],
    "d": "seaborn pastel 的 6 色版：科普与教学图"
   },
   "seaborn · bright6": {
    "c": [
     "#023EFF",
     "#1AC938",
     "#E8000B",
     "#8B2BE2",
     "#FFC400",
     "#00D7FF"
    ],
    "d": "seaborn bright 的 6 色版：演示稿远距离观看"
   },
   "seaborn · dark6": {
    "c": [
     "#001C7F",
     "#12711C",
     "#8C0800",
     "#591E71",
     "#B8850A",
     "#006374"
    ],
    "d": "seaborn dark 的 6 色版：深色主题幻灯片"
   },
   "seaborn · colorblind6": {
    "c": [
     "#0173B2",
     "#029E73",
     "#D55E00",
     "#CC78BC",
     "#ECE133",
     "#56B4E9"
    ],
    "d": "seaborn colorblind 的 6 色版：色盲友好且色数少，投稿首选"
   }
  },
  "Tableau 官方色板": {
   "Tableau 色盲安全 10": {
    "c": [
     "#006BA4",
     "#FF800E",
     "#ABABAB",
     "#595959",
     "#5F9ED1",
     "#C85200",
     "#898989",
     "#A2C8EC",
     "#FFBC79",
     "#CFCFCF"
    ],
    "d": "Tableau 官方色盲安全 10 色：蓝橙灰三族各配深浅档，浅色可用于填充"
   },
   "Tableau Light 10": {
    "c": [
     "#AEC7E8",
     "#FFBB78",
     "#98DF8A",
     "#FF9896",
     "#C5B0D5",
     "#C49C94",
     "#F7B6D2",
     "#C7C7C7",
     "#DBDB8D",
     "#9EDAE5"
    ],
    "d": "Tableau Light 10 色：同一组色相的浅明度版本，白底图表里对比最足"
   },
   "Tableau Medium 10": {
    "c": [
     "#729ECE",
     "#FF9E4A",
     "#67BF5C",
     "#ED665D",
     "#AD8BC9",
     "#A8786E",
     "#ED97CA",
     "#A2A2A2",
     "#CDCC5D",
     "#6DCCDA"
    ],
    "d": "Tableau Medium 10 色：中间明度的十色，深浅底都不刺眼，商务报表常用"
   },
   "TrafficLight 9": {
    "c": [
     "#B10318",
     "#DBA13A",
     "#309343",
     "#D82526",
     "#FFC156",
     "#69B764",
     "#F26C64",
     "#FFDD71",
     "#9FCD99"
    ],
    "d": "Tableau TrafficLight 9 色：红黄绿语义盘（交通灯），适合状态类图表；红绿色觉障碍下不可靠，别单独用"
   }
  },
  "CARTO Colors": {
   "CARTO Bold": {
    "c": [
     "#7F3C8D",
     "#11A579",
     "#3969AC",
     "#F2B701",
     "#E73F74",
     "#80BA5A",
     "#E68310",
     "#008695",
     "#CF1C90",
     "#F97B72"
    ],
    "d": "CARTO Bold：饱和度较高，10 色彼此拉得开"
   },
   "CARTO Pastel": {
    "c": [
     "#66C5CC",
     "#F6CF71",
     "#F89C74",
     "#DCB0F2",
     "#87C55F",
     "#9EB9F3",
     "#FE88B1",
     "#C9DB74",
     "#8BE0A4",
     "#B497E7"
    ],
    "d": "CARTO Pastel：浅色柔和，适合大面积填充"
   },
   "CARTO Prism": {
    "c": [
     "#5F4690",
     "#1D6996",
     "#38A6A5",
     "#0F8554",
     "#73AF48",
     "#EDAD08",
     "#E17C05",
     "#CC503E",
     "#94346E",
     "#6F4070"
    ],
    "d": "CARTO Prism：蓝紫主导的沉稳 10 色"
   },
   "CARTO Safe": {
    "c": [
     "#88CCEE",
     "#CC6677",
     "#DDCC77",
     "#117733",
     "#332288",
     "#AA4499",
     "#44AA99",
     "#999933",
     "#882255",
     "#661100"
    ],
    "d": "CARTO Safe：以色觉安全为目标的低饱和 10 色；并非明度等距，灰度打印仍需线型"
   },
   "CARTO Vivid": {
    "c": [
     "#E58606",
     "#5D69B1",
     "#52BCA3",
     "#99C945",
     "#CC61B0",
     "#24796C",
     "#DAA51B",
     "#2F8AC4",
     "#764E9F",
     "#ED645A"
    ],
    "d": "CARTO Vivid：明亮活泼，科普与汇报可用"
   },
   "CARTO Antique": {
    "c": [
     "#855C75",
     "#D9AF6B",
     "#AF6458",
     "#736F4C",
     "#526A83",
     "#625377",
     "#68855C",
     "#9C9C5E",
     "#A06177",
     "#8C785D"
    ],
    "d": "CARTO Antique：复古低饱和 10 色"
   }
  },
  "Plotly 分类色": {
   "Plotly G10": {
    "c": [
     "#3366CC",
     "#DC3912",
     "#FF9900",
     "#109618",
     "#990099",
     "#0099C6",
     "#DD4477",
     "#66AA00",
     "#B82E2E",
     "#316395"
    ],
    "d": "Plotly G10：Google 系 10 色，饱和清爽"
   },
   "Plotly T10": {
    "c": [
     "#4C78A8",
     "#F58518",
     "#E45756",
     "#72B7B2",
     "#54A24B",
     "#EECA3B",
     "#B279A2",
     "#FF9DA6",
     "#9D755D",
     "#BAB0AC"
    ],
    "d": "Plotly T10：Tableau 系柔和 10 色"
   },
   "Plotly Alphabet": {
    "c": [
     "#AA0DFE",
     "#3283FE",
     "#85660D",
     "#782AB6",
     "#565656",
     "#1C8356",
     "#16FF32",
     "#F7E1A0",
     "#E2E2E2",
     "#1CBE4F",
     "#C4451C",
     "#DEA0FD",
     "#FE00FA",
     "#325A9B",
     "#FEAF16",
     "#F8A19F",
     "#90AD1C",
     "#F6222E",
     "#1CFFCE",
     "#2ED9FF",
     "#B10DA1",
     "#C075A6",
     "#FC1CBF",
     "#B00068",
     "#FBE426",
     "#FA0087"
    ],
    "d": "Plotly Alphabet 26 色：类别极多时的字母编号配色"
   },
   "Plotly Dark24": {
    "c": [
     "#2E91E5",
     "#E15F99",
     "#1CA71C",
     "#FB0D0D",
     "#DA16FF",
     "#222A2A",
     "#B68100",
     "#750D86",
     "#EB663B",
     "#511CFB",
     "#00A08B",
     "#FB00D1",
     "#FC0080",
     "#B2828D",
     "#6C7C32",
     "#778AAE",
     "#862A16",
     "#A777F1",
     "#620042",
     "#1616A7",
     "#DA60CA",
     "#6C4516",
     "#0D2A63",
     "#AF0038"
    ],
    "d": "Plotly Dark24：24 色深色环"
   },
   "Plotly Light24": {
    "c": [
     "#FD3216",
     "#00FE35",
     "#6A76FC",
     "#FED4C4",
     "#FE00CE",
     "#0DF9FF",
     "#F6F926",
     "#FF9616",
     "#479B55",
     "#EEA6FB",
     "#DC587D",
     "#D626FF",
     "#6E899C",
     "#00B5F7",
     "#B68E00",
     "#C9FBE5",
     "#FF0092",
     "#22FFA7",
     "#E3EE9E",
     "#86CE00",
     "#BC7196",
     "#7E7DCD",
     "#FC6955",
     "#E48F72"
    ],
    "d": "Plotly Light24：24 色浅色环"
   },
   "Plotly Plotly": {
    "c": [
     "#636EFA",
     "#EF553B",
     "#00CC96",
     "#AB63FA",
     "#FFA15A",
     "#19D3F3",
     "#FF6692",
     "#B6E880",
     "#FF97FF",
     "#FECB52"
    ],
    "d": "Plotly 默认 10 色：仪表盘风格，饱和度较高"
   }
  },
  "生物信息学与工具": {
   "UCSC Genome Browser 26": {
    "c": [
     "#FF0000",
     "#FF9900",
     "#FFCC00",
     "#00FF00",
     "#6699FF",
     "#CC33FF",
     "#99991E",
     "#999999",
     "#FF00CC",
     "#CC0000",
     "#FFCCCC",
     "#FFFF00",
     "#CCFF00",
     "#358000",
     "#0000CC",
     "#99CCFF",
     "#00FFFF",
     "#CCFFFF",
     "#9900CC",
     "#CC99FF",
     "#996600",
     "#666600",
     "#666666",
     "#CCCCCC",
     "#79CC3D",
     "#CCCC99"
    ],
    "d": "UCSC 基因组浏览器 26 色：染色体/基因组学界通用"
   },
   "GSEA Broad 12": {
    "c": [
     "#4500AD",
     "#2700D1",
     "#6B58EF",
     "#8888FF",
     "#C7C1FF",
     "#D5D5FF",
     "#FFC0E5",
     "#FF8989",
     "#FF7080",
     "#FF5A5A",
     "#EF4040",
     "#D60C00"
    ],
    "d": "Broad Institute GSEA 12 色：富集分析通路图惯例配色"
   },
   "GitHub Primer 17": {
    "c": [
     "#006EDB",
     "#EB670F",
     "#DF0C24",
     "#179B9B",
     "#30A147",
     "#894CEB",
     "#B88700",
     "#CE2C85",
     "#856D4C",
     "#527A29",
     "#D43511",
     "#167E53",
     "#9D615C",
     "#64762D",
     "#A830E8",
     "#866E04",
     "#808FA3"
    ],
    "d": "GitHub Primer 17 色：开发者工具配色，兼顾深浅底"
   },
   "Atlassian 分类八色": {
    "c": [
     "#4688EC",
     "#94C748",
     "#C97CF4",
     "#FCA700",
     "#1558BC",
     "#964AC0",
     "#42B2D7",
     "#E06C00"
    ],
    "d": "Atlassian 分类 8 色：企业级数据可视化常用"
   },
   "IGV 基因组浏览器 51 色": {
    "c": [
     "#5050FF",
     "#CE3D32",
     "#749B58",
     "#F0E685",
     "#466983",
     "#BA6338",
     "#5DB1DD",
     "#802268",
     "#6BD76B",
     "#D595A7",
     "#924822",
     "#837B8D",
     "#C75127",
     "#D58F5C",
     "#7A65A5",
     "#E4AF69",
     "#3B1B53",
     "#CDDEB7",
     "#612A79",
     "#AE1F63",
     "#E7C76F",
     "#5A655E",
     "#CC9900",
     "#99CC00",
     "#A9A9A9",
     "#CC9900",
     "#99CC00",
     "#33CC00",
     "#00CC33",
     "#00CC99",
     "#0099CC",
     "#0A47FF",
     "#4775FF",
     "#FFC20A",
     "#FFD147",
     "#990033",
     "#991A00",
     "#996600",
     "#809900",
     "#339900",
     "#00991A",
     "#009966",
     "#008099",
     "#003399",
     "#1A0099",
     "#660099",
     "#990080",
     "#D60047",
     "#FF1463",
     "#00D68F",
     "#14FFB1"
    ],
    "d": "IGV（整合基因组查看器）51 色：基因组注释与样本分组的扩展分类色"
   },
   "COSMIC 十大特征 · 暗色版": {
    "c": [
     "#171717",
     "#7D0226",
     "#300049",
     "#165459",
     "#3F2327",
     "#0B1948",
     "#E71012",
     "#555555",
     "#193006",
     "#A8450C"
    ],
    "d": "COSMIC 十大癌症特征 · 暗色版（Wellcome Sanger COSMIC）：深色版投影 / 深色主题下更清楚"
   },
   "COSMIC 突变特征替换签名": {
    "c": [
     "#5ABCEB",
     "#050708",
     "#D33C32",
     "#CBCACB",
     "#ABCD72",
     "#E7C9C6"
    ],
    "d": "COSMIC 突变特征替换签名 6 色：按碱基替换类型（C>A / C>G / C>T / T>C / T>G / T>A）着色，肿瘤基因组论文的标准做法"
   }
  },
  "通用与无障碍": {
   "IBM 色盲安全 5": {
    "c": [
     "#648FFF",
     "#785EF0",
     "#DC267F",
     "#FE6100",
     "#FFB000"
    ],
    "d": "IBM 设计语言库「色盲安全」5 色：蓝紫品红橙黄；本站严格复算仍有相近色对（蓝盲下 #DC267F/#FE6100 ΔE≈6.5），需叠加标记"
   },
   "ggplot2 默认五色": {
    "c": [
     "#F8766D",
     "#A3A500",
     "#00BF7D",
     "#00B0F6",
     "#E76BF3"
    ],
    "d": "ggplot2 默认 hue 调色板（hcl 均匀取色）：R 端用户的「默认长相」，取自 Plotly 官方 ggplot2 模板的 colorway"
   }
  },
  "Matplotlib / D3 / 色盲安全": {
   "tab10 · Tableau 10": {
    "c": [
     "#1F77B4",
     "#FF7F0E",
     "#2CA02C",
     "#D62728",
     "#9467BD",
     "#8C564B",
     "#E377C2",
     "#7F7F7F",
     "#BCBD22",
     "#17BECF"
    ],
    "d": "matplotlib 默认循环色（tab10）：不显式设置颜色时按此顺序取色；与 Tableau 官方 Tableau 10 是同一套色（matplotlib 当年沿用 Tableau 命名）"
   },
   "tab20 · Tableau 20": {
    "c": [
     "#1F77B4",
     "#AEC7E8",
     "#FF7F0E",
     "#FFBB78",
     "#2CA02C",
     "#98DF8A",
     "#D62728",
     "#FF9896",
     "#9467BD",
     "#C5B0D5",
     "#8C564B",
     "#C49C94",
     "#E377C2",
     "#F7B6D2",
     "#7F7F7F",
     "#C7C7C7",
     "#BCBD22",
     "#DBDB8D",
     "#17BECF",
     "#9EDAE5"
    ],
    "d": "matplotlib 扩展 20 色（tab20）：深浅成对，10 条以上曲线时用它；与 Tableau 官方 Tableau 20 是同一套色"
   },
   "tab20b · D3 category20b": {
    "c": [
     "#393B79",
     "#5254A3",
     "#6B6ECF",
     "#9C9EDE",
     "#637939",
     "#8CA252",
     "#B5CF6B",
     "#CEDB9C",
     "#8C6D31",
     "#BD9E39",
     "#E7BA52",
     "#E7CB94",
     "#843C39",
     "#AD494A",
     "#D6616B",
     "#E7969C",
     "#7B4173",
     "#A55194",
     "#CE6DBD",
     "#DE9ED6"
    ],
    "d": "matplotlib tab20b：五组色相 × 四档明度的 20 色扩展，深浅成组；与 D3 schemeCategory20b 是同一套色（matplotlib 引自 D3）"
   },
   "tab20c · D3 category20c": {
    "c": [
     "#3182BD",
     "#6BAED6",
     "#9ECAE1",
     "#C6DBEF",
     "#E6550D",
     "#FD8D3C",
     "#FDAE6B",
     "#FDD0A2",
     "#31A354",
     "#74C476",
     "#A1D99B",
     "#C7E9C0",
     "#756BB1",
     "#9E9AC8",
     "#BCBDDC",
     "#DADAEB",
     "#636363",
     "#969696",
     "#BDBDBD",
     "#D9D9D9"
    ],
    "d": "matplotlib tab20c：五组色相 × 四档明度的 20 色扩展，深浅成组；与 D3 schemeCategory20c 是同一套色（matplotlib 引自 D3）"
   },
   "Observable 10": {
    "c": [
     "#4269D0",
     "#EFB118",
     "#FF725C",
     "#6CC5B0",
     "#3CA951",
     "#FF8AB7",
     "#A463F2",
     "#97BBF5",
     "#9C6B4E",
     "#9498A0"
    ],
    "d": "Observable 数据杂志默认 10 色：低饱和、屏幕友好"
   },
   "Okabe-Ito（色盲友好·推荐）": {
    "c": [
     "#E69F00",
     "#56B4E9",
     "#009E73",
     "#F0E442",
     "#0072B2",
     "#D55E00",
     "#CC79A7",
     "#000000"
    ],
    "d": "Nature Methods 推荐的无障碍 8 色；蓝色盲下橙 #E69F00 与粉紫 #CC79A7 偏近（ΔE≈11），多线图务必叠线型"
   }
  },
  "MATLAB 默认色": {
   "MATLAB 默认色（R2014b–R2024b）": {
    "c": [
     "#0072BD",
     "#D95319",
     "#EDB120",
     "#7E2F8E",
     "#77AC30",
     "#4DBEEE",
     "#A2142F"
    ],
    "d": "MATLAB R2014b–R2024b 的官方默认 ColorOrder（7 色；R2023b 起名为 gem）：不显式设色时按此顺序取色，工程 / 物理论文里最常见的「MATLAB 蓝橙」即出自这条；类别超过 7 个会循环复用，需叠加线型或标记区分"
   },
   "MATLAB gem（R2025a+ 默认）": {
    "c": [
     "#1171BE",
     "#DD5400",
     "#EDB120",
     "#8516D1",
     "#3BAA32",
     "#2FBEEF",
     "#D1048B"
    ],
    "d": "MATLAB R2025a 起浅色主题的默认调色板 gem（7 色）：R2025a 对默认绘图颜色做了小幅调整（蓝 / 橙 / 紫 / 绿 / 青 / 品红都换了值，黄色 #EDB120 不变）；新论文与新版 MATLAB 出图可对号入座"
   }
  },
  "主流图表库默认色": {
   "ECharts 默认色": {
    "c": [
     "#5470C6",
     "#91CC75",
     "#FAC858",
     "#EE6666",
     "#73C0DE",
     "#3BA272",
     "#FC8452",
     "#9A60B4",
     "#EA7CCC"
    ],
    "d": "ECharts 内置默认色板（9 色）：中文生态最常用的网页图表配色；后段两色接近，类别多时靠标记点与图例兜底"
   },
   "AntV G2 分类十色": {
    "c": [
     "#5B8FF9",
     "#5AD8A6",
     "#5D7092",
     "#F6BD16",
     "#6F5EF9",
     "#6DC8EC",
     "#945FB9",
     "#FF9845",
     "#1E9493",
     "#FF99C3"
    ],
    "d": "AntV G2 官方分类十色：蓝绿起步、暖色收尾，Ant 系图表的默认长相"
   },
   "AntV G2 分类二十色": {
    "c": [
     "#5B8FF9",
     "#CDDDFD",
     "#5AD8A6",
     "#CDF3E4",
     "#5D7092",
     "#CED4DE",
     "#F6BD16",
     "#FCEBB9",
     "#6F5EF9",
     "#D3CEFD",
     "#6DC8EC",
     "#D3EEF9",
     "#945FB9",
     "#DECFEA",
     "#FF9845",
     "#FFE0C7",
     "#1E9493",
     "#BBDEDE",
     "#FF99C3",
     "#FFE0ED"
    ],
    "d": "AntV G2 官方分类二十色：十色主色各配一档浅色，类别 10–20 时用；浅色档在白底上要配描边"
   },
   "Highcharts 默认十色": {
    "c": [
     "#2CAFFE",
     "#544FC5",
     "#00E272",
     "#FE6A35",
     "#6B8ABC",
     "#D568FB",
     "#2EE0CA",
     "#FA4B42",
     "#FEB56A",
     "#91E8E1"
    ],
    "d": "Highcharts v13 默认十色：明度交替的亮色盘，BI 报表与仪表盘里常见"
   }
  },
  "UI 框架主题色": {
   "Ant Design 主题色": {
    "c": [
     "#F5222D",
     "#FA541C",
     "#FA8C16",
     "#FAAD14",
     "#FADB14",
     "#A0D911",
     "#52C41A",
     "#13C2C2",
     "#1677FF",
     "#2F54EB",
     "#722ED1",
     "#EB2F96",
     "#666666"
    ],
    "d": "Ant Design 13 个主题主色：中后台产品最常用的品牌色系；同一产品只用一两个主色，其余留给图表"
   },
   "Material Design 主色": {
    "c": [
     "#F44336",
     "#E91E63",
     "#9C27B0",
     "#3F51B5",
     "#2196F3",
     "#00BCD4",
     "#009688",
     "#4CAF50",
     "#CDDC39",
     "#FFEB3B",
     "#FFC107",
     "#FF9800",
     "#795548",
     "#9E9E9E"
    ],
    "d": "Material Design 14 个主色（各色相 500 档）：官方主色集，Android 与 Web 设计常用"
   }
  },
  "开发者主题配色": {
   "Catppuccin Latte": {
    "c": [
     "#DC8A78",
     "#DD7878",
     "#EA76CB",
     "#8839EF",
     "#D20F39",
     "#E64553",
     "#FE640B",
     "#DF8E1D",
     "#40A02B",
     "#179299",
     "#04A5E5",
     "#209FB5",
     "#1E66F5",
     "#7287FD"
    ],
    "d": "Catppuccin 浅色主题 14 色：编辑器与终端里最流行的一套柔和配色"
   },
   "Catppuccin Frappé": {
    "c": [
     "#F2D5CF",
     "#EEBEBE",
     "#F4B8E4",
     "#CA9EE6",
     "#E78284",
     "#EA999C",
     "#EF9F76",
     "#E5C890",
     "#A6D189",
     "#81C8BE",
     "#99D1DB",
     "#85C1DC",
     "#8CAAEE",
     "#BABBF1"
    ],
    "d": "Catppuccin 深色主题 14 色（Frappé）：比 Mocha 更柔的一套深色"
   },
   "Catppuccin Macchiato": {
    "c": [
     "#F4DBD6",
     "#F0C6C6",
     "#F5BDE6",
     "#C6A0F6",
     "#ED8796",
     "#EE99A0",
     "#F5A97F",
     "#EED49F",
     "#A6DA95",
     "#8BD5CA",
     "#91D7E3",
     "#7DC4E4",
     "#8AADF4",
     "#B7BDF8"
    ],
    "d": "Catppuccin 深色主题 14 色（Macchiato）：居中的柔和深色"
   },
   "Catppuccin Mocha": {
    "c": [
     "#F5E0DC",
     "#F2CDCD",
     "#F5C2E7",
     "#CBA6F7",
     "#F38BA8",
     "#EBA0AC",
     "#FAB387",
     "#F9E2AF",
     "#A6E3A1",
     "#94E2D5",
     "#89DCEB",
     "#74C7EC",
     "#89B4FA",
     "#B4BEFE"
    ],
    "d": "Catppuccin 深色主题 14 色（Mocha）：最深的经典款，社区用得最多"
   },
   "Nord 十六色": {
    "c": [
     "#2E3440",
     "#3B4252",
     "#434C5E",
     "#4C566A",
     "#D8DEE9",
     "#E5E9F0",
     "#ECEFF4",
     "#8FBCBB",
     "#88C0D0",
     "#81A1C1",
     "#5E81AC",
     "#BF616A",
     "#D08770",
     "#EBCB8B",
     "#A3BE8C",
     "#B48EAD"
    ],
    "d": "Nord 十六色：北极色调色板，低饱和冷色，编辑器与界面主题常用"
   },
   "Dracula 官方色板": {
    "c": [
     "#282A36",
     "#44475A",
     "#F8F8F2",
     "#6272A4",
     "#8BE9FD",
     "#50FA7B",
     "#FFB86C",
     "#FF79C6",
     "#BD93F9",
     "#FF5555",
     "#F1FA8C"
    ],
    "d": "Dracula 官方色板 11 色：紫粉绿的开发者主题，代码截图里最常见的一套"
   }
  },
  "Wes Anderson 电影配色": {
   "Wes Anderson · Aquatic 1": {
    "c": [
     "#342419",
     "#1C4027",
     "#F1C90E",
     "#665899",
     "#B89382"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（5 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · Aquatic 2": {
    "c": [
     "#8B9CB8",
     "#E9E541",
     "#589FC2",
     "#A08D5E",
     "#BDB9CE"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（5 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · Aquatic 3": {
    "c": [
     "#D6A142",
     "#C28072",
     "#C8B7A1",
     "#BD442D",
     "#64543C"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（5 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · Cavalcanti": {
    "c": [
     "#D1AA00",
     "#083213",
     "#929460",
     "#6F9879",
     "#842111"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（5 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · Chevalier": {
    "c": [
     "#355243",
     "#FECA49",
     "#C9D5D5",
     "#BBA289"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（4 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · Darjeeling 1": {
    "c": [
     "#9E9797",
     "#C28E00",
     "#836659",
     "#9C5A33"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（4 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · Darjeeling 2": {
    "c": [
     "#D5E3D8",
     "#618A98",
     "#F9DA95",
     "#AE4B16",
     "#787064"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（5 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · Darjeeling 3": {
    "c": [
     "#A8AB50",
     "#FFE83D",
     "#A9D3D2",
     "#24477D",
     "#5A917C"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（5 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · Darjeeling 4": {
    "c": [
     "#746768",
     "#684762",
     "#800806",
     "#BC840E",
     "#AE595C"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（5 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · FantasticFox 1": {
    "c": [
     "#F9DB20",
     "#934B4E",
     "#42170D",
     "#C27922",
     "#E2C8A7"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（5 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · FantasticFox 2": {
    "c": [
     "#E4BF44",
     "#C65742",
     "#9AD0BB",
     "#332737",
     "#ABA18D"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（5 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · GrandBudapest 1": {
    "c": [
     "#EEAE65",
     "#FB4F55",
     "#481313",
     "#CC5F27"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（4 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · GrandBudapest 2": {
    "c": [
     "#FFA68E",
     "#FBCCB7",
     "#8C1108",
     "#290B04"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（4 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · GrandBudapest 3": {
    "c": [
     "#FFDCB6",
     "#253845",
     "#E7AD9D",
     "#66756E",
     "#8B3F31",
     "#966D35"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（6 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · GrandBudapest 4": {
    "c": [
     "#BA6E00",
     "#502056",
     "#FFF6BB",
     "#9A7F19",
     "#1F121B"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（5 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · GrandBudapest 5": {
    "c": [
     "#E19283",
     "#8C1B4C",
     "#D19336",
     "#E7C7BE",
     "#330C00"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（5 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · IsleOfDogs 1": {
    "c": [
     "#FEC5AF",
     "#AE7E71",
     "#D26732",
     "#322323",
     "#181213"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（5 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · IsleOfDogs 2": {
    "c": [
     "#986C96",
     "#8A1F1F",
     "#D5AB55",
     "#0E0C0C",
     "#DCC2C9",
     "#82726C"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（6 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · IsleOfDogs 3": {
    "c": [
     "#E58EA7",
     "#E0C1A0",
     "#1E1263",
     "#D8B148"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（4 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · Margot 1": {
    "c": [
     "#897712",
     "#F3C2A4",
     "#F69F97",
     "#FED68C",
     "#629075"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（5 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · Margot 2": {
    "c": [
     "#768B93",
     "#BC240F",
     "#F9ECC5",
     "#D47329"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（4 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · Margot 3": {
    "c": [
     "#87A2A4",
     "#CAA065",
     "#D6CABF",
     "#D6A0A0"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（4 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · Mendl": {
    "c": [
     "#DE8DB9",
     "#B8C0F6",
     "#CF9387",
     "#5C80CC"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（4 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · Moonrise 1": {
    "c": [
     "#72CADD",
     "#F0A5B0",
     "#8C8536",
     "#C3B477",
     "#FAD063"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（5 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · Moonrise 2": {
    "c": [
     "#667C74",
     "#B56A27",
     "#C2BA7C",
     "#1F1917"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（4 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · Moonrise 3": {
    "c": [
     "#F2DA52",
     "#C59D00",
     "#CBCBC9",
     "#1B1E14"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（4 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · Moonrise 4": {
    "c": [
     "#7B8761",
     "#C1A62E",
     "#4F8F6B",
     "#3B453C",
     "#9F3208"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（5 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · Moonrise 5": {
    "c": [
     "#DF8C90",
     "#D8D28E",
     "#F5BE25",
     "#3D4A1C",
     "#D13060",
     "#A86B4C"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（6 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · Moonrise 6": {
    "c": [
     "#BF513D",
     "#C9A296",
     "#C5C188",
     "#7BB191",
     "#D9AE30"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（5 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · Moonrise 7": {
    "c": [
     "#232355",
     "#616860",
     "#A75B44",
     "#912B29",
     "#FFE38F"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（5 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · Royal 1": {
    "c": [
     "#79A43A",
     "#F2D6AF",
     "#5E4829",
     "#181401"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（4 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · Royal 2": {
    "c": [
     "#C2ABBA",
     "#8C3B49",
     "#B6ACA6",
     "#212053",
     "#D1D3D5"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（5 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · Royal 3": {
    "c": [
     "#FC576C",
     "#ED7E53",
     "#E2998B",
     "#2E1718",
     "#FBD6CA"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（5 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   },
   "Wes Anderson · Zissou": {
    "c": [
     "#0099E6",
     "#12255A",
     "#F23814",
     "#DFB78B",
     "#B6C3C5"
    ],
    "d": "取自 Wes Anderson 电影的视觉基调（5 色）：饱和与撞色明显，适合插画式图表与专题封面；与学术配色的克制感不同"
   }
  },
  "MetBrewer 美术馆配色": {
   "MetBrewer · Archambault": {
    "c": [
     "#88A0DC",
     "#381A61",
     "#7C4B73",
     "#ED968C",
     "#AB3329",
     "#E78429",
     "#F9D14A"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（7 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Austria": {
    "c": [
     "#A40000",
     "#16317D",
     "#007E2F",
     "#FFCD12",
     "#B86092",
     "#721B3E",
     "#00B7A7"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（7 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Benedictus": {
    "c": [
     "#9A133D",
     "#B93961",
     "#D8527C",
     "#F28AAA",
     "#F9B4C9",
     "#F9E0E8",
     "#FFFFFF",
     "#EAF3FF",
     "#C5DAF6",
     "#A1C2ED",
     "#6996E3",
     "#4060C8",
     "#1A318B"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（13 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Cassatt1": {
    "c": [
     "#B1615C",
     "#D88782",
     "#E3ABA7",
     "#EDD7D9",
     "#C9C9DD",
     "#9D9DC7",
     "#8282AA",
     "#5A5A83"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（8 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Cassatt2": {
    "c": [
     "#2D223C",
     "#574571",
     "#90719F",
     "#B695BC",
     "#DEC5DA",
     "#C1D1AA",
     "#7FA074",
     "#466C4B",
     "#2C4B27",
     "#0E2810"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（10 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Cross": {
    "c": [
     "#C969A1",
     "#CE4441",
     "#EE8577",
     "#EB7926",
     "#FFBB44",
     "#859B6C",
     "#62929A",
     "#004F63",
     "#122451"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（9 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Degas": {
    "c": [
     "#591D06",
     "#96410E",
     "#E5A335",
     "#556219",
     "#418979",
     "#2B614E",
     "#053C29"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（7 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Demuth": {
    "c": [
     "#591C19",
     "#9B332B",
     "#B64F32",
     "#D39A2D",
     "#F7C267",
     "#B9B9B8",
     "#8B8B99",
     "#5D6174",
     "#41485F",
     "#262D42"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（10 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Derain": {
    "c": [
     "#EFC86E",
     "#97C684",
     "#6F9969",
     "#AAB5D5",
     "#808FE1",
     "#5C66A8",
     "#454A74"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（7 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Egypt": {
    "c": [
     "#DD5129",
     "#0F7BA2",
     "#43B284",
     "#FAB255"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（4 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Gauguin": {
    "c": [
     "#B04948",
     "#811E18",
     "#9E4013",
     "#C88A2C",
     "#4C6216",
     "#1A472A"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（6 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Greek": {
    "c": [
     "#3C0D03",
     "#8D1C06",
     "#E67424",
     "#ED9B49",
     "#F5C34D"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（5 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Hiroshige": {
    "c": [
     "#E76254",
     "#EF8A47",
     "#F7AA58",
     "#FFD06F",
     "#FFE6B7",
     "#AADCE0",
     "#72BCD5",
     "#528FAD",
     "#376795",
     "#1E466E"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（10 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Hokusai1": {
    "c": [
     "#6D2F20",
     "#B75347",
     "#DF7E66",
     "#E09351",
     "#EDC775",
     "#94B594",
     "#224B5E"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（7 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Hokusai2": {
    "c": [
     "#ABC9C8",
     "#72AEB6",
     "#4692B0",
     "#2F70A1",
     "#134B73",
     "#0A3351"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（6 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Hokusai3": {
    "c": [
     "#D8D97A",
     "#95C36E",
     "#74C8C3",
     "#5A97C1",
     "#295384",
     "#0A2E57"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（6 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Homer1": {
    "c": [
     "#551F00",
     "#A62F00",
     "#DF7700",
     "#F5B642",
     "#FFF179",
     "#C3F4F6",
     "#6AD5E8",
     "#32B2DA"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（8 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Homer2": {
    "c": [
     "#BF3626",
     "#E9851D",
     "#F9C53B",
     "#AEAC4C",
     "#788F33",
     "#165D43"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（6 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Ingres": {
    "c": [
     "#041D2C",
     "#06314E",
     "#18527E",
     "#2E77AB",
     "#D1B252",
     "#A97F2F",
     "#7E5522",
     "#472C0B"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（8 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Isfahan1": {
    "c": [
     "#4E3910",
     "#845D29",
     "#AE8548",
     "#E3C28B",
     "#4FB6CA",
     "#178F92",
     "#175F5D",
     "#054544"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（8 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Isfahan2": {
    "c": [
     "#D7ACA1",
     "#DDC000",
     "#79AD41",
     "#34B6C6",
     "#4063A3"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（5 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Java": {
    "c": [
     "#663171",
     "#CF3A36",
     "#EA7428",
     "#E2998A",
     "#0C7156"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（5 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Johnson": {
    "c": [
     "#A00E00",
     "#D04E00",
     "#F6C200",
     "#0086A8",
     "#132B69"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（5 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Juarez": {
    "c": [
     "#A82203",
     "#208CC0",
     "#F1AF3A",
     "#CF5E4E",
     "#637B31",
     "#003967"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（6 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Kandinsky": {
    "c": [
     "#3B7C70",
     "#CE9642",
     "#898E9F",
     "#3B3A3E"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（4 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Klimt": {
    "c": [
     "#DF9ED4",
     "#C93F55",
     "#EACC62",
     "#469D76",
     "#3C4B99",
     "#924099"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（6 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Lakota": {
    "c": [
     "#04A3BD",
     "#F0BE3D",
     "#931E18",
     "#DA7901",
     "#247D3F",
     "#20235B"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（6 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Manet": {
    "c": [
     "#3B2319",
     "#80521C",
     "#D29C44",
     "#EBC174",
     "#EDE2CC",
     "#7EC5F4",
     "#4585B7",
     "#225E92",
     "#183571",
     "#43429B",
     "#5E65BE"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（11 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Monet": {
    "c": [
     "#4E6D58",
     "#749E89",
     "#ABCCBE",
     "#E3CACF",
     "#C399A2",
     "#9F6E71",
     "#41507B",
     "#7D87B2",
     "#C2CAE3"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（9 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Moreau": {
    "c": [
     "#421600",
     "#792504",
     "#BC7524",
     "#8DADCA",
     "#527BAA",
     "#104839",
     "#082844"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（7 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Morgenstern": {
    "c": [
     "#98768E",
     "#B08BA5",
     "#C7A2B6",
     "#DFBBC8",
     "#FFC680",
     "#FFB178",
     "#DB8872",
     "#A56457"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（8 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Nattier": {
    "c": [
     "#52271C",
     "#944839",
     "#C08E39",
     "#7F793C",
     "#565C33",
     "#184948",
     "#022A2A"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（7 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Navajo": {
    "c": [
     "#660D20",
     "#E59A52",
     "#EDCE79",
     "#094568",
     "#E1C59A"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（5 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · NewKingdom": {
    "c": [
     "#E1846C",
     "#9EB4E0",
     "#E6BB9E",
     "#9C6849",
     "#735852"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（5 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Nizami": {
    "c": [
     "#DD7867",
     "#B83326",
     "#C8570D",
     "#EDB144",
     "#8CC8BC",
     "#7DA7EA",
     "#5773C0",
     "#1D4497"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（8 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · OKeeffe1": {
    "c": [
     "#6B200C",
     "#973D21",
     "#DA6C42",
     "#EE956A",
     "#FBC2A9",
     "#F6F2EE",
     "#BAD6F9",
     "#7DB0EA",
     "#447FDD",
     "#225BB2",
     "#133E7E"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（11 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · OKeeffe2": {
    "c": [
     "#FBE3C2",
     "#F2C88F",
     "#ECB27D",
     "#E69C6B",
     "#D37750",
     "#B9563F",
     "#92351E"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（7 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Paquin": {
    "c": [
     "#831818",
     "#C62320",
     "#F05B43",
     "#F78462",
     "#FEAC81",
     "#F7DEA3",
     "#CED1AF",
     "#98AB76",
     "#748F46",
     "#47632A",
     "#275024"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（11 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Peru1": {
    "c": [
     "#B5361C",
     "#E35E28",
     "#1C9D7C",
     "#31C7BA",
     "#369CC9",
     "#3A507F"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（6 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Peru2": {
    "c": [
     "#65150B",
     "#961F1F",
     "#C0431F",
     "#F19425",
     "#C59349",
     "#533D14"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（6 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Pillement": {
    "c": [
     "#A9845B",
     "#697852",
     "#738E8E",
     "#44636F",
     "#2B4655",
     "#0F252F"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（6 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Pissaro": {
    "c": [
     "#134130",
     "#4C825D",
     "#8CAE9E",
     "#8DC7DC",
     "#508CA7",
     "#1A5270",
     "#0E2A4D"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（7 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Redon": {
    "c": [
     "#5B859E",
     "#1E395F",
     "#75884B",
     "#1E5A46",
     "#DF8D71",
     "#AF4F2F",
     "#D48F90",
     "#732F30",
     "#AB84A5",
     "#59385C",
     "#D8B847",
     "#B38711"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（12 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Renoir": {
    "c": [
     "#17154F",
     "#2F357C",
     "#6C5D9E",
     "#9D9CD5",
     "#B0799A",
     "#F6B3B0",
     "#E48171",
     "#BF3729",
     "#E69B00",
     "#F5BB50",
     "#ADA43B",
     "#355828"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（12 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Signac": {
    "c": [
     "#FBE183",
     "#F4C40F",
     "#FE9B00",
     "#D8443C",
     "#9B3441",
     "#DE597C",
     "#E87B89",
     "#E6A2A6",
     "#AA7AA1",
     "#9F5691",
     "#633372",
     "#1F6E9C",
     "#2B9B81",
     "#92C051"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（14 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Tam": {
    "c": [
     "#FFD353",
     "#FFB242",
     "#EF8737",
     "#DE4F33",
     "#BB292C",
     "#9F2D55",
     "#62205F",
     "#341648"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（8 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Tara": {
    "c": [
     "#EAB1C6",
     "#D35E17",
     "#E18A1F",
     "#E9B109",
     "#829D44"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（5 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Thomas": {
    "c": [
     "#B24422",
     "#C44D76",
     "#4457A5",
     "#13315F",
     "#B1A1CC",
     "#59386C",
     "#447861",
     "#7CAF5C"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（8 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Tiepolo": {
    "c": [
     "#802417",
     "#C06636",
     "#CE9344",
     "#E8B960",
     "#646E3B",
     "#2B5851",
     "#508EA2",
     "#17486F"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（8 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Troy": {
    "c": [
     "#421401",
     "#6C1D0E",
     "#8B3A2B",
     "#C27668",
     "#7BA0B4",
     "#44728C",
     "#235070",
     "#0A2D46"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（8 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Tsimshian": {
    "c": [
     "#582310",
     "#AA361D",
     "#82C45F",
     "#318F49",
     "#0CB4BB",
     "#2673A3",
     "#473D7D"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（7 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · VanGogh1": {
    "c": [
     "#2C2D54",
     "#434475",
     "#6B6CA3",
     "#969BC7",
     "#87BCBD",
     "#89AB7C",
     "#6F9954"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（7 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · VanGogh2": {
    "c": [
     "#BD3106",
     "#D9700E",
     "#E9A00E",
     "#EEBE04",
     "#5B7314",
     "#C3D6CE",
     "#89A6BB",
     "#454B87"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（8 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · VanGogh3": {
    "c": [
     "#E7E5CC",
     "#C2D6A4",
     "#9CC184",
     "#669D62",
     "#3C7C3D",
     "#1F5B25",
     "#1E3D14",
     "#192813"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（8 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Veronese": {
    "c": [
     "#67322E",
     "#99610A",
     "#C38F16",
     "#6E948C",
     "#2C6B67",
     "#175449",
     "#122C43"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（7 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   },
   "MetBrewer · Wissing": {
    "c": [
     "#4B1D0D",
     "#7C291E",
     "#BA7233",
     "#3A4421",
     "#2D5380"
    ],
    "d": "大都会艺术博物馆藏画的取色盘（5 色，MetBrewer 包）：饱和柔和、题材感强，适合数据插画与专题图"
   }
  },
  "khroma 定性色盘": {
   "land": {
    "c": [
     "#5566AA",
     "#117733",
     "#44AA66",
     "#55AA22",
     "#668822",
     "#99BB55",
     "#558877",
     "#88BBAA",
     "#AADDCC",
     "#44AA88",
     "#DDCC66",
     "#FFDD44",
     "#FFEE88",
     "#BB0011"
    ],
    "d": "khroma · land：色觉友好的定性色盘 14 色，感知均匀取样，深浅交替便于黑白打印"
   },
   "nightfall": {
    "c": [
     "#125A56",
     "#00767B",
     "#238F9D",
     "#42A7C6",
     "#60BCE9",
     "#9DCCEF",
     "#C6DBED",
     "#DEE6E7",
     "#ECEADA",
     "#F0E6B2",
     "#F9D576",
     "#FFB954",
     "#FD9A44",
     "#F57634",
     "#E94C1F",
     "#D11807",
     "#A01813"
    ],
    "d": "khroma · nightfall：冷色夜色的定性色盘 17 色，深浅两级成对，类别多时更好分"
   },
   "soil": {
    "c": [
     "#795F35",
     "#FBC1AF",
     "#EF2C30",
     "#706D6E",
     "#F4D49D",
     "#FFEE00",
     "#FBC41E",
     "#B45241",
     "#5A69B2",
     "#1AB3EF",
     "#DD9785",
     "#938ABB",
     "#FFF4A4",
     "#86817E",
     "#D8D7D7",
     "#F58971",
     "#E56D4C",
     "#F2833F",
     "#28B45D",
     "#FDE09F",
     "#EE1A95",
     "#F6C4E5",
     "#618F75",
     "#9D4076"
    ],
    "d": "khroma · soil：土色系的定性色盘 24 色，为色觉友好重新排布，颜色偏自然，适合生态 / 地理题材"
   },
   "pale": {
    "c": [
     "#BBCCEE",
     "#CCEEFF",
     "#CCDDAA",
     "#EEEEBB",
     "#FFCCCC",
     "#DDDDDD"
    ],
    "d": "khroma · pale：淡雅低饱和的定性色盘 6 色，适合浅底与打印"
   },
   "mediumcontrast": {
    "c": [
     "#EECC66",
     "#EE99AA",
     "#6699CC",
     "#997700",
     "#994455",
     "#004488"
    ],
    "d": "khroma · mediumcontrast：中等对比度的定性色盘 6 色，明度差比 pale 大，白底上更清楚"
   },
   "incandescent": {
    "c": [
     "#CEFFFF",
     "#C6F7D6",
     "#A2F49B",
     "#BBE453",
     "#D5CE04",
     "#E7B503",
     "#F19903",
     "#F6790B",
     "#F94902",
     "#E40515",
     "#A80003"
    ],
    "d": "khroma · incandescent：暖白到暖黄的定性色盘 11 色，适合热力 / 温度类题材"
   },
   "discreterainbow": {
    "c": [
     "#E8ECFB",
     "#D9CCE3",
     "#D1BBD7",
     "#CAACCB",
     "#BA8DB4",
     "#AE76A3",
     "#AA6F9E",
     "#994F88",
     "#882E72",
     "#1965B0",
     "#437DBF",
     "#5289C7",
     "#6195CF",
     "#7BAFDE",
     "#4EB265",
     "#90C987",
     "#CAE0AB",
     "#F7F056",
     "#F7CB45",
     "#F6C141",
     "#F4A736",
     "#F1932D",
     "#EE8026",
     "#E8601C",
     "#E65518",
     "#DC050C",
     "#A5170E",
     "#72190E",
     "#42150A"
    ],
    "d": "khroma · discreterainbow：离散版彩虹定性色盘 29 色，色相铺得开但已避开彩虹色阶的假边界问题"
   }
  },
  "最大可分辨度色盘": {
   "Kelly 最大对比 22 色": {
    "c": [
     "#F2F3F4",
     "#222222",
     "#F3C300",
     "#875692",
     "#F38400",
     "#A1CAF1",
     "#BE0032",
     "#C2B280",
     "#848482",
     "#008856",
     "#E68FAC",
     "#0067A5",
     "#F99379",
     "#604E97",
     "#F6A600",
     "#B3446C",
     "#DCD300",
     "#882D17",
     "#8DB600",
     "#654522",
     "#E25822",
     "#2B3D26"
    ],
    "d": "Kelly 最大对比度 22 色：在给定明度范围内最大化两两可分辨度，类别多时的首选（Kelly 1983 的经典结果）"
   },
   "Glasbey 32 色": {
    "c": [
     "#0000FF",
     "#FF0000",
     "#00FF00",
     "#000033",
     "#FF00B6",
     "#005300",
     "#FFD300",
     "#009FFF",
     "#9A4D42",
     "#00FFBE",
     "#783FC1",
     "#1F9698",
     "#FFACFD",
     "#B1CC71",
     "#F1085C",
     "#FE8F42",
     "#DD00FF",
     "#201A01",
     "#720055",
     "#766C95",
     "#02AD24",
     "#C8FF00",
     "#886C00",
     "#FFB79F",
     "#858567",
     "#A10300",
     "#14F9FF",
     "#00479E",
     "#DC5E93",
     "#93D4FF",
     "#004CFF",
     "#F2F318"
    ],
    "d": "Glasbey 32 色：按最大可分辨度打包颜色空间（Glitson Glasbey 算法），类别 20–30 时用"
   },
   "Polychrome 36 色": {
    "c": [
     "#5A5156",
     "#E4E1E3",
     "#F6222E",
     "#FE00FA",
     "#16FF32",
     "#3283FE",
     "#FEAF16",
     "#B00068",
     "#1CFFCE",
     "#90AD1C",
     "#2ED9FF",
     "#DEA0FD",
     "#AA0DFE",
     "#F8A19F",
     "#325A9B",
     "#C4451C",
     "#1C8356",
     "#85660D",
     "#B10DA1",
     "#FBE426",
     "#1CBE4F",
     "#FA0087",
     "#FC1CBF",
     "#F7E1A0",
     "#C075A6",
     "#782AB6",
     "#AAF400",
     "#BDCDFF",
     "#822E1C",
     "#B5EFB5",
     "#7ED7D1",
     "#1C7F93",
     "#D85FF7",
     "#683B79",
     "#66B0FF",
     "#3B00FB"
    ],
    "d": "Polychrome 36 色：Polychrome 包的分类色盘，色相铺得最开，超多类别时用"
   }
  }
 },
 "schemes": [
  {
   "scene": "多系列折线图（3–8 条）",
   "pals": [
    "色盲友好 Okabe-Ito",
    "tab10 · Tableau 10",
    "Paul Tol · bright",
    "冷色多线",
    "MATLAB 默认色（R2014b–R2024b）"
   ],
   "why": "定性色板首选。务必同时叠加线型与标记点，别让颜色承担全部区分负担"
  },
  {
   "scene": "分组柱状图 / 类别对比",
   "pals": [
    "经典科研四色",
    "ColorBrewer Set2",
    "CARTO Bold",
    "NEJM 医学风"
   ],
   "why": "类别 ≤ 6 用定性色板；柱状图靠位置区分，颜色只做辅助，可比折线图更宽松"
  },
  {
   "scene": "分类散点图（多簇）",
   "pals": [
    "ColorBrewer Dark2",
    "seaborn · deep",
    "Paul Tol · muted",
    "Tableau 色盲安全 10"
   ],
   "why": "散点靠位置编码，颜色用来标簇；低饱和更耐看，点重叠时优先选高区分度色板"
  },
  {
   "scene": "相关性矩阵 / 正负值热图",
   "pals": [
    "热力图发散",
    "正负发散对照"
   ],
   "maps": [
    "RdBu",
    "coolwarm",
    "BrBG",
    "PRGn"
   ],
   "why": "发散色阶必须以中性灰/白为 0 点、两端对称；别用彩虹色阶表达正负"
  },
  {
   "scene": "连续强度（浓度 / 表达量 / 概率）",
   "pals": [],
   "maps": [
    "viridis",
    "magma",
    "cividis",
    "Blues"
   ],
   "why": "顺序色阶要用感知均匀的（viridis/magma/cividis），jet 之类会产生假边界"
  },
  {
   "scene": "有序类别（≤7 档，如剂量梯度）",
   "pals": [
    "冷色渐变",
    "地质分层"
   ],
   "maps": [
    "YlOrRd",
    "viridis"
   ],
   "why": "有序类别要用单色明度阶或顺序色阶，让读者看得出顺序；不要用 Set1 这类无序定性盘"
  },
  {
   "scene": "黑白打印 / 低成本复印",
   "pals": [
    "灰度打印友好"
   ],
   "why": "明度等距 + 不同线型；用右侧体检条的「灰度」指标验证 ΔL* ≥ 10"
  },
  {
   "scene": "大面积填充（面积图 / 堆叠图 / 地图）",
   "pals": [
    "seaborn · muted",
    "Paul Tol · muted",
    "莫兰迪低饱和",
    "复古油墨"
   ],
   "why": "填充面积大，低饱和不易疲劳；相邻色阶明度差要够，否则边界糊成一片"
  },
  {
   "scene": "两组对照（处理 vs 对照）",
   "pals": [
    "色盲友好 Okabe-Ito",
    "Nature 期刊风"
   ],
   "why": "两组时用色相与明度都拉开的一对强调色最稳：蓝 #0072B2 / 橙 #E69F00，并叠线型或标记"
  },
  {
   "scene": "医学 / 临床类论文",
   "pals": [
    "NEJM 医学风",
    "Lancet 医学风",
    "JAMA 柔和风",
    "BMJ"
   ],
   "why": "常见的期刊图表风格，审稿人熟悉，但并非期刊强制标准；投稿前查作者指南。柱状图比折线图更常见"
  },
  {
   "scene": "生物信息学（基因 / 富集 / 通路）",
   "pals": [
    "UCSC Genome Browser 26",
    "GSEA Broad 12",
    "Okabe-Ito（色盲友好·推荐）",
    "tab20 · Tableau 20",
    "COSMIC 突变特征替换签名"
   ],
   "why": "基因组浏览器与 GSEA 的惯例配色，容易让读者建立领域对应"
  },
  {
   "scene": "科普 / 报告 / 海报（非论文）",
   "pals": [
    "多巴胺",
    "马卡龙",
    "舒适色精选",
    "莫兰迪五色"
   ],
   "why": "非学术场景放宽饱和度；仍建议类别 ≤ 7，避免读者无法建立色彩—类别映射"
  },
  {
   "scene": "国风 / 传统文化主题图",
   "pals": [
    "故宫红墙",
    "青花瓷",
    "千里江山",
    "敦煌壁画"
   ],
   "why": "从传统建筑、矿物颜料与山水意象取色；正文图注仍按论文规范配拉丁字体与图例"
  },
  {
   "scene": "演示与大屏（投影 / 远距离观看）",
   "pals": [
    "Paul Tol · high-contrast",
    "tab10 · Tableau 10",
    "Paul Tol · bright"
   ],
   "why": "投影会吃掉饱和度与细节，高对比 + 粗线宽 + 大标记点是稳妥组合"
  },
  {
   "scene": "分布图比较（箱线 / 小提琴 / 蜂箱）",
   "pals": [
    "seaborn · muted",
    "Paul Tol · muted",
    "莫兰迪低饱和",
    "灰度打印友好"
   ],
   "why": "组与组靠位置分，颜色不必再分一遍；要强调某一组就单独提亮它，其余压成中性灰"
  },
  {
   "scene": "森林图 / 生存分析（点估计 + 置信区间）",
   "pals": [
    "色盲友好 Okabe-Ito",
    "Paul Tol · high-contrast",
    "灰度打印友好"
   ],
   "why": "点估计与置信区间通常同色，不要每行一个颜色；对照臂用第二色即可，整体越少色越清楚"
  },
  {
   "scene": "雷达图 / 平行坐标（多维对比）",
   "pals": [
    "高区分度四色",
    "tab10 · Tableau 10",
    "冷色多线",
    "莫兰迪五色"
   ],
   "why": "多维对比靠轴而不是颜色区分，系列数控制在 4–6；再多就该换别的图型"
  },
  {
   "scene": "网络图 / 流程图 / 关系图",
   "pals": [
    "色盲友好 Okabe-Ito",
    "Paul Tol · bright",
    "冷色多线",
    "地质分层"
   ],
   "why": "节点颜色只编码「节点类别」（3–4 类），不要给每个节点一个颜色；边要另有含义时改用线型"
  }
 ],
 "cmapTypes": {
  "viridis": "seq",
  "plasma": "seq",
  "inferno": "seq",
  "magma": "seq",
  "cividis": "seq",
  "coolwarm": "div",
  "RdBu": "div",
  "bwr": "div",
  "seismic": "div",
  "RdYlBu": "div",
  "RdYlGn": "div",
  "Spectral": "div",
  "BrBG": "div",
  "PiYG": "div",
  "PRGn": "div",
  "PuOr": "div",
  "RdGy": "div",
  "Blues": "seq",
  "PuBu": "seq",
  "PuBuGn": "seq",
  "BuPu": "seq",
  "Purples": "seq",
  "RdPu": "seq",
  "PuRd": "seq",
  "Greens": "seq",
  "BuGn": "seq",
  "GnBu": "seq",
  "YlGnBu": "seq",
  "YlGn": "seq",
  "Oranges": "seq",
  "YlOrBr": "seq",
  "OrRd": "seq",
  "YlOrRd": "seq",
  "Reds": "seq",
  "Greys": "seq",
  "jet": "other",
  "hsv": "other",
  "rainbow": "other",
  "gist_rainbow": "other",
  "terrain": "other",
  "ocean": "other",
  "gist_earth": "other",
  "gist_stern": "other",
  "gnuplot": "other",
  "CMRmap": "seq",
  "cubehelix": "seq",
  "brg": "other",
  "hot": "seq",
  "afmhot": "seq",
  "copper": "seq",
  "bone": "seq",
  "cool": "other",
  "spring": "seq",
  "summer": "seq",
  "autumn": "seq",
  "winter": "seq",
  "Wistia": "seq",
  "pink": "seq",
  "pink_r": "seq",
  "gray": "seq",
  "turbo": "other",
  "gist_heat": "seq",
  "acton": "seq",
  "actonS": "qual",
  "bam": "div",
  "bamO": "cyc",
  "bamako": "seq",
  "bamakoS": "qual",
  "batlow": "seq",
  "batlowK": "seq",
  "batlowKS": "qual",
  "batlowO": "cyc",
  "batlowS": "qual",
  "batlowW": "seq",
  "batlowWS": "qual",
  "berlin": "div",
  "bilbao": "seq",
  "bilbaoS": "qual",
  "broc": "div",
  "brocO": "cyc",
  "buda": "seq",
  "budaS": "qual",
  "bukavu": "seq",
  "cork": "div",
  "corkO": "cyc",
  "davos": "seq",
  "davosS": "qual",
  "delphi": "div",
  "devon": "seq",
  "devonS": "qual",
  "fes": "seq",
  "glasgow": "seq",
  "glasgowS": "qual",
  "grayC": "seq",
  "grayCS": "qual",
  "hawaii": "seq",
  "hawaiiS": "qual",
  "imola": "seq",
  "imolaS": "qual",
  "lajolla": "seq",
  "lajollaS": "qual",
  "lapaz": "seq",
  "lapazS": "qual",
  "lipari": "seq",
  "lipariS": "qual",
  "lisbon": "div",
  "managua": "div",
  "navia": "seq",
  "naviaS": "qual",
  "nuuk": "seq",
  "nuukS": "qual",
  "oleron": "seq",
  "oslo": "seq",
  "osloS": "qual",
  "roma": "div",
  "romaO": "cyc",
  "ston": "div",
  "tofino": "div",
  "tokyo": "seq",
  "tokyoS": "qual",
  "turku": "seq",
  "turkuS": "qual",
  "vanimo": "div",
  "vik": "div",
  "vikO": "cyc",
  "Algae": "seq",
  "Amp": "seq",
  "Deep": "seq",
  "Dense": "seq",
  "cmocean · Gray": "seq",
  "Haline": "seq",
  "Ice": "seq",
  "Matter": "seq",
  "Oxy": "seq",
  "Phase": "cyc",
  "Solar": "seq",
  "Speed": "seq",
  "Tempo": "seq",
  "Thermal": "seq",
  "Turbid": "seq",
  "Balance": "div",
  "Curl": "div",
  "Delta": "div",
  "Aggrnyl": "seq",
  "Agsunset": "seq",
  "Blackbody": "seq",
  "Bluered": "other",
  "Blugrn": "seq",
  "Bluyl": "seq",
  "Brwnyl": "seq",
  "Burg": "seq",
  "Burgyl": "seq",
  "Darkmint": "seq",
  "Electric": "seq",
  "Emrld": "seq",
  "Magenta": "seq",
  "Mint": "seq",
  "Oryel": "seq",
  "Peach": "seq",
  "Pinkyl": "seq",
  "Plotly3": "seq",
  "Purp": "seq",
  "Purpor": "seq",
  "Redor": "seq",
  "Sunset": "seq",
  "Sunsetdark": "seq",
  "Teal": "seq",
  "Tealgrn": "seq",
  "Armyrose": "div",
  "Earth": "div",
  "Fall": "div",
  "Geyser": "div",
  "Picnic": "div",
  "Portland": "div",
  "Tealrose": "div",
  "Temps": "div",
  "Tropic": "div",
  "Edge": "cyc",
  "IceFire": "cyc",
  "mrybm": "cyc",
  "mygbm": "cyc",
  "twilight": "cyc",
  "twilight_shifted": "cyc",
  "rocket": "seq",
  "mako": "seq",
  "flare": "seq",
  "crest": "seq"
 }
};
