from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import load

from nino_radar.data.loader import load_regions_daily

from .features import ANOMALY_VARIABLES, aplicar_climatologia


def _psi(reference: np.ndarray, recent: np.ndarray) -> float:
    quantiles = np.linspace(0, 1, 11)
    edges = np.unique(np.quantile(reference, quantiles))
    if len(edges) < 2:
        return 0.0
    edges = edges.astype(float)
    edges[0], edges[-1] = -np.inf, np.inf
    ref_counts = np.histogram(reference, bins=edges)[0].astype(float)
    recent_counts = np.histogram(recent, bins=edges)[0].astype(float)
    ref_share = (ref_counts + 1e-6) / (ref_counts.sum() + 1e-6 * len(ref_counts))
    recent_share = (recent_counts + 1e-6) / (
        recent_counts.sum() + 1e-6 * len(recent_counts)
    )
    return float(np.sum((recent_share - ref_share) * np.log(recent_share / ref_share)))


def generar_timeline(
    frame: pd.DataFrame,
    bundle: dict,
    *,
    window_days: int = 30,
    start_month: str = "2022-01",
    end_date: str | None = None,
) -> list[dict]:
    """Calcula ventanas mensuales con PSI frente al mismo mes del periodo de entrenamiento."""
    cache = bundle.get("_features_cache")
    if cache is None:
        cache = aplicar_climatologia(frame, bundle["climatology"])
        bundle["_features_cache"] = cache
    last_available = pd.Timestamp(frame["date"].max()).normalize()
    last_date = pd.Timestamp(end_date).normalize() if end_date else last_available
    if last_date > last_available:
        last_date = last_available
    month_ends = list(pd.date_range(start_month, last_date, freq="ME"))
    if not month_ends or month_ends[-1] != last_date:
        month_ends.append(last_date)
    return [
        calcular_drift(
            frame,
            bundle,
            window_days=window_days,
            window_end=end,
        )
        for end in month_ends
    ]


def calcular_drift(
    frame: pd.DataFrame,
    bundle: dict,
    window_days: int = 30,
    shifts: dict[str, float] | None = None,
    window_end: str | pd.Timestamp | None = None,
) -> dict:
    """Evalúa PSI contra el mismo mes del entrenamiento y alerta por tasa AND PSI."""
    shifts = shifts or {}
    climatology = bundle["climatology"]
    features = bundle.get("_features_cache")
    if features is None:
        features = aplicar_climatologia(frame, climatology)
    last_date = (
        pd.Timestamp(window_end).normalize()
        if window_end is not None
        else features["date"].max()
    )
    if last_date > features["date"].max():
        last_date = features["date"].max()
    start = last_date - pd.Timedelta(days=window_days - 1)
    recent = features.loc[features["date"].between(start, last_date)].copy()

    model_frame = recent.copy()
    for variable in ("z_tmax", "z_tmin", "z_precip_7d", "z_precip_30d", "z_soil"):
        if variable in shifts:
            model_frame[variable] = model_frame[variable] + shifts[variable]

    variables = list(bundle.get("variables", ANOMALY_VARIABLES))
    matrix = model_frame[variables].to_numpy(dtype=float)
    scaled = bundle["scaler"].transform(matrix)
    scores = -bundle["model"].score_samples(scaled)
    threshold = float(bundle["threshold"])
    flags = scores >= threshold
    anomaly_rate = float(flags.mean())

    nominal = float(bundle["params"]["contamination"])
    psi_values = {}
    psi_variables = list(bundle.get("variables", ANOMALY_VARIABLES))
    if "psi_variables" in bundle:
        psi_variables = list(bundle["psi_variables"])
    cutoffs = bundle.get("cutoffs", {})
    fit_start = cutoffs.get("fit_start", climatology.get("fit_start"))
    fit_end = cutoffs.get("fit_end", climatology.get("fit_end"))
    if fit_start is None or fit_end is None:
        raise ValueError("El bundle debe declarar fit_start y fit_end para calcular PSI.")
    training_dates = pd.to_datetime(features["date"])
    training_mask = training_dates.between(
        pd.Timestamp(fit_start), pd.Timestamp(fit_end)
    )
    training_mask &= training_dates.dt.month == last_date.month
    training_features = features.loc[training_mask]
    for variable in psi_variables:
        reference = training_features[variable].to_numpy(dtype=float)
        if reference.size == 0:
            raise ValueError(
                f"No hay referencia de entrenamiento para {variable} "
                f"en el mes {last_date.month:02d}."
            )
        current = model_frame[variable].to_numpy(dtype=float)
        psi_values[variable] = _psi(reference, current)

    rate_condition = anomaly_rate > 3 * nominal
    psi_alert_variables = [
        variable for variable, value in psi_values.items() if value > 0.25
    ]
    psi_condition = len(psi_alert_variables) >= 2
    alert = rate_condition and psi_condition

    region_rates = (
        recent.assign(_anomaly=flags)
        .groupby("region")["_anomaly"]
        .mean()
    )
    regions_over_three_nominal = int(
        (region_rates > 3 * nominal).sum()
    )
    regional_median = float(region_rates.median())

    max_variable = max(psi_values, key=psi_values.get) if psi_values else None
    reasons = []
    if rate_condition:
        reasons.append(
            f"tasa > 3x nominal: {anomaly_rate:.6f} vs {nominal:.6f}"
        )
    else:
        reasons.append(
            f"tasa no supera 3x nominal: {anomaly_rate:.6f} vs {nominal:.6f}"
        )
    if psi_alert_variables:
        reasons.append(
            f"{len(psi_alert_variables)} variables con PSI > 0,25"
        )
    else:
        reasons.append("ninguna variable con PSI > 0,25")
    if max_variable:
        reasons.append(
            f"{max_variable} aporta el mayor PSI ({psi_values[max_variable]:.6f})"
        )
    reasons.append(
        f"{regions_over_three_nominal} regiones superan 3 veces la tasa nominal "
        "(métrica descriptiva; no activa la alerta)"
    )
    if alert:
        reasons.append("alerta: se cumplen simultáneamente ambas condiciones")
    else:
        reasons.append("sin alerta: la regla exige ambas condiciones simultáneamente")

    return {
        "window_days": window_days,
        "window_end": last_date.strftime("%Y-%m-%d"),
        "anomaly_rate": anomaly_rate,
        "threshold": nominal,
        "max_psi": max(psi_values.values(), default=0.0),
        "psi_reference": "same_calendar_month_training_period",
        "alert_rule": (
            "anomaly_rate > 3 * contamination AND at least 2 variables with PSI > 0.25"
        ),
        "alert": alert,
        "reasons": reasons,
        "psi": psi_values,
        "regions_over_three_nominal": regions_over_three_nominal,
        "regional_median_anomaly_rate": regional_median,
        "region_anomaly_rates": {
            str(region): float(rate)
            for region, rate in region_rates.items()
        },
    }


