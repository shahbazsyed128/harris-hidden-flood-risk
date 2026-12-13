"""Phase 7 - paper figures (300 dpi PNG + SVG) and Tables 1-2.

  outputs/figures/fig1_map_sfha_vs_hidden.{png,svg}   hexbin maps, SFHA vs hidden-risk parcels
  outputs/figures/fig2_parcels_by_class.{png,svg}     parcels by FEMA class, split by hidden-risk flag
  outputs/figures/fig3_architecture.{png,svg}         web-map pipeline diagram
  outputs/figures/captions.md
  outputs/tables/table1_headline.{csv,md}             Table 1, headline results
  outputs/tables/table2_sensitivity.{csv,md}          Table 2, sensitivity results

Colors: reference palette of the dataviz method (categorical slot 1 blue #257de0, slot 2 orange #f47230,
validated for colour-vision deficiency); one-hue sequential ramps for the maps.
"""
from __future__ import annotations

import json

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, Normalize  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

from common import INTERIM, PROCESSED, ROOT, TABLES, HiddenRiskRule, md_table  # noqa: E402

FIG = ROOT / "outputs" / "figures"
BLUE, ORANGE = "#257de0", "#f47230"
INK, INK2, GRID, AXIS, OTHER = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#d6d6d6"
BLUE_RAMP = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
ORANGE_RAMP = ["#fde4d6", "#fbc4a6", "#f89d70", "#f47230", "#d95a1c", "#ad4512", "#7a300b"]
HEX_M = 1000.0  # hexagon width ~1 km

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "text.color": INK, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "axes.edgecolor": AXIS, "svg.fonttype": "none",
    "savefig.dpi": 300, "figure.dpi": 100,
})


def save(fig, name: str) -> None:
    for ext in ("png", "svg"):
        fig.savefig(FIG / f"{name}.{ext}", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"wrote outputs/figures/{name}.png/.svg")


def footnote(fig, src: dict, extra: str = "", y: float = -0.04) -> None:
    """Footnote lines below the figure (bbox_inches='tight' keeps them in the saved file)."""
    lines = [extra] if extra else []
    if not src["official"]:
        lines.append("Provisional: FEMA flood zones from a development copy of the NFHL "
                     "(Esri Living Atlas), not the official FEMA MSC product.")
    if lines:
        fig.text(0.01, y, "\n".join(lines), fontsize=7, color=INK2, ha="left", va="top", linespacing=1.4)


