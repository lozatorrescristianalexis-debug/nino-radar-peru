from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn

from nino_radar.data.loader import load_enso_indices, load_regions_daily

from .detectors import (
    ajustar_detector,
    contraste_knn,
    contrastes_iqr,
    contrastes_z,
    jaccard,
    predecir_isolation,
)
from .drift import calcular_drift
from .features import ANOMALY_VARIABLES, ajustar_climatologia, construir_features
from .quality import detectar_saltos


def _month_controls(frame: pd.DataFrame, flags: np.ndarray, enso: pd.DataFrame) -> dict:
    marked = frame[["date", "region_code"]].copy()
    marked["is_anomaly"] = flags
    marked["month"] = pd.to_datetime(marked["date"]).dt.to_period("M").astype(str)
    monthly = marked.groupby("month", as_index=False).agg(
        anomaly_count=("is_anomaly", "sum"),
        row_count=("is_anomaly", "size"),
    )
    enso = enso.copy()
    enso["month"] = pd.to_datetime(enso["date"]).dt.to_period("M").astype(str)
    merged = monthly.merge(
        enso[["month", "is_el_nino_month", "is_coastal_el_nino"]],
        on="month",
        how="left",
    )
    return {"monthly": merged}


def _lift_by_mask(merged: pd.DataFrame, mask_column: str) -> dict:
    valid = merged.dropna(subset=[mask_column])
    true = valid.loc[valid[mask_column].astype(bool)]
    false = valid.loc[~valid[mask_column].astype(bool)]
    true_rows = int(true["row_count"].sum())
    false_rows = int(false["row_count"].sum())
    true_anomalies = int(true["anomaly_count"].sum())
    false_anomalies = int(false["anomaly_count"].sum())
    rate_true = true_anomalies / true_rows if true_rows else 0.0
    rate_false = false_anomalies / false_rows if false_rows else 0.0
    return {
        "anomaly_rate_true": float(rate_true),
        "anomaly_rate_false": float(rate_false),
        "lift": float(rate_true / rate_false) if rate_false > 0 else None,
        "true_rows": true_rows,
        "false_rows": false_rows,
        "true_months": int(len(true)),
        "false_months": int(len(false)),
    }


def _top_n_flags(scores: np.ndarray, count: int) -> np.ndarray:
    count = min(max(int(count), 0), len(scores))
    if count == 0:
        return np.zeros(len(scores), dtype=bool)
    order = np.argsort(scores)[::-1]
    flags = np.zeros(len(scores), dtype=bool)
    flags[order[:count]] = True
    return flags


def _equal_rate_jaccard(
    isolation_flags: np.ndarray,
    isolation_scores: np.ndarray,
    holdout: pd.DataFrame,
    training: pd.DataFrame,
    z_flags: np.ndarray,
    iqr_flags: np.ndarray,
    knn_distances: np.ndarray,
    variables: list[str] | tuple[str, ...] | None = None,
) -> dict:
    count = int(isolation_flags.sum())
    selected = list(variables or ANOMALY_VARIABLES)
    z_scores = holdout[selected].abs().max(axis=1).to_numpy(dtype=float)
    iqr_scores = np.zeros(len(holdout), dtype=float)
    for variable in selected:
        q1 = training[variable].quantile(0.25)
        q3 = training[variable].quantile(0.75)
        iqr = q3 - q1
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        value = holdout[variable].to_numpy(dtype=float)
        score = np.maximum(lower - value, value - upper)
        score = np.maximum(score, 0.0)
        iqr_scores = np.maximum(iqr_scores, score)
    top_z = _top_n_flags(z_scores, count)
    top_iqr = _top_n_flags(iqr_scores, count)
    top_knn = _top_n_flags(knn_distances, count)
    return {
        "count": count,
        "isolation_zscore": float(jaccard(isolation_flags, top_z)),
        "isolation_iqr": float(jaccard(isolation_flags, top_iqr)),
        "isolation_knn": float(jaccard(isolation_flags, top_knn)),
    }


