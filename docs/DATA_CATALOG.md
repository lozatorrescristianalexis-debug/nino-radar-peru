# Catálogo de Datos y Guía de Uso (`nino-radar-peru`)

Este documento describe todos los datasets limpios disponibles en `data/processed/`, sus fuentes, columnas, convenciones temporales y cómo pueden aprovecharlos los módulos de **A** (climatología, clustering, PCA), **B** (detección de anomalías, ENSO lift, drift) y **C** (API, mapa interactivo y CI).

---

## 1. Resumen de fuentes e inventario

El pipeline reproducible ([`src/nino_radar/data/pipeline.py`](../src/nino_radar/data/pipeline.py)) combina cuatro fuentes complementarias:

1. **Open-Meteo ERA5 (`models=era5`) — 195 provincias del Perú (`1982-01-01` a `2026-12-06`)**: series diarias de temperatura y precipitación importadas desde el proyecto base (`lenguajes`), 100% reanálisis congelado sin mezclar streams operacionales. Las 25 series regionales se construyen como **agregación espacial de todas las provincias de cada departamento**, evitando el sesgo de tomar un único punto en la capital.
2. **Open-Meteo ERA5-Land / Seamless (`models=era5_seamless`) — Humedad del suelo (`soil_moisture_0_to_7cm_mean`, `1982-01-01` a `2026-12-06`)**: descargada para las **195 provincias** fijando explícitamente `era5_seamless` (`ERA5-Land` 9 km en tierra + respaldo `ERA5` en costa, **sin** `ecmwf_ifs`), y agregada espacialmente a las 25 regiones con total coherencia frente a temperatura y precipitación. Esto elimina el salto de ECMWF IFS Cycle 49r1 del `2024-11-12` (validado automáticamente en `tests/test_data.py::test_temporal_homogeneity_no_model_breaks`).
3. **NOAA CPC & NOAA PSL (`1982-01` a `2026-11`)**: índices oceánicos y atmosféricos oficiales (**Niño 3.4**, **Niño 1+2**, Niño 3, Niño 4, **ONI**, **SOI** y **MEI.v2**).
4. **NASA POWER / MERRA-2 (`1982-01` a `2026-10`)**: temperatura mensual independiente para validación cruzada de los datos ERA5 (correlación $r > 0.85$).

> **Nota sobre cobertura territorial:** El Perú cuenta con **25 regiones** (24 departamentos + Provincia Constitucional del Callao) y **195 provincias** con serie histórica completa en este catálogo (sin valores faltantes ni imputaciones en variables climáticas). El archivo `peru_provincias.geojson` contiene 197 polígonos (incluye geometrías auxiliares/insulares); el enlace seguro es mediante el código UBIGEO de 4 dígitos `ubigeo_prov == FIRST_IDPR`.

### Inventario en `data/processed/` (~140 MB en total)

| Archivo | Granularidad | Rango temporal | Filas | Tamaño | Nulos |
|---|---|---|---:|---:|---|
| `climate_regions_daily.csv.gz` | 25 regiones (diario) | `1982-01-01` – `2026-12-06` | 410,275 | 8.2 MB | 0 |
| `climate_regions_monthly.csv` | 25 regiones (mensual + ENSO) | `1982-01` – `2026-11` | 13,475 | 1.8 MB | solo `oni` en `2026-11` |
| `provinces_daily/PE-*.csv` | **195 provincias** (diario completo, 25 CSV) | `1982-01-01` – `2026-12-06` | 3,200,145 | 123 MB (0.7–13 MB c/u) | 0 |
| `climate_provinces_monthly.csv.gz` | **195 provincias** (mensual) | `1982-01` – `2026-11` | 105,105 | 1.8 MB | 0 |
| `climate_provinces_daily_recent.csv.gz` | **195 provincias** (diario holdout) | `2024-07-01` – `2026-12-06` | 173,355 | 2.0 MB | 0 |
| `enso_indices_monthly.csv` | Índices ENSO (mensual) | `1982-01` – `2026-11` | 539 | 64 KB | solo `oni` en `2026-11` |
| `climate_regions_nasa_monthly.csv` | 25 regiones (NASA POWER) | `1982-01` – `2026-10` | 13,450 | 703 KB | 0 |
| `regions_metadata.csv` | Catálogo de regiones | — | 25 | 1.7 KB | 0 |
| `provinces_metadata.csv` | Catálogo de provincias | — | 195 | 13 KB | 0 |
| `peru_departamentos.geojson` | Polígonos departamentales | — | 25 | 144 KB | — |
| `peru_provincias.geojson` | Polígonos provinciales | — | 197 | 806 KB | — |
| `data_manifest.json` | Auditoría y checksums SHA-256 | — | — | 6 KB | — |

