// Hidden flood risk map: MapLibre GL JS 6 + PMTiles, static site, no API keys.
import * as maplibregl from "./vendor/maplibre-gl-6.22.0/maplibre-gl.mjs";

const CFG = window.FLOOD_CONFIG;
const COLORS = { sfha: "#257de0", hidden: "#c94a10", other: "#d6d6d6" };
// one-hue sequential ramp (violet, OKLCH hue 288) for tract claims density, light -> dark.
// Lightness steps 0.86/0.74/0.62/0.50/0.38: at the zoom-9 opacity (0.8) on the light basemap every adjacent
// pair differs by OKLab dE >= 9 (old ramp: 6.6), and the lowest class is visible against the basemap.
const TRACT_RAMP = ["#cecbf7", "#a89fec", "#8472df", "#634bbc", "#432c8b"];
const TRACT_LINE = "#432c8b";
// one-hue ramp (aqua) for renter share in hidden-risk tracts; breaks 20/40/60/80%
const RENTER_RAMP = ["#5ec9ab", "#2fb091", "#009679", "#007a62", "#00574a"];
const RENTER_BREAKS = [0.2, 0.4, 0.6, 0.8];
// one-hue ramp (magenta) for the Phase 9 model estimate; same classes as outputs/figures/phase9_ml_estimate_map
const MODEL_RAMP = ["#fbe0eb", "#f5b9d1", "#ee8bb4", "#db5c93", "#b23a72", "#7e2251"];
const MODEL_BREAKS = [0.1, 0.2, 0.35, 0.5, 0.7];
const HARRIS_BBOX = [-95.97, 29.49, -94.90, 30.18];
const CLASS_TEXT = ["Inside FEMA 100-year floodplain", "500-year (0.2% annual chance) zone", "Minimal / unmapped hazard"];

const t0 = performance.now();
const perf = { firstIdleMs: null, readyMs: null, tileRequests: 0, pmtilesUrl: null, tileSource: null };
window.__floodPerf = perf;

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = (v, d = 0) => (v == null ? "n/a" : Number(v).toLocaleString("en-US", { maximumFractionDigits: d, minimumFractionDigits: d }));
const money = (v) => (v == null ? "n/a" : "$" + fmt(v));

function banner(html) { const b = $("#banner"); b.innerHTML = html; b.hidden = false; }

// ---------------------------------------------------------------- data
const [meta, tracts] = await Promise.all([
  fetch(CFG.meta).then((r) => (r.ok ? r.json() : null)).catch(() => null),
  fetch(CFG.tracts).then((r) => (r.ok ? r.json() : {})).catch(() => ({})),
]);
if (meta) {
  if (meta.built_utc) meta.year = meta.built_utc.slice(0, 4); // citation year = build year
  if (meta.acs) { meta.acs_dataset = meta.acs.dataset; meta.acs_retrieved = meta.acs.retrieved_utc?.slice(0, 10); }
  document.querySelectorAll("[data-meta]").forEach((el) => {
    const v = meta[el.dataset.meta];
    if (v != null) el.textContent = typeof v === "number" ? fmt(v, el.dataset.meta.includes("threshold") ? 0 : 0) : v;
  });
  if (!meta.nfhl_official) {
    banner("Preview build: FEMA flood zones come from a development copy of the NFHL, not the official FEMA product. Numbers are provisional.");
  }
}
const breaks = meta?.density_breaks ?? [33, 92, 203, 453];
const threshold = meta?.claims_threshold_per1k ?? breaks[2];

