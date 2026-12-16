"""Limpieza de la referencia mensual NASA POWER."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

def clean_nasa_power_monthly(
    raw_nasa_dir: Path,
    regions: list[dict[str, Any]],
) -> pd.DataFrame:
    """Limpia los datos diarios NASA POWER (MERRA-2) y agrega a mensual para validación cruzada."""
    frames: list[pd.DataFrame] = []
    for reg in regions:
        code = reg["region_code"]
        matches = sorted(raw_nasa_dir.glob(f"{code}_*.json"))
        if not matches:
            logger.warning("Sin archivo NASA POWER para %s; omitiendo", code)
            continue
        payload = json.loads(matches[-1].read_text(encoding="utf-8"))
        params = payload["properties"]["parameter"]
        df = pd.DataFrame(
            {
                "date_str": list(params["T2M"].keys()),
                "tmean_nasa": list(params["T2M"].values()),
                "tmax_nasa": list(params["T2M_MAX"].values()),
                "tmin_nasa": list(params["T2M_MIN"].values()),
            }
        )
        for col in ("tmean_nasa", "tmax_nasa", "tmin_nasa"):
            df[col] = pd.to_numeric(df[col], errors="coerce")
            df.loc[df[col] <= -900.0, col] = np.nan

        df["date"] = pd.to_datetime(df["date_str"], format="%Y%m%d")
        df["year"] = df["date"].dt.year.astype("int16")
        df["month"] = df["date"].dt.month.astype("int8")

        m = (
            df.dropna(subset=["tmean_nasa"])
            .groupby(["year", "month"], as_index=False)
            .agg(
                tmean_nasa=("tmean_nasa", "mean"),
                tmax_nasa=("tmax_nasa", "mean"),
                tmin_nasa=("tmin_nasa", "mean"),
                days_count=("date", "count"),
            )
            .query("days_count >= 25")
            .copy()
        )
        m["date"] = m["year"].astype(str) + "-" + m["month"].astype(str).str.zfill(2) + "-01"
        m["region_code"] = code
        m["region"] = reg["region"]
        for col in ("tmean_nasa", "tmax_nasa", "tmin_nasa"):
            m[col] = m[col].round(2)
        frames.append(m)

    if not frames:
        return pd.DataFrame()
    return (
        pd.concat(frames, ignore_index=True)[
            [
                "date",
                "year",
                "month",
                "region_code",
                "region",
                "tmean_nasa",
                "tmax_nasa",
                "tmin_nasa",
                "days_count",
            ]
        ]
        .sort_values(["region_code", "date"])
        .reset_index(drop=True)
    )
