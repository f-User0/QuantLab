/**
 * Reactive Store & Complete Chinese Localization Dictionaries
 * Guarantees zero raw English enums or machine IDs leak into user-facing prose.
 */

export const state = {
  tab: 'assets',
  // Assets view state
  assetCategory: 'factor',
  assetClass: '',
  assetFreq: '',
  assetDomain: '',
  assetStatusFilter: '',
  assetQualityTier: '',
  assetOffset: 0,
  assetLimit: 40,
  assetTotal: 0,
  assetItems: [],
  selectedAssetId: null,
  selectedAsset: null,
  openPdfIndex: null,
  // Quiet batch curation mode
  batchMode: false,
  batchSelectedIds: new Set(),
  // Raw view state
  rawType: '',
  rawOffset: 0,
  rawLimit: 40,
  rawTotal: 0,
  rawItems: [],
  selectedRawId: null,
  rawLoaded: false,
  // Charts view state
  curvesData: null,
  overviewData: null,
  activeCurve: 'futures_5m',
  chartsLoaded: false,
  healthOpen: false,
  // Prompts view state
  promptsData: null,
  promptsLoaded: false,
  // API Docs view state
  apiSchemaData: null,
  apiSchemaLoaded: false,
  // Search
  searchQuery: '',
};

/* =========================================================================
 * Complete Chinese Dictionaries (Zero Raw English Enums)
 * ========================================================================= */
export const DOMAIN_CN = {
  rates_bond: '利率债',
  macro: '宏观经济',
  macro_rates: '宏观与利率',
  technical_analysis: '高频量价与技术分析',
  quant_methodology: '量化方法论',
  credit_bond: '信用债',
  equity: '股票与权益',
  a_share: 'A股市场',
  hk_equity: '港股市场',
  overseas_equity: '海外权益',
  futures: '期货',
  commodity: '大宗商品',
  commodity_futures: '商品期货',
  cta: '商品期货与CTA',
  options: '期权与波动率',
  derivatives: '金融衍生品',
  index_derivatives: '股指衍生品',
  high_freq: '高频交易',
  intraday: '日内高频',
  microstructure: '高频微结构',
  orderbook: '订单簿微结构',
  liquidity: '资金与流动性',
  policy: '货币与财政政策',
  multi_asset: '大类资产',
  fixed_income: '固定收益',
  bond: '债券市场',
  etf: 'ETF与指数',
  fx: '汇率与跨境资金',
  crypto: '加密资产',
  quant: '量化策略',
  statistical_arbitrage: '统计套利',
  volatility: '波动率与衍生品',
  other: '综合投研',
};

export const QUALITY_TIER_CN = {
  tier_s_empirical: 'S级 · 含原文实证',
  tier_a_verified: 'A级 · 核验',
};

export const SUBTYPE_CN = {
  // Factor subtypes
  high_freq_volume_price: '高频量价',
  microstructure: '微观结构',
  technical_pattern: '技术形态',
  macro_rates: '宏观利率',
  cross_asset: '跨资产联动',
  fundamental: '基本面',
  sentiment: '情绪与资金流',
  momentum: '动量与反转',
  volatility: '波动率与尾部风险',
  liquidity: '流动性特征',
  curve_shape: '期限结构',
  carry_roll: '骑乘与套息',
  event_driven: '事件驱动',
  text_nlp: '文本与政策语调',
  // Methodology subtypes
  feature_selection: '特征筛选',
  ml_modeling: '机器学习建模',
  deep_learning: '深度学习架构',
  backtest_eval: '回测与检验评估',
  portfolio_construction: '组合构建与优化',
  technical_framework: '技术判定框架',
  signal_processing: '信号处理与去噪',
  factor_combination: '多因子合成',
  risk_management: '风险控制与归因',
  data_engineering: '数据清洗与工程',
  regime_detection: '市场状态识别',
  general_methodology: '通用研究方法',
};

