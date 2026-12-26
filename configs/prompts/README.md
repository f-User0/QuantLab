# 本地大模型 Prompt 注册中心（Single Source of Truth）

> **权威注册表**：[`configs/prompts/local_llm_prompts.yaml`](./local_llm_prompts.yaml)（当前版本：`v6.1`）
> **默认本地模型**：`mlx-community/Qwen2.5-14B-Instruct-4bit`（Apple Silicon Metal GPU / MLX）
> **统一加载入口**：`src/research_hub/curated/prompts.py`（同时服务 `local_mlx.py`、`report_synthesizer.py`、`formula_enricher.py` 与后端 `/api/v1/prompts` API）

---

## 一、设计原则（v6.1 强制公式与零模板泄露规范）

1. **单一事实源（Single Source of Truth）**：
   所有本地大模型用于研报清洗、分诊发现、结构化合成与缺失公式形式化补全的固定 Prompt 统一沉淀在 `local_llm_prompts.yaml`，禁止在业务代码中散落硬编码 Prompt。
2. **强制数学公式与符号同步（v6.1 新增核心标准）**：
   - 彻底取消 `formula_latex` 的“无显式公式时填空字符串”逃生口；
   - **每一条具体因子（`factor`）**：无论原文是显式公式、图片公式还是中文散文描述（比值、差值、滚动统计、回归、分位数、日内时段窗口、盘口失衡、分型阈值规则），均须严格忠实原文语义形式化为可被 KaTeX 直接渲染的纯 LaTeX 数学公式（不含外层 `$`/`$$`）；
   - **每一条方法论（`methodology`）**：均须形式化其核心数学方程（神经网络递推/注意力权重、目标/损失函数、组合优化与约束、风险平价边际风险贡献、ATR 止损更新、状态体制回归、PCA 吸收率特征值占比或递归结构判定准则）；
   - **`indicator_explanations` 同步**：公式中出现的每一个符号与参数都必须有清晰、对应的变量定义与单位/频率说明。
3. **零模板占位符、零范例数字防泄露**：
   - 所有 5 套 Prompt 的 JSON Schema 说明中**严禁出现 `...` / `…` 省略号占位符**；
   - 严禁在 JSON 模板里写入具体范例数字或通用空壳步骤，彻底杜绝本地 14B 模型直接照抄模板；
   - 配合代码级硬拦截器 `enforce_category_and_cleanliness()` + `evaluate_memo_quality()` + `validate_formula_latex()` 多重兜底。
4. **严格二元分诊（具体因子 vs 方法论）**：
   彻底解决“泛称大类打包名”与“深度学习/机器学习因子挖掘黑箱模型”混入具体因子库的问题。

---

## 二、五个固定 Prompt 总览（v6.1）

| Prompt Key | 版本 | 适用阶段 | 职责定位 | 输入契约 | 输出契约 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `chunk_text_clean` | `v6.1` | `L1_clean` | 研报正文/多栏粘连/破碎公式精洗（忠实原文，不增删事实） | 单段含排版噪声的原始文本 | `{"cleaned_text": "..."}` |
| `stage_a_split_discover` | `v6.1` | `L3_stage_a` | 全篇研报「具体因子 vs 方法论」严格分诊发现与页码定位 | 全篇逐页结构化摘要与图表清单 | `{"methodologies": [...], "factors": [...]}` |
| `stage_b_concrete_factor` | `v6.1` | `L3_stage_b_factor` | 单一具体因子出版级研究笔记合成（强制严谨 LaTeX 公式 + 同步符号释义） | 跨页聚拢的定义页、公式页与实证页 | 单一具体因子 `ResearchAsset` JSON（`asset_category="factor"`） |
| `stage_b_methodology` | `v6.1` | `L3_stage_b_methodology` | 研究/挖掘/建模/特征筛选/回测方法论出版级笔记合成（强制核心数学公式 + 同步符号释义） | 跨页聚拢的算法页、架构页与消融对比页 | 方法论 `ResearchAsset` JSON（`asset_category="methodology"`） |
| `formula_formalize` | `v6.1` | `L3_formula_enrich` | 存量缺失公式专项形式化与符号补全（结合源文档原文，仅输出纯 LaTeX 与同步符号表） | 存量资产文字逻辑/构造步骤 + 源文档对应页正文片段 | `{"formula_latex": "...", "indicator_explanations": [...]}` |