# ---------------------------------------------------------------------------- Fig 1
def fig1(src: dict) -> dict:
    pts = gpd.read_parquet(INTERIM / "parcel_points.parquet", columns=["LOWPARCELID", "geometry"])
    hid = pd.read_parquet(PROCESSED / "parcels_hidden.parquet", columns=["LOWPARCELID", "sfha", "hidden_risk"])
    d = pts.merge(hid, on="LOWPARCELID", how="inner", validate="1:1")
    county = gpd.read_parquet(INTERIM / "harris_county.parquet")
    x, y = d.geometry.x.to_numpy(), d.geometry.y.to_numpy()
    xmin, ymin, xmax, ymax = county.total_bounds
    pad = 2000
    extent = (xmin - pad, xmax + pad, ymin - pad, ymax + pad)
    gridsize = int(round((extent[1] - extent[0]) / HEX_M))

    # common colour scale: 99th percentile of non-empty hex counts across both panels
    counts = []
    for m in (d.sfha.to_numpy(), d.hidden_risk.to_numpy()):
        hb = plt.hexbin(x[m], y[m], gridsize=gridsize, extent=extent, mincnt=1)
        counts.append(hb.get_array())
        plt.close()
    vmax = float(np.percentile(np.concatenate(counts), 99))

    fig, axes = plt.subplots(1, 2, figsize=(7.2, 4.0), constrained_layout=True)
    panels = [("a", "Parcels inside the 100-year floodplain (SFHA)", d.sfha.to_numpy(), BLUE_RAMP),
              ("b", "Hidden-risk parcels (outside the SFHA)", d.hidden_risk.to_numpy(), ORANGE_RAMP)]
    for ax, (tag, title, m, ramp) in zip(axes, panels):
        county.boundary.plot(ax=ax, color=AXIS, linewidth=0.6, zorder=1)
        county.plot(ax=ax, color="#f6f6f6", zorder=0)
        hb = ax.hexbin(x[m], y[m], gridsize=gridsize, extent=extent, mincnt=1,
                       cmap=LinearSegmentedColormap.from_list(tag, ramp), norm=Normalize(0, vmax),
                       linewidths=0, zorder=2)
        ax.set_title(f"({tag}) {title}\n{int(m.sum()):,} parcels", fontsize=9, loc="left", color=INK)
        ax.set_xlim(extent[0], extent[1]); ax.set_ylim(extent[2], extent[3])
        ax.set_aspect("equal"); ax.set_axis_off()
        cb = fig.colorbar(hb, ax=ax, orientation="horizontal", shrink=0.7, pad=0.02, aspect=30, extend="max")
        cb.set_label("Residential parcels per hexagon (≈0.9 km²)", color=INK2, fontsize=8)
        cb.outline.set_visible(False); cb.ax.tick_params(labelsize=7, length=0)
    # scale bar (20 km) and north arrow on panel a
    ax = axes[0]
    sx, sy = extent[0] + 4000, extent[2] + 4000
    ax.plot([sx, sx + 20000], [sy, sy], color=INK, linewidth=1.5, solid_capstyle="butt")
    ax.text(sx + 10000, sy + 1500, "20 km", ha="center", fontsize=7, color=INK)
    nx, ny = extent[1] - 5000, extent[3] - 9000
    ax.annotate("N", xy=(nx, ny + 6000), xytext=(nx, ny), ha="center", fontsize=8, color=INK,
                arrowprops=dict(arrowstyle="-|>", color=INK, lw=1))
    footnote(fig, src, "Projection EPSG:3081. Data: HCAD 2026 parcels, FEMA NFHL, OpenFEMA NFIP claims v3, "
             "FEMA NRI v1.20.", y=-0.01)
    save(fig, "fig1_map_sfha_vs_hidden")
    return {"hex_vmax": vmax, "gridsize": gridsize}


# ---------------------------------------------------------------------------- Fig 2
def fig2(src: dict) -> pd.DataFrame:
    h = pd.read_parquet(PROCESSED / "parcels_hidden.parquet", columns=["class_point", "hidden_risk"])
    rows = [("SFHA_100YR", "Inside 100-year floodplain\n(SFHA: A, AE, AO, VE)"),
            ("ZONE_500YR", "500-year zone\n(0.2% annual chance)"),
            ("MINIMAL", "Minimal / no mapped hazard")]
    tab = (h.groupby(["class_point", "hidden_risk"]).size().unstack(fill_value=0)
           .reindex([r[0] for r in rows]).fillna(0).astype(int))
    tab.columns = ["not_flagged" if not c else "hidden" for c in tab.columns]
    n = len(h)
    fig, ax = plt.subplots(figsize=(7.2, 2.8))
    ypos = np.arange(len(rows))[::-1]
    for yv, (cls, label) in zip(ypos, rows):
        if cls == "SFHA_100YR":
            segs = [(tab.loc[cls].sum(), BLUE, "inside SFHA")]
        else:
            segs = [(tab.loc[cls, "hidden"], ORANGE, "hidden"), (tab.loc[cls, "not_flagged"], OTHER, "other")]
        left = 0
        wide = all(v >= 150_000 for v, _, _ in segs)  # every segment wide enough for an inside label
        for val, col, kind in segs:
            ax.barh(yv, val, left=left, height=0.62, color=col, edgecolor="white", linewidth=2)
            if wide and val > 0:
                ax.text(left + val / 2, yv, f"{val:,}\n({100 * val / n:.1f}%)", va="center", ha="center",
                        fontsize=7.5, color="white" if col == BLUE else INK)
            left += val
        if not wide:  # one combined label to the right of the bar
            if cls == "SFHA_100YR":
                txt = f"{segs[0][0]:,} ({100 * segs[0][0] / n:.1f}%)"
            else:
                txt = (f"hidden-risk {segs[0][0]:,} ({100 * segs[0][0] / n:.1f}%)\n"
                       f"not flagged {segs[1][0]:,} ({100 * segs[1][0] / n:.1f}%)")
            ax.text(left + 10_000, yv, txt, va="center", ha="left", fontsize=7.5, color=INK)
    ax.set_yticks(ypos, [r[1] for r in rows], fontsize=8.5, color=INK)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(
        lambda v, _: "0" if v == 0 else f"{v / 1000:,.0f}k"))
    ax.set_xlabel(f"Residential parcels (n = {n:,})")
    ax.grid(axis="x", color=GRID, linewidth=0.6); ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis="y", length=0)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=BLUE, label="Inside SFHA"), Patch(color=ORANGE, label="Hidden-risk"),
                       Patch(facecolor=OTHER, edgecolor=AXIS, label="Outside SFHA, not flagged")],
              loc="lower left", bbox_to_anchor=(0, 1.0), ncols=3, frameon=False, fontsize=8)
    footnote(fig, src, y=-0.06)
    save(fig, "fig2_parcels_by_class")
    return tab