// legend ramp
$("#tract-ramp").innerHTML = TRACT_RAMP.map((c) => `<span style="background:${c}"></span>`).join("");
$("#tract-ramp-labels").innerHTML = ["0", ...breaks.map((b) => fmt(b))].map((t) => `<span>${t}</span>`).join("");
$("#renter-ramp").innerHTML = RENTER_RAMP.map((c) => `<span style="background:${c}"></span>`).join("");
$("#renter-ramp-labels").innerHTML = ["0%", ...RENTER_BREAKS.map((b) => b * 100 + "%"), "100%"].map((t) => `<span>${t}</span>`).join("");
if (meta?.acs?.dataset) $("#renter-acs").textContent = meta.acs.dataset;
$("#model-ramp").innerHTML = MODEL_RAMP.map((c) => `<span style="background:${c}"></span>`).join("");
$("#model-ramp-labels").innerHTML = ["0%", ...MODEL_BREAKS.map((b) => b * 100 + "%"), "100%"].map((t) => `<span>${t}</span>`).join("");
if (meta?.ml) $("#model-auc").textContent = `${fmt(meta.ml.auc_mean, 2)} ± ${fmt(meta.ml.auc_sd, 2)}`;

// model-estimate layer (Phase 9): drawn from tracts.json (me = estimate 0-1, mc = out-of-fold), like the renter layer
const modelIds = Object.keys(tracts).filter((g) => tracts[g].me != null);
const modelColor = (v) => MODEL_RAMP[MODEL_BREAKS.filter((b) => v >= b).length];
const modelHtml = (t) => (t?.me == null ? "" : `
      <dt>Model estimate</dt><dd>${fmt(100 * t.me, 0)}% likelihood of a high flood-claims history${t.mc ? "" : " (tract with few homes: extrapolated)"} · <em>estimate, not official</em></dd>`);

// renter layer: drawn from tracts.json (ht = hidden-risk tract, rs = renter share, rl = low reliability),
// matched on the tract GEOID in the tiles, so the tiles themselves carry no renter data
const renterIds = Object.keys(tracts).filter((g) => tracts[g].ht && tracts[g].rs != null);
const renterLowIds = renterIds.filter((g) => tracts[g].rl);
const renterColor = (rs) => RENTER_RAMP[RENTER_BREAKS.filter((b) => rs >= b).length];
const renterHtml = (t) => (t?.rh == null ? "" : `
      <dt>Renter households</dt><dd>${fmt(t.rh)} (±${fmt(t.rh_moe)})</dd>
      <dt>Renter share</dt><dd>${t.rs == null ? "n/a (no households)" : `${fmt(100 * t.rs, 0)}% of ${fmt(t.ro)} households (±${fmt(100 * t.rs_moe, 0)} points)`}${t.rl ? " · <em>low reliability</em>" : ""}</dd>`);
const renterNote = (t) => (t?.rh == null ? "" : `<p class="limits">Renter figures: Census Bureau ${esc(meta?.acs?.dataset ?? "ACS 5-year")} estimates for the whole tract (± = 90% margin of error), not for this home.</p>`);
function hatchImage() {
  const n = 8, c = document.createElement("canvas");
  c.width = c.height = n;
  const g = c.getContext("2d");
  g.strokeStyle = "rgba(255,255,255,0.95)"; g.lineWidth = 1.6;
  g.beginPath();
  for (const o of [-n, 0, n]) { g.moveTo(o, n); g.lineTo(o + n, 0); }
  g.stroke();
  return g.getImageData(0, 0, n, n);
}

// ---------------------------------------------------------------- map
const protocol = new pmtiles.Protocol();
maplibregl.addProtocol("pmtiles", protocol.tile);
// Tiles: the primary copy (Cloudflare R2) and, if configured, a backup copy on the same host as the site
// (GitHub Pages), for networks that cannot reach the primary host. The first copy whose header loads is used.
const tileUrls = [CFG.pmtiles, CFG.pmtilesFallback].filter(Boolean)
  .map((u) => new URL(u, location.href).href).filter((u, i, a) => a.indexOf(u) === i);
let pmUrl = tileUrls[0];
perf.pmtilesUrl = pmUrl;
const withTimeout = (p, ms) => Promise.race([p, new Promise((_, rej) => setTimeout(() => rej(new Error("timed out")), ms))]);
const tilesReady = (async () => {
  for (const [i, url] of tileUrls.entries()) {
    const pm = new pmtiles.PMTiles(url);
    try {
      await withTimeout(pm.getHeader(), 8000);
      protocol.add(pm); // reuse this instance (and its cached header) for the map source
      if (i > 0) console.info("[tiles] primary host not reachable, using the backup copy:", url);
      return { url, source: i === 0 ? "primary" : "backup" };
    } catch (err) {
      console.warn("[tiles] not reachable:", url, String(err?.message ?? err));
    }
  }
  return { url: tileUrls[0], source: "none" };
})();

