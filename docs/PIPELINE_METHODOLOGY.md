# Research Hub v10 数据管线方法论

本文是 Research Hub 的工程与研究质量契约。它说明原始资料如何变成可复现的研究资产，记录八个硬门禁、解析层级、存储边界、命令行入口和 API 使用方式。所有门禁都采用 fail-closed 策略。无法验证的记录进入 `review_queue`，不会悄悄进入主库。

## 1. 目标和不变量

管线围绕三个不变量设计。

1. **来源可追溯**。每个研究资产必须能回到 `raw_id`、`doc_id`、原文标题和页码，引用文本保留原文连续片段。
2. **公式可复现**。公式、符号、频率和构造步骤要能映射到实际数据字段。LaTeX 通过前端同版本 KaTeX 严格编译后才可进入主库。
3. **时间可用性明确**。原始资料保留发布时间和可用时间，特征构造遵循 point-in-time 约束，回测不能读取发布日期之后的信息。

研究资产分为两类。`factor` 表示一个可独立计算和检验的具体因子，`methodology` 表示特征筛选、建模、回测评估或系统技术流程。一个标题、一个公式和一套证据应当对应一个原子记录。复合策略、泛称大类和模板残片需要拆解或隔离。

## 2. 三阶段管线

### 阶段一：采集和 Raw Zone 质检

模块一的 connectors 负责政策、新闻、研报、行情、公众号、媒体和登录态平台采集。采集器只产生 `RawEnvelope`，不直接生成研究结论。`RawStore.ingest` 按 `source_type/source_id/发布日期` 写入不可变 `data/raw/` 分区，并用 SHA-256 建立内容去重和版本链。

`QualityGate` 在落盘前检查空文件、系统临时文件、反爬壳、损坏 PDF/JSON、文本编码和控制字符。通过的文本统一为 UTF-8 与 LF。未通过的对象写入 `data/quarantine/`，并在 `quarantine_log` 中保存原因、原始路径和运行批次。二进制文件不做内容改写。

### 阶段二：清洗、分块和分级解析

模块三的清洗器把 Raw Zone 对象转成 `CleanedDocument`，保留 `page_map`、表格、图表、页码、哈希和 PIT 时间锚。`DocumentChunk` 以章节为边界切分，表格、公式和图表不会被截断到不可解释的片段。

PDF 采用分层解析，先使用原生文本与表格路径，再对必要页面启用 OCR，最后把复杂图表交给 VLM。每个页级结果标记 `parse_tier`。

| 层级 | 标记 | 适用内容 | 产物 |
|---|---|---|---|
| Tier 1 | `tier1_native` | 有文本层的普通 PDF | 页文本、页码映射 |
| Tier 1 表格 | `tier1_table` | 可由 `pdfplumber` 读取的表格 | `ExtractedTable` |
| Tier 2A | `tier2a_ocr` | 扫描页、图片文字 | OCR 文本与图像哈希 |
| Tier 2B | `tier2b_vlm` | 图表语义、复杂版式 | 图表摘要和候选公式 |
| 直通 | `text_direct` | HTML、Markdown、字幕 | 规范化正文 |

### 阶段三：提取、门禁、合流和服务

固定 Prompt 注册表负责两阶段抽取。阶段 A 形成文档摘要和证据索引，阶段 B 分别提取 `factor` 与 `methodology`。每个 worker 将结果写入独立 JSONL shard。`validate_and_normalize_shard_asset` 先补齐可由 lineage 得到的字段，再执行门禁。通过的 shard 由 `merge_asset_shards` 原子合流，按 `asset_id` 幂等覆盖并做跨报告去重。

主库资产同时写入以下出口。

- `curated/assets/research_assets.jsonl` 保存主库记录
- `curated/assets/audit_queue.jsonl` 保存待人工复核记录
- `curated/assets/research_assets.parquet` 供分析和批量处理
- DuckDB 视图供 PIT 特征查询
- `data/catalog/catalog.db` 作为统一 SQLite WAL + FTS5 权威库