# ---------------------------------------------------------------------------- Fig 3
def fig3() -> None:
    fig, ax = plt.subplots(figsize=(7.2, 3.9))
    ax.set_xlim(0, 100); ax.set_ylim(14, 63); ax.set_axis_off()
    fs = 6.0

    def box(x, y, w, h, title, lines, accent=False):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1.0",
                                    facecolor="#eef5fe" if accent else "#f6f6f6",
                                    edgecolor=BLUE if accent else AXIS, linewidth=0.9))
        ax.text(x + 1.0, y + h - 1.2, title, fontsize=7.5, fontweight="bold", va="top", color=INK)
        ax.text(x + 1.0, y + h - 4.4, "\n".join(lines), fontsize=fs, va="top", color=INK2, linespacing=1.35)

    def arrow(x1, y1, x2, y2):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=8,
                                     color=INK2, linewidth=0.9))

    box(1, 40, 23, 22, "1  Public data", ["HCAD parcels + accounts", "FEMA NFHL (S_FLD_HAZ_AR)",
                                           "OpenFEMA NFIP claims v3", "FEMA NRI v1.20 (tracts)",
                                           "Census TIGER 2020 / 2010", "", "01_download.py:",
                                           "checksums + dates"])
    box(27, 40, 23, 22, "2  Python pipeline", ["geopandas, shapely, pyogrio", "02 prepare (EPSG:3081)",
                                                "03 classify FEMA zone", "04 tract claims + NRI",
                                                "05 hidden-risk rule", "06 sensitivity",
                                                "GeoParquet in data/"], accent=True)
    box(53, 52, 22, 10, "3a  Paper outputs", ["07 figures (PNG, SVG)", "Tables 1-2, methods notes"])
    box(53, 40, 22, 10, "3b  Tile build", ["08 export to EPSG:4326", "tippecanoe -> PMTiles",
                                          "GitHub Actions (Linux)"], accent=True)
    box(78, 52, 21, 10, "4a  Archive", ["Zenodo release (DOI)", "code, tables, tiles"])
    box(78, 40, 21, 10, "4b  Hosting", ["Cloudflare R2: PMTiles", "(HTTP range requests)",
                                       "GitHub Pages: web/"])
    box(27, 17, 72, 15, "5  Browser (home buyer)", [
        "Static site: MapLibre GL JS + pmtiles.js; no server or database.",
        "Parcels coloured by FEMA class and hidden-risk flag; tract layer with claims density.",
        "Click popup: FEMA zone, tract claim history, NRI rating, plain-language meaning and limits.",
        "Open basemap (no API key); open geocoder for address search."], accent=True)
    arrow(24.4, 51, 26.6, 51)
    arrow(50.4, 57, 52.6, 57)
    arrow(50.4, 45, 52.6, 45)
    arrow(75.4, 57, 77.6, 57)
    arrow(75.4, 45, 77.6, 45)
    arrow(88.5, 39.6, 88.5, 32.4)
    ax.text(87.5, 36, "tiles + site", fontsize=fs, color=INK2, ha="right", va="center")
    ax.text(1, 31.5, "Reproducible: pinned\nrequirements, Makefile /\ntasks.py, download\nmanifest with SHA-256.",
            fontsize=fs, color=INK2, va="top", linespacing=1.35)
    save(fig, "fig3_architecture")


