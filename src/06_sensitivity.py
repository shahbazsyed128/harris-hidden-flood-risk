"""Phase 6 - sensitivity of the headline hidden-risk number to thresholds and methods.

Each variant changes one parameter of the baseline HiddenRiskRule (src/common.py), plus a few
combined candidate definitions. For every variant:
  hidden-risk parcels and units, share of all residential parcels and of non-SFHA parcels,
  ratio to SFHA parcels, change vs baseline, number of tracts meeting each trigger, and the share of all
  Harris NFIP claims in tracts where > 50% of residential parcels are outside the (variant's) SFHA.

Outputs
  outputs/tables/phase6_sensitivity.csv
  outputs/notes/phase6_sensitivity.md
"""
from __future__ import annotations

import json
from dataclasses import replace

import numpy as np
import pandas as pd

from common import INTERIM, NOTES, PROCESSED, TABLES, HiddenRiskRule, apply_rule, md_table

BASE = HiddenRiskRule()
DOMINATED_MIN = 0.5

VARIANTS: list[tuple[str, HiddenRiskRule]] = [
    ("main", BASE),
    # claims-density threshold
    ("claims", replace(BASE, name="claims: top tercile (P66.7)", claims_quantile=2 / 3)),
    ("claims", replace(BASE, name="claims: top decile (P90)", claims_quantile=0.90)),
    ("claims", replace(BASE, name="claims: since 2000 only", density_col="claims_2000p_per1k")),
    ("claims", replace(BASE, name="claims: residential occupancy only", density_col="res_claims_all_per1k")),
    # small-tract handling (Phase 4 options)
    ("small tracts", replace(BASE, name="min. parcels: none (option B)", min_parcels=1)),
    ("small tracts", replace(BASE, name="min. parcels: 25", min_parcels=25)),
    ("small tracts", replace(BASE, name="min. parcels: 100", min_parcels=100)),
    ("small tracts", replace(BASE, name="density per 1,000 res. accounts (option C)",
                             density_col="claims_all_per1k_acct")),
    # NRI threshold / triggers
    ("NRI", replace(BASE, name="NRI threshold >= Relatively Moderate", nri_min="Relatively Moderate")),
    ("NRI", replace(BASE, name="NRI threshold >= Relatively High (initial threshold)", nri_min="Relatively High")),
    ("NRI", replace(BASE, name="inland NRI rating only (no coastal)", nri_col="IFLD_RISKR")),
    ("triggers", replace(BASE, name="claims trigger only (no NRI)", use_nri=False)),
    ("triggers", replace(BASE, name="NRI trigger only (no claims)", use_claims=False)),
    ("triggers", replace(BASE, name="both triggers required (claims P75 AND NRI Very High)", combine="and")),
    ("triggers", replace(BASE, name="both triggers, NRI >= Relatively High", combine="and",
                         nri_min="Relatively High")),
    # SFHA definition
    ("SFHA", replace(BASE, name="SFHA by area overlap >= 50%", class_col="class_overlap50")),
    ("SFHA", replace(BASE, name="SFHA by area overlap >= 1% (any)", sfha_share_min=0.01)),
    ("SFHA", replace(BASE, name="SFHA by area overlap >= 75%", sfha_share_min=0.75)),
    # combined candidate definitions (more than one parameter changed)
    ("candidate", replace(BASE, name="claims P90 only (no NRI)", claims_quantile=0.90, use_nri=False)),
    ("candidate", replace(BASE, name="initial NRI threshold (>= Relatively High) + area overlap >= 1%", nri_min="Relatively High",
                          sfha_share_min=0.01)),
]


