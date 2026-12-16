"""Lectura de índices NOAA y cálculo de fases ENSO mensuales."""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

ONI_SEASON_TO_MONTH = {
    "DJF": 1,
    "JFM": 2,
    "FMA": 3,
    "MAM": 4,
    "AMJ": 5,
    "MJJ": 6,
    "JJA": 7,
    "JAS": 8,
    "ASO": 9,
    "SON": 10,
    "OND": 11,
    "NDJ": 12,
}

def parse_noaa_sstoi(text: str) -> pd.DataFrame:
    """Parsea el archivo NOAA CPC sstoi.indices (Niño 1+2, 3, 4 y 3.4)."""
    rows: list[dict[str, Any]] = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 10 or not parts[0].isdigit():
            continue
        rows.append(
            {
                "year": int(parts[0]),
                "month": int(parts[1]),
                "nino12_sst": float(parts[2]),
                "nino12_anom": float(parts[3]),
                "nino3_sst": float(parts[4]),
                "nino3_anom": float(parts[5]),
                "nino4_sst": float(parts[6]),
                "nino4_anom": float(parts[7]),
                "nino34_sst": float(parts[8]),
                "nino34_anom": float(parts[9]),
            }
        )
    df = pd.DataFrame(rows).sort_values(["year", "month"]).drop_duplicates(["year", "month"])
    return df.reset_index(drop=True)


def parse_noaa_oni(text: str) -> pd.DataFrame:
    """Parsea el índice oficial ONI (NOAA CPC oni.ascii.txt) mapeado al mes central."""
    rows: list[dict[str, Any]] = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 4 or parts[0] not in ONI_SEASON_TO_MONTH:
            continue
        rows.append(
            {
                "year": int(parts[1]),
                "month": ONI_SEASON_TO_MONTH[parts[0]],
                "oni_sst": float(parts[2]),
                "oni": float(parts[3]),
            }
        )
    df = pd.DataFrame(rows).sort_values(["year", "month"]).drop_duplicates(["year", "month"])
    return df.reset_index(drop=True)


def parse_noaa_soi(text: str) -> pd.DataFrame:
    """Parsea la sección STANDARDIZED DATA del SOI de NOAA CPC (campos fijos de 6 caracteres)."""
    lines = text.splitlines()
    start_idx = None
    for idx, line in enumerate(lines):
        if "STANDARDIZED" in line.upper() and "DATA" in line.upper():
            start_idx = idx
            break
    if start_idx is None:
        raise ValueError("No se encontró la sección STANDARDIZED DATA en NOAA SOI")

    rows: list[dict[str, Any]] = []
    for line in lines[start_idx + 1 :]:
        if len(line) < 10 or not line[:4].strip().isdigit():
            continue
        year = int(line[:4].strip())
        for month_idx in range(12):
            chunk = line[4 + 6 * month_idx : 4 + 6 * (month_idx + 1)].strip()
            if not chunk:
                continue
            val = float(chunk)
            if val <= -99.0:
                continue
            rows.append({"year": year, "month": month_idx + 1, "soi": val})
    df = pd.DataFrame(rows).sort_values(["year", "month"]).drop_duplicates(["year", "month"])
    return df.reset_index(drop=True)


def parse_noaa_meiv2(text: str) -> pd.DataFrame:
    """Parsea el índice multivariado MEI.v2 de NOAA PSL (bimestres DJ..ND mapeados a mes 1..12)."""
    rows: list[dict[str, Any]] = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) != 13 or not parts[0].isdigit():
            continue
        year = int(parts[0])
        if year < 1950 or year > 2100:
            continue
        for month_idx, raw_val in enumerate(parts[1:], start=1):
            val = float(raw_val)
            if val <= -99.0:
                continue
            rows.append({"year": year, "month": month_idx, "mei_v2": val})
    df = pd.DataFrame(rows).sort_values(["year", "month"]).drop_duplicates(["year", "month"])
    return df.reset_index(drop=True)


