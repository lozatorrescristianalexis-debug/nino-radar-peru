import numpy as np
from sklearn.metrics import adjusted_rand_score, davies_bouldin_score, silhouette_score


def partition(matrix, labels, validation_labels, minimum):
    covered = labels >= 0
    coverage = float(covered.mean())
    groups = len(set(labels[covered]))
    if coverage < minimum or not 2 <= groups < covered.sum():
        return {"eligible": False, "coverage": coverage}
    return {
        "eligible": True,
        "coverage": coverage,
        "silhouette": float(silhouette_score(matrix[covered], labels[covered])),
        "davies_bouldin": float(davies_bouldin_score(matrix[covered], labels[covered])),
        "stability": float(adjusted_rand_score(labels, validation_labels)),
    }


def alerts(scores, threshold, perturbed):
    # Controlled stress test on standardized climate variables, independent of ENSO labels.
    return {
        "eligible": bool(np.ptp(scores) > 0 and np.isfinite(scores).all()),
        "alert_rate": float(np.mean(scores >= threshold)),
        "stress_detection": float(np.mean(perturbed >= threshold)),
    }
