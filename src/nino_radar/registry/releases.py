"""Immutable candidate bundles and atomic publication of a serving snapshot."""

import json
import os
from pathlib import Path
from uuid import uuid4

import joblib


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid4().hex}")
    temporary.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2))
    os.replace(temporary, path)


def save_candidate(directory, name, bundle):
    directory.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, directory / f"{name}.joblib", compress=2)


def activate(reports, version):
    if Path(version).name != version:
        raise ValueError("Invalid version")
    path = reports / "territorial" / version / "results.json"
    snapshot = json.loads(path.read_text())
    if snapshot["version"] != version or not snapshot["territories"]:
        raise ValueError("Incomplete snapshot")
    levels = snapshot["territories"]
    if set(levels) != {"region", "province"} or any(
        not rows or any(row.get("status") != "trained" for row in rows.values())
        for rows in levels.values()
    ):
        raise ValueError("Cannot activate partial coverage")
    write_json(reports / "active.json", {"version": version})
