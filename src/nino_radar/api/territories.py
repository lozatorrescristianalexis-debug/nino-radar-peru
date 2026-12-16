from typing import Any

import pandas as pd
from fastapi import APIRouter, HTTPException, Query

from .store import RadarStore, _clean_records


def build_router(store: RadarStore) -> APIRouter:
    router = APIRouter()

    @router.get("/api/models/active", tags=["models"])
    def active_models():
        return store.active_models()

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
        store.attach_models(records, "region")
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

        records = _clean_records(pmeta.merge(stats, on="province_code", how="left"))
        store.attach_models(records, "province")
        return {
            "window_days": window_days,
            "window_end": max_date.strftime("%Y-%m-%d"),
            "count": int(len(records)),
            "provinces": records,
        }

    @router.get("/api/geojson/departamentos", tags=["geo"])
    def api_geojson_departamentos() -> dict[str, Any]:
        return store.read_geojson("peru_departamentos.geojson")

    @router.get("/api/geojson/provincias", tags=["geo"])
    def api_geojson_provincias() -> dict[str, Any]:
        return store.read_geojson("peru_provincias.geojson")

    return router
