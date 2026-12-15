// Header layout check (Playwright): is any header control pushed off-screen?
//
//   npm install --no-save playwright@1 && npx playwright install chromium firefox webkit
//   python src/serve.py --port 8765            (in another terminal)
//   node src/08_check_layout.mjs [url] [outputs/notes/layout_check.md]
//
// For each engine (Chromium, Firefox, WebKit) and text scale (100%, 130%, 150%, applied to the header's
// px font sizes with a wide font, Verdana, to stand in for enlarged text and wide system fonts) the
// viewport is swept from 320 to 2560 px. A width fails when a header control extends past the viewport,
// the page scrolls sideways, or the search box is narrower than 100 px. The five reference widths
// (360, 768, 1366, 1920, 2560) are also checked at normal text size, with the tab order and the About
// dialog opening from the keyboard.
import { chromium, firefox, webkit } from "playwright";
import { writeFileSync } from "node:fs";

const url = process.argv[2] || "http://localhost:8765/";
const outFile = process.argv[3] || "outputs/notes/layout_check.md";
const engines = { chromium, firefox, webkit };
const sweep = [];
for (let w = 320; w <= 2560; w += w < 1100 ? 10 : 100) sweep.push(w);
const REF = [360, 768, 1366, 1920, 2560];

const scaleCss = (s) => `.bar, .bar * { font-family: Verdana, "DejaVu Sans", sans-serif !important; }
.title h1 { font-size: ${16 * s}px !important; } .title .sub { font-size: ${12 * s}px !important; }
.search input, .bar button { font-size: ${14 * s}px !important; }`;

const measure = () => {
  const vw = document.documentElement.clientWidth, q = (s) => document.querySelector(s);
  const els = [...document.querySelectorAll(".bar > *, .bar button, .bar input")].filter((e) => !e.closest("[hidden]"));
  const over = els.filter((e) => { const r = e.getBoundingClientRect(); return r.width && (r.right > vw + 0.5 || r.left < -0.5); })
    .map((e) => e.id || e.className || e.tagName.toLowerCase());
  const cut = (s) => q(s).scrollWidth > q(s).clientWidth;
  return { vw, over, input: Math.round(q("#q").getBoundingClientRect().width),
    search: Math.round(q("#search").getBoundingClientRect().width),
    bar: Math.round(q(".bar").getBoundingClientRect().height), hscroll: document.documentElement.scrollWidth > vw,
    titleCut: cut(".title h1") || cut(".title .sub"),
    about: q("#about-btn .lbl-extra").getBoundingClientRect().width > 1 ? "About the data" : "About" }; // visible label
};

const L = ["# Header layout check", "", `URL: ${url}  `, `Run: ${new Date().toISOString()} (src/08_check_layout.mjs)`, "",
  "## Sweep 320-2560 px (10 px steps to 1100, then 100 px)", "",
  "| Engine | Text scale | Widths tested | Failures |", "|---|---|---|---|"];
const R = ["## Reference widths, normal text", "",
  "| Engine | Width | Header height | Search width | About label | Title cut | Sideways scroll | Tab order | Enter opens About |",
  "|---|---|---|---|---|---|---|---|---|"];
let failures = 0;
for (const [name, eng] of Object.entries(engines)) {
  const b = await eng.launch();
  for (const s of [1, 1.3, 1.5]) {
    const p = await b.newPage({ viewport: { width: 1366, height: 800 } });
    await p.goto(url, { waitUntil: "domcontentloaded" });
    await p.addStyleTag({ content: scaleCss(s) });
    const bad = [];
    for (const w of sweep) {
      await p.setViewportSize({ width: w, height: 800 });
      const r = await p.evaluate(measure);
      if (r.over.length || r.hscroll || r.input < 100) bad.push(`${w} (${r.over.join(",") || `input ${r.input}px`})`);
    }
    failures += bad.length;
    L.push(`| ${name} | ${s * 100}% (Verdana) | ${sweep.length} | ${bad.length ? bad.join("; ") : "none"} |`);
    await p.close();
  }
  for (const w of REF) {
    const p = await b.newPage({ viewport: { width: w, height: 800 } });
    await p.goto(url, { waitUntil: "domcontentloaded" });
    await p.waitForTimeout(500);
    const r = await p.evaluate(measure);
    const order = [];
    for (let i = 0; i < 3; i++) { await p.keyboard.press("Tab"); order.push(await p.evaluate(() => document.activeElement.id || document.activeElement.textContent.trim())); }
    await p.focus("#about-btn"); await p.keyboard.press("Enter");
    const opened = await p.evaluate(() => document.querySelector("#about").open);
    if (r.over.length || r.hscroll || !opened) failures++;
    R.push(`| ${name} | ${w} | ${r.bar} px | ${r.search} px | "${r.about}" | ${r.titleCut ? "yes" : "no"} | ${r.hscroll ? "yes" : "no"} | ${order.join(" → ")} | ${opened ? "yes" : "no"} |`);
    await p.close();
  }
  await b.close();
}
const md = [...L, "", ...R, "", `**Result: ${failures ? failures + " failure(s)" : "no failures"}.**`, ""].join("\n");
writeFileSync(outFile, md);
console.log(md);
process.exit(failures ? 1 : 0);
