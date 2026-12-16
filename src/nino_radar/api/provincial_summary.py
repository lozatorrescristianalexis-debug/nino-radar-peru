from collections import Counter


def provincial_summary(rows):
    """Each catalog province counts once, including those without a model."""
    total = len(rows)
    groups = Counter(row.get("cluster") for row in rows)
    majority = next(
        (g for g, count in groups.items() if g is not None and g >= 0 and count * 2 > total),
        None,
    )
    trained = [row for row in rows if row.get("status") == "trained"]
    date = max((row["date"] for row in trained if row.get("date")), default=None)
    flags = [
        row["is_anomaly"]
        for row in trained
        if date and row.get("date") == date and isinstance(row.get("is_anomaly"), bool)
    ]
    evaluated = [
        row
        for row in trained
        if row.get("holdout_days", 0) > 0 and row.get("holdout_rate") is not None
    ]
    days = sum(row["holdout_days"] for row in evaluated)
    unusual_days = sum(round(row["holdout_days"] * row["holdout_rate"]) for row in evaluated)
    return {
        "total": total,
        "groups": [
            {"cluster": cluster, "count": count}
            for cluster, count in sorted(
                groups.items(), key=lambda pair: (pair[0] is None, pair[0])
            )
        ],
        "majority_cluster": majority,
        "date": date,
        "unusual": sum(flags),
        "typical": len(flags) - sum(flags),
        "holdout_days": days,
        "unusual_days": unusual_days,
        "holdout_rate": unusual_days / days if days else None,
    }
