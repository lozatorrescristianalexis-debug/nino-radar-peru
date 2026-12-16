/* Niño Radar Peru — Interactive Dashboard (English default + ES toggle) */

function alertColor(model) {
  if (model?.status !== "trained") return "#475569";
  return model.is_anomaly ? "#f97316" : "#38bdf8";
}

const CLUSTER_COLORS = ["#38bdf8", "#f97316", "#22c55e", "#a855f7", "#eab308", "#ec4899"];

const I18N = {
  en: {
    modelsLink: "Model evaluation",
    appTitle: "Niño Radar Peru",
    appSubtitle:
      "Unsupervised El Niño Regional Impact Monitor · Observed Climate Only (Not a Forecast)",
    ensoStatus: "ENSO Status",
    kpiEnso: "Pacific & Coastal ENSO",
    kpiHoldout: "Holdout Anomaly Rate & Lift",
    kpiDrift: "30-Day Data Drift Monitor",
    kpiCoverage: "Reanalysis Coverage",
    mapTitle: "Interactive Regional & Provincial Map",
    mapSubtitle:
      "Click any region to inspect climate anomalies, cluster regime, and rainfall history.",
    layerClusters: "Climate Regimes",
    layerAnomRate: "Anomaly Rate",
    layerRecentScore: "Recent Score",
    layerProvinces: "Provincial anomaly alerts",
    inspectorTitle: "Region Inspector",
    statCluster: "Cluster",
    statHoldoutRate: "Holdout Rate",
    statRecentScore: "Latest Score",
    zTitle: "Latest Standardized Anomalies (z-score)",
    regionSeriesTitle: "Monthly Rainfall & Mean Temp (2019–2026)",
    pcaTitle: "Regional Response Profiles — PCA 2D",
    clusterTableTitle: "Cluster Evaluation & Regimes",
    clusterTableSub:
      "Unsupervised K-Means & Hierarchical silhouette sweep (training period only).",
    ensoChartTitle: "ENSO Indices Timeline (2000–2026)",
    ensoChartSub: "NOAA CPC monthly Niño 3.4 & Coastal Niño 1+2 SST anomalies (°C).",
    driftChartTitle: "30-Day Drift & PSI Timeline (2022–2026)",
    driftChartSub:
      "Isolation Forest rolling anomaly rate (with vs. without soil moisture) and Max PSI.",
    rankingTitle: "Holdout Anomaly Rate by Region",
    rankingSub: "Out-of-sample evaluation (2024-07-01 onward) with baseline detector comparison.",
    recentTitle: "Recent Daily Observations",
    recentSub: "Latest 7-day regional anomaly scores and z-score breakdown.",
    onlyAnomalies: "Anomalies only",
    colDate: "Date",
    colRegion: "Region",
    colScore: "Score",
    colFlag: "Flag",
    footerText:
      "Niño Radar Peru · Monitoring tool based on observed climate data (not a forecast). Academic non-commercial use. Data attribution: Open-Meteo ERA5 / ERA5-Land, NOAA CPC & PSL, NASA POWER.",
    driftAlert: "DRIFT ALERT",
    driftNormal: "NORMAL",
    demoPendingClusters:
      "Clusters report (reports/clusters.json) is pending or stub — showing live anomaly & ENSO data.",
    demoStubActive: "One or more model reports are flagged as stub (DEMO DATA).",
    clustersUnavailable:
      "Regime clustering report (reports/clusters.json) is not merged on this branch yet. Once merged, K-Means clusters and PCA 2D appear automatically with no UI changes.",
    descriptiveNote: "descriptive, not causal",
    anomalyYes: "ANOMALY",
    anomalyNo: "Normal",
  },
  es: {
    modelsLink: "Evaluación de modelos",
    appTitle: "Niño Radar Perú",
    appSubtitle:
      "Monitor no supervisado de impacto de El Niño · Clima observado (no es pronóstico)",
    ensoStatus: "Estado ENSO",
    kpiEnso: "ENSO Pacífico y Costero",
    kpiHoldout: "Tasa de Anomalías Holdout y Lift",
    kpiDrift: "Monitor de Drift (30 días)",
    kpiCoverage: "Cobertura de Reanálisis",
    mapTitle: "Mapa Interactivo Regional y Provincial",
    mapSubtitle:
      "Haz clic en cualquier región para ver anomalías climáticas, régimen y serie histórica.",
    layerClusters: "Regímenes Climáticos",
    layerAnomRate: "Tasa de Anomalías",
    layerRecentScore: "Score Reciente",
    layerProvinces: "Alertas provinciales",
    inspectorTitle: "Inspector de Región",
    statCluster: "Cluster",
    statHoldoutRate: "Tasa Holdout",
    statRecentScore: "Último Score",
    zTitle: "Últimas Anomalías Estandarizadas (z-score)",
    regionSeriesTitle: "Lluvia Mensual y Temp. Media (2019–2026)",
    pcaTitle: "Perfiles de Respuesta Regional — PCA 2D",
    clusterTableTitle: "Evaluación de Clusters y Regímenes",
    clusterTableSub:
      "Barrido K-Means y jerárquico por silhouette (solo periodo de entrenamiento).",
    ensoChartTitle: "Serie Histórica de Índices ENSO (2000–2026)",
    ensoChartSub: "Anomalías mensuales Niño 3.4 y Niño 1+2 Costero de NOAA CPC (°C).",
    driftChartTitle: "Serie de Drift y PSI a 30 Días (2022–2026)",
    driftChartSub:
      "Tasa móvil de Isolation Forest (con vs. sin humedad del suelo) y PSI máximo.",
    rankingTitle: "Tasa de Anomalías Holdout por Región",
    rankingSub: "Evaluación fuera de muestra (desde 2024-07-01) y contraste con líneas base.",
    recentTitle: "Observaciones Diarias Recientes",
    recentSub: "Últimos 7 días por región con score de anomalía y desglose z-score.",
    onlyAnomalies: "Solo anomalías",
    colDate: "Fecha",
    colRegion: "Región",
    colScore: "Score",
    colFlag: "Estado",
    footerText:
      "Niño Radar Perú · Herramienta de monitoreo basada en clima observado (no es pronóstico). Uso académico no comercial. Datos: Open-Meteo ERA5 / ERA5-Land, NOAA CPC & PSL, NASA POWER.",
    driftAlert: "ALERTA DE DRIFT",
    driftNormal: "NORMAL",
    demoPendingClusters:
      "El reporte de clusters (reports/clusters.json) aún está pendiente o es stub — mostrando anomalías y ENSO reales.",
    demoStubActive: "Uno o más reportes están marcados como stub (DEMO DATA).",
    clustersUnavailable:
      "El reporte de regímenes (reports/clusters.json) aún no está en esta rama. Al mergearse, el mapa de clusters y el PCA 2D aparecerán automáticamente.",
    descriptiveNote: "descriptivo, no causal",
    anomalyYes: "ANOMALÍA",
    anomalyNo: "Normal",
  },
};