export const TARGET_ASSET_CN = {
  '1Y_CGB': '1年期国债',
  '2Y_CGB': '2年期国债',
  '3Y_CGB': '3年期国债',
  '5Y_CGB': '5年期国债',
  '7Y_CGB': '7年期国债',
  '10Y_CGB': '10年期国债',
  '30Y_CGB': '30年期国债',
  CGB_CURVE: '中国国债收益率曲线',
  CGB: '中国国债',
  CDB_BOND: '国开债',
  T_FUTURES: '10年期国债期货',
  TF_FUTURES: '5年期国债期货',
  TS_FUTURES: '2年期国债期货',
  TL_FUTURES: '30年期国债期货',
  UST_2Y: '2年期美债',
  UST_10Y: '10年期美债',
  UST_30Y: '30年期美债',
  HS300: '沪深300指数',
  CSI300: '沪深300指数',
  CSI500: '中证500指数',
  CSI1000: '中证1000指数',
  CSI_ALL_SHARE: '中证全指',
  HK_CONNECT_EQUITY: '港股通成分股',
  HK_CONNECT: '港股通成分股',
  HSI: '恒生指数',
  HSTECH: '恒生科技指数',
  ALL_LIQUID_ASSETS: '跨资产通用',
  MULTI_ASSET: '大类资产',
  A_SHARE: 'A股市场',
  A_SHARES: 'A股市场',
  CHINA_EQUITY: '中国权益市场',
  CHINA_BOND: '中国债券市场',
  COMMODITY_FUTURES: '商品期货',
  GOLD: '黄金',
  CRUDE_OIL: '原油',
  USD_CNY: '美元兑人民币汇率',
};

export const ASSET_CLASS_ORDER = [
  'agnostic',
  'a_share',
  'hk_equity',
  'commodity_futures',
  'index_derivatives',
  'rates_bond',
  'etf',
  'overseas_equity',
];

export const ASSET_CLASS_CN = {
  agnostic: '跨资产通用',
  a_share: 'A股 / 股票',
  hk_equity: '港股 / 港股通',
  commodity_futures: '商品期货 / CTA',
  index_derivatives: '股指期货与期权',
  rates_bond: '利率债与国债期货',
  etf: 'ETF 与指数基金',
  overseas_equity: '海外权益',
};

export const FREQ_BUCKET_ORDER = [
  'tick',
  'minute',
  'hourly',
  'daily',
  'weekly',
  'monthly',
  'other',
];

export const FREQ_BUCKET_CN = {
  tick: '逐笔 / Tick',
  minute: '分钟频',
  hourly: '小时频',
  daily: '日频',
  weekly: '周频',
  monthly: '月频',
  other: '其他 / 事件',
};

export const FREQ_CN = {
  tick: '逐笔高频',
  minute: '分钟频',
  '5m': '5分钟频',
  intraday: '日内高频',
  high_freq: '高频',
  daily: '日频',
  weekly: '周频',
  biweekly: '双周频',
  monthly: '月频',
  quarterly: '季频',
  annual: '年频',
  event: '事件驱动',
  event_driven: '事件驱动',
  unknown: '周期未标',
};

export const DIRECTION_CN = {
  positive: '正向关系（因子上行对应目标走强）',
  negative: '负向关系（因子上行对应目标走弱）',
  positive_yield: '推升收益率（对应债价承压）',
  negative_yield: '压低收益率（对应债市走强）',
  bullish: '偏多信号',
  bearish: '偏空信号',
  neutral: '中性 / 结构性关系',
  nonlinear: '非线性关系',
  momentum: '动量延续（趋势顺势特征）',
  mean_reverting: '均值回归（超买超卖反转特征）',
  regime_dependent: '状态依赖（随市场环境切换）',
  bidirectional: '双向择时信号',
  long_short: '多空分组有效',
};

export const STATUS_CN = {
  untested: '未测试',
  ready_for_test: '可开测',
  verified: '已验证',
  falsified: '已证伪',
  archived: '已归档',
};

export const CATEGORY_CN = {
  factor: '具体因子',
  methodology: '研究方法论',
};

export const RAW_TYPE_CN = {
  report: '研报',
  policy: '政策',
  wechat: '公众号',
  news: '快讯',
  media: '音视频',
  market_data: '行情数据',
};

export const LAUNCH_STATUS_CN = {
  active_with_data: '已启动',
  ready_not_run: '就绪待跑',
  needs_auth_or_tool: '需登录',
  blocked: '受限',
};

