# Research Hub · 统一投研数据库与 REST API 文档

> 本文档面向外部研究渠道、量化回测平台、本地脚本以及 AI Agent。
> 只要本机运行研报台服务（默认 `http://127.0.0.1:8765`），任何外部渠道**只需拿到 `localhost` 地址**，访问以下自发现入口即可立即了解全部库表结构、实时数据量、筛选枚举与调用契约，快速展开后续研究。

---

## 1. 自发现入口（Localhost Discovery Entrypoints）

假设服务运行在 `http://127.0.0.1:8765`（可使用 `rhub serve` 或 `rhub serve --api-only` 启动）：

| 入口 URL | 格式 | 适用场景 |
|---|---|---|
| `GET http://127.0.0.1:8765/llms.txt` | `text/markdown` | **首选（AI Agent / 新渠道接入）**：动态输出实时库表行数、字段字典、标准枚举、全部端点及可运行 `curl`/`Python` 示例 |
| `GET http://127.0.0.1:8765/api-docs.md` | `text/markdown` | 人类可读的实时 Markdown 版 API 与数据库说明书（与 `/llms.txt` 同步） |
| `GET http://127.0.0.1:8765/api/v1/schema` | `application/json` | 机器可读的 JSON 自描述清单（含 `service`, `database`, `enums`, `live_summary`, `endpoints`, `quickstart`） |
| `GET http://127.0.0.1:8765/docs` | Interactive HTML | Swagger UI 交互式调试界面（按功能分组） |
| `GET http://127.0.0.1:8765/openapi.json` | OpenAPI 3.1 JSON | 自动生成客户端 SDK 或导入 Postman / Apifox |
| `GET http://127.0.0.1:8765/api/v1/health` | `application/json` | 服务健康状态、运行模式（`fullstack_static` / `api_only`）及各表实时行数 |

> 跨域与嵌入式支持：默认开启 `CORSMiddleware`（支持 `RHUB_CORS_ORIGINS` 环境变量配置，默认 `*`），且响应头设置 `Content-Security-Policy: frame-ancestors *`（不设 `X-Frame-Options: DENY`），可直接通过 `<iframe>` 嵌入其他工作台或跨端口调用。

---

## 2. 统一数据库架构（SQLite 3 WAL + FTS5）

所有原始资料（Raw Zone）与结构化因子/方法论（Curated Assets）统一存储在单个权威关系型数据库文件：**`data/catalog/catalog.db`**。

| 表名 | 分层 | 主键 | 职责说明 |
|---|---|---|---|
| `research_assets` | Curated | `asset_id` | 统一研究资产主表，严格按 `asset_category` 拆分为 `factor`（具体因子）与 `methodology`（方法论），含 LaTeX 公式、变量解释、构造步骤、实证指标、图表引用与复现数据规格 |
| `asset_sources` | Curated | `id` | 资产与原始研报的标准化关联表（1:N，支持多篇研报聚证去重溯源及精确 `pdf_page` 页码跳转） |
| `research_assets_fts` | Curated Index | `asset_id` | 基于 FTS5 `trigram` 的全文检索虚拟表（≥3 字走 FTS5，1~2 字中文自动回退线性 `LIKE`） |
| `curated_documents` | Curated | `doc_id` | 清洗后的标准 Markdown 文档台账（关联 `raw_items.raw_id`） |
| `prompt_runs` | Audit | `run_id` | 本地大模型（MLX/LLM）抽取与聚证合成批次审计日志 |
| `raw_items` | Raw | `raw_id` | 不可变原始文件台账（PDF/HTML/JSON/CSV/新闻/政策/行情快照），含 `content_sha256` 去重与版本链 |
| `attachments` | Raw | `attachment_id` | 原始资料关联附件表（图片、原文快照、表格、音频/字幕等） |
| `quarantine_log` | Raw Audit | `quarantine_id` | 质检拦截与隔离区日志（空文件、损坏 PDF、反爬占位页等） |

---

## 3. 核心筛选维度与标准枚举（具体因子 & 方法论通用）

研报台对「具体因子（`factor`）」与「方法论（`methodology`）」统一提供以下三大标准化筛选维度，且 `GET /api/v1/assets` 返回的 `kpi.by_asset_class` 与 `kpi.by_freq_bucket` 会**按当前所选 `category` 精确聚合计数**。

### 3.1 资产范围（`asset_class`）

| 代码 (`code`) | 中文标签 | 覆盖范围示例 |
|---|---|---|
| `a_share` | A股 / 股票 | 全A、沪深300、中证500/1000、上证50、万得全A、申万行业指数、北证 |
| `hk_equity` | 港股 / 港股通 | 港股、港股通、恒生指数 |
| `commodity_futures` | 商品期货 / CTA | 商品期货、CTA、螺纹、原油、黄金、南华商品 |
| `index_derivatives` | 股指期货 / 期权 | 股指期货、期权、衍生品、VIX、PCR、SKEW、基差、隐含波动率曲面 |
| `rates_bond` | 债券 / 利率 | 国债、利率债、美债、中债、CGB、OTR、可转债、2Y/5Y/10Y/30Y、DR007 |
| `etf` | ETF / 基金 | ETF、公募基金、LOF |
| `overseas_equity` | 海外股票 / 期货 | 美股、NASDAQ、S&P、SPY、ES、AAPL/BAC 等海外标的 |
| `agnostic` | 通用 / 跨资产 | 无特定资产限制、多资产通用方法论或可跨资产迁移因子 |

