# Research Hub 项目进展与架构演进记录

> 远程仓库：`https://github.com/f-User0/QuantLab.git`  
> 最后更新：2026-12-27  
> 运行环境：Mac Studio（Apple M3 Ultra · 32 核 CPU · 80 核 GPU · 512 GB 统一内存），Python 3.13 + `uv` 独立 `.venv`

---

## 一、三模块解耦架构总览

| 模块 | 独占代码目录 | 核心职责 | 当前状态 |
|---|---|---|---|
| **共享契约层** | `src/research_hub/common/` | 唯一共享强类型契约（`RawEnvelope`, `IngestResult`, `RawRecord`, `RawStorePort`）、配置与相对路径规范 | ✅ 已锁定并通过单测 |
| **模块一 · 多元采集基建** | `src/research_hub/collectors/` | 多源研报/政策/快讯/高频行情/浏览器登录平台采集，仅输出标准载荷给模块二，彻底放弃 Wind 桌面 RPA | ✅ v2 已完成（44 配置源，24 单测全绿） |
| **模块二 · 原始数据干净存储与前端工作台** | `src/research_hub/raw_store/` | 不可变 `data/raw/` 分区、6 大 Quality Gate 隔离、SQLite WAL+FTS5、静态 Markdown 目录、统一三标签极简投研前端工作台与流式补灌 | 🔄 v3 极简阅读与图表可视化重设计中 |
| **模块三 · 分级解析与可验证研究资产输出** | `src/research_hub/curated/` | PyMuPDF 探针 + 纯 Python `pdfplumber` 表提取 + 本机 Apple Silicon MLX (`Qwen2.5-7B-Instruct-4bit`, 80–101 tok/s) 五维假设抽取 + Parquet/DuckDB/SDK | ✅ v2 已完成（17 单测全绿 + 6 份真 PDF 96.4% 召回） |

---

## 二、迭代里程碑

### Phase 1–2：三历史仓库盘点、全渠道实地探活与契约锁定
- 盘点 `bond-crawler-mcp`、`factor-lab`、`bond-strategy`，剥离纯策略代码与 Windows Wind 桌面 RPA，确立“代码与数据物理隔离、全相对路径、防前视 PIT 时间锚”三大底线。

### v1：三模块核心工程落地与存量冷启动
- 迁移 `factor-lab` 现存五大板块（4,720 篇政策、3,783 篇公众号、6 份券商 PDF、同花顺 16 张原图与 Wind 指标字典/日历/快照），Quality Gate 自动拦截隔离 207 条 325B 微信反爬空壳与残缺件，并生成 `data/catalog/backfill_gap_report.json` 供后续找回 1.12 GB `articles_full.json` 时一键 `rhub raw backfill wechat-json` 流式幂等补灌。
- 修复实测暴露的两大核心工程问题：
  1. 切换定向表格提取为纯 Python `pdfplumber`，彻底根除 `pymupdf-layout` 2.3 的 C 层段错误；
  2. 将 SQLite FTS5 1–2 字中文短词检索从 O(N²) 优化为 O(N)，8,566 篇实库耗时从 >120s 降至 **148 ms**。

### v2：发现报告浏览器基建 + 高频/技术研报实采 + 本机 MLX 大模型部署
- **发现报告 (`fxbaogao.com`) 浏览器基建**：支持 CDP 复用 Chrome、专属持久化 Profile（推荐）、`~/Downloads` 安全复制同步三模式，兼顾页面阅读与 VIP PDF 下载后处理。
- **定向实采落地**：升级东财多页关键词筛选并新增 `em_quant_tech_reports`，首批实采 15 篇量化/择时/资金流/轮动/因子真研报 PDF，原始库总计 **8,566 条**。
- **本机 MLX 大模型部署**：在 M3 Ultra 上部署 `mlx-lm 0.32.2` + `mlx-community/Qwen2.5-7B-Instruct-4bit`（GPU 加载 0.54–1.22s，生成 **80.7–101.0 tok/s**），并按五维迁移复用口径升级 `ResearchAsset`（现象/因子、可验证假设与验证方法、原研报出处与逐字核验、适用资产/是否通用无特定资产、复现所需数据清单与本地可用性标注）。当前已沉淀 **146 篇清洗文档 / 1,237 切片 / 155 条主表结构化研究资产（含 27 条 MLX 深度抽取资产、10 条 `ready_for_test`）**。

