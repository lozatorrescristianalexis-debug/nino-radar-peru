from typing import Any

import pandas as pd
from fastapi import APIRouter, HTTPException, Query

from .store import RadarStore, _clean_records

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


def build_router(store: RadarStore) -> APIRouter:
    router = APIRouter()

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

    return router
