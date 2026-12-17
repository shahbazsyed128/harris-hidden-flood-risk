"""Renter exposure - who lives in hidden-risk tracts: renter vs owner households (ACS B25003).

Tract-level (ecological) analysis. It does not change the hidden-risk rule (src/common.py) or any earlier output.

Hidden-risk tract (per definition variant):
  primary  : a 2020 tract containing at least one hidden-risk residential parcel
  majority : a tract in which >= 50% of residential parcels are hidden risk (stricter, reported alongside)
Households in a hidden-risk tract are counted as a whole: the ACS gives tenure only for the tract, not by
parcel, so the result describes where renter and owner households live, not the risk of any one household.

Per tract (ACS 5-year B25003): renter_share = renter / occupied, with its margin of error (MOE, 90%) from the
Census Bureau proportion formula, and its coefficient of variation CV = (MOE / 1.645) / share. Tracts with
CV > 30% (or a zero share, whose CV is undefined) are flagged "low reliability".

Per definition variant (all variants of src/06_sensitivity.py): renter and owner households in hidden-risk
tracts and in all other tracts, % of all county renter households and % of all county owner households living in
hidden-risk tracts, and their ratio (renter over-representation; > 1 means renters are over-represented).
MOEs of sums use the root-sum-of-squares approximation, of shares the proportion formula and of the ratio the
ratio formula (ACS General Handbook, ch. 8).

Inputs   data/raw/acs_b25003.csv (+ .json), data/processed/parcels_risk.parquet, tracts_risk.parquet
Outputs  data/derived/renter_exposure.json            results + ACS metadata + join/reliability log
         data/derived/renter_tracts.csv               per-tract renter metrics (used by the web export)
         outputs/tables/table4_renter_exposure.{csv,md}  renter table, all definitions (supplementary Table S5)
         outputs/tables/table4_renter_exposure_main.md   main definition and selected variants (main text)
         outputs/notes/renter_exposure.md
"""
from __future__ import annotations

import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from common import INTERIM, NOTES, PROCESSED, ROOT, TABLES, apply_rule, git_commit, md_table

RAW_ACS = ROOT / "data" / "raw" / "acs_b25003.csv"
DERIVED = ROOT / "data" / "derived"
Z90 = 1.645
CV_MAX = 30.0
MAJORITY = 0.5
COUNTY = "48201"

_spec = importlib.util.spec_from_file_location("sens", Path(__file__).with_name("06_sensitivity.py"))
sens = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sens)
VARIANTS = sens.VARIANTS
MAIN_TABLE_VARIANTS = ["main definition", "claims: top tercile (P66.7)", "claims: top decile (P90)",
                       "claims: since 2000 only", "min. parcels: none (option B)",
                       "claims OR NRI Very High (alternative definition)", "NRI Very High only (no claims trigger)"]


# ---------------------------------------------------------------------------- ACS MOE helpers
def moe_sum(m: pd.Series) -> float:
    return float(np.sqrt((m.astype(float) ** 2).sum()))


def moe_prop(x, mx, y, my):
    """MOE of p = x / y when x is a subset of y; falls back to the ratio formula if the radicand is negative."""
    x, mx, y, my = (np.asarray(v, dtype=float) for v in (x, mx, y, my))
    with np.errstate(divide="ignore", invalid="ignore"):
        p = x / y
        rad = mx ** 2 - p ** 2 * my ** 2
        rad = np.where(rad < 0, mx ** 2 + p ** 2 * my ** 2, rad)
        return np.sqrt(rad) / y


def moe_ratio(a, ma, b, mb):
    a, ma, b, mb = (np.asarray(v, dtype=float) for v in (a, ma, b, mb))
    with np.errstate(divide="ignore", invalid="ignore"):
        r = a / b
        return np.sqrt(ma ** 2 + r ** 2 * mb ** 2) / b


def clean_moe(s: pd.Series) -> pd.Series:
    """ACS annotation codes: -555555555 = controlled estimate (no sampling error, MOE 0); other negatives = n/a."""
    s = pd.to_numeric(s, errors="coerce")
    return s.mask(s == -555555555, 0).mask(s < 0)


