// Phase 8c - measure the deployed web map in headless Chromium (Playwright).
// Usage: node src/08_measure.mjs <site-url> [out.json] [runs]
//
// Each run uses a fresh browser context (empty cache) and records:
//   initial  - time from navigation start until the map's first "idle" event (all visible tiles drawn),
//              and per source (PMTiles file, basemap, the site's own files): requests, KB transferred and
//              the time at which the last response arrived (network time);
//   zoom15   - the same after jumping to street level (zoom 15) over a dense residential area.
// The output has every run and the median of each value; a Markdown table is written next to the JSON.
// Headless Chromium on a CI runner has no GPU: WebGL is drawn in software (the renderer is recorded), so
// drawing time is slower than on a typical laptop. Network time and bytes do not depend on this.
import { chromium } from "playwright";
import { writeFileSync } from "node:fs";

const url = process.argv[2];
const out = process.argv[3] || "web_metrics.json";
const RUNS = Number(process.argv[4] || process.env.RUNS || 5);
if (!url) { console.error("usage: node src/08_measure.mjs <site-url> [out.json] [runs]"); process.exit(2); }

const VIEWPORT = { width: 1366, height: 768 };
const ZOOM_TARGET = { name: "Meyerland, Houston", center: [-95.465, 29.69], zoom: 15 };
const siteHost = new URL(url).host;
const kindOf = (u) => (u.includes(".pmtiles") ? "pmtiles"
  : new URL(u).host.endsWith("openfreemap.org") ? "basemap"
  : new URL(u).host === siteHost ? "site" : "other");

const median = (v) => { const s = v.filter((x) => x != null).sort((a, b) => a - b); if (!s.length) return null;
  const m = s.length >> 1; return s.length % 2 ? s[m] : Math.round((s[m - 1] + s[m]) / 2); };

async function oneRun(browser) {
  const ctx = await browser.newContext({ viewport: VIEWPORT });
  const page = await ctx.newPage();
  const reqs = []; const pending = [];
  page.on("requestfinished", (req) => pending.push((async () => {
    const t = req.timing();
    let bytes = 0;
    try { const s = await req.sizes(); bytes = s.responseBodySize + s.responseHeadersSize; } catch { /* ignore */ }
    reqs.push({ kind: kindOf(req.url()), start: t.startTime, end: t.startTime + Math.max(t.responseEnd, 0), bytes });
  })()));
  const failed = [];
  page.on("requestfailed", (req) => failed.push(`${kindOf(req.url())}: ${req.failure()?.errorText}`));

  await page.goto(url, { waitUntil: "load", timeout: 120_000 });
  await page.waitForFunction(() => window.__floodPerf && window.__floodPerf.readyMs != null, null, { timeout: 180_000 });
  const navStart = await page.evaluate(() => performance.timeOrigin);
  const readyMs = await page.evaluate(() => window.__floodPerf.readyMs);
  const tileSource = await page.evaluate(() => window.__floodPerf.tileSource);
  await Promise.all(pending);
  const summarise = (from, rows) => {
    const r = {};
    for (const k of ["pmtiles", "basemap", "site"]) {
      const x = rows.filter((q) => q.kind === k);
      r[k] = { requests: x.length, kb: Math.round(x.reduce((a, q) => a + q.bytes, 0) / 1024),
               networkMs: x.length ? Math.round(Math.max(...x.map((q) => q.end)) - from) : null };
    }
    return r;
  };
  const initial = { readyMs, ...summarise(navStart, reqs) };

  const tz = Date.now(); const n0 = reqs.length;
  const zoomMs = await page.evaluate((t) => new Promise((resolve) => {
    const map = window.__floodMap; const s = performance.now();
    map.once("idle", () => resolve(Math.round(performance.now() - s)));
    map.jumpTo({ center: t.center, zoom: t.zoom });
  }), ZOOM_TARGET);
  await Promise.all(pending);
  const parcels = await page.evaluate(() => window.__floodMap.queryRenderedFeatures({ layers: ["parcels-fill"] }).length);
  const zoom15 = { readyMs: zoomMs, parcelsDrawn: parcels, ...summarise(tz, reqs.slice(n0)) };
  const renderer = await page.evaluate(() => {
    const gl = document.createElement("canvas").getContext("webgl");
    const e = gl && gl.getExtension("WEBGL_debug_renderer_info");
    return e ? gl.getParameter(e.UNMASKED_RENDERER_WEBGL) : null;
  });
  await ctx.close();
  return { initial, zoom15, failed, renderer, tileSource };
}

