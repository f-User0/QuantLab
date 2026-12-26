"""Incremental Pillar 3 Pipeline with SQLite state machine and RawStorePort integration."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
from pathlib import Path
from typing import Any, Literal

import pandas as pd
import yaml

from research_hub.common.config import HubConfig, load_config
from research_hub.common.contracts import RawRecord, RawStorePort, SourceType
from research_hub.common.utils import ensure_relative_posix, now_iso, sha256_bytes, sha256_text
from research_hub.curated.cleaners.chunker import chunk_document
from research_hub.curated.cleaners.pdf_parser import PdfParserConfig, TieredPdfParser
from research_hub.curated.cleaners.text_cleaner import (
    clean_general_text,
    clean_subtitle_text,
    excel_to_tables,
    extract_html_body,
)
from research_hub.curated.db_sync import sync_curated_to_unified_db
from research_hub.curated.exporters import render_asset_card_md
from research_hub.curated.extractors.asset_extractor import (
    ResearchAssetExtractor,
    deduplicate_assets,
    load_prompt_spec,
)
from research_hub.curated.extractors.deduplicator import deduplicate_research_assets
from research_hub.curated.extractors.llm_client import LLMClient
from research_hub.curated.extractors.local_mlx import LocalMlxClient, default_local_model_id
from research_hub.curated.extractors.report_synthesizer import (
    DEFAULT_V4_MODEL,
    ReportSynthesizer,
    load_synthesis_prompt,
    reclassify_and_clean_asset,
)
from research_hub.curated.extractors.variable_normalizer import CatalogLookup
from research_hub.curated.features.indicator_catalog import (
    IndicatorCatalogManager,
    build_builtin_policy_indicators,
)
from research_hub.curated.features.pit_builder import PitFeatureStore, refresh_duckdb_views
from research_hub.curated.features.policy_signals import PolicySignalEngine
from research_hub.curated.schemas import (
    CleanedDocument,
    CleaningAudit,
    DocumentChunk,
    ResearchAsset,
)

CONSUMER_NAME = "curated_pipeline"
CLEAN_VERSION = "m3-clean-v1"


class PipelineStateStore:
    """SQLite state machine tracking `(raw_id, stage, pipeline_version, prompt_version)`."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL;")
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS cleaning_state (
                raw_id           TEXT NOT NULL,
                stage            TEXT NOT NULL,
                pipeline_version TEXT NOT NULL,
                prompt_version   TEXT NOT NULL DEFAULT '',
                input_sha256     TEXT NOT NULL,
                status           TEXT NOT NULL,
                output_ref       TEXT,
                metrics_json     TEXT,
                error_msg        TEXT,
                updated_at       TEXT NOT NULL,
                PRIMARY KEY (raw_id, stage, pipeline_version, prompt_version)
            )
            """
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def is_done(
        self,
        raw_id: str,
        stage: str,
        pipeline_version: str,
        prompt_version: str = "",
        input_sha256: str | None = None,
    ) -> bool:
        with self._lock:
            row = self._conn.execute(
                "SELECT status, input_sha256 FROM cleaning_state "
                "WHERE raw_id=? AND stage=? AND pipeline_version=? AND prompt_version=?",
                (raw_id, stage, pipeline_version, prompt_version),
            ).fetchone()
        if not row or row[0] != "done":
            return False
        if input_sha256 and row[1] != input_sha256:
            return False
        return True

    def mark(
        self,
        raw_id: str,
        stage: str,
        pipeline_version: str,
        *,
        status: str,
        input_sha256: str = "",
        prompt_version: str = "",
        output_ref: str = "",
        metrics: dict[str, Any] | None = None,
        error_msg: str = "",
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO cleaning_state
                (raw_id, stage, pipeline_version, prompt_version, input_sha256, status,
                 output_ref, metrics_json, error_msg, updated_at)
                VALUES (?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    raw_id,
                    stage,
                    pipeline_version,
                    prompt_version,
                    input_sha256,
                    status,
                    output_ref,
                    json.dumps(metrics or {}, ensure_ascii=False),
                    error_msg,
                    now_iso(),
                ),
            )
            self._conn.commit()

    def summary(self) -> dict[str, dict[str, int]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT stage, status, COUNT(*) FROM cleaning_state GROUP BY stage, status"
            ).fetchall()
        out: dict[str, dict[str, int]] = {}
        for stage, status, cnt in rows:
            out.setdefault(stage, {})[status] = int(cnt)
        return out


class CuratedPipeline:
    """End-to-end Pillar 3 orchestrator: L1 Clean -> L2 Chunk -> L3 Extract -> L4 Features."""

    def __init__(self, config: HubConfig | None = None) -> None:
        self.cfg = config or load_config()
        self.curated_dir = self.cfg.curated_dir
        self.curated_dir.mkdir(parents=True, exist_ok=True)
        self.state = PipelineStateStore(self.curated_dir / "_state" / "pipeline_state.sqlite")
        self.catalog_mgr = IndicatorCatalogManager(self.curated_dir)
        self.pit_store = PitFeatureStore(self.curated_dir)
        self.pdf_parser = TieredPdfParser(
            PdfParserConfig(
                enable_tables=True,
                enable_ocr=self.cfg.etl.pdf_enable_ocr,
                enable_vlm=self.cfg.etl.pdf_enable_vlm,
                ocr_workers=self.cfg.etl.pdf_ocr_workers,
                convert_trad_to_simp=self.cfg.etl.trad_to_simp,
                cache_db_path=self.curated_dir / "_state" / "media_cache.sqlite",
            )
        )

    def close(self) -> None:
        self.state.close()
        self.pdf_parser.close()

    # ------------------------------------------------------------------
    # Layer 1 & Layer 2 Persistence helpers (all paths strictly relative!)
    # ------------------------------------------------------------------

    def _write_clean_md(self, doc: CleanedDocument) -> str:
        year = (doc.publish_date or "unknown")[:4] or "unknown"
        rel = Path("docs") / "md" / doc.source_type / year / f"{doc.doc_id}.md"
        abs_path = self.curated_dir / rel
        abs_path.parent.mkdir(parents=True, exist_ok=True)
        fm = {
            "doc_id": doc.doc_id,
            "raw_id": doc.raw_id,
            "source_type": doc.source_type,
            "source_id": doc.source_id,
            "source_name": doc.source_name,
            "title": doc.title,
            "author_or_org": doc.author_or_org,
            "canonical_url": doc.canonical_url,
            "publish_datetime": doc.publish_datetime,
            "publish_date": doc.publish_date,
            "publish_precision": doc.publish_precision,
            "event_date": doc.event_date,
            "available_datetime": doc.available_datetime,
            "content_sha256": doc.content_sha256,
            "body_sha256": doc.body_sha256,
            "dedup_group_id": doc.dedup_group_id,
            "raw_rel_path": doc.raw_rel_path,
            "page_count": doc.page_count,
            "cleaned_at": doc.cleaned_at,
        }
        content = (
            "---\n"
            + yaml.safe_dump(fm, allow_unicode=True, sort_keys=False)
            + "---\n\n"
            + (doc.body_markdown or "")
            + "\n"
        )
        abs_path.write_text(content, encoding="utf-8")
        rel_posix = ensure_relative_posix(rel)
        doc.curated_md_rel_path = rel_posix
        return rel_posix

    def _upsert_documents_parquet(self, docs: list[CleanedDocument]) -> Path:
        pq_path = self.curated_dir / "docs" / "documents.parquet"
        pq_path.parent.mkdir(parents=True, exist_ok=True)
        new_rows = []
        for d in docs:
            row = d.model_dump()
            # Serialize nested lists/dicts cleanly as JSON strings for universal DuckDB/Parquet readability
            for k in ("page_map", "tables", "figures", "cleaning_audit", "tags"):
                row[k] = json.dumps(row[k], ensure_ascii=False)
            new_rows.append(row)

        new_df = pd.DataFrame(new_rows)
        if pq_path.is_file():
            old_df = pd.read_parquet(pq_path)
            combined = pd.concat([old_df, new_df], ignore_index=True)
        else:
            combined = new_df
        combined = combined.drop_duplicates(subset=["doc_id"], keep="last").reset_index(drop=True)
        combined.to_parquet(pq_path, index=False)
        return pq_path

    def _upsert_chunks_store(self, chunks: list[DocumentChunk]) -> Path:
        pq_path = self.curated_dir / "chunks" / "chunks.parquet"
        jsonl_path = self.curated_dir / "chunks" / "chunks.jsonl"
        pq_path.parent.mkdir(parents=True, exist_ok=True)

        new_df = pd.DataFrame([c.model_dump() for c in chunks])
        if pq_path.is_file():
            old_df = pd.read_parquet(pq_path)
            combined = pd.concat([old_df, new_df], ignore_index=True)
        else:
            combined = new_df
        combined = combined.drop_duplicates(subset=["chunk_id"], keep="last").reset_index(drop=True)
        combined.to_parquet(pq_path, index=False)

        with jsonl_path.open("w", encoding="utf-8") as f:
            for rec in combined.to_dict(orient="records"):
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return pq_path

    def _upsert_assets_store(
        self,
        assets: list[ResearchAsset],
        *,
        replace_existing: bool = False,
        write_dedup_report: bool = False,
    ) -> tuple[Path, dict[str, Any]]:
        assets_dir = self.curated_dir / "assets"
        cards_dir = assets_dir / "cards"
        assets_dir.mkdir(parents=True, exist_ok=True)
        cards_dir.mkdir(parents=True, exist_ok=True)

        pq_path = assets_dir / "research_assets.parquet"
        jsonl_path = assets_dir / "research_assets.jsonl"
        audit_jsonl = assets_dir / "audit_queue.jsonl"

        existing: list[ResearchAsset] = []
        if not replace_existing:
            if jsonl_path.is_file():
                for line in jsonl_path.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        existing.append(ResearchAsset(**json.loads(line)))
            if audit_jsonl.is_file():
                for line in audit_jsonl.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        existing.append(ResearchAsset(**json.loads(line)))

        by_id = {a.asset_id: a for a in existing}
        for a in assets:
            by_id[a.asset_id] = a
        all_assets, dedup_report = deduplicate_research_assets(list(by_id.values()))

        main_list = [a for a in all_assets if a.audit_status == "main"]
        audit_list = [a for a in all_assets if a.audit_status != "main"]

        json_cols = (
            "target_assets",
            "indicator_explanations",
            "construction_steps",
            "empirical_metrics",
            "empirical_figures",
            "reproduction_data_spec",
            "inputs_required",
            "missing_params",
            "evidence_quotes",
            "extractor_meta",
            "member_titles",
            "merged_from_ids",
            "tags",
            "backtest_refs",
        )
        rows = []
        for a in all_assets:
            d = a.model_dump()
            for k in json_cols:
                d[k] = json.dumps(d[k], ensure_ascii=False)
            rows.append(d)
        if rows:
            pd.DataFrame(rows).to_parquet(pq_path, index=False)
        else:
            pd.DataFrame(columns=list(ResearchAsset.model_fields.keys())).to_parquet(pq_path, index=False)

        with jsonl_path.open("w", encoding="utf-8") as f:
            for a in main_list:
                f.write(json.dumps(a.model_dump(), ensure_ascii=False) + "\n")
        with audit_jsonl.open("w", encoding="utf-8") as f:
            for a in audit_list:
                f.write(json.dumps(a.model_dump(), ensure_ascii=False) + "\n")
        if replace_existing:
            for old_card in cards_dir.glob("*.md"):
                old_card.unlink(missing_ok=True)
        for a in main_list:
            (cards_dir / f"{a.asset_id}.md").write_text(render_asset_card_md(a), encoding="utf-8")

        if write_dedup_report:
            (assets_dir / "dedup_report.json").write_text(
                json.dumps(dedup_report, ensure_ascii=False, indent=2), encoding="utf-8"
            )

        return pq_path, dedup_report

    # ------------------------------------------------------------------
    # Clean single RawRecord or local file
    # ------------------------------------------------------------------

    def clean_raw_record(self, rec: RawRecord, raw_bytes: bytes, raw_store: RawStorePort | None = None) -> CleanedDocument:
        """Convert any RawRecord into a Layer 1 CleanedDocument using tiered cleaners."""
        ext = (rec.file_ext or "").lower().lstrip(".")
        if ext == "pdf" or raw_bytes[:5] == b"%PDF-":
            doc = self.pdf_parser.parse(
                raw_bytes,
                raw_id=rec.raw_id,
                source_id=rec.source_id,
                source_name=rec.source_name,
                title=rec.title,
                author_or_org=rec.author_or_org,
                canonical_url=rec.canonical_url,
                publish_datetime=rec.publish_datetime,
                publish_date=rec.publish_date,
                publish_precision=rec.publish_precision,
                event_date=rec.event_date,
                raw_rel_path=rec.raw_rel_path,
            )
            doc.source_type = rec.source_type
            doc.available_datetime = rec.available_datetime or rec.publish_datetime or rec.ingested_at
            doc.tags = list(rec.tags)
            return doc

        tables = []
        if ext in ("html", "htm"):
            body, audit_d = extract_html_body(raw_bytes, convert_trad=self.cfg.etl.trad_to_simp)
        elif ext in ("vtt", "srt", "json3"):
            body, audit_d = clean_subtitle_text(raw_bytes, ext=ext, convert_trad=self.cfg.etl.trad_to_simp)
        elif ext == "xlsx" and raw_store is not None:
            abs_p = raw_store.resolve_abs_path(rec.raw_rel_path)
            tables = excel_to_tables(abs_p)
            body = "\n\n".join(f"## {t.caption}\n\n{t.markdown}" for t in tables if t.markdown)
            audit_d = {"trad_to_simp_applied": False, "dedup_paragraphs_removed": 0, "boilerplate_lines_removed": 0}
        else:
            raw_text = raw_bytes.decode("utf-8", errors="replace")
            if ext == "json":
                try:
                    parsed = json.loads(raw_text)
                    if isinstance(parsed, dict):
                        raw_text = str(
                            parsed.get("body_text")
                            or parsed.get("content")
                            or parsed.get("text")
                            or raw_text
                        )
                except json.JSONDecodeError:
                    pass
            body, audit_d = clean_general_text(raw_text, convert_trad=self.cfg.etl.trad_to_simp)

        # Also parse any attached Excel supplements
        if raw_store is not None:
            for att in rec.attachments:
                if att.kind == "table" and att.rel_path.lower().endswith(".xlsx"):
                    att_abs = raw_store.resolve_abs_path(att.rel_path)
                    if att_abs.is_file():
                        att_tables = excel_to_tables(att_abs)
                        tables.extend(att_tables)
                        if att_tables:
                            extra_md = "\n\n".join(f"### {t.caption}\n\n{t.markdown}" for t in att_tables if t.markdown)
                            body = f"{body}\n\n{extra_md}".strip()

        doc_id = f"doc_{hashlib.sha256(f'{rec.source_id}:{rec.content_sha256}'.encode('utf-8')).hexdigest()[:16]}"
        return CleanedDocument(
            doc_id=doc_id,
            raw_id=rec.raw_id,
            source_type=rec.source_type,
            source_id=rec.source_id,
            source_name=rec.source_name,
            title=rec.title,
            author_or_org=rec.author_or_org,
            canonical_url=rec.canonical_url,
            publish_datetime=rec.publish_datetime,
            publish_date=rec.publish_date or (rec.publish_datetime[:10] if rec.publish_datetime else ""),
            publish_precision=rec.publish_precision,
            event_date=rec.event_date,
            available_datetime=rec.available_datetime or rec.publish_datetime or rec.ingested_at,
            content_sha256=rec.content_sha256,
            body_sha256=sha256_text(body),
            dedup_group_id=sha256_text(body)[:16],
            body_markdown=body,
            page_count=1,
            tables=tables,
            tags=list(rec.tags),
            raw_rel_path=rec.raw_rel_path,
            cleaning_audit=CleaningAudit(
                trad_to_simp_applied=bool(audit_d.get("trad_to_simp_applied", False)),
                dedup_paragraphs_removed=int(audit_d.get("dedup_paragraphs_removed", 0)),
                boilerplate_lines_removed=int(audit_d.get("boilerplate_lines_removed", 0)),
                content_preserved=bool(audit_d.get("content_preserved", True)),
                tier_counts={"text_direct": 1},
            ),
            cleaned_at=now_iso(),
        )

    def run_clean_from_raw_store(
        self,
        raw_store: RawStorePort,
        *,
        source_types: list[SourceType] | None = None,
        source_ids: list[str] | None = None,
        since: str | None = None,
        limit: int | None = None,
    ) -> dict[str, Any]:
        """Incrementally pull pending records from Pillar 2 RawStorePort -> L1 + L2 -> callback."""
        docs_batch: list[CleanedDocument] = []
        chunks_batch: list[DocumentChunk] = []
        stats = {"seen": 0, "cleaned": 0, "skipped": 0, "failed": 0, "chunks": 0}

        for rec in raw_store.iter_pending_for_etl(
            consumer_name=CONSUMER_NAME,
            consumer_version=CLEAN_VERSION,
            source_types=source_types,
            source_ids=source_ids,
            since_ingested_at=since,
            limit=limit,
        ):
            stats["seen"] += 1
            if self.state.is_done(rec.raw_id, "L1_clean", CLEAN_VERSION, input_sha256=rec.content_sha256):
                stats["skipped"] += 1
                continue
            try:
                raw_bytes = raw_store.read_raw_bytes(rec.raw_id)
                doc = self.clean_raw_record(rec, raw_bytes, raw_store=raw_store)
                md_rel = self._write_clean_md(doc)
                doc_chunks = chunk_document(doc)

                docs_batch.append(doc)
                chunks_batch.extend(doc_chunks)

                self.state.mark(
                    rec.raw_id,
                    "L1_clean",
                    CLEAN_VERSION,
                    status="done",
                    input_sha256=rec.content_sha256,
                    output_ref=md_rel,
                    metrics={"chunks": len(doc_chunks), "chars": len(doc.body_markdown)},
                )
                raw_store.mark_etl_status(
                    raw_id=rec.raw_id,
                    consumer_name=CONSUMER_NAME,
                    consumer_version=CLEAN_VERSION,
                    status="done",
                    curated_rel_path=f"curated/{md_rel}",
                    extracted_search_text=doc.body_markdown[:20000],
                )
                stats["cleaned"] += 1
                stats["chunks"] += len(doc_chunks)
            except Exception as exc:  # noqa: BLE001
                stats["failed"] += 1
                self.state.mark(
                    rec.raw_id,
                    "L1_clean",
                    CLEAN_VERSION,
                    status="failed",
                    input_sha256=rec.content_sha256,
                    error_msg=str(exc),
                )
                raw_store.mark_etl_status(
                    raw_id=rec.raw_id,
                    consumer_name=CONSUMER_NAME,
                    consumer_version=CLEAN_VERSION,
                    status="failed",
                    error_message=str(exc),
                )

        if docs_batch:
            self._upsert_documents_parquet(docs_batch)
        if chunks_batch:
            self._upsert_chunks_store(chunks_batch)
        refresh_duckdb_views(self.curated_dir)
        sync_curated_to_unified_db(self.cfg)
        return stats

    def ingest_cleaned_documents(self, docs: list[CleanedDocument]) -> dict[str, int]:
        """Directly persist Layer 1 docs + Layer 2 chunks (useful for local PDFs & tests)."""
        chunks: list[DocumentChunk] = []
        for d in docs:
            self._write_clean_md(d)
            chunks.extend(chunk_document(d))
        if docs:
            self._upsert_documents_parquet(docs)
        if chunks:
            self._upsert_chunks_store(chunks)
        refresh_duckdb_views(self.curated_dir)
        sync_curated_to_unified_db(self.cfg)
        return {"docs": len(docs), "chunks": len(chunks)}

    # ------------------------------------------------------------------
    # Layer 3: ResearchAsset extraction
    # ------------------------------------------------------------------

    def run_extract_assets(
        self,
        *,
        prompt_name: str = "technical_highfreq_v1",
        mode: Literal["rule", "llm", "local_mlx", "hybrid"] = "rule",
        llm_client: Any = None,
        model: str | None = None,
        workers: int = 6,
        max_chunks: int | None = None,
        source_types: list[str] | None = None,
        source_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """Extract verifiable ResearchAssets from Layer 2 chunks (supports rule | llm | local_mlx | hybrid)."""
        chunks_pq = self.curated_dir / "chunks" / "chunks.parquet"
        if not chunks_pq.is_file():
            return {"chunks_seen": 0, "assets_total": 0, "main": 0, "ready_for_test": 0}

        prompt_path = self.cfg.configs_dir / "prompts" / f"{prompt_name}.yaml"
        spec = load_prompt_spec(prompt_path)

        # Ensure builtin indicators are present for readiness & availability matching
        metas = self.catalog_mgr.load()
        if not metas:
            metas = build_builtin_policy_indicators()
            self.catalog_mgr.save(metas)
        lookup = CatalogLookup(metas)

        # Detect available local high-freq datasets under curated/features/high_freq
        hf_dir = self.curated_dir / "features" / "high_freq"
        available_hf: set[str] = set()
        if hf_dir.exists():
            for child in hf_dir.iterdir():
                if child.is_dir() and child.name.startswith("dataset="):
                    available_hf.add(child.name.split("=", 1)[1])

        owns_client = False
        if mode == "local_mlx" and llm_client is None:
            llm_client = LocalMlxClient(
                model=model or default_local_model_id(),
                prompt_version=spec.version,
                cache_path=self.curated_dir / "_state" / "llm_cache.sqlite",
            )
            owns_client = True
        elif mode in ("llm", "hybrid") and llm_client is None:
            llm_client = LLMClient(
                model=model or self.cfg.etl.default_llm_model,
                prompt_version=spec.version,
                cache_path=self.curated_dir / "_state" / "llm_cache.sqlite",
            )
            owns_client = True

        try:
            extractor = ResearchAssetExtractor(
                spec,
                catalog=lookup,
                llm_client=llm_client,
                available_hf_datasets=available_hf,
            )
            chunks_df = pd.read_parquet(chunks_pq)
            if source_types:
                chunks_df = chunks_df[chunks_df["source_type"].isin(source_types)]
            if source_ids:
                chunks_df = chunks_df[chunks_df["source_id"].isin(source_ids)]

            chunks = [DocumentChunk(**row) for row in chunks_df.to_dict(orient="records")]
            extracted = extractor.extract_chunks(
                chunks, mode=mode, workers=workers, max_chunks=max_chunks
            )
            if extracted:
                self._upsert_assets_store(extracted)
            refresh_duckdb_views(self.curated_dir)
            sync_curated_to_unified_db(self.cfg)

            main_cnt = sum(1 for a in extracted if a.audit_status == "main")
            ready_cnt = sum(1 for a in extracted if a.verification_status == "ready_for_test")
            res: dict[str, Any] = {
                "mode": mode,
                "prompt": spec.version,
                "chunks_seen": len(chunks),
                "max_chunks": max_chunks,
                "assets_total": len(extracted),
                "main": main_cnt,
                "audit_queue": len(extracted) - main_cnt,
                "ready_for_test": ready_cnt,
            }
            if hasattr(llm_client, "perf"):
                res["local_perf"] = llm_client.perf.as_dict()
            elif hasattr(llm_client, "usage"):
                res["llm_usage"] = llm_client.usage.as_dict()
            return res
        finally:
            if owns_client and llm_client is not None and hasattr(llm_client, "close"):
                llm_client.close()

    # ------------------------------------------------------------------
    # Layer 3 (v4): Whole-Report Two-Stage Synthesis & Standalone Dedup
    # ------------------------------------------------------------------

    def _load_cleaned_documents(
        self,
        *,
        doc_ids: list[str] | None = None,
        source_types: list[str] | None = None,
        source_ids: list[str] | None = None,
        limit: int | None = None,
    ) -> list[CleanedDocument]:
        docs_pq = self.curated_dir / "docs" / "documents.parquet"
        if not docs_pq.is_file():
            return []
        df = pd.read_parquet(docs_pq)
        if doc_ids:
            df = df[df["doc_id"].isin(doc_ids)]
        if source_types:
            df = df[df["source_type"].isin(source_types)]
        if source_ids:
            df = df[df["source_id"].isin(source_ids)]
        if limit is not None and limit > 0:
            df = df.head(limit)

        docs: list[CleanedDocument] = []
        for row in df.to_dict(orient="records"):
            for k in ("page_map", "tables", "figures", "cleaning_audit", "tags"):
                if isinstance(row.get(k), str):
                    row[k] = json.loads(row[k])
            docs.append(CleanedDocument(**row))
        return docs

    def run_synthesize_reports(
        self,
        *,
        doc_ids: list[str] | None = None,
        source_types: list[str] | None = None,
        source_ids: list[str] | None = None,
        limit: int | None = None,
        prompt_name: str = "local_llm_prompts",
        max_factors_per_doc: int = 8,
        max_methodologies_per_doc: int = 3,
        model: str | None = None,
        llm_client: Any = None,
        replace_existing: bool = False,
        extract_figures: bool = True,
        output_shard: Path | str | None = None,
    ) -> dict[str, Any]:
        """Run v6 whole-report two-stage split synthesis (factor vs methodology) + figure cropping + gate + dedup + unified DB sync."""
        started_at = now_iso()
        docs = self._load_cleaned_documents(
            doc_ids=doc_ids,
            source_types=source_types or (None if doc_ids else ["report"]),
            source_ids=source_ids,
            limit=limit,
        )
        if not docs:
            return {"docs_loaded": 0, "assets_total": 0, "main": 0, "audit_queue": 0}

        prompt_file = prompt_name if prompt_name.endswith(".yaml") else f"{prompt_name}.yaml"
        prompt_path = self.cfg.configs_dir / "prompts" / prompt_file
        spec = load_synthesis_prompt(prompt_path)

        metas = self.catalog_mgr.load()
        if not metas:
            metas = build_builtin_policy_indicators()
            self.catalog_mgr.save(metas)
        lookup = CatalogLookup(metas)

        hf_dir = self.curated_dir / "features" / "high_freq"
        available_hf: set[str] = set()
        if hf_dir.exists():
            for child in hf_dir.iterdir():
                if child.is_dir() and child.name.startswith("dataset="):
                    available_hf.add(child.name.split("=", 1)[1])

        owns_client = False
        if llm_client is None:
            llm_client = LocalMlxClient(
                model=model or spec.default_model or DEFAULT_V4_MODEL,
                prompt_version=spec.version,
                cache_path=self.curated_dir / "_state" / "llm_cache.sqlite",
            )
            owns_client = True

        def _resolve_pdf(doc: CleanedDocument) -> Path | None:
            if not doc.raw_rel_path:
                return None
            p = self.cfg.data_root / doc.raw_rel_path
            if p.is_file() and p.suffix.lower() == ".pdf":
                return p
            return None

        try:
            synth = ReportSynthesizer(
                spec,
                llm_client,
                catalog=lookup,
                data_root=self.cfg.data_root,
                available_hf_datasets=available_hf,
                max_factors_per_doc=max(1, min(15, int(max_factors_per_doc))),
                max_methodologies_per_doc=max_methodologies_per_doc,
            )
            assets, reports = synth.synthesize_documents(
                docs,
                pdf_path_resolver=_resolve_pdf,
                extract_figures=extract_figures,
            )
            if output_shard is not None:
                shard_path = Path(output_shard)
                shard_path.parent.mkdir(parents=True, exist_ok=True)
                tmp = shard_path.with_name(f".{shard_path.name}.{os.getpid()}.tmp")
                with tmp.open("w", encoding="utf-8") as f:
                    for asset in assets:
                        f.write(json.dumps(asset.model_dump(), ensure_ascii=False) + "\n")
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp, shard_path)
                main_assets = [a for a in assets if a.audit_status == "main"]
                return {
                    "prompt": spec.version,
                    "model": getattr(llm_client, "model", ""),
                    "docs_loaded": len(docs),
                    "assets_synthesized": len(assets),
                    "main": len(main_assets),
                    "factors_main": sum(a.asset_category == "factor" for a in main_assets),
                    "methodologies_main": sum(a.asset_category == "methodology" for a in main_assets),
                    "audit_queue": len(assets) - len(main_assets),
                    "output_shard": str(shard_path),
                    "doc_dedup": reports["doc_dedup"],
                    "asset_dedup": reports["asset_dedup"],
                }
            _, store_dedup_report = self._upsert_assets_store(
                assets,
                replace_existing=replace_existing,
                write_dedup_report=True,
            )
            refresh_duckdb_views(self.curated_dir)

            main_assets = [a for a in assets if a.audit_status == "main"]
            main_cnt = len(main_assets)
            factors_main = sum(1 for a in main_assets if a.asset_category == "factor")
            methods_main = sum(1 for a in main_assets if a.asset_category == "methodology")
            rejected_cnt = len(assets) - main_cnt
            fig_cnt = sum(len(a.empirical_figures) for a in assets)

            db_sync_res = sync_curated_to_unified_db(
                self.cfg,
                prompt_run_meta={
                    "prompt_key": prompt_name,
                    "prompt_version": spec.version,
                    "model_name": getattr(llm_client, "model", ""),
                    "docs_processed": len(docs),
                    "factors_created": factors_main,
                    "methodologies_created": methods_main,
                    "rejected_count": rejected_cnt,
                    "dedup_merged_count": int(store_dedup_report.get("merged_duplicates") or 0),
                    "started_at": started_at,
                    "finished_at": now_iso(),
                    "summary": {
                        "assets_synthesized": len(assets),
                        "empirical_figures_extracted": fig_cnt,
                    },
                },
            )

            out: dict[str, Any] = {
                "prompt": spec.version,
                "model": getattr(llm_client, "model", ""),
                "docs_loaded": len(docs),
                "doc_dedup": reports["doc_dedup"],
                "assets_synthesized": len(assets),
                "main": main_cnt,
                "factors_main": factors_main,
                "methodologies_main": methods_main,
                "audit_queue": rejected_cnt,
                "empirical_figures_extracted": fig_cnt,
                "asset_dedup": store_dedup_report,
                "db_sync": db_sync_res,
            }
            if hasattr(llm_client, "perf"):
                out["local_perf"] = llm_client.perf.as_dict()
            return out
        finally:
            if owns_client and hasattr(llm_client, "close"):
                llm_client.close()

    def _load_all_stored_assets(self) -> list[ResearchAsset]:
        assets_dir = self.curated_dir / "assets"
        existing: list[ResearchAsset] = []
        for fname in ("research_assets.jsonl", "audit_queue.jsonl"):
            p = assets_dir / fname
            if p.is_file():
                for line in p.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        existing.append(ResearchAsset(**json.loads(line)))
        if not existing:
            pq = assets_dir / "research_assets.parquet"
            if pq.is_file():
                from research_hub.curated.sdk import _deserialize_asset_row

                existing = [_deserialize_asset_row(r) for r in pd.read_parquet(pq).to_dict(orient="records")]
        return existing

    def run_dedup_assets(self) -> dict[str, Any]:
        """Run standalone cross-report deduplication across all stored ResearchAssets and sync unified DB."""
        existing = self._load_all_stored_assets()
        _, report = self._upsert_assets_store(
            existing,
            replace_existing=True,
            write_dedup_report=True,
        )
        refresh_duckdb_views(self.curated_dir)
        sync_curated_to_unified_db(self.cfg)
        return report

    run_deduplicate_assets = run_dedup_assets

    def run_reclassify_and_clean(self) -> dict[str, Any]:
        """Batch-apply v6 deterministic reclassification, umbrella/template-leak guards, dedup & unified DB sync."""
        started_at = now_iso()
        existing = self._load_all_stored_assets()
        reclassified_ids: list[str] = []
        demoted_ids: list[str] = []
        cleaned_assets: list[ResearchAsset] = []

        for asset in existing:
            updated, info = reclassify_and_clean_asset(asset)
            if info["reclassified"]:
                reclassified_ids.append(updated.asset_id)
            if info["demoted_to_review"]:
                demoted_ids.append(updated.asset_id)
            cleaned_assets.append(updated)

        _, dedup_report = self._upsert_assets_store(
            cleaned_assets,
            replace_existing=True,
            write_dedup_report=True,
        )
        refresh_duckdb_views(self.curated_dir)

        final_assets = self._load_all_stored_assets()
        main_assets = [a for a in final_assets if a.audit_status == "main"]
        factors_main = sum(1 for a in main_assets if a.asset_category == "factor")
        methods_main = sum(1 for a in main_assets if a.asset_category == "methodology")
        rejected_cnt = len(final_assets) - len(main_assets)

        db_sync_res = sync_curated_to_unified_db(
            self.cfg,
            prompt_run_meta={
                "prompt_key": "reclassify_and_clean",
                "prompt_version": "v6.0",
                "model_name": "deterministic_v6_rules",
                "docs_processed": 0,
                "factors_created": factors_main,
                "methodologies_created": methods_main,
                "rejected_count": rejected_cnt,
                "dedup_merged_count": int(dedup_report.get("merged_duplicates") or 0),
                "started_at": started_at,
                "finished_at": now_iso(),
                "summary": {
                    "reclassified_count": len(reclassified_ids),
                    "demoted_count": len(demoted_ids),
                },
            },
        )
        return {
            "total_before": len(existing),
            "total_after": len(final_assets),
            "main": len(main_assets),
            "factors_main": factors_main,
            "methodologies_main": methods_main,
            "audit_queue": rejected_cnt,
            "reclassified_count": len(reclassified_ids),
            "reclassified_ids": reclassified_ids,
            "demoted_to_review_count": len(demoted_ids),
            "demoted_ids": demoted_ids,
            "dedup_report": dedup_report,
            "db_sync": db_sync_res,
        }

    # ------------------------------------------------------------------
    # Layer 4: Policy features & DuckDB refresh
    # ------------------------------------------------------------------

    def run_build_policy_features(self) -> dict[str, Any]:
        """Run deterministic PolicySignalEngine over Layer 1 policy docs -> Layer 4 PIT Parquet."""
        docs_pq = self.curated_dir / "docs" / "documents.parquet"
        self.catalog_mgr.save(build_builtin_policy_indicators())
        if not docs_pq.is_file():
            refresh_duckdb_views(self.curated_dir)
            return {"policy_docs": 0, "feature_rows": 0}

        df = pd.read_parquet(docs_pq)
        pol_df = df[df["source_type"] == "policy"]
        if pol_df.empty:
            refresh_duckdb_views(self.curated_dir)
            return {"policy_docs": 0, "feature_rows": 0}

        docs: list[CleanedDocument] = []
        for row in pol_df.to_dict(orient="records"):
            for k in ("page_map", "tables", "figures", "cleaning_audit", "tags"):
                if isinstance(row.get(k), str):
                    row[k] = json.loads(row[k])
            docs.append(CleanedDocument(**row))

        engine = PolicySignalEngine.from_config_dir(self.cfg.configs_dir / "policy_lexicons")
        scores, pit_rows = engine.score_documents(docs)
        written = self.pit_store.write_low_freq_rows(pit_rows)
        refresh_duckdb_views(self.curated_dir)
        return {"policy_docs": len(scores), "feature_rows": written}
