"""Rutas REST (solo lectura) para la API de nino-radar-peru."""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import HTTPException

from .provincial_summary import provincial_summary


def _clean_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Convierte DataFrame a registros JSON reemplazando NaN/NaT por None."""
    out = df.copy()
    for col in out.columns:
        if pd.api.types.is_datetime64_any_dtype(out[col]):
            out[col] = out[col].dt.strftime("%Y-%m-%d")
    return json.loads(out.to_json(orient="records", date_format="iso"))


@dataclass
class RadarStore:
    """Acceso cacheado a datasets procesados y lectura fresca de reportes JSON."""

    reports_dir: Path
    processed_dir: Path
    _cache: dict[str, Any] = field(default_factory=dict)

    def read_report(self, filename: str, label: str) -> dict[str, Any]:
        path = self.reports_dir / filename
        if not path.exists():
            raise HTTPException(
                status_code=503,
                detail=f"Report '{label}' ({filename}) is not available yet.",
            )
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise HTTPException(
                status_code=503,
                detail=f"Report '{label}' ({filename}) is malformed JSON.",
            ) from exc

    def read_report_optional(self, filename: str) -> dict[str, Any] | None:
        path = self.reports_dir / filename
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return None

    def _read_csv_cached(
        self, key: str, filename: str, *, parse_dates: list[str] | None = None, dtype: Any = None
    ) -> pd.DataFrame:
        if key not in self._cache:
            path = self.processed_dir / filename
            if not path.exists():
                raise HTTPException(
                    status_code=503,
                    detail=f"Processed dataset '{filename}' is not available.",
                )
            self._cache[key] = pd.read_csv(path, parse_dates=parse_dates, dtype=dtype)
        return self._cache[key]

    def read_geojson(self, filename: str) -> dict[str, Any]:
        key = f"geojson:{filename}"
        if key not in self._cache:
            path = self.processed_dir / filename
            if not path.exists():
                raise HTTPException(
                    status_code=503,
                    detail=f"GeoJSON '{filename}' is not available.",
                )
            self._cache[key] = json.loads(path.read_text(encoding="utf-8"))
        return self._cache[key]

    def enso_df(self) -> pd.DataFrame:
        return self._read_csv_cached("enso", "enso_indices_monthly.csv", parse_dates=["date"])

    def regions_meta_df(self) -> pd.DataFrame:
        return self._read_csv_cached(
            "regions_meta", "regions_metadata.csv", dtype={"ubigeo_dep": str}
        )

    def provinces_meta_df(self) -> pd.DataFrame:
        return self._read_csv_cached(
            "provinces_meta", "provinces_metadata.csv", dtype={"ubigeo_prov": str}
        )

    def regions_monthly_df(self) -> pd.DataFrame:
        return self._read_csv_cached(
            "regions_monthly", "climate_regions_monthly.csv", parse_dates=["date"]
        )

    def regions_daily_df(self) -> pd.DataFrame:
        return self._read_csv_cached(
            "regions_daily", "climate_regions_daily.csv.gz", parse_dates=["date"]
        )

    def provinces_recent_df(self) -> pd.DataFrame:
        return self._read_csv_cached(
            "provinces_recent", "climate_provinces_daily_recent.csv.gz", parse_dates=["date"]
        )

    def manifest(self) -> dict[str, Any] | None:
        key = "manifest"
        if key not in self._cache:
            path = self.processed_dir / "data_manifest.json"
            self._cache[key] = (
                json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
            )
        return self._cache[key]

    def active_models(self):
        version = self.read_report("active.json", "active models")["version"]
        return self.read_report(f"territorial/{version}/results.json", "territorial models")

    def attach_models(self, records, level):
        release = self.active_models() if (self.reports_dir / "active.json").exists() else None
        territories = release["territories"][level] if release else {}
        if level == "region" and (self.processed_dir / "provinces_metadata.csv").exists():
            models = release["territories"]["province"] if release else {}
            by_region = defaultdict(list)
            for province in self.provinces_meta_df().itertuples(index=False):
                by_region[province.region_code].append(models.get(province.province_code, {}))
            for record in records:
                record["provincial_summary"] = provincial_summary(by_region[record["region_code"]])
        for record in records:
            row = territories.get(record[level + "_code"], {})
            for key in ("cluster", "pc1", "pc2"):
                record[key] = row.get(key)
            if row:
                record["local_model"] = {
                    key: value for key, value in row.items() if key != "validation"
                }
                record["local_model"]["version"] = release["version"]
        return release["regimes"][level] if release else None