### Ventanas temporales estándar (`configs/data_sources.yaml`)

- **Histórico completo**: `1982-01-01` a `2026-12-06` (incluye los super El Niño 1982–83, 1997–98, Costero 2017, 2023–24 y 2026).
- **Climatología de referencia (OMM)**: `1991-01-01` a `2020-12-31`.
- **Entrenamiento (fit)**: `2000-01-01` a `2024-06-30`.
- **Evaluación / holdout**: `2024-07-01` a `2026-12-06`.

---

## 2. Diccionario de columnas por archivo

### 2.1 `climate_regions_daily.csv.gz` (25 regiones, diario)

| Columna | Tipo | Unidad | Descripción |
|---|---|---|---|
| `date` | date | `YYYY-MM-DD` | Fecha calendario continua (`1982-01-01`..`2026-12-06`) |
| `year`, `month`, `dayofyear` | int | — | Año, mes (`1..12`) y día del año (`1..366`) para climatología |
| `region_code` | str | ISO-3166-2 | Código regional (`PE-AMA`..`PE-UCA`) |
| `region` | str | — | Nombre oficial (`Piura`, `Puno`, `Áncash`, etc.) |
| `tmean`, `tmax`, `tmin` | float | °C | Temperatura media, máxima y mínima promedio entre las provincias de la región |
| `temp_range` | float | °C | Amplitud térmica diaria (`tmax - tmin`), sensible a nubosidad y heladas |
| `precip` | float | mm/día | Precipitación diaria promedio departamental |
| `precip_7d` | float | mm/7d | Acumulado móvil de lluvia de los últimos 7 días (feature clave en `anomalies.json`) |
| `precip_max_prov` | float | mm/día | Precipitación máxima registrada ese día en la provincia más lluviosa del departamento |
| `soil_moisture` | float | m³/m³ | Humedad volumétrica superficial del suelo (`0–7 cm`, rango `[0, 1]`) |
| `n_provinces` | int | — | Cantidad de provincias promediadas en la región (`1` en Callao hasta `20` en Áncash) |

### 2.2 `climate_regions_monthly.csv` (25 regiones, mensual + ENSO)

Solo incluye meses completos (`days_count >= 28`, hasta `2026-11`) para evitar sesgos en acumulados mensuales:

| Columna | Tipo | Unidad | Descripción |
|---|---|---|---|
| `date`, `year`, `month` | date/int | — | Primer día del mes (`YYYY-MM-01`), año y mes |
| `region_code`, `region` | str | — | Identificador y nombre de la región |
| `tmean`, `tmax`, `tmin`, `temp_range` | float | °C | Promedios mensuales de temperatura y amplitud térmica |
| `precip_sum` | float | mm/mes | Lluvia total acumulada en el mes |
| `precip_max_day` | float | mm/día | Día más lluvioso del mes (promedio regional) |
| `precip_max_prov` | float | mm/día | Pico máximo diario provincial registrado en el mes |
| `rainy_days` | int | días | Número de días del mes con `precip >= 1.0 mm` |
| `soil_moisture` | float | m³/m³ | Humedad media mensual del suelo (`0–7 cm`) |
| `days_count` | int | días | Días válidos agregados (`28..31`) |
| `nino34_anom`, `oni`, `nino12_anom`, `icen_approx`, `soi`, `mei_v2` | float | °C / std | Índices ENSO del mes correspondiente (unidos desde `enso_indices_monthly.csv`) |
| `enso_phase`, `is_el_nino_month`, `coastal_phase` | str/bool | — | Clasificación de fase ENSO global y costera |

