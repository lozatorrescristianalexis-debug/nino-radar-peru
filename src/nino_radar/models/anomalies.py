"""Both detectors return larger scores for more unusual observations."""

from sklearn.ensemble import IsolationForest
from sklearn.neighbors import NearestNeighbors


def candidates(settings):
    for k in settings["neighbors"]:
        yield f"knn-{k}", NearestNeighbors(n_neighbors=k)
    for trees in settings["forest_trees"]:
        yield f"forest-{trees}", IsolationForest(n_estimators=trees, random_state=settings["seed"])


def score(model, features):
    if isinstance(model, NearestNeighbors):
        return model.kneighbors(features)[0][:, -1]
    return -model.score_samples(features)
