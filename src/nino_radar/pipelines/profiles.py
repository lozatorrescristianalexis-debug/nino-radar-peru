import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from nino_radar.metrics.territorial import partition
from nino_radar.models.projection import projection
from nino_radar.models.regimes import candidates
from nino_radar.registry.releases import save_candidate
from nino_radar.selection.selector import select

COLUMNS = ["tmean", "tmax", "tmin", "precip_sum", "soil_moisture", "rainy_days"]


def fit_profiles(frame, level, directory, dates, settings):
    key = level + "_code"
    periods = frame.set_index("date").sort_index().loc[dates["fit_start"] : dates["fit_end"]]
    limit = pd.Timestamp(settings["validation_start"])
    train = periods.loc[periods.index < limit].groupby(key)[COLUMNS].mean()
    valid = periods.loc[periods.index >= limit].groupby(key)[COLUMNS].mean().loc[train.index]
    scaler = StandardScaler().fit(train)
    matrix = scaler.transform(train)
    metrics, labels = {}, {}
    for name, model in candidates(settings):
        assigned = model.fit_predict(matrix)
        future = clone(model).fit_predict(scaler.transform(valid))
        metrics[name] = partition(matrix, assigned, future, settings["min_cluster_coverage"])
        labels[name] = assigned
        save_candidate(
            directory, name, {"pipeline": make_pipeline(scaler, model), "ids": list(train.index)}
        )
    winner = select(metrics, "clustering")
    pca, coords = projection(train)
    save_candidate(directory, "pca", pca)
    train.to_csv(directory / "profiles.csv")
    rows = {
        key: {"cluster": int(label), "pc1": float(x), "pc2": float(y)}
        for key, label, (x, y) in zip(train.index, labels[winner], coords)
    }
    return rows, {
        "model": winner,
        "validation": metrics,
        "features": COLUMNS,
        "explained_variance": np.asarray(pca[-1].explained_variance_ratio_).tolist(),
    }
