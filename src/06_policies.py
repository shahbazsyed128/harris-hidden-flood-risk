"""Claims per insured home: does the hidden-risk signal survive dividing by NFIP policies?

The hidden-risk claims trigger counts claims per residential parcel. A tract can score high because it floods often,
or because many of its homes are insured (only insured homes can file NFIP claims). This script uses the OpenFEMA
NFIP Redacted Policies v3 file to separate the two.

Data
  data/raw/nfip_policies/NfipPoliciesV3.parquet (python src/01_download.py --only nfip_policies). Harris County records
  are those whose `censusGeoid` (block group) starts with 48201 and `propertyState` is TX; they are cached in
  data/interim/nfip_policies_harris.parquet. Field definitions quoted from the OpenFEMA field list:
    policyCount             "Insured units in an active status"
    policyEffectiveDate     "The effective date of the flood policy"
    policyTerminationDate   "Date upon which the cancellation of a flood insurance policy becomes effective - either
                             because it was cancelled or lapsed"
    floodZoneCurrent        "Flood zone derived from the Flood Insurance Rate Map (FIRM) where the insured property is
                             currently located"
  A policy record is in force on day D when policyEffectiveDate <= D < policyTerminationDate; its weight is
  policyCount. Policy records start in 2009.

Policies are placed in 2020 tracts with the same functions as the claims (src/04_join_risk.py), after summing
policyCount per block group and zone group on each snapshot day.

Measures (residential occupancy codes 1, 2, 3, 11-16 for both claims and policies, unless stated)
  take-up                 residential policies in force on 25 Aug 2017 per 1,000 residential parcels
  Harvey claims per 1,000 policies in force on 25 Aug 2017 (landfall), grouped like src/06_validation_harvey.py:
                          SFHA if floodZoneCurrent is A/V, otherwise hidden risk if the tract meets the trigger,
                          otherwise neither. Cluster bootstrap over tracts (2,000 resamples).
  claims per policy-year  claims with yearOfLoss 2010-2016 per 1,000 policy-years, where policy-years are the
                          policies in force on 25 August of each year 2010-2016 (7 snapshots)
Triggers tested
  T1  pre-2017 claims per parcel (as in the Harvey validation, all years before 2017, P75)        - the rule's form
  T2  2010-2016 claims per parcel (P75), same years as the policy data                            - like-for-like
  T3  2010-2016 claims per 1,000 policy-years (P75 among tracts with >= 50 policy-years)          - insurance-adjusted
Outputs
  outputs/tables/policies.csv, outputs/notes/policies.md, outputs/policies_summary.json
"""
from __future__ import annotations

import importlib.util
import json
import time

import geopandas as gpd
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from common import INTERIM, NOTES, PROCESSED, ROOT, TABLES, git_commit, md_table

RAW = ROOT / "data" / "raw" / "nfip_policies" / "NfipPoliciesV3.parquet"
CACHE = INTERIM / "nfip_policies_harris.parquet"
COLS = ["id", "censusGeoid", "propertyState", "policyEffectiveDate", "policyTerminationDate", "policyCount",
        "floodZoneCurrent", "occupancyType"]
HARVEY_DAY = pd.Timestamp("2017-08-25")
PRE_YEARS = list(range(2010, 2017))          # snapshots on 25 August 2010-2016; claims with yearOfLoss in these years
MIN_PARCELS, MIN_POLICY_YEARS, Q = 50, 50, 0.75
t0 = time.time()


def say(m: str) -> None:
    print(f"[{time.time() - t0:5.0f}s] {m}", flush=True)


