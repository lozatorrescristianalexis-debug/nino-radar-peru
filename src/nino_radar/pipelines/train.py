"""Train both geographical levels and publish only after coverage checks pass."""

import hashlib
import platform
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import sklearn
import yaml
from threadpoolctl import threadpool_limits

from nino_radar.data import loader
from nino_radar.data.territories import daily_groups
from nino_radar.pipelines.local import fit_local
from nino_radar.pipelines.profiles import fit_profiles
from nino_radar.registry.releases import activate, write_json
from nino_radar.registry.verify import verify


def source_digest(root):
    digest = hashlib.sha256()
    for path in sorted((root / "src/nino_radar").rglob("*.py")):
        digest.update(path.relative_to(root).as_posix().encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def train(root):
    data = root / "data" / "processed"
    settings = yaml.safe_load((root / "configs/training.yaml").read_text())
    dates = yaml.safe_load((root / "configs/cutoffs.yml").read_text())["temporal"]
    version = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + uuid4().hex[:8]
    artifacts = root / "models/runs" / version
    reports = root / "reports"
    regions = loader.load_regions_metadata(data).region_code
    manifest = {
        "version": version,
        "dates": dates,
        "settings": settings,
        "source_sha256": source_digest(root),
        "python": platform.python_version(),
        "sklearn": sklearn.__version__,
        "dataset_manifest_sha256": hashlib.sha256(
            (data / "data_manifest.json").read_bytes()
        ).hexdigest(),
        "territories": {},
        "regimes": {},
    }
    with threadpool_limits(limits=1):
        for level, monthly, catalog in [
            ("region", loader.load_regions_monthly, regions),
            (
                "province",
                loader.load_provinces_monthly,
                loader.load_provinces_metadata(data).province_code,
            ),
        ]:
            directory = artifacts / level
            rows, evaluation = fit_profiles(
                monthly(data), level, directory / "profiles", dates, settings
            )
            manifest["regimes"][level] = evaluation
            observed = set()
            for code, frame in daily_groups(data, level, regions):
                if code in observed:
                    raise ValueError(f"Duplicate territory {code}")
                observed.add(code)
                try:
                    local = fit_local(frame, directory / code, dates, settings)
                except ValueError as exc:
                    local = {"status": "unavailable", "reason": str(exc)}
                rows[code].update(local)
                rows[code].setdefault("status", "trained")
            if observed != set(catalog) or set(rows) != observed:
                raise ValueError(f"Incomplete {level} catalog")
            manifest["territories"][level] = rows
            print(level, len(rows), flush=True)
    write_json(reports / "territorial" / version / "results.json", manifest)
    if any(
        row["status"] != "trained"
        for rows in manifest["territories"].values()
        for row in rows.values()
    ):
        raise ValueError(f"Partial run {version}. Previous release retained.")
    verify(root, version)
    activate(reports, version)
    print(version, flush=True)


if __name__ == "__main__":
    train(Path(__file__).resolve().parents[3])
