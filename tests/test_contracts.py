"""Pruebas de contratos JSON entre A, B y C (con REQUIRE_REAL=1 en main)."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPORTS_DIR = PROJECT_ROOT / "reports"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
REQUIRE_REAL = os.getenv("REQUIRE_REAL", "0") == "1"


def test_anomalies_report_contract() -> None:
    path = REPORTS_DIR / "anomalies.json"
    assert path.exists(), "Falta reports/anomalies.json"
    data = json.loads(path.read_text(encoding="utf-8"))

    for key in (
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
    ):
        assert key in data, f"Falta clave '{key}' en reports/anomalies.json"

    assert data["schema_version"] == 1
    assert isinstance(data["summary"]["by_region"], list)
    assert isinstance(data["recent"], list)
    if REQUIRE_REAL:
        assert data["stub"] is False, "reports/anomalies.json sigue siendo stub en main"
        assert len(data["summary"]["by_region"]) >= 24


def test_clusters_report_contract() -> None:
    path = REPORTS_DIR / "clusters.json"
    if not path.exists():
        if REQUIRE_REAL:
            pytest.fail("Falta reports/clusters.json en main con REQUIRE_REAL=1")
        pytest.skip("reports/clusters.json aún pendiente de merge (rama A)")

    data = json.loads(path.read_text(encoding="utf-8"))
    for key in (
        "schema_version",
        "stub",
        "generated_at",
        "method",
        "fit_start",
        "fit_end",
        "holdout_start",
        "regions",
    ):
        assert key in data, f"Falta clave '{key}' en reports/clusters.json"

    assert data["schema_version"] == 1
    assert isinstance(data["regions"], list) and len(data["regions"]) >= 1

    # Compatibilidad con ambos esquemas acordados (PC1/PC2 o pca_x/pca_y)
    first = data["regions"][0]
    assert "region" in first and "cluster" in first
    has_pc = ("PC1" in first and "PC2" in first) or ("pca_x" in first and "pca_y" in first)
    assert has_pc, "Cada región en clusters.json debe incluir coordenadas PCA 2D"

    if REQUIRE_REAL:
        assert data["stub"] is False, "reports/clusters.json sigue siendo stub en main"
        assert len(data["regions"]) >= 24


def test_processed_core_artifacts_present() -> None:
    for fname in (
        "enso_indices_monthly.csv",
        "climate_regions_daily.csv.gz",
        "climate_regions_monthly.csv",
        "regions_metadata.csv",
        "provinces_metadata.csv",
        "data_manifest.json",
    ):
        assert (PROCESSED_DIR / fname).exists(), f"Falta artefacto procesado: {fname}"