def load_module(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "src" / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def harris_policies() -> pd.DataFrame:
    if not CACHE.exists():
        say("extracting Harris County records from the national policies file")
        f = pq.ParquetFile(RAW)
        parts = []
        for i in range(f.metadata.num_row_groups):
            tb = f.read_row_group(i, columns=COLS)
            parts.append(tb.filter(pc.starts_with(pc.fill_null(tb["censusGeoid"], ""), "48201")))
        pq.write_table(pa.concat_tables(parts), CACHE)
    p = pd.read_parquet(CACHE)
    n_all = len(p)
    p = p[p.propertyState == "TX"].copy()
    for c in ["policyEffectiveDate", "policyTerminationDate"]:
        p[c] = pd.to_datetime(p[c])
    p["policyCount"] = p.policyCount.fillna(0).astype(float)
    say(f"Harris policy records: {len(p):,} (dropped {n_all - len(p)} with a Harris censusGeoid but another state)")
    return p


def per_parcel_ratio() -> float:
    """Primary per-parcel Harvey ratio from src/06_validation_harvey.py."""
    v = json.loads((ROOT / "outputs" / "validation_summary.json").read_text(encoding="utf-8"))
    return next(x for x in v["variants"] if x["variant"].startswith("A: pre-2017"))["ratio_hidden_neither"]


def main() -> None:
    j4 = load_module("join_risk", "04_join_risk.py")
    val = load_module("validation", "06_validation_harvey.py")
    res_codes = val.RESIDENTIAL_OCCUPANCY

    t20 = gpd.read_parquet(INTERIM / "tracts2020.parquet")
    t10 = gpd.read_parquet(INTERIM / "tracts2010.parquet")
    rel = pd.read_parquet(INTERIM / "tract_rel_2010_2020.parquet")
    points = gpd.read_parquet(INTERIM / "parcel_points.parquet", columns=["LOWPARCELID", "geometry"])
    tracts = pd.read_parquet(PROCESSED / "tracts_risk.parquet").drop(columns="geometry").set_index("GEOID")
    w, _ = j4.build_crosswalk(points, t10, t20, rel)
    ids10, ids20 = set(t10.GEOID10), set(t20.GEOID)

    claims = pd.read_parquet(INTERIM / "nfip_harris.parquet")
    for c in ["yearOfLoss", "occupancyType"]:
        claims[c] = pd.to_numeric(claims[c].astype("object"), errors="coerce").astype(float)
    cl, _ = j4.assign_claims(claims, w, ids10, ids20, summary_path=None)
    cl["zg"] = val.zone_group(cl.floodZoneCurrent)
    cl["res"] = cl.occupancyType.isin(res_codes)

    pol = harris_policies()
    pol["zg"] = val.zone_group(pol.floodZoneCurrent)
    pol["res"] = pol.occupancyType.isin(res_codes)

    def in_force(day: pd.Timestamp, residential: bool) -> pd.DataFrame:
        """policyCount in force on `day`, placed in 2020 tracts; columns GEOID, zg, n."""
        m = (pol.policyEffectiveDate <= day) & (pol.policyTerminationDate > day)
        if residential:
            m &= pol.res
        g = pol[m].groupby(["censusGeoid", "zg"], as_index=False).policyCount.sum()
        a, _ = j4.assign_claims(g, w, ids10, ids20, summary_path=None)
        return a.assign(n=a.policyCount * a.w).groupby(["GEOID", "zg"], as_index=False).n.sum()

    say("policies in force on 25 Aug 2017 and on 25 Aug 2010-2016")
    pf17 = {r: in_force(HARVEY_DAY, r) for r in (True, False)}
    pre = pd.concat([in_force(pd.Timestamp(f"{y}-08-25"), True).assign(year=y) for y in PRE_YEARS])
    pol_total17 = float(pol[(pol.policyEffectiveDate <= HARVEY_DAY) & (pol.policyTerminationDate > HARVEY_DAY)].policyCount.sum())
    pol_placed17 = float(pf17[False].n.sum())

    # tract table
    # residential parcels as of 2017 (HCAD yr_impr <= 2017), the denominator of the Harvey test
    tr = val.stock_tracts("2017").reindex(tracts.index).fillna(0).astype(int)
    tr["out_parcels"] = tr.res_parcels - tr.sfha_parcels
    piv = lambda d: d.pivot_table(index="GEOID", columns="zg", values="n", aggfunc="sum").reindex(tr.index).fillna(0.0)
    p17 = piv(pf17[True])
    for z in ["SFHA", "outside", "unknown"]:
        if z not in p17:
            p17[z] = 0.0
    tr["pol17_res"] = p17.sum(axis=1)
    tr["pol17_res_sfha"], tr["pol17_res_out"] = p17["SFHA"], p17["outside"]
    tr["policy_years_pre"] = pre.groupby("GEOID").n.sum().reindex(tr.index).fillna(0.0)
    res_cl = cl[cl.res]
    pre_all = cl[cl.yearOfLoss < 2017].groupby("GEOID").w.sum().reindex(tr.index).fillna(0.0)
    pre_1016_res = res_cl[res_cl.yearOfLoss.isin(PRE_YEARS)].groupby("GEOID").w.sum().reindex(tr.index).fillna(0.0)
    pre_1016_all = cl[cl.yearOfLoss.isin(PRE_YEARS)].groupby("GEOID").w.sum().reindex(tr.index).fillna(0.0)
    tr["t1_rate"] = np.where(tr.res_parcels > 0, 1000 * pre_all / tr.res_parcels.replace(0, np.nan), np.nan)
    tr["t2_rate"] = np.where(tr.res_parcels > 0, 1000 * pre_1016_all / tr.res_parcels.replace(0, np.nan), np.nan)
    tr["t3_rate"] = np.where(tr.policy_years_pre > 0, 1000 * pre_1016_res / tr.policy_years_pre.replace(0, np.nan), np.nan)
    elig_p = tr.res_parcels >= MIN_PARCELS
    elig_y = elig_p & (tr.policy_years_pre >= MIN_POLICY_YEARS)
    thr = {k: float(tr.loc[e, f"{k}_rate"].quantile(Q)) for k, e in [("t1", elig_p), ("t2", elig_p), ("t3", elig_y)]}
    trig = {"t1": elig_p & (tr.t1_rate >= thr["t1"]), "t2": elig_p & (tr.t2_rate >= thr["t2"]),
            "t3": elig_y & (tr.t3_rate >= thr["t3"])}
    jac = lambda a, b: float((a & b).sum() / (a | b).sum())
    say("thresholds: " + ", ".join(f"{k} {v:.1f}" for k, v in thr.items()) + "; triggered tracts: "
        + ", ".join(f"{k} {int(v.sum())}" for k, v in trig.items()))

    hv = cl[cl.floodEvent == val.HARVEY]
    rng = np.random.default_rng(val.SEED)

    def by_group(trg: pd.Series, claims_df: pd.DataFrame, pol_df: pd.DataFrame, label: str) -> tuple[list, dict]:
        """Harvey claims per 1,000 policies in force at landfall, SFHA / hidden risk / neither."""
        trg = trg.reindex(tr.index).fillna(False).astype(bool)
        c = claims_df.assign(t=claims_df.GEOID.map(trg).fillna(False).astype(bool))
        p = pol_df.assign(t=pol_df.GEOID.map(trg).fillna(False).astype(bool))
        grp = lambda d: np.select([d.zg == "SFHA", (d.zg == "outside") & d.t, d.zg == "outside"],
                                  ["SFHA", "hidden risk", "neither"], "zone unknown")
        c["g"], p["g"] = grp(c), grp(p)
        num = c.pivot_table(index="GEOID", columns="g", values="w", aggfunc="sum").reindex(tr.index).fillna(0.0)
        den = p.pivot_table(index="GEOID", columns="g", values="n", aggfunc="sum").reindex(tr.index).fillna(0.0)
        gs = ["SFHA", "hidden risk", "neither"]
        for d in (num, den):
            for g in gs:
                if g not in d:
                    d[g] = 0.0
        rate = {g: 1000 * num[g].sum() / den[g].sum() for g in gs}
        ci = val.boot_ci({g: num[g].to_numpy() for g in gs}, {g: den[g].to_numpy() for g in gs}, rng)
        rows = [{"analysis": label, "group": g, "harvey_claims": float(num[g].sum()), "policies_in_force": float(den[g].sum()),
                 "claims_per_1000_policies": rate[g], "ci95_low": ci[g][0], "ci95_high": ci[g][1]} for g in gs]
        ratio = rate["hidden risk"] / rate["neither"]
        rows.append({"analysis": label, "group": "ratio hidden / neither", "claims_per_1000_policies": ratio,
                     "ci95_low": ci["ratio_hidden_neither"][0], "ci95_high": ci["ratio_hidden_neither"][1]})
        say(f"{label}: hidden {rate['hidden risk']:.1f} vs neither {rate['neither']:.1f} per 1,000 policies "
            f"(ratio {ratio:.2f}, {ci['ratio_hidden_neither'][0]:.2f}-{ci['ratio_hidden_neither'][1]:.2f}); SFHA {rate['SFHA']:.1f}")
        return rows, {"rate_sfha": rate["SFHA"], "rate_hidden": rate["hidden risk"], "rate_neither": rate["neither"],
                      "ratio": ratio, "ratio_ci95": [float(x) for x in ci["ratio_hidden_neither"]]}

    hv_res = hv[hv.res]
    rows, summ = [], {}
    for key, label, cdf, pdf in [
        ("t1_res", "T1 pre-2017 claims per parcel; residential claims / residential policies", hv_res, pf17[True]),
        ("t1_all", "T1 pre-2017 claims per parcel; all claims / all policies", hv, pf17[False]),
        ("t2_res", "T2 2010-2016 claims per parcel; residential claims / residential policies", hv_res, pf17[True]),
        ("t3_res", "T3 2010-2016 claims per policy-year; residential claims / residential policies", hv_res, pf17[True]),
    ]:
        r, s = by_group(trig[key[:2]], cdf, pdf, label)
        rows += r
        summ[key] = s

    # take-up outside the SFHA: residential policies (zone outside) per 1,000 residential parcels outside the SFHA
    def takeup(trg: pd.Series) -> dict:
        trg = trg.reindex(tr.index).fillna(False).astype(bool)
        f = lambda m: 1000 * tr.loc[m, "pol17_res_out"].sum() / tr.loc[m, "out_parcels"].sum()
        return {"hidden": float(f(trg)), "neither": float(f(~trg))}
    tk = {k: takeup(v) for k, v in trig.items()}
    sfha_takeup = float(1000 * tr.pol17_res_sfha.sum() / tr.sfha_parcels.sum())
    out_takeup = float(1000 * tr.pol17_res_out.sum() / tr.out_parcels.sum())
    corr = float(tr.loc[elig_y, ["t1_rate", "t3_rate"]].corr(method="spearman").iloc[0, 1])
    say(f"take-up per 1,000 parcels: SFHA {sfha_takeup:.0f}, outside {out_takeup:.0f}; outside, T1 hidden "
        f"{tk['t1']['hidden']:.0f} vs neither {tk['t1']['neither']:.0f}")

    out = pd.DataFrame(rows)
    out.to_csv(TABLES / "policies.csv", index=False, float_format="%.4f")
    summary = {
        "version": (ROOT / "VERSION").read_text(encoding="utf-8").strip(), "commit": git_commit(),
        "policy_records_harris": int(len(pol)), "first_effective": str(pol.policyEffectiveDate.min().date()),
        "policies_in_force_2017_08_25": round(pol_total17), "policies_placed_2017_08_25": round(pol_placed17, 1),
        "takeup_per1000_sfha": round(sfha_takeup, 1), "takeup_per1000_outside": round(out_takeup, 1),
        "takeup_outside_by_trigger": {k: {g: round(x, 1) for g, x in v.items()} for k, v in tk.items()},
        "thresholds": {k: round(v, 1) for k, v in thr.items()},
        "tracts_triggered": {k: int(v.sum()) for k, v in trig.items()},
        "jaccard_t1_t3": round(jac(trig["t1"], trig["t3"]), 3), "jaccard_t1_t2": round(jac(trig["t1"], trig["t2"]), 3),
        "spearman_t1_t3_rates": round(corr, 3), "harvey": summ,
    }
    (ROOT / "outputs" / "policies_summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")

    s1, s3 = summ["t1_res"], summ["t3_res"]
    L = ["# Claims per insured home (NFIP policies)", "",
         f"Generated by `src/06_policies.py` (build {summary['commit']}). Data: OpenFEMA NFIP Redacted Policies v3, "
         f"{len(pol):,} Harris County policy records effective {summary['first_effective']} onward.", "",
         "## Why", "",
         "Only insured homes can file NFIP claims. A tract can have many claims per home because it floods often or "
         "because many of its homes are insured. Dividing by the policies in force separates the two.", "",
         "## Insurance take-up (25 August 2017)", "",
         f"Residential policies in force per 1,000 residential parcels: **{sfha_takeup:.0f}** inside the SFHA and "
         f"**{out_takeup:.0f}** outside it. Outside the SFHA, tracts meeting the pre-2017 claims trigger (T1) had "
         f"{tk['t1']['hidden']:.0f} policies per 1,000 parcels, the rest {tk['t1']['neither']:.0f}: flagged tracts are "
         f"{tk['t1']['hidden'] / tk['t1']['neither']:.1f} times as insured, so part of the claims-per-parcel signal is "
         f"insurance. ({round(pol_total17):,} policies of all types were in force on that day; {pol_placed17:,.0f} were "
         "placed in a tract.)", "",
         "## Harvey claims per 1,000 policies in force at landfall", "",
         "Same grouping as the Harvey validation: SFHA if the claim's or policy's `floodZoneCurrent` is an A or V "
         "zone; otherwise hidden risk if its tract meets the trigger, otherwise neither. 95% intervals: cluster "
         "bootstrap over tracts.", ""] + md_table(out) + [
         f"With the rule's own trigger (T1), insured homes outside the SFHA in flagged tracts filed **{s1['rate_hidden']:.0f}** "
         f"Harvey claims per 1,000 policies, against **{s1['rate_neither']:.0f}** in other tracts: a ratio of "
         f"**{s1['ratio']:.2f}** ({s1['ratio_ci95'][0]:.2f}-{s1['ratio_ci95'][1]:.2f}). Per parcel the ratio was "
         f"{per_parcel_ratio():.2f} (`outputs/notes/validation.md`), so dividing by policies "
         f"{'keeps part of' if s1['ratio'] > 1 and s1['ratio_ci95'][0] > 1 else 'does not keep'} the signal: "
         f"{'flagged areas had more Harvey claims per insured home, not only more insured homes.' if s1['ratio_ci95'][0] > 1 else 'the difference per insured home is not clear.'}",
         "",
         f"An insurance-adjusted trigger (T3: 2010-2016 claims per 1,000 policy-years, P75 = {thr['t3']:.1f}, "
         f"{int(trig['t3'].sum())} tracts) gives a ratio of **{s3['ratio']:.2f}** ({s3['ratio_ci95'][0]:.2f}-"
         f"{s3['ratio_ci95'][1]:.2f}). It agrees with the claims-per-parcel trigger on few tracts (Jaccard "
         f"{summary['jaccard_t1_t3']:.3f}; Spearman correlation of the two tract rates {corr:.2f}). T2 (claims per "
         f"parcel, 2010-2016 only, P75 = {thr['t2']:.1f}) shows the effect of the shorter window alone.", "",
         "## Limits", "",
         "- Policies start in 2009, so the insurance-adjusted trigger uses 2010-2016 only; the rule's trigger uses all "
         "years before 2017.",
         "- Policies and claims are placed by block group, like the claims elsewhere; they cannot be matched to parcels.",
         "- `floodZoneCurrent` is today's map for both claims and policies.",
         "- Claims per policy describe insured homes only. Outside the SFHA, owners who buy insurance may be those who "
         "expect to flood, so insured homes may not represent uninsured ones; this can differ between flagged and "
         "other tracts, and the data cannot tell by how much.", ""]
    (NOTES / "policies.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    say("wrote policies.csv, policies.md, policies_summary.json")


if __name__ == "__main__":
    main()
