const el = (id) => document.getElementById(id);
const state = {
  lang: "es",
  layer: "signal",
  basis: "provinces",
  focus: null,
  region: null,
  province: null,
  charts: {},
  regions: [],
  provinces: [],
};
const language = (es, en) => (state.lang === "es" ? es : en);
const labels = {
  compareDetectors: ["Comparar detectores", "Compare detectors"],
  monitorDetail: ["Detalle del monitoreo", "Monitor details"],
  navMap: ["Mapa", "Map"],
  navSeries: ["Series", "Trends"],
  modelsLink: ["Modelos", "Models"],
  overview: ["Panorama climático", "Climate overview"],
  ocean: ["Pacífico central", "Central Pacific"],
  coast: ["Pacífico costero", "Coastal Pacific"],
  unusualRegions: ["Regiones con anomalía", "Regions with anomalies"],
  coverage: ["Cobertura territorial", "Territorial coverage"],
  mapTitle: ["Mapa climático", "Climate map"],
  signals: ["Anomalías", "Anomalies"],
  profiles: ["Perfiles", "Profiles"],
  basis: ["Lectura regional", "Regional reading"],
  byProvinces: ["Por provincias", "By province"],
  byModel: ["Modelo regional", "Regional model"],
  frequency: ["Frecuencia", "Frequency"],
  region: ["Región", "Region"],
  province: ["Provincia", "Province"],
  regionSeriesTitle: [
    "Lluvia y temperatura mensual",
    "Monthly rainfall and temperature",
  ],
  modelDetail: ["Detalle del modelo", "Model details"],
  compare: ["Comparar modelos →", "Compare models →"],
  series: ["Series y comparaciones", "Trends and comparisons"],
  trends: ["Evolución", "Trends"],
  groups: ["Grupos climáticos", "Climate groups"],
  records: ["Observaciones", "Observations"],
  ensoChartTitle: ["Temperatura del Pacífico", "Pacific temperature"],
  ensoChartSub: [
    "Diferencia mensual respecto al promedio histórico (°C).",
    "Monthly difference from the historical average (°C).",
  ],
  driftChartTitle: ["Cambios en los datos", "Changes in the data"],
  driftChartSub: [
    "Frecuencia de anomalías y cambio en la distribución de los datos cada 30 días.",
    "Anomaly frequency and changes in the data distribution every 30 days.",
  ],
  members: ["Territorios por grupo", "Territories by group"],
  levelNote: [
    "Cada región se compara con otras regiones y cada provincia con otras provincias.",
    "Each region is compared with other regions and each province with other provinces.",
  ],
  rankingTitle: ["Días inusuales por región", "Unusual days by region"],
  rankingSub: [
    "Resultados del detector regional de referencia desde julio de 2024.",
    "Regional reference detector results since July 2024.",
  ],
  recentTitle: ["Observaciones recientes", "Recent observations"],
  recentSub: [
    "Últimos siete días del registro regional.",
    "Latest seven days of regional records.",
  ],
  onlyAnomalies: ["Solo anomalías", "Anomalies only"],
  colDate: ["Fecha", "Date"],
  colRegion: ["Región", "Region"],
  colScore: ["Puntuación", "Score"],
  colFlag: ["Señal", "Signal"],
  anomalyYes: ["Inusual", "Unusual"],
  anomalyNo: ["Habitual", "Typical"],
  clustersUnavailable: ["Grupos sin datos.", "Group data unavailable."],
  footerText: [
    "Niño Radar Perú · Clima observado · ERA5 / ERA5-Land, NOAA y NASA POWER · Uso académico",
    "Niño Radar Peru · Observed climate · ERA5 / ERA5-Land, NOAA and NASA POWER · Academic use",
  ],
};
function t(key) {
  return language(...labels[key]);
}
const SIGNALS = { typical: "#A3E635", unusual: "#E99A67", missing: "#9CA3AF" };
function fmtPct(v) {
  return Number.isFinite(v) ? fmtNum(v * 100, 1) + "%" : "—";
}
function fmtNum(v, digits = 2, signed = false) {
  return Number.isFinite(v)
    ? v.toLocaleString(language("es-PE", "en-US"), {
        maximumFractionDigits: digits,
        signDisplay: signed ? "exceptZero" : "auto",
      })
    : "—";
}
function dateText(date, month = false) {
  if (!date) return "—";
  return new Date(date + "T12:00:00Z").toLocaleDateString(
    language("es-PE", "en-US"),
    {
      month: "short",
      year: "numeric",
      day: month ? undefined : "numeric",
      timeZone: "UTC",
    },
  );
}
async function fetchJson(url) {
  try {
    const res = await fetch(url);
    return res.ok ? await res.json() : null;
  } catch {
    return null;
  }
}
function signal(m) {
  if (m?.status !== "trained" || typeof m.is_anomaly !== "boolean")
    return ["missing", language("Sin lectura", "Unavailable")];
  return m.is_anomaly
    ? ["unusual", t("anomalyYes")]
    : ["typical", t("anomalyNo")];
}
function colorForRate(rate) {
  if (!Number.isFinite(rate)) return SIGNALS.missing;
  if (rate >= 0.2) return "#C66B54";
  if (rate >= 0.1) return "#EDAB69";
  if (rate >= 0.05) return "#C4B8DE";
  return "#8CBAC6";
}
function sparkline(id, values, color) {
  const nums = values.slice(-18).filter(Number.isFinite);
  if (nums.length < 2) return;
  const min = Math.min(...nums),
    range = Math.max(...nums) - min || 1;
  const line = document.createElementNS(
    "http://www.w3.org/2000/svg",
    "polyline",
  );
  line.setAttribute(
    "points",
    nums
      .map((v, i) =>
        [2 + (86 * i) / (nums.length - 1), 25 - (22 * (v - min)) / range].join(
          ",",
        ),
      )
      .join(" "),
  );
  line.setAttribute("fill", "none");
  line.setAttribute("stroke", color);
  line.setAttribute("stroke-width", "2");
  el(id).replaceChildren(line);
}
function renderKpis() {
  const latest = state.enso?.latest;
  if (latest) {
    el("kpi-nino34").textContent = fmtNum(latest.nino34_anom, 2, true) + " °C";
    el("kpi-coast").textContent = fmtNum(latest.nino12_anom, 2, true) + " °C";
    const period =
      language("vs. promedio · ", "vs. average · ") +
      dateText(latest.date, true);
    el("kpi-enso-sub").textContent = period;
    sparkline(
      "pacific-trend",
      state.enso.series.map((p) => p.nino34_anom),
      "#A3E635",
    );
    sparkline(
      "coastal-trend",
      state.enso.series.map((p) => p.nino12_anom),
      "#C3B2F5",
    );
    el("coast-month").textContent = period;
  }
  const provinceBasis = state.basis === "provinces";
  const readings = state.regions
    .map((r) =>
      provinceBasis
        ? provincialReading(r.provincial_summary, "signal", state.lang).key
        : signal(r.local_model)[0],
    )
    .filter((key) => key !== "missing");
  el("kpi-anom-rate").textContent = readings.length
    ? readings.filter((key) => key === "unusual").length +
      " / " +
      readings.length
    : "—";
  el("kpi-anom-sub").textContent = provinceBasis
    ? language(
        "con mayoría provincial inusual",
        "with a provincial anomaly majority",
      )
    : t("byModel");
  const coverage = state.status?.data_coverage;
  el("kpi-coverage").textContent = coverage ? coverage.n_provinces : "—";
  el("kpi-coverage-sub").textContent = coverage
    ? language("provincias en ", "provinces in ") +
      coverage.n_regions +
      language(" regiones", " regions")
    : "";
  el("asof").textContent = coverage
    ? language("Datos hasta el ", "Data through ") + dateText(coverage.date_max)
    : "";
}
function initMap() {
  state.map = L.map("peru-map", {
    zoomSnap: 0.25,
    scrollWheelZoom: false,
    zoomControl: false,
  });
  L.control.zoom({ position: "topright" }).addTo(state.map);
  const root = "https://server.arcgisonline.com/ArcGIS/rest/services/";
  const tile = (name) =>
    L.tileLayer(root + name + "/MapServer/tile/{z}/{y}/{x}", {
      attribution: "Tiles © Esri",
      maxZoom: 13,
    });
  const terrain = tile("World_Topo_Map").addTo(state.map);
  L.control
    .layers(
      {
        Topográfico: terrain,
        Satélite: tile("World_Imagery"),
        Relieve: tile("Ocean/World_Ocean_Base"),
      },
      null,
      { position: "topright" },
    )
    .addTo(state.map);
}
function activeRows() {
  return state.focus
    ? state.provinces.filter((p) => p.region_code === state.focus)
    : state.regions;
}
function provincesOfRegion() {
  return state.provinces.filter(
    (p) => p.region_code === state.region?.region_code,
  );
}
function mapKey(row) {
  const model = row?.local_model;
  if (!row?.province_code && state.basis === "provinces") {
    if (state.layer === "anomaly_rate") {
      const rate = row.provincial_summary?.holdout_rate;
      return [colorForRate(rate), fmtPct(rate)];
    }
    const reading = provincialReading(
      row.provincial_summary,
      state.layer,
      state.lang,
    );
    return [reading.color, reading.label];
  }
  if (state.layer === "clusters") {
    const group = climateProfile(
      row?.province_code ? "province" : "region",
      model?.cluster,
      state.lang,
    );
    return [group.color, group.label];
  }
  if (state.layer === "anomaly_rate")
    return [colorForRate(model?.holdout_rate), fmtPct(model?.holdout_rate)];
  const [key, label] = signal(model);
  return [SIGNALS[key], label];
}
function renderMapLayer(fit = false) {
  const local = Boolean(state.focus);
  el("country").hidden = !local;
  el("map-hint").textContent = local
    ? state.region.region +
      " · " +
      activeRows().length +
      language(" provincias", " provinces")
    : language(
        "Selecciona una región para abrir sus provincias.",
        "Choose a region to open its provinces.",
      );
  el("regional-basis").hidden = !!state.province;
  if (!local && state.basis === "provinces") {
    el("map-hint").textContent =
      state.layer === "anomaly_rate"
        ? language(
            "Días inusuales de las provincias sobre sus días evaluados.",
            "Unusual provincial days as a share of evaluated days.",
          )
        : language(
            "Cada provincia cuenta una vez. Mayoría: más de la mitad.",
            "Each province counts once. A majority is more than half.",
          );
  }
  document.querySelectorAll("[data-layer]").forEach((b) => {
    b.classList.toggle("active", b.dataset.layer === state.layer);
    b.setAttribute("aria-pressed", String(b.dataset.layer === state.layer));
  });
  const rows = activeRows();
  const keys = new Map(
    rows.map((r) => {
      const [color, label] = mapKey(r);
      return [label, color];
    }),
  );
  const legend =
    state.layer === "anomaly_rate"
      ? ["< 5%", "5–<10%", "10–<20%", "≥ 20%"].map((s, i) => [
          s,
          colorForRate([0, 0.05, 0.1, 0.2][i]),
        ])
      : [...keys].sort();
  if (state.layer === "anomaly_rate" && rows.some((r) => mapKey(r)[1] === "—"))
    legend.push(["—", SIGNALS.missing]);
  el("map-legend").replaceChildren(
    ...legend.map(([label, color]) => {
      const tag = document.createElement("span"),
        dot = document.createElement("i");
      dot.style.background = color;
      tag.append(dot, label);
      return tag;
    }),
  );
  if (!state.map) return;
  if (state.geoLayer) state.geoLayer.remove();
  const byId = new Map(
    rows.map((r) => [local ? r.ubigeo_prov : r.ubigeo_dep, r]),
  );
  const lookup = (f) =>
    byId.get(f.properties[local ? "FIRST_IDPR" : "FIRST_IDDP"]);
  const geo = local ? state.geoProv : state.geoDep;
  state.geoLayer = L.geoJSON(geo, {
    filter: (f) => Boolean(lookup(f)),
    style: (f) => {
      const row = lookup(f);
      const selected = row === (local ? state.province : state.region);
      return {
        fillColor: mapKey(row)[0],
        fillOpacity: 0.82,
        color: selected ? "#1F2937" : "white",
        weight: selected ? 2.6 : 1.1,
      };
    },
    onEachFeature: (f, layer) => {
      const row = lookup(f);
      layer.bindTooltip(
        (local ? row.province : row.region) + " · " + mapKey(row)[1],
        { sticky: true },
      );
      layer.on("click", () =>
        local
          ? chooseProvince(row.province_code)
          : chooseRegion(row.region_code, true),
      );
    },
  }).addTo(state.map);
  if (fit) {
    const bounds = state.geoLayer.getBounds();
    if (bounds.isValid())
      state.map.fitBounds(bounds, {
        padding: [12, 12],
        animate: !matchMedia("(prefers-reduced-motion: reduce)").matches,
      });
    else state.map.setView([-9.3, -75], 5);
  }
}
function chooseRegion(code, focus) {
  state.region =
    state.regions.find((r) => r.region_code === code) || state.regions[0];
  state.focus = focus ? state.region?.region_code : null;
  state.province = null;
  renderSelection(true);
}
function chooseProvince(code) {
  state.province =
    provincesOfRegion().find((p) => p.province_code === code) || null;
  const zoom = !state.focus;
  state.focus = state.region?.region_code;
  renderSelection(zoom);
}
function metric(label, value) {
  const box = document.createElement("div"),
    title = document.createElement("span"),
    n = document.createElement("strong");
  box.className = "mini-stat";
  title.textContent = label;
  n.textContent = value;
  box.append(title, n);
  return box;
}
function renderSelection(fit = false) {
  const province = state.province,
    r = province || state.region;
  if (!r) return;
  const model = r.local_model,
    level = province ? "province" : "region";
  el("region-select").value = state.region.region_code;
  el("province-select").replaceChildren(
    new Option(language("Toda la región", "Entire region"), ""),
    ...provincesOfRegion().map((p) => new Option(p.province, p.province_code)),
  );
  el("province-select").value = province?.province_code || "";
  el("inspector-title").textContent = r[level];
  el("inspector-meta").textContent =
    (province ? state.region.region : r.macroregion) +
    " · " +
    dateText(model?.date);
  const summary = state.region.provincial_summary;
  const useSummary = !province && state.basis === "provinces";
  const localSignal = signal(model);
  const reading = provincialReading(summary, "signal", state.lang);
  const group = useSummary
    ? provincialReading(summary, "clusters", state.lang)
    : climateProfile(level, model?.cluster, state.lang);
  el("local-result").className = useSummary ? reading.key : localSignal[0];
  el("local-result").textContent = useSummary ? reading.label : localSignal[1];
  if (useSummary)
    el("inspector-meta").textContent =
      r.macroregion +
      " · " +
      t("byProvinces") +
      " · " +
      dateText(summary?.date);
  el("stats").replaceChildren(
    metric(
      useSummary
        ? language("Mayoría provincial", "Provincial majority")
        : language("Grupo climático", "Climate group"),
      group.label,
    ),
    metric(
      useSummary
        ? language("Días provinciales inusuales", "Unusual provincial days")
        : language(
            "Días inusuales en evaluación",
            "Unusual days in evaluation",
          ),
      fmtPct(useSummary ? summary?.holdout_rate : model?.holdout_rate),
    ),
  );
  el("composition").hidden = !!province || !summary?.total;
  if (!el("composition").hidden) {
    const observed = summary.unusual + summary.typical;
    const missing = summary.total - observed;
    const missingText = missing
      ? language(" · sin lectura: ", " · missing: ") + missing
      : "";
    el("composition").textContent =
      provincialBreakdown(summary, state.lang) +
      " · " +
      language("Señal inusual en ", "Unusual signal in ") +
      summary.unusual +
      "/" +
      summary.total +
      language(" provincias", " provinces") +
      missingText;
  }
  el("regional-model").hidden = !!province;
  el("regional-model").textContent = [
    t("byModel"),
    climateProfile("region", state.region.local_model?.cluster, state.lang)
      .label,
    signal(state.region.local_model)[1],
    fmtPct(state.region.local_model?.holdout_rate),
  ].join(" · ");
  el("score-detail").textContent =
    language(
      "El perfil reúne territorios de clima similar. ",
      "A profile groups territories with similar climates. ",
    ) +
    (model?.status === "trained"
      ? model.model +
        " · " +
        language("Puntuación ", "Score ") +
        fmtNum(model.score, 3) +
        " · " +
        language("Umbral ", "Threshold ") +
        fmtNum(model.threshold, 3)
      : "");
  const z = province ? null : r.latest_anomaly?.z;
  el("region-deviations").hidden = !z;
  if (z) {
    const rows = [
      [language("Lluvia de 7 días", "7-day rainfall"), z.precip_7d],
      [language("Temperatura máxima", "Maximum temperature"), z.tmax],
      [language("Humedad del suelo", "Soil moisture"), z.soil],
    ];
    const heading = document.createElement("h3");
    heading.textContent = language(
      "Desviación regional (z)",
      "Regional deviation (z)",
    );
    el("region-deviations").replaceChildren(
      heading,
      ...rows.map(([label, value]) => metric(label, fmtNum(value, 2, true))),
    );
  }
  el("model-link").href =
    "/static/models.html?" +
    new URLSearchParams({ level, territory: r[level + "_code"] });
  el("region-plot").hidden = Boolean(province);
  el("province-readings").hidden = !province;
  if (province) {
    const title = document.createElement("h3");
    title.textContent =
      language("30 días hasta el ", "30 days through ") +
      dateText(state.windowEnd);
    el("province-readings").replaceChildren(
      title,
      metric(
        language("Lluvia acumulada", "Total rain"),
        fmtNum(r.precip_sum_recent, 1) + " mm",
      ),
      metric(
        language("Temperatura media", "Mean temperature"),
        fmtNum(r.tmean_recent, 1) + " °C",
      ),
      metric(
        language("Máxima registrada", "Highest temperature"),
        fmtNum(r.tmax_recent, 1) + " °C",
      ),
    );
  } else renderRegionChart(r.region_code);
  renderMapLayer(fit);
  renderClustersAndPca();
}
let chartRequest = 0;
async function renderRegionChart(regionCode) {
  const request = ++chartRequest;
  const chart = state.charts.regionSeries;
  if (chart) {
    chart.destroy();
    state.charts.regionSeries = null;
  }
  const seriesData = await fetchJson(
    "/api/regions/" + regionCode + "/series?freq=monthly&start_date=2019-01-01",
  );
  if (
    request !== chartRequest ||
    state.province ||
    !seriesData?.series ||
    !window.Chart
  )
    return;
  const labels = seriesData.series.map((d) => d.date.slice(0, 7));
  const precip = seriesData.series.map((d) => d.precip_sum);
  const tmean = seriesData.series.map((d) => d.tmean);

  if (state.charts.regionSeries) state.charts.regionSeries.destroy();
  state.charts.regionSeries = new Chart(
    document.getElementById("region-series-chart"),
    {
      type: "bar",
      data: {
        labels,
        datasets: [
          {
            label: language("Lluvia (mm)", "Rain (mm)"),
            data: precip,
            backgroundColor: "#A3E635",
            yAxisID: "y",
          },
          {
            label: language("Temperatura (°C)", "Temperature (°C)"),
            data: tmean,
            type: "line",
            borderColor: "#7464A8",
            borderWidth: 2,
            pointRadius: 0,
            yAxisID: "y1",
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { labels: { color: "#49534f", boxWidth: 10 } } },
        scales: {
          x: {
            ticks: { color: "#59655d", maxTicksLimit: 8 },
            grid: { display: false },
          },
          y: {
            position: "left",
            ticks: { color: "#536073" },
            grid: { color: "rgba(148,163,184,0.1)" },
          },
          y1: {
            position: "right",
            ticks: { color: "#7464A8" },
            grid: { display: false },
          },
        },
      },
    },
  );
}

function renderRegionalComposition() {
  el("pca-title").textContent = language(
    "Distribución provincial por región",
    "Provincial distribution by region",
  );
  el("pca-subtitle").textContent = language(
    "Cada barra cuenta las provincias de una región.",
    "Each bar counts the provinces in one region.",
  );
  const rows = state.regions.filter((r) => r.provincial_summary?.total);
  const ids = new Set(
    rows.flatMap((r) => r.provincial_summary.groups.map((g) => g.cluster)),
  );
  const datasets = Array.from(ids, (id) => {
    const group = climateProfile("province", id, state.lang);
    return {
      label: group.label,
      backgroundColor: group.color,
      data: rows.map(
        (r) =>
          r.provincial_summary.groups.find((g) => g.cluster === id)?.count ?? 0,
      ),
    };
  });
  const members = new Map();
  for (const r of state.regions) {
    const { label, color } = provincialReading(
      r.provincial_summary,
      "clusters",
      state.lang,
    );
    if (!members.has(label)) members.set(label, { color, names: [] });
    members.get(label).names.push(r.region);
  }
  el("cluster-groups").replaceChildren(
    ...Array.from(members, ([label, { names, color }]) =>
      groupLine(label, names, color),
    ),
  );
  const available = Boolean(window.Chart && datasets.length);
  el("clusters-unavailable").textContent = t("clustersUnavailable");
  el("clusters-unavailable").classList.toggle("hidden", available);
  el("pca-chart").parentElement.hidden = !available;
  state.charts.pca?.destroy();
  delete state.charts.pca;
  if (available)
    state.charts.pca = new Chart(el("pca-chart"), {
      type: "bar",
      data: { labels: rows.map((r) => r.region), datasets },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        scales: {
          x: { stacked: true, grid: { display: false } },
          y: {
            stacked: true,
            beginAtZero: true,
            ticks: { precision: 0 },
            title: { display: true, text: t("province") },
          },
        },
      },
    });
}
function groupLine(label, names, color) {
  const line = document.createElement("div"),
    tag = document.createElement("span");
  line.className = "cluster-group-row";
  tag.className = "cluster-tag";
  tag.style.background = color;
  tag.textContent = label + " (" + names.length + ")";
  line.append(tag, names.join(", "));
  return line;
}
function renderClustersAndPca() {
  if (!state.focus && state.basis === "provinces") {
    el("group-note").textContent = language(
      "Regiones agrupadas por la mayoría de sus provincias.",
      "Regions grouped by their provincial majority.",
    );
    renderRegionalComposition();
    return;
  }
  el("group-note").textContent = t("levelNote");
  const level = state.focus ? "province" : "region";
  const rows = activeRows();
  const meta = state.profiles[level];
  el("pca-title").textContent = state.focus
    ? language("Provincias de ", "Provinces of ") + state.region.region
    : language("Modelo regional del Perú", "Regional model for Peru");
  const variance = meta?.explained_variance;
  el("pca-subtitle").textContent = [
    meta?.model,
    language(
      "Puntos cercanos indican climas similares.",
      "Nearby points indicate similar climates.",
    ),
    Array.isArray(variance) && variance.length >= 2
      ? language("Variación representada: ", "Variance shown: ") +
        fmtPct(variance[0] + variance[1])
      : "",
  ]
    .filter(Boolean)
    .join(" · ");

  const groups = new Map();
  for (const row of rows) {
    const id = row.local_model?.cluster ?? null;
    if (!groups.has(id)) groups.set(id, []);
    groups.get(id).push(row);
  }
  const datasets = [];
  const members = el("cluster-groups");
  members.replaceChildren();
  for (const [id, items] of [...groups].sort(
    ([a], [b]) => (a ?? Infinity) - (b ?? Infinity),
  )) {
    const { label, color } = climateProfile(level, id, state.lang);
    const caption = label + " (" + items.length + ")";
    const data = items
      .filter(
        (r) =>
          Number.isFinite(r.local_model?.pc1) &&
          Number.isFinite(r.local_model?.pc2),
      )
      .map((r) => ({
        x: r.local_model.pc1,
        y: r.local_model.pc2,
        territory: r[level],
      }));
    if (data.length)
      datasets.push({
        label: caption,
        data,
        backgroundColor: color,
        pointRadius: 6,
        pointHoverRadius: 8,
      });
    members.append(
      groupLine(
        label,
        items.map((r) => r[level]),
        color,
      ),
    );
  }
  state.charts.pca?.destroy();
  delete state.charts.pca;
  const notice = el("clusters-unavailable");
  const available = Boolean(window.Chart && datasets.length);
  notice.textContent = t("clustersUnavailable");
  notice.classList.toggle("hidden", available);
  el("pca-chart").parentElement.hidden = !available;
  if (!available) return;
  state.charts.pca = new Chart(document.getElementById("pca-chart"), {
    type: "scatter",
    data: { datasets },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { labels: { color: "#49534f" } },
        tooltip: {
          callbacks: {
            label: (ctx) =>
              `${ctx.raw.territory}: PC1=${ctx.raw.x.toFixed(2)}, PC2=${ctx.raw.y.toFixed(2)}`,
          },
        },
      },
      scales: {
        x: {
          title: { display: true, text: "PC1", color: "#59655d" },
          ticks: { color: "#59655d" },
          grid: { color: "rgba(148,163,184,0.1)" },
        },
        y: {
          title: { display: true, text: "PC2", color: "#59655d" },
          ticks: { color: "#59655d" },
          grid: { color: "rgba(148,163,184,0.1)" },
        },
      },
    },
  });
}

