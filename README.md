# nino-radar-peru
Radar de impacto de El Niño por región del Perú: aprendizaje no supervisado con despliegue y CI/CD automatizados.

## Datos procesados (`data/processed/`)

Consulta el diccionario completo de columnas y guía de uso por rol (incluyendo las 195 provincias) en [`docs/DATA_CATALOG.md`](docs/DATA_CATALOG.md).

Generados de forma reproducible mediante `python -m nino_radar.data.pipeline` a partir de Open-Meteo ERA5/ERA5-Land (195 provincias con temperatura, precipitación y humedad del suelo `soil_moisture`, agregadas también a 25 regiones), NOAA CPC/PSL (Niño 3.4, Niño 1+2, ONI, SOI, MEI.v2) y NASA POWER (validación cruzada):

| Archivo | Granularidad | Rango temporal | Filas | Uso principal |
|---|---|---|---:|---|
| `climate_regions_daily.csv.gz` | 25 regiones (diario) | `1982-01-01` – `2026-12-06` | 410,275 | Climatología (`climatology.py`), anomalías, Isolation Forest, drift (`precip_7d`, `tmax`, `soil_moisture`) |
| `climate_regions_monthly.csv` | 25 regiones (mensual + ENSO) | `1982-01` – `2026-11` | 13,475 | Perfiles regionales, clustering, PCA, dashboards |
| `provinces_daily/PE-*.csv` | **195 provincias** (diario completo, 25 CSV) | `1982-01-01` – `2026-12-06` | 3,200,145 | Entrenamiento diario provincial por región o nacional (`load_provinces_daily`) |
| `climate_provinces_monthly.csv.gz` | 195 provincias (mensual) | `1982-01` – `2026-11` | 105,105 | Análisis subregional y mapas históricos |
| `climate_provinces_daily_recent.csv.gz` | 195 provincias (diario holdout) | `2024-07-01` – `2026-12-06` | 173,355 | Monitoreo reciente y drill-down provincial |
| `enso_indices_monthly.csv` | Global/Pacífico (mensual) | `1982-01` – `2026-11` | 539 | `enso_lift`, clasificación oficial ONI (`enso_phase`) y costera (`icen_approx`) |
| `climate_regions_nasa_monthly.csv` | 25 regiones (NASA POWER) | `1982-01` – `2026-10` | 13,450 | Validación cruzada independiente (MERRA-2) |
| `regions_metadata.csv` / `provinces_metadata.csv` | Catálogos UBIGEO | — | 25 / 195 | Coordenadas, macroregiones y claves GeoJSON |
| `peru_departamentos.geojson` / `peru_provincias.geojson` | Polígonos oficiales | — | 25 / 197 | Visualización cartográfica en API/UI |

### Carga rápida en Python

```python
from nino_radar.data import (
    load_regions_daily,
    load_regions_monthly,
    load_provinces_daily,
    load_provinces_monthly,
    load_provinces_daily_recent,
    load_enso_indices,
    load_regions_metadata,
)

df_daily = load_regions_daily(start_date="2000-01-01")
df_puno_provs = load_provinces_daily(region="Puno", start_date="2000-01-01", with_features=True)
df_enso = load_enso_indices()
```

### Re-ejecutar pipeline y pruebas

```bash
python -m nino_radar.data.pipeline
pytest -v
ruff check src tests
```
