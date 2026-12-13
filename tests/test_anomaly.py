from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from nino_radar.anomaly.features import ANOMALY_VARIABLES, ajustar_climatologia, construir_features


def _synthetic_frame(days: int = 730) -> pd.DataFrame:
    dates = pd.date_range("2000-01-01", periods=days, freq="D")
    rows = []
    for region_code in ("PE-A", "PE-B"):
        for index, date in enumerate(dates):
            rows.append(
                {
                    "date": date,
                    "region_code": region_code,
                    "region": region_code,
                    "dayofyear": date.day_of_year,
                    "tmax": 20.0 + (index % 365) * 0.01,
                    "tmin": 10.0 + (index % 365) * 0.005,
                    "precip": float(index % 7 == 0),
                    "soil_moisture": 0.4 + (index % 365) * 0.0001,
                }
            )
    return pd.DataFrame(rows)


def test_climatology_is_finite_and_posterior_changes_do_not_leak() -> None:
    frame = _synthetic_frame()
    climatology = ajustar_climatologia(frame, "2000-01-01", "2001-12-31")
    features = construir_features(frame, climatology)
    assert features[ANOMALY_VARIABLES].notna().all().all()
    assert np.isfinite(features[ANOMALY_VARIABLES].to_numpy()).all()

    altered = frame.copy()
    altered.loc[altered["date"] > "2001-12-31", "tmax"] = 90.0
    changed = ajustar_climatologia(altered, "2000-01-01", "2001-12-31")
    assert changed["floor"] == climatology["floor"]


def test_contract_shape_when_report_exists() -> None:
    root = Path(__file__).resolve().parents[1]
    report_path = root / "reports" / "anomalies.json"
    if not report_path.exists():
        pytest.skip("Reporte aún no creado")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if report["stub"] is True:
        pytest.skip("Reporte real aún no creado")
    required = {
        "schema_version",
        "stub",
        "generated_at",
        "method",
        "params",
        "fit_start",
        "fit_end",
        "holdout_start",
        "baselines",
        "summary",
        "enso_lift",
        "drift",
        "recent",
    }
    assert required == set(report)
    assert report["stub"] is False
    assert isinstance(report["schema_version"], int)
    assert isinstance(report["recent"], list)


@pytest.mark.skipif(
    not (
        Path(__file__).resolve().parents[1]
        / "data"
        / "processed"
        / "climate_regions_daily.csv.gz"
    ).exists(),
    reason="Datos reales no disponibles",
)
def test_real_data_integration() -> None:
    from nino_radar.data.loader import load_regions_daily

    root = Path(__file__).resolve().parents[1]
    frame = load_regions_daily(root / "data" / "processed", start_date="2000-01-01")
    climatology = ajustar_climatologia(frame, "2000-01-01", "2024-06-30")
    features = construir_features(frame, climatology)
    assert len(features) == len(frame)


def test_sin_suelo_quita_detector_y_psi_pero_conserva_zsoil() -> None:
    frame = _synthetic_frame()
    climatology = ajustar_climatologia(frame, "2000-01-01", "2001-12-31")
    features = construir_features(
        frame,
        climatology,
        variables=[
            "z_tmax",
            "z_tmin",
            "z_precip_7d",
            "z_precip_30d",
        ],
    )
    assert "z_soil" in features.columns
    from sklearn.ensemble import IsolationForest
    from sklearn.preprocessing import StandardScaler

    from nino_radar.anomaly.drift import calcular_drift

    variables = ["z_tmax", "z_tmin", "z_precip_7d", "z_precip_30d"]
    matrix = features[variables].to_numpy(dtype=float)
    scaler = StandardScaler().fit(matrix)
    model = IsolationForest(
        n_estimators=100,
        contamination=0.02,
        random_state=42,
    ).fit(scaler.transform(matrix))
    bundle = {
        "climatology": climatology,
        "scaler": scaler,
        "model": model,
        "threshold": float(
            np.percentile(-model.score_samples(scaler.transform(matrix)), 98)
        ),
        "params": {"contamination": 0.02},
        "variables": variables,
        "training_statistics": {
            variable: {
                "reference": features[variable].to_numpy(dtype=float).tolist()
            }
            for variable in variables
        },
    }
    drift = calcular_drift(frame, bundle, window_days=30)
    assert "z_soil" not in drift["psi"]
    assert "soil" not in drift["psi"]