def load_acs() -> tuple[pd.DataFrame, pd.Series, dict]:
    raw = pd.read_csv(RAW_ACS, dtype={"GEOID": str})
    meta = json.loads(RAW_ACS.with_suffix(".json").read_text(encoding="utf-8"))
    a = pd.DataFrame({"GEOID": raw.GEOID})
    for name, i in (("occupied", 1), ("owner", 2), ("renter", 3)):
        e = pd.to_numeric(raw[f"B25003_{i:03d}E"], errors="coerce")
        a[name] = e.mask(e < 0)
        a[f"{name}_moe"] = clean_moe(raw[f"B25003_{i:03d}M"])
    county = a[a.GEOID == COUNTY].iloc[0] if (a.GEOID == COUNTY).any() else None
    return a[a.GEOID.str.len() == 11].reset_index(drop=True), county, meta


def tract_metrics(acs: pd.DataFrame) -> pd.DataFrame:
    t = acs.copy()
    with np.errstate(divide="ignore", invalid="ignore"):
        t["renter_share"] = np.where(t.occupied > 0, t.renter / t.occupied, np.nan)
    t["renter_share_moe"] = np.where(t.occupied > 0, moe_prop(t.renter, t.renter_moe, t.occupied, t.occupied_moe),
                                     np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        t["renter_share_cv"] = np.where(t.renter_share > 0, 100 * (t.renter_share_moe / Z90) / t.renter_share, np.nan)
        t["renter_cv"] = np.where(t.renter > 0, 100 * (t.renter_moe / Z90) / t.renter, np.nan)
    t["no_households"] = ~(t.occupied > 0)
    # zero share -> CV undefined -> treated as low reliability; tracts without households are not rated
    t["low_reliability"] = ~t.no_households & ~(t.renter_share_cv <= CV_MAX)
    return t


def exposure(t: pd.DataFrame, hidden: pd.Series, tot: dict) -> dict:
    """Renter/owner households in tracts where hidden is True vs the rest, as shares of the county totals."""
    h, o = t[hidden.values], t[~hidden.values]
    out = {"tracts": int(hidden.sum())}
    for k in ("renter", "owner"):
        x, mx = float(h[k].sum()), moe_sum(h[f"{k}_moe"])
        out[f"{k}s_hidden"], out[f"{k}s_hidden_moe"] = x, mx
        out[f"{k}s_other"], out[f"{k}s_other_moe"] = float(o[k].sum()), moe_sum(o[f"{k}_moe"])
        out[f"pct_{k}s_in_hidden"] = 100 * x / tot[k]
        out[f"pct_{k}s_in_hidden_moe"] = 100 * float(moe_prop(x, mx, tot[k], tot[f"{k}_moe"]))
    out["renter_share_hidden"] = 100 * out["renters_hidden"] / (out["renters_hidden"] + out["owners_hidden"])
    out["renter_share_other"] = 100 * out["renters_other"] / (out["renters_other"] + out["owners_other"])
    out["ratio"] = out["pct_renters_in_hidden"] / out["pct_owners_in_hidden"]
    out["ratio_moe"] = float(moe_ratio(out["pct_renters_in_hidden"], out["pct_renters_in_hidden_moe"],
                                       out["pct_owners_in_hidden"], out["pct_owners_in_hidden_moe"]))
    return out


def main() -> None:
    DERIVED.mkdir(parents=True, exist_ok=True)
    acs, county, acs_meta = load_acs()
    parcels = pd.read_parquet(PROCESSED / "parcels_risk.parquet")
    tracts = pd.read_parquet(PROCESSED / "tracts_risk.parquet").drop(columns="geometry")
    # option C variant of src/06_sensitivity.py (same derivation)
    tracts["claims_all_per1k_acct"] = np.where(tracts.res_accounts > 0,
                                               1000 * tracts.claims_all / tracts.res_accounts, np.nan)
    src =json.loads((INTERIM / "nfhl_source.json").read_text(encoding="utf-8"))

    # ---- join ACS (2020 tract GEOIDs) to the TIGER 2020 tract layer; log failures both ways
    tiger, acs_ids = set(tracts.GEOID), set(acs.GEOID)
    acs_only, tiger_only = sorted(acs_ids - tiger), sorted(tiger - acs_ids)
    for g in acs_only:
        print(f"[join] ACS tract {g} has no TIGER 2020 tract")
    for g in tiger_only:
        print(f"[join] TIGER 2020 tract {g} has no ACS B25003 row")
    t = tracts[["GEOID", "res_parcels"]].merge(tract_metrics(acs), on="GEOID", how="left", validate="1:1")
    t[["occupied", "owner", "renter"]] = t[["occupied", "owner", "renter"]].fillna(0)
    for c in ("occupied_moe", "owner_moe", "renter_moe"):
        t[c] = t[c].fillna(0)
    t["no_households"] = t.no_households.fillna(True).astype(bool)
    t["low_reliability"] = t.low_reliability.fillna(False).astype(bool)

    # county totals: the published county row (its MOE is the Census Bureau's own; the tract sum is a check)
    tot = {k: float(t[k].sum()) for k in ("renter", "owner", "occupied")}
    tot.update({f"{k}_moe": moe_sum(t[f"{k}_moe"]) for k in ("renter", "owner", "occupied")})
    county_check = None
    if county is not None:
        county_check = {k: {"county_row": float(county[k]), "tract_sum": tot[k]} for k in ("renter", "owner", "occupied")}
        if all(abs(v["county_row"] - v["tract_sum"]) < 0.5 for v in county_check.values()):
            tot.update({f"{k}_moe": float(county[f"{k}_moe"]) for k in ("renter", "owner", "occupied")})
            tot_source = "published county row (tract estimates sum to it exactly)"
        else:
            tot_source = "sum of tract estimates (differs from the published county row; see county_check)"
    else:
        tot_source = "sum of tract estimates"

    # ---- every definition variant
    rows, main_hidden = [], None
    for group, rule in VARIANTS:
        p = apply_rule(parcels, tracts, rule)
        share_hidden = p.groupby("GEOID").hidden_risk.mean()
        h_any = t.GEOID.map(share_hidden.gt(0)).fillna(False).astype(bool)
        h_maj = t.GEOID.map(share_hidden.ge(MAJORITY)).fillna(False).astype(bool)
        e, m = exposure(t, h_any, tot), exposure(t, h_maj, tot)
        if main_hidden is None:
            main_hidden = h_any
            t["hidden_parcels"] = t.GEOID.map(p.groupby("GEOID").hidden_risk.sum()).fillna(0).astype(int)
            t["hidden_share"] = t.GEOID.map(share_hidden)
        rows.append({"group": group, "variant": rule.name, "rule": rule.describe(),
                     **e, **{f"majority_{k}": m[k] for k in ("tracts", "pct_renters_in_hidden",
                                                             "pct_owners_in_hidden", "ratio", "ratio_moe")}})
        print(f"{rule.name:55s} tracts={e['tracts']:4d}  renters {e['pct_renters_in_hidden']:5.1f}%  "
              f"owners {e['pct_owners_in_hidden']:5.1f}%  ratio {e['ratio']:.2f}", flush=True)
    res = pd.DataFrame(rows)
    main = res.iloc[0]
    t["hidden_tract"] = main_hidden.values

    # ---- per-tract file for the web export and the figure
    cols = ["GEOID", "occupied", "occupied_moe", "owner", "owner_moe", "renter", "renter_moe", "renter_share",
            "renter_share_moe", "renter_share_cv", "renter_cv", "low_reliability", "no_households", "res_parcels",
            "hidden_parcels", "hidden_share", "hidden_tract"]
    t[cols].to_csv(DERIVED / "renter_tracts.csv", index=False, float_format="%.4f")

    # ---- Table 4
    tab = res[["group", "variant", "tracts", "renters_hidden", "renters_hidden_moe", "owners_hidden",
               "owners_hidden_moe", "pct_renters_in_hidden", "pct_renters_in_hidden_moe", "pct_owners_in_hidden",
               "pct_owners_in_hidden_moe", "ratio", "ratio_moe", "renter_share_hidden", "renter_share_other",
               "majority_tracts", "majority_pct_renters_in_hidden", "majority_pct_owners_in_hidden",
               "majority_ratio"]].copy()
    for c in ("renters_hidden", "renters_hidden_moe", "owners_hidden", "owners_hidden_moe"):
        tab[c] = tab[c].round().astype(int)
    tab.to_csv(TABLES / "table4_renter_exposure.csv", index=False, float_format="%.3f")
    show = pd.DataFrame({
        "Definition variant": tab.variant.str.replace(r" \(option [BC]\)", "", regex=True),
        "Hidden-risk tracts": tab.tracts,
        "Renter households": [f"{a:,} (±{b:,})" for a, b in zip(tab.renters_hidden, tab.renters_hidden_moe)],
        "Owner households": [f"{a:,} (±{b:,})" for a, b in zip(tab.owners_hidden, tab.owners_hidden_moe)],
        "% of county renters": [f"{a:.1f} (±{b:.1f})" for a, b in zip(tab.pct_renters_in_hidden, tab.pct_renters_in_hidden_moe)],
        "% of county owners": [f"{a:.1f} (±{b:.1f})" for a, b in zip(tab.pct_owners_in_hidden, tab.pct_owners_in_hidden_moe)],
        "Ratio": [f"{a:.2f} (±{b:.2f})" for a, b in zip(tab.ratio, tab.ratio_moe)],
        "Majority tracts: ratio": [f"{a:.2f} ({n} tracts)" for a, n in zip(tab.majority_ratio, tab.majority_tracts)],
    })
    md = ["# Table 4. Renter and owner households in hidden-risk census tracts, Harris County, Texas", "",
          f"{acs_meta['dataset']}, table B25003. Hidden-risk tract: a 2020 tract containing at least one "
          "hidden-risk residential parcel under the given definition. % of county renters (owners) = renter (owner) "
          "households in hidden-risk tracts / all renter (owner) households in the county. Ratio = % of renters / "
          "% of owners (> 1: renters over-represented). ± = 90% margin of error (ACS approximation formulas). "
          f"Last column: the same ratio for tracts where >= {MAJORITY:.0%} of residential parcels are hidden risk.",
          ""] + md_table(show)
    (TABLES / "table4_renter_exposure.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    # shorter version for the main text: the main definition and the variants the text discusses (the full table
    # with every definition goes to the supplement)
    keep = tab.variant.isin(MAIN_TABLE_VARIANTS).to_numpy()
    assert keep.sum() == len(MAIN_TABLE_VARIANTS), "renter main table: variant label not found"
    md_main = [md[0], "", md[2] + f" Main definition and selected variants; all {len(tab)} definitions: "
               "Supplementary Table S5.", ""] + md_table(show[keep])
    (TABLES / "table4_renter_exposure_main.md").write_text("\n".join(md_main) + "\n", encoding="utf-8")

    # ---- reliability and join log
    hid_t = t[t.hidden_tract]
    rel = {
        "cv_threshold_pct": CV_MAX,
        "low_reliability_tracts": int(t.low_reliability.sum()),
        "low_reliability_hidden_tracts": int(hid_t.low_reliability.sum()),
        "hidden_tracts": int(len(hid_t)),
        "zero_renter_tracts": int(((t.renter == 0) & ~t.no_households).sum()),
        "no_household_tracts": sorted(t.loc[t.no_households, "GEOID"].tolist()),
        "renters_in_low_reliability_hidden_tracts": int(hid_t.loc[hid_t.low_reliability, "renter"].sum()),
        "median_renter_share_cv": round(float(t.renter_share_cv.median()), 1),
    }
    pr, po = main.pct_renters_in_hidden, main.pct_owners_in_hidden
    headline = (f"{pr:.1f}% of Harris County renter households live in hidden-risk tracts, "
                f"vs {po:.1f}% of owner households")
    out = {
        "version": (ROOT / "VERSION").read_text(encoding="utf-8").strip(), "commit": git_commit(),
        "built_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "nfhl_source": src["source"], "nfhl_official": bool(src["official"]),
        "acs": {**{k: acs_meta[k] for k in ("dataset", "vintage", "table", "table_title", "geography", "method",
                                              "url", "retrieved_utc")},
                "fields": acs_meta["variables"]},
        "hidden_tract_definition": ("A 2020 census tract containing at least one hidden-risk residential parcel "
                                    "(main hidden-risk definition). All households in the tract are counted."),
        "headline": headline,
        "finding": {
            "id": "renters_in_hidden_tracts", "label": "Renter households living in hidden-risk tracts",
            "value": round(pr, 1), "unit": "%", "moe": round(main.pct_renters_in_hidden_moe, 1),
            "compare_value": round(po, 1), "compare_moe": round(main.pct_owners_in_hidden_moe, 1),
            "compare_label": "of owner households", "ratio": round(main.ratio, 2),
            "how": (f"ACS {acs_meta['dataset']} table B25003 (tenure). Renter households in the {int(main.tracts):,} "
                    f"tracts containing hidden-risk parcels ({main.renters_hidden:,.0f}) divided by all "
                    f"{tot['renter']:,.0f} renter households in Harris County; owners likewise "
                    f"({main.owners_hidden:,.0f} of {tot['owner']:,.0f}). Tract-level: it describes where households "
                    "live, not the flood risk of any individual home or household. ± = 90% margin of error."),
        },
        "county_totals": {**tot, "source": tot_source, "check": county_check},
        "main": {k: (float(v) if isinstance(v, (int, float, np.floating, np.integer)) else v)
                 for k, v in main.items()},
        "variants": json.loads(res.to_json(orient="records")),
        "join": {"acs_tracts": len(acs_ids), "tiger_tracts": len(tiger), "joined": len(acs_ids & tiger),
                 "acs_without_tiger": acs_only, "tiger_without_acs": tiger_only},
        "reliability": rel,
    }
    (DERIVED / "renter_exposure.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n",
                                                  encoding="utf-8")

    # ---- note
    L = ["# Renter exposure in hidden-risk tracts", "",
         f"ACS: {acs_meta['dataset']}, table B25003 (tenure), {acs_meta['geography']}; retrieved "
         f"{acs_meta['retrieved_utc']} via {acs_meta['method']} ({acs_meta['url']}).", "",
         f"**Headline (main definition):** {headline} "
         f"({pr:.1f}% ±{main.pct_renters_in_hidden_moe:.1f} vs {po:.1f}% ±{main.pct_owners_in_hidden_moe:.1f}; "
         f"ratio {main.ratio:.2f} ±{main.ratio_moe:.2f}).", "",
         f"- Hidden-risk tracts: {int(main.tracts):,} of {len(t):,}; renter households there: "
         f"{main.renters_hidden:,.0f} (±{main.renters_hidden_moe:,.0f}), owner households: "
         f"{main.owners_hidden:,.0f} (±{main.owners_hidden_moe:,.0f}).",
         f"- Renter share of households: {main.renter_share_hidden:.1f}% in hidden-risk tracts, "
         f"{main.renter_share_other:.1f}% in all other tracts.",
         f"- County totals: {tot['renter']:,.0f} renter and {tot['owner']:,.0f} owner households ({tot_source}).",
         f"- Ratio range across all {len(res)} definition variants: {res.ratio.min():.2f} to {res.ratio.max():.2f}.",
         "", "## Join", "",
         f"{len(acs_ids & tiger):,} of {len(tiger):,} TIGER 2020 tracts joined to an ACS row "
         f"(ACS rows: {len(acs_ids):,}). ACS tracts without a TIGER tract: {acs_only or 'none'}. "
         f"TIGER tracts without ACS data: {tiger_only or 'none'}.", "",
         "## Reliability", "",
         f"- renter_share MOE: Census proportion formula; CV = (MOE / 1.645) / share. Low reliability: CV > {CV_MAX:.0f}% "
         "or a zero renter share (CV undefined).",
         f"- Low-reliability tracts: {rel['low_reliability_tracts']} of {len(t)} "
         f"({rel['low_reliability_hidden_tracts']} of the {rel['hidden_tracts']} hidden-risk tracts, holding "
         f"{rel['renters_in_low_reliability_hidden_tracts']:,} renter households). Tracts with no occupied "
         f"housing units (not rated): {rel['no_household_tracts'] or 'none'}. Median CV of renter_share: "
         f"{rel['median_renter_share_cv']}%.",
         "- County-level shares sum many tracts, so their MOEs are small even when single tracts are unreliable.",
         "", "## Interpretation", "",
         "Tract-level (ecological) result: it says where renter and owner households live relative to hidden-risk "
         "tracts. It does not say that any individual renter or renter-occupied home is at risk. ACS tenure is not "
         "available by parcel, and all households of a hidden-risk tract are counted, including any inside the SFHA.",
         "", "## Table 4", ""] + md[2:]
    (NOTES / "renter_exposure.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(headline)
    print(json.dumps({"join": out["join"], "reliability": rel}, indent=1))


if __name__ == "__main__":
    main()
