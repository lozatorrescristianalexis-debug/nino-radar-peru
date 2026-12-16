# Plan de modularización y entrenamiento territorial

La implementación y las decisiones finales se documentan en el [informe de la segunda unidad](SEGUNDA_UNIDAD.md).

Estado: propuesta de implementación basada en la revisión del repositorio del 15 de diciembre de 2026. Este documento no implica que las capacidades propuestas ya estén implementadas.

## 1. Objetivo

Organizar el proyecto para que su flujo pueda explicarse y verificarse de principio a fin:

**Datos → validación → variables → entrenamiento → métricas → selección → versiones → inferencia → API y visualización.**

Mantener la complejidad científica —climatología, ENSO, anomalías, agrupamiento, PCA, contrastes y drift— con archivos pequeños y responsabilidades claras. El entrenamiento debe abarcar regiones y provincias, con evidencia de datos usados, modelos ajustados y resultados por territorio.

Aquí «low-code por archivo» significa funciones breves, configuración declarativa y poca duplicación. No significa ocultar los cálculos ni incorporar una plataforma adicional.

## 2. Diagnóstico de la implementación actual

| Componente | Situación comprobada | Mejora necesaria |
|---|---|---|
| Estructura | Existen `data/`, `regimes/`, `anomaly/` y `api/` dentro de `src/nino_radar/`. | Conservar lo útil y separar responsabilidades mezcladas. |
| Datos | Hay cargadores y procesamiento de históricos provinciales y agregados regionales. | Hacer que ambos niveles alimenten el entrenamiento y conservar su trazabilidad. |
| Orquestación | `train_all.py` carga `load_regions_daily()` y ejecuta regímenes y anomalías regionales. | Configurar nivel territorial, tarea y alcance del ajuste. |
| Anomalías | Se ajusta un Isolation Forest compartido con las filas regionales; los resultados se resumen por región. | Distinguir un modelo compartido de modelos entrenados individualmente por territorio. |
| Provincias | `/api/provinces` agrega temperatura, precipitación y humedad recientes. | Incorporar inferencia provincial real. Actualmente ese endpoint no acredita entrenamiento provincial. |
| Clustering | Se evalúan K-Means y jerárquico para varios valores de `k`; el entrenamiento final fija K-Means y, por defecto, tres grupos. | Elegir método e hiperparámetros mediante una política reproducible. |
| KNN | `NearestNeighbors` actúa como contraste de anomalías; se prueban varios `k`, pero se usan los resultados de `k=20`. | Convertirlo en candidato persistible y seleccionable para anomalías. No es clasificación supervisada. |
| DBSCAN | No está implementado en los módulos de modelos revisados. | Añadirlo como candidato de agrupamiento y tratar explícitamente el ruido. |
| PCA | Se ajusta sobre perfiles regionales y se informa varianza explicada. | Persistirlo y habilitar perfiles provinciales; diferenciar reducción y detección. |
| Persistencia | Se escribe `models/anomaly/anomaly.joblib` en una ruta fija. El flujo de regímenes devuelve modelos, pero no los persiste. | Versionar todos los candidatos válidos y registrar cuál está activo. |
| Selección | Isolation Forest ya selecciona hiperparámetros con una medida de estabilidad. | Conservar esa lógica como punto de partida y separarla del algoritmo. |
| Climatología | Hay implementaciones distintas en `regimes/climatology.py` y `anomaly/features.py`. | Compartir infraestructura y explicitar las variantes científicas, sin sustituirlas como si fueran equivalentes. |
| Tamaño | `data/cleaning.py` tiene 717 líneas; `anomaly/train.py`, 474; `api/routes.py`, 464. | Dividir por responsabilidad, sin convertir cada función en un archivo. |

**Conclusión:** tener datos y mapas provinciales no equivale a entrenar modelos provinciales. Tampoco obtener métricas por región demuestra que exista un modelo independiente para cada región.

Alcance de esta validación: inspección estática del código, configuración y rutas de artefactos; no se ha ejecutado un nuevo entrenamiento ni certificado la calidad de los modelos existentes.

## 3. Estructura propuesta

