from typing import Any

from fastapi import APIRouter

from .store import RadarStore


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

    return router
