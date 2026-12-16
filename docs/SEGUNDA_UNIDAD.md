# Niño Radar Perú · Informe técnico de la segunda unidad

El radar identifica observaciones climáticas inusuales y agrupa territorios con perfiles similares. El público puede explorar el mapa en inglés, escoger una provincia y consultar qué detector produjo la alerta, con qué umbral y con qué evidencia de validación. La fecha que aparece junto al resultado corresponde a la observación meteorológica. El identificador del release corresponde al entrenamiento que produjo ese resultado.

## 1. Recorrido para exponer en 23 minutos

| Minutos | Abrir | Demostración |
|---|---|---|
| 0–4 | Aplicación en inglés → **Provincial anomaly alerts** → **Model evaluation** | “Select Province, then Piura, PROV-2001. The model compares the observed conditions with this province’s historical climate. The latest score exceeds the local threshold.” Mostrar fecha, umbral y score. Cambiar a la región Piura para comparar las dos unidades de análisis. |
| 4–7 | [Catálogo](DATA_CATALOG.md) → [carga territorial](../src/nino_radar/data/territories.py) | Seguir una fila diaria del histórico provincial y su UBIGEO. Mostrar cómo una provincia conserva su identidad dentro de la región. |
| 7–11 | [Variables y cortes](../src/nino_radar/validation/territories.py) → [entrenamiento local](../src/nino_radar/pipelines/local.py) → [configuración](../configs/training.yaml) | Explicar qué aprende cada detector y qué datos quedan reservados para validación y prueba. |
| 11–15 | **Model evaluation** → tabla de anomalías y tabla de perfiles | Explicar por qué ganó KNN en la provincia elegida. Comparar el agrupamiento regional y provincial, el ruido de DBSCAN y la varianza conservada por PCA. |
| 15–18 | [Registro](../src/nino_radar/registry/) → [modelos de la exposición](../models/distribution/) → [Dockerfile](../Dockerfile) | Ubicar un candidato, su versión activa y el resultado que lee la API. Mostrar la misma versión en el navegador y en el contenedor. |
| 18–23 | [Mantenimiento y automatización](../maintenance/README.md) → resultados de pruebas y monitoreo | Mostrar un entrenamiento verificado, la prueba de rechazo de una promoción incompleta y una alerta de drift. Terminar con los pasos de recuperación del servicio. |

En un equipo de cuatro, los bloques se pueden repartir en producto/datos, entrenamiento, evaluación y operación. El recorrido admite una sola demostración compartida en pantalla.

## 2. Datos y variables

El catálogo de esta instantánea contiene 25 regiones y 195 provincias con identidades climáticas. El histórico diario provincial se distribuye en 25 archivos, con 3 200 145 filas en total. ERA5/ERA5-Land aporta las series climáticas, NOAA aporta los índices ENSO y NASA POWER ofrece una referencia independiente para el contraste regional. Los polígonos divididos se unen por UBIGEO. El último día observado es el 6 de diciembre de 2026.

Cada detector local utiliza máximas y mínimas de temperatura, humedad del suelo y precipitación acumulada en 7 y 30 días. La ventana de 30 días requiere 29 días previos. Se descartan esas primeras observaciones de cada serie. Las normales mensuales y sus desviaciones se ajustan sobre el entrenamiento de cada territorio. El agrupamiento utiliza medias históricas de temperatura media, máxima y mínima, precipitación mensual, humedad del suelo y días lluviosos.

El histórico se procesa por región de origen y por código territorial para acotar la memoria. La validación comprueba continuidad diaria, duplicados, valores finitos y soporte temporal. La promoción exige reconciliar los códigos con ambos catálogos. La calidad física, la relación con NASA y los contratos históricos también están cubiertos por las pruebas de datos.

## 3. Entrenamiento, hiperparámetros y selección

**Anomalías locales.** Se ajustaron cuatro candidatos en cada uno de los 220 territorios. KNN usa la distancia al quinto o vigésimo vecino. Isolation Forest compara 32 y 64 árboles. La semilla 42 fija una muestra de hasta 1024 días de referencia por territorio. Días distintos del mismo tramo inicial sirven para calibrar el percentil 98 del score y evitan que una observación KNN actúe como su propio vecino.

