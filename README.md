# Research Hub (`rhub`) · QuantLab

统一的多源研报与财经资讯数据基建（Mac Studio Apple Silicon 优化，前后端彻底分离，数据统一入库）：

- **直接可用的因子与方法论知识快照（已随 Git 同步）**：[`knowledge_base/`](knowledge_base/README.md) —— 直接提供经 100% KaTeX 校验与 5 并发 `Codex 6.3 Astra Medium` 全库深度精洗的 **1,181 条具体因子 + 323 条方法论（共 1,504 条主库资产，`Tier S + Tier A` 占比 100.0%，`0` 条 Tier B，平均符号对齐率 97.6%，0 英文水话/0 通用假符号表）**（`factors.parquet` / `factors.jsonl`、`methodologies.parquet` / `methodologies.jsonl`、`FACTORS_INDEX.md`、`METHODOLOGIES_INDEX.md`），克隆本仓库后即可在任意外部项目直接 `pd.read_parquet` / DuckDB 使用，而原始 PDF、SQLite 与登录态继续严格隔离在 `.gitignore` 的 `data/` 中。
- **三阶段工程与研究质量方法论契约**：[`docs/PIPELINE_METHODOLOGY.md`](docs/PIPELINE_METHODOLOGY.md) —— 完整定义阶段一（采集与 Raw Zone 质检）、阶段二（分级解析与统一数据库）、阶段三（8 大 fail-closed 硬门禁、`tier_s_empirical / tier_a_verified / tier_b_basic` 质量分层、零杜撰实证核验与去重服务）。

1. **模块一 · 多元采集基建 (`rhub ingest`)**：覆盖 44 个配置信源（含 **发现报告 `fxbaogao.com` 无头持久化 VIP 基建**、东财高频/量价/技术分析/择时/因子专题 `em_quant_tech_reports`、官方政策与智库 11/11、公开券商研报与公告 PDF、5 大 7×24 高频快讯、国债期货 1m/5m/日K 与中美宏观数值 5/5、本地收件箱、微信读书/B站/YouTube/DM）。
2. **模块二 · 统一数据库与前后端分离研报台 (`rhub raw` + `rhub serve` + `frontend/`)**：不可变 `data/raw/` 分区、Quality Gate 隔离、**统一 SQLite WAL + FTS5 数据库 `data/catalog/catalog.db`**（同时承载原始层与结构化因子/方法论/来源/Prompt 运行记录全量表）、纯 REST 后端 `/api/v1/*`（零 Jinja2）与**独立可灵活嵌入的 ES Modules 前端 `frontend/`**（暖白出版级阅读、`具体因子 / 方法论` 严格双分栏、`查看原文`、静默 `批量整理`、只读 `Prompt 规范` 视图及 `?embed=1&hideNav=1` iframe 嵌入协议）。
3. **模块三 · 固定本地大模型 Prompt 中心 + 分级解析与原子化合成 (`rhub curated` + `ResearchHub` SDK)**：所有本地大模型清洗与合成 Prompt 统一沉淀于 [`configs/prompts/local_llm_prompts.yaml`](configs/prompts/local_llm_prompts.yaml)（详见 [`configs/prompts/README.md`](configs/prompts/README.md)）；基于 Apple Silicon **MLX (`Qwen2.5-14B-Instruct-4bit`)** 严格拆分 `具体因子`（One Factor = One Record）与 `方法论`（含 ML/DL 因子挖掘、特征筛选、回测评估、系统技术框架），内置原文数字真实性校验、反模板泄露拦截、原文实证图表裁切与跨报告无损去重，自动同步写入 `catalog.db` + Parquet/DuckDB。

---

## 快速运维命令

```bash
# 1. 查看全基建启动状态矩阵
.venv/bin/rhub ingest status-matrix

# 2. 发现报告 (fxbaogao.com) 与高频/技术研报采集（默认静默无头）
.venv/bin/rhub ingest fxbaogao doctor
.venv/bin/rhub ingest fxbaogao search "高频 量价" --limit 15
.venv/bin/rhub ingest run --source em_quant_tech_reports --limit 20 --max-pages 30
.venv/bin/rhub ingest run --group news --limit 20

# 3. 本地 Mac Studio MLX 14B 固定 Prompt 全篇合成、分类纠偏与统一入库
.venv/bin/rhub curated clean --source-type report
.venv/bin/rhub curated synthesize --figures --max-factors-per-doc 4
.venv/bin/rhub curated reclassify-and-clean
.venv/bin/rhub curated sync-db

# 4. 启动前后端分离研报台与自描述 API 文档
.venv/bin/rhub serve --host 127.0.0.1 --port 8765            # 默认：REST API + 托管独立前端 http://127.0.0.1:8765
.venv/bin/rhub serve --api-only --host 127.0.0.1 --port 8765 # 纯 REST API 模式（供独立部署或外部平台嵌入调用）

# 给其他平台 / AI Agent 只需提供以下 localhost 地址即可自动掌握完整数据库结构与接口（详见 docs/API.md）：
#   http://127.0.0.1:8765/llms.txt       (推荐：Markdown 全量表结构、枚举、实时计数与 curl/Python 示例)
#   http://127.0.0.1:8765/api/v1/schema  (结构化 JSON 元数据与实时快照)
#   http://127.0.0.1:8765/docs           (Swagger 交互式调试文档)
# 嵌入其他平台示例（隐藏顶部导航，直接展示具体因子库）：
#   http://127.0.0.1:8765/?embed=1&hideNav=1&view=factors

# 5. 重建静态 Markdown 目录与历史大文件流式补灌
.venv/bin/rhub raw catalog rebuild
.venv/bin/rhub raw backfill wechat-json /path/to/articles_full.json
```

## 外部项目迁移复用（Python SDK）

```python
from research_hub import ResearchHub

hub = ResearchHub.open("./data/curated")
# 筛选技术分析/高频领域、跨资产通用或数据已就绪的可验证假设
assets = hub.query_assets(domain=["technical_analysis", "rates_bond"])
# 一键导出迁移实验包（hypothesis.json + evidence_card.md + required_features_pit.parquet + feature_manifest.csv）
hub.export_hypothesis_pack([a.asset_id for a in assets[:5]], "./external_backtest/exp_001")
```
