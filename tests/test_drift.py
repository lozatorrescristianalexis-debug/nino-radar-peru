from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

from nino_radar.anomaly.drift import calcular_drift
from nino_radar.anomaly.features import ajustar_climatologia, construir_features


def _synthetic_frame() -> pd.DataFrame:
    rng = np.random.default_rng(42)
    dates = pd.date_range("2024-07-01", "2026-12-10", freq="D")
    rows = []
    for region_code in ("PE-A", "PE-B"):
        for date in dates:
            rows.append(
                {
                    "date": date,
                    "region_code": region_code,
                    "region": region_code,
                    "dayofyear": date.day_of_year,
                    "tmax": 20.0 + rng.normal(0.0, 1.0),
                    "tmin": 10.0 + rng.normal(0.0, 1.0),
                    "precip": max(0.0, rng.normal(2.0, 1.0)),
                    "soil_moisture": 0.4 + rng.normal(0.0, 0.02),
                }
            )
    return pd.DataFrame(rows)


def _synthetic_bundle(include_soil: bool = True) -> tuple[pd.DataFrame, dict]:
    frame = _synthetic_frame()
    climatology = ajustar_climatologia(
        frame,
        "2024-07-01",
        "2025-06-30",
    )
    features = construir_features(frame, climatology)
    all_variables = [
        "z_tmax",
        "z_tmin",
        "z_precip_7d",
        "z_precip_30d",
        "z_soil",
    ]
    variables = all_variables if include_soil else all_variables[:-1]

    train_matrix = features[variables].to_numpy(dtype=float)
    scaler = StandardScaler().fit(train_matrix)
    model = IsolationForest(
        n_estimators=100,
        contamination=0.02,
        random_state=42,
        n_jobs=-1,
    ).fit(scaler.transform(train_matrix))
    train_scores = -model.score_samples(scaler.transform(train_matrix))
    normal_window = features.loc[
        features["date"] >= pd.Timestamp("2026-11-11")
    ]
    bundle = {
        "climatology": climatology,
        "scaler": scaler,
        "model": model,
        "threshold": float(np.percentile(train_scores, 98)),
        "params": {"contamination": 0.02},
        "training_statistics": {
            variable: {
                "reference": normal_window[variable].to_numpy(dtype=float).tolist()
            }
            for variable in variables
        },
        "variables": variables,
    }
    return frame, bundle


def test_normal_window_does_not_trigger_drift_alert() -> None:
    frame, bundle = _synthetic_bundle(include_soil=True)

    normal = calcular_drift(frame, bundle, window_days=30)

    assert normal["alert"] is False


def test_shift_increases_only_the_selected_variable_psi_and_alert() -> None:
    frame, bundle = _synthetic_bundle(include_soil=True)
    variable = "z_precip_30d"

    normal = calcular_drift(frame, bundle, window_days=30)
    shifted = calcular_drift(
        frame,
        bundle,
        window_days=30,
        shifts={variable: 3.0},
    )

    assert shifted["alert"] is True
    assert shifted["psi"][variable] > normal["psi"][variable]
    for other in bundle["variables"]:
        if other != variable:
            assert shifted["psi"][other] == normal["psi"][other]


def test_sin_suelo_removes_detector_and_psi_but_keeps_recent_soil() -> None:
    frame, bundle = _synthetic_bundle(include_soil=False)

    drift = calcular_drift(frame, bundle, window_days=30)
    features = construir_features(frame, bundle["climatology"])
    recent = {
        "date": "2026-12-10",
        "region": "Piura",
        "anomaly_score": 0.0,
        "is_anomaly": False,
        "z": {
            "precip_7d": float(features["z_precip_7d"].iloc[-1]),
            "tmax": float(features["z_tmax"].iloc[-1]),
            "soil": float(features["z_soil"].iloc[-1]),
        },
    }

    assert bundle["scaler"].n_features_in_ == 4
    assert bundle["variables"] == [
        "z_tmax",
        "z_tmin",
        "z_precip_7d",
        "z_precip_30d",
    ]
    assert "z_soil" not in drift["psi"]
    assert "soil" in recent["z"]
