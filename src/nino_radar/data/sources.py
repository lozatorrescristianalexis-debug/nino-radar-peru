"""Fuentes de datos: descarga Open-Meteo/NOAA e importación local desde lenguajes."""

from __future__ import annotations

import json
import logging
import shutil
import sqlite3
import time
from pathlib import Path
from typing import Any

import requests
import yaml

logger = logging.getLogger(__name__)

USER_AGENT = (
    "nino-radar-peru/1.0 (+https://github.com/lozatorrescristianalexis-debug/nino-radar-peru)"
)


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def load_project_configs(project_root: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    sources_cfg = load_yaml(project_root / "configs" / "data_sources.yaml")
    regions_cfg = load_yaml(project_root / "configs" / "regions.yaml")
    return sources_cfg, regions_cfg["regions"]


def _sleep_until_rate_reset(headers: Any, min_wait: float = 5.0) -> None:
    """Espera exactamente hasta que reinicie la ventana de cuota de Open-Meteo."""
    reset_ts = headers.get("X-RateLimit-Reset")
    if reset_ts is not None:
        try:
            wait_s = max(min_wait, float(reset_ts) - time.time() + 1.5)
            wait_s = min(wait_s, 70.0)
            logger.info("Esperando %.1fs para reinicio de cuota Open-Meteo...", wait_s)
            time.sleep(wait_s)
            return
        except ValueError:
            pass
    time.sleep(min_wait)


def _http_get_with_retry(
    url: str,
    *,
    params: dict[str, Any] | None = None,
    timeout: int = 60,
    max_retries: int = 6,
) -> requests.Response:
    headers = {"User-Agent": USER_AGENT}
    last_exc: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            resp = requests.get(url, params=params, headers=headers, timeout=timeout)
            if resp.status_code == 200:
                return resp
            if resp.status_code == 429:
                logger.warning(
                    "HTTP 429 en %s (intento %d/%d)",
                    url,
                    attempt,
                    max_retries,
                )
                _sleep_until_rate_reset(resp.headers, min_wait=min(62.0, 10.0 * attempt))
                continue
            if resp.status_code in {500, 502, 503, 504}:
                wait_s = min(60, 2**attempt)
                logger.warning(
                    "HTTP %s en %s (intento %d/%d); esperando %ds...",
                    resp.status_code,
                    url,
                    attempt,
                    max_retries,
                    wait_s,
                )
                time.sleep(wait_s)
                continue
            resp.raise_for_status()
        except requests.RequestException as exc:
            last_exc = exc
            wait_s = min(60, 2**attempt)
            logger.warning(
                "Error de red en %s (intento %d/%d): %s; esperando %ds...",
                url,
                attempt,
                max_retries,
                exc,
                wait_s,
            )
            time.sleep(wait_s)
    raise RuntimeError(f"No se pudo descargar {url} tras {max_retries} intentos") from last_exc


def download_noaa_indices(
    raw_noaa_dir: Path,
    cfg: dict[str, Any],
    *,
    fallback_lenguajes_dir: Path | None = None,
    force: bool = False,
) -> dict[str, Path]:
    """Descarga índices oficiales de NOAA CPC y NOAA PSL (Niño 3.4, 1+2, ONI, SOI, MEI.v2)."""
    raw_noaa_dir.mkdir(parents=True, exist_ok=True)
    noaa_cfg = cfg["noaa"]
    targets = {
        "sstoi": (noaa_cfg["sstoi_url"], raw_noaa_dir / "sstoi.indices"),
        "oni": (noaa_cfg["oni_url"], raw_noaa_dir / "oni.ascii.txt"),
        "soi": (noaa_cfg["soi_url"], raw_noaa_dir / "soi"),
        "meiv2": (noaa_cfg["meiv2_url"], raw_noaa_dir / "meiv2.data"),
    }

    saved: dict[str, Path] = {}
    for key, (url, dest) in targets.items():
        if dest.exists() and dest.stat().st_size > 0 and not force:
            logger.info("NOAA %s ya en caché: %s", key, dest)
            saved[key] = dest
            continue
        try:
            logger.info("Descargando NOAA %s desde %s", key, url)
            resp = _http_get_with_retry(url, timeout=30, max_retries=4)
            dest.write_text(resp.text, encoding="utf-8")
            saved[key] = dest
        except Exception as exc:
            if key == "sstoi" and fallback_lenguajes_dir is not None:
                fallback = fallback_lenguajes_dir / "oceano" / "sstoi.indices"
                if fallback.exists():
                    logger.warning(
                        "Fallo descarga NOAA sstoi (%s); usando copia local %s", exc, fallback
                    )
                    shutil.copy2(fallback, dest)
                    saved[key] = dest
                    continue
            raise
    return saved


def download_open_meteo_soil_moisture(
    raw_regions_dir: Path,
    regions: list[dict[str, Any]],
    cfg: dict[str, Any],
    *,
    force: bool = False,
) -> list[Path]:
    """Descarga soil_moisture_0_to_7cm_mean (1982..end_date) para 25 regiones con cuota."""
    raw_regions_dir.mkdir(parents=True, exist_ok=True)
    om_cfg = cfg["open_meteo"]
    temp_cfg = cfg["temporal"]

    start_date = temp_cfg["start_date"]
    end_date = temp_cfg["end_date"]
    soil_var = om_cfg["soil_variable"]
    soil_model = om_cfg.get("soil_model", "era5_seamless")
    delay_s = float(om_cfg.get("request_delay_seconds", 0.5))

    paths: list[Path] = []
    for idx, reg in enumerate(regions, start=1):
        code = reg["region_code"]
        dest = raw_regions_dir / f"{code}_{soil_model}_{start_date}_{end_date}.json"
        if dest.exists() and dest.stat().st_size > 0 and not force:
            try:
                payload = json.loads(dest.read_text(encoding="utf-8"))
                daily = payload.get("daily", {})
                if soil_var in daily and daily.get("time", [""])[-1] >= end_date:
                    logger.info(
                        "[%d/%d] Caché soil_moisture (%s) válido para %s",
                        idx,
                        len(regions),
                        soil_model,
                        code,
                    )
                    paths.append(dest)
                    continue
            except json.JSONDecodeError:
                pass

        params = {
            "latitude": reg["lat"],
            "longitude": reg["lon"],
            "start_date": start_date,
            "end_date": end_date,
            "daily": soil_var,
            "models": soil_model,
            "timezone": temp_cfg["timezone"],
        }
        logger.info(
            "[%d/%d] Descargando Open-Meteo %s (%s) para %s (%s)...",
            idx,
            len(regions),
            soil_var,
            soil_model,
            code,
            reg["region"],
        )
        resp = _http_get_with_retry(
            om_cfg["archive_url"],
            params=params,
            timeout=int(om_cfg.get("timeout_seconds", 60)),
            max_retries=int(om_cfg.get("max_retries", 6)),
        )
        payload = resp.json()
        if "daily" not in payload or soil_var not in payload["daily"]:
            raise ValueError(f"Respuesta Open-Meteo inválida para {code}: {list(payload.keys())}")
        dest.write_text(json.dumps(payload), encoding="utf-8")
        paths.append(dest)

        # Control proactivo de cuota usando encabezados X-RateLimit-*
        cost = float(resp.headers.get("X-RateLimit-Cost", "120"))
        remaining = float(resp.headers.get("X-RateLimit-Remaining", "600"))
        if idx < len(regions):
            if remaining < cost * 1.05:
                _sleep_until_rate_reset(resp.headers, min_wait=10.0)
            else:
                time.sleep(delay_s)

    return paths


def topup_provinces_tail(
    raw_provinces_dir: Path,
    provinces_meta: list[dict[str, Any]],
    cfg: dict[str, Any],
    *,
    force: bool = False,
) -> Path | None:
    """Descarga los últimos días faltantes en lotes para las 195 provincias."""
    end_date = cfg["temporal"]["end_date"]
    om_cfg = cfg["open_meteo"]
    variables = list(om_cfg["province_daily_variables"])

    # Detectar fecha máxima actual de los JSON importados
    sample_files = sorted(raw_provinces_dir.glob("PROV-*.json"))
    if not sample_files:
        raise FileNotFoundError(f"No hay archivos PROV-*.json en {raw_provinces_dir}")
    sample_payload = json.loads(sample_files[0].read_text(encoding="utf-8"))
    current_max = sample_payload["daily"]["time"][-1]
    if current_max >= end_date:
        logger.info("Provincias ya llegan hasta %s (>= %s)", current_max, end_date)
        return None

    from datetime import date, timedelta

    tail_start = (date.fromisoformat(current_max) + timedelta(days=1)).isoformat()
    tail_cache = raw_provinces_dir / f"_tail_{tail_start}_{end_date}.json"
    if tail_cache.exists() and tail_cache.stat().st_size > 0 and not force:
        logger.info("Cola provincial ya en caché: %s", tail_cache)
        return tail_cache

    batch_size = int(om_cfg.get("province_batch_size", 50))
    tail_by_code: dict[str, dict[str, Any]] = {}

    for start_idx in range(0, len(provinces_meta), batch_size):
        batch = provinces_meta[start_idx : start_idx + batch_size]
        lats = ",".join(str(p["lat"]) for p in batch)
        lons = ",".join(str(p["lon"]) for p in batch)
        params = {
            "latitude": lats,
            "longitude": lons,
            "start_date": tail_start,
            "end_date": end_date,
            "daily": ",".join(variables),
            "models": om_cfg.get("province_model", "era5"),
            "timezone": cfg["temporal"]["timezone"],
        }
        logger.info(
            "Actualizando cola %s..%s para provincias %d-%d/%d...",
            tail_start,
            end_date,
            start_idx + 1,
            start_idx + len(batch),
            len(provinces_meta),
        )
        resp = _http_get_with_retry(
            om_cfg["archive_url"],
            params=params,
            timeout=int(om_cfg.get("timeout_seconds", 60)),
            max_retries=int(om_cfg.get("max_retries", 6)),
        )
        payload = resp.json()
        items = payload if isinstance(payload, list) else [payload]
        if len(items) != len(batch):
            raise ValueError(
                f"Lote provincial devolvió {len(items)} elementos; esperados {len(batch)}"
            )
        for prov, item in zip(batch, items, strict=True):
            tail_by_code[prov["province_code"]] = item["daily"]

        remaining = float(resp.headers.get("X-RateLimit-Remaining", "600"))
        if remaining < batch_size * 1.2 and start_idx + batch_size < len(provinces_meta):
            _sleep_until_rate_reset(resp.headers, min_wait=5.0)

    tail_cache.write_text(json.dumps(tail_by_code), encoding="utf-8")
    logger.info("Cola provincial guardada en %s (%d provincias)", tail_cache, len(tail_by_code))
    return tail_cache


def import_lenguajes_assets(
    lenguajes_data_dir: Path,
    raw_dir: Path,
    processed_dir: Path,
    regions: list[dict[str, Any]],
    cfg: dict[str, Any],
) -> dict[str, Any]:
    """Importa las 195 provincias ERA5, NASA POWER, metadatos y GeoJSON desde lenguajes/data."""
    if not lenguajes_data_dir.exists():
        raise FileNotFoundError(f"No existe carpeta fuente lenguajes: {lenguajes_data_dir}")

    local_cfg = cfg["local_import"]
    prov_src = lenguajes_data_dir / local_cfg["provinces_subdir"]
    nasa_src = lenguajes_data_dir / local_cfg["nasa_power_subdir"]
    geo_src = lenguajes_data_dir / local_cfg["geojson_subdir"]
    db_src = lenguajes_data_dir / local_cfg["sqlite_db"]

    # 1. Copiar 195 JSON provinciales a data/raw/open_meteo_provinces (gitignored)
    prov_dest = raw_dir / "open_meteo_provinces"
    prov_dest.mkdir(parents=True, exist_ok=True)
    prov_files = sorted(prov_src.glob("PROV-*.json"))
    for fp in prov_files:
        target = prov_dest / fp.name
        if not target.exists() or target.stat().st_size != fp.stat().st_size:
            shutil.copy2(fp, target)
    logger.info("Importados %d archivos JSON de provincias a %s", len(prov_files), prov_dest)

    # 2. Copiar 25 JSON de NASA POWER a data/raw/nasa_power (gitignored)
    nasa_dest = raw_dir / "nasa_power"
    nasa_dest.mkdir(parents=True, exist_ok=True)
    nasa_files = sorted(nasa_src.glob("PE-*.json"))
    for fp in nasa_files:
        target = nasa_dest / fp.name
        if not target.exists() or target.stat().st_size != fp.stat().st_size:
            shutil.copy2(fp, target)
    logger.info("Importados %d archivos JSON de NASA POWER a %s", len(nasa_files), nasa_dest)

    # 3. Copiar GeoJSON oficiales a data/processed/ (para API y mapa web)
    processed_dir.mkdir(parents=True, exist_ok=True)
    geojson_paths: dict[str, Path] = {}
    for gname in ("peru_departamentos.geojson", "peru_provincias.geojson"):
        src_g = geo_src / gname
        if src_g.exists():
            dst_g = processed_dir / gname
            shutil.copy2(src_g, dst_g)
            geojson_paths[gname] = dst_g
            logger.info("Copiado GeoJSON %s -> %s", src_g, dst_g)

    # 4. Extraer catálogo de las 195 provincias desde ninovision.db
    region_by_code = {r["region_code"]: r for r in regions}
    provinces_meta: list[dict[str, Any]] = []
    conn = sqlite3.connect(f"file:{db_src}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            """
            SELECT z.codigo, z.nombre, z.lat, z.lon, r.codigo, r.nombre
            FROM zonas_climaticas z
            JOIN regiones r ON r.id = z.region_id
            ORDER BY z.codigo
            """
        ).fetchall()
    finally:
        conn.close()

    for prov_code, prov_name, lat, lon, reg_code, reg_name in rows:
        reg_info = region_by_code.get(reg_code, {})
        provinces_meta.append(
            {
                "province_code": prov_code,
                "ubigeo_prov": prov_code.replace("PROV-", ""),
                "province": prov_name,
                "region_code": reg_code,
                "region": reg_info.get("region", reg_name),
                "macroregion": reg_info.get("macroregion", ""),
                "lat": round(float(lat), 5),
                "lon": round(float(lon), 5),
            }
        )

    return {
        "provinces_dir": prov_dest,
        "nasa_dir": nasa_dest,
        "geojson_paths": geojson_paths,
        "provinces_meta": provinces_meta,
    }