def main() -> None:
    src = json.loads((INTERIM / "nfhl_source.json").read_text(encoding="utf-8"))
    parcels = pd.read_parquet(PROCESSED / "parcels_risk.parquet")
    tracts = pd.read_parquet(PROCESSED / "tracts_risk.parquet").drop(columns="geometry")
    tracts["claims_all_per1k_acct"] = np.where(tracts.res_accounts > 0,
                                               1000 * tracts.claims_all / tracts.res_accounts, np.nan)
    total_claims = len(pd.read_parquet(INTERIM / "nfip_harris.parquet", columns=["id"]))
    n = len(parcels)

    rows = []
    base_hidden = None
    for group, rule in VARIANTS:
        p = apply_rule(parcels, tracts, rule)
        hid = p.hidden_risk
        n_sfha = int(p.sfha.sum())
        n_hid = int(hid.sum())
        if base_hidden is None:
            base_hidden = n_hid
        # claims in non-SFHA-dominated tracts under this variant's SFHA definition
        share_non = 1 - p.groupby("GEOID").sfha.mean()
        dom = share_non[share_non > DOMINATED_MIN].index
        dom_claims = tracts.set_index("GEOID").loc[lambda t: t.index.isin(dom), "claims_all"].sum()
        trig = p.drop_duplicates("GEOID")
        rows.append({
            "group": group, "variant": rule.name, "rule": rule.describe(),
            "sfha_parcels": n_sfha, "hidden_parcels": n_hid,
            "hidden_units": int(p.loc[hid, "n_res_accounts"].sum()),
            "pct_of_residential": 100 * n_hid / n, "pct_of_non_sfha": 100 * n_hid / (n - n_sfha),
            "hidden_per_sfha_parcel": n_hid / n_sfha,
            "change_vs_baseline": n_hid - base_hidden, "pct_change_vs_baseline": 100 * (n_hid - base_hidden) / base_hidden,
            "claims_threshold": p.attrs["claims_threshold"] if rule.use_claims else np.nan,
            "tracts_claims_trigger": int(trig.trig_claims.sum()), "tracts_nri_trigger": int(trig.trig_nri.sum()),
            "pct_claims_in_non_sfha_dominated_tracts": 100 * dom_claims / total_claims,
        })
        print(f"{rule.name:45s} hidden={n_hid:>9,}  ({100 * n_hid / n:5.1f}% of residential)", flush=True)

    t = pd.DataFrame(rows)
    t.to_csv(TABLES / "phase6_sensitivity.csv", index=False, float_format="%.3f")

    show = t[["group", "variant", "hidden_parcels", "pct_of_residential", "pct_of_non_sfha",
              "hidden_per_sfha_parcel", "pct_change_vs_baseline", "claims_threshold", "tracts_claims_trigger",
              "tracts_nri_trigger", "sfha_parcels", "pct_claims_in_non_sfha_dominated_tracts"]]
    lo, hi = t.hidden_parcels.min(), t.hidden_parcels.max()
    L = ["# Phase 6 - sensitivity analysis", ""]
    if not src["official"]:
        L += ["> **PROVISIONAL.** FEMA zones come from the development fallback NFHL.", ""]
    L += [f"Baseline: `{BASE.describe()}` -> **{base_hidden:,}** hidden-risk parcels "
          f"({100 * base_hidden / n:.1f}% of {n:,} residential parcels).", "",
          f"Across all {len(t)} variants the count ranges from **{lo:,}** to **{hi:,}** parcels "
          f"({100 * lo / n:.1f}%-{100 * hi / n:.1f}% of residential parcels). Each non-candidate variant changes "
          "one parameter of the baseline; 'candidate' rows are combined definitions for the paper.", "",
          "Columns: pct_* in %, claims_threshold in claims per 1,000 residential parcels (or accounts for option C), "
          "last column = share of all Harris NFIP claims in tracts where > 50% of residential parcels are outside "
          "the variant's SFHA.", ""] + md_table(show)
    L += ["## Exact rules", ""] + [f"- **{r.variant}**: `{r.rule}`" for r in t.itertuples()] + [""]
    (NOTES / "phase6_sensitivity.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("wrote outputs/notes/phase6_sensitivity.md")


if __name__ == "__main__":
    main()