const state = {
  lang: "en",
  layer: "clusters",
  status: null,
  enso: null,
  anomalies: null,
  drift: null,
  clusters: null,
  regions: [],
  provinces: [],
  geoDep: null,
  geoProv: null,
  selectedRegionCode: "PE-PIU",
  map: null,
  geoLayer: null,
  charts: {},
};

function t(key) {
  return (I18N[state.lang] && I18N[state.lang][key]) || I18N.en[key] || key;
}

function applyLanguage() {
  document.documentElement.lang = state.lang;
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.getAttribute("data-i18n");
    if (key) el.textContent = t(key);
  });
  if (state.status) renderBanner();
  if (state.anomalies) {
    renderKpis();
    renderRecentTable();
  }
  if (state.map) renderMapLayer();
}

async function fetchJson(url) {
  const res = await fetch(url);
  if (!res.ok) return null;
  return res.json();
}

function fmtPct(v) {
  if (v === null || v === undefined || Number.isNaN(v)) return "--";
  return `${(v * 100).toFixed(1)}%`;
}

function fmtNum(v, digits = 2, signed = false) {
  if (v === null || v === undefined || Number.isNaN(v)) return "--";
  const num = Number(v).toFixed(digits);
  return signed && Number(v) > 0 ? `+${num}` : num;
}

