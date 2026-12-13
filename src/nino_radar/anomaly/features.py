from __future__ import annotations

import numpy as np
import pandas as pd

ANOMALY_VARIABLES = ["z_tmax", "z_tmin", "z_precip_7d", "z_precip_30d", "z_soil"]


def _ajustar_climatologia(
    frame: pd.DataFrame,
    fit_start: str = "2000-01-01",
    fit_end: str = "2024-06-30",
) -> dict:
    """Estima climatologías provisionales hasta que A entregue su módulo."""
    data = frame.copy()
    data["date"] = pd.to_datetime(data["date"])
    data = data.loc[
        (data["date"] >= pd.Timestamp(fit_start)) & (data["date"] <= pd.Timestamp(fit_end))
    ].sort_values(["region_code", "date"])

    data["precip_7d"] = data.groupby("region_code", sort=False)["precip"].transform(
        lambda values: values.rolling(7, min_periods=1).sum()
    )
    data["precip_30d"] = data.groupby("region_code", sort=False)["precip"].transform(
        lambda values: values.rolling(30, min_periods=1).sum()
    )
    data["soil"] = data["soil_moisture"]

    raw_variables = ["tmax", "tmin", "precip_7d", "precip_30d", "soil"]
    region_codes = sorted(data["region_code"].unique())
    means: dict[tuple[str, int], dict[str, float]] = {}
    stds: dict[tuple[str, int], dict[str, float]] = {}

    accumulations: dict[tuple[str, int], dict[str, list[float]]] = {}
    for region_code in region_codes:
        for doy in range(1, 367):
            surrounding = []
            for offset in range(-15, 16):
                shifted = ((doy - 1 + offset) % 366) + 1
                surrounding.append(shifted)
            rows = data[
                (data["region_code"] == region_code)
                & data["dayofyear"].isin(surrounding)
            ]
            if rows.empty:
                continue
            accumulations[(region_code, doy)] = {
                variable: rows[variable].to_numpy(dtype=float).tolist()
                for variable in raw_variables
            }

    global_std = {
        variable: float(data[variable].std(ddof=0))
        for variable in raw_variables
    }
    floor = {variable: max(0.05 * global_std[variable], 1e-6) for variable in raw_variables}

    for key, values in accumulations.items():
        means[key] = {}
        stds[key] = {}
        for variable, observations in values.items():
            array = np.asarray(observations, dtype=float)
            means[key][variable] = float(np.mean(array))
            stds[key][variable] = max(float(np.std(array, ddof=0)), floor[variable])

    return {
        "means": means,
        "stds": stds,
        "global_std": global_std,
        "floor": floor,
        "fit_start": fit_start,
        "fit_end": fit_end,
        "raw_variables": raw_variables,
    }


def _aplicar_climatologia(frame: pd.DataFrame, climatology: dict) -> pd.DataFrame:
    data = frame.copy()
    data["date"] = pd.to_datetime(data["date"])
    data = data.sort_values(["region_code", "date"]).reset_index(drop=True)
    data["precip_7d"] = data.groupby("region_code", sort=False)["precip"].transform(
        lambda values: values.rolling(7, min_periods=1).sum()
    )
    data["precip_30d"] = data.groupby("region_code", sort=False)["precip"].transform(
        lambda values: values.rolling(30, min_periods=1).sum()
    )
    data["soil"] = data["soil_moisture"]

    mapping = {
        "tmax": "z_tmax",
        "tmin": "z_tmin",
        "precip_7d": "z_precip_7d",
        "precip_30d": "z_precip_30d",
        "soil": "z_soil",
    }
    for raw_variable, z_name in mapping.items():
        z_values = np.full(len(data), np.nan, dtype=float)
        for index, row in data.reset_index(drop=True).iterrows():
            doy = int(row["date"].day_of_year)
            key = (row["region_code"], doy)
            mean = climatology["means"].get(key, {}).get(raw_variable)
            std = climatology["stds"].get(key, {}).get(raw_variable)
            if mean is None or std is None:
                z_values[index] = 0.0
            else:
                z_values[index] = (float(row[raw_variable]) - mean) / std
        data[z_name] = z_values
    return data


def ajustar_climatologia(
    frame: pd.DataFrame,
    fit_start: str = "2000-01-01",
    fit_end: str = "2024-06-30",
) -> dict:
    return _ajustar_climatologia(frame, fit_start, fit_end)


def aplicar_climatologia(frame: pd.DataFrame, climatology: dict) -> pd.DataFrame:
    return _aplicar_climatologia(frame, climatology)


def construir_features(
    frame: pd.DataFrame,
    climatology: dict,
    variables: list[str] | tuple[str, ...] | None = None,
) -> pd.DataFrame:
    data = _aplicar_climatologia(frame, climatology)
    columns = ["date", "region_code", "region", *ANOMALY_VARIABLES]
    result = data[columns].copy()
    result[ANOMALY_VARIABLES] = result[ANOMALY_VARIABLES].replace(
        [np.inf, -np.inf], np.nan
    )
    if result[ANOMALY_VARIABLES].isna().any().any():
        raise ValueError("Las variables de anomalía contienen valores no finitos.")
    return result
