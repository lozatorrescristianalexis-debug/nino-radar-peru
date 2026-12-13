"""Pruebas unitarias y de calidad de datos para el pipeline del Paso 2."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from nino_radar.data.cleaning import (
    build_enso_monthly,
    parse_noaa_meiv2,
    parse_noaa_oni,
    parse_noaa_soi,
    parse_noaa_sstoi,
)
from nino_radar.data.loader import (
    load_enso_indices,
    load_nasa_power_monthly,
    load_provinces_daily,
    load_provinces_daily_recent,
    load_provinces_metadata,
    load_provinces_monthly,
    load_regions_daily,
    load_regions_metadata,
    load_regions_monthly,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"


def test_parse_noaa_parsers_unit() -> None:
    sstoi_sample = """
YR MON  NINO1+2   ANOM   NINO3    ANOM   NINO4    ANOM NINO3.4    ANOM
2023   8  24.00   3.10  27.00   2.00  29.50   1.00  28.50   1.50
2023   9  23.50   2.80  27.20   2.10  29.60   1.10  28.70   1.60
2023  10  23.40   2.40  27.40   2.20  29.70   1.20  28.90   1.80
2023  11  23.90   2.10  27.50   2.10  29.80   1.30  29.10   2.00
2023  12  24.50   1.70  27.30   2.00  29.70   1.30  29.00   1.90
"""
    oni_sample = """
 SEAS  YR   TOTAL   ANOM
  JAS 2023  28.30   1.30
  ASO 2023  28.50   1.50
  SON 2023  28.80   1.80
  OND 2023  28.90   1.90
  NDJ 2023  28.80   2.00