def main() -> None:
    project_root = Path(__file__).resolve().parents[3]
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path)
    parser.add_argument("--output", type=Path, default=project_root / "reports" / "drift.json")
    parser.add_argument("--window-days", type=int, default=30)
    parser.add_argument("--window-end")
    parser.add_argument("--sin-suelo", action="store_true")
    parser.add_argument("--timeline", action="store_true")
    parser.add_argument("--shift", action="append", default=[], help="Ejemplo: z_precip_30d=+3.0")
    args = parser.parse_args()

    shifts = {}
    for item in args.shift:
        name, raw_value = item.split("=", 1)
        shifts[name] = float(raw_value)

    processed = project_root / "data" / "processed"
    frame = load_regions_daily(processed) if args.input is None else pd.read_csv(args.input)
    if "date" in frame.columns:
        frame["date"] = pd.to_datetime(frame["date"])
    model_path = project_root / "models" / "anomaly" / "anomaly.joblib"
    bundle = load(model_path)
    if args.sin_suelo:
        bundle["variables"] = [
            variable
            for variable in bundle.get("variables", ANOMALY_VARIABLES)
            if variable != "z_soil"
        ]
    if args.timeline:
        timeline = []
        end_limit = args.window_end or frame["date"].max()
        end_dates = list(
            pd.date_range("2022-01-31", end_limit, freq="ME")
        )
        last_end = pd.Timestamp(frame["date"].max()).normalize()
        if end_dates[-1].strftime("%Y-%m-%d") != last_end.strftime("%Y-%m-%d"):
            end_dates.append(last_end)
        for end in end_dates:
            timeline.append(calcular_drift(
                frame,
                bundle,
                args.window_days,
                shifts,
                window_end=end,
            ))
        report = {
            "with_soil": not args.sin_suelo,
            "window_days": args.window_days,
            "timeline": timeline,
        }
    else:
        report = calcular_drift(
            frame,
            bundle,
            args.window_days,
            shifts,
            window_end=args.window_end,
        )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
