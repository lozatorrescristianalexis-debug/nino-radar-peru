from typing import Any

from fastapi import APIRouter, Query

from .store import RadarStore


def build_router(store: RadarStore) -> APIRouter:
    router = APIRouter()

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
                row for row in payload["recent"] if str(row.get("region", "")).lower() == target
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

    return router
