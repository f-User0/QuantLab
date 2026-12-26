"""Strict Point-in-Time (PIT) Parquet Feature Store & Zero-Copy DuckDB Views.

Handles:
  - Partitioned low-frequency / event features: `features/low_freq/freq=<f>/year=<YYYY>/part.parquet`
  - Partitioned high-frequency features:        `features/high_freq/dataset=<ds>/dt=<YYYY-MM-DD>/part.parquet`
  - Trading calendar & Wind week mapping:       `features/trading_calendar.parquet`
  - Strict PIT `align_pit_panel`: backward `merge_asof` on `available_datetime` (never `obs_date`!),
    with foreign timezone shift and optional curve derived features.
  - Zero-copy DuckDB unified SQL view catalog:  `research_hub.duckdb`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import duckdb
import numpy as np
import pandas as pd

from research_hub.curated.schemas import HighFreqRow, IndicatorMeta, PitFeatureRow


def _to_naive_ts(series: pd.Series) -> pd.Series:
    """Parse ISO strings (including +08:00) into tz-naive local Beijing timestamps for merge_asof."""
    cleaned = series.astype(str).str.strip().str.replace("T", " ", regex=False)
    cleaned = cleaned.str.replace(r"[+-]\d{2}:?\d{2}$", "", regex=True).str.strip()
    return pd.to_datetime(cleaned, errors="coerce")


class PitFeatureStore:
    """Read/write partitioned PIT Parquet feature tables under `curated/features/`."""

    def __init__(self, curated_dir: Path) -> None:
        self.curated_dir = Path(curated_dir)
        self.features_dir = self.curated_dir / "features"
        self.low_freq_dir = self.features_dir / "low_freq"
        self.high_freq_dir = self.features_dir / "high_freq"
        self.calendar_path = self.features_dir / "trading_calendar.parquet"

    def save_trading_calendar(self, api_wind_date_csv: Path | str) -> Path:
        df = pd.read_csv(api_wind_date_csv, encoding="utf-8-sig")
        df["rdate"] = pd.to_datetime(df["rdate"], errors="raise").dt.strftime("%Y-%m-%d")
        df["week_id"] = pd.to_numeric(df["week_id"], errors="raise").astype(int)
        df = df.drop_duplicates(subset=["rdate"]).sort_values("rdate").reset_index(drop=True)
        self.calendar_path.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(self.calendar_path, index=False)
        return self.calendar_path

    def write_low_freq_rows(self, rows: Iterable[PitFeatureRow]) -> int:
        df = pd.DataFrame([r.model_dump() for r in rows])
        if df.empty:
            return 0
        df["year"] = df["obs_date"].astype(str).str.slice(0, 4)
        written = 0
        for (freq, year), group in df.groupby(["frequency", "year"]):
            part_dir = self.low_freq_dir / f"freq={freq}" / f"year={year}"
            part_dir.mkdir(parents=True, exist_ok=True)
            part_file = part_dir / "part.parquet"
            chunk = group.drop(columns=["year"]).copy()
            if part_file.is_file():
                existing = pd.read_parquet(part_file)
                chunk = pd.concat([existing, chunk], ignore_index=True)
            chunk = chunk.drop_duplicates(
                subset=["series_id", "obs_date", "available_datetime", "revision_seq"],
                keep="last",
            ).sort_values(["series_id", "available_datetime", "obs_date"])
            chunk.to_parquet(part_file, index=False)
            written += len(group)
        return written

    def write_high_freq_rows(self, rows: Iterable[HighFreqRow]) -> int:
        df = pd.DataFrame([r.model_dump() for r in rows])
        if df.empty:
            return 0
        df["dt"] = df["event_ts"].astype(str).str.slice(0, 10)
        written = 0
        for (dataset, dt), group in df.groupby(["dataset", "dt"]):
            part_dir = self.high_freq_dir / f"dataset={dataset}" / f"dt={dt}"
            part_dir.mkdir(parents=True, exist_ok=True)
            part_file = part_dir / "part.parquet"
            chunk = group.drop(columns=["dt"]).copy()
            if part_file.is_file():
                existing = pd.read_parquet(part_file)
                chunk = pd.concat([existing, chunk], ignore_index=True)
            chunk = chunk.drop_duplicates(
                subset=["dataset", "symbol", "event_ts"], keep="last"
            ).sort_values(["symbol", "event_ts"])
            chunk.to_parquet(part_file, index=False)
            written += len(group)
        return written

    def import_wide_csv(
        self,
        csv_path: Path | str,
        *,
        frequency: str = "daily",
        release_lag_bdays: int = 0,
        source_id: str = "wind_wide_csv",
        series_whitelist: list[str] | None = None,
    ) -> int:
        """Ingest bond-strategy style wide CSV (`daily_output.csv`, `weekly_output.csv`, `monthly_output.csv`)."""
        raw = pd.read_csv(csv_path, low_memory=False)
        period_col = raw.columns[0]
        periods = raw.pop(period_col)

        if series_whitelist:
            keep = [c for c in raw.columns if c in set(series_whitelist)]
            raw = raw[keep]

        if frequency == "daily":
            obs_dt = pd.to_datetime(periods, errors="coerce")
            avail_dt = obs_dt + pd.offsets.BDay(release_lag_bdays)
        elif frequency == "weekly":
            if not self.calendar_path.is_file():
                raise FileNotFoundError(
                    f"周频导入需要 trading_calendar.parquet ({self.calendar_path}) 进行交易周最后一日映射"
                )
            cal = pd.read_parquet(self.calendar_path)
            cal["rdate"] = pd.to_datetime(cal["rdate"])
            last_day = cal.groupby("week_id")["rdate"].max()
            obs_dt = pd.to_numeric(periods, errors="coerce").map(last_day)
            avail_dt = obs_dt + pd.offsets.BDay(release_lag_bdays)
        elif frequency == "monthly":
            txt = periods.astype(str).str.replace(r"\.0$", "", regex=True)
            obs_dt = pd.PeriodIndex(txt, freq="M").to_timestamp(how="end").normalize()
            avail_dt = obs_dt + pd.offsets.BDay(release_lag_bdays)
        else:
            raise ValueError(f"Unsupported frequency: {frequency}")

        raw = raw.apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        raw["_obs_date"] = obs_dt.dt.strftime("%Y-%m-%d")
        raw["_avail_dt"] = avail_dt.dt.strftime("%Y-%m-%d")
        raw = raw.dropna(subset=["_obs_date", "_avail_dt"])

        melted = raw.melt(
            id_vars=["_obs_date", "_avail_dt"],
            var_name="series_id",
            value_name="value",
        ).dropna(subset=["value"])

        if melted.empty:
            return 0

        melted["frequency"] = frequency
        melted["source_id"] = source_id
        melted["raw_id"] = ""
        melted["doc_id"] = ""
        melted["revision_seq"] = 1
        melted = melted.rename(columns={"_obs_date": "obs_date", "_avail_dt": "available_datetime"})
        melted["year"] = melted["obs_date"].str.slice(0, 4)

        written = 0
        for year, grp in melted.groupby("year"):
            part_dir = self.low_freq_dir / f"freq={frequency}" / f"year={year}"
            part_dir.mkdir(parents=True, exist_ok=True)
            part_file = part_dir / "part.parquet"
            chunk = grp.drop(columns=["year"]).copy()
            if part_file.is_file():
                existing = pd.read_parquet(part_file)
                chunk = pd.concat([existing, chunk], ignore_index=True)
            chunk = chunk.drop_duplicates(
                subset=["series_id", "obs_date", "available_datetime", "revision_seq"],
                keep="last",
            )
            chunk.to_parquet(part_file, index=False)
            written += len(grp)
        return written

    def load_low_freq(
        self,
        series_ids: list[str] | None = None,
        start: str | None = None,
        end: str | None = None,
    ) -> pd.DataFrame:
        files = sorted(self.low_freq_dir.rglob("*.parquet")) if self.low_freq_dir.exists() else []
        if not files:
            return pd.DataFrame(columns=list(PitFeatureRow.model_fields.keys()))

        con = duckdb.connect()
        try:
            glob_pat = (self.low_freq_dir / "**" / "*.parquet").as_posix()
            clauses = ["1=1"]
            params: list[object] = []
            if series_ids:
                placeholders = ",".join(["?"] * len(series_ids))
                clauses.append(f"series_id IN ({placeholders})")
                params.extend(series_ids)
            if end:
                clauses.append("substr(available_datetime, 1, 10) <= ?")
                params.append(end[:10])
            sql = f"SELECT * FROM read_parquet('{glob_pat}', union_by_name=true) WHERE {' AND '.join(clauses)}"
            df = con.execute(sql, params).df()
        finally:
            con.close()

        if start and not df.empty:
            # Keep one prior point before start for forward-fill / merge_asof continuity
            pass
        return df

    def load_high_freq(
        self,
        dataset: str,
        *,
        symbols: list[str] | None = None,
        start_ts: str | None = None,
        end_ts: str | None = None,
    ) -> pd.DataFrame:
        ds_dir = self.high_freq_dir / f"dataset={dataset}"
        if not ds_dir.exists() or not any(ds_dir.rglob("*.parquet")):
            return pd.DataFrame(columns=list(HighFreqRow.model_fields.keys()))

        con = duckdb.connect()
        try:
            glob_pat = (ds_dir / "**" / "*.parquet").as_posix()
            clauses = ["1=1"]
            params: list[object] = []
            if symbols:
                ph = ",".join(["?"] * len(symbols))
                clauses.append(f"symbol IN ({ph})")
                params.extend(symbols)
            if start_ts:
                clauses.append("event_ts >= ?")
                params.append(start_ts)
            if end_ts:
                clauses.append("event_ts <= ?")
                params.append(end_ts)
            sql = (
                f"SELECT * FROM read_parquet('{glob_pat}', union_by_name=true) "
                f"WHERE {' AND '.join(clauses)} ORDER BY event_ts ASC"
            )
            return con.execute(sql, params).df()
        finally:
            con.close()


def align_pit_panel(
    long_df: pd.DataFrame,
    *,
    start: str,
    end: str,
    freq: str = "daily",
    catalog_by_id: dict[str, IndicatorMeta] | None = None,
    include_curve_features: bool = False,
) -> pd.DataFrame:
    """Strictly Point-in-Time panel alignment via backward `merge_asof` on `available_datetime`.

    Guarantees ZERO lookahead leakage:
      - An observation at `obs_date = 2025-01-31` with `available_datetime = 2025-02-15`
        will NEVER appear on any panel row dated `< 2025-02-15`!
      - Foreign series (`timezone_shift_bdays > 0`) are shifted forward by business days.
    """
    if long_df.empty:
        return pd.DataFrame(index=pd.DatetimeIndex([], name="date"))

    df = long_df.copy()
    df["_avail_ts"] = _to_naive_ts(df["available_datetime"]).dt.normalize()
    df = df.dropna(subset=["_avail_ts"])

    # Apply per-series timezone shift if present in indicator catalog
    if catalog_by_id:
        for sid, meta in catalog_by_id.items():
            if meta.timezone_shift_bdays > 0:
                mask = df["series_id"] == sid
                if mask.any():
                    df.loc[mask, "_avail_ts"] = df.loc[mask, "_avail_ts"] + pd.offsets.BDay(
                        meta.timezone_shift_bdays
                    )

    start_ts = pd.Timestamp(start).normalize()
    end_ts = pd.Timestamp(end).normalize()
    if freq == "daily":
        # Prefer actual daily dates present in daily series, else business days
        daily_dates = df.loc[df["frequency"] == "daily", "_avail_ts"].dropna().unique()
        daily_idx = pd.DatetimeIndex(sorted(daily_dates))
        daily_idx = daily_idx[(daily_idx >= start_ts) & (daily_idx <= end_ts)]
        if len(daily_idx) == 0:
            daily_idx = pd.bdate_range(start_ts, end_ts)
    elif freq == "weekly":
        daily_idx = pd.date_range(start_ts, end_ts, freq="W-FRI")
    elif freq == "monthly":
        daily_idx = pd.date_range(start_ts, end_ts, freq="ME")
    else:
        daily_idx = pd.bdate_range(start_ts, end_ts)

    base = pd.DataFrame({"date": daily_idx}).sort_values("date")
    series_frames: list[pd.Series] = []

    for sid, grp in df.groupby("series_id"):
        g = (
            grp.sort_values(["_avail_ts", "revision_seq"])
            .drop_duplicates(subset=["_avail_ts"], keep="last")
            .loc[:, ["_avail_ts", "value"]]
        )
        merged = pd.merge_asof(
            base,
            g,
            left_on="date",
            right_on="_avail_ts",
            direction="backward",
            allow_exact_matches=True,
        )
        s = pd.Series(merged["value"].to_numpy(), index=daily_idx, name=str(sid))
        series_frames.append(s)

    panel = pd.concat(series_frames, axis=1) if series_frames else pd.DataFrame(index=daily_idx)
    panel.index.name = "date"

    if include_curve_features:
        tenors = {
            "1y": "TB1YWI0C",
            "3y": "TB3YWI0C",
            "5y": "TB5YWI0C",
            "7y": "TB7YWI0C",
            "10y": "TB0YWI0C",
        }
        present = {t: c for t, c in tenors.items() if c in panel.columns}
        if present:
            panel["CURVE__level"] = panel[list(present.values())].mean(axis=1)
        if {"1y", "10y"}.issubset(present):
            panel["CURVE__slope_10y_1y"] = panel[present["10y"]] - panel[present["1y"]]
        if {"3y", "10y"}.issubset(present):
            panel["CURVE__slope_10y_3y"] = panel[present["10y"]] - panel[present["3y"]]
        if {"1y", "5y", "10y"}.issubset(present):
            panel["CURVE__curvature_1_5_10"] = (
                2.0 * panel[present["5y"]] - panel[present["1y"]] - panel[present["10y"]]
            )
        for t, col in present.items():
            panel[f"CURVE__{t}_d1"] = panel[col].diff(1)
            panel[f"CURVE__{t}_d5"] = panel[col].diff(5)

    return panel


def refresh_duckdb_views(curated_dir: Path) -> Path:
    """Create or refresh zero-copy SQL views over all 4 curated Parquet layers in `research_hub.duckdb`."""
    curated = Path(curated_dir)
    curated.mkdir(parents=True, exist_ok=True)
    db_path = curated / "research_hub.duckdb"
    con = duckdb.connect(str(db_path))
    try:
        views: list[tuple[str, Path, bool]] = [
            ("v_documents", curated / "docs" / "documents.parquet", False),
            ("v_chunks", curated / "chunks" / "chunks.parquet", False),
            ("v_research_assets", curated / "assets" / "research_assets.parquet", False),
            ("v_indicator_catalog", curated / "features" / "indicator_catalog.parquet", False),
            ("v_trading_calendar", curated / "features" / "trading_calendar.parquet", False),
            ("v_features_low_freq", curated / "features" / "low_freq", True),
            ("v_features_high_freq", curated / "features" / "high_freq", True),
        ]
        for view_name, target, is_glob_dir in views:
            if is_glob_dir:
                if target.exists() and any(target.rglob("*.parquet")):
                    pat = (target / "**" / "*.parquet").as_posix()
                    con.execute(
                        f"CREATE OR REPLACE VIEW {view_name} AS "
                        f"SELECT * FROM read_parquet('{pat}', union_by_name=true)"
                    )
            else:
                if target.is_file():
                    con.execute(
                        f"CREATE OR REPLACE VIEW {view_name} AS "
                        f"SELECT * FROM read_parquet('{target.as_posix()}')"
                    )
    finally:
        con.close()
    return db_path