Los nombres siguientes expresan responsabilidades. Los archivos nuevos se crean cuando se migre su funcionalidad, sin añadir módulos vacíos.

```text
nino-radar-peru/
├── configs/
│   ├── data_sources.yaml        # Fuentes y parámetros de adquisición
│   ├── regions.yaml             # Catálogo regional existente
│   ├── cutoffs.yml              # Entrenamiento, validación y prueba
│   ├── training.yaml            # Tareas, niveles, candidatos e hiperparámetros
│   └── selection.yaml           # Criterios de elegibilidad y selección
├── data/
│   ├── raw/                    # Descargas originales; no sobrescribir sin trazabilidad
│   ├── processed/              # Series limpias regionales y provinciales
│   └── features/               # Variables y perfiles identificados por versión
├── src/nino_radar/
│   ├── settings.py             # Lectura y validación de configuración, rutas y semillas
│   ├── data/
│   │   ├── sources.py          # Adquisición y caché de fuentes existentes
│   │   ├── parsers.py          # Interpretación de formatos NOAA y otras fuentes
│   │   ├── cleaning.py         # Limpieza y tratamiento explícito de faltantes
│   │   ├── aggregation.py      # Agregación temporal y provincial → regional
│   │   ├── loader.py           # Carga por nivel, territorio y fechas
│   │   └── catalog.py          # Identidades, metadatos, manifiestos y cobertura
│   ├── validation/
│   │   ├── data_quality.py     # Esquema, unicidad, rangos, faltantes y continuidad
│   │   ├── temporal.py         # Cortes cronológicos y ventanas de evaluación
│   │   └── coverage.py         # Cobertura y elegibilidad de cada territorio
│   ├── features/
│   │   ├── climatology.py      # Ajuste y transformación con variantes explícitas
│   │   ├── anomalies.py        # Anomalías estandarizadas y acumulados causales
│   │   └── profiles.py         # Perfiles regionales y provinciales para agrupamiento
│   ├── models/
│   │   ├── isolation_forest.py # Ajuste y puntuación de anomalías
│   │   ├── knn.py              # Distancia a vecinos como puntuación de anomalía
│   │   ├── kmeans.py           # Agrupamiento por centroides
│   │   ├── dbscan.py           # Agrupamiento por densidad y tratamiento de ruido
│   │   ├── hierarchical.py     # Agrupamiento jerárquico existente
│   │   ├── pca.py              # Reducción, proyección y reconstrucción
│   │   └── baselines.py        # Z-score e IQR como referencias estadísticas
│   ├── metrics/
│   │   ├── clustering.py      # Silhouette, Davies-Bouldin, estabilidad y ruido
│   │   ├── anomaly.py         # Estabilidad de ranking, alertas y concordancia
│   │   ├── reduction.py       # Varianza explicada y error de reconstrucción
│   │   └── enso.py            # Asociación descriptiva con ENSO y controles
│   ├── selection/
│   │   ├── eligibility.py     # Excluir candidatos inválidos o sin cobertura
│   │   └── selector.py        # Comparación por tarea, alcance y métricas
│   ├── registry/
│   │   ├── artifacts.py       # Guardar/cargar pipelines y metadatos versionados
│   │   └── active.py          # Consultar/promover versión activa y revertirla
│   ├── pipelines/
│   │   ├── prepare.py         # Adquisición, limpieza y validación de datos
│   │   ├── train.py           # Ajustar candidatos y guardar sus resultados
│   │   ├── evaluate.py        # Evaluación temporal y reportes comparables
│   │   └── predict.py         # Inferencia desde una versión registrada
│   ├── monitoring/
│   │   ├── drift.py           # Drift de variables y comportamiento de alertas
│   │   └── quality.py         # Saltos y controles operativos existentes
│   ├── reporting/
│   │   └── export.py          # Contratos JSON de API y tablas para exposición
│   └── api/
│       ├── app.py
│       ├── store.py           # Acceso cacheado y resolución de versiones
│       ├── climate.py         # Series, catálogos, ENSO y geometría
│       ├── models.py          # Resultados, métricas y procedencia del modelo
│       └── status.py          # Salud, cobertura y disponibilidad
├── models/                    # Artefactos binarios; separado del código de modelos
│   ├── runs/<run_id>/
│   │   ├── manifest.json
│   │   └── <task>/<level>/<scope>/<candidate_id>/
│   │       ├── pipeline.joblib
│   │       ├── metadata.json
│   │       └── metrics.json
│   └── active.json            # Referencias a versiones existentes, sin duplicar binarios
├── reports/<run_id>/          # Comparaciones, cobertura y resultados territoriales
├── tests/                     # Pruebas de datos, algoritmos, selección, registro y API
├── web/                       # Interfaz existente, organizada por función al migrarla
├── docs/
│   ├── DATA_CATALOG.md
│   ├── PLAN_MODULARIZACION.md
│   └── ARCHITECTURE.md         # Flujo final y guion de exposición tras implementar
└── train_all.py                # Entrada breve que delega al pipeline
```

