"""Agrupamiento (Clustering) K-Means y Jerárquico de regímenes climáticos regionales (Parte A)."""

from __future__ import annotations

from pathlib import Path
import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans, AgglomerativeClustering
from sklearn.metrics import silhouette_score

from nino_radar.regimes.profiles import build_regional_profiles


def evaluate_clusters(
    profiles_df: pd.DataFrame | None = None,
    *,
    k_range: range | list[int] = range(2, 6),
    fit_end: str | pd.Timestamp = "2024-06-30",
    processed_dir: Path | str | None = None,
) -> pd.DataFrame:
    """Evalúa diferentes valores de k para K-Means y clustering jerárquico

    usando perfiles climáticos calculados con fechas <= fit_end.
    """
    if profiles_df is None:
        profiles_df = build_regional_profiles(fit_end=fit_end, processed_dir=processed_dir)

    feature_cols = [
        c for c in profiles_df.select_dtypes(include=[np.number]).columns
        if c not in ["region_code"]
    ]

    X = profiles_df[feature_cols].fillna(0).values
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    results = []
    for k in k_range:
        if k >= len(X_scaled):
            continue
        
        km = KMeans(n_clusters=k, random_state=42, n_init=10)
        km_labels = km.fit_predict(X_scaled)
        km_sil = silhouette_score(X_scaled, km_labels) if k > 1 else np.nan

        hc = AgglomerativeClustering(n_clusters=k)
        hc_labels = hc.fit_predict(X_scaled)
        hc_sil = silhouette_score(X_scaled, hc_labels) if k > 1 else np.nan

        results.append({
            "k": k,
            "kmeans_inertia": km.inertia_,
            "kmeans_silhouette": km_sil,
            "hierarchical_silhouette": hc_sil,
        })

    return pd.DataFrame(results)


def fit_clusters(
    n_clusters: int = 3,
    method: str = "kmeans",
    profiles_df: pd.DataFrame | None = None,
    *,
    fit_end: str | pd.Timestamp = "2024-06-30",
    processed_dir: Path | str | None = None,
) -> tuple[pd.DataFrame, object, StandardScaler]:
    """Ajusta K-Means o Clustering Jerárquico utilizando perfiles climáticos

    filtrados estrictamente con fechas <= fit_end para evitar fuga de datos.
    """
    if profiles_df is None:
        profiles_df = build_regional_profiles(fit_end=fit_end, processed_dir=processed_dir)

    feature_cols = [
        c for c in profiles_df.select_dtypes(include=[np.number]).columns
        if c not in ["region_code"]
    ]

    X = profiles_df[feature_cols].fillna(0).values
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    if method == "kmeans":
        model = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        labels = model.fit_predict(X_scaled)
    elif method == "hierarchical":
        model = AgglomerativeClustering(n_clusters=n_clusters)
        labels = model.fit_predict(X_scaled)
    else:
        raise ValueError(f"Método de clustering no soportado: {method}")

    result_df = profiles_df.copy()
    result_df["cluster"] = labels

    return result_df, model, scaler
