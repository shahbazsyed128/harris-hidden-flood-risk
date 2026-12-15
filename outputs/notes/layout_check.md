# Header layout check

URL: http://localhost:8765/  
Run: 2026-12-15T06:17:50.450Z (src/08_check_layout.mjs)

## Sweep 320-2560 px (10 px steps to 1100, then 100 px)

| Engine | Text scale | Widths tested | Failures |
|---|---|---|---|
| chromium | 100% (Verdana) | 93 | none |
| chromium | 130% (Verdana) | 93 | none |
| chromium | 150% (Verdana) | 93 | none |
| firefox | 100% (Verdana) | 93 | none |
| firefox | 130% (Verdana) | 93 | none |
| firefox | 150% (Verdana) | 93 | none |
| webkit | 100% (Verdana) | 93 | none |
| webkit | 130% (Verdana) | 93 | none |
| webkit | 150% (Verdana) | 93 | none |

## Reference widths, normal text

| Engine | Width | Header height | Search width | About label | Title cut | Sideways scroll | Tab order | Enter opens About |
|---|---|---|---|---|---|---|---|---|
| chromium | 360 | 95 px | 340 px | "About" | no | no | q → Search → about-btn | yes |
| chromium | 768 | 52 px | 429 px | "About the data" | no | no | q → Search → about-btn | yes |
| chromium | 1366 | 52 px | 460 px | "About the data" | no | no | q → Search → about-btn | yes |
| chromium | 1920 | 52 px | 460 px | "About the data" | no | no | q → Search → about-btn | yes |
| chromium | 2560 | 52 px | 460 px | "About the data" | no | no | q → Search → about-btn | yes |
| firefox | 360 | 95 px | 340 px | "About" | no | no | q → Search → about-btn | yes |
| firefox | 768 | 52 px | 429 px | "About the data" | no | no | q → Search → about-btn | yes |
| firefox | 1366 | 52 px | 460 px | "About the data" | no | no | q → Search → about-btn | yes |
| firefox | 1920 | 52 px | 460 px | "About the data" | no | no | q → Search → about-btn | yes |
| firefox | 2560 | 52 px | 460 px | "About the data" | no | no | q → Search → about-btn | yes |
| webkit | 360 | 95 px | 340 px | "About" | no | no | q → Search → about-btn | yes |
| webkit | 768 | 52 px | 429 px | "About the data" | no | no | q → Search → about-btn | yes |
| webkit | 1366 | 52 px | 460 px | "About the data" | no | no | q → Search → about-btn | yes |
| webkit | 1920 | 52 px | 460 px | "About the data" | no | no | q → Search → about-btn | yes |
| webkit | 2560 | 52 px | 460 px | "About the data" | no | no | q → Search → about-btn | yes |

**Result: no failures.**