Dependencias: `pipelines` coordina datos, validación, variables, modelos, métricas, selección y registro. Los algoritmos no importan la API ni escriben reportes. La API consume resultados e inferencia; las métricas no entrenan modelos. Mantener `__init__.py` necesarios, omitidos del árbol para facilitar la lectura.

## 4. Entrenamiento real en ambos niveles

### 4.1 Identidad territorial común

Trabajar con `level`, `territory_id`, `parent_region_id` y `date`, preservando `region_code`, `province_code` y UBIGEO en el catálogo. Usar códigos como claves, no nombres. Excluir identificadores y coordenadas de las variables predictoras salvo decisión científica explícita.

Toda climatología, ventana móvil e imputación temporal se agrupa por territorio. Cambiar únicamente el cargador regional por el provincial produciría errores: las funciones actuales de anomalías agrupan y conservan identidad mediante `region_code`.

El catálogo actual declara 25 regiones y 195 provincias. Verificar los identificadores únicos, su relación jerárquica y cobertura real. El catálogo documental explica que los 197 elementos del GeoJSON corresponden a 195 UBIGEO únicos por polígonos divididos: no entrenar por polígono ni contar esos elementos como provincias adicionales. No presentar cobertura territorial superior a la validada.

### 4.2 Anomalías: modelos locales y referencia compartida

- Ajustar candidatos Isolation Forest y KNN **por cada región elegible**, usando su propia serie histórica, climatología y calibración de umbral.
- Ajustar esos candidatos **por cada provincia elegible**, con su propio histórico diario completo. El archivo provincial reciente queda para inferencia y evaluación, no como único conjunto de entrenamiento.
- Mantener opcionalmente el modelo regional compartido actual como referencia de comparación, identificado como `scope=pooled`.
- Guardar métricas y versión activa por tarea y territorio. Las alertas de una provincia deben surgir de sus datos y del pipeline registrado para ella.
- Si falta historia o calidad, registrar `insufficient_data` y su causa. Un respaldo regional debe aparecer como `fallback`, con su procedencia; nunca como entrenamiento local exitoso.

Esto representa hasta 25 y 195 pipelines locales activos de anomalías, respectivamente, además de las versiones candidatas. El número final depende de la elegibilidad comprobada.

### 4.3 Clustering y PCA: modelos por conjunto territorial

- Construir una matriz de perfiles de regiones y otra de provincias, ambas con variables y fechas documentadas.
- Entrenar K-Means, jerárquico y DBSCAN sobre el conjunto regional y, de forma separada, sobre el provincial.
- Ajustar y persistir PCA para cada conjunto; cada provincia debe tener su proyección y etiqueta obtenidas de su propio perfil.
- Un clustering de perfiles necesita varios territorios: no corresponde ajustar un clustering sobre una única fila provincial. Aquí «entrenamiento provincial» significa ajustar sobre perfiles provinciales, no generar 195 agrupamientos de una sola observación.
- El clustering provincial nacional es el primer alcance. Subgrupos dentro de una región son una ampliación posterior, condicionada al número de provincias disponibles.

PCA tiene dos usos diferenciados: dos componentes para visualización y reducción opcional para un pipeline. Si se usa antes de clustering, evaluar la combinación completa; no asumir que dos componentes conservan toda la información necesaria.

## 5. Datos, entrenamiento, validación y prueba