function colorForRate(rate) {
  if (rate === null || rate === undefined) return "#334155";
  if (rate >= 0.14) return "#dc2626";
  if (rate >= 0.1) return "#f97316";
  if (rate >= 0.06) return "#f59e0b";
  if (rate >= 0.03) return "#38bdf8";
  return "#1d4ed8";
}

function colorForScore(score) {
  if (score === null || score === undefined) return "#334155";
  if (score >= 0.65) return "#dc2626";
  if (score >= 0.59) return "#f97316";
  if (score >= 0.52) return "#f59e0b";
  return "#22c55e";
}

function renderBanner() {
  const banner = document.getElementById("demo-banner");
  const text = document.getElementById("demo-banner-text");
  if (!state.status || !state.status.demo_mode) {
    banner.classList.add("hidden");
    return;
  }
  banner.classList.remove("hidden");
  const cArt = state.status.artifacts?.clusters;
  if (!cArt?.exists || cArt?.stub) {
    text.textContent = t("demoPendingClusters");
  } else {
    text.textContent = t("demoStubActive");
  }
}

function renderKpis() {
  if (state.enso?.latest) {
    const lt = state.enso.latest;
    const badge = document.getElementById("enso-badge");
    badge.className = `enso-badge ${lt.enso_phase || "neutral"}`;
    document.getElementById("enso-badge-phase").textContent = lt.phase;
    document.getElementById("enso-badge-val").textContent = `Niño 3.4: ${fmtNum(
      lt.nino34_anom,
      2,
      true
    )} °C (${lt.date.slice(0, 7)})`;

    document.getElementById("kpi-nino34").textContent = `${fmtNum(lt.nino34_anom, 2, true)} °C`;
    document.getElementById("kpi-enso-sub").textContent =
      `Niño 1+2: ${fmtNum(lt.nino12_anom, 2, true)} °C · ONI: ${fmtNum(lt.oni, 2, true)} · SOI: ${fmtNum(
        lt.soi,
        1,
        true
      )}`;
  }

  if (state.anomalies) {
    const rate = state.anomalies.summary?.holdout_anomaly_rate;
    const lift = state.anomalies.enso_lift?.lift;
    document.getElementById("kpi-anom-rate").textContent = `${fmtPct(rate)} · ${fmtNum(lift, 2)}×`;
    document.getElementById("kpi-anom-sub").textContent =
      `El Niño lift (${t("descriptiveNote")}) · fit ≤ ${state.anomalies.fit_end}`;

    const drift = state.anomalies.drift || {};
    const statusEl = document.getElementById("kpi-drift-status");
    statusEl.innerHTML = drift.alert
      ? `<span class="pill-alert danger">${t("driftAlert")}</span>`
      : `<span class="pill-alert ok">${t("driftNormal")}</span>`;
    document.getElementById("kpi-drift-sub").textContent =
      `rate=${fmtPct(drift.anomaly_rate)} (thr ${fmtPct(drift.threshold)}) · PSI=${fmtNum(
        drift.max_psi,
        2
      )} · ${drift.window_end || ""}`;
  }

  if (state.status?.data_coverage) {
    const cov = state.status.data_coverage;
    document.getElementById("kpi-coverage").textContent = `${cov.n_regions || 25} · ${
      cov.n_provinces || 195
    }`;
    document.getElementById("kpi-coverage-sub").textContent = `ERA5 / ERA5-Land · ${
      cov.date_min || "1982-01-01"
    } → ${cov.date_max || "2026-12-06"}`;
  }
}

