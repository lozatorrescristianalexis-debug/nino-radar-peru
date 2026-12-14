"""Construcción de perfiles climáticos regionales para clustering y análisis (Parte A)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from nino_radar.data.loader import load_regions_monthly


def build_regional_profiles(
    df: pd.DataFrame | None = None,
    *,
    fit_end: str | pd.Timestamp = "2024-06-30",
    processed_dir: Path | str | None = None,
) -> pd.DataFrame:
    """Construye perfiles climáticos agregados por región utilizando estrictamente

    fechas <= fit_end para evitar la fuga de datos del holdout.
    Calcula estadísticas multianuales (medias de tmean, precip_sum, soil_moisture, etc.)
    para cada una de las 25 regiones del Perú.
    """
    if df is None:
        df = load_regions_monthly(processed_dir=processed_dir)

    fit_cutoff = pd.Timestamp(fit_end)
    train_df = df.loc[df["date"] <= fit_cutoff]

    if train_df.empty:
        raise ValueError(f"No hay datos de perfiles disponibles para fecha <= {fit_cutoff}")

    numeric_cols = [
        "tmean", "tmax", "tmin", "temp_range",
        "precip_sum", "soil_moisture", "rainy_days"
    ]
    available_cols = [c for c in numeric_cols if c in train_df.columns]

    profiles = (
        train_df.groupby(["region_code", "region"])[available_cols]
        .mean()
        .reset_index()
    )

    return profiles
