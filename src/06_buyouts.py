"""Buyouts (optional): how many of the residential parcels are lots the Harris County Flood Control District
(HCFCD) has bought out, and do the results change without them?

Data: HCFCD right-of-way layer, features with PROGRAM LIKE 'BUYOUT%' (src/01_download.py --only hcfcd_buyouts;
fields OBJECTID, PROGRAM, TAXIDNO, DATE_EXE, ACQUIRED, HISTORICAL and the lot outline only). TAXIDNO is the 13-digit
HCAD account of the lot; DATE_EXE the date the deed was executed.

Steps
  1. Match lots to the 2026 HCAD accounts (real_acct.txt) by TAXIDNO and report their current state_class.
  2. Match lots to the residential parcels of the analysis (data/processed/parcels_hidden.parquet), two ways:
       account  TAXIDNO == LOWPARCELID of a residential parcel
       spatial  the parcel's interior point (data/interim/parcel_points.parquet) lies inside a lot outline
     A parcel matched either way is a "buyout parcel".
  3. Main rule without buyout parcels: drop them, recompute tract claims per 1,000 residential parcels (same
     allocated claims, smaller denominators), the P75 threshold and the triggers (src/common.py apply_rule), and
     compare hidden-risk counts and triggered tracts with the published result.
  4. Harvey validation: lots bought out on or after 2017-08-25 held homes at the time of Harvey but are not in
     today's residential parcels. Each such lot (interior point) is placed in the validation's groups (inside the
     SFHA by today's NFHL, else hidden risk if its 2020 tract meets the pre-2017 claims trigger, else neither) and
     added back to the denominators of the primary Harvey comparison (point estimate).

Only counts are published; the HCFCD layer itself is not redistributed (no licence is stated).

Outputs
  outputs/tables/buyouts.csv        one row per measure
  outputs/notes/buyouts.md          method and results
  outputs/buyouts_summary.json
"""
from __future__ import annotations

import csv
import json
import zipfile

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

from common import INTERIM, NOTES, PROCESSED, ROOT, TABLES, HiddenRiskRule, apply_rule, git_commit, md_table

LOTS = ROOT / "data" / "raw" / "hcfcd_buyouts" / "hcfcd_buyout_lots.geojson"
ACCT_ZIP = ROOT / "data" / "raw" / "hcad" / "Real_acct_owner_2026.zip"
LANDFALL = pd.Timestamp("2017-08-25")
CRS = 3081


