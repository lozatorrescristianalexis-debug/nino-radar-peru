"""Score new observations using the exact feature order and normals of a local detector."""

import pandas as pd

from nino_radar.features.seasonal import transform
from nino_radar.models.anomalies import score
from nino_radar.validation.territories import daily_features


def predict(frame, bundle):
    features = daily_features(frame)
    values = transform(features[bundle["features"]], bundle["normals"])
    scores = score(bundle["model"], values)
    return pd.DataFrame(
        {"score": scores, "is_anomaly": scores >= bundle["threshold"]}, index=features.index
    )