1. Mantener las descargas originales y un manifiesto con fuente, fecha, cobertura, hash y transformaciones. Conservar los CSV actuales durante la migración para no romper consumidores.
2. Validar tipos, unidades, duplicados por fecha/territorio, continuidad, valores físicos, faltantes y relación provincia–región. Documentar la ponderación del agregado regional y su sensibilidad a provincias ausentes.
3. Centralizar límites temporales. Mantener inicialmente el holdout desde `2024-07-01` para comparar con el sistema existente; sacar las fechas internas hoy fijadas en código hacia configuración.
4. Separar entrenamiento, validación cronológica y prueba final. En cada ventana, ajustar climatología, imputación, escalado, PCA y modelo solo con entrenamiento; elegir candidatos y umbrales con validación.
5. Tras la selección, permitir reajuste sobre entrenamiento + validación, recalibrando y registrando el pipeline final sin usar la prueba. La prueba se consulta para evaluación final, nunca para cambiar el ganador.
6. Aplicar acumulados móviles únicamente con pasado y presente. Permitir contexto anterior al corte para calcular ventanas, sin que se ajuste ningún parámetro con observaciones futuras.
7. Para clustering, construir perfiles con historia de entrenamiento y evaluar estabilidad usando perfiles de periodos posteriores y remuestreo temporal por bloques. No dividir aleatoriamente filas de provincias o regiones para simular validación temporal.
8. Si el holdout ya influyó en decisiones previas, declararlo como evaluación histórica; reservar una ventana posterior todavía no utilizada para una prueba independiente.

No unificar a ciegas las dos climatologías actuales: probar y documentar qué tratamiento estacional, ventana y piso de desviación requiere cada tarea. Evitar transformar una climatología ausente en anomalía cero sin indicarlo.

## 6. Métricas y selector

El selector compara candidatos **de la misma tarea, nivel, alcance y ventana**. PCA, DBSCAN y KNN resuelven problemas distintos y no deben competir en una tabla de «precisión» común.

| Familia | Criterios de evaluación | Regla de selección propuesta |
|---|---|---|
| Clustering | Silhouette ↑, Davies-Bouldin ↓, estabilidad entre periodos/remuestreos, tamaños y balance de grupos; en DBSCAN, proporción de ruido. | Excluir resultados degenerados; exigir cobertura y estabilidad mínimas; ordenar por Silhouette y desempatar con estabilidad y costo. Publicar también las otras métricas. |
| Anomalías | Estabilidad de ranking entre semillas y periodos, variación de alertas bajo perturbaciones, cobertura, concordancia con referencias, costo y revisión de eventos documentados. | Exigir calidad/cobertura y estabilidad; ordenar por una regla predefinida y registrada en configuración. Conservar campeón si no hay mejora suficiente. |
| PCA | Varianza acumulada, error de reconstrucción en validación y estabilidad de la representación. | Elegir el menor número de componentes que cumpla objetivos configurados; conservar una proyección 2D separada para el mapa. |

Las ponderaciones, mínimos y margen de mejora se calibran en validación y quedan fijados antes de la prueba. No inventar un umbral universal de calidad.

Consideraciones necesarias:

- En DBSCAN, calcular métricas de partición sobre puntos no ruidosos solo si existen al menos dos grupos y suficientes observaciones; publicar la cobertura excluida. Un único grupo o todo ruido es un candidato inválido, no una métrica cero.
- DBSCAN y jerárquico no ofrecen la misma predicción fuera de muestra que K-Means. Guardar etiquetas del ajuste y declarar `fit_only` como capacidad inicial. Cualquier asignación posterior por vecinos o puntos núcleo exige una regla explícita y validada.
- En KNN, calibrar distancias evitando que el punto sea su propio vecino; acotar `k` al tamaño del entrenamiento y persistir escalador, referencia y umbral.
- Sin etiquetas de impacto confiables no reportar accuracy, precisión, recall o F1 como calidad demostrada. Si se obtienen etiquetas independientes, incorporarlas con evaluación temporal y por evento.
- Jaccard con baselines expresa concordancia; la asociación con ENSO es descriptiva. Ninguna prueba por sí sola confirma daños ni causalidad. El lift ENSO no debe ser el único objetivo de selección.
- Una tasa de alertas casi constante puede ocultar un detector inútil. Combinar estabilidad con pruebas de sensibilidad y revisión independiente de eventos; no premiar automáticamente una tasa menor.
- Agregar métricas territoriales mediante promedios por territorio y mostrar distribución y peores casos, además del agregado por filas.