def main() -> None:
    lots = gpd.read_file(LOTS).to_crs(CRS)
    lots["acct"] = lots.TAXIDNO.fillna("").astype(str).str.strip()
    lots["date"] = pd.to_datetime(lots.DATE_EXE, unit="ms", errors="coerce")
    lots["post_harvey"] = lots.date >= LANDFALL
    n_lots = len(lots)
    has_acct = lots.acct.str.fullmatch(r"\d{13}")
    rows = [("lots", "buyout lots (PROGRAM LIKE 'BUYOUT%')", n_lots),
            ("lots", "with a 13-digit TAXIDNO", int(has_acct.sum())),
            ("lots", "distinct TAXIDNO", int(lots.acct[has_acct].nunique())),
            ("lots", "deed executed before 2017-08-25", int((lots.date < LANDFALL).sum())),
            ("lots", "deed executed on or after 2017-08-25", int(lots.post_harvey.sum())),
            ("lots", "no DATE_EXE", int(lots.date.isna().sum()))]
    for k, v in lots.PROGRAM.str.replace(r"\s+", " ", regex=True).value_counts().items():
        rows.append(("program", k, int(v)))

    # 1. current HCAD account of each lot
    with zipfile.ZipFile(ACCT_ZIP) as zf, zf.open("real_acct.txt") as f:
        acct = pd.read_csv(f, sep="\t", dtype=str, encoding="latin-1", quoting=csv.QUOTE_NONE,
                           usecols=["acct", "state_class"])
    acct["acct"] = acct.acct.str.strip()
    sc = lots.acct.map(acct.drop_duplicates("acct").set_index("acct").state_class.str.strip())
    rows.append(("hcad 2026", "TAXIDNO found in 2026 accounts", int(sc.notna().sum())))
    for k, v in sc.fillna("(not found)").value_counts().head(8).items():
        rows.append(("hcad 2026 state_class", k, int(v)))

    # 2. match to the residential parcels
    ph = pd.read_parquet(PROCESSED / "parcels_hidden.parquet")
    pts = gpd.read_parquet(INTERIM / "parcel_points.parquet", columns=["LOWPARCELID", "geometry"]).to_crs(CRS)
    assert (ph.LOWPARCELID.values == pts.LOWPARCELID.values).all(), "parcel order mismatch"
    by_acct = ph.LOWPARCELID.isin(set(lots.acct[has_acct])).to_numpy()
    lot_union = lots.geometry.make_valid().union_all()
    by_space = shapely.contains_xy(lot_union, pts.geometry.x.to_numpy(), pts.geometry.y.to_numpy())
    bo = by_acct | by_space
    group = np.where(ph.sfha, "SFHA", np.where(ph.hidden_risk, "hidden risk", "other outside SFHA"))
    rows += [("residential parcels", "matched by account", int(by_acct.sum())),
             ("residential parcels", "matched by interior point in a lot", int(by_space.sum())),
             ("residential parcels", "matched either way (buyout parcels)", int(bo.sum()))]
    for g in ["SFHA", "hidden risk", "other outside SFHA"]:
        rows.append(("buyout parcels by group", g, int((bo & (group == g)).sum())))
    st = pd.read_parquet(PROCESSED / "parcels_risk.parquet", columns=["state_class"]).state_class
    for k, v in st[bo].value_counts().head(6).items():
        rows.append(("buyout parcels by state_class", str(k), int(v)))

    # 3. main rule without buyout parcels
    tr = pd.read_parquet(PROCESSED / "tracts_risk.parquet").drop(columns="geometry")
    pr = pd.read_parquet(PROCESSED / "parcels_risk.parquet")
    rule = HiddenRiskRule()
    base = apply_rule(pr, tr, rule)
    assert (base.hidden_risk.values == ph.hidden_risk.values).all(), "published classification not reproduced"
    drop = pd.Series(bo).groupby(pr.GEOID.values).sum()
    tr2 = tr.copy()
    tr2["res_parcels"] = tr2.res_parcels - tr2.GEOID.map(drop).fillna(0).astype(int)
    tr2["claims_all_per1k"] = np.where(tr2.res_parcels > 0, 1000 * tr2.claims_all / tr2.res_parcels.replace(0, np.nan),
                                       np.nan)
    alt = apply_rule(pr[~bo].reset_index(drop=True), tr2, rule)
    t_base = set(tr.GEOID[tr.GEOID.isin(base.GEOID[base.trig_claims])])
    t_alt = set(alt.GEOID[alt.trig_claims])
    n_res2 = int((~bo).sum())
    cmp = {"residential_parcels": [len(pr), n_res2],
           "hidden_risk_parcels": [int(base.hidden_risk.sum()), int(alt.hidden_risk.sum())],
           "pct_hidden": [100 * base.hidden_risk.mean(), 100 * alt.hidden_risk.mean()],
           "claims_threshold_per1k": [base.attrs["claims_threshold"], alt.attrs["claims_threshold"]],
           "tracts_claims_trigger": [len(t_base), len(t_alt)]}
    jac = len(t_base & t_alt) / len(t_base | t_alt)
    for k, (a, b) in cmp.items():
        rows.append(("main rule", f"{k}: published", a))
        rows.append(("main rule", f"{k}: without buyout parcels", b))
    rows.append(("main rule", "claims-trigger tracts, Jaccard published vs without", jac))

    # 4. Harvey validation with post-Harvey buyout lots added back to the denominators
    vs = json.loads((ROOT / "outputs" / "validation_summary.json").read_text(encoding="utf-8"))
    trig_pre = set(vs["tracts_triggered_pre2017_geoids"])
    v = pd.read_csv(TABLES / "validation.csv")
    prim = v[v.variant == "A: pre-2017 claims trigger (primary)"].set_index("group")
    post = lots[lots.post_harvey].copy()
    post["geometry"] = post.geometry.make_valid().representative_point()
    t20 = gpd.read_parquet(INTERIM / "tracts2020.parquet")[["GEOID", "geometry"]].to_crs(CRS)
    post = gpd.sjoin(post, t20, how="left", predicate="within").drop(columns="index_right")
    post = post[~post.index.duplicated()]
    fz = gpd.read_parquet(INTERIM / "nfhl_fld_haz_ar.parquet", columns=["SFHA_TF", "geometry"]).to_crs(CRS)
    sf = fz[fz.SFHA_TF == "T"].geometry.make_valid().union_all()
    post["sfha"] = shapely.contains_xy(sf, post.geometry.x.to_numpy(), post.geometry.y.to_numpy())
    post["group"] = np.where(post.sfha, "SFHA", np.where(post.GEOID.isin(trig_pre), "hidden risk", "neither"))
    # lots that are still residential parcels are already in the denominators: add back only the others
    in_res = post.acct.isin(set(pr.LOWPARCELID[bo]))
    add = post[~in_res].group.value_counts()
    hv = {}
    for g in ["SFHA", "hidden risk", "neither"]:
        c, d = prim.loc[g, "harvey_claims"], prim.loc[g, "residential_parcels"]
        hv[g] = {"harvey_claims": float(c), "parcels": float(d), "added_lots": int(add.get(g, 0)),
                 "rate_published": 1000 * c / d, "rate_with_lots": 1000 * c / (d + add.get(g, 0))}
        rows.append(("Harvey, post-Harvey buyout lots added", f"{g}: lots added", int(add.get(g, 0))))
        rows.append(("Harvey, post-Harvey buyout lots added", f"{g}: claims per 1,000, published", hv[g]["rate_published"]))
        rows.append(("Harvey, post-Harvey buyout lots added", f"{g}: claims per 1,000, with lots", hv[g]["rate_with_lots"]))
    r_pub = hv["hidden risk"]["rate_published"] / hv["neither"]["rate_published"]
    r_new = hv["hidden risk"]["rate_with_lots"] / hv["neither"]["rate_with_lots"]
    rows += [("Harvey, post-Harvey buyout lots added", "post-Harvey lots without a 2020 tract",
              int(post.GEOID.isna().sum())),
             ("Harvey, post-Harvey buyout lots added", "post-Harvey lots still residential parcels (not added)",
              int(in_res.sum())),
             ("Harvey, post-Harvey buyout lots added", "ratio hidden / neither, published", r_pub),
             ("Harvey, post-Harvey buyout lots added", "ratio hidden / neither, with lots", r_new)]

    out = pd.DataFrame(rows, columns=["section", "measure", "value"])
    out.to_csv(TABLES / "buyouts.csv", index=False, float_format="%.4f")
    summary = {"version": (ROOT / "VERSION").read_text(encoding="utf-8").strip(), "commit": git_commit(),
               "lots": n_lots, "lots_post_harvey": int(lots.post_harvey.sum()),
               "buyout_parcels": int(bo.sum()), "buyout_parcels_by_account": int(by_acct.sum()),
               "buyout_parcels_by_point": int(by_space.sum()),
               "buyout_parcels_by_group": {g: int((bo & (group == g)).sum()) for g in
                                           ["SFHA", "hidden risk", "other outside SFHA"]},
               "main_rule": {k: [float(a), float(b)] for k, (a, b) in cmp.items()}, "trigger_jaccard": jac,
               "harvey": hv, "harvey_ratio_published": r_pub, "harvey_ratio_with_lots": r_new}
    (ROOT / "outputs" / "buyouts_summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")

    def sec(name: str) -> list[str]:
        d = out[out.section == name][["measure", "value"]].copy()
        d["value"] = d.value.map(lambda x: f"{x:,.2f}" if isinstance(x, float) and not float(x).is_integer()
                                 else f"{int(x):,}")
        return md_table(d)
    L = ["# Buyouts", "", f"Generated by `src/06_buyouts.py` (build {summary['commit']}).", "",
         "Source: Harris County Flood Control District right-of-way layer (ArcGIS FeatureServer `HCFCD_All_ROW`), "
         "features with `PROGRAM` LIKE 'BUYOUT%'. Only the fields `OBJECTID`, `PROGRAM`, `TAXIDNO` (HCAD account), "
         "`DATE_EXE` (deed executed), `ACQUIRED`, `HISTORICAL` and the lot outline were downloaded. HCFCD states no "
         "licence; the layer is used only to identify bought-out lots and is not redistributed.", "",
         "## Summary", "",
         f"{int((sc == 'X1').sum()):,} of the {n_lots:,} lots are now HCAD state class X1 (exempt), so they are "
         f"already outside the residential parcels. Only {int(bo.sum())} residential parcels match a lot "
         f"({summary['buyout_parcels_by_group']['SFHA']} in the SFHA, "
         f"{summary['buyout_parcels_by_group']['hidden risk']} hidden risk). Without them the main rule flags "
         f"{cmp['hidden_risk_parcels'][1]:,} parcels instead of {cmp['hidden_risk_parcels'][0]:,}, with the same "
         f"threshold and the same {cmp['tracts_claims_trigger'][1]} claims-trigger tracts. Adding the "
         f"{int(add.sum()):,} lots bought out after Harvey back to the Harvey denominators changes the hidden / "
         f"neither ratio from {r_pub:.3f} to {r_new:.3f}. Claims from bought-out homes stay in the claims history: "
         "they record where flooding happened.", "",
         "## The buyout lots", ""] + sec("lots") + sec("program") + [
         "Current HCAD state class of the lots' accounts (2026 roll):", ""] + sec("hcad 2026") + sec(
         "hcad 2026 state_class") + [
         "## Buyout lots among the residential parcels", "",
         "A residential parcel is a buyout parcel if its account (`LOWPARCELID`) equals a lot's `TAXIDNO`, or its "
         "interior point lies inside a lot outline.", ""] + sec("residential parcels") + sec(
         "buyout parcels by group") + sec("buyout parcels by state_class") + [
         "## Main rule without buyout parcels", "",
         "Buyout parcels removed from the parcels and from the tract denominators; claims unchanged; P75 threshold "
         "and triggers recomputed with the main rule (`src/common.py`).", ""] + sec("main rule") + [
         "## Harvey validation with post-Harvey buyout lots", "",
         f"Lots whose deed was executed on or after {LANDFALL.date()} held homes during Harvey but, once bought "
         "out, are mostly no longer residential parcels, so they are missing from the 2026 denominators. Each "
         "such lot that is not a residential parcel today is placed in a group by its interior point (inside the "
         "SFHA by today's NFHL; else hidden risk if its 2020 tract meets the pre-2017 claims trigger of "
         "`src/06_validation_harvey.py`; else neither) and added to that group's denominator in the primary "
         "comparison. Point estimates only. Not every lot was a home, so this is an upper bound on the effect.", ""
         ] + sec("Harvey, post-Harvey buyout lots added")
    (NOTES / "buyouts.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(out.to_string())


if __name__ == "__main__":
    main()
