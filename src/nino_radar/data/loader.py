"""Funciones de carga rápida de los datasets procesados para los módulos A, B y C."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

DEFAULT_PROCESSED_DIR = Path(__file__).resolve().parents[3] / "data" / "processed"


def _resolve_dir(processed_dir: Path | str | None) -> Path:
    return Path(processed_dir) if processed_dir is not None else DEFAULT_PROCESSED_DIR


def load_regions_metadata(processed_dir: Path | str | None = None) -> pd.DataFrame:
    return pd.read_csv(
        _resolve_dir(processed_dir) / "regions_metadata.csv",
        dtype={"ubigeo_dep": str},
    )


def load_provinces_metadata(processed_dir: Path | str | None = None) -> pd.DataFrame:
    return pd.read_csv(
        _resolve_dir(processed_dir) / "provinces_metadata.csv",
        dtype={"ubigeo_prov": str},
    )


def load_enso_indices(processed_dir: Path | str | None = None) -> pd.DataFrame:
    return pd.read_csv(
        _resolve_dir(processed_dir) / "enso_indices_monthly.csv",
        parse_dates=["date"],
    )


def load_regions_daily(
    processed_dir: Path | str | None = None,
    *,
    start_date: str | None = None,
    end_date: str | None = None,
) -> pd.DataFrame:
    df = pd.read_csv(
        _resolve_dir(processed_dir) / "climate_regions_daily.csv.gz",
        parse_dates=["date"],
    )
    if start_date is not None:
        df = df.loc[df["date"] >= pd.Timestamp(start_date)]
    if end_date is not None:
        df = df.loc[df["date"] <= pd.Timestamp(end_date)]
    return df.reset_index(drop=True)


def load_regions_monthly(processed_dir: Path | str | None = None) -> pd.DataFrame:
    return pd.read_csv(
        _resolve_dir(processed_dir) / "climate_regions_monthly.csv",
        parse_dates=["date"],
    )


def load_provinces_monthly(processed_dir: Path | str | None = None) -> pd.DataFrame:
    return pd.read_csv(
        _resolve_dir(processed_dir) / "climate_provinces_monthly.csv.gz",
        parse_dates=["date"],
        dtype={"ubigeo_prov": str},
    )


def load_provinces_daily_recent(processed_dir: Path | str | None = None) -> pd.DataFrame:
    return pd.read_csv(
        _resolve_dir(processed_dir) / "climate_provinces_daily_recent.csv.gz",
        parse_dates=["date"],
    )


def load_nasa_power_monthly(processed_dir: Path | str | None = None) -> pd.DataFrame:
    return pd.read_csv(
        _resolve_dir(processed_dir) / "climate_regions_nasa_monthly.csv",
        parse_dates=["date"],
    )