### 2.3 `climate_provinces_monthly.csv.gz` (**195 provincias**, mensual histórico)

| Columna | Tipo | Unidad | Descripción |
|---|---|---|---|
| `date`, `year`, `month` | date/int | — | Mes completo (`1982-01`..`2026-11`) |
| `province_code` | str | — | Código interno (`PROV-0101`..`PROV-2504`) |
| `ubigeo_prov` | str | 4 dígitos | Código UBIGEO provincial (`0101`..`2504`), clave exacta para `peru_provincias.geojson` (`FIRST_IDPR`) |
| `province` | str | — | Nombre de la provincia (ej. `Puno`, `San Román`, `Carabaya`, `Talara`, `Morropón`) |
| `region_code`, `region` | str | — | Departamento al que pertenece |
| `tmean`, `tmax`, `tmin` | float | °C | Promedios mensuales provinciales |
| `precip_sum` | float | mm/mes | Lluvia mensual acumulada |
| `precip_max_day` | float | mm/día | Lluvia máxima diaria del mes (captura eventos extremos/huaicos) |
| `rainy_days` | int | días | Días del mes con `precip >= 1.0 mm` |
| `soil_moisture` | float | m³/m³ | Humedad volumétrica superficial media mensual (`0–7 cm`, `era5_seamless`) |
| `days_count` | int | días | Días agregados (`28..31`) |

### 2.4 `provinces_daily/PE-*.csv` (**195 provincias**, diario completo 1982–2026)

Particionado en **25 archivos CSV sin comprimir por departamento** (`PE-AMA.csv`..`PE-UCA.csv`) para inspección directa y carga ultrarrápida (~0.05 s por región, ~1 s nacional completo):

- Columnas almacenadas (formato compacto sin redundancia): `date`, `ubigeo_prov`, `tmean`, `tmax`, `tmin`, `precip`, `soil_moisture`.
- Al cargar con `load_provinces_daily(with_features=True, with_metadata=True)` se agregan automáticamente `temp_range`, `precip_7d`, `province_code`, `province`, `region_code`, `region` y `macroregion`.

### 2.5 `climate_provinces_daily_recent.csv.gz` (**195 provincias**, diario holdout)

Cubre del `2024-07-01` al `2026-12-06` con `precip_7d` calculada antes del corte para que el primer día del holdout tenga ventana completa:

- Columnas: `date`, `province_code`, `province`, `region_code`, `region`, `tmean`, `tmax`, `tmin`, `temp_range`, `precip`, `precip_7d`, `soil_moisture`.

### 2.6 `enso_indices_monthly.csv` (NOAA CPC + NOAA PSL)

| Columna | Tipo | Unidad | Descripción |
|---|---|---|---|
| `date`, `year`, `month` | date/int | — | Mes (`1982-01`..`2026-11`) |
| `nino34_sst`, `nino34_anom` | float | °C | Temperatura superficial del mar y anomalía en región **Niño 3.4** |
| `nino34_anom_3m` | float | °C | Media móvil centrada de 3 meses de `nino34_anom` |
| `oni` | float | °C | **Oceanic Niño Index** oficial de NOAA CPC (media trimestral ERSST.v5; `NaN` únicamente en el último mes aún no publicado por rezago trimestral) |
| `nino12_sst`, `nino12_anom` | float | °C | SST y anomalía en **Niño 1+2** (frente a la costa peruana — clave para El Niño Costero) |
| `icen_approx` | float | °C | Media móvil trimestral de `nino12_anom` (aproximación al Índice Costero El Niño de ENFEN/IGP) |
| `nino3_sst`, `nino3_anom`, `nino4_sst`, `nino4_anom` | float | °C | Regiones Niño 3 y Niño 4 (permite distinguir El Niño del Pacífico Este vs Central/Modoki) |
| `soi` | float | std | **Southern Oscillation Index** estandarizado (Tahití − Darwin; valores negativos indican acoplamiento atmosférico de El Niño) |
| `mei_v2` | float | std | **Multivariate ENSO Index v2** (NOAA PSL; combina SST, presión, vientos y OLR) |
| `enso_phase` | str | — | `el_nino`, `la_nina` o `neutral` (regla oficial NOAA: $\ge 5$ trimestres consecutivos con $|\text{ONI}| \ge 0.5$) |
| `is_el_nino_month` | bool | — | `True` si `enso_phase == "el_nino"` (listo para calcular `enso_lift`) |
| `coastal_phase`, `is_coastal_el_nino` | str/bool | — | `el_nino_costero` ($\ge 3$ meses con `icen_approx >= +0.4`), `la_nina_costera` (`<= -1.0`) o `neutral` |