### v10.1（已完成）：全库 **`Tier B` 清零（100.0% Tier S + Tier A）** + Wave-10 40 篇殿堂级经典与 2026 前沿高频增量合流 + 前端行内 KaTeX 零错打磨（主库突破 **1,181 具体因子 + 323 方法论 = 1,504 条**）
- **现存 10 条 `Tier B` 彻底清零**：修正 `quality_gates.py` 泛称标题精确匹配正则并补全剩余 8 条极短公式的完整规范 LaTeX 与对齐符号表，全库达成 **`100.0% Tier S + Tier A`（`0` 条 Tier B）**。
- **Wave-10 殿堂级经典 + 2025–2026 前沿高频深度文献扩充（40 篇 → 127 条 0 退审全过）**：
  - 模块一新采并 100% 清洗 **40 篇**验证金融高频深度语料（`raw_items` = **9,520**、`curated_documents` = **1,893**），涵盖 **7 篇殿堂级经典**（Queue-Reactive `1312.0563`、Bacry Hawkes 手册 `1502.04592`、Filimonov-Sornette & Hardiman-Bercot-Bouchaud 反射性 `1201.3572`/`1302.1405`、Gatheral *Volatility is Rough* `1410.3394`、Lyons 路径签名 `1905.00711`、Milionis LVR `2208.06046`）、**25 篇 2025–2026 前沿 `q-fin.TR/ST`**（深交所毫秒级 HFT 代理 `2610.33400`、Hyperliquid 盘口冲击与逆向选择 `2606.15715`、CME 队列测量 `2609.32848`、永续资金费率 BSDE `2506.08573`、Neural Realized Measures `2611.07287`、StochLOB `2610.21081`、函数型回测路径回归 `2612.13072` 等）与 **8 讲国内高频因子实战**（集合竞价、尾盘千万级实证、超跌反弹、特质波动率、分时量价背离）；
  - 5 并发 `Codex 6.3 Astra Medium` 按 Tier-S 标准零本机算力占用合成 **127 条**（91 具体因子 + 36 方法论，实证覆盖率高达 **63.0%**），经 8 大硬门禁 **127 / 127（0 退审）**全量合流，主库正式突破 **1,181 具体因子 + 323 方法论 = 1,504 条**（**1,504 / 1,504 = 100.0% Node KaTeX 零错**、**平均符号对齐率 `97.62%`**、**649 条 `tier_s_empirical` + 855 条 `tier_a_verified` = 100.0%**、**669 条（44.5%）具备原文逐字数字核验实证指标**、**2,240 条**原文溯源）。
- **前端 v10.1 极简精细打磨**：加固 `frontend/src/math.js` 行内 KaTeX 规范化与无报错降级（全页 `.katex-error = 0`）、补全 `frontend/src/state.js` 全领域中文映射（消除 `futures` 英文漏出），并克制集成 `S级 · 含原文实证` / `A级 · 核验` 标识与侧栏 `含原文实证 (S级)` 筛选；全库 **114 / 114 单测全绿**，同步刷新 `knowledge_base/` 并推送至 `QuantLab.git`。

