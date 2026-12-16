// Cluster IDs belong to the model trained at one territorial level.
const profileColors = {
  region: ["#A3E635", "#9C92DB", "#67B9C6", "#EDAB69", "#DA94BB"],
  province: ["#7FA8D9", "#DC9DB5", "#A7BF82", "#E4BD82", "#A29BC6"],
};

function climateProfile(level, cluster, lang = "es") {
  const es = lang === "es";
  if (!Number.isInteger(cluster))
    return {
      label: es ? "Sin clasificación" : "Unavailable",
      color: "#D5D8DE",
    };
  if (cluster < 0)
    return { label: es ? "Sin grupo afín" : "Ungrouped", color: "#9CA3AF" };
  const names =
    level === "province"
      ? ["Grupo provincial", "Provincial group"]
      : ["Grupo regional", "Regional group"];
  const colors = profileColors[level];
  return {
    label: names[es ? 0 : 1] + " " + cluster,
    color: colors[cluster % colors.length],
  };
}

// A majority must cover more than half of all provinces in the region.
function provincialReading(summary, kind, lang = "es") {
  const es = lang === "es";
  const unknown = {
    label: es ? "Datos insuficientes" : "Insufficient data",
    color: "#D5D8DE",
    key: "missing",
  };
  if (!summary?.total) return unknown;
  const total = summary.total;
  const groups = summary.groups;
  if (kind === "clusters" && Number.isInteger(summary.majority_cluster))
    return climateProfile("province", summary.majority_cluster, lang);
  if (kind === "signal") {
    if (summary.unusual * 2 > total)
      return {
        label: es ? "Inusual" : "Unusual",
        color: "#E99A67",
        key: "unusual",
      };
    if (summary.typical * 2 > total)
      return {
        label: es ? "Habitual" : "Typical",
        color: "#A3E635",
        key: "typical",
      };
    if (summary.typical + summary.unusual < total) return unknown;
  } else {
    if (groups.some((g) => g.cluster == null)) return unknown;
    if (groups.length === 1 && groups[0].cluster < 0)
      return climateProfile("province", -1, lang);
    const counts = groups
      .filter((g) => g.cluster >= 0)
      .map((g) => g.count)
      .sort((a, b) => b - a);
    if (
      counts.length < 2 ||
      counts[0] !== counts[1] ||
      groups.some((g) => g.cluster < 0)
    )
      return {
        label: es ? "Sin mayoría" : "No majority",
        color: "#C4B6A2",
        key: "mixed",
      };
  }
  return { label: es ? "Empate" : "Tie", color: "#BAABCA", key: "mixed" };
}

function provincialBreakdown(summary, lang = "es") {
  if (!summary?.total) return "";
  return summary.groups
    .map(
      ({ cluster, count }) =>
        climateProfile("province", cluster, lang).label +
        " · " +
        count +
        "/" +
        summary.total,
    )
    .join("　");
}
