"""Sensitivity grid (Task 7): every combination of three choices in the hidden-risk rule.

  a) claims threshold   top tercile (P66.7) | top quarter (P75, main) | top decile (P90)
                        of claims per 1,000 residential parcels, among tracts with >= 50 residential parcels
  b) NRI trigger        none: claims trigger only (main) | claims OR NRI 'Very High' (definition before December 2026)
  c) SFHA assignment    interior point (main; a point guaranteed to lie inside the parcel, used instead of the
                        geometric centroid, which can fall outside irregular parcels) | >= 50% of parcel area in SFHA

3 x 2 x 2 = 12 runs of the same rule (src/common.py apply_rule); everything else is held at the main definition.
src/06_sensitivity.py (Phase 6) varies one parameter at a time; this grid crosses the three asked-for choices.
The metrics use the same formulas as Phase 6, and the rows that change at most one parameter are checked against
outputs/tables/phase6_sensitivity.csv (the script stops if they differ).

For each run: SFHA parcels, hidden-risk parcels and % of residential / of non-SFHA parcels, change vs the main
definition, tracts meeting each trigger, share of all Harris NFIP claims in tracts where > 50% of residential
parcels are outside the run's SFHA, and agreement with the main definition (Jaccard index of the two sets of
hidden-risk parcels: parcels flagged by both / parcels flagged by either).

Outputs
  outputs/tables/sensitivity.csv     one row per run
  outputs/tables/sensitivity.md      table + exact rules + summary
  outputs/sensitivity_summary.json   range and agreement figures for the web map's About dialog
                                     (copied to web/data/ by src/08_export.py)
"""
from __future__ import annotations

import itertools
import json
from dataclasses import replace

import numpy as np
import pandas as pd

from common import INTERIM, NRI_ORDER, PROCESSED, ROOT, TABLES, HiddenRiskRule, apply_rule, git_commit, md_table

BASE = HiddenRiskRule()
DOMINATED_MIN = 0.5  # as in Phases 5 and 6
CLAIMS = [(2 / 3, "top tercile (P66.7)"), (0.75, "top quarter (P75)"), (0.90, "top decile (P90)")]
NRI = [(None, "none (claims only)"), ("Very High", "OR NRI Very High")]
SFHA = [("class_point", "interior point"), ("class_overlap50", ">= 50% area overlap")]