### v10（已完成）：全库 1,265 条 5 并发 `Codex 6.3 Astra Medium` 深度去水精洗 + 三阶段 8 大硬门禁与方法论沉淀 + 前沿 35 篇经典/2025–2026 高频深度文献增量合流（主库达 **1,090 具体因子 + 287 方法论 = 1,377 条**）
- **三阶段流程与方法论工程加固**：
  - 新增纯函数质量门禁模块 [`src/research_hub/curated/quality_gates.py`](../src/research_hub/curated/quality_gates.py)，在 [`shard_merger.py`](../src/research_hub/curated/extractors/shard_merger.py) 固化 `symbol_alignment_gate`（精准识别金融大写符号 `K/T/N/rT` 并硬拦截 `x_t / x_{t-k} / n` 假符号表）、`chinese_prose_gate`（拦截纯英文描述与同分片模板刷屏）及 `compute_quality_tier`（`tier_s_empirical / tier_a_verified / tier_b_basic`）；
  - 在 [`unified_db.py`](../src/research_hub/raw_store/unified_db.py)、[`api/app.py`](../src/research_hub/api/app.py)、[`api/schema_docs.py`](../src/research_hub/api/schema_docs.py) 与 [`scripts/export_knowledge_base.py`](../scripts/export_knowledge_base.py) 全面暴露 `quality_tier`、`symbol_alignment_score`、`has_empirical_metrics` 及筛选参数（`?quality_tier=`、`?has_empirical=`）；
  - 沉淀完整三阶段工程与研究方法论规范 [`docs/PIPELINE_METHODOLOGY.md`](./PIPELINE_METHODOLOGY.md)，全套单测扩展至 **114 / 114 全绿通过**。
- **零本机大模型占用 · 5 并发 `Codex 6.3 Astra Medium` 只读 JSON-Schema 全库深度精洗**：
  - 彻底停用本机大模型推理，采用 `--sandbox read-only --output-schema` 微批次（≤8 条/批、内联源文献 Markdown 正文摘录 + 逐批 KaTeX / 符号对齐 / 反模板相似度 / 逐数字原文核验）完成 **186 / 186 批（100%，0 失败）**全量精洗；
  - 全部历史遗留瑕疵彻底清零：通用假符号表 `104 → 0`、纯英文描述 `191 → 0`、模板水话 `789 → 0`、字段复读 `318 → 0`、20 字前缀最大重复 `117 → 4`，平均符号对齐率由 `67.6%` 跃升至 **`97.5%`（100% ≥ 0.60）**，机理直觉/构造方法/实证总结/适用环境/失效边界平均字数大幅提升 75%–215%。
- **前沿高频深度研究筛选增补（W9 分片，35 篇经典+2025–2026 文献 → 112 条 0 退审全过）**：
  - 模块一新采并 100% 清洗 **39 篇**高频微结构与国内实战深度语料（含 Cont-Kukanov-Stoikov OFI `1011.6402`、DeepLOB `1808.03668`、Cross-Impact OFI `2112.13213`、2025–2026 Hawkes 做市与扩散 LOB 预测、随机热力学价格冲击套利、整数关口 LOB 风险率、STR 量稳换手率、CPV 价量、全频段 27 个高频因子复现等），`raw_items` 达 **9,480**、`curated_documents` 达 **1,853**；
  - 3 并发 `Codex 6.3 Astra Medium` 按 Tier-S 标准提炼 **112 条**（59 具体因子 + 53 方法论），经 8 大硬门禁 **112 / 112（0 退审）**全量合流，主库跃升至 **1,090 具体因子 + 287 方法论 = 1,377 条**（**1,377 / 1,377 = 100.0% Node KaTeX 零错通过**，**565 条 `tier_s_empirical` + 802 条 `tier_a_verified` = 99.3%**，**589 条（42.8%）具备 100% 原文逐字数字核验的真实实证指标**，**2,113 条**原文溯源），同步刷新 [`knowledge_base/`](../knowledge_base/README.md) 并推送 `QuantLab.git`。