def fit_and_save(
    frame: pd.DataFrame,
    cutoffs: dict,
    out_dir: Path,
    *,
    skip_knn: bool = False,
    variables: list[str] | tuple[str, ...] | None = None,
) -> dict:
    project_root = out_dir
    processed_dir = project_root / "data" / "processed"
    selected_variables = list(variables or ANOMALY_VARIABLES)

    fit_start = str(cutoffs["fit_start"])
    fit_end = str(cutoffs["fit_end"])
    holdout_start = str(cutoffs["holdout_start"])
    part1_end = "2017-12-31"
    part2_start = "2018-01-01"

    data = frame.copy()
    data["date"] = pd.to_datetime(data["date"])
    data = data.loc[
        (data["date"] >= pd.Timestamp(fit_start))
        & (data["date"] <= pd.Timestamp(holdout_start) + pd.offsets.Day(3650))
    ].copy()

    climatology = ajustar_climatologia(data, fit_start, fit_end)
    features = construir_features(data, climatology)
    training = features.loc[
        (features["date"] >= pd.Timestamp(fit_start))
        & (features["date"] <= pd.Timestamp(fit_end))
    ].copy()
    part1 = features.loc[
        (features["date"] >= pd.Timestamp(fit_start))
        & (features["date"] <= pd.Timestamp(part1_end))
    ].copy()
    part2 = features.loc[
        (features["date"] >= pd.Timestamp(part2_start))
        & (features["date"] <= pd.Timestamp(fit_end))
    ].copy()
    holdout = features.loc[features["date"] >= pd.Timestamp(holdout_start)].copy()

    model, scaler, train_scores, thresholds, selection_info = ajustar_detector(
        training, part1, part2, selected_variables
    )
    threshold = thresholds[0.02]
    holdout_scores, holdout_flags = predecir_isolation(
        model, scaler, holdout, threshold, selected_variables
    )

    sensitivity = []
    for contamination in (0.01, 0.02, 0.05, 0.10):
        part2_scores, part2_flags = predecir_isolation(
            model, scaler, part2, thresholds[contamination], selected_variables
        )
        holdout_scores_for_sensitivity, holdout_flags_for_sensitivity = predecir_isolation(
            model,
            scaler,
            holdout,
            thresholds[contamination],
            selected_variables,
        )
        sensitivity.append(
            {
                "contamination": contamination,
                "threshold": float(thresholds[contamination]),
                "part2_anomaly_rate": float(part2_flags.mean()),
                "holdout_anomaly_rate": float(holdout_flags_for_sensitivity.mean()),
            }
        )

    z_flags = contrastes_z(holdout, training, selected_variables)
    iqr_flags = contrastes_iqr(holdout, training, selected_variables)
    knn_elapsed = 0.0
    knn_flags = np.zeros(len(holdout), dtype=bool)
    knn_distances = np.zeros(len(holdout), dtype=float)
    knn_table = []
    if not skip_knn:
        for k in (5, 10, 20):
            knn_result = contraste_knn(
                holdout,
                training,
                k=k,
                sample_size=30_000,
                variables=selected_variables,
            )
            knn_flags_k, knn_threshold, elapsed, distances = knn_result
            knn_elapsed += elapsed
            knn_table.append(
                {"k": k, "threshold": knn_threshold, "elapsed_seconds": elapsed}
            )
            if k == 20:
                knn_flags = knn_flags_k
                knn_distances = distances

    holdout_jaccard_z = jaccard(holdout_flags, z_flags)
    holdout_jaccard_iqr = jaccard(holdout_flags, iqr_flags)
    holdout_jaccard_knn = jaccard(holdout_flags, knn_flags)
    equal_jaccard = _equal_rate_jaccard(
        holdout_flags,
        holdout_scores,
        holdout,
        training,
        z_flags,
        iqr_flags,
        knn_distances,
        selected_variables,
    )

    enso = load_enso_indices(processed_dir)
    marked = holdout[["date"]].copy()
    marked["is_anomaly"] = holdout_flags
    monthly_control = _month_controls(
        holdout.assign(is_anomaly=holdout_flags),
        holdout_flags,
        enso,
    )

    merged = monthly_control["monthly"]
    global_lift = _lift_by_mask(merged, "is_el_nino_month")
    coastal_lift = _lift_by_mask(merged, "is_coastal_el_nino")

    control_rows = merged.copy()
    control_rows["month_start"] = pd.to_datetime(control_rows["month"])
    control_mask = (
        control_rows["month_start"].dt.month.between(5, 11)
        & control_rows["month_start"].dt.year.isin([2024, 2025, 2026])
    )
    control = control_rows.loc[control_mask]
    control_2026 = control.loc[control["month_start"].dt.year == 2026]
    control_other = control.loc[control["month_start"].dt.year.isin([2024, 2025])]
    control_2026_rows = int(control_2026["row_count"].sum())
    control_other_rows = int(control_other["row_count"].sum())
    control_2026_anomalies = int(control_2026["anomaly_count"].sum())
    control_other_anomalies = int(control_other["anomaly_count"].sum())
    control_2026_rate = (
        control_2026_anomalies / control_2026_rows if control_2026_rows else 0.0
    )
    control_other_rate = (
        control_other_anomalies / control_other_rows if control_other_rows else 0.0
    )

    holdout_with_flags = holdout.copy()
    holdout_with_flags["is_anomaly"] = holdout_flags
    holdout_with_flags["anomaly_score"] = holdout_scores
    by_region = (
        holdout_with_flags.groupby("region", as_index=False)
        .agg(
            anomaly_count=("is_anomaly", "sum"),
            n_rows=("is_anomaly", "size"),
        )
    )
    by_region["anomaly_rate"] = by_region["anomaly_count"] / by_region["n_rows"]
    by_region_summary = [
        {
            "region": str(row.region),
            "anomaly_rate": float(row.anomaly_rate),
            "n_rows": int(row.n_rows),
        }
        for row in by_region.itertuples()
    ]

    last_date = holdout["date"].max()
    recent = []
    for region_code in sorted(holdout["region_code"].unique()):
        region_frame = holdout.loc[
            (holdout["region_code"] == region_code)
            & (holdout["date"] >= last_date - pd.Timedelta(days=6))
            & (holdout["date"] <= last_date)
        ].copy()
        for _, row in region_frame.iterrows():
            position = holdout.index.get_loc(row.name)
            recent.append(
                {
                    "date": row["date"].strftime("%Y-%m-%d"),
                    "region": str(row["region"]),
                    "anomaly_score": float(holdout_scores[position]),
                    "is_anomaly": bool(holdout_flags[position]),
                    "z": {
                        "precip_7d": float(row["z_precip_7d"]),
                        "tmax": float(row["z_tmax"]),
                        "soil": float(row["z_soil"]),
                    },
                }
            )

    training_statistics = {}
    for variable in selected_variables:
        training_statistics[variable] = {
            "reference": training[variable].to_numpy(dtype=float).tolist()
        }
    if "z_soil" in ANOMALY_VARIABLES:
        training_statistics["z_soil"] = {
            "reference": training["z_soil"].to_numpy(dtype=float).tolist()
        }

    model_dir = project_root / "models" / "anomaly"
    reports_dir = project_root / "reports"
    model_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    bundle = {
        "scaler": scaler,
        "model": model,
        "threshold": threshold,
        "params": selection_info["params"],
        "variables": selected_variables,
        "climatology": climatology,
        "cutoffs": {
            "fit_start": fit_start,
            "fit_end": fit_end,
            "holdout_start": holdout_start,
        },
        "training_statistics": training_statistics,
        "sklearn_version": sklearn.__version__,
        "schema_version": 1,
    }
    joblib.dump(bundle, model_dir / "anomaly.joblib")

    drift_report = calcular_drift(data, bundle, window_days=30)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    holdout_rate = float(holdout_flags.mean())
    report = {
        "schema_version": 1,
        "stub": False,
        "generated_at": generated_at,
        "method": "isolation_forest",
        "params": selection_info["params"],
        "fit_start": fit_start,
        "fit_end": fit_end,
        "holdout_start": holdout_start,
        "baselines": {
            "zscore_rate": float(z_flags.mean()),
            "iqr_rate": float(iqr_flags.mean()),
            "knn_rate": float(knn_flags.mean()),
            "agreement_jaccard": float(
                (holdout_jaccard_z + holdout_jaccard_iqr + holdout_jaccard_knn) / 3
            ),
        },
        "summary": {
            "holdout_anomaly_rate": holdout_rate,
            "by_region": by_region_summary,
        },
        "enso_lift": {
            "anomaly_rate_el_nino_months": global_lift["anomaly_rate_true"],
            "anomaly_rate_other_months": global_lift["anomaly_rate_false"],
            "lift": global_lift["lift"] if global_lift["lift"] is not None else 0.0,
            "note": "descriptivo, no causal",
        },
        "drift": {
            "window_days": drift_report["window_days"],
            "window_end": drift_report["window_end"],
            "anomaly_rate": drift_report["anomaly_rate"],
            "threshold": drift_report["threshold"],
            "max_psi": drift_report["max_psi"],
            "alert": drift_report["alert"],
            "reasons": drift_report["reasons"],
            "regions_over_three_nominal": drift_report["regions_over_three_nominal"],
            "regional_median_anomaly_rate": drift_report["regional_median_anomaly_rate"],
            "psi": drift_report["psi"],
        },
        "recent": recent,
    }
    (reports_dir / "anomalies.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    extra = {
        "schema_version": 1,
        "detector_variables": selected_variables,
        "calidad_datos": {
            "params": {
                "window_months": 6,
                "threshold_std": 5.0,
                "duration_minimum": 6,
            },
            "saltos": detectar_saltos(
                data,
                fit_start=fit_start,
                fit_end=fit_end,
            ),
            "note": (
                "Los saltos se calculan con ventanas mensuales y solo "
                "describen cambios persistentes."
            ),
        },
        "coastal_el_nino_lift": coastal_lift,
        "seasonality_control": {
            "months": "May-November",
            "years": [2024, 2025, 2026],
            "may_nov_2026": {
                "anomaly_rate": control_2026_rate,
                "rows": control_2026_rows,
                "months": int(len(control_2026)),
                "anomalies": control_2026_anomalies,
            },
            "may_nov_2024_2025": {
                "anomaly_rate": control_other_rate,
                "rows": control_other_rows,
                "months": int(len(control_other)),
                "anomalies": control_other_anomalies,
            },
        },
        "sensitivity": sensitivity,
        "hyperparameter_selection": selection_info["selection"],
        "knn": {
            "selection": knn_table,
            "elapsed_seconds": knn_elapsed,
            "sample_size": 30_000,
            "holdout_jaccard": {
                "isolation_zscore": holdout_jaccard_z,
                "isolation_iqr": holdout_jaccard_iqr,
                "isolation_knn": holdout_jaccard_knn,
            },
            "equal_rate_jaccard": equal_jaccard,
        },
        "counts": {
            "training_rows": int(len(training)),
            "part1_rows": int(len(part1)),
            "part2_rows": int(len(part2)),
            "holdout_rows": int(len(holdout)),
        },
    }
    (reports_dir / "anomalies_extra.json").write_text(
        json.dumps(extra, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    project_root = Path(__file__).resolve().parents[3]
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path)
    parser.add_argument("--out-dir", type=Path, default=project_root)
    parser.add_argument("--skip-knn", action="store_true")
    parser.add_argument("--sin-suelo", action="store_true")
    args = parser.parse_args()

    processed = args.out_dir / "data" / "processed"
    frame = load_regions_daily(processed) if args.input is None else pd.read_csv(args.input)
    manifest = json.loads((processed / "data_manifest.json").read_text(encoding="utf-8"))
    cutoffs = manifest["temporal_splits"]
    variables = None
    if args.sin_suelo:
        variables = [
            "z_tmax",
            "z_tmin",
            "z_precip_7d",
            "z_precip_30d",
        ]
    report = fit_and_save(
        frame,
        cutoffs,
        args.out_dir,
        skip_knn=args.skip_knn,
        variables=variables,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