def main() -> None:
    parcels = pd.read_parquet(PROCESSED / "parcels_risk.parquet")
    tracts = pd.read_parquet(PROCESSED / "tracts_risk.parquet").drop(columns="geometry")
    total_claims = len(pd.read_parquet(INTERIM / "nfip_harris.parquet", columns=["id"]))
    tclaims = tracts.set_index("GEOID").claims_all
    n = len(parcels)

    base = apply_rule(parcels, tracts, BASE)
    base_set = base.hidden_risk.to_numpy()
    n_base = int(base_set.sum())

    rows = []
    for (q, qlab), (nri, nlab), (col, slab) in itertools.product(CLAIMS, NRI, SFHA):
        rule = replace(BASE, name=f"claims {qlab}; NRI {nlab}; SFHA {slab}", claims_quantile=q,
                       use_nri=nri is not None, nri_min=nri or BASE.nri_min, class_col=col)
        p = apply_rule(parcels, tracts, rule)
        hid = p.hidden_risk.to_numpy()
        n_sfha, n_hid = int(p.sfha.sum()), int(hid.sum())
        share_non = 1 - p.groupby("GEOID").sfha.mean()
        dom_claims = tclaims[tclaims.index.isin(share_non[share_non > DOMINATED_MIN].index)].sum()
        trig = p.drop_duplicates("GEOID")
        both, either = int((hid & base_set).sum()), int((hid | base_set).sum())
        rows.append({
            "claims_threshold_choice": qlab, "nri_choice": nlab, "sfha_choice": slab,
            "is_main": (q, nri is not None, col) == (BASE.claims_quantile, BASE.use_nri, BASE.class_col),
            "n_changed": int(q != BASE.claims_quantile) + int((nri is not None) != BASE.use_nri)
                         + int(col != BASE.class_col),
            "sfha_parcels": n_sfha, "hidden_parcels": n_hid,
            "pct_of_residential": 100 * n_hid / n, "pct_of_non_sfha": 100 * n_hid / (n - n_sfha),
            "change_vs_main": n_hid - n_base, "pct_change_vs_main": 100 * (n_hid - n_base) / n_base,
            "claims_threshold_per1k": p.attrs["claims_threshold"],
            "tracts_claims_trigger": int(trig.trig_claims.sum()), "tracts_nri_trigger": int(trig.trig_nri.sum()),
            "pct_claims_in_non_sfha_dominated_tracts": 100 * dom_claims / total_claims,
            "hidden_in_both_with_main": both, "jaccard_with_main": both / either if either else np.nan,
            "rule": rule.describe(),
        })
        print(f"{rule.name:80s} hidden={n_hid:>9,}", flush=True)
    t = pd.DataFrame(rows)

    # consistency check against Phase 6 (same rule engine and formulas): main row and single-change rows
    p6 = pd.read_csv(TABLES / "phase6_sensitivity.csv").set_index("rule")
    checked = 0
    for r in t[t.n_changed <= 1].itertuples():
        if r.rule in p6.index:
            ref = p6.loc[r.rule]
            assert int(ref.hidden_parcels) == r.hidden_parcels and int(ref.sfha_parcels) == r.sfha_parcels, r.rule
            assert int(ref.tracts_claims_trigger) == r.tracts_claims_trigger, r.rule
            assert int(ref.tracts_nri_trigger) == r.tracts_nri_trigger, r.rule
            assert abs(ref.pct_claims_in_non_sfha_dominated_tracts - r.pct_claims_in_non_sfha_dominated_tracts) < 1e-3, r.rule
            checked += 1
    print(f"matched Phase 6 on {checked} rows")

    t.to_csv(TABLES / "sensitivity.csv", index=False, float_format="%.3f")

    lo, hi = t.loc[t.hidden_parcels.idxmin()], t.loc[t.hidden_parcels.idxmax()]
    co = t[t.nri_choice == NRI[0][1]]  # NRI at the main setting (claims only)
    vh = t[t.nri_choice == NRI[1][1]]  # claims OR NRI Very High
    sfha_only = t[(t.n_changed == 1) & (t.sfha_choice == SFHA[1][1])].iloc[0]
    summary = {
        "version": (ROOT / "VERSION").read_text(encoding="utf-8").strip(), "commit": git_commit(),
        "runs": len(t), "main_hidden": n_base, "residential": n,
        "min_hidden": int(lo.hidden_parcels), "min_pct": round(float(lo.pct_of_residential), 1), "min_run": lo.rule,
        "max_hidden": int(hi.hidden_parcels), "max_pct": round(float(hi.pct_of_residential), 1), "max_run": hi.rule,
        "claims_only_min_pct": round(float(co.pct_of_residential.min()), 1),
        "claims_only_max_pct": round(float(co.pct_of_residential.max()), 1),
        "with_nri_min_pct": round(float(vh.pct_of_residential.min()), 1),
        "with_nri_max_pct": round(float(vh.pct_of_residential.max()), 1),
        "sfha_overlap_change": int(sfha_only.change_vs_main),
        "sfha_overlap_jaccard": round(float(sfha_only.jaccard_with_main), 3),
        "claims_share_min": round(float(t.pct_claims_in_non_sfha_dominated_tracts.min()), 1),
        "claims_share_max": round(float(t.pct_claims_in_non_sfha_dominated_tracts.max()), 1),
        "table": "outputs/tables/sensitivity.md",
    }
    rank = tracts[BASE.nri_col].map({r: i for i, r in enumerate(NRI_ORDER)})
    has_res = tracts.res_parcels > 0
    pct_tracts_rh = 100 * float((rank[has_res] >= NRI_ORDER.index("Relatively High")).mean())
    rh = has_res & (rank >= NRI_ORDER.index("Relatively High"))
    pct_parcels_rh = 100 * float(tracts.loc[rh, "res_parcels"].sum() / tracts.res_parcels.sum())
    summary["pct_tracts_nri_relatively_high_or_above"] = round(pct_tracts_rh, 1)
    summary["pct_res_parcels_in_those_tracts"] = round(pct_parcels_rh, 1)
    cs = (f"is {summary['claims_share_min']}% in every run" if summary["claims_share_min"] == summary["claims_share_max"]
          else f"stays between {summary['claims_share_min']}% and {summary['claims_share_max']}%")
    (ROOT / "outputs" / "sensitivity_summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")

    show = t[["claims_threshold_choice", "nri_choice", "sfha_choice", "hidden_parcels", "pct_of_residential",
              "pct_of_non_sfha", "pct_change_vs_main", "jaccard_with_main", "claims_threshold_per1k",
              "tracts_claims_trigger", "tracts_nri_trigger", "sfha_parcels", "pct_claims_in_non_sfha_dominated_tracts"]]
    show = show.assign(claims_threshold_choice=np.where(t.is_main, "**" + t.claims_threshold_choice + " (main)**",
                                                        t.claims_threshold_choice))
    L = ["# Sensitivity grid: claims threshold x NRI trigger x SFHA assignment", "",
         f"Generated by `src/06_sensitivity_grid.py` (build {summary['commit']}). All runs use the rule in "
         "`src/common.py`; only the three choices below change.", "",
         "- **Claims threshold:** quantile of claims per 1,000 residential parcels among tracts with at least "
         f"{BASE.min_parcels} residential parcels: P66.7 (top tercile), P75 (top quarter, main), P90 (top decile).",
         "- **NRI trigger:** none, i.e. the claims trigger alone (main), or claims OR tract NRI flood rating (higher "
         "of Inland and Coastal) 'Very High' (the definition used before December 2026).",
         "- **SFHA assignment:** the parcel's interior point is in the SFHA (main; a point guaranteed to lie inside "
         "the parcel, used instead of the geometric centroid), or at least 50% of the parcel's area is in the SFHA.",
         "",
         f"Main definition: **{n_base:,}** hidden-risk parcels ({100 * n_base / n:.1f}% of {n:,} residential parcels). "
         f"Across the {len(t)} runs: **{summary['min_hidden']:,}** ({summary['min_pct']}%) to "
         f"**{summary['max_hidden']:,}** ({summary['max_pct']}%). With the claims trigger alone the range is "
         f"{summary['claims_only_min_pct']}%-{summary['claims_only_max_pct']}%; adding the NRI 'Very High' trigger "
         f"gives {summary['with_nri_min_pct']}%-{summary['with_nri_max_pct']}%. (A 'Relatively High' NRI threshold, in "
         f"Table S1, would flag far more: {pct_tracts_rh:.1f}% of Harris County tracts with residential parcels, "
         f"holding {pct_parcels_rh:.1f}% of residential parcels, rate 'Relatively High' or above on the national scale.)",
         f"Switching the SFHA test from interior point to >= 50% area overlap changes the count by "
         f"{summary['sfha_overlap_change']:+,} parcels (Jaccard agreement {summary['sfha_overlap_jaccard']:.3f}).",
         f"The share of all Harris NFIP claims in tracts where most homes are outside the SFHA {cs} "
         "(it depends only on the SFHA test).", "",
         "Columns: pct_* in %; jaccard_with_main = parcels flagged by both this run and the main definition / "
         "parcels flagged by either; claims_threshold_per1k = claims per 1,000 residential parcels; last column = "
         "share of all Harris NFIP claims in tracts where > 50% of residential parcels are outside the run's SFHA.",
         f"Rows that change at most one choice were checked against `phase6_sensitivity.csv` ({checked} rows, "
         "identical).", ""] + md_table(show)
    L += ["## Exact rules", ""] + [f"- `{r.rule}`" for r in t.itertuples()] + [""]
    (TABLES / "sensitivity.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