const map = new maplibregl.Map({
  container: "map",
  style: CFG.basemapStyle,
  center: [-95.39, 29.84],
  zoom: 9.2,
  minZoom: 7,
  maxZoom: 18,
  maxBounds: [[-97.2, 28.8], [-93.8, 30.9]],
  attributionControl: { compact: true },
});
window.__floodMap = map; // used by src/08_measure.mjs
map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
map.addControl(new maplibregl.GeolocateControl({ positionOptions: { enableHighAccuracy: false } }), "top-right");
map.addControl(new maplibregl.ScaleControl({ unit: "imperial" }), "bottom-right");

map.on("error", (e) => {
  const msg = String(e?.error?.message ?? "");
  if (msg.includes("pmtiles") || msg.includes(pmUrl) || e?.sourceId === "flood") {
    banner("The parcel tiles could not be loaded. Please try again later.");
  }
});

map.on("load", async () => {
  const tiles = await tilesReady;
  pmUrl = tiles.url;
  perf.pmtilesUrl = pmUrl;
  perf.tileSource = tiles.source;
  if (tiles.source === "none") banner("The parcel tiles could not be loaded. Please try again later.");
  map.addSource("flood", {
    type: "vector", url: "pmtiles://" + pmUrl,
    attribution: "Analysis: HCAD, FEMA NFHL, OpenFEMA NFIP, FEMA NRI",
  });
  const firstSymbol = map.getStyle().layers.find((l) => l.type === "symbol")?.id;

  map.addLayer({
    id: "tracts-fill", type: "fill", source: "flood", "source-layer": "tracts",
    paint: {
      "fill-color": ["step", ["to-number", ["get", "d"], 0], TRACT_RAMP[0], breaks[0], TRACT_RAMP[1],
        breaks[1], TRACT_RAMP[2], breaks[2], TRACT_RAMP[3], breaks[3], TRACT_RAMP[4]],
      // strong at county scale, fading where parcels take over (parcels from zoom 12)
      "fill-opacity": ["interpolate", ["linear"], ["zoom"], 9, 0.8, 11, 0.7, 12.5, 0.4, 14, 0.2],
    },
    layout: { visibility: "none" }, // off by default (legend checkbox "Tract claims")
  }, firstSymbol);
  map.addLayer({
    // thin dark outlines so neighboring tracts in the same class stay distinguishable
    id: "tracts-line", type: "line", source: "flood", "source-layer": "tracts",
    paint: { "line-color": TRACT_LINE, "line-width": ["interpolate", ["linear"], ["zoom"], 9, 0.3, 13, 1], "line-opacity": 0.55 },
    layout: { visibility: "none" },
  }, firstSymbol);
  if ($("#lyr-tracts").checked) setTracts(true);
  // parcel geometry: polygons (default), points (interior points) or none (tracts only); see src/08_export.py
  const parcelGeom = meta?.parcel_geometry || "polygons";
  // to-number: robust to attributes stored as text in the tiles
  const parcelColor = ["case", ["==", ["to-number", ["get", "c"]], 0], COLORS.sfha,
    ["==", ["to-number", ["get", "h"]], 1], COLORS.hidden, COLORS.other];
  if (parcelGeom === "polygons") {
    map.addLayer({
      id: "parcels-fill", type: "fill", source: "flood", "source-layer": "parcels", minzoom: 12,
      paint: {
        "fill-color": parcelColor,
        "fill-opacity": 0.85,  // with #c94a10 this keeps every class at >= 3:1 against the basemap (WCAG 1.4.11)
      },
    }, firstSymbol);
    map.addLayer({
      id: "parcels-line", type: "line", source: "flood", "source-layer": "parcels", minzoom: 14,
      paint: { "line-color": "#ffffff", "line-width": 0.6 },
    }, firstSymbol);
  } else if (parcelGeom === "points") {
    map.addLayer({
      id: "parcels-fill", type: "circle", source: "flood", "source-layer": "parcels", minzoom: 12,
      paint: {
        "circle-color": parcelColor, "circle-opacity": 0.85,
        "circle-radius": ["interpolate", ["linear"], ["zoom"], 12, 1.5, 15, 4, 18, 8],
        "circle-stroke-color": "#ffffff", "circle-stroke-width": ["interpolate", ["linear"], ["zoom"], 13, 0, 15, 0.6],
      },
    }, firstSymbol);
  } else if (!$("#lyr-tracts").checked) {
    $("#lyr-tracts").checked = true; setTracts(true); // tracts only: show the tract layer by default
  }
  const beforeParcels = map.getLayer("parcels-fill") ? "parcels-fill" : firstSymbol;
  // FEMA National Risk Index 'Very High' tracts: information only, not part of the hidden-risk flag (off by default)
  map.addLayer({
    id: "nri-line", type: "line", source: "flood", "source-layer": "tracts", filter: ["==", ["get", "r"], "Very High"],
    layout: { visibility: "none" },
    paint: { "line-color": "#3a3a8c", "line-width": ["interpolate", ["linear"], ["zoom"], 9, 1, 13, 2.5] },
  }, firstSymbol);
  if ($("#lyr-nri").checked) setNri(true);
  // renter share in hidden-risk tracts (off by default); hatch over low-reliability estimates
  const inIds = (ids) => ["in", ["to-string", ["get", "g"]], ["literal", ids]];
  map.addImage("hatch", hatchImage(), { pixelRatio: 2 });
  map.addLayer({
    id: "renters-fill", type: "fill", source: "flood", "source-layer": "tracts", filter: inIds(renterIds),
    layout: { visibility: "none" },
    paint: {
      "fill-color": ["match", ["to-string", ["get", "g"]], ...renterIds.flatMap((g) => [g, renterColor(tracts[g].rs)]), "#cccccc"],
      "fill-opacity": ["interpolate", ["linear"], ["zoom"], 9, 0.85, 12, 0.6, 14, 0.3],
    },
  }, beforeParcels);
  map.addLayer({
    id: "renters-hatch", type: "fill", source: "flood", "source-layer": "tracts", filter: inIds(renterLowIds),
    layout: { visibility: "none" }, paint: { "fill-pattern": "hatch", "fill-opacity": ["interpolate", ["linear"], ["zoom"], 12, 1, 14, 0.4] },
  }, beforeParcels);
  map.addLayer({
    id: "renters-line", type: "line", source: "flood", "source-layer": "tracts", filter: inIds(renterIds),
    layout: { visibility: "none" }, paint: { "line-color": "#00574a", "line-width": ["interpolate", ["linear"], ["zoom"], 9, 0.4, 13, 1.2] },
  }, beforeParcels);
  if ($("#lyr-renters").checked) setRenters(true);
  // Phase 9 model estimate (off by default); dashed outline marks it as an estimate layer
  map.addLayer({
    id: "model-fill", type: "fill", source: "flood", "source-layer": "tracts", filter: inIds(modelIds),
    layout: { visibility: "none" },
    paint: {
      "fill-color": ["match", ["to-string", ["get", "g"]], ...modelIds.flatMap((g) => [g, modelColor(tracts[g].me)]), "#cccccc"],
      "fill-opacity": ["interpolate", ["linear"], ["zoom"], 9, 0.85, 12, 0.6, 14, 0.3],
    },
  }, beforeParcels);
  map.addLayer({
    id: "model-line", type: "line", source: "flood", "source-layer": "tracts", filter: inIds(modelIds),
    layout: { visibility: "none" },
    paint: { "line-color": "#7e2251", "line-dasharray": [2, 2], "line-width": ["interpolate", ["linear"], ["zoom"], 9, 0.4, 13, 1.2] },
  }, beforeParcels);
  if ($("#lyr-model").checked) setModel(true);
  map.addSource("sel", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
  map.addLayer({ id: "sel-line", type: "line", source: "sel", paint: { "line-color": "#191919", "line-width": 2.5 } });

  map.once("idle", () => {
    perf.firstIdleMs = Math.round(performance.now() - t0);
    perf.readyMs = Math.round(performance.now()); // since navigation start
    perf.tileRequests = performance.getEntriesByType("resource").filter((e) => e.name.startsWith(pmUrl)).length;
    console.info("[perf] first idle", perf.firstIdleMs, "ms; PMTiles range requests:", perf.tileRequests);
  });
});

// ---------------------------------------------------------------- layer toggles + legend
function setVis(ids, on) { ids.forEach((id) => map.getLayer(id) && map.setLayoutProperty(id, "visibility", on ? "visible" : "none")); }
$("#lyr-parcels").addEventListener("change", (e) => setVis(["parcels-fill", "parcels-line"], e.target.checked));
function setTracts(on) { setVis(["tracts-fill", "tracts-line"], on); $("#tract-legend").hidden = !on; }
$("#lyr-tracts").addEventListener("change", (e) => setTracts(e.target.checked));
function setRenters(on) { setVis(["renters-fill", "renters-hatch", "renters-line"], on); $("#renter-legend").hidden = !on; }
$("#lyr-renters").addEventListener("change", (e) => setRenters(e.target.checked));
function setNri(on) { setVis(["nri-line"], on); $("#nri-legend").hidden = !on; }
$("#lyr-nri").addEventListener("change", (e) => setNri(e.target.checked));
function setModel(on) { setVis(["model-fill", "model-line"], on); $("#model-legend").hidden = !on; }
$("#lyr-model").addEventListener("change", (e) => setModel(e.target.checked));
$("#legend-toggle").addEventListener("click", (e) => {
  const open = e.currentTarget.getAttribute("aria-expanded") === "true";
  e.currentTarget.setAttribute("aria-expanded", String(!open));
  $("#legend-body").hidden = open;
});
if (window.matchMedia("(max-width: 640px)").matches) $("#legend-toggle").click();
$("#about-btn").addEventListener("click", () => $("#about").showModal());

// ---------------------------------------------------------------- key findings panel
// All numbers come from data/key_findings.json, written by src/05_analysis.py (copied by src/08_export.py).
const getJson = (u) => (u ? fetch(u).then((r) => (r.ok ? r.json() : null)).catch(() => null) : Promise.resolve(null));
Promise.all([getJson(CFG.keyFindings), getJson(CFG.renterExposure)]).then(([kf, rx]) => {
  if (!kf?.findings?.length) return; // no file: the panel stays hidden
  // renter extension: one headline from data/renter_exposure.json (src/06_renter_exposure.py)
  if (rx?.finding) kf.findings.push(rx.finding);
  const pct = (v) => fmt(v, 1) + "%";
  $("#kf-list").innerHTML = kf.findings.map((f) => {
    const main = f.unit === "%" ? pct(f.value) : fmt(f.value);
    const extra = f.compare_value != null ? ` <small>vs ${pct(f.compare_value)} ${esc(f.compare_label)}</small>`
      : f.pct != null ? ` <small>${pct(f.pct)} of ${esc(f.pct_of)}</small>`
      : f.unit === "%" && f.tracts != null ? ` <small>of all Harris County NFIP claims (${fmt(f.tracts)} tracts)</small>`
      : f.unit === "tracts" ? " <small>tracts</small>" : "";
    return `<div><dt>${esc(f.label)}</dt><dd>${main}${extra}</dd></div>`;
  }).join("");
  $("#kf-def").textContent = kf.definition;
  $("#kf-how").innerHTML = kf.findings.map((f) => `<li><strong>${esc(f.label)}.</strong> ${esc(f.how)}</li>`).join("");
  if (kf.method_url) $("#kf-method").href = kf.method_url;
  $("#kf-version").textContent = kf.version ?? "n/a";
  $("#kf-commit").textContent = kf.commit ?? "n/a";
  const panel = $("#findings");
  panel.open = window.matchMedia("(min-width: 1024px) and (min-height: 700px)").matches;
  panel.hidden = false;
});
// sensitivity note in the About dialog: numbers from data/sensitivity_summary.json (src/06_sensitivity_grid.py)
fetch(CFG.sensitivity).then((r) => (r.ok ? r.json() : null)).catch(() => null).then((s) => {
  if (!s) return; // no file: the note stays hidden
  s.main_pct = (100 * s.main_hidden) / s.residential;
  document.querySelectorAll("[data-sens]").forEach((el) => {
    const v = s[el.dataset.sens];
    el.textContent = el.dataset.sens === "sfha_overlap_change" ? (v > 0 ? "+" : "") + fmt(v)
      : el.dataset.sens.endsWith("_pct") ? fmt(v, 1) : fmt(v);
  });
  $("#sens-note").hidden = false;
});
// "Copy" buttons next to the citations (text taken from the page, so version and build are the live values)
document.querySelectorAll("button[data-copy]").forEach((btn) => btn.addEventListener("click", async () => {
  const text = document.getElementById(btn.dataset.copy).textContent.replace(/\s+/g, " ").trim();
  const status = $("#copy-status");
  try { await navigator.clipboard.writeText(text); status.textContent = "Citation copied."; }
  catch { status.textContent = "Copy failed: select the text and copy it by hand."; }
}));

// ---------------------------------------------------------------- popups
function zoneText(p) {
  const z = p.z || "";
  if (p.c === 0) return `${esc(z)}: inside the 100-year floodplain (SFHA)`;
  if (p.c === 1) return `${esc(z || "X")}: 0.2% annual chance (500-year) zone`;
  return z ? `${esc(z)}: minimal flood hazard` : "No mapped flood hazard";
}

function explanation(p, t) {
  if (p.c === 0) {
    return "This parcel lies inside FEMA's 100-year floodplain (Special Flood Hazard Area). Flood insurance is required " +
      "for mortgages from federally regulated or insured lenders, and FEMA expects at least a 1% chance of flooding each year.";
  }
  if (p.h === 1) {
    const why = [];
    if (p.t & 1) why.push(`its census tract has <strong>${fmt(t.per1k)}</strong> NFIP flood-insurance claims per 1,000 homes, in the top quarter of Harris County tracts (≥ ${fmt(threshold)})`);
    return "This parcel is <strong>outside</strong> FEMA's 100-year floodplain, so flood insurance is usually not required here. " +
      `But ${why.join(", and ")}. Homes like this can flood: about half of Harris County's flood-insurance claims were on properties rated outside the floodplain.`;
  }
  return "This parcel is outside FEMA's 100-year floodplain and its tract shows no strong tract-level signal in this analysis. " +
    "That does not mean no risk: floods regularly reach homes outside mapped floodplains.";
}

function popupHtml(p, t) {
  const color = p.c === 0 ? COLORS.sfha : p.h === 1 ? COLORS.hidden : COLORS.other;
  const head = p.c === 0 ? "Inside the 100-year floodplain" : p.h === 1 ? "Heavy tract-level flood-claims history (outside FEMA 100-year floodplain)" : "Outside the floodplain";
  const tractRows = t ? `
      <dt>Flood claims in tract</dt><dd>${fmt(t.claims)} since 1978 · ${fmt(t.claims_2000)} since 2000</dd>
      <dt>Claims per 1,000 homes</dt><dd>${fmt(t.per1k)} (county top-quarter threshold ${fmt(threshold)})</dd>
      <dt>Median building payment</dt><dd>${money(t.paid_median)} per paid claim</dd>
      <dt>FEMA NRI flood rating</dt><dd>${esc(t.nri_flood ?? "n/a")} (inland: ${esc(t.nri_inland ?? "n/a")}; coastal: ${esc(t.nri_coastal ?? "n/a")}); for information, not part of the flag</dd>
      <dt>Homes in tract</dt><dd>${fmt(t.parcels)} residential parcels, ${fmt(t.sfha_parcels)} inside the SFHA</dd>${renterHtml(t)}${modelHtml(t)}`
    : `<dt>Tract data</dt><dd>not available</dd>`;
  // why the parcel is (not) orange: tiles attribute t (0 none, 1 claims trigger), written per parcel by
  // src/08_export.py from the same rule as the analysis (the NRI is not part of the flag since December 2026)
  const trig = p.c === 0 ? "Not applicable (inside the floodplain)"
    : p.t & 1 ? `Claims rate (≥ ${fmt(threshold)} per 1,000 homes)`
    : `None (claims rate below ${fmt(threshold)} per 1,000 homes)`;
  const small = t?.small ? `<p class="limits">This tract has fewer than ${meta?.min_parcels ?? 50} homes, so its claims rate is not used for the hidden-risk flag (too few homes for a stable rate).</p>` : "";
  return `<div class="pp">
    <h3><span class="sw" style="--c:${color}"></span>${head}</h3>
    <dl>
      <dt>FEMA flood zone</dt><dd>${zoneText(p)}</dd>
      <dt>Hidden-risk trigger</dt><dd>${trig}</dd>
      ${tractRows}
      <dt>Census tract</dt><dd>${esc(p.g)}</dd>
    </dl>
    <p class="why">${explanation(p, t)}</p>
    ${small}${renterNote(t)}
    <p class="limits">Tract-level figures describe the neighborhood, not this property; not an official flood determination.</p>
  </div>`;
}

const popup = new maplibregl.Popup({ maxWidth: "380px", focusAfterOpen: false });
const narrow = () => window.matchMedia("(max-width: 640px)").matches;
// Opens the popup for what is drawn at a screen point. Returns true if something was found.
// opts.focus: move keyboard focus into the popup (used when it was opened from the keyboard or from search).
function openAt(point, lngLat, opts = {}) {
  const f = map.queryRenderedFeatures(point, { layers: ["parcels-fill"].filter((id) => map.getLayer(id)) })[0];
  let html = null;
  if (f) {
    const p = { ...f.properties, c: Number(f.properties.c), h: Number(f.properties.h), t: Number(f.properties.t) };
    map.getSource("sel").setData({ type: "Feature", geometry: f.geometry, properties: {} });
    html = popupHtml(p, tracts[p.g]);
  } else {
    const tf = map.queryRenderedFeatures(point, { layers: ["model-fill", "renters-fill", "tracts-fill"].filter((id) => map.getLayer(id)) })[0];
    if (tf) {
      map.getSource("sel").setData({ type: "FeatureCollection", features: [] });
      html = tractPopupHtml(tf.properties.g);
    }
  }
  if (!html) return false;
  popup.setLngLat(lngLat).setHTML(html).addTo(map);
  const el = popup.getElement();
  el.setAttribute("role", "dialog");
  el.setAttribute("aria-label", f ? "Parcel details" : "Tract details");
  // small screens: move the map so the popup has room above the point
  if (narrow()) map.easeTo({ center: lngLat, offset: [0, map.getContainer().clientHeight * 0.22], duration: 300 });
  if (opts.focus) el.querySelector(".maplibregl-popup-close-button")?.focus();
  return true;
}
function tractPopupHtml(g) {
  const t = tracts[g];
  return `<div class="pp"><h3>Census tract ${esc(g)}</h3><dl>
      <dt>Claims per 1,000 homes</dt><dd>${fmt(t?.per1k)} (${fmt(t?.claims)} claims since 1978)</dd>
      <dt>FEMA NRI flood rating</dt><dd>${esc(t?.nri_flood ?? "n/a")}</dd>
      <dt>Residential parcels</dt><dd>${fmt(t?.parcels)}</dd>${renterHtml(t)}${modelHtml(t)}</dl>${renterNote(t)}
      <p class="limits">Zoom in to see individual parcels.</p></div>`;
}
map.on("click", (e) => openAt(e.point, e.lngLat));
popup.on("close", () => map.getSource("sel")?.setData({ type: "FeatureCollection", features: [] }));

// keyboard: the map canvas is focusable (MapLibre: arrows pan, +/- zoom). Enter or Space opens the details for
// what is under the centre cross (shown while the map has keyboard focus); Escape closes the popup and
// returns focus to the map.
const canvas = map.getCanvas();
canvas.setAttribute("aria-describedby", "map-help");
canvas.addEventListener("keydown", (e) => {
  if (e.key !== "Enter" && e.key !== " ") return;
  e.preventDefault();
  const c = map.getContainer();
  const pt = [c.clientWidth / 2, c.clientHeight / 2];
  if (!openAt(pt, map.unproject(pt), { focus: true })) {
    $("#map-status").textContent = map.getZoom() < 12
      ? "Nothing to show here at this zoom. Zoom in with the plus key to see parcels."
      : "No residential parcel under the centre cross.";
  }
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && popup.isOpen()) { popup.remove(); canvas.focus(); }
});
for (const id of ["parcels-fill", "tracts-fill", "renters-fill"]) {
  map.on("mouseenter", id, () => (map.getCanvas().style.cursor = "pointer"));
  map.on("mouseleave", id, () => (map.getCanvas().style.cursor = ""));
}