| Periodo | Uso |
|---|---|
| Enero de 2000 a diciembre de 2017 | Normales locales, ajuste y calibración con muestras disjuntas |
| Enero de 2018 a junio de 2024 | Comparación de candidatos con los mismos días por territorio |
| Desde julio de 2024 | Evaluación histórica final y predicciones publicadas |

El selector maximiza la fracción de perturbaciones térmicas detectadas menos la desviación absoluta de la tasa de alertas observada respecto del 2 % nominal. La perturbación añade cuatro desviaciones locales a la máxima de un día de cada siete de validación. El desempate usa el nombre del candidato. Esta regla favorece sensibilidad a calor inusual. La evaluación de daños requeriría etiquetas independientes de impacto. La tasa del holdout es una frecuencia observada, y el 2 % es una referencia de calibración.

**Perfiles y PCA.** Los perfiles mensuales se calculan por separado en entrenamiento y validación. Se evalúan K-Means y jerárquico con dos a cinco grupos, y DBSCAN con tres radios y un mínimo de tres vecinos. La cobertura mínima es 80 %. Se evalúan estabilidad de la partición sobre los mismos territorios en otro periodo (ARI), Silhouette y Davies–Bouldin, en ese orden para seleccionar y desempatar. Los puntos de ruido se excluyen del cálculo de Silhouette y se contabilizan en la cobertura. PCA guarda dos componentes por nivel para proyectar perfiles.

## 4. Resultados comprobables de la versión de exposición

Versión `20261216T003534Z-4689c79a`. La instantánea guarda las métricas individuales de cada candidato y el código de cada territorio. [Resultados completos](../reports/territorial/20261216T003534Z-4689c79a/results.json)

| Resultado | Regiones | Provincias |
|---|---:|---:|
| Detectores locales verificados | 25 de 25 | 195 de 195 |
| Ganadores KNN con 5 / 20 vecinos | 24 / 1 | 185 / 10 |
| Agrupamiento elegido | DBSCAN, radio 1,2 | K-Means, 2 grupos |
| Cobertura asignada a grupos | 80 % | 100 % |
| Silhouette en perfiles de entrenamiento | 0,620 | 0,441 |
| Estabilidad de la partición entre periodos (ARI) | 1,000 | 1,000 |
| Varianza explicada por las dos componentes | 98,1 % | 95,5 % |

En la provincia de Piura (`PROV-2001`), KNN con cinco vecinos alcanzó 80,2 % de detección en la prueba de calor artificial y marcó 7,75 % de los días de validación. El 6 de diciembre obtuvo 53,432 frente a un umbral local de 2,140. En la región Piura, el detector obtuvo 37,522 frente a 1,740. Cada cifra se interpreta respecto de su propio umbral. La tasa provincial de alertas del holdout llegó al 22,27 %. Ese aumento justifica revisar cambios de distribución y calibración antes de usar las alertas para tomar decisiones operativas.

El tablero histórico conserva el detector regional compartido y sus análisis de ENSO, Z-score, IQR, sensibilidad y PSI. La capa de alertas provinciales, el campo **Local detector** y la pantalla **Model evaluation** consumen el release territorial activo.

## 5. Organización del código y operación

| Pregunta del equipo TI | Dónde empezar |
|---|---|
| ¿Cómo se preparan y validan datos? | [Fuentes, ENSO, agregaciones y NASA](../src/nino_radar/data/), [validación](../src/nino_radar/validation/) y [normales estacionales](../src/nino_radar/features/) |
| ¿Qué se entrena y con qué métricas? | [Algoritmos](../src/nino_radar/models/), [métricas](../src/nino_radar/metrics/) y [selector](../src/nino_radar/selection/) |
| ¿Cómo se obtiene o reproduce una predicción? | [Pipelines de entrenamiento e inferencia](../src/nino_radar/pipelines/), [registro y verificación](../src/nino_radar/registry/) |
| ¿Qué se muestra al usuario? | [API por tema](../src/nino_radar/api/), [interfaz](../web/) y [puntero de versión](../reports/active.json) |
| ¿Cómo se despliega, monitorea o revierte? | [Manual de operación](../maintenance/README.md), [workflows](../.github/workflows/) y [pruebas territoriales](../tests/test_territorial.py) |