### 2.7 `climate_regions_nasa_monthly.csv` (Validación cruzada)

- Columnas: `date`, `year`, `month`, `region_code`, `region`, `tmean_nasa`, `tmax_nasa`, `tmin_nasa`, `days_count`.
- Fuente independiente satelital/reanálisis NASA POWER (MERRA-2), limpia de valores centinela `-999`.

### 2.8 Catálogos y GeoJSON

- `regions_metadata.csv`: `region_code`, `ubigeo_dep` (enlaza con `FIRST_IDDP` en `peru_departamentos.geojson`), `region`, `nombdep`, `capital`, `macroregion` (`Costa`, `Sierra`, `Selva`), `lat`, `lon`, `area_km2`.
- `provinces_metadata.csv`: `province_code`, `ubigeo_prov` (enlaza con `FIRST_IDPR` en `peru_provincias.geojson`), `province`, `region_code`, `region`, `macroregion`, `lat`, `lon`.

---

## 3. Cómo aprovechar estos datos (especialmente las 195 provincias)

### Para A — Climatología, Perfiles, Clustering y PCA

1. **Climatología base (`climatology.py`)**: usar `load_regions_daily()` en la ventana OMM `1991-01-01`–`2020-12-31` para calcular media y desviación estándar (o mediana/IQR) por `(region_code, dayofyear)` de `tmean`, `tmax`, `tmin`, `precip_7d` y `soil_moisture`.
2. **Por qué usar las 195 provincias en Clustering y PCA**:
   - Con solo 25 departamentos el espacio muestral es muy pequeño ($n = 25$) y departamentos heterogéneos mezclan climas opuestos (p. ej. **Puno** tiene provincias altiplánicas frías/secas y **Carabaya/Sandia** en selva alta lluviosa; **Piura** mezcla costa árida con sierra húmeda; **Áncash**, **Cusco** y **La Libertad** abarcan costa/sierra/selva).
   - Con **`climate_provinces_monthly.csv.gz` ($n = 195$ provincias × 539 meses)** puedes construir perfiles climáticos y de sensibilidad a El Niño (correlación de anomalías con `nino34_anom` y `nino12_anom`, estacionalidad, `precip_max_day`, `rainy_days`, amplitud térmica) y aplicar **PCA + K-Means / HDBSCAN / Clustering Jerárquico** con resultados mucho más estables, evaluables con Silhouette / Davies-Bouldin y comparables contra `macroregion`.
   - Además puedes mantener ambos niveles: clusters de **25 regiones** (para el resumen ejecutivo) y sub-regímenes de **195 provincias** (para el mapa detallado).

### Para B — Isolation Forest, Anomalías, ENSO Lift y Drift

