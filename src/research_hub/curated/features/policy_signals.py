"""Deterministic Policy Text Signal Engine (v2 tone/ladders + v3 pulse/executability + OpenCC t2s).

Upgraded from `factor-lab/宏观判断/code/src/{signal,pulse,factor_export}.py`:
  - Built-in Traditional->Simplified Chinese normalization (fixes historical 1954/1955 Wikisource
    zero-score bug).
  - Preserves A5 foreign central bank / retrospective narrative lookbehind guard.
  - Emits strict PIT `PitFeatureRow` records carrying `doc_id` and `raw_id` lineage.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from research_hub.curated.cleaners.text_cleaner import to_simplified_chinese
from research_hub.curated.schemas import CleanedDocument, PitFeatureRow

_FOREIGN = re.compile(
    r"美联储|美国联邦储备|发达经济体|欧央行|欧洲央行|日本银行|日银|英格兰银行"
    r"|其他?主要经济体|全球主要|海外|境外|国外"
)
_RETRO = re.compile(r"回顾|上一年|去年|此前|历史上|曾一?度|一度|由.{0,10}转向为?")
_CJK_NUM = re.compile(r"[\u4e00-\u9fff0-9]+")
_HIGH_SIGNAL_SOURCES = {"cewc", "politburo", "pboc_mpc", "pboc_mpr", "gov_work_report_full"}


@dataclass
class PolicyLexiconConfig:
    lexicons: dict[str, dict[str, Any]]
    ladders: dict[str, Any]
    pulse: dict[str, Any]
    executability: dict[str, Any]
    source_weight: dict[str, Any]
    norm_chars: int = 1000

    @classmethod
    def from_dir(cls, config_dir: Path) -> "PolicyLexiconConfig":
        def _load(name: str) -> dict[str, Any]:
            p = config_dir / name
            if not p.is_file():
                return {}
            return yaml.safe_load(p.read_text(encoding="utf-8")) or {}

        settings = _load("settings.yaml")
        lex_names = (settings.get("signal") or {}).get(
            "lexicons", ["monetary", "fiscal", "economy", "price"]
        )
        lexicons = {name: _load(f"lexicon_{name}.yaml") for name in lex_names}
        return cls(
            lexicons=lexicons,
            ladders=_load("ladders.yaml"),
            pulse=_load("pulse.yaml"),
            executability=_load("executability.yaml"),
            source_weight=_load("source_weight.yaml"),
            norm_chars=int((settings.get("signal") or {}).get("norm_chars", 1000)),
        )


@dataclass
class PolicyDocScore:
    doc_id: str
    raw_id: str
    source_id: str
    title: str
    publish_date: str
    available_datetime: str
    trad_converted: bool
    monetary: float
    fiscal: float
    economy: float
    price: float
    tone: float
    mon_stance: float | None
    fis_stance: float | None
    novelty: float | None
    urgency: float
    executability_e: float
    constraint_k: float
    verb_max: int
    evidence_grade: str


def _strip_frontmatter_cjk(text: str) -> str:
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) == 3:
            text = parts[2]
    return "".join(_CJK_NUM.findall(text))


def _count_phrase(text: str, phrase: str, is_regex: bool) -> int:
    if is_regex:
        return len(re.findall(phrase, text))
    return text.count(phrase)


_DOMESTIC_RESET = re.compile(r"(?:但|而|不过|同时|相比之下|反观)?(?:我国|中国|国内|人民银行|央行)")


def _clean_hit(text: str, phrase: str, is_regex: bool, guard: int = 40) -> bool:
    """A5 purification: reject stance hits preceded within `guard` chars by foreign/retrospective cues.

    Clamps lookbehind at sentence breaks or explicit domestic subject switches ('但我国...').
    """
    pat = phrase if is_regex else re.escape(phrase)
    for m in re.finditer(pat, text):
        pre = text[max(0, m.start() - guard) : m.start()]
        # Clamp at sentence boundary or explicit domestic contrast pivot
        for sep in ("。", "！", "？", "；", "\n"):
            if sep in pre:
                pre = pre.rsplit(sep, 1)[-1]
        pivots = list(_DOMESTIC_RESET.finditer(pre))
        if pivots:
            pre = pre[pivots[-1].start() :]
        if not (_FOREIGN.search(pre) or _RETRO.search(pre)):
            return True
    return False


class PolicySignalEngine:
    """Deterministic zero-LLM policy scoring engine with OpenCC normalization & PIT lineage."""

    def __init__(self, cfg: PolicyLexiconConfig) -> None:
        self.cfg = cfg

    @classmethod
    def from_config_dir(cls, config_dir: Path) -> "PolicySignalEngine":
        return cls(PolicyLexiconConfig.from_dir(config_dir))

    def lexicon_score(self, text: str, lexicon: dict[str, Any]) -> float:
        if not text:
            return 0.0
        raw = 0.0
        for phrase, spec in lexicon.items():
            c = _count_phrase(text, phrase, bool(spec.get("regex", False)))
            if c:
                raw += float(spec["sign"]) * float(spec["weight"]) * c
        return raw * self.cfg.norm_chars / len(text)

    def ladder_level(self, text: str, ladder_name: str) -> float | None:
        levels = (self.cfg.ladders.get(ladder_name) or {}).get("levels") or []
        best: float | None = None
        for entry in levels:
            if _clean_hit(text, entry["phrase"], bool(entry.get("regex", False))):
                lv = float(entry["level"])
                if best is None or abs(lv) > abs(best):
                    best = lv
        return best

    def ngram_novelty(self, cur: str, prev: str) -> float | None:
        nov_cfg = self.cfg.pulse.get("novelty") or {}
        n = int(nov_cfg.get("ngram", 4))
        min_chars = int(nov_cfg.get("min_chars", 200))
        c, p = _strip_frontmatter_cjk(cur), _strip_frontmatter_cjk(prev or "")
        if len(c) < min_chars or len(p) < min_chars:
            return None
        gc = {c[i : i + n] for i in range(len(c) - n + 1)}
        gp = {p[i : i + n] for i in range(len(p) - n + 1)}
        return round(len(gc - gp) / len(gc), 4) if gc else None

    def urgency_score(self, text: str) -> float:
        body = _strip_frontmatter_cjk(text)
        if not body:
            return 0.0
        lex = self.cfg.pulse.get("urgency") or {}
        total = sum(float(spec["weight"]) * body.count(ph) for ph, spec in lex.items())
        return round(total * self.cfg.norm_chars / len(body), 4)

    def executability_scores(self, text: str, source_id: str) -> dict[str, Any]:
        body = _strip_frontmatter_cjk(text)
        ex = self.cfg.executability
        if not body or not ex:
            return {"E": 0.0, "K": 0.0, "verb_max": 0, "grade": "C"}

        def _sum_group(group: dict[str, Any]) -> float:
            return sum(
                float(spec["weight"]) * len(re.findall(spec["pattern"], body))
                for spec in group.values()
            )

        k = self.cfg.norm_chars / len(body)
        verb_raw = _sum_group(ex.get("verb_tiers") or {})
        vmax = 0
        for name, spec in (ex.get("verb_tiers") or {}).items():
            if re.search(spec["pattern"], body):
                vmax = max(vmax, int(name[1:]))
        fund_raw = _sum_group(ex.get("funding") or {})
        time_raw = _sum_group(ex.get("time_hard") or {})
        owner_raw = _sum_group(ex.get("owner") or {})
        k_val = round(_sum_group(ex.get("constraint") or {}) * k, 4)
        e_val = round((verb_raw + fund_raw + time_raw + 0.5 * owner_raw) * k, 4)

        ev = ex.get("evidence") or {}
        res_pat = (ex.get("result_markers") or {}).get("pattern", "")
        if source_id in set(ev.get("research_sources") or []):
            grade = "D"
        elif res_pat and re.search(res_pat, body):
            grade = "A"
        elif (
            fund_raw >= float(ev.get("b_min_funding", 2))
            and time_raw >= float(ev.get("b_min_time", 1))
            and (owner_raw >= 1 or source_id == "gov_ministry_econ")
        ):
            grade = "B"
        else:
            grade = "C"

        return {"E": e_val, "K": k_val, "verb_max": vmax, "grade": grade}

    def score_text(
        self,
        text: str,
        *,
        doc_id: str = "",
        raw_id: str = "",
        source_id: str = "policy",
        title: str = "",
        publish_datetime: str = "",
        prev_same_source_text: str = "",
    ) -> PolicyDocScore:
        """Score a single policy text deterministically (with OpenCC Traditional->Simplified)."""
        simp_text, trad_changed = to_simplified_chinese(text or "")
        simp_prev, _ = to_simplified_chinese(prev_same_source_text or "")

        cats = {
            name: round(self.lexicon_score(simp_text, lex), 4)
            for name, lex in self.cfg.lexicons.items()
        }
        tone = round(sum(cats.values()), 4)
        mon_stance = self.ladder_level(simp_text, "monetary_stance")
        fis_stance = self.ladder_level(simp_text, "fiscal_stance")
        nov = (
            self.ngram_novelty(simp_text, simp_prev)
            if (source_id in _HIGH_SIGNAL_SOURCES or prev_same_source_text)
            else None
        )
        urg = self.urgency_score(simp_text)
        ex = self.executability_scores(simp_text, source_id)

        pub_date = publish_datetime[:10] if publish_datetime else ""
        return PolicyDocScore(
            doc_id=doc_id,
            raw_id=raw_id,
            source_id=source_id,
            title=title[:80],
            publish_date=pub_date,
            available_datetime=publish_datetime,
            trad_converted=trad_changed,
            monetary=cats.get("monetary", 0.0),
            fiscal=cats.get("fiscal", 0.0),
            economy=cats.get("economy", 0.0),
            price=cats.get("price", 0.0),
            tone=tone,
            mon_stance=mon_stance,
            fis_stance=fis_stance,
            novelty=nov,
            urgency=urg,
            executability_e=ex["E"],
            constraint_k=ex["K"],
            verb_max=ex["verb_max"],
            evidence_grade=ex["grade"],
        )

    def score_documents(self, docs: list[CleanedDocument]) -> tuple[list[PolicyDocScore], list[PitFeatureRow]]:
        """Score policy documents chronologically (PIT ascending) and emit Layer 4 PitFeatureRows."""
        ordered = sorted(
            [d for d in docs if d.body_markdown and (d.publish_datetime or d.publish_date)],
            key=lambda d: d.publish_datetime or d.publish_date,
        )
        prev_by_source: dict[str, str] = {}
        scores: list[PolicyDocScore] = []
        pit_rows: list[PitFeatureRow] = []

        for doc in ordered:
            avail = doc.available_datetime or doc.publish_datetime or doc.publish_date
            prev_txt = prev_by_source.get(doc.source_id, "")
            sc = self.score_text(
                doc.body_markdown,
                doc_id=doc.doc_id,
                raw_id=doc.raw_id,
                source_id=doc.source_id,
                title=doc.title,
                publish_datetime=avail,
                prev_same_source_text=prev_txt,
            )
            prev_by_source[doc.source_id] = doc.body_markdown
            scores.append(sc)

            metric_pairs: list[tuple[str, float | None]] = [
                ("POLICY__tone", sc.tone),
                ("POLICY__monetary", sc.monetary),
                ("POLICY__fiscal", sc.fiscal),
                ("POLICY__economy", sc.economy),
                ("POLICY__price", sc.price),
                ("POLICY__mon_stance", sc.mon_stance),
                ("POLICY__fis_stance", sc.fis_stance),
                ("POLICY__urgency", sc.urgency),
                ("POLICY__E", sc.executability_e),
                ("POLICY__K", sc.constraint_k),
                ("POLICY__novelty", sc.novelty),
            ]
            for sid, val in metric_pairs:
                if val is None:
                    continue
                pit_rows.append(
                    PitFeatureRow(
                        series_id=sid,
                        obs_date=sc.publish_date,
                        available_datetime=avail,
                        value=float(val),
                        frequency="event",
                        source_id=doc.source_id,
                        raw_id=doc.raw_id,
                        doc_id=doc.doc_id,
                    )
                )

        return scores, pit_rows
