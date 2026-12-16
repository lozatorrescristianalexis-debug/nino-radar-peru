"""Agregaciones diarias y mensuales por provincia y región."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

OPEN_METEO_RENAME = {
    "time": "date",
    "temperature_2m_mean": "tmean",
    "temperature_2m_max": "tmax",
    "temperature_2m_min": "tmin",
    "precipitation_sum": "precip",
    "soil_moisture_0_to_7cm_mean": "soil_moisture",
}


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