1. **Detección de anomalías diarias (regiones)**: usar `load_regions_daily(start_date="2000-01-01")`, estandarizar contra la climatología de A (`z_precip_7d`, `z_tmax`, `z_soil_moisture`, y opcionalmente `z_precip_max_prov` y `z_temp_range`), entrenar Isolation Forest en `2000-01-01`..`2024-06-30` y evaluar en `2024-07-01`..`2026-12-06`.
2. **Detección de picos localizados**: la columna `precip_max_prov` en `climate_regions_daily` permite detectar lluvias extremas concentradas en 1 o 2 provincias que se diluirían al promediar todo el departamento.
3. **ENSO Lift doble (Global vs Costero)**: cruzar las anomalías con `load_enso_indices()` usando tanto `is_el_nino_month` (ONI / Niño 3.4) como `is_coastal_el_nino` (Niño 1+2 / `icen_approx`). En el Perú, eventos como **2017** y **2026** muestran un contraste enorme entre el Pacífico Central y la costa norte.
4. **Drill-down de alertas en 195 provincias**: usar `load_provinces_daily_recent()` (`2024-07-01`..`2026-12-06`) junto con climatologías mensuales de `load_provinces_monthly()` para identificar **qué provincias exactas** dispararon la alerta regional en los últimos 30 días de drift.
5. **Validación de calidad**: `load_nasa_power_monthly()` sirve como control independiente para demostrar que las anomalías térmicas detectadas en ERA5 no son artefactos de una sola fuente.

### Para C — API, Interfaz Web y CI

1. **Mapa coroplético interactivo en 2 niveles**:
   - Vista nacional: `peru_departamentos.geojson` unido por `FIRST_IDDP == ubigeo_dep`.
   - Al hacer clic en un departamento (zoom/drill-down): `peru_provincias.geojson` unido por `FIRST_IDPR == ubigeo_prov`, mostrando las 195 provincias con su anomalía reciente o cluster climático.
2. **Panel ENSO enriquecido**: graficar en paralelo `nino34_anom`/`oni`, `nino12_anom` (alerta costera), `soi` y `mei_v2` desde `enso_indices_monthly.csv`.
3. **Pruebas automáticas en CI**: `pytest tests/test_data.py` verifica integridad, rangos físicos, cobertura de 25 regiones + 195 provincias, correlación con NASA POWER y vigencia de `data_manifest.json` en menos de 2 segundos.

---

## 4. Notas preventivas de modelado (auditoría de calidad)

1. **`std` muy pequeño en zonas áridas (clave para `climatology.py` y z-scores)**: en época seca, regiones costeras/áridas (Piura, Lambayeque, Lima, Callao, Ica, Tacna, Moquegua) presentan desviaciones estándar diarias muy pequeñas en `soil_moisture` (`< 0.005`) y `precip_7d` (`< 0.1 mm` en Ica). Conviene calcular la climatología con ventana suavizada (`±7` a `±15` días alrededor de `dayofyear`) y aplicar un piso mínimo de escala (`std_floor`, p. ej. `>= 0.01` para `soil_moisture` y `>= 1.0 mm` para `precip_7d`, o `log1p(precip_7d)` + recorte de z-scores).
2. **Media departamental vs punto capital (NASA POWER)**: en `climate_regions_daily`, temperatura, precipitación y `soil_moisture` promedian **todas las provincias** de la región, mientras `climate_regions_nasa_monthly.csv` está en el punto de la capital (50 km). Comparar siempre **anomalías** y no niveles absolutos entre ERA5 departamental y NASA POWER.
3. **Join seguro en `peru_provincias.geojson`**: existen 197 polígonos para los 195 `ubigeo_prov` únicos (2 provincias con polígonos divididos). Unir siempre mediante diccionario por `FIRST_IDPR == ubigeo_prov`.

---

## 5. Ejemplo rápido de carga

```python
from nino_radar.data import (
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

# Series diarias regionales (entrenamiento + holdout)
daily = load_regions_daily(start_date="2000-01-01")

# 195 provincias diarias completas (1982-2026) o filtradas por departamento
prov_daily_puno = load_provinces_daily(
    region="Puno", start_date="2000-01-01", with_features=True, with_metadata=True
)
prov_daily_all = load_provinces_daily(start_date="2000-01-01")

# 195 provincias mensuales para clustering / PCA de alta resolución
prov_monthly = load_provinces_monthly()

# Índices ENSO (Niño 3.4, Niño 1+2, ONI, SOI, MEI.v2)
enso = load_enso_indices()
```