FastAPI 后端读取统一数据库，提供 `/api/v1/assets`、`/api/v1/raw`、`/api/v1/schema`、`/api/v1/health`、`/llms.txt` 和 `/api-docs.md`。前端通过 REST 接口筛选资产、查看证据和打开原文，前端页面不承担清洗或门禁逻辑。

## 3. 架构和数据流

```mermaid
flowchart LR
  subgraph M1[模块一 采集基建]
    C[connectors]
    E[RawEnvelope]
    C --> E
  end
  subgraph R[Raw Zone]
    Q[QualityGate]
    RAW[data/raw 不可变分区]
    QUAR[data/quarantine + quarantine_log]
    E --> Q
    Q -->|pass| RAW
    Q -->|fail| QUAR
  end
  subgraph M3[模块三 解析与研究资产]
    D[CleanedDocument]
    K[DocumentChunk]
    P[分级解析 Tier 1/Tier 2]
    S[Prompt 两阶段抽取]
    G[8 个硬门禁]
    H[JSONL shards]
    M[merge_asset_shards]
    RAW --> P --> D --> K --> S --> G --> H --> M
  end
  subgraph OUT[统一出口]
    J[research_assets.jsonl / audit_queue.jsonl]
    PQ[Parquet + DuckDB]
    DB[(catalog.db SQLite WAL + FTS5)]
    API[FastAPI /api/v1]
    UI[独立前端工作台]
    M --> J
    M --> PQ
    M --> DB
    DB --> API --> UI
  end
```

## 4. v10 八个硬门禁

门禁顺序从数据身份到研究有效性逐步收紧。任一硬门禁失败都会保留原记录和原因，并将其送入 `review_queue`。

| 编号 | 门禁 | 核心检查 | 失败处理 |
|---:|---|---|---|
| 1 | 来源与 provenance | `evidence_quotes` 至少有一条，`raw_id`、`doc_id` 和引用文本齐全，页码尽量保留 | `missing_evidence_provenance` 或引用未核验 |
| 2 | Schema / 类型 | `ResearchAsset` 可实例化，类别只能是 `factor` 或 `methodology`，频率归一化到受支持枚举 | 结构错误拒绝，字段异常进入审校 |
| 3 | 公式存在性 | 具体因子需要非占位公式，长度至少 12 个字符。不能用 `...`、伪公式或泛化描述填充 | `formula_empty_or_terse` 或伪公式原因 |
| 4 | KaTeX 严格验证 | 使用前端 vendored KaTeX 和 `throwOnError: true` 编译，Node 不可用也视为验证失败 | `katex_validation_failed`，保持 fail-closed |
| 5 | `symbol_alignment_gate` | `compute_symbol_alignment` 比较公式符号和 `indicator_explanations` 的 `symbol/name`。关键符号不能全部缺失，分数由可解释映射决定 | 低分记录进入审校，不伪造变量解释 |
| 6 | `chinese_prose_gate` | `method_overview` 与假设摘要必须有足够中文实质内容。检测模板化前缀和重复套话 | `templated_overview_prefix` 或中文正文不足 |
| 7 | shard 克隆阻断 | 同一 shard 内三个及以上不同标题复用同一归一化公式时，全部标记 `template_cloned_formula`。模板化 overview 前缀也一并识别 | 记录保留在 `review_queue`，不允许被去重吞掉 |
| 8 | 证据与实证 grounding | 引用须能在来源正文中核验。S 级还要求真实实证指标，构造步骤、指标解释和资产适用性要完整 | `quote_not_verified_in_source` 或降级到 A/B |

门禁 5 和门禁 6 的纯函数位于 `research_hub.curated.quality_gates`。它们不调用模型、不读全库，适合在 worker 和 CI 中重复执行。

## 5. 质量分层

`compute_quality_tier(asset, katex_valid=True)` 返回 `quality_tier`、`symbol_alignment_score` 和 `has_empirical_metrics`。分层是审校优先级，不替代八个硬门禁。`review_queue` 记录不会被评为 S 或 A。