function initMap() {
  state.map = L.map("peru-map", { zoomControl: true }).setView([-9.3, -75.0], 5);

  const esriAttr = "Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ, NOAA";
  const darkBase = L.tileLayer(
    "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}",
    { attribution: esriAttr, maxZoom: 12, minZoom: 4 }
  );
  const darkLabels = L.tileLayer(
    "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}",
    { attribution: "", maxZoom: 12, minZoom: 4, pane: "overlayPane" }
  );
  const darkRadar = L.layerGroup([darkBase, darkLabels]);

  const satellite = L.layerGroup([
    L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
      { attribution: "Tiles &copy; Esri, Maxar, Earthstar Geographics", maxZoom: 12, minZoom: 4 }
    ),
    L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}",
      { attribution: "", maxZoom: 12, minZoom: 4, pane: "overlayPane" }
    ),
  ]);

  const oceanRelief = L.layerGroup([
    L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/Ocean/World_Ocean_Base/MapServer/tile/{z}/{y}/{x}",
      { attribution: "Tiles &copy; Esri, GEBCO, NOAA, National Geographic", maxZoom: 12, minZoom: 4 }
    ),
    L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}",
      { attribution: "", maxZoom: 12, minZoom: 4, pane: "overlayPane" }
    ),
  ]);

  const geojsonOnly = L.layerGroup();

  darkRadar.addTo(state.map);
  L.control
    .layers(
      {
        "Dark Radar": darkRadar,
        "Satellite (Andes & Pacific)": satellite,
        "Ocean & Relief": oceanRelief,
        "GeoJSON Only": geojsonOnly,
      },
      null,
      { position: "topright", collapsed: true }
    )
    .addTo(state.map);

  // If clusters.json is not available yet, default map tab to Anomaly Rate so it's immediately rich
  if (!state.clusters) {
    state.layer = "anomaly_rate";
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.layer === state.layer);
    });
  }
  renderMapLayer();
}

function updateLegend(items) {
  const el = document.getElementById("map-legend");
  el.innerHTML = items
    .map(
      (i) =>
        `<div class="legend-item"><span class="legend-swatch" style="background:${i.color}"></span><span>${i.label}</span></div>`
    )
    .join("");
}

