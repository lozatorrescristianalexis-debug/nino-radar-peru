from __future__ import annotations

import time

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

from .features import ANOMALY_VARIABLES


def _matrix(
    frame: pd.DataFrame,
    variables: list[str] | tuple[str, ...] | None = None,
) -> np.ndarray:
    selected = list(variables or ANOMALY_VARIABLES)
    return frame[selected].to_numpy(dtype=float)


def seleccionar_isolation_forest(
    part2: pd.DataFrame,
    fit_part1: pd.DataFrame,
    variables: list[str] | tuple[str, ...] | None = None,
) -> tuple[dict, list[dict]]:
    x_part1 = _matrix(fit_part1, variables)
    x_part2 = _matrix(part2, variables)
    scaler = StandardScaler()
    scaler.fit(x_part1)
    part1_scaled = scaler.transform(x_part1)
    part2_scaled = scaler.transform(x_part2)

    part2_sample_size = min(30_000, len(part2_scaled))
    rng = np.random.default_rng(42)
    part2_sample = rng.choice(
        len(part2_scaled),
        size=part2_sample_size,
        replace=False,
    )
    part2_scaled = part2_scaled[part2_sample]

    selection = []
    best = None
    for n_estimators in (100, 200, 300):
        for max_samples in (256, 512, 1024):
            seed_scores = []
            seed_month_rates = []
            seed_dates = part2.iloc[part2_sample]["date"].to_numpy()
            for seed in range(5):
                model = IsolationForest(
                    n_estimators=n_estimators,
                    max_samples=max_samples,
                    contamination=0.02,
                    random_state=42 + seed,
                    n_jobs=-1,
                )
                model.fit(part1_scaled)
                scores = -model.score_samples(part2_scaled)
                flags = model.predict(part2_scaled) == -1
                seed_scores.append(scores)
                dates = pd.to_datetime(seed_dates)
                months = pd.DataFrame({"date": dates, "anomaly": flags})
                seed_month_rates.append(months.assign(month=months["date"].dt.to_period("M")).groupby("month")["anomaly"].mean().to_numpy())

            correlations = []
            for left in range(5):
                for right in range(left + 1, 5):
                    correlations.append(
                        float(spearmanr(seed_scores[left], seed_scores[right]).statistic)
                    )
            mean_correlation = float(np.mean(correlations))
            monthly_variation = float(
                np.mean(
                    [
                        np.std(rates, ddof=0)
                        for rates in np.array(seed_month_rates, dtype=object)
                        if len(rates) > 0
                    ]
                )
            )
            stability = mean_correlation - monthly_variation
            row = {
                "n_estimators": n_estimators,
                "max_samples": max_samples,
                "mean_spearman": mean_correlation,
                "monthly_rate_variation": monthly_variation,
                "stability": stability,
            }
            selection.append(row)
            if best is None or stability > best["stability"]:
                best = row

    params = {
        "n_estimators": best["n_estimators"],
        "max_samples": best["max_samples"],
        "contamination": 0.02,
    }
    return params, selection


def ajustar_detector(
    train: pd.DataFrame,
    part1: pd.DataFrame,
    part2: pd.DataFrame,
    variables: list[str] | tuple[str, ...] | None = None,
) -> tuple[IsolationForest, StandardScaler, np.ndarray, np.ndarray, dict]:
    params, selection = seleccionar_isolation_forest(part2, part1, variables)
    scaler = StandardScaler()
    train_scaled = scaler.fit_transform(_matrix(train, variables))
    model = IsolationForest(
        n_estimators=params["n_estimators"],
        max_samples=params["max_samples"],
        contamination=params["contamination"],
        random_state=42,
        n_jobs=-1,
    )
    model.fit(train_scaled)
    train_scores = -model.score_samples(train_scaled)
    thresholds = {
        contamination: float(np.percentile(train_scores, 100 * (1 - contamination)))
        for contamination in (0.01, 0.02, 0.05, 0.10)
    }
    return model, scaler, train_scores, thresholds, {
        "params": params,
        "selection": selection,
    }


def predecir_isolation(
    model: IsolationForest,
    scaler: StandardScaler,
    frame: pd.DataFrame,
    threshold: float,
    variables: list[str] | tuple[str, ...] | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    scaled = scaler.transform(_matrix(frame, variables))
    scores = -model.score_samples(scaled)
    flags = scores >= threshold
    return scores, flags


def contrastes_z(
    frame: pd.DataFrame,
    training: pd.DataFrame,
    variables: list[str] | tuple[str, ...] | None = None,
) -> np.ndarray:
    selected = list(variables or ANOMALY_VARIABLES)
    return ((frame[selected].abs() > 3.0).any(axis=1)).to_numpy(dtype=bool)


def contrastes_iqr(
    frame: pd.DataFrame,
    training: pd.DataFrame,
    variables: list[str] | tuple[str, ...] | None = None,
) -> np.ndarray:
    outlier = np.zeros(len(frame), dtype=bool)
    for variable in list(variables or ANOMALY_VARIABLES):
        q1 = training[variable].quantile(0.25)
        q3 = training[variable].quantile(0.75)
        iqr = q3 - q1
        outlier |= (
            (frame[variable] < q1 - 1.5 * iqr)
            | (frame[variable] > q3 + 1.5 * iqr)
        ).to_numpy()
    return outlier


def contraste_knn(
    frame: pd.DataFrame,
    training: pd.DataFrame,
    k: int = 20,
    sample_size: int = 30_000,
    variables: list[str] | tuple[str, ...] | None = None,
) -> tuple[np.ndarray, float, float, np.ndarray]:
    started = time.perf_counter()
    rng = np.random.default_rng(42)
    training_matrix = _matrix(training, variables)
    if len(training_matrix) > sample_size:
        indices = rng.choice(len(training_matrix), size=sample_size, replace=False)
        training_matrix = training_matrix[indices]

    scaler = StandardScaler()
    training_scaled = scaler.fit_transform(training_matrix)
    frame_scaled = scaler.transform(_matrix(frame, variables))
    neighbors = NearestNeighbors(n_neighbors=k, n_jobs=-1)
    neighbors.fit(training_scaled)
    training_distances = neighbors.kneighbors(training_scaled, return_distance=True)[0][:, -1]
    threshold = float(np.percentile(training_distances, 98))
    frame_distances = neighbors.kneighbors(frame_scaled, return_distance=True)[0][:, -1]
    elapsed = time.perf_counter() - started
    return frame_distances >= threshold, threshold, elapsed, frame_distances


def jaccard(left: np.ndarray, right: np.ndarray) -> float:
    union = np.logical_or(left, right).sum()
    if union == 0:
        return 0.0
    return float(np.logical_and(left, right).sum() / union)
