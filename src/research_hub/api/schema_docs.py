"""Self-describing API & Unified Database Schema discovery payload and Markdown renderer.

Powers:
  - `GET /api/v1/schema` (and `/api/schema`): live JSON discovery manifest
  - `GET /llms.txt`: AI-agent & external-channel self-describing Markdown spec
  - `GET /api-docs.md`: human & machine readable live API + DB documentation
"""

from __future__ import annotations

from typing import Any

from research_hub.raw_store.store import RawStore
from research_hub.raw_store.unified_db import (
    ASSET_CLASS_LABELS,
    ASSET_CLASS_ORDER,
    FREQ_BUCKET_LABELS,
    FREQ_BUCKET_ORDER,
    UnifiedResearchDB,
)

_TABLE_SPECS: list[dict[str, str]] = [
    {
        "name": "research_assets",
        "layer": "curated",
        "primary_key": "asset_id",
        "description": "统一研究资产主表（严格按 asset_category 拆分为具体因子 factor 与方法论 methodology，含公式、指标解释、构造步骤、实证指标与图表引用）。",
    },
    {
        "name": "asset_sources",
        "layer": "curated",
        "primary_key": "id",
        "description": "研究资产与原始研报/文档的标准化关联表（支持多篇研报无损聚证去重溯源及精确 PDF 页码定位）。",
    },
    {
        "name": "research_assets_fts",
        "layer": "curated_index",
        "primary_key": "asset_id (UNINDEXED)",
        "description": "基于 SQLite FTS5 trigram 分词的全文检索虚拟表，支持中英文 3 字及以上快速检索（1~2 字自动回退线性 LIKE）。",
    },
    {
        "name": "curated_documents",
        "layer": "curated",
        "primary_key": "doc_id",
        "description": "清洗后的标准 Markdown 文档台账（1:1 或 N:1 关联 raw_items）。",
    },
    {
        "name": "prompt_runs",
        "layer": "audit",
        "primary_key": "run_id",
        "description": "本地大模型（MLX/LLM）聚证合成与抽取批次审计日志。",
    },
    {
        "name": "raw_items",
        "layer": "raw",
        "primary_key": "raw_id",
        "description": "原始资料不可变台账（PDF/HTML/JSON/CSV/新闻/政策/行情快照），含内容哈希去重、版本链与存储路径。",
    },
    {
        "name": "attachments",
        "layer": "raw",
        "primary_key": "attachment_id",
        "description": "原始资料关联附件表（图片、原文快照、补充表格、音频/字幕等）。",
    },
    {
        "name": "quarantine_log",
        "layer": "raw_audit",
        "primary_key": "quarantine_id",
        "description": "质检拦截与隔离区日志（空文件、损坏 PDF、反爬占位页等）。",
    },
]