---

## 三、严格分类边界对照表（具体因子 vs 方法论 vs 丢弃项）

| 归属类别 | 判定标准 | 实盘典型正例 | 处理规则 |
| :--- | :--- | :--- | :--- |
| **具体因子 (`factor`)** | 必须是**可直接用明确数学公式或确定性交易规则计算出的单个具体特征/微观结构指标**；细类：`high_freq_volume_price` / `microstructure` / `technical_pattern` / `macro_rates` / `cross_asset` / `fundamental` | `WMA 加权移动平均线`、`SIGN 高频资金流净流入`、`撤单率因子`、`近段订单簿极端失衡`、`固定窗口订单聚集度`、`股债收益率比价(ERP)因子` | 逐一原子化拆解（One Factor = One Record），强制附带严谨 `formula_latex` 与符号释义，进入 `factors` 主库 |
| **方法论 (`methodology`)** | 深度学习/机器学习因子挖掘框架、神经网络黑箱模型、特征筛选/降维/低频化、回测评估、组合优化、系统化技术分析判定框架；细类：`ml_modeling` / `feature_selection` / `backtest_eval` / `portfolio_construction` / `technical_framework` | `可学习Value+GRUWeight挖掘因子`、`固定Value+TransformerWeight挖掘因子`、`固定Value+GRUWeight挖掘因子`、`GRU因子`、`基于日内量价结构的神经网络因子挖掘`、`LightGBM选股因子`、`缠论中枢背驰框架` | 归入 `methodologies`，强制附带核心数学形式化公式；若 LLM 误放进 `factors`，代码级 `enforce_category_and_cleanliness()` 自动纠偏重分类至 `methodology` |
| **直接丢弃 / 拦截入审 (`review_queue`)** | 1）泛称大类/打包名且无法拆到具体单因子；<br>2）无具体计算公式的纯方向性宏观/行情观点；<br>3）出现模板占位符省略号或机械套话 | `高频量价因子`、`量价因子`、`技术因子`、`动量反转因子`、`多因子组合`、`国债影响因子筛选`、“建议超配利率债” | Stage A 直接丢弃；若漏网，代码级硬拦截打入 `review_queue`（原因标记 `umbrella_generic_factor` / `prompt_template_leak` / `unquantified_directional_view`），绝不进入主库 |

---

## 四、统一调用方式与 CLI

### 1. Python 统一加载
```python
from research_hub.curated.prompts import (
    load_prompt_registry,
    get_prompt,
    export_registry_for_api,
)

reg = load_prompt_registry()
formula_prompt = get_prompt("formula_formalize")
api_payload = export_registry_for_api()
```

### 2. CLI 调用
```bash
# 使用 v6.1 统一 Prompt 中心执行两阶段全篇合成并自动同步入统一 SQLite DB
rhub curated synthesize --prompt local_llm_prompts

# 对已有缺失公式的具体因子/方法论批量执行数学公式形式化与符号补全，并同步 catalog.db
rhub curated enrich-formulas --only-missing --category all

# 对已有资产批量执行 v6 确定性分类纠偏、模板泄露清理、泛称大类拦截、去重与统一入库
rhub curated reclassify-and-clean

# 手动触发 curated -> catalog.db 统一关系型表同步
rhub curated sync-db
```

### 3. 历史版本说明
`factor_memo_synthesis_v4.yaml`、`factor_memo_synthesis_v5.yaml`、`rates_macro_v1.yaml`、`technical_highfreq_v1.yaml` 仅作为历史归档保留以兼容早期测试；所有新增与默认流水线均统一读取 `local_llm_prompts.yaml`（`v6.1`）。
