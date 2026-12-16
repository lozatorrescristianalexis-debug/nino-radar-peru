const element = (id) => document.getElementById(id);
const number = (value) =>
  Number.isFinite(value)
    ? value.toLocaleString("es-PE", { maximumFractionDigits: 3 })
    : "—";
const percent = (value) =>
  Number.isFinite(value)
    ? (100 * value).toLocaleString("es-PE", { maximumFractionDigits: 1 }) + " %"
    : "—";

function table(id, rows, selected) {
  const body = element(id);
  body.replaceChildren();
  for (const [name, ...metrics] of rows) {
    const row = body.insertRow();
    if (name === selected) row.className = "winner";
    for (const value of [
      name === selected ? name + " · elegido" : name,
      ...metrics,
    ])
      row.insertCell().textContent = value;
  }
}

async function loadModels() {
  const read = async (path) => {
    const response = await fetch(path);
    if (!response.ok)
      throw new Error("La evaluación de modelos no está disponible.");
    return response.json();
  };
  const [release, regions, provinces] = await Promise.all(
    ["/api/models/active", "/api/regions", "/api/provinces"].map(read),
  );
  const catalogs = { region: regions.regions, province: provinces.provinces };
  const params = new URLSearchParams(location.search);
  if (params.get("level") === "province") element("level").value = "province";
  element("release").textContent = "Versión evaluada · " + release.version;

  function render() {
    const level = element("level").value;
    const code = element("territory").value;
    const item = release.territories[level]?.[code];
    const profiles = release.regimes[level];
    element("return").href = "/?" + new URLSearchParams({ [level]: code });
    element("prediction").textContent =
      item?.status === "trained"
        ? `${item.date} · ${item.is_anomaly ? "Condiciones inusuales" : "Condiciones habituales"}. El detector ${item.model} obtuvo ${number(item.score)} frente a un umbral de ${number(item.threshold)}. En el periodo de evaluación marcó ${percent(item.holdout_rate)} de los días.`
        : "Sin resultado local para este territorio.";
    table(
      "detectors",
      Object.entries(item?.validation || {}).map(([name, m]) => [
        name,
        percent(m.alert_rate),
        percent(m.stress_detection),
      ]),
      item?.model,
    );
    const group = climateProfile(level, item?.cluster).label;
    element("profile").textContent =
      group +
      (profiles
        ? " · " +
          profiles.model +
          ". La proyección en dos dimensiones resume " +
          percent(profiles.explained_variance.reduce((a, b) => a + b, 0)) +
          " de la variación entre territorios."
        : "");
    const summary =
      level === "region"
        ? regions.regions.find((r) => r.region_code === code)
            ?.provincial_summary
        : null;
    element("province-summary").hidden = !summary;
    if (summary) {
      element("province-summary").textContent = [
        "Mayoría provincial: " + provincialReading(summary, "clusters").label,
        provincialBreakdown(summary),
        "Señal inusual: " +
          summary.unusual +
          "/" +
          summary.total +
          " provincias (" +
          (summary.date || "—") +
          ")",
        "Días provinciales inusuales: " + percent(summary.holdout_rate),
      ].join(" · ");
    }
    table(
      "clusters",
      Object.entries(profiles?.validation || {}).map(([name, m]) => [
        name,
        percent(m.coverage),
        m.eligible ? number(m.silhouette) : "No elegible",
        number(m.stability),
      ]),
      profiles?.model,
    );
  }

  function changeLevel(selected) {
    const level = element("level").value;
    const items = catalogs[level];
    element("territory").replaceChildren(
      ...items.map(
        (item) =>
          new Option(
            item[level] + (level === "province" ? " · " + item.region : ""),
            item[level + "_code"],
          ),
      ),
    );
    if (items.some((item) => item[level + "_code"] === selected))
      element("territory").value = selected;
    render();
  }
  element("level").onchange = () => changeLevel();
  element("territory").onchange = render;
  changeLevel(params.get("territory"));
}
loadModels().catch(() => {
  element("release").textContent =
    "La evaluación de modelos no está disponible.";
});