function renderMapLayer() {
  if (!state.map) return;
  if (state.geoLayer) {
    state.map.removeLayer(state.geoLayer);
    state.geoLayer = null;
  }

  const regByUbigeo = Object.fromEntries(state.regions.map((r) => [r.ubigeo_dep, r]));

  if (state.layer === "provinces" && state.geoProv) {
    const provByUbigeo = Object.fromEntries(state.provinces.map((p) => [p.ubigeo_prov, p]));
    state.geoLayer = L.geoJSON(state.geoProv, {
      style: (feat) => {
        const p = provByUbigeo[feat.properties?.FIRST_IDPR];
        return {
          fillColor: alertColor(p?.local_model),
          weight: 0.6,
          color: "#1e293b",
          fillOpacity: 0.82,
        };
      },
      onEachFeature: (feat, layer) => {
        const p = provByUbigeo[feat.properties?.FIRST_IDPR];
        if (!p) return;
        layer.bindTooltip(
          `<strong>${p.province}</strong> (${p.region})<br/>30d rain: ${fmtNum(
            p.precip_sum_recent,
            1
          )} mm<br/>Model: ${p.local_model?.model ?? "—"} · ${p.local_model?.date ?? "—"}<br/>Score: ${fmtNum(p.local_model?.score, 3)} / ${fmtNum(p.local_model?.threshold, 3)}<br/>Soil: ${fmtNum(p.soil_moisture_recent, 3)} m³/m³`,
          { sticky: true }
        );
        layer.on("click", () => selectRegion(p.region_code));
      },
    }).addTo(state.map);

    updateLegend([
      { color: "#f97316", label: state.lang === "en" ? "Anomaly" : "Anomalía" },
      { color: "#38bdf8", label: state.lang === "en" ? "Typical" : "Habitual" },
      { color: "#475569", label: state.lang === "en" ? "Unavailable" : "Sin modelo" },
    ]);
    return;
  }

  if (state.geoDep) {
    state.geoLayer = L.geoJSON(state.geoDep, {
      style: (feat) => {
        const r = regByUbigeo[feat.properties?.FIRST_IDDP];
        let fill = "#334155";
        if (r) {
          if (state.layer === "clusters") {
            fill =
              r.cluster !== null && r.cluster !== undefined
                ? CLUSTER_COLORS[r.cluster % CLUSTER_COLORS.length]
                : "#334155";
          } else if (state.layer === "anomaly_rate") {
            fill = colorForRate(r.holdout_anomaly_rate);
          } else if (state.layer === "recent_score") {
            fill = colorForScore(r.latest_anomaly?.anomaly_score);
          }
        }
        const selected = r && r.region_code === state.selectedRegionCode;
        return {
          fillColor: fill,
          weight: selected ? 2.6 : 1,
          color: selected ? "#ffffff" : "#0f172a",
          fillOpacity: 0.78,
        };
      },
      onEachFeature: (feat, layer) => {
        const r = regByUbigeo[feat.properties?.FIRST_IDDP];
        if (!r) return;
        const cl = r.cluster !== null && r.cluster !== undefined ? `Cluster ${r.cluster}` : "N/A";
        layer.bindTooltip(
          `<strong>${r.region}</strong> (${r.macroregion})<br/>${cl} · Holdout: ${fmtPct(
            r.holdout_anomaly_rate
          )}<br/>Score: ${fmtNum(r.latest_anomaly?.anomaly_score, 3)}`,
          { sticky: true }
        );
        layer.on("click", () => selectRegion(r.region_code));
      },
    }).addTo(state.map);
  } else {
    // Circle marker fallback if GeoJSON is unavailable
    const group = L.layerGroup();
    state.regions.forEach((r) => {
      const color =
        state.layer === "clusters" && r.cluster !== null
          ? CLUSTER_COLORS[r.cluster % CLUSTER_COLORS.length]
          : colorForRate(r.holdout_anomaly_rate);
      L.circleMarker([r.lat, r.lon], {
        radius: 9,
        fillColor: color,
        color: "#fff",
        weight: 1,
        fillOpacity: 0.85,
      })
        .bindTooltip(`<strong>${r.region}</strong>`)
        .on("click", () => selectRegion(r.region_code))
        .addTo(group);
    });
    state.geoLayer = group.addTo(state.map);
  }

  if (state.layer === "clusters") {
    const uniqueClusters = [
      ...new Set(state.regions.map((r) => r.cluster).filter((c) => c !== null && c !== undefined)),
    ].sort((a, b) => a - b);
    updateLegend(
      uniqueClusters.length
        ? uniqueClusters.map((c) => ({
            color: CLUSTER_COLORS[c % CLUSTER_COLORS.length],
            label: `Regime Cluster ${c}`,
          }))
        : [{ color: "#334155", label: "Pending clusters.json" }]
    );
  } else if (state.layer === "anomaly_rate") {
    updateLegend([
      { color: "#dc2626", label: "≥ 14% anomalous days" },
      { color: "#f97316", label: "10% – 14%" },
      { color: "#f59e0b", label: "6% – 10%" },
      { color: "#38bdf8", label: "3% – 6%" },
      { color: "#1d4ed8", label: "< 3%" },
    ]);
  } else {
    updateLegend([
      { color: "#dc2626", label: "Score ≥ 0.65 (high)" },
      { color: "#f97316", label: "0.59 – 0.65 (alert)" },
      { color: "#f59e0b", label: "0.52 – 0.59 (elevated)" },
      { color: "#22c55e", label: "< 0.52 (normal)" },
    ]);
  }
}

function setZBar(barId, valId, z) {
  const bar = document.getElementById(barId);
  const label = document.getElementById(valId);
  if (z === null || z === undefined) {
    bar.style.width = "0%";
    label.textContent = "--";
    return;
  }
  const pct = Math.min(100, (Math.abs(z) / 4.5) * 100);
  bar.style.width = `${pct}%`;
  bar.style.background = z >= 0 ? (z >= 2 ? "#ef4444" : "#f97316") : "#38bdf8";
  label.textContent = fmtNum(z, 2, true);
}

