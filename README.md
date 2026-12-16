# nino-radar-peru
Radar de impacto de El Niño por región del Perú: aprendizaje no supervisado con despliegue y CI/CD automatizados.

## Recorrido de la segunda unidad

1. [Informe técnico y guion de exposición de 23 minutos](docs/SEGUNDA_UNIDAD.md)
2. [Dataset y catálogo de variables](docs/DATA_CATALOG.md)
3. [Entrenamiento territorial](src/nino_radar/pipelines/train.py), [algoritmos](src/nino_radar/models/) y [configuración](configs/training.yaml)
4. [Métricas](src/nino_radar/metrics/) y [selección](src/nino_radar/selection/)
5. [Versión activa](reports/active.json), [modelos para la exposición](models/distribution/) y [mantenimiento e integración continua](maintenance/README.md)

### Estructura del repositorio

| Carpeta | Qué contiene |
|---|---|
| `configs/` | Fuentes, cobertura territorial, cortes temporales e hiperparámetros. |
| `data/` | Históricos y catálogos en `processed/`. La ingesta guarda las descargas locales en `raw/`. |
| `src/nino_radar/` | Código Python. `data/` prepara las series, `pipelines/` coordina el entrenamiento y `api/` sirve los resultados. |
| `models/` | Estimadores guardados. `distribution/` conserva los paquetes de la exposición, `runs/` las ejecuciones locales y `anomaly/` el detector de referencia usado por el monitor. El código de los algoritmos está en `src/nino_radar/models/`. |
| `reports/` | Predicciones y métricas que consume la aplicación. `active.json` elige una versión de `territorial/`. Los informes regionales históricos alimentan los gráficos de referencia. |
| `web/` | Mapa, tablero y pantalla de evaluación en el navegador. |
| `tests/` | Pruebas de datos, modelos, contratos y API. |
| `maintenance/` y `.github/workflows/` | Comandos de operación y flujos que GitHub Actions ejecuta. |
| `docs/` | Catálogo de datos e informe técnico con el recorrido de exposición. |

En la raíz, `pyproject.toml` configura el paquete y las herramientas de desarrollo, `requirements.txt` fija las dependencias y `Dockerfile` y `render.yaml` describen el despliegue.

Con Python 3.12, instalar y arrancar desde la raíz:

```bash
python -m pip install -r requirements.txt
python -m pip install -e .
uvicorn nino_radar.api.app:app --port 8000
```

Abrir el [radar local](http://localhost:8000/) y elegir **Model evaluation** para comparar candidatos, inspeccionar una provincia y comprobar su versión. La aplicación incluye predicciones verificadas. Para reproducir el entrenamiento completo ejecutar `python -m nino_radar.pipelines.train`.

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

## API REST e Interfaz Web (en inglés + selector ES/EN)

Arranque local:

```bash
uvicorn nino_radar.api.app:app --host 0.0.0.0 --port 8000 --reload
```

Abrir `http://localhost:8000` para ver el dashboard interactivo (en inglés por defecto, con botón `EN / ES`).

### Endpoints (`GET`)

| Ruta | Descripción |
|---|---|
| `/` | Interfaz web interactiva (`web/index.html`) |
| `/health` | Health check para Render / Docker (`200 OK`) |
| `/api/status` | Disponibilidad de artefactos, cobertura temporal, estado `stub` / `demo_mode` y resumen de drift |
| `/api/clusters` | Regímenes climáticos y PCA 2D (`reports/clusters.json`; devuelve `503` si falta) |
| `/api/anomalies` | Anomalías Isolation Forest, baselines, ENSO lift y drift (`reports/anomalies.json`; filtro opcional `?region=Piura`) |
| `/api/anomalies/extra` | Métricas adicionales de sensibilidad, lift costero y control de calidad |
| `/api/drift` | Serie mensual de drift y PSI (`reports/drift_timeline.json`) |
| `/api/enso` | Último valor de Niño 3.4, fase ENSO, ONI, Niño 1+2, SOI, MEI.v2 y serie histórica (`?start_year=2000`) |
| `/api/regions` | Catálogo de 25 regiones enriquecido con cluster y anomalía reciente |
| `/api/regions/{region_code}/series` | Serie climática mensual o diaria de una región (`?freq=monthly\|daily&start_date=2018-01-01`) |
| `/api/provinces` | Resumen reciente de las 195 provincias (`?region_code=PE-PUN&window_days=30`) |
| `/api/geojson/departamentos` | Polígonos oficiales de las 25 regiones |
| `/api/geojson/provincias` | Polígonos oficiales de las 195 provincias |

## Integración Continua (`.github/workflows/ci.yml`)

- Ejecuta **Ruff**, **pytest** completo (datos, modelos, API y contratos) y **Docker build** (cuando `Dockerfile` existe).
- En `main`, exige `REQUIRE_REAL=1` en `tests/test_contracts.py` para bloquear reportes `stub: true`.
