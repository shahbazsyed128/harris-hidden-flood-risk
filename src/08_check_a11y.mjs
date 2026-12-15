// Accessibility check of the web map: automated WCAG rules (axe-core) in several states, plus a keyboard walk.
// Usage: node src/08_check_a11y.mjs <site-url> [out.md]
// Needs the npm packages playwright and axe-core next to this script (or on NODE_PATH); run it from a folder
// where both are installed, as with src/08_check_layout.mjs.
//
// States checked with axe-core (rule tags wcag2a, wcag2aa, wcag21a, wcag21aa, wcag22aa):
//   desktop 1366x768 default view; key findings panel open; About dialog open; parcel popup open (zoom 16);
//   all optional layers on; phone 390x844 default view.
// axe-core cannot judge colour contrast of text drawn on the WebGL map canvas or of map symbols; those are
// listed separately (contrast of the legend swatches against the basemap land colour is computed here).
// Keyboard walk: Tab order from page load, whether each stop shows a visible focus indicator, and the map flow
// (focus map, arrow keys pan, Enter opens the popup at the centre crosshair, Escape closes it and returns focus).
import { chromium } from "playwright";
import { createRequire } from "node:module";
import { readFileSync, writeFileSync } from "node:fs";

const require = createRequire(import.meta.url);
const AXE = readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
const AXE_VERSION = require("axe-core/package.json").version;
const url = process.argv[2];
const out = process.argv[3] || "a11y_check.md";
if (!url) { console.error("usage: node src/08_check_a11y.mjs <site-url> [out.md]"); process.exit(2); }
const TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

const browser = await chromium.launch({ args: ["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"] });
const idle = (p) => p.evaluate(() => new Promise((r) => { const m = window.__floodMap; m.once("idle", r); m.triggerRepaint(); }));

async function open(viewport, opts = {}) {
  const ctx = await browser.newContext({ viewport, ...opts });
  const p = await ctx.newPage();
  await p.goto(url, { waitUntil: "load", timeout: 120_000 });
  await p.waitForFunction(() => window.__floodPerf && window.__floodPerf.readyMs != null, null, { timeout: 180_000 });
  return { ctx, p };
}
async function axe(p) {
  await p.addScriptTag({ content: AXE });
  return p.evaluate(async (tags) => {
    const r = await window.axe.run(document, { runOnly: { type: "tag", values: tags } });
    return { violations: r.violations.map((v) => ({ id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.length,
                                                    targets: v.nodes.slice(0, 3).map((n) => n.target.join(" ")) })),
             passes: r.passes.length, incomplete: r.incomplete.map((v) => ({ id: v.id, nodes: v.nodes.length,
               why: v.nodes.slice(0, 3).map((n) => `${n.target.join(" ")}: ${(n.any[0] || n.all[0] || {}).message || ""}`) })) };
  }, TAGS);
}

const states = [];
const record = async (name, p) => { const r = await axe(p); states.push({ name, ...r }); console.error(`axe: ${name}: ${r.violations.length} violations`); };

// desktop states
{
  const { ctx, p } = await open({ width: 1366, height: 768 });
  await record("Desktop 1366x768, default view (key findings panel open)", p);
  await p.click("#about-btn"); await p.waitForTimeout(300);
  await record("About dialog open", p);
  await p.keyboard.press("Escape"); await p.waitForTimeout(200);
  await p.evaluate(() => { document.querySelector("#findings").open = false; });
  await p.evaluate(() => window.__floodMap.jumpTo({ center: [-95.30, 29.86], zoom: 16 })); await idle(p);
  const c = await p.evaluate(() => { const r = window.__floodMap.getCanvas().getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; });
  await p.mouse.click(c.x, c.y); await p.waitForTimeout(500);
  const popup = await p.evaluate(() => !!document.querySelector(".maplibregl-popup"));
  await record(`Parcel popup open (zoom 16)${popup ? "" : " - no popup at the centre point"}`, p);
  await p.keyboard.press("Escape");
  for (const id of ["#lyr-tracts", "#lyr-renters", "#lyr-model"]) { const el = await p.$(id); if (el && !(await el.isChecked())) await el.check(); }
  await p.waitForTimeout(500);
  await record("All optional layers on (legends shown)", p);
  await ctx.close();
}
{
  const { ctx, p } = await open({ width: 390, height: 844 }, { deviceScaleFactor: 3, isMobile: true, hasTouch: true });
  await record("Phone 390x844, default view", p);
  await ctx.close();
}

