# QuantLab · 因子库与方法论知识快照 (`knowledge_base/`)

本目录为 QuantLab（Research Hub）经全量二次清洗、跨报告去重与 **100% 真 KaTeX 数学公式编译核验**后的结构化知识库快照，与本机原始数据湖 `data/`（原始 PDF、SQLite 与登录态）物理隔离，可直接随 Git 仓库同步并在任意下游回测工程、Notebook 或其他机器直接加载使用。

- **最新快照时间**：`2026-12-26T17:11:59+08:00`
- **具体因子（`factors`）**：**1090** 条（100% 含可渲染 LaTeX 公式、符号释义与构造步骤）
- **研究方法论（`methodologies`）**：**287** 条（100% 含核心数学方程/优化目标/架构公式）
- **合计主库资产**：**1377** 条

---

## 文件清单

| 文件 | 说明 | 推荐场景 |
| :--- | :--- | :--- |
| [`factors.parquet`](./factors.parquet) | 全部 1090 条具体因子列式表（含 `freq_bucket` 与 `asset_classes`） | `pandas` / `DuckDB` / 回测系统快速筛选加载 |
| [`factors.jsonl`](./factors.jsonl) | 全部 1090 条具体因子标准 JSONL（保留完整嵌套结构） | Python / LLM Agent / 跨语言直接解析 |
| [`methodologies.parquet`](./methodologies.parquet) | 全部 287 条研究与构造方法论列式表 | 建模/特征筛选/回测框架查阅 |
| [`methodologies.jsonl`](./methodologies.jsonl) | 全部 287 条研究与构造方法论标准 JSONL | Python / LLM Agent 解析 |
| [`research_assets.parquet`](./research_assets.parquet) / [`.jsonl`](./research_assets.jsonl) | 具体因子 + 方法论合并全量主库（1377 条） | 全库统一检索 |
| [`FACTORS_INDEX.md`](./FACTORS_INDEX.md) | 按数据频率分组的全部 1090 条具体因子目录 | GitHub 网页端直接浏览与搜索 |
| [`METHODOLOGIES_INDEX.md`](./METHODOLOGIES_INDEX.md) | 按数据频率分组的全部 287 条方法论目录 | GitHub 网页端直接浏览与搜索 |
| [`catalog_summary.json`](./catalog_summary.json) | 实时分类、频率、资产范围统计与字段说明 | 自动化元信息读取 |

---

## 在其他项目 / 机器中快速使用

### 1. Python + Pandas 读取具体因子（按频率 / 资产筛选）
```python
import json
import pandas as pd

df = pd.read_parquet("knowledge_base/factors.parquet")

# 筛选逐笔 (tick) 与小时频 (hourly) 具体因子
hf = df[df["freq_bucket"].isin(["tick", "minute", "hourly"])]
print(f"高频具体因子数: {len(hf)}")

# 查看公式与符号释义
row = hf.iloc[0]
print(row["title"], "->", row["formula_latex"])
print(json.loads(row["indicator_explanations"]))
```

### 2. DuckDB 零内存 SQL 检索
```sql
SELECT asset_id, title, freq_bucket, domain, formula_latex
FROM read_parquet('knowledge_base/factors.parquet')
WHERE freq_bucket IN ('tick', 'hourly')
  AND asset_classes LIKE '%commodity_futures%'
LIMIT 20;
```

### 3. 纯标准库 JSONL 读取（零依赖）
```python
import json
from pathlib import Path

factors = [
    json.loads(line)
    for line in Path("knowledge_base/factors.jsonl").read_text(encoding="utf-8").splitlines()
    if line.strip()
]
```

---

## 刷新快照命令（维护用）

每次本地扩充或清洗因子库后，执行以下命令即可更新本目录并提交 Git：

```bash
.venv/bin/python scripts/export_knowledge_base.py
git add knowledge_base/ && git commit -m "data(kb): refresh exported factors and methodologies snapshot" && git push origin main
```
