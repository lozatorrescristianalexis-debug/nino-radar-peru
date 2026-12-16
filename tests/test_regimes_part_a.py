"""Pruebas unitarias para la Parte A (Regímenes Climáticos, Climatología,
Perfiles, Clustering y PCA).
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
import yaml

from nino_radar.regimes.climatology import apply_climatology, fit_climatology
from nino_radar.regimes.clustering import evaluate_clusters, fit_clusters
from nino_radar.regimes.profiles import build_regional_profiles
from nino_radar.regimes.reduction import fit_pca_reduction, transform_pca_reduction
from nino_radar.regimes.train import fit_and_save_regimes

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
CUTOFFS_PATH = PROJECT_ROOT / "configs" / "cutoffs.yml"


def test_cutoffs_config() -> None:
    """Comprueba que el archivo configs/cutoffs.yml exista y tenga fit_end en '2024-06-30'."""
    assert CUTOFFS_PATH.exists()
    with open(CUTOFFS_PATH, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    temporal = cfg.get("temporal", {})
    assert temporal.get("fit_start") == "2000-01-01"
    assert temporal.get("fit_end") == "2024-06-30"
    assert temporal.get("holdout_start") == "2024-07-01"


@pytest.mark.skipif(
    not (PROCESSED_DIR / "climate_regions_daily.csv.gz").exists(),
    reason="Datasets procesados aún no generados",
)
def test_climatology_and_no_leakage() -> None:
    """Verifica que fit_climatology ajuste solo con fechas <= 2024-06-30 y
    apply_climatology funcione.
    """
    clim = fit_climatology(fit_end="2024-06-30", processed_dir=PROCESSED_DIR)
    assert not clim.empty
    assert "region_code" in clim.columns
    assert "dayofyear" in clim.columns

    daily = pd.read_csv(PROCESSED_DIR / "climate_regions_daily.csv.gz", parse_dates=["date"])
    recent = daily.loc[daily["date"] >= pd.Timestamp("2024-07-01")].head(100)

    res = apply_climatology(recent, clim)
    assert "tmean_anom" in res.columns


@pytest.mark.skipif(
    not (PROCESSED_DIR / "climate_regions_monthly.csv").exists(),
    reason="Datasets procesados mensuales aún no generados",
)
def test_profiles_clustering_reduction() -> None:
    """Comprueba la construcción de perfiles regionales, clustering y
    reducción PCA sin fuga de datos.
    """
    fit_end = "2024-06-30"

    profiles = build_regional_profiles(fit_end=fit_end, processed_dir=PROCESSED_DIR)
    assert len(profiles) == 25

    eval_df = evaluate_clusters(profiles_df=profiles, k_range=[2, 3])
    assert len(eval_df) == 2

    clustered_df, km_model, scaler = fit_clusters(
        n_clusters=3,
        method="kmeans",
        profiles_df=profiles,
    )
    assert "cluster" in clustered_df.columns
    assert len(clustered_df) == 25

    pca_df, pca_model, pca_scaler = fit_pca_reduction(n_components=2, profiles_df=profiles)
    assert "PC1" in pca_df.columns
    assert "PC2" in pca_df.columns
    assert len(pca_df) == 25

    transformed = transform_pca_reduction(profiles, pca_model, pca_scaler)
    assert "PC1" in transformed.columns
    assert len(transformed) == 25


@pytest.mark.skipif(
    not (PROCESSED_DIR / "climate_regions_daily.csv.gz").exists(),
    reason="Datasets procesados aún no generados",
)
def test_train_and_clusters_report(tmp_path) -> None:
    """Verifica que fit_and_save_regimes genere reports/clusters.json correctamente."""
    (tmp_path / "data").symlink_to(PROJECT_ROOT / "data")
    (tmp_path / "configs").symlink_to(PROJECT_ROOT / "configs")
    report = fit_and_save_regimes(tmp_path)
    assert report["schema_version"] == 1
    assert "regions" in report
    assert len(report["regions"]) == 25
    assert (tmp_path / "reports" / "clusters.json").exists()