# ---------------------------------------------------------------------------- tables
def tables(src: dict) -> None:
    head = pd.read_csv(TABLES / "phase5_headline.csv")
    t1 = head.rename(columns={"measure": "Measure", "value": "Value", "note": "Note"})
    t1["Value"] = [f"{v:,.0f}" if float(v).is_integer() else f"{v:,.2f}" for v in t1.Value]
    t1.to_csv(TABLES / "table1_headline.csv", index=False)
    rule = HiddenRiskRule()
    md = ["# Table 1. Headline results", ""]
    if not src["official"]:
        md += ["*Provisional: development copy of the FEMA NFHL.*", ""]
    md += [f"Hidden-risk rule: `{rule.describe()}`.", ""] + md_table(t1.fillna(""))
    (TABLES / "table1_headline.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    s = pd.read_csv(TABLES / "phase6_sensitivity.csv")
    t2 = pd.DataFrame({
        "Group": s.group, "Variant": s.variant, "Hidden-risk parcels": s.hidden_parcels,
        "% of residential": s.pct_of_residential.round(1), "% of non-SFHA": s.pct_of_non_sfha.round(1),
        "Per SFHA parcel": s.hidden_per_sfha_parcel.round(2), "Change vs main (%)": s.pct_change_vs_baseline.round(1),
        "Claims threshold": s.claims_threshold.round(1), "SFHA parcels": s.sfha_parcels,
        "% claims in non-SFHA-dominated tracts": s.pct_claims_in_non_sfha_dominated_tracts.round(1)})
    t2.to_csv(TABLES / "table2_sensitivity.csv", index=False)
    md = ["# Table 2. Sensitivity of the hidden-risk count", ""]
    if not src["official"]:
        md += ["*Provisional: development copy of the FEMA NFHL.*", ""]
    md += ["Each row changes one parameter of the main rule unless its group is 'candidate'. "
           "Claims threshold = claims per 1,000 residential parcels (per 1,000 accounts for option C).", ""]
    md += md_table(t2)
    (TABLES / "table2_sensitivity.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("wrote outputs/tables/table1_headline.* and table2_sensitivity.*")


def captions(src: dict, f1: dict, tab: pd.DataFrame) -> None:
    rule = HiddenRiskRule()
    hex_km2 = (np.sqrt(3) / 2) * (HEX_M / 1000) ** 2  # flat-to-flat width HEX_M approx.
    prov = (" Provisional: FEMA zones from a development copy of the NFHL." if not src["official"] else "")
    L = ["# Figure captions", "",
         f"**Figure 1.** Residential parcels in Harris County, Texas, (a) inside the FEMA 100-year floodplain "
         f"(Special Flood Hazard Area, SFHA) and (b) outside the SFHA but classified as hidden-risk: located in "
         f"a census tract whose NFIP claims per 1,000 residential parcels are in the top quartile (among tracts "
         f"with at least {rule.min_parcels} residential parcels) or whose FEMA National Risk Index flood rating is "
         f"'{rule.nri_min}'. Parcels (interior points) are aggregated to hexagons 1 km across "
         f"(~{hex_km2:.2f} km²); both panels share one colour scale (capped at the 99th percentile of hexagon "
         f"counts, {f1['hex_vmax']:.0f} parcels). Projection EPSG:3081.{prov}", "",
         f"**Figure 2.** Residential parcels by FEMA flood-zone class (interior-point method). Bars outside the "
         f"SFHA are split into hidden-risk parcels and parcels not flagged. Hidden-risk: "
         f"{int(tab.get('hidden', pd.Series(dtype=int)).sum()):,} parcels.{prov}", "",
         "**Figure 3.** Architecture of the reproducible pipeline and the open web map: public data are "
         "downloaded with checksums, processed in Python (GeoParquet, EPSG:3081), summarised for the paper and "
         "exported to vector tiles (PMTiles) served from object storage to a static MapLibre GL JS site.", ""]
    (FIG / "captions.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def main() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    src = json.loads((INTERIM / "nfhl_source.json").read_text(encoding="utf-8"))
    f1 = fig1(src)
    tab = fig2(src)
    fig3()
    tables(src)
    captions(src, f1, tab)


if __name__ == "__main__":
    main()
