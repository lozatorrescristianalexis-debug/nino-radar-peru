"""Inspect, verify or reactivate a territorial model release from the repository root."""

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from nino_radar.data.loader import load_provinces_metadata, load_regions_metadata
from nino_radar.data.territories import daily_groups
from nino_radar.pipelines.predict import predict


def verify(root, version):
    if not version or Path(version).name != version:
        raise ValueError("Invalid release id")
    reports = root / "reports"
    snapshot = json.loads((reports / "territorial" / version / "results.json").read_text())
    directory = root / "models/runs" / version
    data = root / "data/processed"

    regions = set(load_regions_metadata(data).region_code)
    provinces = set(load_provinces_metadata(data).province_code)
    for level, expected in (("region", regions), ("province", provinces)):
        results = snapshot["territories"][level]
        if snapshot["version"] != version or set(results) != expected:
            raise ValueError(f"Release catalog mismatch for {level}")
        seen = set()
        for code, frame in daily_groups(data, level, sorted(regions)):
            result = results[code]
            if result["status"] != "trained" or code in seen:
                raise ValueError(f"Invalid training status for {code}")
            seen.add(code)

            bundle = joblib.load(directory / level / code / (result["model"] + ".joblib"))
            predictions = predict(frame, bundle).loc[snapshot["dates"]["holdout_start"] :]
            scores = predictions.score.to_numpy()
            np.testing.assert_allclose(scores[-1], result["score"])
            np.testing.assert_allclose(
                (scores >= bundle["threshold"]).mean(), result["holdout_rate"]
            )
            if any(
                not (directory / level / code / f"{name}.joblib").is_file()
                for name in result["validation"]
            ):
                raise ValueError(f"Missing candidate for {code}")
        if seen != expected:
            raise ValueError(f"Incomplete verification for {level}")
        profiles = directory / level / "profiles"
        for candidate in [*snapshot["regimes"][level]["validation"], "pca"]:
            if not (profiles / f"{candidate}.joblib").is_file():
                raise ValueError(f"Missing profile model {candidate}")
        table = pd.read_csv(profiles / "profiles.csv", index_col=0)
        pca = joblib.load(profiles / "pca.joblib")
        coords = pca.transform(table)
        clustering = snapshot["regimes"][level]["model"]
        bundle = joblib.load(profiles / f"{clustering}.joblib")
        if bundle["ids"] != list(table.index) or set(bundle["ids"]) != expected:
            raise ValueError("Profile identity mismatch")
        for code, xy, label in zip(table.index, coords, bundle["pipeline"][-1].labels_):
            row = results[code]
            np.testing.assert_allclose(xy, [row["pc1"], row["pc2"]], atol=1e-9)
            if int(label) != row["cluster"]:
                raise ValueError(f"Cluster mismatch for {code}")
        print(f"Verified {len(seen)} {level} detectors")
