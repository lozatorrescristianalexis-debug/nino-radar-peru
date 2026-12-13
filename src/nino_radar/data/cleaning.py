"""Limpieza, validación y agregación de datos climáticos (Open-Meteo, NASA POWER) y ENSO (NOAA)."""

from __future__ import annotations

import json
import logging
from pathlib import Path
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

OPEN_METEO_RENAME = {
    "time": "date",
    "temperature_2m_mean": "tmean",
    "temperature_2m_max": "tmax",
    "temperature_2m_min": "tmin",
    "precipitation_sum": "precip",
    "soil_moisture_0_to_7cm_mean": "soil_moisture",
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


def _load_soil_moisture_table(
    raw_regions_dir: Path,
    regions: list[dict[str, Any]],
    expected_dates: pd.DatetimeIndex,
    soil_model: str = "era5_seamless",
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Carga y valida la serie diaria soil_moisture_0_to_7cm_mean de las 25 regiones."""
    frames: list[pd.DataFrame] = []
    imputed: dict[str, int] = {}
    for reg in regions:
        code = reg["region_code"]
        matches = sorted(raw_regions_dir.glob(f"{code}_{soil_model}_*.json"))
        if not matches:
            matches = sorted(raw_regions_dir.glob(f"{code}_*.json"))
        if not matches:
            raise FileNotFoundError(f"Falta archivo soil_moisture para {code} en {raw_regions_dir}")
        payload = json.loads(matches[-1].read_text(encoding="utf-8"))
        daily = payload["daily"]
        df = pd.DataFrame(
            {
                "date": pd.to_datetime(daily["time"]),
                "soil_moisture": pd.to_numeric(
                    daily["soil_moisture_0_to_7cm_mean"], errors="coerce"
                ),
            }
        )
        df = df.drop_duplicates("date").set_index("date").reindex(expected_dates)
        n_missing = int(df["soil_moisture"].isna().sum())
        if n_missing > 0:
            imputed[f"{code}.soil_moisture"] = n_missing
            df["soil_moisture"] = (
                df["soil_moisture"]
                .interpolate(method="linear", limit=3)
                .ffill(limit=3)
                .bfill(limit=3)
            )
        df["soil_moisture"] = df["soil_moisture"].clip(lower=0.0, upper=1.0).round(4)
        df = df.reset_index(names="date")
        df["region_code"] = code
        frames.append(df)
    return pd.concat(frames, ignore_index=True), imputed


def process_provinces_and_regions_daily(
    raw_provinces_dir: Path,
    tail_cache_path: Path | None,
    raw_regions_dir: Path,
    provinces_meta: list[dict[str, Any]],
    regions: list[dict[str, Any]],
    cfg: dict[str, Any],
    *,
    raw_provinces_soil_dir: Path | None = None,
    provinces_daily_out_dir: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, int]]:
    """Construye los datasets diarios y mensuales de 195 provincias y 25 regiones.

    Las 25 series diarias regionales se agregan espacialmente desde todas las provincias de cada
    departamento (tmean, tmax, tmin, precip departamental, precip_max_prov y, cuando está
    disponible, soil_moisture provincial) y se enriquecen con temp_range y precip_7d.
    """
    start_date = cfg["temporal"]["start_date"]
    end_date = cfg["temporal"]["end_date"]
    holdout_start = pd.Timestamp(cfg["temporal"]["holdout_start"])
    expected_dates = pd.date_range(start_date, end_date, freq="D")

    tail_map: dict[str, dict[str, Any]] = {}
    if tail_cache_path is not None and tail_cache_path.exists():
        tail_map = json.loads(tail_cache_path.read_text(encoding="utf-8"))

    region_name_map = {r["region_code"]: r["region"] for r in regions}
    soil_model = cfg.get("open_meteo", {}).get("soil_model", "era5_seamless")
    use_prov_soil = (
        raw_provinces_soil_dir is not None
        and raw_provinces_soil_dir.exists()
        and len(list(raw_provinces_soil_dir.glob(f"PROV-*_{soil_model}_*.json")))
        >= len(provinces_meta)
    )

    # Acumuladores por región para evitar mantener 3.2 millones de filas en memoria a la vez
    reg_sums: dict[str, dict[str, np.ndarray]] = {}
    reg_counts: dict[str, int] = {}
    n_days = len(expected_dates)

    monthly_frames: list[pd.DataFrame] = []
    recent_frames: list[pd.DataFrame] = []
    daily_by_region: dict[str, list[pd.DataFrame]] = {}
    imputed_counts: dict[str, int] = {}

    for meta in provinces_meta:
        pcode = meta["province_code"]
        rcode = meta["region_code"]
        matches = sorted(raw_provinces_dir.glob(f"{pcode}_*.json"))
        if not matches:
            raise FileNotFoundError(f"Falta archivo provincial {pcode} en {raw_provinces_dir}")

        payload = json.loads(matches[-1].read_text(encoding="utf-8"))
        df = pd.DataFrame(payload["daily"]).rename(columns=OPEN_METEO_RENAME)

        if pcode in tail_map:
            tail_df = pd.DataFrame(tail_map[pcode]).rename(columns=OPEN_METEO_RENAME)
            df = pd.concat([df, tail_df], ignore_index=True)

        df["date"] = pd.to_datetime(df["date"])
        df = df.drop_duplicates("date", keep="last").set_index("date").reindex(expected_dates)

        for col in ("tmean", "tmax", "tmin", "precip"):
            df[col] = pd.to_numeric(df[col], errors="coerce")
            n_missing = int(df[col].isna().sum())
            if n_missing > 0:
                imputed_counts[f"{pcode}.{col}"] = n_missing
                df[col] = (
                    df[col].interpolate(method="linear", limit=3).ffill(limit=3).bfill(limit=3)
                )

        df["precip"] = df["precip"].clip(lower=0.0)
        swapped = df["tmax"] < df["tmin"]
        if swapped.any():
            df.loc[swapped, ["tmax", "tmin"]] = df.loc[swapped, ["tmin", "tmax"]].to_numpy()

        if use_prov_soil and raw_provinces_soil_dir is not None:
            soil_matches = sorted(raw_provinces_soil_dir.glob(f"{pcode}_{soil_model}_*.json"))
            soil_payload = json.loads(soil_matches[-1].read_text(encoding="utf-8"))["daily"]
            soil_s = pd.Series(
                pd.to_numeric(soil_payload["soil_moisture_0_to_7cm_mean"], errors="coerce"),
                index=pd.to_datetime(soil_payload["time"]),
            )
            soil_s = soil_s[~soil_s.index.duplicated(keep="last")].reindex(expected_dates)
            n_sm_missing = int(soil_s.isna().sum())
            if n_sm_missing > 0:
                imputed_counts[f"{pcode}.soil_moisture"] = n_sm_missing
                soil_s = soil_s.interpolate(method="linear", limit=3).ffill(limit=3).bfill(limit=3)
            df["soil_moisture"] = soil_s.clip(lower=0.0, upper=1.0).round(4)

        # Acumular para agregación departamental (25 regiones)
        if rcode not in reg_sums:
            reg_sums[rcode] = {
                "tmean": np.zeros(n_days, dtype=np.float64),
                "tmax": np.zeros(n_days, dtype=np.float64),
                "tmin": np.zeros(n_days, dtype=np.float64),
                "precip": np.zeros(n_days, dtype=np.float64),
                "precip_max_prov": np.zeros(n_days, dtype=np.float64),
                "soil_moisture": np.zeros(n_days, dtype=np.float64),
            }
            reg_counts[rcode] = 0

        reg_sums[rcode]["tmean"] += df["tmean"].to_numpy(dtype=np.float64)
        reg_sums[rcode]["tmax"] += df["tmax"].to_numpy(dtype=np.float64)
        reg_sums[rcode]["tmin"] += df["tmin"].to_numpy(dtype=np.float64)
        precip_arr = df["precip"].to_numpy(dtype=np.float64)
        reg_sums[rcode]["precip"] += precip_arr
        reg_sums[rcode]["precip_max_prov"] = np.maximum(
            reg_sums[rcode]["precip_max_prov"], precip_arr
        )
        if use_prov_soil:
            reg_sums[rcode]["soil_moisture"] += df["soil_moisture"].to_numpy(dtype=np.float64)
        reg_counts[rcode] += 1

        # Features diarios provinciales
        df["temp_range"] = (df["tmax"] - df["tmin"]).round(2)
        df["precip_7d"] = df["precip"].rolling(7, min_periods=1).sum().round(2)
        df["rainy_day"] = (df["precip"] >= 1.0).astype("int8")

        df_reset = df.reset_index(names="date")
        df_reset["year"] = df_reset["date"].dt.year.astype("int16")
        df_reset["month"] = df_reset["date"].dt.month.astype("int8")

        # 0. Acumular serie diaria compacta por departamento (para particiones en data/processed/)
        if provinces_daily_out_dir is not None:
            compact_data: dict[str, Any] = {
                "date": df_reset["date"].dt.strftime("%Y-%m-%d"),
                "ubigeo_prov": meta["ubigeo_prov"],
                "tmean": df_reset["tmean"].round(2),
                "tmax": df_reset["tmax"].round(2),
                "tmin": df_reset["tmin"].round(2),
                "precip": df_reset["precip"].round(2),
            }
            if use_prov_soil:
                compact_data["soil_moisture"] = df_reset["soil_moisture"].round(4)
            daily_by_region.setdefault(rcode, []).append(pd.DataFrame(compact_data))

        # 1. Mensual provincial (meses completos >= 28 días)
        monthly_agg: dict[str, tuple[str, str]] = {
            "tmean": ("tmean", "mean"),
            "tmax": ("tmax", "mean"),
            "tmin": ("tmin", "mean"),
            "precip_sum": ("precip", "sum"),
            "precip_max_day": ("precip", "max"),
            "rainy_days": ("rainy_day", "sum"),
            "days_count": ("date", "count"),
        }
        if use_prov_soil:
            monthly_agg["soil_moisture"] = ("soil_moisture", "mean")
        m = df_reset.groupby(["year", "month"], as_index=False).agg(**monthly_agg)
        m = m.query("days_count >= 28").copy()
        m["date"] = m["year"].astype(str) + "-" + m["month"].astype(str).str.zfill(2) + "-01"
        m["province_code"] = pcode
        m["ubigeo_prov"] = meta["ubigeo_prov"]
        m["province"] = meta["province"]
        m["region_code"] = rcode
        m["region"] = meta["region"]
        for col in ("tmean", "tmax", "tmin", "precip_sum", "precip_max_day"):
            m[col] = m[col].round(2)
        if use_prov_soil:
            m["soil_moisture"] = m["soil_moisture"].round(4)
        monthly_frames.append(m)

        # 2. Diario reciente provincial (holdout >= 2024-07-01)
        rec = df_reset.loc[df_reset["date"] >= holdout_start].copy()
        rec["date"] = rec["date"].dt.strftime("%Y-%m-%d")
        rec["province_code"] = pcode
        rec["province"] = meta["province"]
        rec["region_code"] = rcode
        rec["region"] = meta["region"]
        for col in ("tmean", "tmax", "tmin", "precip"):
            rec[col] = rec[col].round(2)
        rec_cols = [
            "date",
            "province_code",
            "province",
            "region_code",
            "region",
            "tmean",
            "tmax",
            "tmin",
            "temp_range",
            "precip",
            "precip_7d",
        ]
        if use_prov_soil:
            rec["soil_moisture"] = rec["soil_moisture"].round(4)
            rec_cols.append("soil_moisture")
        recent_frames.append(rec[rec_cols])

    # Construir tabla diaria de las 25 regiones + unir soil_moisture_0_to_7cm_mean
    region_frames: list[pd.DataFrame] = []
    for reg in regions:
        rcode = reg["region_code"]
        cnt = reg_counts[rcode]
        sums = reg_sums[rcode]
        rdf_data: dict[str, Any] = {
            "date": expected_dates,
            "region_code": rcode,
            "region": region_name_map[rcode],
            "tmean": (sums["tmean"] / cnt).round(2),
            "tmax": (sums["tmax"] / cnt).round(2),
            "tmin": (sums["tmin"] / cnt).round(2),
            "precip": (sums["precip"] / cnt).round(2),
            "precip_max_prov": sums["precip_max_prov"].round(2),
            "n_provinces": cnt,
        }
        if use_prov_soil:
            rdf_data["soil_moisture"] = (sums["soil_moisture"] / cnt).round(4)
        rdf = pd.DataFrame(rdf_data)
        rdf["temp_range"] = (rdf["tmax"] - rdf["tmin"]).round(2)
        rdf["precip_7d"] = rdf["precip"].rolling(7, min_periods=1).sum().round(2)
        rdf["year"] = rdf["date"].dt.year.astype("int16")
        rdf["month"] = rdf["date"].dt.month.astype("int8")
        rdf["dayofyear"] = rdf["date"].dt.dayofyear.astype("int16")
        region_frames.append(rdf)

    regions_daily = pd.concat(region_frames, ignore_index=True)
    if not use_prov_soil:
        soil_df, soil_imputed = _load_soil_moisture_table(
            raw_regions_dir, regions, expected_dates, soil_model=soil_model
        )
        imputed_counts.update(soil_imputed)
        regions_daily = regions_daily.merge(soil_df, on=["region_code", "date"], how="left")

    regions_daily["date"] = regions_daily["date"].dt.strftime("%Y-%m-%d")
    regions_daily = regions_daily[
        [
            "date",
            "year",
            "month",
            "dayofyear",
            "region_code",
            "region",
            "tmean",
            "tmax",
            "tmin",
            "temp_range",
            "precip",
            "precip_7d",
            "precip_max_prov",
            "soil_moisture",
            "n_provinces",
        ]
    ].sort_values(["region_code", "date"]).reset_index(drop=True)

    pm_cols = [
        "date",
        "year",
        "month",
        "province_code",
        "ubigeo_prov",
        "province",
        "region_code",
        "region",
        "tmean",
        "tmax",
        "tmin",
        "precip_sum",
        "precip_max_day",
        "rainy_days",
        "days_count",
    ]
    if use_prov_soil:
        pm_cols.insert(-1, "soil_moisture")
    provinces_monthly = (
        pd.concat(monthly_frames, ignore_index=True)[pm_cols]
        .sort_values(["province_code", "date"])
        .reset_index(drop=True)
    )

    provinces_recent = (
        pd.concat(recent_frames, ignore_index=True)
        .sort_values(["province_code", "date"])
        .reset_index(drop=True)
    )

    if provinces_daily_out_dir is not None:
        provinces_daily_out_dir.mkdir(parents=True, exist_ok=True)
        for rcode, rframes in sorted(daily_by_region.items()):
            shard = (
                pd.concat(rframes, ignore_index=True)
                .sort_values(["ubigeo_prov", "date"])
                .reset_index(drop=True)
            )
            shard.to_csv(
                provinces_daily_out_dir / f"{rcode}.csv",
                index=False,
            )
        logger.info(
            "Escritas %d particiones diarias provinciales en %s",
            len(daily_by_region),
            provinces_daily_out_dir,
        )

    return regions_daily, provinces_monthly, provinces_recent, imputed_counts


def build_regions_monthly(
    regions_daily: pd.DataFrame,
    enso_monthly: pd.DataFrame,
) -> pd.DataFrame:
    """Agrega las 25 regiones a frecuencia mensual (meses completos) y une índices ENSO."""
    df = regions_daily.copy()
    df["rainy_day"] = (df["precip"] >= 1.0).astype("int8")

    monthly = (
        df.groupby(["region_code", "region", "year", "month"], as_index=False)
        .agg(
            tmean=("tmean", "mean"),
            tmax=("tmax", "mean"),
            tmin=("tmin", "mean"),
            temp_range=("temp_range", "mean"),
            precip_sum=("precip", "sum"),
            precip_max_day=("precip", "max"),
            precip_max_prov=("precip_max_prov", "max"),
            rainy_days=("rainy_day", "sum"),
            soil_moisture=("soil_moisture", "mean"),
            days_count=("date", "count"),
        )
        .query("days_count >= 28")
        .copy()
    )

    monthly["date"] = (
        monthly["year"].astype(str) + "-" + monthly["month"].astype(str).str.zfill(2) + "-01"
    )
    for col in (
        "tmean",
        "tmax",
        "tmin",
        "temp_range",
        "precip_sum",
        "precip_max_day",
        "precip_max_prov",
    ):
        monthly[col] = monthly[col].round(2)
    monthly["soil_moisture"] = monthly["soil_moisture"].round(4)

    enso_cols = [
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
    monthly = monthly.merge(enso_monthly[enso_cols], on=["year", "month"], how="left")
    ordered_cols = [
        "date",
        "year",
        "month",
        "region_code",
        "region",
        "tmean",
        "tmax",
        "tmin",
        "temp_range",
        "precip_sum",
        "precip_max_day",
        "precip_max_prov",
        "rainy_days",
        "soil_moisture",
        "days_count",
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
    return monthly[ordered_cols].sort_values(["region_code", "date"]).reset_index(drop=True)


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