// keyboard walk
const { ctx, p } = await open({ width: 1366, height: 768 });
await p.evaluate(() => { document.querySelector("#findings").open = false; });
const stops = [];
for (let i = 0; i < 40; i++) {
  await p.keyboard.press("Tab");
  const s = await p.evaluate(() => {
    const el = document.activeElement; if (!el || el === document.body) return null;
    const cs = getComputedStyle(el);
    const visible = (cs.outlineStyle !== "none" && parseFloat(cs.outlineWidth) > 0) || cs.boxShadow !== "none";
    const name = el.getAttribute("aria-label") || el.labels?.[0]?.textContent || el.textContent || el.getAttribute("title") || el.id || "";
    return { tag: el.tagName.toLowerCase(), id: el.id || "", cls: (el.className && typeof el.className === "string") ? el.className.split(" ")[0] : "",
             name: name.replace(/\s+/g, " ").trim().slice(0, 60), focusVisible: visible };
  });
  if (!s) break;
  if (stops.length && stops[0].tag === s.tag && stops[0].id === s.id && stops[0].name === s.name) break;  // wrapped
  stops.push(s);
}
await p.evaluate(() => window.__floodMap.jumpTo({ center: [-95.30, 29.86], zoom: 16 })); await idle(p);
await p.focus(".maplibregl-canvas");
const c0 = await p.evaluate(() => window.__floodMap.getCenter().toArray());
await p.keyboard.press("ArrowRight"); await p.waitForTimeout(600);
const c1 = await p.evaluate(() => window.__floodMap.getCenter().toArray());
await p.keyboard.press("Enter"); await p.waitForTimeout(600);
const afterEnter = await p.evaluate(() => ({ popup: !!document.querySelector(".maplibregl-popup"),
  focusInPopup: !!document.activeElement.closest(".maplibregl-popup"), status: document.querySelector("#map-status")?.textContent.trim() }));
await p.keyboard.press("Escape"); await p.waitForTimeout(300);
const afterEsc = await p.evaluate(() => ({ popup: !!document.querySelector(".maplibregl-popup"),
  focusOnMap: document.activeElement.classList.contains("maplibregl-canvas") }));
await ctx.close();

// contrast of legend swatches against the basemap land colour (non-text contrast, WCAG 1.4.11 asks 3:1 for
// graphics needed to understand content). Colours are read from the running page's map style.
const { ctx: c2, p: p2 } = await open({ width: 1366, height: 768 });
const colours = await p2.evaluate(() => {
  const m = window.__floodMap, st = m.getStyle();
  const bg = st.layers.find((l) => l.type === "background")?.paint?.["background-color"];
  const sw = [...document.querySelectorAll("#legend-body > .keys .sw")].map((e) => ({
    label: (e.parentElement?.textContent || "").replace(/\s+/g, " ").trim().slice(0, 90), color: getComputedStyle(e).backgroundColor }));
  const op = m.getPaintProperty("parcels-fill", "fill-opacity");  // ["interpolate", ["linear"], ["zoom"], z0, o0, ...]
  const minOpacity = Array.isArray(op) ? Math.min(...op.slice(3).filter((_, i) => i % 2 === 1)) : Number(op);
  return { bg, sw, minOpacity };
});
await c2.close();
await browser.close();

const parse = (c) => {
  if (!c) return null;
  if (c.startsWith("#")) { const h = c.length === 4 ? [...c.slice(1)].map((x) => x + x).join("") : c.slice(1, 7); return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16)); }
  const m = c.match(/[\d.]+/g); if (!m) return null;
  if (c.startsWith("hsl")) { const [h, s, l] = m.map(Number); const a = (s / 100) * Math.min(l / 100, 1 - l / 100);
    const f = (n) => { const k = (n + h / 30) % 12; return Math.round(255 * (l / 100 - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)))); }; return [f(0), f(8), f(4)]; }
  return m.slice(0, 3).map(Number);
};
const lum = ([r, g, b]) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
const bgRgb = parse(typeof colours.bg === "string" ? colours.bg : null);