// ---------------------------------------------------------------- search (Photon, open geocoder)
const form = $("#search"), list = $("#results");
let marker = null;
function showResults(items) { list.innerHTML = items; list.hidden = false; }
function label(p) {
  const line1 = [p.housenumber, p.street].filter(Boolean).join(" ") || p.name || "";
  const line2 = [p.name && p.street ? p.name : null, p.city || p.district, p.postcode].filter(Boolean).join(", ");
  return [line1, line2].filter(Boolean).join(" · ");
}
form.addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const q = $("#q").value.trim();
  if (q.length < 3) { showResults('<li class="msg">Type at least 3 characters.</li>'); return; }
  showResults('<li class="msg">Searching…</li>');
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 8000);
  try {
    const url = new URL(CFG.geocoder);
    url.search = new URLSearchParams({ q, limit: "6", lang: "en", bbox: HARRIS_BBOX.join(","), lat: "29.76", lon: "-95.37" });
    const r = await fetch(url, { signal: ctrl.signal });
    if (!r.ok) throw new Error("HTTP " + r.status);
    const data = await r.json();
    const feats = (data.features || []).filter((f) => f.geometry?.type === "Point");
    if (!feats.length) { showResults('<li class="msg">No matching place in Harris County. Try a street address with city.</li>'); return; }
    showResults(feats.map((f, i) => `<li role="option" tabindex="0" data-i="${i}">${esc(label(f.properties))}</li>`).join(""));
    list.querySelectorAll("li[data-i]").forEach((li) => {
      const go = () => {
        const f = feats[Number(li.dataset.i)];
        const [lon, lat] = f.geometry.coordinates;
        list.hidden = true;
        marker?.remove();
        marker = new maplibregl.Marker({ color: "#191919" }).setLngLat([lon, lat]).addTo(map);
        map.flyTo({ center: [lon, lat], zoom: 16.5, essential: true });
        // once the parcels at the address are drawn, open their details (focus moves in for keyboard users)
        // (triggerRepaint: if the map is already idle at moveend, "idle" would otherwise not fire again)
        map.once("moveend", () => { map.once("idle", () => {
          if (!openAt(map.project([lon, lat]), { lng: lon, lat }, { focus: keyboard })) {
            // e.g. the result is a street or a place rather than a house: hand the keyboard to the map
            $("#map-status").textContent = "No residential parcel exactly at this result (it may be a street or a place). " +
              "Click a parcel, or use the arrow keys and Enter on the map.";
            if (keyboard) canvas.focus();
          }
        }); map.triggerRepaint(); });
      };
      let keyboard = false;
      li.addEventListener("click", () => { keyboard = false; go(); });
      li.addEventListener("keydown", (e) => { if (e.key === "Enter") { keyboard = true; go(); } });
    });
  } catch (err) {
    showResults('<li class="msg">Search is unavailable right now (the open geocoder did not respond). You can still pan and zoom the map.</li>');
    console.warn("geocoder error", err);
  } finally {
    clearTimeout(timer);
  }
});
document.addEventListener("click", (e) => { if (!form.contains(e.target)) list.hidden = true; });