Se agrupan algoritmos breves por tarea y se comparten los mismos pipelines entre niveles. Los reportes JSON permiten servir predicciones por lotes con FastAPI sin entrenar durante una solicitud. Los modelos, los perfiles y las características históricas viven fuera de la imagen de servicio. La carpeta de distribución conserva los candidatos usados en esta exposición. Los siguientes reentrenamientos automatizados los archivan en GitHub Releases.

## 6. Despliegue inicial y evidencias de mantenimiento

Con Python 3.12 se puede iniciar el servidor siguiendo el [README](../README.md). Para desplegar la misma aplicación en un contenedor, construir desde la raíz con `docker build -t nino-radar .` y arrancar con `docker run --rm -p 8000:8000 nino-radar`. FastAPI sirve el tablero en `/`, la evaluación en `/static/models.html` y la documentación de endpoints en `/docs`. La interfaz principal usa servicios externos para mapas y recursos gráficos. La pantalla de evaluación consulta únicamente la API del servicio.

Para Render, conectar el repositorio y la rama aprobada mediante el Blueprint, seleccionar el runtime Docker y comprobar el endpoint de salud. Configurar `APP_URL` en GitHub Actions. El servicio público existente respondió correctamente en `/health` durante esta revisión. El endpoint de modelos territoriales devolvió 404 en esa versión pública. La promoción de esta rama a producción queda pendiente. [Aplicación en Render](https://nino-radar-peru.onrender.com/)

El mantenimiento regional histórico se ejecutó sobre datos reales hasta el 6 de diciembre. En la última ventana de 30 días marcó el 45,47 % de las observaciones y un PSI máximo de 4,325 en temperatura mínima. Se activaron simultáneamente las condiciones de frecuencia de alertas y cambio de distribución. El entorno de monitoreo fija la misma versión de scikit-learn usada al serializar ese detector histórico.

Las ejecuciones remotas siguientes corresponden a la versión previa. Permiten mostrar los registros de la plataforma junto con las comprobaciones locales de esta rama. [CI](https://github.com/lozatorrescristianalexis-debug/nino-radar-peru/actions/runs/49208764621) · [Smoke test de Render](https://github.com/lozatorrescristianalexis-debug/nino-radar-peru/actions/runs/49208764663) · [Monitoreo de drift](https://github.com/lozatorrescristianalexis-debug/nino-radar-peru/actions/runs/49441226524)

**URL del video del equipo** · Pendiente de grabación y publicación. Al completar la exposición, colocar aquí el enlace definitivo con acceso para el evaluador.

## 7. Verificación local de entrega

| Prueba ejecutada | Resultado observado |
|---|---|
| Ruff y suite completa con REQUIRE_REAL=1 | Ruff conforme. 34 pruebas aprobadas |
| Recargar los candidatos ganadores, recalcular el holdout y las proyecciones | 25 detectores regionales y 195 provinciales reproducidos. Etiquetas de clustering y coordenadas de PCA coincidentes en ambos niveles |
| Comprobar la integridad de los dos archivos de distribución | Ambos hashes SHA-256 coinciden con el manifiesto |
| Construir el Dockerfile y arrancar el servicio con Podman | El contenedor respondió en salud, estado, versión y predicciones de ambos niveles |
| Seleccionar la provincia PROV-2001 en Chromium | La pantalla cargó 195 opciones provinciales y cuatro candidatos para Piura. Mostró score 53,432 y umbral 2,140 del release activo |
| Rechazar una promoción incompleta y alterar el holdout en pruebas | La primera conservó el puntero previo. La segunda cambió la puntuación sin cambiar el ganador, el umbral ni sus métricas de selección |