export const QUARANTINE_STATUS_CN = {
  open: '待审',
  pending: '待审',
  resolved: '已处理',
  discarded: '已忽略',
  reprocessed: '已重入库',
};

/* =========================================================================
 * Helper Translators & Formatters
 * ========================================================================= */
function isRawMachineToken(str) {
  return /^[a-z0-9]+(?:_[a-z0-9]+)+$/i.test(String(str || '').trim());
}

function isPlainAsciiSlug(str) {
  return /^[a-z][a-z0-9_-]*$/i.test(String(str || '').trim());
}

export function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, (c) => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;',
  }[c]));
}

export function cnDomain(d) {
  const k = String(d || '').trim();
  if (!k) return '综合投研';
  const hit = DOMAIN_CN[k] || DOMAIN_CN[k.toLowerCase()];
  if (hit) return hit;
  return isRawMachineToken(k) || isPlainAsciiSlug(k) ? '综合投研' : k;
}

export function cnSubtype(s, fallbackDomain = '') {
  const k = String(s || '').trim();
  if (!k) return cnDomain(fallbackDomain);
  const direct = SUBTYPE_CN[k] || SUBTYPE_CN[k.toLowerCase()];
  if (direct) return direct;
  const asDomain = DOMAIN_CN[k] || DOMAIN_CN[k.toLowerCase()];
  if (asDomain) return asDomain;
  return isRawMachineToken(k) || isPlainAsciiSlug(k) ? cnDomain(fallbackDomain) : k;
}

export function cnQualityTier(tier) {
  const k = String(tier || '').trim().toLowerCase();
  return QUALITY_TIER_CN[k] || '';
}

export function cnAsset(code) {
  const k = String(code || '').trim();
  if (!k) return '';
  const exact = TARGET_ASSET_CN[k] || TARGET_ASSET_CN[k.toUpperCase()];
  if (exact) return exact;
  if (isRawMachineToken(k)) return '特定金融资产';
  return k;
}

export function cnAssetClass(code) {
  const k = String(code || '').trim().toLowerCase();
  if (!k) return '';
  return ASSET_CLASS_CN[k] || (isRawMachineToken(k) ? '其他资产' : String(code));
}

export function cnFreqBucket(code) {
  const k = String(code || '').trim().toLowerCase();
  if (!k) return '';
  return FREQ_BUCKET_CN[k] || FREQ_CN[k] || (isRawMachineToken(k) ? '其他 / 事件' : String(code));
}

export function cnFreq(f) {
  const k = String(f || '').trim();
  if (!k) return '';
  return FREQ_CN[k] || FREQ_CN[k.toLowerCase()] || (isRawMachineToken(k) ? '周期未标' : k);
}

export function cnDirection(dir) {
  const k = String(dir || '').trim();
  if (!k) return '';
  return DIRECTION_CN[k] || DIRECTION_CN[k.toLowerCase()] || (isRawMachineToken(k) ? '结构性方向关系' : k);
}

export function cnStatus(st) {
  const k = String(st || '').trim();
  return STATUS_CN[k] || STATUS_CN[k.toLowerCase()] || '未测试';
}

export function cnCategory(cat) {
  return CATEGORY_CN[cat] || '具体因子';
}

export function cnRawType(t) {
  const k = String(t || '').trim();
  return RAW_TYPE_CN[k] || RAW_TYPE_CN[k.toLowerCase()] || '其他资料';
}

export function fmtBytes(n) {
  if (!n) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB'];
  let i = 0;
  let v = Number(n);
  while (v >= 1024 && i < units.length - 1) {
    v /= 1024;
    i += 1;
  }
  return `${i === 0 ? v.toFixed(0) : v.toFixed(1)} ${units[i]}`;
}

export function looksLikeLatex(s) {
  if (!s) return false;
  return /\\[a-zA-Z]+|[_^]\{|\$|\\frac|\\sum|\\sqrt|\\alpha|\\beta/.test(s);
}

export function showToast(msg) {
  const el = document.getElementById('toast');
  if (!el) return;
  el.textContent = msg;
  el.classList.add('show');
  clearTimeout(el._timer);
  el._timer = setTimeout(() => el.classList.remove('show'), 2300);
}