_COLUMN_DESCRIPTIONS: dict[str, str] = {
    "asset_id": "研究资产唯一主键 ID",
    "canonical_asset_id": "去重合并后的规范主键 ID",
    "asset_category": "顶层大类：'factor'（具体因子）或 'methodology'（方法论）",
    "asset_type": "细粒度资产类型（factor / methodology / signal_rule / hypothesis）",
    "factor_subtype": "具体因子子类型（high_freq_volume_price / microstructure / technical_pattern / macro_rates / cross_asset / fundamental）",
    "methodology_subtype": "方法论子类型（feature_selection / ml_modeling / backtest_eval / portfolio_construction / technical_framework）",
    "granularity": "颗粒度（single_factor / framework 等）",
    "domain": "研究领域（rates_bond / equity / high_freq / technical_analysis / macro / futures / multi_asset 等）",
    "horizon_and_freq": "原始标注数据频率（tick / 1m / 5m / 15m / 1h / daily / weekly / monthly / quarterly / event）",
    "title": "规范化标题",
    "subtitle": "副标题 / 核心机制概括",
    "summary": "简明摘要",
    "phenomenon_or_factor": "核心市场现象或因子定义",
    "core_hypothesis": "核心研究假设（可证伪陈述）",
    "hypothesis_rationale": "经济学或微观结构机理说明",
    "method_overview": "方法与模型概述",
    "formula_latex": "标准 LaTeX 数学公式（可由 KaTeX 渲染）",
    "formula_or_logic": "纯文本公式或伪代码逻辑",
    "indicator_explanations_json": "公式变量与指标定义列表（JSON 数组）",
    "construction_steps_json": "分步构造流程（JSON 数组）",
    "empirical_summary": "原文实证结论摘要",
    "empirical_sample_period": "实证回测样本区间",
    "empirical_universe": "实证测试标的池/样本空间",
    "empirical_metrics_json": "实证绩效指标列表（IC / ICIR / 年化收益 / 夏普等，JSON 数组）",
    "empirical_figures_json": "裁剪后的实证图表 PNG 引用列表（JSON 数组，通过 /api/v1/curated/file/{rel_path} 获取）",
    "applicable_markets_and_regimes": "适用市场环境与体制说明",
    "is_asset_agnostic": "是否通用跨资产（1=通用，0=特定资产）",
    "asset_applicability_note": "适用资产范围说明",
    "target_assets_json": "适用标的列表（JSON 数组）",
    "inputs_required_json": "所需基础数据指标列表（JSON 数组）",
    "reproduction_data_spec_json": "复现数据规格清单（字段、频率、最小历史长度、本地可用性，JSON 数组）",
    "missing_params_json": "原文未明示或需敏感性测试的参数列表（JSON 数组）",
    "expected_direction": "预期信号方向",
    "applicable_regime": "有效市场环境",
    "failure_conditions": "失效条件与风险提示",
    "evidence_quotes_json": "原文证据摘录列表（JSON 数组）",
    "publish_datetime": "研报发布时间",
    "faithfulness_status": "忠实度核验状态",
    "audit_status": "队列与归档状态（main / approved / archived / audit_queue / review_queue / rejected）",
    "reject_reason": "拒绝或移入审核队列原因",
    "confidence": "抽取置信度（0~1）",
    "quality_tier": "确定性质量分层（tier_s_empirical=实证充分，tier_a_verified=已核验，tier_b_basic=基础）",
    "symbol_alignment_score": "公式变量与指标解释的符号对齐度（0~1）",
    "has_empirical_metrics": "是否存在有效实证指标（1=是，0=否）",
    "extractor_meta_json": "抽取器元数据（模型、类型、耗时等，JSON 对象）",
    "prompt_version": "生成所用的 Prompt 版本号",
    "model_name": "生成所用的模型名称",
    "verification_status": "人工/回测验证状态（untested / ready_for_test / verified / falsified / archived）",
    "verification_note": "验证备注与回测结论",
    "data_readiness_score": "本地数据就绪度评分（0.0 ~ 1.0）",
    "merged_from_ids_json": "聚证去重合并来源 ID 列表（JSON 数组）",
    "member_titles_json": "合并前的原始候选标题列表（JSON 数组）",
    "source_report_count": "关联出处研报篇数",
    "tags_json": "标签列表（JSON 数组）",
    "backtest_refs_json": "关联回测验证记录与绩效指标（JSON 数组）",
    "created_at": "创建时间（ISO-8601）",
    "updated_at": "最后更新时间（ISO-8601）",
    "raw_id": "原始资料唯一 ID（关联 raw_items.raw_id）",
    "doc_id": "清洗文档 ID（关联 curated_documents.doc_id）",
    "source_id": "采集信源标识（如 fxbaogao_legacy / eastmoney_kline）",
    "source_type": "信源大类（report / policy / wechat / news / media / market_data）",
    "source_name": "信源中文名称",
    "author_or_org": "作者或研究机构",
    "raw_rel_path": "原始文件相对 data/ 路径",
    "file_ext": "文件扩展名（pdf / html / json / csv / md 等）",
    "mime_type": "MIME 类型",
    "byte_length": "原始文件字节长度",
    "content_sha256": "内容 SHA-256 哈希（用于去重与完整性校验）",
    "pdf_page": "PDF 绝对页码（1-indexed）",
    "report_page": "研报页脚印刷页码",
    "quote": "原文摘录",
    "is_primary": "是否主出处（1=主出处，0=补充出处）",
    "run_id": "运行批次 ID",
    "prompt_key": "Prompt 模板键名",
    "docs_processed": "本批次处理文档数",
    "factors_created": "本批次产出具体因子数",
    "methodologies_created": "本批次产出方法论数",
    "quarantine_id": "隔离记录 ID",
    "reason_code": "质检拦截原因码",
    "resolved_status": "隔离处置状态（open / reprocessed / discarded）",
}