async function selectRegion(regionCode) {
  state.selectedRegionCode = regionCode;
  const select = document.getElementById("region-select");
  if (select.value !== regionCode) select.value = regionCode;

  const r = state.regions.find((x) => x.region_code === regionCode) || state.regions[0];
  if (!r) return;

  document.getElementById("inspector-title").textContent = r.region;
  document.getElementById("inspector-meta").textContent =
    `${r.region_code} · ${r.macroregion} · Capital: ${r.capital}`;
  document.getElementById("insp-cluster").textContent =
    r.cluster !== null && r.cluster !== undefined ? `C${r.cluster}` : "N/A";
  document.getElementById("insp-rate").textContent = fmtPct(r.holdout_anomaly_rate);
  document.getElementById("insp-score").textContent = fmtNum(r.latest_anomaly?.anomaly_score, 3);

  const local = r.local_model;
  const localLabel = state.lang === "en" ? "Local detector" : "Detector local";
  document.getElementById("local-result").textContent = local
    ? `${localLabel} · ${local.model} · ${local.date} · ${fmtNum(local.score, 3)} / ${fmtNum(local.threshold, 3)} · ${local.version}`
    : "";
  const z = r.latest_anomaly?.z || {};
  setZBar("bar-p7", "val-p7", z.precip_7d);
  setZBar("bar-tmax", "val-tmax", z.tmax);
  setZBar("bar-soil", "val-soil", z.soil);

  if (state.map && state.layer !== "provinces") renderMapLayer();

  const seriesData = await fetchJson(
    `/api/regions/${regionCode}/series?freq=monthly&start_date=2019-01-01`
  );
  if (!seriesData?.series) return;

  const labels = seriesData.series.map((d) => d.date.slice(0, 7));
  const precip = seriesData.series.map((d) => d.precip_sum);
  const tmean = seriesData.series.map((d) => d.tmean);

  if (state.charts.regionSeries) state.charts.regionSeries.destroy();
  state.charts.regionSeries = new Chart(document.getElementById("region-series-chart"), {
    type: "bar",
    data: {
      labels,
      datasets: [
        {
          label: "Precip (mm/mo)",
          data: precip,
          backgroundColor: "rgba(56, 189, 248, 0.45)",
          yAxisID: "y",
        },
        {
          label: "Tmean (°C)",
          data: tmean,
          type: "line",
          borderColor: "#f97316",
          borderWidth: 2,
          pointRadius: 0,
          yAxisID: "y1",
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { labels: { color: "#cbd5e1", boxWidth: 10 } } },
      scales: {
        x: { ticks: { color: "#94a3b8", maxTicksLimit: 8 }, grid: { display: false } },
        y: {
          position: "left",
          ticks: { color: "#38bdf8" },
          grid: { color: "rgba(148,163,184,0.1)" },
        },
        y1: {
          position: "right",
          ticks: { color: "#f97316" },
          grid: { display: false },
        },
      },
    },
  });
}

function renderClustersAndPca() {
  const notice = document.getElementById("clusters-unavailable");
  const groupsEl = document.getElementById("cluster-groups");
  const evalBody = document.querySelector("#cluster-eval-table tbody");

  if (!state.clusters) {
    notice.textContent = t("clustersUnavailable");
    notice.classList.remove("hidden");
    groupsEl.innerHTML = "";
    evalBody.innerHTML = `<tr><td colspan="4" class="muted">Waiting for reports/clusters.json</td></tr>`;
    return;
  }
  notice.classList.add("hidden");

  const varRatio =
    state.clusters.pca_explained_variance_ratio ||
    state.clusters.pca?.explained_variance_ratio ||
    [];
  if (varRatio.length >= 2) {
    document.getElementById("pca-subtitle").textContent =
      `PC1 (${(varRatio[0] * 100).toFixed(1)}%) vs PC2 (${(varRatio[1] * 100).toFixed(
        1
      )}%) · Total 2D variance: ${((varRatio[0] + varRatio[1]) * 100).toFixed(1)}%`;
  }

  // Group regions by cluster
  const grouped = {};
  (state.clusters.regions || []).forEach((item) => {
    const c = item.cluster;
    if (!grouped[c]) grouped[c] = [];
    grouped[c].push(item);
  });

  const datasets = Object.entries(grouped)
    .sort((a, b) => Number(a[0]) - Number(b[0]))
    .map(([c, items]) => ({
      label: `Cluster ${c} (${items.length})`,
      data: items.map((r) => ({
        x: r.PC1 ?? r.pca_x ?? 0,
        y: r.PC2 ?? r.pca_y ?? 0,
        region: r.region,
      })),
      backgroundColor: CLUSTER_COLORS[Number(c) % CLUSTER_COLORS.length],
      pointRadius: 6,
      pointHoverRadius: 8,
    }));

  if (state.charts.pca) state.charts.pca.destroy();
  state.charts.pca = new Chart(document.getElementById("pca-chart"), {
    type: "scatter",
    data: { datasets },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { labels: { color: "#cbd5e1" } },
        tooltip: {
          callbacks: {
            label: (ctx) =>
              `${ctx.raw.region}: PC1=${ctx.raw.x.toFixed(2)}, PC2=${ctx.raw.y.toFixed(2)}`,
          },
        },
      },
      scales: {
        x: {
          title: { display: true, text: "PC1", color: "#94a3b8" },
          ticks: { color: "#94a3b8" },
          grid: { color: "rgba(148,163,184,0.1)" },
        },
        y: {
          title: { display: true, text: "PC2", color: "#94a3b8" },
          ticks: { color: "#94a3b8" },
          grid: { color: "rgba(148,163,184,0.1)" },
        },
      },
    },
  });

  groupsEl.innerHTML = Object.entries(grouped)
    .sort((a, b) => Number(a[0]) - Number(b[0]))
    .map(([c, items]) => {
      const color = CLUSTER_COLORS[Number(c) % CLUSTER_COLORS.length];
      return `<div class="cluster-group-row"><span class="cluster-tag" style="background:${color}">Cluster ${c}</span>${items
        .map((x) => x.region)
        .join(", ")}</div>`;
    })
    .join("");

  const evalRows = state.clusters.cluster_evaluation || [];
  evalBody.innerHTML = evalRows.length
    ? evalRows
        .map(
          (row) => `<tr>
            <td class="mono">${row.k}</td>
            <td class="mono">${fmtNum(row.kmeans_silhouette, 3)}</td>
            <td class="mono">${fmtNum(row.hierarchical_silhouette, 3)}</td>
            <td class="mono">${fmtNum(row.kmeans_inertia, 1)}</td>
          </tr>`
        )
        .join("")
    : `<tr><td colspan="4" class="muted">Single-k summary loaded</td></tr>`;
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
          label: "Niño 3.4 anom (°C)",
          data: n34,
          borderColor: "#f97316",
          backgroundColor: "rgba(249,115,22,0.12)",
          fill: true,
          borderWidth: 2,
          pointRadius: 0,
        },
        {
          label: "Coastal Niño 1+2 anom (°C)",
          data: n12,
          borderColor: "#38bdf8",
          borderWidth: 1.6,
          pointRadius: 0,
        },
        {
          label: "+0.5 °C threshold",
          data: thrPos,
          borderColor: "rgba(239,68,68,0.5)",
          borderDash: [5, 5],
          borderWidth: 1,
          pointRadius: 0,
        },
        {
          label: "-0.5 °C threshold",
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
      plugins: { legend: { labels: { color: "#cbd5e1", boxWidth: 12 } } },
      scales: {
        x: { ticks: { color: "#94a3b8", maxTicksLimit: 10 }, grid: { display: false } },
        y: { ticks: { color: "#94a3b8" }, grid: { color: "rgba(148,163,184,0.1)" } },
      },
    },
  });
}

