"""Módulo de climatología para regímenes climáticos (Parte A)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from nino_radar.data.loader import load_regions_daily


def fit_climatology(
    df: pd.DataFrame | None = None,
    *,
    fit_end: str | pd.Timestamp = "2024-06-30",
    processed_dir: Path | str | None = None,
) -> pd.DataFrame:
    """Calcula la climatología histórica utilizando únicamente fechas <= fit_end

    para evitar la fuga de datos del periodo de holdout.
    Agrupa por región y día del año (dayofyear).
    """
    if df is None:
        df = load_regions_daily(processed_dir=processed_dir)

    fit_cutoff = pd.Timestamp(fit_end)
    train_df = df.loc[df["date"] <= fit_cutoff]

    if train_df.empty:
        raise ValueError(
            f"No hay datos disponibles para el entrenamiento con fecha <= {fit_cutoff}"
        )

    climate_cols = ["tmean", "tmax", "tmin", "temp_range", "precip", "precip_7d", "soil_moisture"]
    available_cols = [c for c in climate_cols if c in train_df.columns]

    clim_mean = (
        train_df.groupby(["region_code", "region", "dayofyear"])[available_cols]
        .mean()
        .reset_index()
    )

    rename_dict = {col: f"{col}_clim_mean" for col in available_cols}
    clim_mean = clim_mean.rename(columns=rename_dict)

    return clim_mean


def apply_climatology(
    df: pd.DataFrame,
    climatology_df: pd.DataFrame,
) -> pd.DataFrame:
    """Aplica la climatología calculada previamente a un conjunto de datos (nuevo o holdout)

    sin introducir fuga de datos, realizando un merge por region_code y dayofyear,
    y calculando anomalías (valor - climatología).
    """
    merged = pd.merge(
        df,
        climatology_df,
        on=["region_code", "region", "dayofyear"],
        how="left",
    )

    climate_cols = ["tmean", "tmax", "tmin", "temp_range", "precip", "precip_7d", "soil_moisture"]
    for col in climate_cols:
        mean_col = f"{col}_clim_mean"
        if col in merged.columns and mean_col in merged.columns:
            merged[f"{col}_anom"] = merged[col] - merged[mean_col]

    return merged