### v9（已完成）：全库二次深度清洗 + 硬质量门禁锁死 + 四大缺口定向补齐，高纯度具体因子库突破 **1,031 条**，同步托管至 `QuantLab.git`
- **铁律质量门禁永久锁死**：在 [`shard_merger.py`](../src/research_hub/curated/extractors/shard_merger.py) 固化分片内 ≥3 次克隆公式硬拦截、套话文案拦截、不足 2 步/2 符号薄卡片拦截、纯英文/截断/`... framework`/泛称大类标题拦截及正文裸 LaTeX 自动清理，全套单测扩充至 **107 / 107 全绿通过**。
- **二次全量清洗与去重**：清退 50 条模板克隆因子与 7 条泛称冗余件至 `review_queue`，规整 146 条双语学术标题并补齐全部薄卡片，全库达成 14 项质检零瑕疵后精准定位 4 大缺口（`小时频 1h`、`期权波动率曲面/Skew/VRP`、`固收/国债期货微结构`、`Alpha158-360/Kalman·小波·Hurst/加密永续资金费率`）。
- **第四轮定向补缺采集与 Wave-7/Wave-8 五路 `Codex 6.3 Astra High` 高纯冲刺**：
  - 模块一定向新采并 100% 清洗 **114 份**缺口专项语料（`raw_items` 达 **9,441**、`curated_documents` 达 **1,814**）；
  - Wave-7（7A/7B/7C）+ Wave-8（8A/8B）五路高纯分片（`0` 退审、`0` 克隆、`0` KaTeX 报错）合流后，主库正式突破：**1,031 条高纯度具体因子 + 234 条方法论 = 1,265 条主库资产**（**1,265 / 1,265 = 100.0% 真 Node KaTeX 零错通过**，**2,001 条**原文溯源、**21 组**跨报告无损融合）；
  - 缺口全面补齐：**小时频 `1h`** 从 1 条跃升至 **95 条（87 因子 + 8 方法论）**，`tick` 达 **314 条（249 因子 + 65 方法论）**，`分钟频` 达 **284 条（198 因子 + 86 方法论）**，债券/信用达 **66 条因子**，期货/期权/跨资产达 **223 条因子**。
- **Git 远程仓库托管**：已完成代码与数据严格隔离校验（`data/`、`.env`、`.venv/` 零入库），正式初始化并推送至 `https://github.com/f-User0/QuantLab.git`（`main` 分支）。

### v8（已完成）：`Codex 6.3 Astra High` + 本机 `MLX 14B` 双引擎无锁分片冲刺，高频具体因子库正式突破 632 条
- **架构升级（无锁分片并发合流引擎）**：由 `Codex 6.3 Astra High` 构建 [`src/research_hub/curated/extractors/shard_merger.py`](../src/research_hub/curated/extractors/shard_merger.py) 与 `rhub curated merge-shards` / `hf-queue` / `synthesize --output-shard --max-factors-per-doc 15`（内置 fail-closed 真 Node KaTeX 校验与合流归档）；同时加固 `deduplicator.py` 对 `Alpha#001–#101` 编号因子、时间窗口及同源不同公式的防误合并保护，全库 **103 / 103** 单测全绿通过。
- **模块一第三轮扩采与解析**：在 `ArxivPaperConnector` 新增 `id_list` 精准抓取与分页，新增入库并全量清洗 **154 份** 高频与公式化 Alpha 语料（含经典开源文献 `arXiv:1601.00991`《101 Formulaic Alphas》与 `arXiv:1912.04492`《151 Trading Strategies》、72 篇 OFI/队列反应/无滞后技术/跨资产高频 arXiv 论文、60 篇东财 2022+ 量化回溯 PDF、17 讲 B 站 Alpha191/L2/L3 冰山单实战字幕），`raw_items` 达 **9,327**、`curated_documents` 达 **1,700**。
- **双引擎并发冲刺成果（6 路 `Codex 6.3 Astra High` 分片 + 1 路本机 M3 Ultra `MLX 14B` 含图分片）**：
  - **`具体因子`（主库）**：175 → **632 条**（远超 500+ 目标，含 **101 / 101** 全套 WorldQuant Formulaic Alphas、35 条 151 Trading Strategies 高频/跨资产因子、34 篇前沿 arXiv LOB/OFI/Hawkes/执行/加密/黄金论文、50+ 篇中文金工长文与 B 站 Alpha191/L2/L3 实战讲座；底层数据频率含 `tick: 180` / `分钟频: 173` / `日频: 262` / `周月季: 17`）；
  - **`方法论`（主库）**：95 → **180 条**（其中 `tick + 分钟频` 高频构造方法论 **130 条**）；
  - **100% 真实公式与跨报告去重**：全量 **812 / 812（100.0%）** 通过真 Node KaTeX 零错编译（0 空公式、0 解析报错），累计 **22 组** 跨报告无损融合规范资产、**1,483 条** 原文溯源、**375 张** 原研报实证图表。

