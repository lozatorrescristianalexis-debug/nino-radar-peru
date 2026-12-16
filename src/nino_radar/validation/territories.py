"""Contrato para una serie diaria local y sus cortes cronológicos."""

import numpy as np
import pandas as pd


def split_series(frame, dates, settings):
    frame = frame.set_index("date").sort_index()
    start, end, hold = map(
        pd.Timestamp, (dates["fit_start"], dates["fit_end"], dates["holdout_start"])
    )
    validation = pd.Timestamp(settings["validation_start"])
    if not start < validation <= end < hold:
        raise ValueError("Invalid chronological split")
    frame = frame.loc[start:, ["tmax", "tmin", "precip", "soil_moisture"]]
    frame = daily_features(frame.reset_index())
    train = frame.loc[frame.index < validation]
    valid = frame.loc[validation:end]
    test = frame.loc[hold:]
    if len(train) < settings["min_training_days"] or min(len(valid), len(test)) < 30:
        raise ValueError("Insufficient temporal coverage")
    return train, valid, test


def daily_features(frame):
    frame = frame.set_index("date").sort_index()[["tmax", "tmin", "precip", "soil_moisture"]].copy()
    if (
        frame.index.has_duplicates
        or not frame.index.to_series().diff().dropna().eq(pd.Timedelta(days=1)).all()
    ):
        raise ValueError("Duplicate or missing daily observation")
    if not np.isfinite(frame).all().all():
        raise ValueError("Missing climate measurements")
    frame["rain_7d"] = frame.precip.rolling(7).sum()
    frame["rain_30d"] = frame.pop("precip").rolling(30).sum()
    return frame.dropna()
