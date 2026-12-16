import numpy as np
import pandas as pd

from nino_radar.features.seasonal import fit_normals, transform
from nino_radar.metrics.territorial import alerts
from nino_radar.models.anomalies import candidates, score
from nino_radar.registry.releases import save_candidate
from nino_radar.selection.selector import select
from nino_radar.validation.territories import split_series


def fit_local(frame, directory, dates, settings):
    train, valid, test = split_series(frame, dates, settings)
    normals = fit_normals(train)
    x = transform(train, normals)
    # Disjoint calibration days avoid counting a KNN observation as its own neighbor.
    rng = np.random.default_rng(settings["seed"])
    order = rng.permutation(len(x))
    reference, calibration = np.array_split(order, 2)
    reference = reference[: settings["reference_size"]]
    validation = transform(valid, normals)
    stress = validation[::7].copy()
    stress[:, 0] += 4  # Four local standard deviations warmer than observed.
    metrics, bundles = {}, {}
    for name, detector in candidates(settings):
        detector.fit(x[reference])
        threshold = float(np.quantile(score(detector, x[calibration]), settings["alert_quantile"]))
        metrics[name] = alerts(score(detector, validation), threshold, score(detector, stress))
        bundle = {
            "model": detector,
            "threshold": threshold,
            "normals": normals,
            "features": list(train),
        }
        save_candidate(directory, name, bundle)
        bundles[name] = bundle
    winner = select(metrics, "anomaly", settings["alert_quantile"])
    selected = bundles[winner]
    holdout = transform(test, normals)
    pd.DataFrame(holdout, index=test.index, columns=train.columns).to_csv(
        directory / "holdout_features.csv.gz", float_format="%.9g"
    )
    scores = score(selected["model"], holdout)
    return {
        "model": winner,
        "validation": metrics,
        "threshold": selected["threshold"],
        "score": float(scores[-1]),
        "is_anomaly": bool(scores[-1] >= selected["threshold"]),
        "date": str(test.index[-1].date()),
        "holdout_rate": float(np.mean(scores >= selected["threshold"])),
        "train_days": len(train),
        "reference_days": len(reference),
        "holdout_days": len(test),
    }