_ENUMS_SPEC: dict[str, list[dict[str, str]]] = {
    "category": [
        {"code": "factor", "label": "具体因子", "en": "Concrete Factor"},
        {"code": "methodology", "label": "方法论", "en": "Research Methodology"},
        {"code": "all", "label": "全部", "en": "All Categories"},
    ],
    "asset_class": [
        {"code": code, "label": ASSET_CLASS_LABELS[code], "en": code.replace("_", " ").title()}
        for code in ASSET_CLASS_ORDER
    ],
    "freq": [
        {"code": code, "label": FREQ_BUCKET_LABELS[code], "en": code.title()}
        for code in FREQ_BUCKET_ORDER
    ],
    "verification_status": [
        {"code": "untested", "label": "待检验", "en": "Untested"},
        {"code": "ready_for_test", "label": "可复现 / 待回测", "en": "Ready for Backtest"},
        {"code": "verified", "label": "已验证有效", "en": "Verified"},
        {"code": "falsified", "label": "已证伪", "en": "Falsified"},
        {"code": "archived", "label": "已归档", "en": "Archived"},
    ],
    "quality_tier": [
        {"code": "tier_s_empirical", "label": "实证充分", "en": "Empirical"},
        {"code": "tier_a_verified", "label": "已核验", "en": "Verified"},
        {"code": "tier_b_basic", "label": "基础", "en": "Basic"},
    ],
    "factor_subtype": [
        {"code": "high_freq_volume_price", "label": "高频量价", "en": "High-Freq Volume/Price"},
        {"code": "microstructure", "label": "微观结构 / 订单簿", "en": "Market Microstructure"},
        {"code": "technical_pattern", "label": "技术形态 / 趋势", "en": "Technical Pattern"},
        {"code": "macro_rates", "label": "宏观 / 利率", "en": "Macro & Rates"},
        {"code": "cross_asset", "label": "跨资产 / 轮动", "en": "Cross-Asset"},
        {"code": "fundamental", "label": "基本面 / 财务", "en": "Fundamental"},
    ],
    "methodology_subtype": [
        {"code": "feature_selection", "label": "特征筛选 / 降维", "en": "Feature Selection"},
        {"code": "ml_modeling", "label": "机器学习 / 深度学习建模", "en": "ML/DL Modeling"},
        {"code": "backtest_eval", "label": "回测评估 / 防过拟合", "en": "Backtest & Evaluation"},
        {"code": "portfolio_construction", "label": "组合构建 / 权重优化", "en": "Portfolio Construction"},
        {"code": "technical_framework", "label": "系统化技术分析框架", "en": "Technical Framework"},
    ],
}


