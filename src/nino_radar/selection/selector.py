def select(metrics, task, quantile=None):
    eligible = [name for name, row in metrics.items() if row["eligible"]]
    if not eligible:
        raise ValueError(f"No eligible candidate for {task}")

    def ordering(name):
        row = metrics[name]
        if task == "clustering":
            return (-row["stability"], -row["silhouette"], row["davies_bouldin"], name)
        return (-(row["stress_detection"] - abs(row["alert_rate"] - (1 - quantile))), name)

    return min(eligible, key=ordering)
