"""Orquestador general de entrenamiento para el Radar de El Niño (Parte A y Parte B)."""

from __future__ import annotations

import json
from pathlib import Path
import yaml

from nino_radar.data.loader import load_regions_daily
from nino_radar.regimes.train import fit_and_save_regimes
from nino_radar.anomaly.train import fit_and_save


def main() -> None:
    project_root = Path(__file__).resolve().parent
    processed_dir = project_root / "data" / "processed"
    configs_dir = project_root / "configs"

    cutoffs_file = configs_dir / "cutoffs.yml"
    if cutoffs_file.exists():
        with open(cutoffs_file, "r", encoding="utf-8") as f:
            cutoffs_cfg = yaml.safe_load(f)
        cutoffs = cutoffs_cfg.get("temporal", {})
    else:
        cutoffs = {
            "fit_start": "2000-01-01",
            "fit_end": "2024-06-30",
            "holdout_start": "2024-07-01",
        }

    frame = load_regions_daily(processed_dir)

    print("Ejecutando entrenamiento de Regímenes (Parte A)...")
    regimes_report = fit_and_save_regimes(project_root)
    print("Reporte de Clústeres generado en reports/clusters.json")

    print("Ejecutando entrenamiento de Anomalías (Parte B)...")
    anomaly_report = fit_and_save(frame, cutoffs, project_root)
    print("Reportes de Anomalías generados en reports/anomalies.json y reports/anomalies_extra.json")


if __name__ == "__main__":
    main()
