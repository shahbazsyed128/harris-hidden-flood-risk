"""Renter exposure - paper figure (300 dpi PNG + SVG). Run after src/06_renter_exposure.py.

  outputs/figures/fig5_renter_share_hidden.{png,svg}   renter share of households in hidden-risk tracts
  outputs/figures/captions_renters.md                  caption for Figure 5 (Table 4: outputs/tables/table4_*)

Colours: one-hue aqua ramp (dataviz method, ordinal check passed: monotone lightness, light end >= 2:1 on white);
blue, orange and violet are already used for the SFHA, hidden-risk parcels and tract claims.
Low-reliability tracts (CV > 30%) are hatched, so the cue does not rely on colour.
"""
from __future__ import annotations

import json

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from common import INTERIM, PROCESSED, ROOT  # noqa: E402

FIG = ROOT / "outputs" / "figures"
DERIVED = ROOT / "data" / "derived"
RENTER_RAMP = ["#5ec9ab", "#2fb091", "#009679", "#007a62", "#00574a"]
BINS = [0, 0.2, 0.4, 0.6, 0.8, 1.0001]
LABELS = ["< 20%", "20–40%", "40–60%", "60–80%", "≥ 80%"]
INK, INK2, AXIS, OTHER = "#191919", "#666666", "#c2c2c2", "#e9e9e9"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "text.color": INK, "axes.labelcolor": INK2,
    "axes.edgecolor": AXIS, "svg.fonttype": "none", "savefig.dpi": 300, "figure.dpi": 100,
    "hatch.color": "#ffffff", "hatch.linewidth": 0.7,
    "svg.hashsalt": "harris-hidden-flood-risk",  # fixed SVG element IDs, so reruns give identical files
})


def main() -> None:
    res = json.loads((DERIVED / "renter_exposure.json").read_text(encoding="utf-8"))
    rt = pd.read_csv(DERIVED / "renter_tracts.csv", dtype={"GEOID": str})
    tracts = gpd.read_parquet(PROCESSED / "tracts_risk.parquet", columns=["GEOID", "geometry"])
    county = gpd.read_parquet(INTERIM / "harris_county.parquet").to_crs(tracts.crs)
    g = tracts.merge(rt, on="GEOID", how="left", validate="1:1")
    hid = g[g.hidden_tract.fillna(False).astype(bool) & ~g.no_households.fillna(True).astype(bool)].copy()
    hid["bin"] = pd.cut(hid.renter_share, BINS, right=False, labels=False)

    fig, ax = plt.subplots(figsize=(7.2, 6.2), constrained_layout=True)
    g.plot(ax=ax, color=OTHER, edgecolor="white", linewidth=0.2, zorder=1)
    for i, c in enumerate(RENTER_RAMP):
        part = hid[hid.bin == i]
        if len(part):
            part.plot(ax=ax, color=c, edgecolor="white", linewidth=0.3, zorder=2)
    low = hid[hid.low_reliability.astype(bool)]
    if len(low):
        low.plot(ax=ax, facecolor="none", edgecolor="white", hatch="//////", linewidth=0, zorder=3)
    county.boundary.plot(ax=ax, color=AXIS, linewidth=0.6, zorder=4)
    ax.set_axis_off()
    ax.set_aspect("equal")

    handles = [Patch(facecolor=c, edgecolor="none", label=lab) for c, lab in zip(RENTER_RAMP, LABELS)]
    handles += [Patch(facecolor="#2fb091", edgecolor="white", hatch="//////",
                      label="Low reliability (CV > 30%)"),
                Patch(facecolor=OTHER, edgecolor="none", label="Not a hidden-risk tract")]
    ax.legend(handles=handles, title="Renter share of households\n(hidden-risk tracts)", loc="lower left",
              frameon=False, fontsize=8, title_fontsize=8, alignment="left")
    m = res["main"]
    ax.set_title(f"Renter households in hidden-risk tracts: {m['pct_renters_in_hidden']:.1f}% of the county's "
                 f"renters vs {m['pct_owners_in_hidden']:.1f}% of owners",
                 fontsize=9, loc="left", color=INK)
    for ext in ("png", "svg"):
        fig.savefig(FIG / f"fig5_renter_share_hidden.{ext}", bbox_inches="tight", facecolor="white",
                    metadata={"Date": None} if ext == "svg" else None)
    plt.close(fig)
    print("wrote outputs/figures/fig5_renter_share_hidden.png/.svg")

    rel = res["reliability"]
    cap = (f"**Figure 5.** Renter share of occupied housing units (households) in the {rel['hidden_tracts']} hidden-risk "
           f"census tracts of Harris County, Texas (2020 tracts containing at least one hidden-risk residential parcel, "
           f"main definition); other tracts in grey. Source: {res['acs']['dataset']}, table B25003 (Tenure). "
           f"Hatched: low-reliability estimate (coefficient of variation of the renter share > 30%; "
           f"{rel['low_reliability_hidden_tracts']} hidden-risk tracts). Hidden-risk tracts hold "
           f"{m['pct_renters_in_hidden']:.1f}% (±{m['pct_renters_in_hidden_moe']:.1f}) of the county's renter households "
           f"and {m['pct_owners_in_hidden']:.1f}% (±{m['pct_owners_in_hidden_moe']:.1f}) of its owner households "
           f"(90% margins of error). Tract-level estimates: they do not describe the risk of any individual household. "
           "Projection EPSG:3081.")
    (FIG / "captions_renters.md").write_text("# Figure captions (renter extension)\n\n" + cap + "\n\n"
                                             "Table 4: outputs/tables/table4_renter_exposure.md\n", encoding="utf-8")
    print("wrote outputs/figures/captions_renters.md")


if __name__ == "__main__":
    main()
