"""Reducción de dimensionalidad mediante PCA para perfiles climáticos regionales (Parte A)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler

from nino_radar.regimes.profiles import build_regional_profiles


def fit_pca_reduction(
    n_components: int = 2,
    profiles_df: pd.DataFrame | None = None,
    *,
    fit_end: str | pd.Timestamp = "2024-06-30",
    processed_dir: Path | str | None = None,
) -> tuple[pd.DataFrame, PCA, StandardScaler]:
    """Ajusta un modelo PCA utilizando perfiles climáticos regionales

    calculados estrictamente con fechas <= fit_end para evitar fuga de datos.
    Retorna el DataFrame proyectado en las componentes principales, el modelo PCA y el escalador.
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

    pca = PCA(n_components=n_components, random_state=42)
    X_pca = pca.fit_transform(X_scaled)

    result_df = profiles_df[["region_code", "region"]].copy()
    for i in range(n_components):
        result_df[f"PC{i+1}"] = X_pca[:, i]

    return result_df, pca, scaler


def transform_pca_reduction(
    df_to_transform: pd.DataFrame,
    pca: PCA,
    scaler: StandardScaler,
) -> pd.DataFrame:
    """Proyecta un nuevo conjunto de datos climáticos utilizando el modelo PCA y escalador

    ajustados previamente, sin introducir fuga de datos.
    """
    feature_cols = [
        c for c in df_to_transform.select_dtypes(include=[np.number]).columns
        if c not in ["region_code"]
    ]

    X = df_to_transform[feature_cols].fillna(0).values
    X_scaled = scaler.transform(X)
    X_pca = pca.transform(X_scaled)

    result_df = (
        df_to_transform[["region_code", "region"]].copy()
        if "region_code" in df_to_transform.columns
        else pd.DataFrame()
    )
    for i in range(pca.n_components_):
        result_df[f"PC{i+1}"] = X_pca[:, i]

    return result_df