La salida del selector debe contener candidato elegido, candidatos rechazados, métricas, regla aplicada y motivo. Si ninguno cumple, emitir `no_eligible_model`; no promover automáticamente el último entrenado.

## 7. Versionado, modelo activo e inferencia

Cada ejecución recibe un `run_id` único. Guardar candidatos válidos en rutas inmutables con:

- Algoritmo, hiperparámetros, semilla, tarea, nivel, alcance y territorios de ajuste.
- Orden y versión de variables, climatología, imputación, escalador, PCA si corresponde, modelo y umbral.
- Cortes temporales, versión/hash de datos, commit de código y versiones de dependencias.
- Métricas de validación y prueba separadas, cobertura, capacidades y duración del ajuste.

`active.json` relaciona `(task, level, scope, territory_id)` con una ruta y versión registradas. Un agrupamiento de todo el nivel utiliza un identificador de conjunto; las anomalías locales utilizan el identificador de cada territorio. Actualizar el manifiesto de forma atómica después de comprobar que los artefactos y reportes están completos. Conservar el manifiesto anterior para reversión.

La promoción usa validación y verificaciones de integridad; los resultados de prueba se publican sin reabrir la selección. Resolver una versión una sola vez por ejecución de inferencia y registrar esa versión en cada resultado. No sobrescribir un modelo existente ni cargar indistintamente «el último archivo».

Comenzar con archivos locales y Joblib, aprovechando las dependencias actuales. Definir retención de candidatos y almacenamiento durable de binarios: el workflow actual sube reportes, pero eso no garantiza conservar todas las versiones del modelo para el siguiente despliegue.

## 8. API, interfaz y exposición

Mantener temporalmente los contratos actuales mediante exportación compatible. Añadir filtros de nivel y territorio a resultados de modelos, y un resumen de versiones activas y cobertura.

Cada resultado territorial debe poder mostrar `territory_id`, `model_version`, `training_scope`, `prediction_source`, `score`, `is_anomaly`, `cluster` cuando corresponda, fecha y estado de cobertura. Los valores no aplicables se representan como ausentes, no como cero.

El mapa provincial debe consultar resultados provinciales persistidos o inferencia de su pipeline activo. Mostrar cuándo una provincia carece de modelo o usa respaldo regional. Las alertas regionales pueden compararse con las provinciales, pero sus puntuaciones no se promedian sin una regla de calibración validada.

Para la exposición, recorrer un caso completo: datos históricos de una provincia → validación → variables → candidatos → métricas → versión ganadora → inferencia → mapa. Mostrar también un conjunto regional y explicar la diferencia entre anomalías locales y agrupamiento territorial.

## 9. Reglas para archivos pequeños y código mantenible

- Una responsabilidad principal por archivo; funciones de ajuste y transformación explícitas.
- Orientación inicial: funciones de 20–50 líneas y módulos de 80–200 líneas. Son señales de revisión, no límites que obliguen a fragmentar fórmulas coherentes.
- Usar funciones y estructuras simples; introducir una interfaz común mínima para candidatos solo cuando exista duplicación real. Sin jerarquías de clases ni fábricas por anticipado.
- Compartir climatología, particiones y variables mediante el nivel territorial; no duplicar un pipeline regional y otro provincial casi iguales.
- Declarar explícitamente las columnas del modelo; evitar seleccionar automáticamente todas las columnas numéricas.
- Mantener las decisiones científicas en configuración y funciones con nombres claros. Documentar unidades, supuestos y fórmulas relevantes.
- Evitar `utils.py` genéricos, archivos vacíos, una clase por algoritmo sin necesidad y dependencias nuevas que el flujo no requiera.

## 10. Migración por etapas