| 等级 | 判定条件 |
|---|---|
| S | KaTeX 通过，非泛称或占位标题，符号对齐分数至少 `0.70`，中文正文通过，公式长度至少 12，存在实证指标，来源引用长度至少 12，且不在 `review_queue` |
| A | KaTeX 通过，非泛称或占位标题，符号对齐分数至少 `0.60`，中文正文通过，公式长度至少 12，至少 2 个构造步骤和 2 个指标解释，且不在 `review_queue` |
| B | 未达到 S/A 的其余结构化记录。保留完整证据和失败原因，等待人工修订或补充数据 |

实证指标由 `empirical_metrics` 判断。指标为空、只有泛化结论或只有模板字段时不能满足 S 级 grounding。

## 6. 目录、CLI 和运行边界

| 目录或模块 | 职责 |
|---|---|
| `src/research_hub/common/` | 强类型契约、配置、时间和数据库 schema |
| `src/research_hub/collectors/` | connector、认证、HTTP 和采集状态矩阵 |
| `src/research_hub/raw_store/` | RawStore、QualityGate、目录视图、统一数据库和原始资料 API |
| `src/research_hub/curated/cleaners/` | PDF/HTML 清洗、分块、页级解析 |
| `src/research_hub/curated/extractors/` | Prompt、抽取、公式、去重和 shard 合流 |
| `src/research_hub/curated/quality_gates.py` | v10 纯函数门禁和质量分层 |
| `configs/prompts/` | 固定 Prompt 注册表和版本说明 |
| `data/catalog/catalog.db` | 原始层与 curated 层统一权威关系库 |

常用命令如下。

```bash
# 采集和状态
rhub ingest status-matrix
rhub ingest run --source em_quant_tech_reports --limit 20

# 清洗、抽取和合流
rhub curated clean --source-type report
rhub curated synthesize --output-shard data/curated/assets/shards/worker.jsonl
rhub curated merge-shards --shards-dir data/curated/assets/shards
rhub curated sync-db

# 服务和自描述
rhub serve --host 127.0.0.1 --port 8765
curl -s http://127.0.0.1:8765/llms.txt
curl -s 'http://127.0.0.1:8765/api/v1/assets?category=factor&freq=minute&limit=20'
```

`merge-shards` 可以重复执行。已归档 shard 不会再次消费，同一 `asset_id` 采用幂等覆盖。数据库同步在事务中刷新资产、来源和 FTS5 索引，失败时由 SQLite 回滚。

## 7. 数据迁移、筛选和验证

旧版 JSONL、Parquet 或 factor-lab 导出包先经过 `UnifiedResearchDB.sync_from_curated`，再进入 `research_assets`、`asset_sources` 和 `research_assets_fts`。迁移保留主库和审校队列，按 `asset_id` 去重，并把证据中的 `raw_id/doc_id` 写入来源连接表。迁移脚本必须支持临时目录运行，不能依赖仓库中的真实 `data/`。

API 查询支持 `category`、`asset_class`、`freq`、`verification_status`、`subtype`、`domain` 和全文 `q`。资产范围由 `classify_asset_classes` 归一化到 A 股、港股、商品期货、股指期货/期权、债券/利率、ETF、海外资产和通用跨资产。频率由 `classify_freq_bucket` 归一化到 tick、分钟、小时、日、周、月和 other。FTS5 负责较长查询，短中文词回退到安全的 `LIKE` 查询。

每个版本至少运行三类回归测试。

1. 纯函数门禁测试，覆盖符号三元组、低对齐、真实希腊符号、模板前缀和 S/A/B 分层。
2. shard 合流集成测试，覆盖克隆公式阻断、归档、幂等重复运行和统一数据库写入。
3. 临时数据库迁移与筛选测试，覆盖 JSONL/Parquet 冷启动、来源联表、FTS5、资产类别和频率筛选。

测试只使用 `tmp_path` 和小型合成记录。真实研报、登录态、模型权重和网络服务不属于单元测试依赖。