function renderDriftChart() {
  const reasonsEl = document.getElementById("drift-reasons");
  const reasons = state.anomalies?.drift?.reasons || [];
  reasonsEl.innerHTML = reasons.map((r) => `<span class="reason-pill">${r}</span>`).join("");

  if (!state.drift?.con_suelo) return;
  const labels = state.drift.con_suelo.map((d) => d.window_end.slice(0, 7));
  const withSoil = state.drift.con_suelo.map((d) => +(d.anomaly_rate * 100).toFixed(2));
  const noSoil = (state.drift.sin_suelo || []).map((d) => +(d.anomaly_rate * 100).toFixed(2));
  const maxPsi = state.drift.con_suelo.map((d) => +d.max_psi.toFixed(2));

  if (state.charts.drift) state.charts.drift.destroy();
  state.charts.drift = new Chart(document.getElementById("drift-chart"), {
    type: "line",
    data: {
      labels,
      datasets: [
        {
          label: "Anomaly rate (with soil, %)",
          data: withSoil,
          borderColor: "#ef4444",
          borderWidth: 2,
          pointRadius: 1.5,
          yAxisID: "y",
        },
        {
          label: "Anomaly rate (without soil, %)",
          data: noSoil,
          borderColor: "#a855f7",
          borderDash: [4, 4],
          borderWidth: 1.6,
          pointRadius: 0,
          yAxisID: "y",
        },
        {
          label: "Max PSI",
          data: maxPsi,
          borderColor: "#38bdf8",
          borderWidth: 1.5,
          pointRadius: 0,
          yAxisID: "y1",
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { labels: { color: "#cbd5e1", boxWidth: 12 } } },
      scales: {
        x: { ticks: { color: "#94a3b8", maxTicksLimit: 10 }, grid: { display: false } },
        y: {
          position: "left",
          title: { display: true, text: "Anomaly rate (%)", color: "#ef4444" },
          ticks: { color: "#ef4444" },
          grid: { color: "rgba(148,163,184,0.1)" },
        },
        y1: {
          position: "right",
          title: { display: true, text: "Max PSI", color: "#38bdf8" },
          ticks: { color: "#38bdf8" },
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
    `Z-score: ${fmtPct(b.zscore_rate)}`,
    `IQR: ${fmtPct(b.iqr_rate)}`,
    `KNN: ${fmtPct(b.knn_rate)}`,
    `Jaccard agreement: ${fmtNum(b.agreement_jaccard, 3)}`,
  ]
    .map((txt) => `<span class="metric-chip mono">${txt}</span>`)
    .join("");

  const sorted = [...(state.anomalies.summary?.by_region || [])].sort(
    (a, b2) => b2.anomaly_rate - a.anomaly_rate
  );
  if (state.charts.ranking) state.charts.ranking.destroy();
  state.charts.ranking = new Chart(document.getElementById("region-ranking-chart"), {
    type: "bar",
    data: {
      labels: sorted.map((r) => r.region),
      datasets: [
        {
          label: "Holdout anomaly rate (%)",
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
        x: { ticks: { color: "#94a3b8", maxRotation: 60, minRotation: 40 }, grid: { display: false } },
        y: { ticks: { color: "#94a3b8" }, grid: { color: "rgba(148,163,184,0.1)" } },
      },
    },
  });
}

function renderRecentTable() {
  const tbody = document.querySelector("#recent-table tbody");
  const onlyAnom = document.getElementById("only-anomalies").checked;
  const rows = [...(state.anomalies?.recent || [])]
    .filter((r) => (!onlyAnom ? true : r.is_anomaly))
    .sort((a, b) => (a.date < b.date ? 1 : b.anomaly_score - a.anomaly_score));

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
      </tr>`
    )
    .join("");
}

async function bootstrap() {
  const [status, enso, anomalies, drift, clusters, regionsResp, provResp, geoDep, geoProv] =
    await Promise.all([
      fetchJson("/api/status"),
      fetchJson("/api/enso?start_year=2000"),
      fetchJson("/api/anomalies"),
      fetchJson("/api/drift"),
      fetchJson("/api/clusters"),
      fetchJson("/api/regions"),
      fetchJson("/api/provinces?window_days=30"),
      fetchJson("/api/geojson/departamentos"),
      fetchJson("/api/geojson/provincias"),
    ]);

  state.status = status;
  state.enso = enso;
  state.anomalies = anomalies;
  state.drift = drift;
  state.clusters = clusters;
  state.regions = regionsResp?.regions || [];
  state.provinces = provResp?.provinces || [];
  state.geoDep = geoDep;
  state.geoProv = geoProv;

  const select = document.getElementById("region-select");
  select.innerHTML = state.regions
    .map((r) => `<option value="${r.region_code}">${r.region}</option>`)
    .join("");
  select.addEventListener("change", (e) => selectRegion(e.target.value));

  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.layer = btn.dataset.layer;
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      renderMapLayer();
    });
  });

  document.getElementById("only-anomalies").addEventListener("change", renderRecentTable);
  document.getElementById("lang-toggle").addEventListener("click", () => {
    state.lang = state.lang === "en" ? "es" : "en";
    applyLanguage();
  });

  renderBanner();
  renderKpis();
  initMap();
  renderClustersAndPca();
  renderEnsoChart();
  renderDriftChart();
  renderRankingChart();
  renderRecentTable();
  await selectRegion(state.selectedRegionCode);
}

bootstrap();
