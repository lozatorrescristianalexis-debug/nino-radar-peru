"""Script de entrenamiento y generación de reportes para regímenes climáticos (Parte A)."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yaml

from nino_radar.data.loader import load_regions_daily
from nino_radar.regimes.climatology import fit_climatology
from nino_radar.regimes.clustering import evaluate_clusters, fit_clusters
from nino_radar.regimes.profiles import build_regional_profiles
from nino_radar.regimes.reduction import fit_pca_reduction


def fit_and_save_regimes(
    out_dir: Path,
    *,
    input_path: Path | None = None,
    n_clusters: int = 3,
    n_components: int = 2,
) -> dict:
    """Ejecuta el pipeline completo de climatología, perfiles, clustering y PCA de la Parte A,

    ajustando estrictamente con datos <= fit_end, y guarda reports/clusters.json.
    """
    project_root = out_dir
    processed_dir = project_root / "data" / "processed"
    configs_dir = project_root / "configs"
    reports_dir = project_root / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)

    cutoffs_file = configs_dir / "cutoffs.yml"
    if cutoffs_file.exists():
        with open(cutoffs_file, "r", encoding="utf-8") as f:
            cutoffs_cfg = yaml.safe_load(f)
        temporal = cutoffs_cfg.get("temporal", {})
        fit_start = temporal.get("fit_start", "2000-01-01")
        fit_end = temporal.get("fit_end", "2024-06-30")
        holdout_start = temporal.get("holdout_start", "2024-07-01")
    else:
        fit_start = "2000-01-01"
        fit_end = "2024-06-30"
        holdout_start = "2024-07-01"

    daily_df = (
        pd.read_csv(input_path)
        if input_path is not None
        else load_regions_daily(processed_dir)
    )
    fit_climatology(daily_df, fit_end=fit_end, processed_dir=processed_dir)

    profiles_df = build_regional_profiles(fit_end=fit_end, processed_dir=processed_dir)

    eval_clusters = evaluate_clusters(
        profiles_df=profiles_df,
        fit_end=fit_end,
        processed_dir=processed_dir,
    )
    clustered_df, kmeans_model, scaler = fit_clusters(
        n_clusters=n_clusters,
        method="kmeans",
        profiles_df=profiles_df,
        fit_end=fit_end,
        processed_dir=processed_dir,
    )

    pca_df, pca_model, pca_scaler = fit_pca_reduction(
        n_components=n_components,
        profiles_df=profiles_df,
        fit_end=fit_end,
        processed_dir=processed_dir,
    )

    regions_summary = []
    for row in clustered_df.itertuples():
        region_code = row.region_code
        region_name = row.region
        cluster_id = int(row.cluster)
        pc_row = pca_df.loc[pca_df["region_code"] == region_code]
        pc1 = float(pc_row["PC1"].iloc[0]) if not pc_row.empty else 0.0
        pc2 = (
            float(pc_row["PC2"].iloc[0])
            if not pc_row.empty
            else 0.0 if n_components >= 2 else 0.0
        )

        regions_summary.append({
            "region_code": region_code,
            "region": region_name,
            "cluster": cluster_id,
            "PC1": pc1,
            "PC2": pc2,
        })

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    report = {
        "schema_version": 1,
        "stub": False,
        "generated_at": generated_at,
        "method": "kmeans_and_pca",
        "fit_start": fit_start,
        "fit_end": fit_end,
        "holdout_start": holdout_start,
        "params": {
            "n_clusters": n_clusters,
            "n_components": n_components,
        },
        "cluster_evaluation": eval_clusters.to_dict(orient="records"),
        "pca_explained_variance_ratio": pca_model.explained_variance_ratio_.tolist(),
        "regions": regions_summary,
    }

    clusters_json_path = reports_dir / "clusters.json"
    clusters_json_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    return report


def main() -> None:
    project_root = Path(__file__).resolve().parents[3]
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path)
    parser.add_argument("--out-dir", type=Path, default=project_root)
    parser.add_argument("--n-clusters", type=int, default=3)
    parser.add_argument("--n-components", type=int, default=2)
    args = parser.parse_args()

    report = fit_and_save_regimes(
        args.out_dir,
        input_path=args.input,
        n_clusters=args.n_clusters,
        n_components=args.n_components,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