def _flag_consecutive_runs(condition: pd.Series, min_len: int) -> pd.Series:
    """Devuelve booleano True solo en rachas consecutivas de longitud >= min_len."""
    cond = condition.fillna(False).astype(bool)
    groups = (cond != cond.shift()).cumsum()
    run_lengths = cond.groupby(groups).transform("sum")
    return cond & (run_lengths >= min_len)


def build_enso_monthly(
    sstoi_text: str,
    oni_text: str | None,
    soi_text: str | None,
    meiv2_text: str | None,
    cfg: dict[str, Any],
) -> pd.DataFrame:
    """Combina y clasifica todos los índices ENSO mensuales desde 1982."""
    df = parse_noaa_sstoi(sstoi_text)

    if oni_text:
        df = df.merge(parse_noaa_oni(oni_text), on=["year", "month"], how="left")
    else:
        df["oni_sst"] = np.nan
        df["oni"] = np.nan

    if soi_text:
        df = df.merge(parse_noaa_soi(soi_text), on=["year", "month"], how="left")
    else:
        df["soi"] = np.nan

    if meiv2_text:
        df = df.merge(parse_noaa_meiv2(meiv2_text), on=["year", "month"], how="left")
    else:
        df["mei_v2"] = np.nan

    df = df.sort_values(["year", "month"]).reset_index(drop=True)
    df["date"] = pd.to_datetime(
        df["year"].astype(str) + "-" + df["month"].astype(str).str.zfill(2) + "-01"
    ).dt.strftime("%Y-%m-%d")

    df["nino34_anom_3m"] = df["nino34_anom"].rolling(3, center=True, min_periods=2).mean().round(2)
    df["icen_approx"] = df["nino12_anom"].rolling(3, center=True, min_periods=2).mean().round(2)

    noaa_cfg = cfg["noaa"]
    el_nino_thr = float(noaa_cfg.get("el_nino_oni_threshold", 0.5))
    la_nina_thr = float(noaa_cfg.get("la_nina_oni_threshold", -0.5))
    min_run = int(noaa_cfg.get("min_consecutive_seasons", 5))
    coastal_warm_thr = float(noaa_cfg.get("coastal_el_nino_threshold", 0.4))
    coastal_cold_thr = float(noaa_cfg.get("coastal_la_nina_threshold", -1.0))

    oni_for_phase = df["oni"].combine_first(df["nino34_anom_3m"])
    is_el_nino = _flag_consecutive_runs(oni_for_phase >= el_nino_thr, min_run)
    is_la_nina = _flag_consecutive_runs(oni_for_phase <= la_nina_thr, min_run)

    df["enso_phase"] = np.select(
        [is_el_nino, is_la_nina],
        ["el_nino", "la_nina"],
        default="neutral",
    )
    df["is_el_nino_month"] = is_el_nino.astype(bool)

    is_coastal_warm = _flag_consecutive_runs(df["icen_approx"] >= coastal_warm_thr, 3)
    is_coastal_cold = _flag_consecutive_runs(df["icen_approx"] <= coastal_cold_thr, 3)
    df["coastal_phase"] = np.select(
        [is_coastal_warm, is_coastal_cold],
        ["el_nino_costero", "la_nina_costera"],
        default="neutral",
    )
    df["is_coastal_el_nino"] = is_coastal_warm.astype(bool)

    ordered_cols = [
        "date",
        "year",
        "month",
        "nino34_sst",
        "nino34_anom",
        "nino34_anom_3m",
        "oni",
        "nino12_sst",
        "nino12_anom",
        "icen_approx",
        "nino3_sst",
        "nino3_anom",
        "nino4_sst",
        "nino4_anom",
        "soi",
        "mei_v2",
        "enso_phase",
        "is_el_nino_month",
        "coastal_phase",
        "is_coastal_el_nino",
    ]
    return df[ordered_cols]