### v7.2（已完成）：大规模宽覆盖扩充（Wave-3 + Wave-4）+ 跨渠道无损去重加固 + 270 条 100% KaTeX 公式库
- **模块一 · 第二轮广度静默采集**：收紧非量化负向过滤（剔除 `轻量化`/`晨报`/`早评`/`日报` 等），新增入库 **128 份**高纯度高频/微结构/技术分析原始资料（arXiv `q-fin.TR`/`q-fin.ST` 英文全文 PDF 60 篇 + 东方财富纯量化/技术 PDF 50 篇 + B 站订单簿/CTA/波动率/国债期货讲座字幕 18 份；去重跳过 70 条；`fxbaogao` 触发旋转验证码合规暂停），原始数据湖达 **9,173 条**。
- **模块三 · 跨报告去重加固 + Wave-3（30 篇）& Wave-4（25 篇）批量合成**：
  - 在 `deduplicator.py` 新增加固 `_are_distinct_siblings()` 保护规则，实现跨渠道无损去重合并（累计 **10 组**多报告融合规范资产，含 arXiv + B 站跨渠道融合 `订单簿不平衡`、券商 PDF + B 站融合 `隔夜换手率因子`/`遗憾规避因子` 等），同时严防 `PC1/2/3`、`SMA/WMA/HMA` 等细分子因子误合并；
  - 清洗文档 `curated_documents` 扩充至 **1,546 篇**；主库结构化资产跃升至 **175 条具体因子 + 95 条方法论 = 270 条主库资产**（含 **374 张**原研报实证图表、**857 条**原文溯源、**32 条** Prompt 运行审计记录）；
  - 全量 **270 / 270（100.0%）** 通过 Node 真 KaTeX 零错编译核验（`具体因子 175/175`、`方法论 95/95`），底层数据频率覆盖 `分钟频 (122)` / `日频 (74)` / `逐笔 Tick (63)` / `月频 (6)` / `周频 (3)` / `季频 (2)`。

### v7.1（已完成）：全库 100% KaTeX 数学公式与真实频率清洗 + 三维筛选重构 + 自描述 `localhost` API 文档
- **100% 真实公式与底层频率规整**：对全量 138 条主库资产执行真 KaTeX 编译核验（`throwOnError: true`），**具体因子 89 / 89（100%）+ 方法论 49 / 49（100%）**全部具备严谨可渲染 LaTeX 公式且零 KaTeX 解析错误（1 条 481 字极薄空壳迁移入审校队列）；新增 `normalize_data_frequency()` 将底层真实数据频率精准规整为 `tick (41)` / `1m (61)` / `daily (30)` / `weekly (3)` / `monthly (2)` / `quarterly (1)`，并彻底清零指标原始列表字符串与符号表裸 LaTeX。
- **双分类统一三维筛选（`资产范围 | 频率范围 | 状态`）**：后端 `UnifiedResearchDB` 新增 `asset_class`（8 大资产类）与 `freq`（7 大数据频率桶）按当前类别实时聚合计数，前端左栏为 `具体因子` 与 `方法论` 统一换装 `资产范围 | 频率范围 | 状态` 三联筛选器。
- **自描述 `localhost` API 与数据库文档**：新增 `GET /llms.txt`、`GET /api-docs.md`、`GET /api/v1/schema`、增强版 Swagger `/docs`、前端顶部 **「API 文档」** 页及静态文档 [`docs/API.md`](./API.md)——外部任意平台或 AI 工具仅需提供 `http://127.0.0.1:8765/llms.txt` 即可自动获取全库 8 表结构、字段词典、筛选枚举、实时统计与 `curl`/Python 调用示例。全库 **98 / 98** 单测全绿通过。

