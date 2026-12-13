"""Rutas REST (solo lectura) para la API de nino-radar-peru."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import APIRouter, HTTPException, Query

PHASE_LABELS = {
    "el_nino": "El Niño",
    "la_nina": "La Niña",
    "neutral": "Neutral",
}

COASTAL_LABELS = {
    "el_nino_costero": "Coastal El Niño",
    "la_nina_costera": "Coastal La Niña",
    "neutral": "Neutral",
}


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


def build_router(store: RadarStore) -> APIRouter:
    router = APIRouter()

    @router.get("/health", tags=["system"])
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "nino-radar-peru",
            "version": "0.1.0",
        }

    @router.get("/api/status", tags=["system"])
    def api_status() -> dict[str, Any]:
        clusters = store.read_report_optional("clusters.json")
        anomalies = store.read_report_optional("anomalies.json")
        anomalies_extra = store.read_report_optional("anomalies_extra.json")
        drift_timeline = store.read_report_optional("drift_timeline.json")
        manifest = store.manifest()

        clusters_stub = bool(clusters.get("stub", True)) if clusters else True
        anomalies_stub = bool(anomalies.get("stub", True)) if anomalies else True
        any_stub = clusters_stub or anomalies_stub

        enso_exists = (store.processed_dir / "enso_indices_monthly.csv").exists()
        daily_exists = (store.processed_dir / "climate_regions_daily.csv.gz").exists()
        monthly_exists = (store.processed_dir / "climate_regions_monthly.csv").exists()
        prov_recent_exists = (
            store.processed_dir / "climate_provinces_daily_recent.csv.gz"
        ).exists()
        geo_dep_exists = (store.processed_dir / "peru_departamentos.geojson").exists()
        geo_prov_exists = (store.processed_dir / "peru_provincias.geojson").exists()

        date_min = None
        date_max = None
        if manifest and "temporal_splits" in manifest:
            date_min = manifest["temporal_splits"].get("start_date")
            date_max = manifest["temporal_splits"].get("end_date")

        drift_summary = None
        if anomalies and isinstance(anomalies.get("drift"), dict):
            d = anomalies["drift"]
            drift_summary = {
                "alert": bool(d.get("alert", False)),
                "window_end": d.get("window_end"),
                "window_days": d.get("window_days"),
                "anomaly_rate": d.get("anomaly_rate"),
                "threshold": d.get("threshold"),
                "max_psi": d.get("max_psi"),
            }

        return {
            "status": "ok" if (anomalies is not None and enso_exists) else "degraded",
            "stub": any_stub,
            "demo_mode": any_stub,
            "artifacts": {
                "clusters": {
                    "exists": clusters is not None,
                    "stub": clusters_stub,
                    "generated_at": clusters.get("generated_at") if clusters else None,
                },
                "anomalies": {
                    "exists": anomalies is not None,
                    "stub": anomalies_stub,
                    "generated_at": anomalies.get("generated_at") if anomalies else None,
                },
                "anomalies_extra": {"exists": anomalies_extra is not None},
                "drift_timeline": {"exists": drift_timeline is not None},
                "enso": {"exists": enso_exists},
                "climate_regions_daily": {"exists": daily_exists},
                "climate_regions_monthly": {"exists": monthly_exists},
                "climate_provinces_daily_recent": {"exists": prov_recent_exists},
                "geojson_departamentos": {"exists": geo_dep_exists},
                "geojson_provincias": {"exists": geo_prov_exists},
            },
            "data_coverage": {
                "date_min": date_min,
                "date_max": date_max,
                "n_regions": (
                    manifest["datasets"]["regions_metadata"]["rows"]
                    if manifest and "datasets" in manifest
                    else None
                ),
                "n_provinces": (
                    manifest["datasets"]["provinces_metadata"]["rows"]
                    if manifest and "datasets" in manifest
                    else None
                ),
            },
            "drift": drift_summary,
        }

    @router.get("/api/clusters", tags=["models"])
    def api_clusters() -> dict[str, Any]:
        return store.read_report("clusters.json", "clusters")

    @router.get("/api/anomalies", tags=["models"])
    def api_anomalies(
        region: str | None = Query(default=None, description="Optional region name filter"),
    ) -> dict[str, Any]:
        payload = store.read_report("anomalies.json", "anomalies")
        if region is None:
            return payload
        target = region.strip().lower()
        filtered = dict(payload)
        if isinstance(payload.get("recent"), list):
            filtered["recent"] = [
                row
                for row in payload["recent"]
                if str(row.get("region", "")).lower() == target
            ]
        if isinstance(payload.get("summary"), dict):
            summary = dict(payload["summary"])
            if isinstance(summary.get("by_region"), list):
                summary["by_region"] = [
                    row
                    for row in summary["by_region"]
                    if str(row.get("region", "")).lower() == target
                ]
            filtered["summary"] = summary
        return filtered

    @router.get("/api/anomalies/extra", tags=["models"])
    def api_anomalies_extra() -> dict[str, Any]:
        return store.read_report("anomalies_extra.json", "anomalies_extra")

    @router.get("/api/drift", tags=["models"])
    def api_drift() -> dict[str, Any]:
        return store.read_report("drift_timeline.json", "drift_timeline")

    @router.get("/api/enso", tags=["climate"])
    def api_enso(
        start_year: int = Query(default=2000, ge=1982, le=2100),
        end_year: int | None = Query(default=None, ge=1982, le=2100),
    ) -> dict[str, Any]:
        df = store.enso_df()
        if df.empty:
            raise HTTPException(status_code=503, detail="ENSO dataset is empty.")

        latest_row = df.iloc[-1]
        raw_phase = str(latest_row.get("enso_phase", "neutral"))
        raw_coastal = str(latest_row.get("coastal_phase", "neutral"))
        latest = {
            "date": latest_row["date"].strftime("%Y-%m-%d"),
            "year": int(latest_row["year"]),
            "month": int(latest_row["month"]),
            "nino34_anom": float(latest_row["nino34_anom"]),
            "nino34_sst": float(latest_row["nino34_sst"]),
            "nino34_anom_3m": (
                None
                if pd.isna(latest_row["nino34_anom_3m"])
                else float(latest_row["nino34_anom_3m"])
            ),
            "oni": None if pd.isna(latest_row["oni"]) else float(latest_row["oni"]),
            "nino12_anom": float(latest_row["nino12_anom"]),
            "nino12_sst": float(latest_row["nino12_sst"]),
            "icen_approx": (
                None if pd.isna(latest_row["icen_approx"]) else float(latest_row["icen_approx"])
            ),
            "soi": None if pd.isna(latest_row["soi"]) else float(latest_row["soi"]),
            "mei_v2": None if pd.isna(latest_row["mei_v2"]) else float(latest_row["mei_v2"]),
            "phase": PHASE_LABELS.get(raw_phase, raw_phase),
            "enso_phase": raw_phase,
            "is_el_nino_month": bool(latest_row["is_el_nino_month"]),
            "coastal_phase": raw_coastal,
            "coastal_label": COASTAL_LABELS.get(raw_coastal, raw_coastal),
            "is_coastal_el_nino": bool(latest_row.get("is_coastal_el_nino", False)),
        }

        filtered = df.loc[df["year"] >= start_year]
        if end_year is not None:
            filtered = filtered.loc[filtered["year"] <= end_year]

        holdout = df.loc[df["date"] >= pd.Timestamp("2024-07-01")]
        series_cols = [
            "date",
            "year",
            "month",
            "nino34_anom",
            "oni",
            "nino12_anom",
            "icen_approx",
            "soi",
            "mei_v2",
            "enso_phase",
            "is_el_nino_month",
            "coastal_phase",
        ]
        return {
            "source": "NOAA CPC / NOAA PSL",
            "latest": latest,
            "summary": {
                "n_months_total": int(len(df)),
                "date_min": df["date"].min().strftime("%Y-%m-%d"),
                "date_max": df["date"].max().strftime("%Y-%m-%d"),
                "el_nino_months_total": int(df["is_el_nino_month"].sum()),
                "holdout_el_nino_months": int(holdout["is_el_nino_month"].sum()),
                "holdout_nino34_ge_05_months": int((holdout["nino34_anom"] >= 0.5).sum()),
            },
            "series": _clean_records(filtered[series_cols]),
        }

    @router.get("/api/regions", tags=["climate"])
    def api_regions() -> dict[str, Any]:
        meta = store.regions_meta_df().copy()
        anomalies = store.read_report_optional("anomalies.json")
        clusters = store.read_report_optional("clusters.json")

        anom_rate_map: dict[str, float] = {}
        recent_map: dict[str, dict[str, Any]] = {}
        if anomalies:
            for item in anomalies.get("summary", {}).get("by_region", []):
                anom_rate_map[str(item["region"])] = float(item["anomaly_rate"])
            for item in anomalies.get("recent", []):
                reg = str(item["region"])
                if reg not in recent_map or str(item["date"]) >= str(recent_map[reg]["date"]):
                    recent_map[reg] = item

        cluster_map: dict[str, dict[str, Any]] = {}
        if clusters:
            for item in clusters.get("regions", []):
                cluster_map[str(item["region"])] = item

        records = _clean_records(meta)
        for rec in records:
            reg = rec["region"]
            rec["holdout_anomaly_rate"] = anom_rate_map.get(reg)
            rec["latest_anomaly"] = recent_map.get(reg)
            c_info = cluster_map.get(reg)
            if c_info:
                rec["cluster"] = c_info.get("cluster")
                rec["pc1"] = c_info.get("PC1", c_info.get("pca_x"))
                rec["pc2"] = c_info.get("PC2", c_info.get("pca_y"))
            else:
                rec["cluster"] = None
                rec["pc1"] = None
                rec["pc2"] = None

        return {"count": len(records), "regions": records}

    @router.get("/api/regions/{region_code}/series", tags=["climate"])
    def api_region_series(
        region_code: str,
        freq: str = Query(default="monthly", pattern="^(monthly|daily)$"),
        start_date: str = Query(default="2018-01-01"),
    ) -> dict[str, Any]:
        code = region_code.upper()
        meta = store.regions_meta_df()
        matched = meta.loc[meta["region_code"] == code]
        if matched.empty:
            raise HTTPException(status_code=404, detail=f"Unknown region_code: {region_code}")

        if freq == "monthly":
            df = store.regions_monthly_df()
            cols = [
                "date",
                "tmean",
                "tmax",
                "tmin",
                "precip_sum",
                "precip_max_day",
                "soil_moisture",
                "nino34_anom",
                "nino12_anom",
                "enso_phase",
            ]
        else:
            df = store.regions_daily_df()
            cols = [
                "date",
                "tmean",
                "tmax",
                "tmin",
                "precip",
                "precip_7d",
                "precip_max_prov",
                "soil_moisture",
            ]

        sub = df.loc[(df["region_code"] == code) & (df["date"] >= pd.Timestamp(start_date))]
        return {
            "region_code": code,
            "region": str(matched["region"].iloc[0]),
            "freq": freq,
            "count": int(len(sub)),
            "series": _clean_records(sub[cols]),
        }

    @router.get("/api/provinces", tags=["climate"])
    def api_provinces(
        region_code: str | None = Query(default=None),
        window_days: int = Query(default=30, ge=7, le=365),
    ) -> dict[str, Any]:
        pmeta = store.provinces_meta_df()
        recent = store.provinces_recent_df()
        max_date = recent["date"].max()
        cutoff = max_date - pd.Timedelta(days=window_days - 1)
        win = recent.loc[recent["date"] >= cutoff]

        if region_code:
            code = region_code.upper()
            pmeta = pmeta.loc[pmeta["region_code"] == code]
            win = win.loc[win["region_code"] == code]

        agg_spec: dict[str, tuple[str, str]] = {
            "tmean_recent": ("tmean", "mean"),
            "tmax_recent": ("tmax", "max"),
            "precip_sum_recent": ("precip", "sum"),
            "precip_7d_max": ("precip_7d", "max"),
        }
        if "soil_moisture" in win.columns:
            agg_spec["soil_moisture_recent"] = ("soil_moisture", "mean")

        stats = win.groupby("province_code", as_index=False).agg(**agg_spec)
        for col in ("tmean_recent", "tmax_recent", "precip_sum_recent", "precip_7d_max"):
            stats[col] = stats[col].round(2)
        if "soil_moisture_recent" in stats.columns:
            stats["soil_moisture_recent"] = stats["soil_moisture_recent"].round(4)

        merged = pmeta.merge(stats, on="province_code", how="left")
        return {
            "window_days": window_days,
            "window_end": max_date.strftime("%Y-%m-%d"),
            "count": int(len(merged)),
            "provinces": _clean_records(merged),
        }

    @router.get("/api/geojson/departamentos", tags=["geo"])
    def api_geojson_departamentos() -> dict[str, Any]:
        return store.read_geojson("peru_departamentos.geojson")

    @router.get("/api/geojson/provincias", tags=["geo"])
    def api_geojson_provincias() -> dict[str, Any]:
        return store.read_geojson("peru_provincias.geojson")

    return router
