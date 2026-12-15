"""Phase 5 - core hidden-risk analysis (baseline rule in src/common.py).

Outputs
  data/processed/parcels_hidden.parquet         LOWPARCELID, GEOID, class, triggers, hidden_risk
  outputs/tables/phase5_headline.csv            headline numbers (Table 1 source)
  outputs/tables/phase5_hidden_by_trigger.csv   hidden-risk parcels by trigger and FEMA class
  outputs/tables/phase5_claims_by_tract_type.csv  claims in SFHA- vs non-SFHA-dominated tracts
  outputs/tables/phase5_claims_rated_zone.csv   claims by the policy's rated flood zone (claim-level check)
  outputs/notes/phase5_summary.md
  outputs/key_findings.json                     key findings for the web map panel (copied to web/data/ by 08_export)
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from common import INTERIM, NOTES, PROCESSED, ROOT, TABLES, HiddenRiskRule, apply_rule, git_commit, md_table

RULE = HiddenRiskRule()
METHOD_URL = "https://github.com/shahbazsyed128/harris-hidden-flood-risk/blob/main/outputs/notes/phase5_summary.md"
DOMINATED_MIN = 0.5  # tract "dominated by non-SFHA parcels": share of residential parcels outside SFHA > 50%


def rated_zone_group(z: pd.Series) -> pd.Series:
    """Group the claim's rated flood zone (FIRM zone on the policy) into SFHA / non-SFHA / unknown."""
    s = z.fillna("").astype(str).str.strip().str.upper()
    return pd.Series(np.select(
        [s.str.match(r"^(A|V)"), s.str.match(r"^(B|C|X)"), s.str.match(r"^D")],
        ["SFHA (A*, V*)", "outside SFHA (B, C, X)", "undetermined (D)"], "missing/other"), index=z.index)