### v6.1–v7（已完成）：全渠道跨资产高频/微结构大规模采集 + 强制公式规范 + 批量公式补全与统一入库
- **模块一 · 全渠道广度采集与学术微结构扩展**：在 `fxbaogao.py` 新增高信噪比前置过滤 `--require-quant`，新增公开官方学术微结构通道 `arxiv_microstructure`（`q-fin.TR` / `q-fin.ST`），静默无头采集入库 **108 份**全新跨资产高频/微结构/技术分析资料（发现报告 VIP 70 份 + 东方财富 17 份 + arXiv 英文微结构论文 15 篇 + B 站订单簿/高频讲座字幕 6 份），原始数据湖达 **9,045 条**。
- **模块三 · `v6.1` 强制公式规范 + Wave-1/Wave-2 大规模合成 + 全库公式补全**：
  - 升级 [`configs/prompts/local_llm_prompts.yaml`](../configs/prompts/local_llm_prompts.yaml) 至 **`v6.1`**，移除 `stage_b_concrete_factor` / `stage_b_methodology` 的留空退路，新增第 5 套固定 Prompt **`formula_formalize`** 及 CLI `rhub curated enrich-formulas`；
  - 清洗入库 **1,117 篇** 8 大顶级券商金工公众号全量深度长文（支持长文伪分页合成与 `查看原文` 溯源）、**102 份**新采 PDF 与 **6 份** B 站讲座字幕（`curated_documents` 达 **1,418 篇**）；
  - 完成 Wave-1（15 篇）+ Wave-2（21 篇，覆盖 Level-2 撤单/逐笔、聪明钱 3.0、量价指纹、PLUS 新 K 线、高频资金流与 ETF 轮动、商品期货 CTA、美债/利率 PCA 斜率及 arXiv 订单簿/隐含波动率曲面论文）全篇合成，并执行全库 `enrich-formulas --only-missing` 回溯补全（成功补全 56 条，0 伪公式注入）；
  - 统一数据库 `data/catalog/catalog.db` 现沉淀：**90 条具体因子（88/90 = 97.8% 含标准 LaTeX 公式）+ 49 条方法论（47/49 = 95.9% 含标准 LaTeX 公式）**、**257 张**原研报实证图表、**490 条**原文关联溯源、**13 条** Prompt 运行审计记录；0 处 `...` 模板泄露、0 处 ML 挖掘模型错放。

### v6（已完成）：固定本地大模型 Prompt 注册中心 + 严格重洗纠偏 + 统一入库 + 前后端彻底分离与灵活嵌入
- **权威 Prompt 注册中心（Single Source of Truth）**：所有本地大模型用于研报精洗、双大类分诊及研究笔记合成的固定 Prompt 统一沉淀至 [`configs/prompts/local_llm_prompts.yaml`](../configs/prompts/local_llm_prompts.yaml)（`v6.0`）与说明文档 [`configs/prompts/README.md`](../configs/prompts/README.md)，彻底移除 JSON 模板中的 `...` 省略号占位符与范例数字；代码级 `enforce_category_and_cleanliness()` 自动将深度学习/机器学习挖掘框架（`GRU`、`Transformer`、`神经网络因子挖掘` 等）重分类至 `方法论 (ml_modeling)`，并将泛称大类（如 `高频量价因子`）与模板泄露条目硬拦截入 `review_queue`。使用 v6.0 固定 Prompt 重洗核心研报并执行 `rhub curated reclassify-and-clean` 后，主库沉淀 **14 条纯粹原子具体因子 + 13 条独立方法论**（零泛称大类、零 `...` 占位符泄露、零 ML 挖掘模型错放），全部落入统一 SQLite 关系表。
- **统一入库与前后端彻底分离**：
  - 统一数据库 `data/catalog/catalog.db`（SQLite WAL + FTS5）承载原始层与研究资产层全量关系表（`raw_items` 8,937 / `curated_documents` 193 / `research_assets` 49（主库 27 + 审校队列 22）/ `asset_sources` 157 / `research_assets_fts` 49 / `prompt_runs` 3）；
  - 纯 REST 后端 `src/research_hub/api/app.py`（零 Jinja2 渲染，标准 `/api/v1/*` 接口 + CORS + `Content-Security-Policy: frame-ancestors *` + `rhub serve --api-only` 模式）；
  - 独立零构建原生 ES Modules 前端工程 [`frontend/`](../frontend/)（离线 KaTeX、暖白学术编辑室美学、顶部 **`查看原文`**、静默可开关 **`批量整理`** 多选条、只读 **`Prompt 规范`** 检阅页，以及 `?embed=1&hideNav=1&view=factors&apiBase=...` + `postMessage` 双向通信灵活嵌入协议，详见 [`frontend/README.md`](../frontend/README.md)）。
