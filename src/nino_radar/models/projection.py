from sklearn.decomposition import PCA
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def projection(profiles):
    pipeline = make_pipeline(StandardScaler(), PCA(n_components=2))
    return pipeline, pipeline.fit_transform(profiles)
