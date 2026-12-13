from __future__ import annotations

import pandas as pd

from nino_radar.anomaly.quality import detectar_saltos


def _series(values_before: float, values_after: float) -> pd.DataFrame:
    dates = pd.date_range("2023-01-01", "2025-12-31", freq="D")
    rows = []
    for date in dates:
        value = values_after if date >= pd.Timestamp("2024-07-01") else values_before
        rows.append(
            {
                "date": date,
                "region_code": "PE-X",
                "region": "Prueba",
                "tmax": 20.0,
                "tmin": 10.0,
                "precip": 2.0,
                "soil_moisture": value,
            }
        )
    return pd.DataFrame(rows)


def test_quality_detecta_escalon_persistente() -> None:
    frame = _series(0.01, 0.06)
    jumps = detectar_saltos(frame)
    assert any(
        item["variable"] == "soil_moisture"
        and item["region"] == "Prueba"
        for item in jumps
    )


def test_quality_no_detecta_serie_estable() -> None:
    frame = _series(0.03, 0.03)
    jumps = detectar_saltos(frame)
    assert jumps == []