- **全量验证**：全库 **90 / 90** 单元与集成测试全绿通过。

### v4–v5（已完成）：`具体因子` / `方法论` 严格拆分 + 原子化多因子合成 + 出版级学术排版 + 多源聚焦实采
- **模块三 · 严格双大类拆分与 14B 全篇原子化合成**：本机升级至 **`Qwen2.5-14B-Instruct-4bit`**，采用两阶段分离式合成（`factor_memo_synthesis_v5.yaml`），严格拆分为 **`具体因子`（One Factor = One Record 逐一提取单个具体/微观结构因子；方向性假设仅可量化落成具体因子者录入，否则坚决丢弃）** 与 **`方法论`（特征筛选、ML/DL 建模、回测评估、系统技术判定框架）**；内置原文数字真实性硬校验、反打包/反注水门禁、原文 PDF 实证图表裁切（长宽比 `<= 3.6` 过滤天际线横幅）及按 `asset_category` 分桶的跨报告无损去重归并。首批对 8 篇顶级量化/高频微结构/技术分析研报实测产出 **21 条原子具体因子 + 15 条独立方法论（含 67 张原研报实证图 PNG，跨报告无损归并 `固定窗口法订单聚集` 2→1）**。
- **模块二 · 出版级学术前端与「查看原文」直达 (`http://127.0.0.1:8765`)**：离线内置完整 KaTeX（20 个字体，零 CDN）渲染 LaTeX 数学公式、英文与统计表数值统一 `Times New Roman`、左栏顶层清晰分栏 `具体因子 (21)` / `方法论 (15)`、阅读页顶部操作栏新增 **`查看原文`** 按钮一键直开原研报 PDF 对应页码、底部静默附录收纳来源与复现清单；`HYPOTHESES.md` 同步拆分为两大章。
- **模块一 · 静默无头多渠道聚焦实采**：精炼正负关键词排除非金融噪音，纯无头直连新增 **29 篇**高质量量化/高频/微观结构/技术研报 PDF（其中发现报告 VIP 5 大预设主题 26 篇 + 东财 3 篇）并激活全套市场/快讯/海外央行源；原始数据湖现存 **8,690 条记录（358.8 MB）**，点亮 **29 个活跃信源**（`policy` 11/11、`news` 5/5、`market` 5/5 全通）。全库 **82 / 82 单元测试与集成测试通过**。

---

## 三、全数据源启动状态速览

| 状态分类 | 数量 | 代表信源与说明 |
|---|---:|---|
| 🟢 **已启动并已有入库数据** | 29 | **发现报告 VIP (`fxbaogao`, 34 篇)**、东财量化/技术 (`em_quant_tech_reports`, 18 篇)、政策 11/11 全通（4,730）、7×24 快讯 5/5 全通（59）、高频行情/中美收益率/中债/CFETS 5/5 全通（34）、海外央行 Fed/ECB/BIS RSS |
| 🔵 **已打通且会话就绪、随时可跑** | 10 | 微信读书 (`wechat_weread`)、DealingMatrix (`dm_market`)、B站 (`bilibili_media`)、YouTube、东财晨报/行业/个股、上交所债公告、BIS 演讲、本地收件箱 |
| 🟡 **待登录配置** | 0 | 4 大需鉴权平台已全部完成持久化配置（默认静默无头，零弹窗） |
| 🔴 **实测受限/已替代** | 5 | 慧博、萝卜投研、IMF RSS、统计局数值 API、CFETS 旧 JSON（均已在 `configs/sources.yaml` 写明替代通道）；Wind 桌面 RPA 已彻底废弃 |
