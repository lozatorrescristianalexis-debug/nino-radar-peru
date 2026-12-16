# Mantenimiento y automatización

Ejecutar los comandos desde la raíz del repositorio con Python 3.12 y el paquete instalado mediante `pip install -r requirements.txt && pip install -e .`. El servicio web lee las inferencias publicadas. El proceso de entrenamiento conserva los estimadores y las variables para reproducirlas.

| Operación | Entrada y resultado | Automatización |
|---|---|---|
| Integrar cambios | Ruff, pruebas de datos, modelos y API, importación ASGI y construcción Docker | [CI](../.github/workflows/ci.yml) en PR a main y pushes a las ramas indicadas, incluida produccion_v1 |
| Reentrenar | Datos procesados → candidatos → comparación → comprobación de cobertura y reproducción de resultados → promoción atómica | [Reentrenamiento](../.github/workflows/retrain.yml) semanal o manual en main |
| Conservar y distribuir | El workflow crea una GitHub Release con todos los candidatos, variables y resultados. Después publica el puntero y las predicciones en main | Requiere permisos de escritura de Contents y una regla de rama que permita esa publicación. Un push rechazado queda visible en Actions y conserva la versión remota anterior |
| Servir la aplicación | Render construye el Dockerfile al cambiar la rama conectada y comprueba /health | [Blueprint](../render.yaml). Configurar la variable de GitHub APP_URL con la URL pública |
| Comprobar el despliegue | Verifica versión esperada, cobertura, inferencias provinciales y página de evaluación | [CD](../.github/workflows/cd.yml) y comprobación tras la publicación semanal |
| Monitorizar drift | Últimos 30 días observados frente a la referencia regional histórica. Exporta tasa de anomalías, PSI y motivos de alerta | [Monitoreo](../.github/workflows/monitoring.yml) genera un resumen y conserva el JSON durante 30 días |

## Reproducir la versión incluida

Los paquetes de `models/distribution/` contienen la versión de la exposición. Descomprimirlos una vez para inspeccionar candidatos o ejecutar la verificación. Las publicaciones semanales posteriores se descargan desde la GitHub Release `models-<versión>`.

```bash
version=$(python -c 'import json; print(json.load(open("reports/active.json"))["version"])')
directory="models/distribution/$version"
(cd "$directory" && sha256sum -c SHA256SUMS)
tar xzf "$directory/region.tar.gz"
tar xzf "$directory/province.tar.gz"
python maintenance/release.py verify
```

El verificador carga el ganador de cada territorio, recalcula las predicciones con sus observaciones, compara las tasas del holdout, comprueba las etiquetas de clustering y reproduce las coordenadas PCA. Para inspeccionar un candidato local, abrir `models/runs/<versión>/province/PROV-2001/`. Allí están los cuatro estimadores con sus umbrales, normales climáticas y orden de variables, además de las características del holdout. Los perfiles territoriales se guardan en `profiles/profiles.csv` para cada nivel.

## Reentrenar y revertir

1. Revisar el catálogo, los datos procesados y los cortes. El histórico provincial completo está particionado por región. Para reconstruir datos desde origen, consultar el [catálogo](../docs/DATA_CATALOG.md) y suministrar los activos locales originales a `python -m nino_radar.data.pipeline --lenguajes-dir RUTA`. El calendario de entrenamiento utiliza la última instantánea incorporada al repositorio.
2. Ejecutar `python -m nino_radar.pipelines.train`. Cada ejecución escribe en un directorio nuevo. Un fallo de cobertura o reproducción impide cambiar el puntero activo. El directorio parcial permite investigar el error.
3. Abrir la pantalla **Model evaluation**, seleccionar una provincia y comparar el código de versión con `reports/active.json`.
4. Para revertir, restaurar los archivos del release anterior bajo `models/runs/<versión>/` y `reports/territorial/<versión>/`, conservar el dataset correspondiente y ejecutar `python maintenance/release.py activate --version ID`. El comando verifica antes de activar. Para reflejar esa reversión en Render, publicar el cambio de puntero en la rama conectada.
5. Ante una alerta de drift, comprobar primero fecha, cobertura, estacionalidad y posibles cambios de fuente. Comparar el detector local con la referencia regional. Una alerta por distribución merece revisión antes de modificar umbrales.

## Monitoreo de referencia

El Isolation Forest regional histórico se serializó con scikit-learn 1.9.1. El workflow de drift usa [su entorno fijado](reference-requirements.txt). Los candidatos territoriales se entrenaron con scikit-learn 1.10.0. Para reproducir el monitoreo desde la raíz se puede crear un entorno independiente.

```bash
python3.12 -m venv /tmp/radar-reference-env
/tmp/radar-reference-env/bin/pip install -r maintenance/reference-requirements.txt
PYTHONPATH=src /tmp/radar-reference-env/bin/python -m nino_radar.anomaly.drift --output reports/drift.json
```

Para regenerar los informes científicos regionales de referencia existe `maintenance/train_regional_reference.py`. Utilizar el entorno de la referencia con las demás dependencias de la aplicación y conservar el bundle anterior antes de regenerarlo. La operación semanal territorial utiliza `python -m nino_radar.pipelines.train`.

## Comprobar un servicio

```bash
python maintenance/smoke.py http://127.0.0.1:8000 --version "$version"
```

Un resultado correcto incluye el identificador del release servido. Un HTTP 200 aislado podría corresponder a una versión anterior.