def _build_endpoints_catalog(base_url: str) -> list[dict[str, Any]]:
    base = base_url.rstrip("/")
    return [
        {
            "method": "GET",
            "path": "/llms.txt",
            "tag": "Discovery & Schema",
            "summary": "AI Agent 与外部渠道自描述 Markdown 说明书（含实时表行数、字段字典、枚举与示例）",
            "parameters": [],
            "example_url": f"{base}/llms.txt",
            "response_shape": "text/markdown (UTF-8)",
        },
        {
            "method": "GET",
            "path": "/api-docs.md",
            "tag": "Discovery & Schema",
            "summary": "实时渲染的完整 Markdown API 与数据库结构文档（与 /llms.txt 同步）",
            "parameters": [],
            "example_url": f"{base}/api-docs.md",
            "response_shape": "text/markdown (UTF-8)",
        },
        {
            "method": "GET",
            "path": "/api/v1/schema",
            "tag": "Discovery & Schema",
            "summary": "返回机器可读的 JSON 自描述清单（服务信息、8张表列字典、标准枚举、实时统计、端点清单与 Quickstart）",
            "parameters": [],
            "example_url": f"{base}/api/v1/schema",
            "response_shape": "{service, database, enums, live_summary, endpoints, quickstart}",
        },
        {
            "method": "GET",
            "path": "/api/v1/health",
            "tag": "Discovery & Schema",
            "summary": "服务健康检查、运行模式与数据库各表实时行数统计",
            "parameters": [],
            "example_url": f"{base}/api/v1/health",
            "response_shape": "{status, version, mode, serve_frontend, frontend_mounted, db}",
        },
        {
            "method": "GET",
            "path": "/api/v1/assets",
            "tag": "Research Assets",
            "summary": "统一检索具体因子与方法论（支持 FTS5/短中文检索、资产范围 asset_class、频率桶 freq、状态 verification_status 及按当前大类聚合的分面计数）",
            "parameters": [
                "category (factor|methodology|all)",
                "asset_class (a_share|hk_equity|commodity_futures|index_derivatives|rates_bond|etf|overseas_equity|agnostic)",
                "freq (tick|minute|hourly|daily|weekly|monthly|other 或精确值如 1m/5m)",
                "verification_status (untested|ready_for_test|verified|falsified|archived)",
                "quality_tier (tier_s_empirical|tier_a_verified|tier_b_basic)",
                "has_empirical (true|false)",
                "q (关键词：>=3字走 FTS5，1~2字中文走 LIKE)",
                "subtype / domain / asset_type / asset_scope / target_asset / min_readiness / audit_status / extractor / sort_by / limit / offset",
            ],
            "example_url": f"{base}/api/v1/assets?category=factor&asset_class=a_share&freq=minute&limit=20",
            "response_shape": "{total, limit, offset, kpi: {factor_count, methodology_count, by_asset_class, by_freq_bucket, ...}, items: [ResearchAsset]}",
        },
        {
            "method": "GET",
            "path": "/api/v1/assets/{asset_id}",
            "tag": "Research Assets",
            "summary": "获取单条因子或方法论的完整出版级研究笔记（含 LaTeX 公式、变量解释、构造步骤、实证指标/图表、联表补全的原始 PDF 出处）",
            "parameters": ["asset_id (path)"],
            "example_url": f"{base}/api/v1/assets/{{asset_id}}",
            "response_shape": "{asset_id, asset_category, asset_classes, freq_bucket, title, formula_latex, indicator_explanations, construction_steps, empirical_metrics, empirical_figures, evidence_quotes, ...}",
        },
        {
            "method": "PATCH",
            "path": "/api/v1/assets/{asset_id}",
            "tag": "Research Assets",
            "summary": "单条更新验证状态、备注、跨类纠偏（factor <-> methodology）、子类型或归档状态，并原子同步回写 JSONL/Parquet",
            "parameters": ["asset_id (path)", "body: {verification_status?, verification_note?, asset_category?, factor_subtype?, methodology_subtype?, audit_status?, backtest_refs?}"],
            "example_url": f"{base}/api/v1/assets/{{asset_id}}",
            "response_shape": "{ok: true, asset: ResearchAsset}",
        },
        {
            "method": "POST",
            "path": "/api/v1/assets/{asset_id}/verify",
            "tag": "Research Assets",
            "summary": "提交回测验证结论与绩效指标并追加到 backtest_refs",
            "parameters": ["asset_id (path)", "body: {status, note?, metrics?}"],
            "example_url": f"{base}/api/v1/assets/{{asset_id}}/verify",
            "response_shape": "{ok: true, asset: ResearchAsset}",
        },
        {
            "method": "POST",
            "path": "/api/v1/assets/batch-action",
            "tag": "Research Assets",
            "summary": "事务内批量整理操作：批量改状态(set_status)、批量重分类(reclassify)、批量归档(archive)、批量导出(export)",
            "parameters": ["body: {asset_ids: [...], action: set_status|reclassify|archive|export, status?, note?, asset_category?, subtype?}"],
            "example_url": f"{base}/api/v1/assets/batch-action",
            "response_shape": "{ok: true, action, updated_count, asset_ids, export_package?}",
        },
        {
            "method": "GET",
            "path": "/api/v1/assets/{asset_id}/export",
            "tag": "Research Assets",
            "summary": "导出单条研究资产的标准化 JSON 迁移包（含完整公式、复现数据规格与原文溯源）",
            "parameters": ["asset_id (path)"],
            "example_url": f"{base}/api/v1/assets/{{asset_id}}/export",
            "response_shape": "{schema, exported_at, count, assets: [ResearchAsset]}",
        },
        {
            "method": "POST",
            "path": "/api/v1/assets/export-batch",
            "tag": "Research Assets",
            "summary": "批量导出多条研究资产的 JSON 迁移包",
            "parameters": ["body: {asset_ids: [...]}"],
            "example_url": f"{base}/api/v1/assets/export-batch",
            "response_shape": "{schema, exported_at, count, assets: [ResearchAsset]}",
        },
        {
            "method": "GET",
            "path": "/api/v1/curated/file/{rel_path}",
            "tag": "Research Assets",
            "summary": "只读返回 curated/ 下的实证图表 PNG 等静态产物（内置严格路径穿越拦截）",
            "parameters": ["rel_path (path, e.g. assets/figures/xxx.png)"],
            "example_url": f"{base}/api/v1/curated/file/assets/figures/example.png",
            "response_shape": "Binary FileResponse (image/png, etc.)",
        },
        {
            "method": "GET",
            "path": "/api/v1/raw",
            "tag": "Raw Zone",
            "summary": "检索原始资料库（别名 /api/v1/search 与 /api/search），支持关键词、信源、日期范围与文件格式筛选",
            "parameters": ["q", "source_type", "source_id", "date_from", "date_to", "file_ext", "quality_status", "parse_status", "tag", "limit", "offset"],
            "example_url": f"{base}/api/v1/raw?q=国债&limit=20",
            "response_shape": "{total, limit, offset, items: [RawItem]}",
        },
        {
            "method": "GET",
            "path": "/api/v1/raw/{raw_id}",
            "tag": "Raw Zone",
            "summary": "获取单条原始资料的元数据及 ETL 检查点",
            "parameters": ["raw_id (path)"],
            "example_url": f"{base}/api/v1/raw/{{raw_id}}",
            "response_shape": "{raw_id, title, author_or_org, raw_rel_path, mime_type, etl_checkpoints, ...}",
        },
        {
            "method": "GET",
            "path": "/api/v1/raw/{raw_id}/file",
            "tag": "Raw Zone",
            "summary": "内联流式返回原始 PDF / 图片 / CSV / JSONL 单行内容（支持 PDF Range 请求与 #page=N 跳转）",
            "parameters": ["raw_id (path)"],
            "example_url": f"{base}/api/v1/raw/{{raw_id}}/file",
            "response_shape": "Binary FileResponse / JSON Response",
        },
        {
            "method": "GET",
            "path": "/api/v1/raw/{raw_id}/preview",
            "tag": "Raw Zone",
            "summary": "返回原始资料结构化预览（PDF/图片 URL、CSV 表格前 N 行、JSON/文本截断预览）",
            "parameters": ["raw_id (path)", "max_rows (query, default 100)"],
            "example_url": f"{base}/api/v1/raw/{{raw_id}}/preview",
            "response_shape": "{kind, file_url?|content?|headers?, rows?}",
        },
        {
            "method": "POST",
            "path": "/api/v1/raw/{raw_id}/open",
            "tag": "Raw Zone",
            "summary": "在本机系统默认应用打开原始文件（另提供 /reveal 在 Finder 中定位）",
            "parameters": ["raw_id (path)"],
            "example_url": f"{base}/api/v1/raw/{{raw_id}}/open",
            "response_shape": "{ok: true, action, rel_path}",
        },
        {
            "method": "GET",
            "path": "/api/v1/stats",
            "tag": "Telemetry & Charts",
            "summary": "原始资料库多维统计（按信源、按月份、总字节数、隔离区计数）",
            "parameters": [],
            "example_url": f"{base}/api/v1/stats",
            "response_shape": "{total_items, total_bytes, by_source, by_month, quarantine_open, ...}",
        },
        {
            "method": "GET",
            "path": "/api/v1/sources/matrix",
            "tag": "Telemetry & Charts",
            "summary": "全渠道采集信源配置矩阵与实时入库状态",
            "parameters": [],
            "example_url": f"{base}/api/v1/sources/matrix",
            "response_shape": "{summary, sources, catalog_only_sources, recent_runs}",
        },
        {
            "method": "GET",
            "path": "/api/v1/charts/overview",
            "tag": "Telemetry & Charts",
            "summary": "近 12 个月入库趋势与分领域数据就绪度概览",
            "parameters": [],
            "example_url": f"{base}/api/v1/charts/overview",
            "response_shape": "{headline, monthly_ingestion, domain_readiness}",
        },
        {
            "method": "GET",
            "path": "/api/v1/charts/market-curves",
            "tag": "Telemetry & Charts",
            "summary": "真实行情与宏观曲线序列（10Y国债期货5m、中美国债10Y收益率及利差、宏观政策语调脉冲）",
            "parameters": [],
            "example_url": f"{base}/api/v1/charts/market-curves",
            "response_shape": "{futures_5m, cn_us_yield, policy_tone}",
        },
        {
            "method": "GET",
            "path": "/api/v1/prompts",
            "tag": "Prompts & Maintenance",
            "summary": "读取本地大模型固定 Prompt 注册表及 prompt_runs 历史运行审计日志",
            "parameters": [],
            "example_url": f"{base}/api/v1/prompts",
            "response_shape": "{source, registry_file, prompt_count, prompts, prompt_runs}",
        },
        {
            "method": "POST",
            "path": "/api/v1/db/sync",
            "tag": "Prompts & Maintenance",
            "summary": "主动触发从 data/curated/*.jsonl|parquet 到 SQLite 统一表的幂等同步",
            "parameters": [],
            "example_url": f"{base}/api/v1/db/sync",
            "response_shape": "{ok: true, documents_synced, assets_synced, sources_synced, total_in_db}",
        },
        {
            "method": "POST",
            "path": "/api/v1/catalog/rebuild",
            "tag": "Prompts & Maintenance",
            "summary": "重新生成 data/catalog/views/ 下的静态 Markdown 查阅目录（INDEX.md / HYPOTHESES.md）",
            "parameters": [],
            "example_url": f"{base}/api/v1/catalog/rebuild",
            "response_shape": "{ok: true, generated_files, index, hypotheses}",
        },
    ]


