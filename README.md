# Niño Radar Perú

Radar de impacto de El Niño por región y provincia del Perú. Aprendizaje **no supervisado** con despliegue y CI/CD automatizados.

[![CI](https://github.com/lozatorrescristianalexis-debug/nino-radar-peru/actions/workflows/ci.yml/badge.svg)](https://github.com/lozatorrescristianalexis-debug/nino-radar-peru/actions/workflows/ci.yml)
[![CD](https://github.com/lozatorrescristianalexis-debug/nino-radar-peru/actions/workflows/cd.yml/badge.svg)](https://github.com/lozatorrescristianalexis-debug/nino-radar-peru/actions/workflows/cd.yml)
[![Reentrenamiento](https://github.com/lozatorrescristianalexis-debug/nino-radar-peru/actions/workflows/retrain.yml/badge.svg)](https://github.com/lozatorrescristianalexis-debug/nino-radar-peru/actions/workflows/retrain.yml)
[![Monitoreo](https://github.com/lozatorrescristianalexis-debug/nino-radar-peru/actions/workflows/monitoring.yml/badge.svg)](https://github.com/lozatorrescristianalexis-debug/nino-radar-peru/actions/workflows/monitoring.yml)

> **Es una herramienta de monitoreo, no un pronóstico.** La aplicación compara el clima observado con la normalidad histórica de cada territorio. No predice cuándo ni dónde ocurrirá un evento.

| | Enlace |
|---|---|
| **Aplicación en producción** | https://nino-radar-peru.onrender.com |
| **Documentación de la API (Swagger)** | https://nino-radar-peru.onrender.com/docs |
| **Estado del servicio** | https://nino-radar-peru.onrender.com/health |
| **Informe técnico y guion de exposición (23 min)** | [`docs/SEGUNDA_UNIDAD.md`](docs/SEGUNDA_UNIDAD.md) |
| **Manual de mantenimiento e integración continua** | [`maintenance/README.md`](maintenance/README.md) |
| **Catálogo de datos** | [`docs/DATA_CATALOG.md`](docs/DATA_CATALOG.md) |
| **Video de la exposición** | PENDIENTE: agregar la URL después de la grabación |

> El servicio usa el plan gratuito de Render: si lleva un rato sin visitas, la primera carga puede tardar cerca de un minuto en despertar.

**English summary.** Niño Radar Perú is a monitoring dashboard for the 2026–2027 El Niño event. It fits unsupervised models (clustering, PCA and anomaly detectors) on climate data up to June 2024, so the current event is out of sample. Every one of the 25 regions and 195 provinces has its own detectors, a metric-based selector picks the active model, and GitHub Actions retrains, monitors and redeploys the app on Render. The interface is in English by default, with an EN / ES switch.

---

## 1. Qué hace la aplicación

- **Regímenes climáticos:** agrupa las 25 regiones y las 195 provincias según cómo se comportan su lluvia, su temperatura y la humedad del suelo (K-Means, jerárquico, DBSCAN y PCA).
- **Anomalías por territorio:** cada región y cada provincia tiene su propio detector (KNN e Isolation Forest). Un selector por métricas elige el ganador de cada territorio y fija su umbral.
- **Drift:** compara los últimos 30 días observados con la referencia histórica (tasa de anomalías y PSI) y avisa cuando el clima reciente se sale de lo aprendido. En un evento tan fuerte es esperable que la alerta esté activa: es el radar funcionando.
- **ENSO:** muestra Niño 3.4, Niño 1+2, ONI, SOI y MEI.v2, y el *lift* descriptivo de anomalías en meses de El Niño.
- **Evaluación de modelos:** una pantalla permite elegir un territorio y ver sus candidatos, sus métricas, el modelo activo y el umbral que produjo la alerta.

### Recorrido de 2 minutos (demo)

1. Abrir la aplicación y revisar la insignia ENSO y las cuatro tarjetas de resumen.
2. En el mapa, alternar entre *Climate Regimes*, *Anomaly Rate*, *Recent Score* y *195 Provinces (30d Rain)*.
3. Elegir una región en el panel derecho y revisar su cluster, su tasa en el holdout y su puntaje reciente.
4. Abrir **Model evaluation**, seleccionar una provincia (por ejemplo, Piura · `PROV-2001`) y comparar los cuatro candidatos, su métrica, el ganador y el umbral.
5. Revisar la tarjeta de drift: tasa de anomalías, PSI y fecha de la ventana.

---

## 2. Arquitectura

```mermaid
flowchart LR
    A["Fuentes<br/>Open-Meteo ERA5 / ERA5-Land<br/>NOAA CPC y PSL<br/>NASA POWER"] --> B["data/<br/>ingesta y validación"]
    B --> C["Características<br/>climatología y anomalías"]
    C --> D["models/<br/>K-Means, jerárquico, DBSCAN, PCA<br/>KNN e Isolation Forest"]
    D --> E["metrics/<br/>silhouette, Davies-Bouldin,<br/>Calinski-Harabasz, estabilidad"]
    E --> F["selection/<br/>ganador y umbral<br/>por territorio"]
    F --> G["reports/active.json<br/>versión activa"]
    G --> H["api/<br/>FastAPI"]
    H --> I["web/<br/>mapa y tablero EN/ES"]
    J["GitHub Actions<br/>CI · CD · retrain · monitoring"] -.-> D
    J -.-> K["Render<br/>Docker"]
    K --> H
```

El flujo del código sigue el orden de la exposición: **datos → validación → características → modelos → métricas → selección → versión activa → inferencia → mantenimiento**.

---

## 3. Modelos, entrenamiento y selección

| Familia | Algoritmos | Qué responde | Nivel |
|---|---|---|---|
| Perfiles de comportamiento | K-Means, clustering jerárquico, DBSCAN, PCA | ¿Qué territorios responden de forma parecida? | Regional y provincial, cada uno con su propio PCA |
| Detección de anomalías | KNN e Isolation Forest | ¿El clima reciente es atípico para este territorio? | Un detector local por cada una de las 25 regiones y las 195 provincias |

**Reglas de diseño**

- **Sin fuga de información:** todo se ajusta con datos del 2000-01-01 al 2024-06-30. El holdout empieza el 2024-07-01, de modo que el evento de 2026 queda fuera de muestra.
- **Sin etiquetas:** no hay variable objetivo. Los modelos se evalúan con métricas internas (silhouette, Davies-Bouldin, Calinski-Harabasz, estabilidad) y con comprobaciones descriptivas contra ENSO.
- **Selección por métricas:** el selector compara los candidatos de cada territorio con las mismas reglas y registra el ganador, su umbral y su versión.
- **Hiperparámetros** y cortes temporales: [`configs/training.yaml`](configs/training.yaml).
- **Versionado:** cada entrenamiento escribe en un directorio nuevo. Un fallo de cobertura o de reproducción impide cambiar el puntero [`reports/active.json`](reports/active.json).

### Resultados de la versión incluida

Cifras que muestra la aplicación al momento de redactar este documento. Cambian con cada reentrenamiento; la fuente es la versión activa.

| Indicador | Valor |
|---|---|
| Niño 3.4 (noviembre de 2026) | +3,20 °C |
| Tasa de anomalías en el holdout | 6,5 % |
| Lift de El Niño (descriptivo, no causal) | 4,71× |
| Drift (ventana de 30 días al 2026-12-06) | Alerta activa: tasa 45,5 % frente a 2,0 % nominal, PSI = 4,33 |
| Cobertura | 25 regiones y 195 provincias, 1982-01-01 a 2026-12-06 |
| Algoritmo de perfiles elegido | DBSCAN (regiones) y K-Means (provincias) |
| Regímenes regionales | Amazonía (5), Costa (7) y Sierra (13); PCA 2D con 90,7 % de la varianza |

---

## 4. Estructura del repositorio

```text
nino-radar-peru/
├── configs/          fuentes, cobertura territorial, cortes temporales e hiperparámetros
├── data/processed/   históricos y catálogos (ver sección 5)
├── src/nino_radar/
│   ├── data/         ingesta, carga y validación de las series
│   ├── models/       código de los algoritmos
│   ├── metrics/      métricas de evaluación
│   ├── selection/    selector de modelos
│   ├── pipelines/    entrenamiento unificado (train.py)
│   ├── anomaly/      detector de referencia y drift
│   └── api/          servicio FastAPI
├── models/
│   ├── distribution/ paquetes de la versión de la exposición
│   ├── runs/         ejecuciones de entrenamiento
│   └── anomaly/      detector de referencia usado por el monitor
├── reports/          resultados que consume la aplicación; active.json elige la versión
├── web/              mapa, tablero y pantalla de evaluación
├── tests/            pruebas de datos, modelos, contratos y API
├── maintenance/      comandos de operación (release.py, smoke.py) y manual
├── .github/workflows/  ci.yml, cd.yml, retrain.yml, monitoring.yml
├── docs/             informe técnico y catálogo de datos
├── Dockerfile · render.yaml · pyproject.toml · requirements.txt
```

| Carpeta | Para qué sirve |
|---|---|
| `src/nino_radar/models/` | **Código** de los algoritmos. No contiene resultados. |
| `models/` | **Estimadores guardados** (resultado de entrenar). |
| `reports/` | **Resultados** que muestra la aplicación: métricas, perfiles, predicciones y la versión activa. |
| `maintenance/` | Todo lo operativo: verificar, activar una versión, comprobar un servicio. |

---

## 5. Datos

Detalle de columnas y guía de uso: [`docs/DATA_CATALOG.md`](docs/DATA_CATALOG.md).

Se generan de forma reproducible con `python -m nino_radar.data.pipeline` a partir de Open-Meteo ERA5 / ERA5-Land (temperatura, precipitación y humedad del suelo `soil_moisture` para 195 provincias, agregadas también a 25 regiones), NOAA CPC / PSL (Niño 3.4, Niño 1+2, ONI, SOI, MEI.v2) y NASA POWER (validación cruzada).

| Archivo (`data/processed/`) | Granularidad | Rango | Filas | Uso |
|---|---|---|---:|---|
| `climate_regions_daily.csv.gz` | 25 regiones, diario | 1982-01-01 a 2026-12-06 | 410.275 | Climatología, anomalías, detectores y drift |
| `climate_regions_monthly.csv` | 25 regiones, mensual + ENSO | 1982-01 a 2026-11 | 13.475 | Perfiles, clustering y PCA |
| `provinces_daily/PE-*.csv` | 195 provincias, diario (25 CSV) | 1982-01-01 a 2026-12-06 | 3.200.145 | Entrenamiento diario provincial |
| `climate_provinces_monthly.csv.gz` | 195 provincias, mensual | 1982-01 a 2026-11 | 105.105 | Análisis subregional |
| `climate_provinces_daily_recent.csv.gz` | 195 provincias, diario (holdout) | 2024-07-01 a 2026-12-06 | 173.355 | Monitoreo reciente |
| `enso_indices_monthly.csv` | Pacífico, mensual | 1982-01 a 2026-11 | 539 | Lift ENSO y fases oficiales |
| `climate_regions_nasa_monthly.csv` | 25 regiones (NASA POWER) | 1982-01 a 2026-10 | 13.450 | Validación cruzada independiente |
| `regions_metadata.csv` · `provinces_metadata.csv` | Catálogos UBIGEO | n. a. | 25 · 195 | Coordenadas, macrorregiones y claves |
| `peru_departamentos.geojson` · `peru_provincias.geojson` | Polígonos | n. a. | 25 · 197 | Mapas |

```python
from nino_radar.data import (
    load_regions_daily, load_provinces_daily, load_provinces_daily_recent,
    load_enso_indices, load_regions_metadata,
)

df_diario = load_regions_daily(start_date="2000-01-01")
df_puno = load_provinces_daily(region="Puno", start_date="2000-01-01", with_features=True)
df_enso = load_enso_indices()
```

---

## 6. Instalación y ejecución

Requiere Python 3.12.

```bash
python -m pip install -r requirements.txt
python -m pip install -e .
uvicorn nino_radar.api.app:app --port 8000
```

Abrir http://localhost:8000 y elegir **Model evaluation**. El repositorio incluye una versión verificada, así que la aplicación funciona sin entrenar.

**Reproducir el entrenamiento completo**

```bash
python -m nino_radar.pipelines.train
```

**Regenerar los datos procesados**

```bash
python -m nino_radar.data.pipeline
```

**Pruebas y estilo**

```bash
pytest -v
ruff check src tests
```

**Docker**

```bash
docker build -t nino-radar-peru .
docker run --rm -p 8000:8000 -e PORT=8000 nino-radar-peru
```

---

## 7. API REST e interfaz web

La interfaz está en inglés por defecto, con el botón `EN / ES`. La lista completa y los esquemas están en `/docs` (Swagger).

| Ruta (`GET`) | Descripción |
|---|---|
| `/` | Interfaz web (`web/index.html`) |
| `/health` | Estado del servicio para Render y Docker |
| `/api/status` | Artefactos disponibles, cobertura temporal y resumen de drift |
| `/api/clusters` | Regímenes climáticos y PCA 2D (`503` si falta el reporte) |
| `/api/anomalies` | Anomalías, contrastes, lift ENSO y drift (`?region=Piura`) |
| `/api/anomalies/extra` | Sensibilidad, lift costero y control de calidad |
| `/api/drift` | Serie mensual de drift y PSI |
| `/api/enso` | Niño 3.4, fase ENSO, ONI, SOI, MEI.v2 y serie histórica (`?start_year=2000`) |
| `/api/regions` | Catálogo de 25 regiones con cluster y anomalía reciente |
| `/api/regions/{region_code}/series` | Serie climática de una región (`?freq=monthly\|daily&start_date=2018-01-01`) |
| `/api/provinces` | Resumen reciente de las 195 provincias (`?region_code=PE-PUN&window_days=30`) |
| `/api/geojson/departamentos` · `/api/geojson/provincias` | Polígonos oficiales |

---

## 8. MLOps: mantenimiento e integración continua

Manual completo, con comandos: [`maintenance/README.md`](maintenance/README.md).

| Operación | Qué hace | Automatización |
|---|---|---|
| Integrar cambios | Ruff, pruebas de datos, modelos y API, importación ASGI y construcción de la imagen Docker. En `main` rechaza reportes marcados `stub: true` | [`ci.yml`](.github/workflows/ci.yml) en cada PR a `main` |
| Reentrenar | Datos procesados, candidatos, comparación, comprobación de cobertura y reproducción, y promoción atómica de la versión | [`retrain.yml`](.github/workflows/retrain.yml), semanal o manual |
| Conservar y distribuir | Crea una GitHub Release `models-<versión>` con candidatos, variables y resultados, y publica el puntero activo | `retrain.yml` |
| Desplegar | Render construye el `Dockerfile` al cambiar `main` y comprueba `/health` | [`render.yaml`](render.yaml) |
| Comprobar el despliegue | Verifica versión esperada, cobertura, inferencias provinciales y página de evaluación | [`cd.yml`](.github/workflows/cd.yml) |
| Monitorear drift | Últimos 30 días frente a la referencia histórica; exporta tasa, PSI y motivos | [`monitoring.yml`](.github/workflows/monitoring.yml), conserva el JSON 30 días |

**Variable requerida en GitHub:** `APP_URL` (Settings → Secrets and variables → Actions → Variables) con la URL pública de la aplicación.

### Pruebas de funcionamiento del mantenimiento

| # | Prueba | Cómo se ejecuta | Evidencia |
|---|---|---|---|
| 1 | Un push dispara la integración continua | Abrir un PR a `main` y revisar **Actions → CI** | Ejecución verde (Ruff, pytest, Docker build) |
| 2 | Un test fallido bloquea el merge | Un `assert False` temporal en una rama de prueba | Ejecución roja y botón de merge bloqueado |
| 3 | Reentrenamiento automático | **Actions → Retrain** (manual) o `python -m nino_radar.pipelines.train` | Directorio de versión nuevo y release `models-<versión>` |
| 4 | Alerta de drift | **Actions → Monitoring**, o `python -m nino_radar.anomaly.drift --output reports/drift.json` | JSON con tasa, PSI y motivos de la alerta |
| 5 | Recuperación de una versión | `python maintenance/release.py activate --version ID` | Versión anterior activa y `/api/status` coherente |

Verificar la versión servida: `python maintenance/smoke.py <URL> --version <ID>`. Un HTTP 200 aislado podría corresponder a una versión anterior.

---

## 9. Mapa de la rúbrica de la segunda unidad

| Criterio | Dónde está |
|---|---|
| Funcionamiento de la aplicación en inglés | Interfaz en inglés por defecto con `EN / ES` (`web/`) y recorrido de la sección 1 |
| Dataset, entrenamiento, características, hiperparámetros y métricas | Secciones 3 y 5, [`configs/training.yaml`](configs/training.yaml), `src/nino_radar/pipelines/train.py`, `models/`, `metrics/`, `selection/` |
| Despliegue en producción | [`Dockerfile`](Dockerfile), [`render.yaml`](render.yaml) y la aplicación en Render |
| Pipelines automatizados de mantenimiento e integración continua | `.github/workflows/` y sección 8 |
| Pruebas del mantenimiento e integración continua | Tabla de pruebas de la sección 8 |
| Informe técnico para un equipo TI | [`docs/SEGUNDA_UNIDAD.md`](docs/SEGUNDA_UNIDAD.md) y [`maintenance/README.md`](maintenance/README.md) |
| Video de la exposición | URL al inicio de este documento |

---

## 10. Límites y decisiones

- **Monitoreo, no pronóstico.** Los resultados describen el clima observado frente a su normalidad.
- **Un solo evento.** El lift de El Niño sale de un único evento (2026) y es descriptivo: no demuestra causalidad.
- **Resolución espacial.** Las regiones usan una serie por región; las provincias, una serie por provincia. No se resuelve el microclima dentro de cada una.
- **Calidad de los datos.** La serie de humedad del suelo de Lima y Callao muestra un salto de nivel en noviembre de 2024 que podría deberse a un cambio de fuente. Se interpreta con cautela y no se atribuye a El Niño.
- **Alerta de drift activa.** Con un evento extremo en curso es esperable y no significa que el modelo haya fallado: indica que la distribución reciente se salió de la referencia.
- **Licencia de datos.** La API gratuita de Open-Meteo es solo para uso no comercial. Este proyecto es académico.
- **Plan gratuito de Render.** El servicio puede dormir y tardar en responder la primera vez.

---

## 11. Equipo

| Integrante | GitHub | Responsabilidad |
|---|---|---|
| Persona A | [@Megumi-Flores](https://github.com/Megumi-Flores) | Perfiles de comportamiento, métricas, selector y registro de versiones |
| Persona B | [@lozatorrescristianalexis-debug](https://github.com/lozatorrescristianalexis-debug) | Detectores locales, drift, mantenimiento y despliegue |
| Persona C | [@RogerDevp](https://github.com/RogerDevp) | Datos y validación, API, interfaz en inglés y CI |

Proyecto de la segunda unidad del curso de Aprendizaje de Máquina, Universidad Nacional del Altiplano (UNAP).

## 12. Fuentes de datos

- Open-Meteo, API de archivo con ERA5 y ERA5-Land (datos bajo licencia CC BY 4.0): https://open-meteo.com
- NOAA Climate Prediction Center y Physical Sciences Laboratory (índices ENSO): https://www.cpc.ncep.noaa.gov y https://psl.noaa.gov
- NASA POWER (validación cruzada): https://power.larc.nasa.gov
- Límites administrativos: ver el origen en [`docs/DATA_CATALOG.md`](docs/DATA_CATALOG.md).
