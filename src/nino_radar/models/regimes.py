from sklearn.cluster import DBSCAN, AgglomerativeClustering, KMeans


def candidates(settings):
    for k in settings["clusters"]:
        yield f"kmeans-{k}", KMeans(n_clusters=k, n_init=10, random_state=settings["seed"])
        yield f"hierarchical-{k}", AgglomerativeClustering(n_clusters=k)
    for eps in settings["dbscan_eps"]:
        yield f"dbscan-{eps}", DBSCAN(eps=eps, min_samples=3)
