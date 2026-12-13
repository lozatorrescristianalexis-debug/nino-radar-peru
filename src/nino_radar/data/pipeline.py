"""Orquestador CLI del pipeline de ingesta y limpieza de datos (Paso 2)."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from nino_radar.data.cleaning import (
    build_enso_monthly,
    build_regions_monthly,
    clean_nasa_power_monthly,
    process_provinces_and_regions_daily,
)
from nino_radar.data.sources import (
    download_noaa_indices,
    download_open_meteo_soil_moisture,
    import_lenguajes_assets,
    load_project_configs,
    topup_provinces_tail,
)

logger = logging.getLogger(__name__)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _dataset_stats(path: Path, df: pd.DataFrame) -> dict[str, Any]:
    date_min = str(df["date"].min()) if "date" in df.columns and len(df) else None
    date_max = str(df["date"].max()) if "date" in df.columns and len(df) else None
    nulls = {col: int(cnt) for col, cnt in df.isna().sum().items() if cnt > 0}
    return {
        "file": path.name,
        "rows": int(len(df)),
        "columns": list(df.columns),
        "date_min": date_min,
        "date_max": date_max,
        "null_counts": nulls,
        "size_bytes": path.stat().st_size,
        "sha256": _sha256(path),
    }


def run_pipeline(
    project_root: Path,
    *,
    lenguajes_data_dir: Path | None = None,
    skip_download: bool = False,
    force_download: bool = False,
) -> dict[str, Any]:
    cfg, regions = load_project_configs(project_root)
    raw_dir = project_root / cfg["paths"]["raw_dir"]
    processed_dir = project_root / cfg["paths"]["processed_dir"]
    raw_dir.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)

    lenguajes_dir = lenguajes_data_dir or Path(cfg["local_import"]["default_lenguajes_data_dir"])

    # 1. Importar activos locales completos desde lenguajes (195 provincias + NASA POWER + GeoJSON)
    local_assets = import_lenguajes_assets(lenguajes_dir, raw_dir, processed_dir, regions, cfg)

    # 2. Descargar / actualizar NOAA (Niño 3.4, 1+2, ONI, SOI, MEI.v2) y Open-Meteo
    raw_noaa_dir = raw_dir / "noaa"
    raw_regions_dir = raw_dir / "open_meteo_regions"
    tail_cache: Path | None = None

    if skip_download:
        noaa_paths = {
            "sstoi": raw_noaa_dir / "sstoi.indices",
            "oni": raw_noaa_dir / "oni.ascii.txt",
            "soi": raw_noaa_dir / "soi",
            "meiv2": raw_noaa_dir / "meiv2.data",
        }
        tails = sorted(local_assets["provinces_dir"].glob("_tail_*.json"))
        tail_cache = tails[-1] if tails else None
    else:
        noaa_paths = download_noaa_indices(
            raw_noaa_dir, cfg, fallback_lenguajes_dir=lenguajes_dir, force=force_download
        )
        tail_cache = topup_provinces_tail(
            local_assets["provinces_dir"],
            local_assets["provinces_meta"],
            cfg,
            force=force_download,
        )
        download_open_meteo_soil_moisture(raw_regions_dir, regions, cfg, force=force_download)

    # 3. Guardar catálogos de metadatos (25 regiones y 195 provincias)
    regions_meta_df = pd.DataFrame(regions)
    regions_meta_path = processed_dir / "regions_metadata.csv"
    regions_meta_df.to_csv(regions_meta_path, index=False)

    provinces_meta_df = pd.DataFrame(local_assets["provinces_meta"])
    provinces_meta_path = processed_dir / "provinces_metadata.csv"
    provinces_meta_df.to_csv(provinces_meta_path, index=False)

    # 4. Limpiar y guardar índices ENSO mensuales (NOAA CPC + NOAA PSL)
    sstoi_text = noaa_paths["sstoi"].read_text(encoding="utf-8")
    oni_text = noaa_paths["oni"].read_text(encoding="utf-8") if noaa_paths["oni"].exists() else None
    soi_text = noaa_paths["soi"].read_text(encoding="utf-8") if noaa_paths["soi"].exists() else None
    meiv2_text = (
        noaa_paths["meiv2"].read_text(encoding="utf-8") if noaa_paths["meiv2"].exists() else None
    )
    enso_df = build_enso_monthly(sstoi_text, oni_text, soi_text, meiv2_text, cfg)
    enso_path = processed_dir / "enso_indices_monthly.csv"
    enso_df.to_csv(enso_path, index=False)

    # 5. Procesar 195 provincias + agregación espacial de 25 regiones + soil_moisture provincial
    provinces_daily_dir = processed_dir / "provinces_daily"
    raw_provinces_soil_dir = raw_dir / "open_meteo_provinces_soil"
    (
        regions_daily_df,
        provinces_monthly_df,
        provinces_recent_df,
        imputed_counts,
    ) = process_provinces_and_regions_daily(
        local_assets["provinces_dir"],
        tail_cache,
        raw_regions_dir,
        local_assets["provinces_meta"],
        regions,
        cfg,
        raw_provinces_soil_dir=raw_provinces_soil_dir,
        provinces_daily_out_dir=provinces_daily_dir,
    )

    regions_daily_path = processed_dir / "climate_regions_daily.csv.gz"
    regions_daily_df.to_csv(regions_daily_path, index=False, compression="gzip")

    regions_monthly_df = build_regions_monthly(regions_daily_df, enso_df)
    regions_monthly_path = processed_dir / "climate_regions_monthly.csv"
    regions_monthly_df.to_csv(regions_monthly_path, index=False)

    provinces_monthly_path = processed_dir / "climate_provinces_monthly.csv.gz"
    provinces_monthly_df.to_csv(provinces_monthly_path, index=False, compression="gzip")

    provinces_recent_path = processed_dir / "climate_provinces_daily_recent.csv.gz"
    provinces_recent_df.to_csv(provinces_recent_path, index=False, compression="gzip")

    # 6. Limpiar y guardar NASA POWER mensual (validación cruzada independiente)
    nasa_df = clean_nasa_power_monthly(local_assets["nasa_dir"], regions)
    nasa_path = processed_dir / "climate_regions_nasa_monthly.csv"
    nasa_df.to_csv(nasa_path, index=False)

    # 7. Generar manifiesto auditable de datos procesados
    manifest = {
        "schema_version": cfg["schema_version"],
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sources": {
            "open_meteo_archive": cfg["open_meteo"]["archive_url"],
            "open_meteo_soil_model": cfg["open_meteo"].get("soil_model", "era5_seamless"),
            "open_meteo_soil_granularity": (
                "195_provinces_aggregated_to_25_regions"
                if "soil_moisture" in provinces_monthly_df.columns
                else "25_regions_capitals"
            ),
            "open_meteo_province_model": cfg["open_meteo"].get("province_model", "era5"),
            "open_meteo_provinces_local": str(
                lenguajes_dir / cfg["local_import"]["provinces_subdir"]
            ),
            "nasa_power_local": str(lenguajes_dir / cfg["local_import"]["nasa_power_subdir"]),
            "noaa_sstoi": cfg["noaa"]["sstoi_url"],
            "noaa_oni": cfg["noaa"]["oni_url"],
            "noaa_soi": cfg["noaa"]["soi_url"],
            "noaa_meiv2": cfg["noaa"]["meiv2_url"],
        },
        "temporal_splits": cfg["temporal"],
        "imputed_values": imputed_counts,
        "datasets": {
            "regions_metadata": _dataset_stats(regions_meta_path, regions_meta_df),
            "provinces_metadata": _dataset_stats(provinces_meta_path, provinces_meta_df),
            "enso_indices_monthly": _dataset_stats(enso_path, enso_df),
            "climate_regions_daily": _dataset_stats(regions_daily_path, regions_daily_df),
            "climate_regions_monthly": _dataset_stats(regions_monthly_path, regions_monthly_df),
            "climate_provinces_monthly": _dataset_stats(
                provinces_monthly_path, provinces_monthly_df
            ),
            "climate_provinces_daily_recent": _dataset_stats(
                provinces_recent_path, provinces_recent_df
            ),
            "climate_regions_nasa_monthly": _dataset_stats(nasa_path, nasa_df),
        },
        "provinces_daily_shards": {
            "directory": "provinces_daily",
            "n_files": len(list(provinces_daily_dir.glob("PE-*.csv"))),
            "total_provinces": len(local_assets["provinces_meta"]),
            "date_min": cfg["temporal"]["start_date"],
            "date_max": cfg["temporal"]["end_date"],
            "columns": (
                ["date", "ubigeo_prov", "tmean", "tmax", "tmin", "precip", "soil_moisture"]
                if "soil_moisture" in provinces_monthly_df.columns
                else ["date", "ubigeo_prov", "tmean", "tmax", "tmin", "precip"]
            ),
            "total_size_bytes": sum(
                p.stat().st_size for p in provinces_daily_dir.glob("PE-*.csv")
            ),
            "files": {
                p.name: {"size_bytes": p.stat().st_size, "sha256": _sha256(p)}
                for p in sorted(provinces_daily_dir.glob("PE-*.csv"))
            },
        },
        "geojson": {
            name: {"size_bytes": path.stat().st_size, "sha256": _sha256(path)}
            for name, path in local_assets["geojson_paths"].items()
        },
    }
    manifest_path = processed_dir / "data_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    logger.info("Pipeline completado. Manifiesto escrito en %s", manifest_path)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Pipeline de descarga, importación y limpieza de datos para nino-radar-peru."
    )
    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path(__file__).resolve().parents[3],
        help="Raíz del repositorio nino-radar-peru.",
    )
    parser.add_argument(
        "--lenguajes-dir",
        type=Path,
        default=None,
        help="Ruta a la carpeta data/ del proyecto lenguajes.",
    )
    parser.add_argument(
        "--skip-download",
        action="store_true",
        help="No descargar de internet; usar únicamente archivos ya presentes en data/raw/.",
    )
    parser.add_argument(
        "--force-download",
        action="store_true",
        help="Re-descargar archivos de NOAA y Open-Meteo ignorando caché.",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )
    run_pipeline(
        args.project_root,
        lenguajes_data_dir=args.lenguajes_dir,
        skip_download=args.skip_download,
        force_download=args.force_download,
    )


if __name__ == "__main__":
    main()