function renderEnsoChart() {
  if (!state.enso?.series) return;
  const labels = state.enso.series.map((d) => d.date.slice(0, 7));
  const n34 = state.enso.series.map((d) => d.nino34_anom);
  const n12 = state.enso.series.map((d) => d.nino12_anom);
  const thrPos = labels.map(() => 0.5);
  const thrNeg = labels.map(() => -0.5);

  if (state.charts.enso) state.charts.enso.destroy();
  state.charts.enso = new Chart(document.getElementById("enso-chart"), {
    type: "line",
    data: {
      labels,
      datasets: [
        {
          label: language("Central · Niño 3.4 (°C)", "Central · Niño 3.4 (°C)"),
          data: n34,
          borderColor: "#7464A8",
          backgroundColor: "rgba(116,100,168,0.09)",
          fill: true,
          borderWidth: 2,
          pointRadius: 0,
        },
        {
          label: language("Costa · Niño 1+2 (°C)", "Coast · Niño 1+2 (°C)"),
          data: n12,
          borderColor: "#38869A",
          borderWidth: 1.6,
          pointRadius: 0,
        },
        {
          label: language("Umbral +0.5 °C", "+0.5 °C threshold"),
          data: thrPos,
          borderColor: "rgba(239,68,68,0.5)",
          borderDash: [5, 5],
          borderWidth: 1,
          pointRadius: 0,
        },
        {
          label: language("Umbral −0.5 °C", "−0.5 °C threshold"),
          data: thrNeg,
          borderColor: "rgba(56,189,248,0.4)",
          borderDash: [5, 5],
          borderWidth: 1,
          pointRadius: 0,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { labels: { color: "#49534f", boxWidth: 12 } } },
      scales: {
        x: {
          ticks: { color: "#59655d", maxTicksLimit: 10 },
          grid: { display: false },
        },
        y: {
          ticks: { color: "#59655d" },
          grid: { color: "rgba(148,163,184,0.1)" },
        },
      },
    },
  });
}

function renderDriftChart() {
  const drift = state.anomalies?.drift;
  el("drift-status").textContent = drift
    ? [
        drift.alert
          ? language("Cambio detectado", "Change detected")
          : language("Estable", "Stable"),
        dateText(drift.window_end),
        language("Tasa ", "Rate ") + fmtPct(drift.anomaly_rate),
        language("Umbral ", "Threshold ") + fmtPct(drift.threshold),
        "PSI " + fmtNum(drift.max_psi),
      ].join(" · ")
    : "—";
  const reasonsEl = document.getElementById("drift-reasons");
  const reasons = state.anomalies?.drift?.reasons || [];
  reasonsEl.innerHTML = reasons
    .map((r) => `<span class="reason-pill">${r}</span>`)
    .join("");

  if (!state.drift?.con_suelo) return;
  const labels = state.drift.con_suelo.map((d) => d.window_end.slice(0, 7));
  const withSoil = state.drift.con_suelo.map(
    (d) => +(d.anomaly_rate * 100).toFixed(2),
  );
  const noSoil = (state.drift.sin_suelo || []).map(
    (d) => +(d.anomaly_rate * 100).toFixed(2),
  );
  const maxPsi = state.drift.con_suelo.map((d) => +d.max_psi.toFixed(2));

  if (state.charts.drift) state.charts.drift.destroy();
  state.charts.drift = new Chart(document.getElementById("drift-chart"), {
    type: "line",
    data: {
      labels,
      datasets: [
        {
          label: language(
            "Con humedad del suelo (%)",
            "With soil moisture (%)",
          ),
          data: withSoil,
          borderColor: "#B05C42",
          borderWidth: 2,
          pointRadius: 1.5,
          yAxisID: "y",
        },
        {
          label: language(
            "Sin humedad del suelo (%)",
            "Without soil moisture (%)",
          ),
          data: noSoil,
          borderColor: "#8870B8",
          borderDash: [4, 4],
          borderWidth: 1.6,
          pointRadius: 0,
          yAxisID: "y",
        },
        {
          label: language("PSI máximo", "Max PSI"),
          data: maxPsi,
          borderColor: "#38869A",
          borderWidth: 1.5,
          pointRadius: 0,
          yAxisID: "y1",
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { labels: { color: "#49534f", boxWidth: 12 } } },
      scales: {
        x: {
          ticks: { color: "#59655d", maxTicksLimit: 10 },
          grid: { display: false },
        },
        y: {
          position: "left",
          title: {
            display: true,
            text: language("Días inusuales (%)", "Unusual days (%)"),
            color: "#B05C42",
          },
          ticks: { color: "#B05C42" },
          grid: { color: "rgba(148,163,184,0.1)" },
        },
        y1: {
          position: "right",
          title: {
            display: true,
            text: language("PSI máximo", "Max PSI"),
            color: "#38869A",
          },
          ticks: { color: "#536073" },
          grid: { display: false },
        },
      },
    },
  });
}

function renderRankingChart() {
  if (!state.anomalies) return;
  const b = state.anomalies.baselines || {};
  document.getElementById("baselines-strip").innerHTML = [
    `Isolation Forest: ${fmtPct(state.anomalies.summary?.holdout_anomaly_rate)}`,
    `El Niño · lift: ${fmtNum(state.anomalies.enso_lift?.lift)}×`,
    `Z-score: ${fmtPct(b.zscore_rate)}`,
    `IQR: ${fmtPct(b.iqr_rate)}`,
    `KNN: ${fmtPct(b.knn_rate)}`,
    `Jaccard agreement: ${fmtNum(b.agreement_jaccard, 3)}`,
  ]
    .map((txt) => `<span class="metric-chip mono">${txt}</span>`)
    .join("");

  const sorted = [...(state.anomalies.summary?.by_region || [])].sort(
    (a, b2) => b2.anomaly_rate - a.anomaly_rate,
  );
  if (state.charts.ranking) state.charts.ranking.destroy();
  state.charts.ranking = new Chart(
    document.getElementById("region-ranking-chart"),
    {
      type: "bar",
      data: {
        labels: sorted.map((r) => r.region),
        datasets: [
          {
            label: language("Días inusuales (%)", "Unusual days (%)"),
            data: sorted.map((r) => +(r.anomaly_rate * 100).toFixed(2)),
            backgroundColor: sorted.map((r) => colorForRate(r.anomaly_rate)),
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: {
            ticks: { color: "#59655d", maxRotation: 60, minRotation: 40 },
            grid: { display: false },
          },
          y: {
            ticks: { color: "#59655d" },
            grid: { color: "rgba(148,163,184,0.1)" },
          },
        },
      },
    },
  );
}

function renderRecentTable() {
  const tbody = document.querySelector("#recent-table tbody");
  const onlyAnom = document.getElementById("only-anomalies").checked;
  const rows = [...(state.anomalies?.recent || [])]
    .filter((r) => (!onlyAnom ? true : r.is_anomaly))
    .sort(
      (a, b) =>
        b.date.localeCompare(a.date) || b.anomaly_score - a.anomaly_score,
    );

  tbody.innerHTML = rows
    .slice(0, 120)
    .map(
      (r) => `<tr>
        <td class="mono">${r.date}</td>
        <td>${r.region}</td>
        <td class="mono">${fmtNum(r.anomaly_score, 3)}</td>
        <td class="${r.is_anomaly ? "flag-yes" : "flag-no"}">${
          r.is_anomaly ? t("anomalyYes") : t("anomalyNo")
        }</td>
        <td class="mono">${fmtNum(r.z?.precip_7d, 2, true)}</td>
        <td class="mono">${fmtNum(r.z?.tmax, 2, true)}</td>
        <td class="mono">${fmtNum(r.z?.soil, 2, true)}</td>
      </tr>`,
    )
    .join("");
}

async function bootstrap() {
  const [
    status,
    enso,
    anomalies,
    drift,
    regionsResp,
    provResp,
    geoDep,
    geoProv,
  ] = await Promise.all([
    fetchJson("/api/status"),
    fetchJson("/api/enso?start_year=2000"),
    fetchJson("/api/anomalies"),
    fetchJson("/api/drift"),
    fetchJson("/api/regions"),
    fetchJson("/api/provinces?window_days=30"),
    fetchJson("/api/geojson/departamentos"),
    fetchJson("/api/geojson/provincias"),
  ]);

  state.status = status;
  state.enso = enso;
  state.anomalies = anomalies;
  state.drift = drift;
  state.profiles = {
    region: regionsResp?.profile_model,
    province: provResp?.profile_model,
  };
  state.regions = regionsResp?.regions || [];
  state.provinces = provResp?.provinces || [];
  state.geoDep = geoDep;
  state.geoProv = geoProv;

  state.windowEnd = provResp?.window_end;
  el("region-select").replaceChildren(
    ...state.regions.map((r) => new Option(r.region, r.region_code)),
  );
  el("region-select").onchange = (e) => chooseRegion(e.target.value, true);
  el("province-select").onchange = (e) => chooseProvince(e.target.value);
  el("country").onclick = () => chooseRegion(state.region.region_code, false);
  document.querySelectorAll("[data-layer]").forEach(
    (b) =>
      (b.onclick = () => {
        state.layer = b.dataset.layer;
        renderMapLayer();
      }),
  );
  document.querySelectorAll("[data-view]").forEach(
    (b) =>
      (b.onclick = () => {
        document.querySelectorAll("[data-view]").forEach((other) => {
          other.classList.toggle("active", other === b);
          other.setAttribute("aria-pressed", String(other === b));
        });
        document
          .querySelectorAll("[data-panel]")
          .forEach(
            (panel) => (panel.hidden = panel.dataset.panel !== b.dataset.view),
          );
        for (const chart of Object.values(state.charts)) chart?.resize();
      }),
  );
  el("basis").onchange = (e) => {
    state.basis = e.target.value;
    renderKpis();
    renderSelection();
  };
  el("only-anomalies").onchange = renderRecentTable;
  el("lang-toggle").onclick = () => {
    state.lang = language("en", "es");
    translate();
    renderSelection();
  };
  if (window.L) initMap();
  else {
    const link = document.createElement("a");
    link.href = "/static/atlas.html";
    link.textContent = language(
      "Abrir el mapa sin cartografía de fondo →",
      "Open map without base tiles →",
    );
    el("peru-map").append(link);
  }
  const params = new URLSearchParams(location.search),
    p = state.provinces.find(
      (item) => item.province_code === params.get("province"),
    );
  const code = p?.region_code || params.get("region");
  translate();
  chooseRegion(code || "PE-PIU", Boolean(code));
  if (p) chooseProvince(p.province_code);
}
function translate() {
  document.documentElement.lang = state.lang;
  document
    .querySelectorAll("[data-i18n]")
    .forEach((n) => (n.textContent = t(n.dataset.i18n)));
  el("lang-toggle").textContent = language("EN", "ES");
  el("demo-banner").classList.toggle("hidden", !state.status?.demo_mode);
  el("demo-banner-text").textContent = language(
    "Algunos informes son de demostración o están pendientes.",
    "Some reports are pending or use demo data.",
  );
  renderKpis();
  if (window.Chart) {
    renderEnsoChart();
    renderDriftChart();
    renderRankingChart();
  }
  renderRecentTable();
}
bootstrap();
