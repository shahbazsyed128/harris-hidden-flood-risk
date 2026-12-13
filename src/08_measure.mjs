// Phase 8c - measure the deployed web map in headless Chromium (Playwright).
// Usage: node src/08_measure.mjs <site-url> [out.json]
// Records: time from navigation to the map's first "idle" event (all visible tiles rendered), number of
// PMTiles HTTP range requests, bytes transferred for them, and the same after zooming to parcel level.
// Note: headless Chromium renders WebGL in software, so absolute times are conservative (slower than a
// typical laptop) but comparable between builds.
import { chromium } from "playwright";
import { writeFileSync } from "node:fs";

const url = process.argv[2];
const out = process.argv[3] || "web_metrics.json";
if (!url) { console.error("usage: node src/08_measure.mjs <site-url> [out.json]"); process.exit(2); }

const browser = await chromium.launch({ args: ["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"] });
const page = await browser.newPage({ viewport: { width: 1366, height: 768 } });
const pm = { requests: 0, bytes: 0 };
page.on("requestfinished", async (req) => {
  if (!req.url().includes(".pmtiles")) return;
  pm.requests += 1;
  try { pm.bytes += (await req.sizes()).responseBodySize; } catch { /* ignore */ }
});

const t0 = Date.now();
await page.goto(url, { waitUntil: "load", timeout: 120_000 });
await page.waitForFunction(() => window.__floodPerf && window.__floodPerf.firstIdleMs !== null, null, { timeout: 180_000 });
const first = await page.evaluate(() => ({ ...window.__floodPerf }));
const initial = { wallMs: Date.now() - t0, firstIdleMs: first.firstIdleMs, pmtilesRequests: pm.requests, pmtilesKB: Math.round(pm.bytes / 1024) };

// zoom to a dense neighbourhood at parcel level and wait for idle again
const before = { ...pm };
const tz = Date.now();
await page.evaluate(() => new Promise((resolve) => {
  const map = window.__floodMap;
  if (!map) return resolve();
  map.once("idle", resolve);
  map.jumpTo({ center: [-95.55, 29.72], zoom: 15 });
}));
const zoomed = { ms: Date.now() - tz, pmtilesRequests: pm.requests - before.requests, pmtilesKB: Math.round((pm.bytes - before.bytes) / 1024) };

const result = { url, measuredUtc: new Date().toISOString(), viewport: "1366x768", initial, zoom15: zoomed,
  userAgent: await page.evaluate(() => navigator.userAgent) };
writeFileSync(out, JSON.stringify(result, null, 2));
console.log(JSON.stringify(result, null, 2));
await browser.close();