def build_schema_payload(
    store: RawStore,
    db: UnifiedResearchDB,
    base_url: str = "http://127.0.0.1:8765",
) -> dict[str, Any]:
    """Build the complete, live self-describing API & unified database schema manifest."""
    db.ensure_synced()
    base = (base_url or "http://127.0.0.1:8765").rstrip("/")

    table_counts: dict[str, int] = {}
    tables_info: list[dict[str, Any]] = []

    with store.catalog.connect() as conn:
        for spec in _TABLE_SPECS:
            tname = spec["name"]
            try:
                cnt_row = conn.execute(f"SELECT COUNT(*) AS cnt FROM {tname}").fetchone()
                row_count = int(cnt_row["cnt"]) if cnt_row else 0
            except Exception:
                row_count = 0
            table_counts[tname] = row_count

            cols: list[dict[str, str]] = []
            try:
                pragma_rows = conn.execute(f"PRAGMA table_info({tname})").fetchall()
                for pr in pragma_rows:
                    cname = str(pr["name"])
                    ctype = str(pr["type"] or "TEXT")
                    cols.append(
                        {
                            "name": cname,
                            "type": ctype,
                            "description": _COLUMN_DESCRIPTIONS.get(cname, ""),
                        }
                    )
            except Exception:
                pass

            tables_info.append(
                {
                    "name": tname,
                    "layer": spec["layer"],
                    "description": spec["description"],
                    "row_count": row_count,
                    "primary_key": spec["primary_key"],
                    "columns": cols,
                }
            )

        # Live formula coverage across active assets
        cov_rows = conn.execute(
            """
            SELECT
                asset_category,
                COUNT(*) AS total_cnt,
                SUM(CASE WHEN TRIM(formula_latex) != '' THEN 1 ELSE 0 END) AS latex_cnt
            FROM research_assets
            WHERE audit_status NOT IN ('archived', 'audit_queue', 'review_queue', 'rejected')
            GROUP BY asset_category
            """
        ).fetchall()
        cov_map = {
            str(r["asset_category"]): (int(r["latex_cnt"] or 0), int(r["total_cnt"] or 0))
            for r in cov_rows
        }

    f_latex, f_total = cov_map.get("factor", (0, 0))
    m_latex, m_total = cov_map.get("methodology", (0, 0))

    # Reuse UnifiedResearchDB to compute consistent facets & sample assets
    all_q = db.query_assets(category="all", limit=1, offset=0)
    kpi_all = all_q["kpi"]
    sample_factors = db.query_assets(category="factor", limit=3, offset=0)["items"]
    sample_methods = db.query_assets(category="methodology", limit=3, offset=0)["items"]
    sample_assets = [
        {
            "asset_id": it["asset_id"],
            "asset_category": it["asset_category"],
            "title": it["title"],
            "asset_classes": it["asset_classes"],
            "freq_bucket": it["freq_bucket"],
            "horizon_and_freq": it["horizon_and_freq"],
            "verification_status": it["verification_status"],
            "quality_tier": it["quality_tier"],
            "has_empirical_metrics": it["has_empirical_metrics"],
        }
        for it in (*sample_factors, *sample_methods)
    ]

    quickstart = {
        "curl": (
            f"# 1. 拉取自描述文档（适合外部 Agent / 新渠道快速接入）\n"
            f"curl -s {base}/llms.txt | head -n 60\n\n"
            f"# 2. 按资产范围与频率筛选具体因子（例如 A股 + 分钟频）\n"
            f'curl -s "{base}/api/v1/assets?category=factor&asset_class=a_share&freq=minute&limit=10" | jq .\n\n'
            f"# 3. 按关键词检索原始研报 PDF\n"
            f'curl -s "{base}/api/v1/raw?q=国债&limit=5" | jq .'
        ),
        "python_requests": (
            "import requests\n\n"
            f'BASE = "{base}"\n'
            'schema = requests.get(f"{BASE}/api/v1/schema").json()\n'
            'print("Active factors:", schema["live_summary"]["factor_count"])\n\n'
            'resp = requests.get(\n'
            '    f"{BASE}/api/v1/assets",\n'
            '    params={"category": "factor", "asset_class": "a_share", "freq": "daily", "limit": 20},\n'
            ").json()\n"
            'for item in resp["items"]:\n'
            '    print(item["asset_id"], item["title"], item["freq_bucket"], item["asset_classes"])\n'
        ),
        "python_sdk": (
            "from research_hub.raw_store import RawStore, UnifiedResearchDB\n\n"
            "store = RawStore()\n"
            "db = UnifiedResearchDB(store)\n"
            'res = db.query_assets(category="factor", asset_class="rates_bond", freq="minute", limit=20)\n'
            'print(res["total"], [x["title"] for x in res["items"]])\n'
        ),
        "iframe_embed": (
            f'<iframe src="{base}/?embed=1" width="100%" height="900" '
            'style="border:0;border-radius:12px;" allow="clipboard-write"></iframe>'
        ),
    }

    return {
        "service": {
            "name": "Research Hub · 统一投研数据 REST API",
            "version": "0.6.0",
            "description": (
                "本地优先、前后端彻底分离的统一投研数据库与 REST API 服务。"
                "将不可变原始研报/政策/行情（Raw Zone）与结构化具体因子/方法论（Curated Assets）"
                "统一存储在单个 SQLite WAL + FTS5 数据库中，支持外部渠道通过 localhost 零配置发现并批量调取。"
            ),
            "base_url": base,
            "discovery_urls": {
                "llms_txt": f"{base}/llms.txt",
                "markdown_docs": f"{base}/api-docs.md",
                "json_schema": f"{base}/api/v1/schema",
                "swagger_ui": f"{base}/docs",
                "openapi_json": f"{base}/openapi.json",
                "health": f"{base}/api/v1/health",
            },
        },
        "database": {
            "engine": "SQLite 3 (WAL + FTS5)",
            "db_file": "data/catalog/catalog.db",
            "table_counts": table_counts,
            "tables": tables_info,
        },
        "enums": _ENUMS_SPEC,
        "live_summary": {
            "factor_count": kpi_all["factor_count"],
            "methodology_count": kpi_all["methodology_count"],
            "total_active_assets": kpi_all["total_assets"],
            "formula_coverage": {
                "factor_with_latex": f_latex,
                "factor_total": f_total,
                "methodology_with_latex": m_latex,
                "methodology_total": m_total,
            },
            "quality_tier_counts": kpi_all["quality_tier_counts"],
            "empirical_coverage": kpi_all["empirical_coverage"],
            "empirical_coverage_rate": kpi_all.get("empirical_coverage_rate", kpi_all["empirical_coverage"]),
            "avg_symbol_alignment_score": kpi_all.get("avg_symbol_alignment_score", 0.0),
            "by_asset_class": kpi_all["by_asset_class"],
            "by_freq_bucket": kpi_all["by_freq_bucket"],
            "sample_assets": sample_assets,
        },
        "endpoints": _build_endpoints_catalog(base),
        "quickstart": quickstart,
    }