| Etapa | Trabajo | Evidencia para cerrar la etapa |
|---|---|---|
| 1. Línea base | Registrar contratos, resultados actuales, cortes y artefactos; inventariar datos y cobertura. | Diagnóstico reproducible y comparación base sin alterar resultados. |
| 2. Datos y territorio | Separar parsers, agregación y validación; introducir identidad territorial y configuración común. | Carga de históricos de ambos niveles y reporte de elegibilidad por territorio. |
| 3. Variables | Migrar climatologías y perfiles con ajuste/transformación separados. | Pruebas de ausencia de mezcla territorial y fuga temporal; diferencias científicas documentadas. |
| 4. Algoritmos y métricas | Extraer modelos y métricas; añadir DBSCAN y persistencia de KNN/PCA/clustering. | Cada candidato produce resultados, metadatos y métricas sin depender de API/reportes. |
| 5. Entrenamiento territorial | Ejecutar anomalías locales y agrupamientos/PCA de ambos conjuntos. Procesar por territorio y limitar paralelismo para controlar memoria. | Inventario de modelos y resultados regionales/provinciales; fallos explícitos. |
| 6. Selección y registro | Implementar elegibilidad, comparación, versiones, promoción y reversión. | Decisión reproducible por tarea/territorio y carga idéntica tras guardar. |
| 7. Consumo y despliegue | Separar rutas y store; conectar mapa provincial; actualizar workflows y documentación. | API sirve versiones trazables, despliegue contiene artefactos completos y exposición reproducible. |

Primero mover y encapsular manteniendo comportamiento; después cambiar entrenamiento y selección. Mantener adaptadores de importación mientras se actualizan pruebas y consumidores. Eliminar rutas antiguas solo al completar su migración. No reformatear todo el repositorio ni cambiar resultados científicos silenciosamente.

## 11. Pruebas y criterios de aceptación

La implementación se considera terminada cuando se demuestra lo siguiente:

1. Las regiones y provincias del catálogo tienen estado individual: entrenado, sin datos suficientes, fallido o respaldo explícito. El objetivo de cobertura es 25/195 conforme al catálogo actual, sin falsear éxitos.
2. Cada detector local tiene un artefacto cuyo manifiesto acredita que se ajustó con el identificador correcto. Los agrupamientos provinciales y su PCA acreditan filas de perfiles provinciales en el ajuste.
3. Las ventanas de lluvia de una provincia no incorporan filas de otra, incluso cuando ambas pertenecen a la misma región.
4. Alterar datos de prueba no cambia climatología, escalador, hiperparámetros, umbrales ni decisión de selección. Alterar una provincia en un caso controlado cambia sus variables y puede cambiar su puntuación local, sin obligar a que cambien sus vecinas.
5. Todos los candidatos comparados usan las mismas particiones y variables dentro de cada experimento. Se prueban DBSCAN degenerado, métricas indefinidas, series cortas y KNN con pocos datos.
6. Guardar y volver a cargar el pipeline reproduce puntuaciones o transformaciones dentro de tolerancias numéricas. Modelo, métricas y reporte apuntan a la misma versión.
7. La selección es determinista con las mismas entradas, rechaza candidatos inválidos y explica la ausencia de ganador. Promoción y reversión recuperan una versión íntegra.
8. La API devuelve resultados provinciales con versión/procedencia; no presenta estadísticas climáticas como salidas de un modelo ni rellena provincias sin entrenamiento con resultados regionales ocultos.
9. La CI ejecuta pruebas pequeñas de contratos y comportamiento; un entrenamiento completo separado produce evidencia de cobertura real y conserva artefactos durables. No basta verificar que exista un JSON reciente.
10. Pasan las pruebas existentes pertinentes y las nuevas pruebas funcionales. Las diferencias frente a la línea base quedan justificadas.

## 12. Resultado esperado

Un sistema que permite responder, para cualquier región o provincia cubierta: **qué datos se utilizaron, qué variables se construyeron, qué candidatos se entrenaron, cómo se evaluaron, por qué se eligió uno y qué versión produjo el resultado mostrado**.

La mejora principal combina separación de responsabilidades y entrenamiento territorial verificable. Reordenar carpetas por sí solo no completa el objetivo.
