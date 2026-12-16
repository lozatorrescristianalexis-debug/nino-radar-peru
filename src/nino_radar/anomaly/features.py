from __future__ import annotations

import numpy as np
import pandas as pd

ANOMALY_VARIABLES = ["z_tmax", "z_tmin", "z_precip_7d", "z_precip_30d", "z_soil"]


def _ajustar_climatologia(
    frame: pd.DataFrame,
    fit_start: str = "2000-01-01",
    fit_end: str = "2024-06-30",
) -> dict:
    """Estima la normal regional con una ventana circular de 31 días."""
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
    means, stds = {}, {}
    global_std = data[raw_variables].std(ddof=0).to_dict()
    floor = {key: max(0.05 * value, 1e-6) for key, value in global_std.items()}
    for region_code, region in data.groupby("region_code"):
        days = region["dayofyear"].to_numpy()
        values = region[raw_variables].to_numpy()
        for day in range(1, 367):
            window = values[(days - day + 15) % 366 <= 30]
            if len(window):
                key = (region_code, day)
                means[key] = dict(zip(raw_variables, window.mean(axis=0)))
                scale = np.maximum(window.std(axis=0), list(floor.values()))
                stds[key] = dict(zip(raw_variables, scale))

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
    keys = pd.MultiIndex.from_arrays([data["region_code"], data["date"].dt.day_of_year])
    means = pd.DataFrame.from_dict(climatology["means"], orient="index").reindex(keys)
    stds = pd.DataFrame.from_dict(climatology["stds"], orient="index").reindex(keys)
    for variable, name in mapping.items():
        mean = means[variable].to_numpy()
        std = stds[variable].to_numpy()
        data[name] = np.where(np.isnan(mean), 0.0, (data[variable].to_numpy() - mean) / std)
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