def render_schema_markdown(payload: dict[str, Any]) -> str:
    """Render the live schema payload into a comprehensive self-describing Markdown document."""
    svc = payload["service"]
    base = svc["base_url"]
    urls = svc["discovery_urls"]
    db_info = payload["database"]
    live = payload["live_summary"]
    cov = live["formula_coverage"]

    lines: list[str] = [
        f"# {svc['name']} (v{svc['version']})",
        "",
        f"> {svc['description']}",
        "",
        "## 1. 服务地址与自发现入口 (Discovery Entrypoints)",
        "",
        f"- **Base URL**: `{base}`",
        f"- **AI / 外部渠道自描述文档 (`llms.txt`)**: `{urls['llms_txt']}`",
        f"- **Markdown 实时文档**: `{urls['markdown_docs']}`",
        f"- **JSON Schema 清单**: `{urls['json_schema']}`",
        f"- **交互式 Swagger UI**: `{urls['swagger_ui']}`",
        f"- **OpenAPI 3.1 JSON**: `{urls['openapi_json']}`",
        f"- **健康检查**: `{urls['health']}`",
        "",
        "## 2. 实时数据概览 (Live Database Summary)",
        "",
        f"- **数据库引擎**: `{db_info['engine']}` (`{db_info['db_file']}`)",
        f"- **活跃研究资产总数**: **{live['total_active_assets']}**（具体因子 `{live['factor_count']}` / 方法论 `{live['methodology_count']}`）",
        f"- **LaTeX 公式覆盖率**: 具体因子 `{cov['factor_with_latex']}/{cov['factor_total']}` · 方法论 `{cov['methodology_with_latex']}/{cov['methodology_total']}`",
        f"- **实证指标覆盖率**: `{live['empirical_coverage']:.1%}`",
        f"- **质量分层计数**: `{live['quality_tier_counts']}`",
        f"- **原始资料台账 (`raw_items`)**: `{db_info['table_counts'].get('raw_items', 0)}` 条",
        "",
    ]

    if live["by_asset_class"]:
        lines.append("### 按资产范围分布 (`asset_class`)")
        lines.append("")
        lines.append("| 资产范围代码 | 中文标签 | 活跃条数 |")
        lines.append("|---|---|---:|")
        for row in live["by_asset_class"]:
            lines.append(f"| `{row['asset_class']}` | {row['label']} | {row['count']} |")
        lines.append("")

    if live["by_freq_bucket"]:
        lines.append("### 按频率范围分布 (`freq`)")
        lines.append("")
        lines.append("| 频率代码 | 中文标签 | 活跃条数 |")
        lines.append("|---|---|---:|")
        for row in live["by_freq_bucket"]:
            lines.append(f"| `{row['freq']}` | {row['label']} | {row['count']} |")
        lines.append("")

    if live["sample_assets"]:
        lines.append("### 样例研究资产 (Sample Assets)")
        lines.append("")
        lines.append("| `asset_id` | 大类 | 标题 | 资产范围 | 频率桶 | 状态 |")
        lines.append("|---|---|---|---|---|---|")
        for sa in live["sample_assets"]:
            ac_str = ", ".join(sa["asset_classes"])
            lines.append(
                f"| `{sa['asset_id']}` | `{sa['asset_category']}` | {sa['title']} | `{ac_str}` | `{sa['freq_bucket']}` | `{sa['verification_status']}` |"
            )
        lines.append("")

    lines.extend(
        [
            "## 3. 统一数据库表结构 (Unified SQLite Schema)",
            "",
            "| 表名 | 分层 | 主键 | 当前行数 | 说明 |",
            "|---|---|---|---:|---|",
        ]
    )
    for tbl in db_info["tables"]:
        lines.append(
            f"| `{tbl['name']}` | `{tbl['layer']}` | `{tbl['primary_key']}` | {tbl['row_count']} | {tbl['description']} |"
        )
    lines.append("")

    for tbl in db_info["tables"]:
        lines.append(f"### 表 `{tbl['name']}`（{tbl['row_count']} 行）")
        lines.append("")
        lines.append(tbl["description"])
        lines.append("")
        if tbl["columns"]:
            lines.append("| 列名 | 类型 | 说明 |")
            lines.append("|---|---|---|")
            for col in tbl["columns"]:
                lines.append(f"| `{col['name']}` | `{col['type']}` | {col['description']} |")
            lines.append("")

    lines.extend(["## 4. 标准筛选参数与枚举值 (Query Enums)", ""])
    enum_titles = {
        "category": "顶层大类 (`category`)",
        "asset_class": "资产范围 (`asset_class`)",
        "freq": "频率范围 (`freq`，同时支持精确值如 `1m` / `5m`)",
        "verification_status": "验证状态 (`verification_status`)",
        "quality_tier": "质量分层 (`quality_tier`)",
        "factor_subtype": "具体因子子类型 (`factor_subtype`)",
        "methodology_subtype": "方法论子类型 (`methodology_subtype`)",
    }
    for key, title in enum_titles.items():
        items = payload["enums"].get(key) or []
        lines.append(f"### {title}")
        lines.append("")
        lines.append("| 代码 (`code`) | 中文标签 | 英文说明 |")
        lines.append("|---|---|---|")
        for it in items:
            lines.append(f"| `{it['code']}` | {it['label']} | {it['en']} |")
        lines.append("")

    lines.extend(
        [
            "## 5. REST API 端点清单 (`/api/v1/*`，全部兼容 `/api/*` 别名)",
            "",
            "| Method | Path | 分组 | 说明 | 响应结构 |",
            "|---|---|---|---|---|",
        ]
    )
    for ep in payload["endpoints"]:
        lines.append(
            f"| `{ep['method']}` | `{ep['path']}` | {ep['tag']} | {ep['summary']} | `{ep['response_shape']}` |"
        )
    lines.append("")

    qs = payload["quickstart"]
    lines.extend(
        [
            "## 6. 快速接入示例 (Quickstart)",
            "",
            "### cURL",
            "```bash",
            qs["curl"],
            "```",
            "",
            "### Python (`requests`)",
            "```python",
            qs["python_requests"].rstrip(),
            "```",
            "",
            "### Python 本地直连 SDK (`UnifiedResearchDB`)",
            "```python",
            qs["python_sdk"].rstrip(),
            "```",
            "",
            "### 跨平台 `iframe` 嵌入",
            "```html",
            qs["iframe_embed"],
            "```",
            "",
        ]
    )

    return "\n".join(lines)
