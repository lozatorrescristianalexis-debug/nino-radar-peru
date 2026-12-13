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


def load_provinces_daily(
    processed_dir: Path | str | None = None,
    *,
    region_code: str | None = None,
    region: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    with_features: bool = False,
    with_metadata: bool = False,
) -> pd.DataFrame:
    """Carga la serie diaria completa (1982..2026) de las 195 provincias o de una región."""
    base = _resolve_dir(processed_dir)
    shards_dir = base / "provinces_daily"

    target_code = region_code
    if target_code is None and region is not None:
        rmeta = load_regions_metadata(base)
        matched = rmeta.loc[rmeta["region"].str.lower() == region.lower(), "region_code"]
        if matched.empty:
            raise ValueError(f"Región desconocida: {region}")
        target_code = str(matched.iloc[0])

    if target_code is not None:
        files = [shards_dir / f"{target_code}.csv"]
    else:
        files = sorted(shards_dir.glob("PE-*.csv"))

    frames = [
        pd.read_csv(fp, parse_dates=["date"], dtype={"ubigeo_prov": str}) for fp in files
    ]
    df = pd.concat(frames, ignore_index=True)

    if with_features:
        df = df.sort_values(["ubigeo_prov", "date"]).reset_index(drop=True)
        df["temp_range"] = (df["tmax"] - df["tmin"]).round(2)
        df["precip_7d"] = (
            df.groupby("ubigeo_prov")["precip"]
            .transform(lambda s: s.rolling(7, min_periods=1).sum())
            .round(2)
        )

    if start_date is not None:
        df = df.loc[df["date"] >= pd.Timestamp(start_date)]
    if end_date is not None:
        df = df.loc[df["date"] <= pd.Timestamp(end_date)]

    if with_metadata:
        pmeta = load_provinces_metadata(base)[
            ["ubigeo_prov", "province_code", "province", "region_code", "region", "macroregion"]
        ]
        df = df.merge(pmeta, on="ubigeo_prov", how="left")

    return df.reset_index(drop=True)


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

