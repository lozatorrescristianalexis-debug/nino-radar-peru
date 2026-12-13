from __future__ import annotations

import numpy as np
import pandas as pd


def detectar_saltos(
    frame: pd.DataFrame,
    *,
    fit_start: str = "2000-01-01",
    fit_end: str = "2024-06-30",
    window_months: int = 6,
    threshold_std: float = 5.0,
    min_persistent_windows: int = 6,
    variables: tuple[str, ...] = (
        "tmax",
        "tmin",
        "precip",
        "soil_moisture",
    ),
) -> list[dict]:
    """Detecta cambios persistentes frente a la desviación mensual de entrenamiento."""
    data = frame.copy()
    data["date"] = pd.to_datetime(data["date"])
    data["month"] = data["date"].dt.to_period("M").astype(str)

    base = data.loc[
        (data["date"] >= pd.Timestamp(fit_start))
        & (data["date"] <= pd.Timestamp(fit_end))
    ]
    base_monthly = base.groupby(["region_code", "month"], as_index=False)[list(variables)].mean()
    base_std = base_monthly.groupby("region_code")[list(variables)].std(ddof=0)

    monthly = data.groupby(
        ["region_code", "region", "month"],
        as_index=False,
    )[list(variables)].mean()
    monthly["month_start"] = pd.to_datetime(monthly["month"])

    jumps = []
    for (region_code, region), region_months in monthly.groupby(
        ["region_code", "region"],
        sort=True,
    ):
        region_months = region_months.sort_values("month_start").set_index("month_start")
        for variable in variables:
            std = float(base_std.loc[region_code, variable])
            if not np.isfinite(std) or std <= 0:
                continue
            series = region_months[variable]
            starts = pd.date_range(
                pd.Timestamp(fit_end) + pd.offsets.MonthBegin(1),
                series.index.max(),
                freq="MS",
            )
            for start in starts:
                before_start = start - pd.DateOffset(months=window_months)
                before_end = start - pd.offsets.Day(1)
                after_end = start + pd.DateOffset(months=window_months - 1)
                before = series.loc[before_start:before_end]
                after = series.loc[start:after_end]
                if len(before) < window_months or len(after) < window_months:
                    continue
                deviation = (after.mean() - before.mean()) / std
                if abs(deviation) <= threshold_std:
                    continue
                sign = 1 if deviation > 0 else -1
                persistent = 0
                for month_offset in range(0, 25 - window_months):
                    chunk_start = start + pd.DateOffset(months=month_offset)
                    chunk_end = chunk_start + pd.DateOffset(months=window_months - 1)
                    chunk = series.loc[chunk_start:chunk_end]
                    if len(chunk) < window_months:
                        continue
                    chunk_deviation = (chunk.mean() - before.mean()) / std
                    if sign * chunk_deviation >= threshold_std:
                        persistent += 1
                if persistent >= min_persistent_windows:
                    jumps.append(
                        {
                            "region_code": str(region_code),
                            "region": str(region),
                            "variable": variable,
                            "jump_month": start.strftime("%Y-%m"),
                            "deviation": round(float(deviation), 3),
                            "before_mean": round(float(before.mean()), 6),
                            "after_mean": round(float(after.mean()), 6),
                        }
                    )
                    break
    return sorted(
        jumps,
        key=lambda item: (
            item["region"],
            item["variable"],
            item["jump_month"],
        ),
    )
