"""Phase 7 - paper figures (600 dpi PNG + SVG) and Tables 1-3.

  outputs/figures/fig1_map_sfha_vs_hidden.{png,svg}   hexbin maps, SFHA vs hidden-risk parcels, with a parcel-level
                                                      inset of northeast Houston (panel c)
  outputs/figures/fig2_parcels_by_class.{png,svg}     parcels by FEMA class, split by hidden-risk flag
  outputs/figures/fig3_architecture.{png,svg}         pipeline and web-map architecture
  outputs/figures/fig4_harvey_validation.{png,svg}    Hurricane Harvey validation (src/06_validation_harvey.py)
  outputs/figures/captions.md
  outputs/tables/table1_key_findings.{csv,md}         Table 1, key findings (outputs/key_findings.json)
  outputs/tables/table2_sensitivity.{csv,md}          Table 2, sensitivity grid (outputs/tables/sensitivity.csv)
  outputs/tables/table3_validation.{csv,md}           Table 3, Harvey validation (outputs/tables/validation.csv)
  outputs/tables/tableS1_sensitivity_variants.{csv,md}  Table S1, one-parameter variants (phase6_sensitivity.csv)

Colors: reference palette of the dataviz method (categorical slot 1 blue #257de0, slot 2 orange darkened to #c94a10 for contrast,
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
BLUE, ORANGE = "#257de0", "#c94a10"  # same as the web map (dark orange, >= 3:1 on light grounds)
INK, INK2, GRID, AXIS, OTHER = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#d6d6d6"
BLUE_RAMP = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
ORANGE_RAMP = ["#fde4d6", "#fbc4a6", "#f89d70", "#f47230", "#d95a1c", "#ad4512", "#7a300b"]
HEX_M = 1000.0  # hexagon width ~1 km
# Fig 1 inset: northeast Houston (Greens and Halls Bayou area), lon/lat box
INSET_LONLAT = (-95.36, 29.78, -95.18, 29.92)

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "text.color": INK, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "axes.edgecolor": AXIS, "svg.fonttype": "none",
    "savefig.dpi": 600, "figure.dpi": 100,
    "svg.hashsalt": "harris-hidden-flood-risk",  # fixed SVG element IDs, so reruns give identical files
})


def save(fig, name: str) -> None:
    for ext in ("png", "svg"):
        fig.savefig(FIG / f"{name}.{ext}", bbox_inches="tight", facecolor="white",
                    metadata={"Date": None} if ext == "svg" else None)  # no timestamp in the SVG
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

    fig = plt.figure(figsize=(7.2, 8.6), constrained_layout=True)
    gs = fig.add_gridspec(2, 2, height_ratios=[1, 1.08])
    axes = [fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1])]
    # inset extent in the map projection
    from shapely.geometry import box as sbox
    ib = gpd.GeoSeries([sbox(*INSET_LONLAT)], crs="EPSG:4326").to_crs(county.crs).total_bounds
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
        ax.add_patch(plt.Rectangle((ib[0], ib[1]), ib[2] - ib[0], ib[3] - ib[1], fill=False, edgecolor=INK,
                                   linewidth=0.9, zorder=4))
        ax.text(ib[0], ib[3] + 1200, "c", fontsize=8, color=INK, zorder=4)
    # (c) parcel-level inset: every residential parcel's interior point, coloured by class
    axc = fig.add_subplot(gs[1, :])
    m_in = (x >= ib[0]) & (x <= ib[2]) & (y >= ib[1]) & (y <= ib[3])
    cls = np.where(d.sfha.to_numpy(), 0, np.where(d.hidden_risk.to_numpy(), 1, 2))
    for k, col, lab in [(2, OTHER, "outside SFHA, not flagged"), (1, ORANGE, "hidden-risk"), (0, BLUE, "inside SFHA")]:
        mk = m_in & (cls == k)
        axc.scatter(x[mk], y[mk], s=0.35, color=col, linewidths=0, rasterized=True, zorder=2 + (2 - k),
                    label=f"{lab} ({int(mk.sum()):,})")
    county.boundary.plot(ax=axc, color=AXIS, linewidth=0.6, zorder=1)
    axc.set_xlim(ib[0], ib[2]); axc.set_ylim(ib[1], ib[3]); axc.set_aspect("equal")
    axc.set_xticks([]); axc.set_yticks([]); axc.set_xlabel(""); axc.set_ylabel("")
    for sp in axc.spines.values():
        sp.set_edgecolor(INK); sp.set_linewidth(0.9)
    axc.set_title(f"(c) Northeast Houston, parcel level ({INSET_LONLAT[1]:.2f}-{INSET_LONLAT[3]:.2f}°N, "
                  f"{-INSET_LONLAT[0]:.2f}-{-INSET_LONLAT[2]:.2f}°W): {int(m_in.sum()):,} residential parcels",
                  fontsize=9, loc="left", color=INK)
    axc.legend(loc="upper center", bbox_to_anchor=(0.5, -0.01), ncols=3, frameon=False, fontsize=7.5,
               markerscale=12, handletextpad=0.3)
    sxc, syc = ib[0] + 800, ib[1] + 800
    axc.plot([sxc, sxc + 2000], [syc, syc], color=INK, linewidth=1.5, solid_capstyle="butt", zorder=6)
    axc.text(sxc + 1000, syc + 300, "2 km", ha="center", fontsize=7, color=INK, zorder=6)
    # scale bar (20 km) and north arrow on panel a
    ax = axes[0]
    sx, sy = extent[0] + 4000, extent[2] + 4000
    ax.plot([sx, sx + 20000], [sy, sy], color=INK, linewidth=1.5, solid_capstyle="butt")
    ax.text(sx + 10000, sy + 1500, "20 km", ha="center", fontsize=7, color=INK)
    nx, ny = extent[1] - 5000, extent[3] - 9000
    ax.annotate("N", xy=(nx, ny + 6000), xytext=(nx, ny), ha="center", fontsize=8, color=INK,
                arrowprops=dict(arrowstyle="-|>", color=INK, lw=1))
    footnote(fig, src, "Projection EPSG:3081. Data: HCAD 2026 parcels, FEMA NFHL, OpenFEMA NFIP claims v3.",
             y=-0.01)
    save(fig, "fig1_map_sfha_vs_hidden")
    return {"hex_vmax": vmax, "gridsize": gridsize, "inset_parcels": int(m_in.sum())}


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
                                           "Census TIGER 2020 / 2010", "Census ACS B25003 (tenure)",
                                           "01_download.py: checksums"])
    box(27, 40, 23, 22, "2  Python pipeline", ["geopandas, shapely, pyogrio", "02 prepare (EPSG:3081)",
                                                "03 classify FEMA zone", "04 tract claims + NRI",
                                                "05 hidden-risk rule", "06 sensitivity grid,",
                                                "   Harvey validation, renters"], accent=True)
    box(53, 52, 22, 10, "3a  Paper outputs", ["07 figures (PNG, SVG)", "Tables 1-4, methods notes"])
    box(53, 40, 22, 10, "3b  Tile build", ["08 export to EPSG:4326", "tippecanoe -> PMTiles",
                                          "GitHub Actions (Linux)"], accent=True)
    box(78, 52, 21, 10, "4a  Archive", ["Zenodo release (DOI)", "code, tables, tiles"])
    box(78, 40, 21, 10, "4b  Hosting", ["Cloudflare R2: PMTiles", "(HTTP range requests)",
                                       "GitHub Pages: web/"])
    box(27, 17, 72, 15, "5  Browser (home buyer)", [
        "Static site: MapLibre GL JS + pmtiles.js; no server or database.",
        "Parcels colored by FEMA class and hidden-risk flag; tract layer with claims density.",
        "Popup (click or keyboard): FEMA zone, why flagged, tract claims, NRI rating (information), limits.",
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


# ---------------------------------------------------------------------------- Fig 4
def fig4(src: dict) -> dict:
    v = pd.read_csv(TABLES / "validation.csv")
    v = v[~v.variant.str.startswith(("Copernicus", "USGS"))]  # no-claims checks: Table 3 panels B and C
    prim = "A: pre-2017 claims trigger (primary)"
    a = v[(v.variant == prim) & v.group.isin(["SFHA", "hidden risk", "neither"])].set_index("group")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.2, 4.0), gridspec_kw={"width_ratios": [1, 1.45]},
                                   constrained_layout=True)
    groups = [("SFHA", "Inside\nSFHA", BLUE), ("hidden risk", "Hidden\nrisk\n(pre-2017)", ORANGE),
              ("neither", "Not\nflagged\n(outside\nSFHA)", OTHER)]
    for i, (g, lab, col) in enumerate(groups):
        r = a.loc[g]
        ax1.bar(i, r.claims_per_1000_parcels, width=0.62, color=col, edgecolor="white", linewidth=2)
        ax1.errorbar(i, r.claims_per_1000_parcels, yerr=[[r.claims_per_1000_parcels - r.ci95_low],
                     [r.ci95_high - r.claims_per_1000_parcels]], color=INK, capsize=3, linewidth=0.9)
        ax1.text(i, r.ci95_high + 6, f"{r.claims_per_1000_parcels:.0f}", ha="center", va="bottom", fontsize=8, color=INK)
    ax1.set_xticks(range(3), [g[1] for g in groups], fontsize=7, color=INK)
    ax1.set_ylim(0, a.ci95_high.max() * 1.15)
    ax1.set_ylabel("Harvey claims per 1,000 residential parcels")
    ax1.set_title("(a) Harvey NFIP claims by group", fontsize=9, loc="left", color=INK)
    ax1.grid(axis="y", color=GRID, linewidth=0.6); ax1.set_axisbelow(True)
    for sp in ("top", "right"):
        ax1.spines[sp].set_visible(False)
    ax1.tick_params(axis="x", length=0)

    r = v[v.group == "ratio hidden / neither"].reset_index(drop=True)
    yv = np.arange(len(r))[::-1]
    for yy, row in zip(yv, r.itertuples()):
        ref = row.variant.startswith("Reference")
        col = INK2 if ref else ORANGE
        ax2.plot([row.ci95_low, row.ci95_high], [yy, yy], color=col, linewidth=1.6, solid_capstyle="butt")
        ax2.plot(row.claims_per_1000_parcels, yy, "o", color=col, markersize=5, markeredgecolor="white",
                 markeredgewidth=0.8)
        ax2.text(row.ci95_high + 0.12, yy, f"{row.claims_per_1000_parcels:.2f}", va="center", fontsize=7, color=INK)
    short = {prim: "A: pre-2017 claims, homes as of 2017 (primary)",
             "A, today's parcels (trigger and rates include homes improved after 2017)": "A, today's parcels",
             "A, today's parcels in the rates only (trigger as primary)": "A, today's parcels (rates only)",
             "A, parcels of unknown year kept": "A, homes of unknown year kept",
             "A, trigger from claims before 2015": "A, claims before 2015 only",
             "A, trigger from claims before 2010": "A, claims before 2010 only"}
    labels = [short.get(t, t.replace("A, ", "A, ").replace("Reference (circular): all-years claims trigger, as on the map",
                                                               "Reference: all-years trigger (circular)")
                        .replace("tracts with >= 95% of parcels on pre-Harvey FIRM panels", "pre-Harvey FIRM panels only"))
              for t in r.variant]
    ax2.set_yticks(yv, labels, fontsize=7, color=INK)
    ax2.axvline(1, color=AXIS, linewidth=0.9, zorder=0)
    ax2.set_xlim(0, max(r.ci95_high) + 0.9)
    ax2.set_xlabel("Rate ratio, hidden-risk vs not flagged (95% CI)")
    ax2.set_title("(b) Robustness of the rate ratio", fontsize=9, loc="left", color=INK)
    ax2.grid(axis="x", color=GRID, linewidth=0.6); ax2.set_axisbelow(True)
    for sp in ("top", "right", "left"):
        ax2.spines[sp].set_visible(False)
    ax2.tick_params(axis="y", length=0)
    footnote(fig, src, "Outside-SFHA claims grouped by floodZoneCurrent and the claim's 2020 tract; 95% intervals: "
             "cluster bootstrap over tracts. Source: src/06_validation_harvey.py.", y=-0.02)
    save(fig, "fig4_harvey_validation")
    pr = a.loc["hidden risk"].claims_per_1000_parcels / a.loc["neither"].claims_per_1000_parcels
    return {"ratio": float(pr)}


# ---------------------------------------------------------------------------- tables
def tables(src: dict) -> None:
    kf = json.loads((ROOT / "outputs" / "key_findings.json").read_text(encoding="utf-8"))
    # Short definitions for the paper table; the full wording stays in key_findings.json ("how").
    thr = kf["claims_threshold_per1k"]
    short = {
        "residential_parcels": "HCAD parcels with a residential state class",
        "sfha_parcels": "Interior point in an A or V flood zone",
        "zone500_parcels": "Interior point in a 0.2% annual-chance flood zone",
        "hidden_risk_parcels": "Outside the SFHA; tract meets the claims trigger",
        "claims_share_non_sfha_tracts": "Share of all Harris County claims, in tracts where more than half "
                                        "of residential parcels lie outside the SFHA",
        "tracts_claims_trigger": f"At least {thr:.1f} claims per 1,000 residential parcels "
                                 "(tracts with at least 50 parcels)",
    }
    missing = [f["id"] for f in kf["findings"] if f["id"] not in short]
    if missing:
        raise SystemExit(f"Table 1: no short definition for {missing}")
    t1 = pd.DataFrame([{"Measure": f["label"],
                        "Value": (f"{f['value']:.1f}%" if f["unit"] == "%" else f"{f['value']:,}"),
                        "Share": (f"{f['pct']:.1f}% of {f['pct_of']}" if "pct" in f else ""),
                        "Definition": short[f["id"]]} for f in kf["findings"]])
    t1.to_csv(TABLES / "table1_key_findings.csv", index=False)
    md = ["# Table 1. Key findings for residential parcels in Harris County, Texas", ""]
    if not src["official"]:
        md += ["*Provisional: development copy of the FEMA NFHL.*", ""]
    md += ["Hidden-risk parcels lie outside the Federal Emergency Management Agency (FEMA) 100-year floodplain "
           "(Special Flood Hazard Area, SFHA) in a 2020 census tract with at least "
           f"{thr:.1f} National Flood Insurance Program (NFIP) claims per 1,000 residential parcels (the top quarter "
           "of tracts with at least 50 residential parcels). "
           "Parcels are placed in flood zones by an interior point. HCAD, Harris Central Appraisal District. "
           f"Source: `outputs/key_findings.json` (build {kf['commit']}).", ""]
    md += md_table(t1)
    (TABLES / "table1_key_findings.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    g = pd.read_csv(TABLES / "sensitivity.csv")
    t2g = pd.DataFrame({
        "Claims threshold": g.claims_threshold_choice + np.where(g.is_main, " (main)", ""),
        "NRI trigger": g.nri_choice, "SFHA test": g.sfha_choice, "Hidden-risk parcels": g.hidden_parcels,
        "% of residential": g.pct_of_residential.round(1), "% of non-SFHA": g.pct_of_non_sfha.round(1),
        "Change vs main (%)": g.pct_change_vs_main.round(1), "Agreement with main (Jaccard)": g.jaccard_with_main.round(3),
        "Claims threshold (per 1,000)": g.claims_threshold_per1k.round(1), "Tracts: claims trigger": g.tracts_claims_trigger,
        "Tracts: NRI trigger": g.tracts_nri_trigger})
    t2g.to_csv(TABLES / "table2_sensitivity.csv", index=False)
    md = ["# Table 2. Sensitivity of the hidden-risk count (12-run grid)", "",
          "Every combination of claims threshold, NRI trigger (none in the main definition, or OR NRI Very High, the "
          "alternative definition) and SFHA test; all else as in the main definition. "
          "Source: `outputs/tables/sensitivity.csv` (src/06_sensitivity_grid.py). One-parameter variants: Table S1.", ""]
    md += md_table(t2g)
    (TABLES / "table2_sensitivity.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    # main-text version: interior-point runs only (the 50% area-overlap test changes each count by < 0.5%) and the
    # columns the text uses; the full grid is Supplementary Table S4
    pt = g[g.sfha_choice == "interior point"]
    key = ["claims_threshold_choice", "nri_choice"]
    ov = g[g.sfha_choice != "interior point"].set_index(key).hidden_parcels
    overlap_max = float((100 * ov / pt.set_index(key).hidden_parcels - 100).abs().max())
    tm = pd.DataFrame({
        "Claims threshold": pt.claims_threshold_choice + np.where(pt.is_main, " (main)", ""),
        "NRI trigger": pt.nri_choice.map(lambda v: "none" if v.startswith("none") else "OR Very High"),
        "Hidden-risk parcels": pt.hidden_parcels,
        "% of residential": pt.pct_of_residential.round(1), "Change vs main (%)": pt.pct_change_vs_main.round(1),
        "Agreement with main (Jaccard)": pt.jaccard_with_main.round(3),
        "Claims threshold (per 1,000)": pt.claims_threshold_per1k.round(1)})
    md = ["# Table 2. Sensitivity of the hidden-risk count to the claims threshold and an NRI trigger", "",
          "Claims threshold crossed with the NRI trigger (none in the main definition, or OR NRI Very High, the "
          "alternative definition); parcels placed in flood zones by interior point; all else as in the main "
          f"definition. A 50% area-overlap test instead changes each count by at most {overlap_max:.1f}% (all 12 "
          "runs: Supplementary Table S4; one-parameter variants: Table S1).", ""]
    md += md_table(tm)
    (TABLES / "table2_sensitivity_main.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    v = pd.read_csv(TABLES / "validation.csv")

    def t3_panel(vv: pd.DataFrame, col: str, panel: str) -> pd.DataFrame:
        vv = vv[vv.group.isin(["SFHA", "hidden risk", "neither", "ratio hidden / neither"])]
        piv = vv.pivot_table(index="variant", columns="group", values=col, sort=False)
        ci = vv[vv.group == "ratio hidden / neither"].set_index("variant")
        # field name yr_impr -> plain words in the paper table (the variant keys in the outputs stay unchanged)
        label = [s.replace("yr_impr <= ", "HCAD year improved <= ") for s in piv.index]
        return pd.DataFrame({"Panel": panel, "Variant": label, "SFHA rate": piv["SFHA"].round(1).values,
                             "Hidden-risk rate": piv["hidden risk"].round(1).values,
                             "Neither rate": piv["neither"].round(1).values,
                             "Rate ratio (hidden / neither)": piv["ratio hidden / neither"].round(2).values,
                             "95% CI": [f"{ci.loc[i, 'ci95_low']:.2f}-{ci.loc[i, 'ci95_high']:.2f}" for i in piv.index]})
    ext = v.variant.str.startswith("Copernicus")
    usgs = v.variant.str.startswith("USGS")
    ta = t3_panel(v[~ext & ~usgs & v.variant.str.match(r"^(A|B|Reference)")], "claims_per_1000_parcels", "A")
    tb = t3_panel(v[ext], "flooded_per_1000_parcels", "B")
    tc = t3_panel(v[usgs], "flooded_per_1000_parcels", "C")
    pd.concat([ta, tb, tc]).to_csv(TABLES / "table3_validation.csv", index=False)
    md = ["# Table 3. Hurricane Harvey validation", "",
          "Hidden-risk flag built from claims before 2017 only (except the reference row), on the housing stock as of 2017. "
          "Source: "
          "`outputs/tables/validation.csv` (src/06_validation_harvey.py); design and weaknesses: "
          "`outputs/notes/validation.md`.", "",
          "**Panel A.** Harvey NFIP claims per 1,000 residential parcels improved by 2017 (HCAD year improved), except the "
           "today's-parcels rows.", ""]
    md += md_table(ta.drop(columns="Panel"))
    md += ["**Panel B.** Residential parcels inside the Copernicus EMSR229 radar flood extent (2017-08-28) per 1,000 "
           "parcels; no claims used. 100 m radar misses most urban flooding, and most parcels inside the extent were "
           "improved after 2017 (see the note).", ""]
    md += md_table(tb.drop(columns="Panel"))
    md += ["**Panel C.** USGS data, no claims used: residential parcels inside the USGS San Jacinto basin Harvey "
           "inundation polygon (interpolated from surveyed high-water marks on a terrain model; parcels inside its "
           "mapped boundary in north Harris only), and parcels within 250 m or 500 m of a USGS STN Harvey high-water "
           "mark (county-wide), per 1,000 parcels. High-water marks are not placed at random (see the note).", ""]
    md += md_table(tc.drop(columns="Panel"))
    (TABLES / "table3_validation.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    for old in ("table1_headline.csv", "table1_headline.md"):
        (TABLES / old).unlink(missing_ok=True)

    s = pd.read_csv(TABLES / "phase6_sensitivity.csv")
    t2 = pd.DataFrame({
        "Group": s.group, "Variant": s.variant.str.replace(r" \(option [BC]\)", "", regex=True),
        "Hidden-risk parcels": s.hidden_parcels,
        "% of residential": s.pct_of_residential.round(1), "% of non-SFHA": s.pct_of_non_sfha.round(1),
        "Per SFHA parcel": s.hidden_per_sfha_parcel.round(2), "Change vs main (%)": s.pct_change_vs_baseline.round(1),
        "Claims threshold": s.claims_threshold.round(1), "SFHA parcels": s.sfha_parcels,
        "% claims in non-SFHA-dominated tracts": s.pct_claims_in_non_sfha_dominated_tracts.round(1)})
    t2.to_csv(TABLES / "tableS1_sensitivity_variants.csv", index=False)
    md = ["# Table S1. Sensitivity of the hidden-risk count: one-parameter variants", ""]
    if not src["official"]:
        md += ["*Provisional: development copy of the FEMA NFHL.*", ""]
    md += ["Each row changes one parameter of the main rule unless its group is 'candidate'. "
           "Claims threshold = claims per 1,000 residential parcels (per 1,000 accounts for option C).", ""]
    md += md_table(t2)
    (TABLES / "tableS1_sensitivity_variants.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("wrote outputs/tables/table1_key_findings.*, table2_sensitivity.*, table3_validation.*, tableS1_*")


def captions(src: dict, f1: dict, tab: pd.DataFrame, f4: dict) -> None:
    rule = HiddenRiskRule()
    hex_km2 = (np.sqrt(3) / 2) * (HEX_M / 1000) ** 2  # flat-to-flat width HEX_M approx.
    prov = (" Provisional: FEMA zones from a development copy of the NFHL." if not src["official"] else "")
    L = ["# Figure captions", "",
         f"**Figure 1.** Residential parcels in Harris County, Texas, (a) inside the FEMA 100-year floodplain "
         f"(Special Flood Hazard Area, SFHA) and (b) outside the SFHA but classified as hidden-risk: located in "
         f"a census tract whose NFIP claims per 1,000 residential parcels are in the top quartile (among tracts "
         f"with at least {rule.min_parcels} residential parcels). Parcels (interior points) are aggregated to hexagons 1 km across "
         f"(~{hex_km2:.2f} km²); both panels share one color scale (capped at the 99th percentile of hexagon "
         f"counts, {f1['hex_vmax']:.0f} parcels). (c) Parcel-level detail for northeast Houston (box c in a and b; "
         f"{f1['inset_parcels']:,} residential parcels, each drawn at its interior point). Projection EPSG:3081.{prov}", "",
         f"**Figure 2.** Residential parcels by FEMA flood-zone class (interior-point method). Bars outside the "
         f"SFHA are split into hidden-risk parcels and parcels not flagged. Hidden-risk: "
         f"{int(tab.get('hidden', pd.Series(dtype=int)).sum()):,} parcels.{prov}", "",
         "**Figure 3.** Architecture of the reproducible pipeline and the open web map: public data are "
         "downloaded with checksums, processed in Python (GeoParquet, EPSG:3081), summarized for the paper and "
         "exported to vector tiles (PMTiles) served from object storage to a static MapLibre GL JS site. "
         "HCAD, Harris Central Appraisal District; FEMA, Federal Emergency Management Agency; NFHL, National "
         "Flood Hazard Layer; NFIP, National Flood Insurance Program; NRI, National Risk Index; ACS, American "
         "Community Survey; TIGER, Topologically Integrated Geographic Encoding and Referencing.", "",
         "**Figure 4.** Hurricane Harvey validation. The hidden-risk flag was rebuilt from NFIP claims before 2017 "
         "only and compared with the claims tagged \"Hurricane Harvey\"; residential parcels are those improved by 2017 "
         "(HCAD year improved). (a) Harvey claims per 1,000 residential parcels inside the SFHA, in the hidden-risk group and outside the SFHA without the flag (claims placed by "
         "their current flood zone and 2020 tract). (b) Rate ratio, hidden-risk vs not flagged, for the primary "
         f"classification ({f4['ratio']:.2f}) and robustness variants; gray: the all-years trigger used on the map, "
         "which includes Harvey (circular, for reference). Whiskers: 95% intervals from a cluster bootstrap over "
         "tracts.", ""]
    (FIG / "captions.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def main() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    src = json.loads((INTERIM / "nfhl_source.json").read_text(encoding="utf-8"))
    f1 = fig1(src)
    tab = fig2(src)
    fig3()
    f4 = fig4(src)
    tables(src)
    captions(src, f1, tab, f4)


if __name__ == "__main__":
    main()
