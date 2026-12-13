"""Pruebas de endpoints FastAPI, códigos 503 y servicio de frontend web/."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from nino_radar.api.app import app, create_app

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
WEB_DIR = PROJECT_ROOT / "web"


def test_health_and_frontend_assets() -> None:
    client = TestClient(app)

    r_health = client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"

    r_index = client.get("/")
    assert r_index.status_code == 200
    assert "Niño Radar Peru" in r_index.text

    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/app.css").status_code == 200


def test_status_anomalies_drift_and_enso_real() -> None:
    client = TestClient(app)

    r_status = client.get("/api/status")
    assert r_status.status_code == 200
    st = r_status.json()
    assert "artifacts" in st
    assert st["artifacts"]["anomalies"]["exists"] is True
    assert st["artifacts"]["enso"]["exists"] is True

    r_anom = client.get("/api/anomalies")
    assert r_anom.status_code == 200
    anom = r_anom.json()
    assert anom["schema_version"] == 1
    assert "drift" in anom
    assert "summary" in anom

    r_piura = client.get("/api/anomalies", params={"region": "Piura"})
    assert r_piura.status_code == 200
    by_reg = r_piura.json()["summary"]["by_region"]
    assert len(by_reg) == 1
    assert by_reg[0]["region"] == "Piura"

    assert client.get("/api/anomalies/extra").status_code == 200
    assert client.get("/api/drift").status_code == 200

    r_enso = client.get("/api/enso", params={"start_year": 2020})
    assert r_enso.status_code == 200
    enso = r_enso.json()
    assert enso["latest"]["phase"] in {"El Niño", "La Niña", "Neutral"}
    assert len(enso["series"]) > 0
    assert all(row["year"] >= 2020 for row in enso["series"])


def test_regions_provinces_and_geojson() -> None:
    client = TestClient(app)

    r_regs = client.get("/api/regions")
    assert r_regs.status_code == 200
    assert r_regs.json()["count"] == 25

    r_series = client.get("/api/regions/PE-PIU/series", params={"freq": "monthly"})
    assert r_series.status_code == 200
    assert r_series.json()["region"] == "Piura"
    assert r_series.json()["count"] > 0

    assert client.get("/api/regions/PE-INVALID/series").status_code == 404

    r_provs = client.get("/api/provinces", params={"region_code": "PE-PUN"})
    assert r_provs.status_code == 200
    assert r_provs.json()["count"] == 13

    r_dep_gj = client.get("/api/geojson/departamentos")
    assert r_dep_gj.status_code == 200
    assert len(r_dep_gj.json()["features"]) == 25

    r_prov_gj = client.get("/api/geojson/provincias")
    assert r_prov_gj.status_code == 200
    assert len(r_prov_gj.json()["features"]) >= 195


def test_missing_reports_return_503_and_real_clusters_clears_demo_mode(tmp_path: Path) -> None:
    # Directorio de reportes vacío -> 503 en /api/clusters y /api/anomalies (nunca 200 vacío)
    empty_app = create_app(
        reports_dir=tmp_path,
        processed_dir=PROCESSED_DIR,
        web_dir=WEB_DIR,
    )
    client = TestClient(empty_app)

    assert client.get("/api/clusters").status_code == 503
    assert client.get("/api/anomalies").status_code == 503
    assert client.get("/api/status").json()["demo_mode"] is True

    # Cuando ambos reportes reales (stub=False) están presentes, demo_mode pasa a False
    (tmp_path / "anomalies.json").write_text(
        json.dumps({"schema_version": 1, "stub": False, "generated_at": "2026-12-13T00:00:00Z"}),
        encoding="utf-8",
    )
    (tmp_path / "clusters.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "stub": False,
                "generated_at": "2026-12-13T00:00:00Z",
                "method": "kmeans_and_pca",
                "pca_explained_variance_ratio": [0.51, 0.40],
                "regions": [
                    {
                        "region_code": "PE-PIU",
                        "region": "Piura",
                        "cluster": 1,
                        "PC1": 2.1,
                        "PC2": -0.4,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    r_cl = client.get("/api/clusters")
    assert r_cl.status_code == 200
    assert r_cl.json()["stub"] is False

    r_st = client.get("/api/status")
    assert r_st.status_code == 200
    assert r_st.json()["stub"] is False
    assert r_st.json()["demo_mode"] is False
