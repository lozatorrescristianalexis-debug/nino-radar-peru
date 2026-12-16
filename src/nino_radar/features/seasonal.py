"""Monthly local climate normals learned exclusively from the reference period."""


def fit_normals(frame):
    groups = frame.groupby(frame.index.month)
    if groups.ngroups != 12:
        raise ValueError("Incomplete seasonal baseline")
    return groups.mean(), groups.std(ddof=0).clip(lower=1e-6)


def transform(frame, normals):
    means, scales = normals
    months = frame.index.month
    return (frame.to_numpy() - means.loc[months].to_numpy()) / scales.loc[months].to_numpy()