"""
    soi_sample = (
        "(STAND TAHITI - STAND DARWIN)  SEA LEVEL PRESS\n"
        "                    STANDARDIZED    DATA\n"
        "YEAR   JAN   FEB   MAR   APR   MAY   JUN   JUL   AUG   SEP   OCT   NOV   DEC\n"
        "2023   1.4   1.4   0.2   0.2  -1.0   0.3  -0.3  -0.8  -1.3  -0.5  -0.8  -0.2\n"
        "2026   1.1   1.4   1.2  -0.6  -0.9  -1.4  -2.4  -1.1  -2.0  -1.1  -1.1-999.9\n"
    )
    meiv2_sample = (
        "1979 2026\n"
        "2023 -1.11 -0.91 -0.76 -0.36 -0.06 0.43 0.51 0.51 0.69 0.48 0.91 1.13\n"
        "2026 -0.76 -0.95 -1.03 -0.64 0.27 1.52 2.41 2.54 2.37 2.53 2.63 -999.00\n"
    )

    assert len(parse_noaa_sstoi(sstoi_sample)) == 5
    assert len(parse_noaa_oni(oni_sample)) == 5
    soi_df = parse_noaa_soi(soi_sample)
    assert len(soi_df) == 23  # 12 de 2023 + 11 válidos de 2026 (diciembre -999.9 filtrado)
    assert soi_df.loc[(soi_df["year"] == 2026) & (soi_df["month"] == 11), "soi"].iloc[0] == -1.1
    mei_df = parse_noaa_meiv2(meiv2_sample)
    assert len(mei_df) == 23

    cfg = {
        "noaa": {
            "el_nino_oni_threshold": 0.5,
            "la_nina_oni_threshold": -0.5,
            "min_consecutive_seasons": 5,
            "coastal_el_nino_threshold": 0.4,
            "coastal_la_nina_threshold": -1.0,
        }
    }
    enso = build_enso_monthly(sstoi_sample, oni_sample, soi_sample, meiv2_sample, cfg)
    assert (enso["enso_phase"] == "el_nino").all()
    assert enso["is_el_nino_month"].all()
    assert (enso["coastal_phase"] == "el_nino_costero").all()


@pytest.mark.skipif(
    not (PROCESSED_DIR / "data_manifest.json").exists(),
    reason="Datasets procesados aún no generados",
)
class TestProcessedDatasets:
    def test_metadata_catalogs(self) -> None:
        regions = load_regions_metadata(PROCESSED_DIR)
        provinces = load_provinces_metadata(PROCESSED_DIR)

        assert len(regions) == 25
        assert regions["region_code"].nunique() == 25
        assert regions["lat"].between(-19.0, 0.0).all()
        assert regions["lon"].between(-82.0, -68.0).all()

        assert len(provinces) == 195
        assert provinces["province_code"].nunique() == 195
        assert provinces["ubigeo_prov"].nunique() == 195
        assert set(provinces["region_code"]).issubset(set(regions["region_code"]))

    def test_enso_indices_quality(self) -> None:
        enso = load_enso_indices(PROCESSED_DIR)
        assert enso["date"].min().strftime("%Y-%m-%d") == "1982-01-01"
        assert enso["date"].max().strftime("%Y-%m-%d") >= "2026-10-01"
        core_cols = ["nino34_anom", "nino12_anom", "enso_phase", "is_el_nino_month"]
        assert enso[core_cols].isna().sum().sum() == 0

        # Verificar eventos históricos de El Niño reconocidos
        for dt in ("1982-12-01", "1997-11-01", "2015-12-01", "2023-12-01"):
            row = enso.loc[enso["date"] == dt]
            assert len(row) == 1
            assert row["enso_phase"].iloc[0] == "el_nino"

    def test_regions_daily_completeness_and_bounds(self) -> None:
        df = load_regions_daily(PROCESSED_DIR)
        assert df["region_code"].nunique() == 25
        assert df["date"].min().strftime("%Y-%m-%d") == "1982-01-01"
        assert df["date"].max().strftime("%Y-%m-%d") == "2026-12-06"
        assert df.isna().sum().sum() == 0

        # Columnas clave requeridas por climatología y detección de anomalías
        required = {
            "tmean",
            "tmax",
            "tmin",
            "temp_range",
            "precip",
            "precip_7d",
            "precip_max_prov",
            "soil_moisture",
        }
        assert required.issubset(df.columns)

        assert (df["tmax"] >= df["tmin"]).all()
        assert (df["precip"] >= 0).all()
        assert (df["precip_7d"] >= df["precip"] - 1e-6).all()
        assert (df["precip_max_prov"] >= df["precip"] - 1e-6).all()
        assert df["soil_moisture"].between(0.0, 1.0).all()

    def test_regions_monthly_merged_with_enso(self) -> None:
        df = load_regions_monthly(PROCESSED_DIR)
        assert df["region_code"].nunique() == 25
        assert (df["days_count"] >= 28).all()
        assert df["nino34_anom"].notna().mean() > 0.99

    def test_provinces_195_complete(self) -> None:
        monthly = load_provinces_monthly(PROCESSED_DIR)
        recent = load_provinces_daily_recent(PROCESSED_DIR)

        assert monthly["province_code"].nunique() == 195
        assert monthly["date"].min().strftime("%Y-%m-%d") == "1982-01-01"
        assert monthly["date"].max().strftime("%Y-%m-%d") >= "2026-11-01"
        assert (
            monthly[["tmean", "tmax", "tmin", "precip_sum", "soil_moisture"]].isna().sum().sum()
            == 0
        )
        assert monthly["soil_moisture"].between(0.0, 1.0).all()

        assert recent["province_code"].nunique() == 195
        assert recent["date"].min().strftime("%Y-%m-%d") == "2024-07-01"
        assert (
            recent[["tmean", "tmax", "tmin", "precip", "precip_7d", "soil_moisture"]]
            .isna()
            .sum()
            .sum()
            == 0
        )
        assert recent["soil_moisture"].between(0.0, 1.0).all()

    def test_provinces_daily_full_shards(self) -> None:
        shards = sorted((PROCESSED_DIR / "provinces_daily").glob("PE-*.csv"))
        assert len(shards) == 25

        # Probar carga rápida de una región con features y metadatos
        puno = load_provinces_daily(
            PROCESSED_DIR,
            region="Puno",
            start_date="2020-01-01",
            with_features=True,
            with_metadata=True,
        )
        assert puno["ubigeo_prov"].nunique() == 13
        assert puno["date"].min().strftime("%Y-%m-%d") == "2020-01-01"
        assert puno["date"].max().strftime("%Y-%m-%d") == "2026-12-06"
        assert (
            puno[["tmean", "tmax", "tmin", "precip", "precip_7d", "soil_moisture"]]
            .isna()
            .sum()
            .sum()
            == 0
        )

        # Probar carga completa de las 195 provincias (3.2M filas) con soil_moisture
        full = load_provinces_daily(PROCESSED_DIR)
        assert full["ubigeo_prov"].nunique() == 195
        assert len(full) == 195 * 16411
        assert "soil_moisture" in full.columns
        assert full.isna().sum().sum() == 0
        assert (full["tmax"] >= full["tmin"]).all()
        assert (full["precip"] >= 0).all()
        assert full["soil_moisture"].between(0.0, 1.0).all()

    def test_nasa_power_cross_validation(self) -> None:
        nasa = load_nasa_power_monthly(PROCESSED_DIR)
        era5 = load_regions_monthly(PROCESSED_DIR)
        assert nasa["region_code"].nunique() == 25
        assert (nasa["tmean_nasa"] > -50.0).all()

        merged = era5.merge(nasa, on=["region_code", "year", "month"], how="inner")
        corr = float(np.corrcoef(merged["tmean"], merged["tmean_nasa"])[0, 1])
        assert corr > 0.85, f"Correlación ERA5 vs NASA POWER inesperadamente baja: {corr:.3f}"

    def test_temporal_homogeneity_no_model_breaks(self) -> None:
        """Verifica que no existan saltos artificiales por cambio de modelo (2017 o 2024-11-12)."""
        df = load_regions_daily(PROCESSED_DIR)

        # 1. Sin salto abrupto alrededor de 2024-11-12 (ECMWF IFS 49r1) en días secos
        nov11 = df.loc[df["date"] == "2024-11-11"].set_index("region_code")
        nov13 = df.loc[df["date"] == "2024-11-13"].set_index("region_code")
        dry_mask = (nov11["precip"] < 1.0) & (nov13["precip"] < 1.0)
        dry_diff = (
            nov13.loc[dry_mask, "soil_moisture"] - nov11.loc[dry_mask, "soil_moisture"]
        ).abs()
        max_dry_jump = float(dry_diff.max())
        assert max_dry_jump < 0.05, (
            f"Salto artificial en soil_moisture (2024-11-12): {max_dry_jump:.4f}"
        )

        # 2. Sin desplazamiento estructural de media en 2017 ni tras 2024-11-12 en las 25 regiones
        p1 = df.loc[df["date"].between("2000-01-01", "2016-12-31")]
        p2 = df.loc[df["date"].between("2017-01-01", "2024-11-11")]
        p3 = df.loc[df["date"] >= "2024-11-13"]

        for col, max_z in (
            ("soil_moisture", 1.8),
            ("tmean", 1.5),
            ("tmax", 1.5),
            ("tmin", 1.5),
            ("precip", 1.5),
        ):
            s1 = p1.groupby("region_code")[col].agg(["mean", "std"])
            s2 = p2.groupby("region_code")[col].agg(["mean", "std"])
            s3 = p3.groupby("region_code")[col].mean()
            z_16_17 = ((s2["mean"] - s1["mean"]).abs() / s1["std"].clip(lower=1e-4)).max()
            z_24nov = ((s3 - s2["mean"]).abs() / s2["std"].clip(lower=1e-4)).max()
            assert float(z_16_17) < max_z, f"Salto 2016->2017 en {col}: z={z_16_17:.2f}"
            assert float(z_24nov) < max_z, f"Salto 2024-11 en {col}: z={z_24nov:.2f}"

    def test_manifest_and_geojson(self) -> None:
        manifest = json.loads((PROCESSED_DIR / "data_manifest.json").read_text(encoding="utf-8"))
        assert manifest["schema_version"] == 1
        assert manifest["sources"]["open_meteo_soil_model"] == "era5_seamless"
        assert (
            manifest["sources"]["open_meteo_soil_granularity"]
            == "195_provinces_aggregated_to_25_regions"
        )
        assert manifest["sources"]["open_meteo_province_model"] == "era5"
        assert manifest["imputed_values"] == {}
        assert len(manifest["datasets"]) == 8

        dep_path = PROCESSED_DIR / "peru_departamentos.geojson"
        prov_path = PROCESSED_DIR / "peru_provincias.geojson"
        dep_gj = json.loads(dep_path.read_text(encoding="utf-8"))
        prov_gj = json.loads(prov_path.read_text(encoding="utf-8"))
        assert len(dep_gj["features"]) == 25
        assert len(prov_gj["features"]) >= 195