const L = [`# Web map accessibility check`, "", `Site: ${url} · axe-core ${AXE_VERSION} · rule tags ${TAGS.join(", ")} · ${new Date().toISOString()}`, "",
  "Generated by `src/08_check_a11y.mjs`. Automated rules find only part of all accessibility problems; the keyboard",
  "walk and the colour table below cover what axe-core cannot see (the WebGL map canvas).", "",
  "## Automated rules (axe-core)", "", "| State | Violations | Rules passed | Needs manual review |", "|---|---|---|---|",
  ...states.map((s) => `| ${s.name} | ${s.violations.length ? s.violations.map((v) => `${v.id} (${v.impact}, ${v.nodes} el.)`).join("; ") : "none"} | ${s.passes} | ${s.incomplete.map((v) => `${v.id} (${v.nodes})`).join("; ") || "none"} |`), ""];
const details = states.flatMap((s) => s.violations.map((v) => `- **${s.name}**: \`${v.id}\`: ${v.help}. Elements: ${v.targets.map((t) => `\`${t}\``).join(", ")}`));
if (details.length) L.push("Details:", "", ...details, "");
const review = [...new Map(states.flatMap((s) => s.incomplete.flatMap((v) => v.why.map((w) => [`${v.id}|${w}`, `- \`${v.id}\`: ${w}`])))).values()];
if (review.length) L.push("Items axe-core could not decide (checked by hand, see outputs/notes/performance.md):", "", ...review, "");
L.push("## Keyboard walk (desktop, from page load)", "", "| # | Element | Name | Visible focus indicator |", "|---|---|---|---|",
  ...stops.map((s, i) => `| ${i + 1} | ${s.tag}${s.id ? "#" + s.id : s.cls ? "." + s.cls : ""} | ${s.name.replace(/\|/g, "/")} | ${s.focusVisible ? "yes" : "**no**"} |`), "",
  `Map with keyboard: arrow key pans the map: ${c1[0] !== c0[0] ? "yes" : "**no**"}; Enter opens the popup at the centre: ${afterEnter.popup ? "yes" : "**no**"}` +
  ` (focus moved into it: ${afterEnter.focusInPopup ? "yes" : "no"}; status message: "${afterEnter.status || ""}"); Escape closes it: ${!afterEsc.popup ? "yes" : "**no**"}` +
  `, focus back on the map: ${afterEsc.focusOnMap ? "yes" : "**no**"}.`, "",
  "## Legend colours against the basemap", "", `Basemap background colour: ${typeof colours.bg === "string" ? colours.bg : JSON.stringify(colours.bg)}. ` +
  "WCAG 1.4.11 asks for 3:1 for graphics needed to understand content. Parcel fills are drawn semi-transparent over the " +
  "basemap, so the drawn contrast is lower than the swatch value; every class is also named in the legend and the popup, so colour is not the only cue.", "",
  `| Legend entry | Swatch colour | Contrast vs basemap | Drawn at the lowest parcel fill opacity (${colours.minOpacity}) |`, "|---|---|---|---|",
  ...colours.sw.map((s) => {
    const rgb = parse(s.color); if (!rgb || !bgRgb) return `| ${s.label} | ${s.color} | n/a | n/a |`;
    const drawn = rgb.map((v, i) => Math.round(v * colours.minOpacity + bgRgb[i] * (1 - colours.minOpacity)));
    const f = (x) => `${x.toFixed(2)}:1${x < 3 ? " (below 3:1)" : ""}`;
    return `| ${s.label} | ${s.color} | ${f(ratio(rgb, bgRgb))} | ${f(ratio(drawn, bgRgb))} |`; }), "");
writeFileSync(out, L.join("\n"));
console.log(L.join("\n"));
