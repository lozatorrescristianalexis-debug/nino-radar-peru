const el = (id) => document.getElementById(id);
const svgNS = "http://www.w3.org/2000/svg";
const atlas = {
  regions: [],
  provinces: [],
  region: null,
  province: null,
  mode: "signal",
};
const normal = { label: "Habitual", color: "#92bba9" };
const unusual = { label: "Inusual", color: "#e79867" };
const missing = { label: "Sin resultado", color: "#b5baba" };
const fmt = (value, digits = 1) =>
  Number.isFinite(value)
    ? value.toLocaleString("es-PE", { maximumFractionDigits: digits })
    : "—";
function date(value, monthly = false) {
  if (!value) return "fecha sin registrar";
  return new Date(value + "T12:00:00Z").toLocaleDateString("es-PE", {
    timeZone: "UTC",
    year: "numeric",
    month: "short",
    day: monthly ? undefined : "numeric",
  });
}
function node(tag, text, className) {
  const n = document.createElement(tag);
  if (text != null) n.textContent = text;
  if (className) n.className = className;
  return n;
}
function graphic(tag, attrs) {
  const n = document.createElementNS(svgNS, tag);
  for (const [key, value] of Object.entries(attrs)) n.setAttribute(key, value);
  return n;
}
async function read(path) {
  try {
    const response = await fetch("/api/" + path);
    return response.ok ? await response.json() : null;
  } catch {
    return null;
  }
}
function signal(item) {
  const model = item?.local_model;
  if (model?.status !== "trained" || typeof model.is_anomaly !== "boolean")
    return missing;
  return model.is_anomaly ? unusual : normal;
}
function profile(item) {
  return climateProfile(
    item?.province_code ? "province" : "region",
    item?.local_model?.cluster,
  );
}
function classification(item) {
  if (!item.province_code)
    return provincialReading(
      item.provincial_summary,
      atlas.mode === "profile" ? "clusters" : "signal",
    );
  return atlas.mode === "profile" ? profile(item) : signal(item);
}
function swatch(color) {
  const dot = node("i", null, "sample");
  dot.style.backgroundColor = color;
  return dot;
}
function renderOcean(data) {
  const latest = data?.latest;
  if (!latest) {
    el("ocean-note").textContent = "Observación mensual no disponible.";
    return;
  }
  const delta = latest.nino34_anom;
  el("ocean-value").textContent =
    (delta > 0 ? "+" : "") + fmt(delta, 2) + " °C";
  el("ocean-note").textContent =
    (delta > 0
      ? "Por encima de lo habitual"
      : delta < 0
        ? "Por debajo de lo habitual"
        : "Temperatura habitual") +
    " · " +
    (latest.phase || "Fase sin dato") +
    " · " +
    date(latest.date, true);
  const points = data.series
    .slice(-24)
    .filter((p) => Number.isFinite(p.nino34_anom));
  if (points.length < 2) return;
  const extent = Math.max(0.5, ...points.map((p) => Math.abs(p.nino34_anom)));
  const xy = points.map((p, i) => [
    (i * 378) / (points.length - 1) + 4,
    38 - (31 * p.nino34_anom) / extent,
  ]);
  el("trend").append(
    graphic("line", {
      x1: 0,
      x2: 400,
      y1: 38,
      y2: 38,
      stroke: "#768172",
      "stroke-dasharray": "3 5",
    }),
  );
  const line = xy.map((pair) => pair.join(",")).join(" ");
  el("trend").append(
    graphic("polygon", {
      points: "4,76 " + line + " 382,76",
      fill: "#b7ed5815",
    }),
    graphic("polyline", {
      points: line,
      fill: "none",
      stroke: "#b7ed58",
      "stroke-width": 2.6,
    }),
    graphic("circle", { cx: 382, cy: xy.at(-1)[1], r: 4, fill: "#b7ed58" }),
  );
  el("trend-start").textContent = date(points[0].date, true);
  el("trend-end").textContent = date(points.at(-1).date, true);
}
function provinces() {
  return atlas.provinces.filter(
    (row) => row.region_code === atlas.region?.region_code,
  );
}
function selectRegion(code) {
  atlas.region = atlas.regions.find((r) => r.region_code === code) || null;
  atlas.province = null;
  render();
}
function selectProvince(code, reveal = false) {
  atlas.province = provinces().find((p) => p.province_code === code) || null;
  render();
  if (reveal && matchMedia("(max-width:760px)").matches) {
    el("inspector").scrollIntoView({
      block: "start",
      behavior: matchMedia("(prefers-reduced-motion:reduce)").matches
        ? "instant"
        : "smooth",
    });
  }
}
function options(id, rows, level, placeholder, selected) {
  const select = el(id);
  select.replaceChildren(
    new Option(placeholder, ""),
    ...rows.map((row) => new Option(row[level], row[level + "_code"])),
  );
  select.value = selected?.[level + "_code"] || "";
}
function renderMap(rows, level) {
  const map = el("map");
  const local = level === "province";
  const features = (local ? atlas.provGeo : atlas.regGeo)?.features || [];
  const byId = new Map(
    rows.map((r) => [r[local ? "ubigeo_prov" : "ubigeo_dep"], r]),
  );
  map.replaceChildren();
  el("map-label").hidden = true;
  const group = graphic("g", { class: "reveal" });
  map.append(group);
  for (const feature of features) {
    const item = byId.get(
      feature.properties[local ? "FIRST_IDPR" : "FIRST_IDDP"],
    );
    if (!item) continue;
    const geometry = feature.geometry;
    const polygons =
      geometry.type === "Polygon"
        ? [geometry.coordinates]
        : geometry.coordinates;
    const path = polygons
      .flatMap((poly) =>
        poly.map(
          (ring) =>
            "M" +
            ring
              .map(([x, y]) => (x * 0.985).toFixed(4) + "," + (-y).toFixed(4))
              .join("L") +
            "Z",
        ),
      )
      .join("");
    const shape = graphic("path", {
      d: path,
      fill: classification(item).color,
      "fill-rule": "evenodd",
    });
    if (atlas.province === item) shape.classList.add("selected");
    const caption = item[level] + " · " + classification(item).label;
    const title = graphic("title", {});
    title.textContent = caption;
    shape.append(title);
    shape.addEventListener("pointerenter", () => {
      el("map-label").textContent = caption;
      el("map-label").hidden = false;
    });
    shape.addEventListener("pointerleave", () => {
      el("map-label").hidden = true;
    });
    shape.addEventListener("click", () =>
      local
        ? selectProvince(item.province_code, true)
        : selectRegion(item.region_code),
    );
    group.append(shape);
  }
  if (group.childElementCount) {
    const bounds = group.getBBox();
    const margin = Math.max(bounds.height, bounds.width) * 0.06;
    map.setAttribute(
      "viewBox",
      [
        bounds.x - margin,
        bounds.y - margin,
        bounds.width + margin * 2,
        bounds.height + margin * 2,
      ].join(" "),
    );
    if (!local) {
      for (const [text, lon, lat] of [
        ["ECUADOR", -79, -2.5],
        ["BRASIL", -69.8, -8.5],
        ["OCÉANO PACÍFICO", -81.0, -13.2],
        ["BOLIVIA", -66.8, -16],
      ]) {
        const label = graphic("text", {
          x: lon * 0.985,
          y: -lat,
          "text-anchor": "middle",
          "font-size": ".37",
          "letter-spacing": ".045",
          fill: "#64796d",
        });
        label.textContent = text;
        map.append(label);
      }
    }
  } else {
    el("map-label").textContent = "Mapa sin límites disponibles";
    el("map-label").hidden = false;
  }
  const keys = new Map(
    rows.map((r) => {
      const key = classification(r);
      return [key.label, key.color];
    }),
  );
  el("legend").replaceChildren(
    ...[...keys]
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([label, color]) => {
        const tag = node("span");
        tag.append(swatch(color), label);
        return tag;
      }),
  );
}
function locations(rows, level) {
  const list = node("div", null, "places");
  const order = [...rows].sort((a, b) => {
    const priority =
      atlas.mode === "profile"
        ? classification(a).label.localeCompare(classification(b).label, "es")
        : Number(classification(b).label === unusual.label) -
          Number(classification(a).label === unusual.label);
    return priority || a[level].localeCompare(b[level], "es");
  });
  for (const item of order) {
    const button = node("button");
    const key = classification(item);
    button.append(
      swatch(key.color),
      item[level],
      node("small", key.label + "  ›"),
    );
    button.onclick = () =>
      level === "region"
        ? selectRegion(item.region_code)
        : selectProvince(item.province_code);
    list.append(button);
  }
  return list;
}
function metrics(values) {
  const strip = node("div", null, "metrics");
  for (const [label, value] of values) {
    const cell = node("span");
    cell.append(node("b", value), label);
    strip.append(cell);
  }
  return strip;
}
function renderDetail(rows) {
  const detail = el("detail");
  detail.replaceChildren();
  const item = atlas.province || atlas.region;
  if (!item) {
    detail.append(
      node("h3", "Panorama nacional"),
      node(
        "p",
        "Elige una región para abrir sus provincias y consultar la última observación local.",
      ),
    );
    const groups = new Set(
      rows
        .map((r) => r.provincial_summary?.majority_cluster)
        .filter((v) => Number.isInteger(v) && v >= 0),
    );
    const metric =
      atlas.mode === "profile"
        ? ["grupos con mayoría provincial", fmt(groups.size)]
        : [
            "con señal inusual",
            fmt(
              rows.filter(
                (r) =>
                  provincialReading(r.provincial_summary, "signal").key ===
                  "unusual",
              ).length,
            ),
          ];
    detail.append(
      metrics([["regiones observadas", fmt(atlas.regions.length)], metric]),
    );
    const dates = [
      ...new Set(rows.map((r) => r.local_model?.date).filter(Boolean)),
    ].sort();
    if (dates.length)
      detail.append(
        node(
          "p",
          dates.length === 1
            ? "Observación del " + date(dates[0])
            : "Últimas lecturas entre " +
                date(dates[0]) +
                " y " +
                date(dates.at(-1)),
        ),
      );
    detail.append(node("h4", "Explorar regiones"), locations(rows, "region"));
    return;
  }
  const local = item.local_model;
  const key = item.province_code
    ? signal(item)
    : provincialReading(item.provincial_summary, "signal");
  const level = atlas.province ? "province" : "region";
  const heading = node("div", null, "detail-head");
  const badge = node("span", null, "status");
  badge.append(swatch(key.color), key.label);
  heading.append(node("h3", item[level]), badge);
  detail.append(
    node(
      "p",
      (atlas.province ? "Provincia · " + atlas.region.region : "Región") +
        " · " +
        date(atlas.province ? local?.date : item.provincial_summary?.date),
      "eyebrow",
    ),
    heading,
  );
  detail.append(
    node(
      "p",
      !atlas.province
        ? "Lectura por mayoría de sus provincias · " +
            date(item.provincial_summary?.date)
        : key === normal
          ? "Las condiciones observadas se parecen a las habituales de este lugar."
          : key === unusual
            ? "El detector encontró una combinación poco frecuente de condiciones climáticas en este lugar."
            : "Aún no hay una lectura del detector para este territorio.",
    ),
  );
  const peers = (atlas.province ? atlas.provinces : atlas.regions).filter(
    (p) => p !== item && p.local_model?.cluster === local?.cluster,
  );
  if (!atlas.province) {
    detail.append(
      node(
        "h4",
        "Mayoría provincial · " +
          provincialReading(item.provincial_summary, "clusters").label,
      ),
      node("p", provincialBreakdown(item.provincial_summary)),
    );
  }
  const group = profile(item);
  detail.append(
    node("h4", (atlas.province ? "" : "Modelo regional · ") + group.label),
    node(
      "p",
      local?.cluster >= 0 && peers.length
        ? "Comparte patrones climáticos con " +
            peers
              .slice(0, 3)
              .map((p) => p[level])
              .join(", ") +
            "."
        : local?.cluster === -1
          ? "Su clima no encaja en los grupos identificados por el modelo."
          : "Clasificación según los patrones históricos del territorio.",
    ),
  );
  if (atlas.province) {
    detail.append(
      node("h4", "30 días hasta el " + date(atlas.windowEnd)),
      metrics([
        ["lluvia acumulada", fmt(item.precip_sum_recent) + " mm"],
        ["temperatura media", fmt(item.tmean_recent) + " °C"],
      ]),
    );
  } else {
    detail.append(
      node("h4", "Provincias de " + item.region + " (" + rows.length + ")"),
      locations(rows, "province"),
    );
  }
  const details = node("details");
  const link = node("a", "Comparar los modelos evaluados →", "more");
  link.href =
    "/static/models.html?" +
    new URLSearchParams({ level, territory: item[level + "_code"] });
  details.append(node("summary", "Cómo se obtuvo esta lectura"));
  if (local?.status === "trained") {
    details.append(
      node(
        "p",
        "Detector " +
          local.model +
          ". La puntuación del día fue " +
          fmt(local.score, 3) +
          " y el umbral de anomalía fue " +
          fmt(local.threshold, 3) +
          ".",
      ),
      node(
        "p",
        "En el periodo de evaluación, marcó " +
          fmt(local.holdout_rate * 100) +
          " % de los días como inusuales.",
      ),
    );
  }
  details.append(link);
  detail.append(details);
}
function render() {
  const local = Boolean(atlas.region);
  const rows = local ? provinces() : atlas.regions;
  const level = local ? "province" : "region";
  el("regions").value = atlas.region?.region_code || "";
  el("province-control").hidden = !local;
  if (local)
    options("provinces", rows, level, "Todas las provincias", atlas.province);
  el("back").hidden = !local;
  el("map-title").textContent = local
    ? "Provincias de " + atlas.region.region
    : "Mapa del Perú";
  el("map-place").textContent = local
    ? atlas.region.region
    : "Territorio nacional";
  el("scale").textContent = rows.length + (local ? " provincias" : " regiones");
  renderMap(rows, level);
  renderDetail(rows);
}
async function start() {
  const [regions, provincesData, regGeo, provGeo] = await Promise.all(
    ["regions", "provinces", "geojson/departamentos", "geojson/provincias"].map(
      read,
    ),
  );
  Object.assign(atlas, {
    regions: regions?.regions || [],
    provinces: provincesData?.provinces || [],
    windowEnd: provincesData?.window_end,
    regGeo,
    provGeo,
  });
  options("regions", atlas.regions, "region", "Todo el Perú", null);
  const params = new URLSearchParams(location.search);
  const initial = atlas.provinces.find(
    (p) => p.province_code === params.get("province"),
  );
  atlas.region = atlas.regions.find(
    (r) => r.region_code === (initial?.region_code || params.get("region")),
  );
  atlas.province = initial;
  if (!regions || !provincesData)
    showNotice("Faltan datos territoriales para esta consulta.");
  render();
}
function showNotice(message) {
  el("notice").hidden = false;
  el("notice").append(message + " ");
}
el("back").onclick = () => selectRegion("");
el("regions").onchange = (e) => selectRegion(e.target.value);
el("provinces").onchange = (e) => selectProvince(e.target.value);
document.querySelectorAll("[data-mode]").forEach((button) => {
  button.onclick = () => {
    atlas.mode = button.dataset.mode;
    document
      .querySelectorAll("[data-mode]")
      .forEach((b) => b.setAttribute("aria-pressed", String(b === button)));
    render();
  };
});
read("enso").then(renderOcean);
read("status").then((status) => {
  if (status?.demo_mode)
    showNotice(
      "Algunos informes nacionales usan datos de demostración o están pendientes.",
    );
});
start();
