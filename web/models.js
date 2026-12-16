const element = (id) => document.getElementById(id);
const percent = (value) => (100 * value).toFixed(1) + "%";

function table(id, rows) {
  const body = element(id);
  body.replaceChildren();
  for (const values of rows) {
    const row = body.insertRow();
    for (const value of values) row.insertCell().textContent = value;
  }
}

async function loadModels() {
  const read = async (path) => {
    const response = await fetch(path);
    if (!response.ok) throw new Error("Model results are unavailable.");
    return response.json();
  };
  const [release, regions, provinces] = await Promise.all(
    ["/api/models/active", "/api/regions", "/api/provinces"].map(read)
  );
  const catalogs = { region: regions.regions, province: provinces.provinces };
  element("release").textContent = release.version;

  function render() {
    const level = element("level").value;
    const item = release.territories[level][element("territory").value];
    const profiles = release.regimes[level];
    element("prediction").textContent =
      `${item.date} · ${item.model} · ${item.is_anomaly ? "Anomaly" : "Typical"} · Score ${item.score.toFixed(3)} · Threshold ${item.threshold.toFixed(3)} · Holdout alert rate ${percent(item.holdout_rate)}`;
    table("detectors", Object.entries(item.validation).map(([name, m]) =>
      [name, percent(m.alert_rate), percent(m.stress_detection)]));
    element("profile").textContent = `${profiles.model} · ${item.cluster === -1 ? "Density noise" : "Cluster " + item.cluster} · PCA (2D) explained variance ${percent(profiles.explained_variance.reduce((a,b) => a+b, 0))}`;
    table("clusters", Object.entries(profiles.validation).map(([name, m]) =>
      [name, percent(m.coverage), m.silhouette?.toFixed(3) ?? "Ineligible", m.stability?.toFixed(3) ?? "—"]));
  }

  function changeLevel() {
    const level = element("level").value;
    element("territory").replaceChildren(...catalogs[level].map((item) =>
      new Option(item[level] + " · " + item[level + "_code"], item[level + "_code"])));
    render();
  }
  element("level").onchange = changeLevel;
  element("territory").onchange = render;
  changeLevel();
}

loadModels().catch((error) => { element("release").textContent = error.message; });