def main() -> None:
    src = json.loads((INTERIM / "nfhl_source.json").read_text(encoding="utf-8"))
    parcels = pd.read_parquet(PROCESSED / "parcels_risk.parquet")
    tracts = pd.read_parquet(PROCESSED / "tracts_risk.parquet").drop(columns="geometry")
    claims = pd.read_parquet(INTERIM / "nfip_harris.parquet", columns=["yearOfLoss", "ratedFloodZone",
                                                                       "amountPaidOnBuildingClaim"])
    claims["paid"] = pd.to_numeric(claims.amountPaidOnBuildingClaim.astype("object"), errors="coerce").fillna(0.0)

    p = apply_rule(parcels, tracts, RULE)
    thr = p.attrs["claims_threshold"]
    n = len(p)
    n_sfha = int(p.sfha.sum())
    n_out = n - n_sfha
    hid = p[p.hidden_risk]
    n_hid = len(hid)
    units = lambda d: int(d.n_res_accounts.sum())  # noqa: E731

    p[["LOWPARCELID", "GEOID", "class_point", "class_overlap50", "sfha", "trig_claims", "trig_nri",
       "hidden_risk", "trigger"]].to_parquet(PROCESSED / "parcels_hidden.parquet", index=False, compression="zstd")

    # ---- claims by tract type
    tr = tracts.copy()
    tr["dominated_non_sfha"] = tr.share_non_sfha > DOMINATED_MIN
    total_claims = float(pd.read_parquet(INTERIM / "nfip_harris.parquet", columns=["id"]).shape[0])
    assigned = tr.claims_all.sum()
    ct = []
    for label, m in [("non-SFHA-dominated (> 50% of res. parcels outside SFHA)", tr.dominated_non_sfha),
                     ("SFHA-dominated (>= 50% inside SFHA)", ~tr.dominated_non_sfha & tr.res_parcels.gt(0)),
                     ("no residential parcels", tr.res_parcels.eq(0))]:
        ct.append({"tract_type": label, "tracts": int(m.sum()), "res_parcels": int(tr.loc[m, "res_parcels"].sum()),
                   "claims_all": tr.loc[m, "claims_all"].sum(), "claims_2000p": tr.loc[m, "claims_2000p"].sum(),
                   "bldg_paid_total": tr.loc[m, "bldg_paid_total"].sum()})
    ct = pd.DataFrame(ct)
    ct["pct_of_assigned_claims"] = 100 * ct.claims_all / assigned
    ct["pct_of_all_harris_claims"] = 100 * ct.claims_all / total_claims
    ct["pct_of_claims_2000p"] = 100 * ct.claims_2000p / tr.claims_2000p.sum()
    ct.to_csv(TABLES / "phase5_claims_by_tract_type.csv", index=False, float_format="%.2f")
    share_dom = ct.iloc[0].pct_of_all_harris_claims

    # ---- claim-level check: rated flood zone on the policy
    claims["rated_group"] = rated_zone_group(claims.ratedFloodZone)
    rz = claims.groupby("rated_group").agg(claims=("paid", "size"), bldg_paid=("paid", "sum"))
    rz2 = claims[claims.yearOfLoss >= 2000].groupby("rated_group").agg(claims_2000p=("paid", "size"))
    rz = rz.join(rz2).fillna(0)
    rz["pct_claims"] = 100 * rz.claims / rz.claims.sum()
    rz["pct_claims_2000p"] = 100 * rz.claims_2000p / rz.claims_2000p.sum()
    rz["pct_paid"] = 100 * rz.bldg_paid / rz.bldg_paid.sum()
    rz = rz.reset_index()
    rz.to_csv(TABLES / "phase5_claims_rated_zone.csv", index=False, float_format="%.2f")
    out_rated = rz.set_index("rated_group").pct_claims.get("outside SFHA (B, C, X)", np.nan)

    # ---- hidden by trigger x class
    bt = (hid.groupby(["trigger", "class_point"]).agg(parcels=("LOWPARCELID", "size"),
                                                       res_accounts=("n_res_accounts", "sum"))
          .reset_index())
    bt["pct_of_hidden"] = 100 * bt.parcels / n_hid
    bt.to_csv(TABLES / "phase5_hidden_by_trigger.csv", index=False, float_format="%.2f")
    tr_tot = hid.trigger.value_counts()

    # ---- headline
    trig_tr = p.drop_duplicates("GEOID")[["GEOID", "trig_claims", "trig_nri"]]
    head = pd.DataFrame([
        ("Residential parcels (Harris County)", n, ""),
        ("Inside SFHA_100YR (interior point)", n_sfha, f"{100 * n_sfha / n:.2f}% of residential parcels"),
        ("Outside SFHA_100YR", n_out, f"{100 * n_out / n:.2f}%"),
        ("HIDDEN_RISK parcels", n_hid, f"{100 * n_hid / n:.2f}% of all residential; "
                                       f"{100 * n_hid / n_out:.2f}% of parcels outside the SFHA"),
        ("HIDDEN_RISK residential accounts (units)", units(hid), f"of {units(p):,} accounts"),
        ("HIDDEN_RISK parcels per SFHA parcel", round(n_hid / n_sfha, 2), "ratio"),
        ("  of which in ZONE_500YR", int((hid.class_point == "ZONE_500YR").sum()), ""),
        ("  of which MINIMAL", int((hid.class_point == "MINIMAL").sum()), ""),
        ("  triggered by claims only", int(tr_tot.get("claims only", 0)), ""),
        ("  triggered by NRI only", int(tr_tot.get("NRI only", 0)), ""),
        ("  triggered by both", int(tr_tot.get("claims + NRI", 0)), ""),
        ("Claims-density threshold (claims per 1,000 res. parcels, P75)", round(thr, 1),
         f"over tracts with >= {RULE.min_parcels} residential parcels"),
        ("Tracts meeting the claims trigger", int(trig_tr.trig_claims.sum()), ""),
        ("Tracts meeting the NRI trigger", int(trig_tr.trig_nri.sum()), ""),
        ("Share of all Harris NFIP claims in non-SFHA-dominated tracts (%)", round(share_dom, 2),
         f"{int(ct.iloc[0].tracts)} tracts; > {DOMINATED_MIN:.0%} of res. parcels outside SFHA"),
        ("Share of Harris NFIP claims on policies rated outside the SFHA (B/C/X) (%)", round(out_rated, 2),
         "claim-level, independent of tracts"),
    ], columns=["measure", "value", "note"])
    head.to_csv(TABLES / "phase5_headline.csv", index=False)

    # ---- key findings (read by the web map's "Key findings" panel; no numbers are typed into the page)
    n_500 = int((p.class_point == "ZONE_500YR").sum())
    dom = ct.iloc[0]
    kf = {
        "version": (ROOT / "VERSION").read_text(encoding="utf-8").strip(),
        "commit": git_commit(),
        "built_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "nfhl_source": src["source"], "nfhl_official": bool(src["official"]),
        "rule": RULE.describe(),
        "definition": (
            "A residential parcel is counted as hidden risk when its interior point is outside FEMA's 100-year "
            "floodplain (SFHA) and its 2020 census tract either has NFIP claims per 1,000 residential parcels "
            f"at or above the {RULE.claims_quantile:.0%} quantile ({thr:.1f}) among tracts with at least "
            f"{RULE.min_parcels} residential parcels, or a FEMA National Risk Index flood rating of "
            f"'{RULE.nri_min}' (higher of Inland and Coastal Flooding)."),
        "findings": [
            {"id": "residential_parcels", "label": "Residential parcels", "value": n, "unit": "parcels",
             "how": "Count of HCAD residential parcels (data/processed/parcels_risk.parquet)."},
            {"id": "sfha_parcels", "label": "Inside the FEMA 100-year floodplain (SFHA)", "value": n_sfha,
             "unit": "parcels", "pct": round(100 * n_sfha / n, 2), "pct_of": "residential parcels",
             "how": "Parcels whose interior point falls in FLD_ZONE A, AE, AH, AO, AR, A99, V or VE "
                    "(class_point == SFHA_100YR)."},
            {"id": "zone500_parcels", "label": "In the 500-year (0.2% annual chance) zone", "value": n_500,
             "unit": "parcels", "pct": round(100 * n_500 / n, 2), "pct_of": "residential parcels",
             "how": "Parcels with class_point == ZONE_500YR (interior point in a 0.2% annual chance flood area)."},
            {"id": "hidden_risk_parcels", "label": "Hidden-risk parcels", "value": n_hid, "unit": "parcels",
             "pct": round(100 * n_hid / n_out, 2), "pct_of": "residential parcels outside the SFHA",
             "pct_all": round(100 * n_hid / n, 2),
             "how": f"Parcels outside the SFHA meeting the rule above ({n_hid:,} of {n_out:,} outside the SFHA)."},
            {"id": "claims_share_non_sfha_tracts",
             "label": "NFIP claims in tracts where most homes are outside the SFHA",
             "value": round(float(dom.pct_of_all_harris_claims), 2), "unit": "%",
             "pct_of_assigned": round(float(dom.pct_of_assigned_claims), 2),
             "tracts": int(dom.tracts),
             "how": (f"Claims allocated to 2020 tracts in which more than {DOMINATED_MIN:.0%} of residential "
                     f"parcels are outside the SFHA ({dom.claims_all:,.0f} claims in {int(dom.tracts):,} tracts), "
                     f"divided by all {int(total_claims):,} Harris County NFIP claims "
                     f"({dom.pct_of_assigned_claims:.2f}% of the {assigned:,.0f} claims that could be assigned "
                     "to a tract).")},
            {"id": "tracts_claims_trigger", "label": "Tracts meeting the claims threshold",
             "value": int(trig_tr.trig_claims.sum()), "unit": "tracts",
             "how": (f"Tracts with at least {RULE.min_parcels} residential parcels and {thr:.1f} or more NFIP "
                     "claims per 1,000 residential parcels (all years).")},
            {"id": "tracts_nri_trigger", "label": "Tracts meeting the NRI threshold",
             "value": int(trig_tr.trig_nri.sum()), "unit": "tracts",
             "how": f"Tracts whose NRI flood rating (higher of Inland and Coastal) is '{RULE.nri_min}' or above."},
        ],
        "claims_threshold_per1k": round(thr, 1),
        "method_url": METHOD_URL,
    }
    (ROOT / "outputs" / "key_findings.json").write_text(json.dumps(kf, indent=1, ensure_ascii=False) + "\n",
                                                        encoding="utf-8")

    # ---- note
    L = ["# Phase 5 - hidden flood risk outside the floodplain: core results", ""]
    if not src["official"]:
        L += ["> **PROVISIONAL.** FEMA zones come from the development fallback NFHL; re-run Phases 2 "
              "(`--only nfhl`), 3, 4 and 5 with the official FEMA NFHL before publication.", ""]
    L += ["## Definition (as implemented)", "", f"`{RULE.describe()}`", "",
          f"- Claims density: `{RULE.density_col}` = NFIP claims (all years, allocated to 2020 tracts) per 1,000 "
          "residential parcels.",
          f"- Threshold: the {RULE.claims_quantile:.0%} quantile among tracts with at least {RULE.min_parcels} "
          f"residential parcels = **{thr:.1f}**. Tracts with fewer parcels cannot meet the claims trigger "
          "(unstable denominators) but can meet the NRI trigger.",
          f"- NRI: `{RULE.nri_col}` = the higher of the Inland (IFLD_RISKR) and Coastal (CFLD_RISKR) ratings, "
          f"triggered at '{RULE.nri_min}' or 'Very High'.",
          "- SFHA: interior point in FLD_ZONE A, AE, AH, AO, AR, A99, V or VE.", "",
          "## Headline", ""] + md_table(head)
    L += ["## Hidden-risk parcels by trigger and FEMA class", ""] + md_table(bt)
    L += ["## NFIP claims by tract type", "",
          f"Shares use all {int(total_claims):,} Harris County claims (assigned: {assigned:,.0f}).", ""] + md_table(ct)
    L += ["## Claim-level check: rated flood zone of the claimed policy", "",
          "`ratedFloodZone` is the FIRM zone used to rate the policy at the time, so it reflects the flood map "
          "in force then, not today's map.", ""] + md_table(rz)
    L += ["## Reading the results", "",
          f"- {n_hid:,} residential parcels ({100 * n_hid / n_out:.1f}% of those outside the 100-year floodplain) "
          f"sit in tracts with a top-quartile claims history or a high NRI flood rating. That is "
          f"{n_hid / n_sfha:.2f} hidden-risk parcels for every parcel inside the SFHA.",
          f"- {share_dom:.1f}% of all Harris County NFIP claims occurred in tracts where most residential parcels "
          f"are outside the SFHA, and {out_rated:.1f}% of claims were on policies rated outside the SFHA.",
          "- Tract-level measures describe the neighbourhood, not the individual parcel: a hidden-risk flag means "
          "the surrounding tract has a significant flood history or modelled risk, not that the parcel itself "
          "has flooded.", ""]
    (NOTES / "phase5_summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(head.to_string(index=False))


if __name__ == "__main__":
    main()