const browser = await chromium.launch({ channel: process.env.PW_CHANNEL || undefined,  // e.g. PW_CHANNEL=msedge locally
  args: ["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"] });
const runs = [];
for (let i = 0; i < RUNS; i++) { runs.push(await oneRun(browser)); console.error(`run ${i + 1}/${RUNS} done`); }
const userAgent = await (async () => { const p = await browser.newPage(); const ua = await p.evaluate(() => navigator.userAgent); await p.close(); return ua; })();
await browser.close();

// median of every numeric leaf across runs
const med = (pick) => median(runs.map(pick));
const block = (ph) => ({
  readyMs: med((r) => r[ph].readyMs),
  ...(ph === "zoom15" ? { parcelsDrawn: med((r) => r.zoom15.parcelsDrawn) } : {}),
  ...Object.fromEntries(["pmtiles", "basemap", "site"].map((k) => [k, {
    requests: med((r) => r[ph][k].requests), kb: med((r) => r[ph][k].kb), networkMs: med((r) => r[ph][k].networkMs) }])),
});
const result = { url, measuredUtc: new Date().toISOString(), runs: RUNS, viewport: `${VIEWPORT.width}x${VIEWPORT.height}`,
  zoomTarget: ZOOM_TARGET, renderer: runs[0]?.renderer, userAgent,
  median: { initial: block("initial"), zoom15: block("zoom15") }, perRun: runs };
writeFileSync(out, JSON.stringify(result, null, 2));

const range = (pick) => { const v = runs.map(pick).filter((x) => x != null); return v.length ? `${Math.min(...v)}–${Math.max(...v)}` : "–"; };
const row = (label, pick, unit = "") => `| ${label} | ${med(pick) ?? "–"}${unit} | ${range(pick)} |`;
const md = [
  `### Web map measurements (median of ${RUNS} cold-cache runs)`,
  "",
  `Site: ${url} · viewport ${result.viewport} · renderer: ${result.renderer ?? "unknown"} · ${result.measuredUtc}`,
  "",
  "| Measure | Median | Range |", "|---|---|---|",
  row("First load: map ready (ms)", (r) => r.initial.readyMs),
  row("First load: PMTiles requests", (r) => r.initial.pmtiles.requests),
  row("First load: PMTiles KB", (r) => r.initial.pmtiles.kb),
  row("First load: last PMTiles response (ms after navigation)", (r) => r.initial.pmtiles.networkMs),
  row("First load: basemap requests", (r) => r.initial.basemap.requests),
  row("First load: basemap KB", (r) => r.initial.basemap.kb),
  row("First load: site files KB", (r) => r.initial.site.kb),
  row(`Zoom 15 (${ZOOM_TARGET.name}): map ready (ms)`, (r) => r.zoom15.readyMs),
  row("Zoom 15: parcels drawn", (r) => r.zoom15.parcelsDrawn),
  row("Zoom 15: PMTiles requests", (r) => r.zoom15.pmtiles.requests),
  row("Zoom 15: PMTiles KB", (r) => r.zoom15.pmtiles.kb),
  row("Zoom 15: last PMTiles response (ms after the jump)", (r) => r.zoom15.pmtiles.networkMs),
  row("Zoom 15: basemap KB", (r) => r.zoom15.basemap.kb),
  "",
  `Tiles served from: ${runs.map((r) => r.tileSource).join(", ")} (primary = Cloudflare R2, backup = GitHub Pages)`,
  "",
  `Failed or cancelled requests: ${runs.flatMap((r) => r.failed).join("; ") || "none"} (cancelled basemap tiles are normal when the view jumps)`,
  "",
].join("\n");
writeFileSync(out.replace(/\.json$/, "") + ".md", md);
console.log(md);