> 每条资产对象均附带计算字段 `asset_classes: list[str]`（支持多标签匹配）与 `freq_bucket: str`。

### 3.2 频率范围（`freq`）

| 代码 (`code`) | 中文标签 | 匹配规则 |
|---|---|---|
| `tick` | 逐笔 / Tick | `tick` / `level2` / `l2` / `l3` / `orderbook` / 逐笔盘口 |
| `minute` | 分钟频 (1m~30m) | `1m` / `3m` / `5m` / `10m` / `15m` / `30m` / `minute` / `intraday` / 分钟 |
| `hourly` | 小时频 (1h~4h) | `1h` / `2h` / `4h` / `60m` / `hourly` / 小时 |
| `daily` | 日频 (Daily) | `daily` / `1d` / 日频 |
| `weekly` | 周频 (Weekly) | `weekly` / `1w` / 周频 |
| `monthly` | 月频 (Monthly) | `monthly` / `1M` / 月频 |
| `other` | 季频 / 事件 / 其他 | `quarterly` / `event` / `unknown` / 年度等 |

> 同时兼容传入精确频率字符串（如 `freq=1m` 或 `freq=5m`）。

### 3.3 验证状态（`verification_status`）

- `untested`：待检验
- `ready_for_test`：可复现 / 待回测
- `verified`：已验证有效
- `falsified`：已证伪
- `archived`：已归档

---

## 4. REST API 端点总览（`/api/v1/*`，全部向后兼容 `/api/*`）

### 4.1 发现与健康检查
- `GET /llms.txt` — AI Agent / 外部渠道自描述 Markdown 说明书
- `GET /api-docs.md` — 实时 Markdown API 与数据库结构文档
- `GET /api/v1/schema` — 实时 JSON Schema 清单
- `GET /api/v1/health` — 服务模式与数据库各表统计

### 4.2 研究资产（具体因子 & 方法论）
- `GET /api/v1/assets` — 多维检索与分页（参数：`category`, `asset_class`, `freq`, `verification_status`, `q`, `subtype`, `domain`, `asset_scope`, `target_asset`, `audit_status`, `sort_by`, `limit`, `offset`）
- `GET /api/v1/assets/{asset_id}` — 获取单条完整研究笔记（含 LaTeX 公式、实证指标/图表、联表补全的原始 PDF 路径）
- `PATCH /api/v1/assets/{asset_id}` — 单条修改状态/备注/跨类纠偏（`factor` ↔ `methodology`）/归档，并原子回写 JSONL + Parquet
- `POST /api/v1/assets/{asset_id}/verify` — 提交回测验证结果与绩效指标
- `POST /api/v1/assets/batch-action` — 批量整理（`action`: `set_status` | `reclassify` | `archive` | `export`）
- `GET /api/v1/assets/{asset_id}/export` — 导出单条资产 JSON 迁移包
- `POST /api/v1/assets/export-batch` — 批量导出资产 JSON 迁移包
- `GET /api/v1/curated/file/{rel_path}` — 只读获取实证图表 PNG（防路径穿越）

### 4.3 原始资料库（Raw Zone）
- `GET /api/v1/raw`（别名 `/api/v1/search`）— 全文检索原始资料
- `GET /api/v1/raw/{raw_id}` — 原始资料元数据与 ETL 状态
- `GET /api/v1/raw/{raw_id}/file` — 流式获取原始 PDF/图片/CSV/JSONL 单行（支持 PDF Range）
- `GET /api/v1/raw/{raw_id}/preview` — 结构化预览
- `POST /api/v1/raw/{raw_id}/open` / `reveal` — 本机打开或在 Finder 中定位

### 4.4 监控统计、Prompt 与维护
- `GET /api/v1/stats`、`GET /api/v1/runs`、`GET /api/v1/quarantine`、`GET /api/v1/sources/matrix`
- `GET /api/v1/charts/overview`、`GET /api/v1/charts/market-curves`
- `GET /api/v1/prompts` — 本地大模型固定 Prompt 注册表与 `prompt_runs` 运行记录
- `POST /api/v1/db/sync` — 幂等同步 `curated/` 至 SQLite
- `POST /api/v1/catalog/rebuild` — 重建静态 Markdown 目录视图

---

## 5. 快速调用示例

### cURL
```bash
# 拉取实时自描述文档
curl -s http://127.0.0.1:8765/llms.txt

# 筛选 A 股分钟频具体因子
curl -s "http://127.0.0.1:8765/api/v1/assets?category=factor&asset_class=a_share&freq=minute&limit=20" | jq .

# 筛选逐笔/Tick 频率的方法论
curl -s "http://127.0.0.1:8765/api/v1/assets?category=methodology&freq=tick&limit=20" | jq .
```

### Python (`requests`)
```python
import requests

BASE = "http://127.0.0.1:8765"

# 1. 自动发现库表结构与枚举
schema = requests.get(f"{BASE}/api/v1/schema").json()
print(schema["database"]["table_counts"])

# 2. 批量获取具体因子（含公式、指标解释、构造步骤、实证指标与原文 PDF 链接）
resp = requests.get(
    f"{BASE}/api/v1/assets",
    params={"category": "factor", "asset_class": "a_share", "freq": "daily", "limit": 50},
).json()
for item in resp["items"]:
    print(item["asset_id"], item["title"], item["asset_classes"], item["freq_bucket"])
```
