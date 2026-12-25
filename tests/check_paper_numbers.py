"""Check every number in the assembled manuscript against the pipeline outputs.

Usage:
    python tests/check_paper_numbers.py [outputs/paper_draft.md]

The manuscript is assembled by src/11_paper.py from local section drafts. This script reads the assembled file,
pulls every number out of the text from the abstract to the end of the tables (the reference list and figure-file
tags are skipped) and looks for it among the values written by the pipeline:

- every number in outputs/*.json, outputs/tables/*.json and data/derived/*.json,
- every cell of outputs/tables/*.csv and every number in outputs/tables/*.md and outputs/notes/*.md written by the
  pipeline (phase*, validation, policies, buyouts, renter_exposure, sensitivity),
- every number in the figure caption files (outputs/figures/captions*.md).

A value matches a number in the text if it rounds to it at the precision shown in the text (half-up), directly or as
a percentage (x100). Numbers that are not results (years, dates, section, figure and table numbers, citation
numbers, version strings, definitions such as "50 residential parcels") are either skipped by pattern or listed in
KNOWN below with the reason. Anything left over is printed and the script exits with status 1.

A second set of CHECKS pins the headline numbers to the exact output fields, so a change in the pipeline that
leaves a stale number in the text fails even if the stale value happens to occur somewhere else in the outputs.
"""

from __future__ import annotations

import csv
import json
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DRAFT = (Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "outputs" / "paper_draft.md")

PIPELINE_NOTES = ("phase", "validation", "policies", "buyouts", "renter_exposure", "sensitivity", "methods",
                  "limitations")

# Numbers that are definitions, parameters or bibliographic facts rather than results (value -> reason).
KNOWN = {
    "1": "the 1% annual chance that defines the SFHA / counts of one",
    "0.2": "0.2% annual chance (500-year zone definition)",
    "0.1": "claims coordinates rounded to 0.1 degree (OpenFEMA documentation)",
    "100": "100-year floodplain / 100 m resolution (definitions)",
    "500": "500-year zone / 500 m buffer (definitions)",
    "50": "minimum of 50 residential parcels per tract (rule parameter)",
    "30": "30 m raster resolution (USGS/NLCD product) / CV threshold 30%",
    "3": "3 m resolution of the PRIMo hindcast (Schubert et al. 2022)",
    "250": "250 m distance band (parameter)",
    "1,000": "per 1,000 parcels (unit)",
    "1000": "per 1,000 parcels (unit)",
    "4326": "EPSG code",
    "3081": "EPSG code",
    "3857": "EPSG code",
    "90": "90% margins of error / 90% of parcels (definition of the tract set)",
    "95": "95% confidence intervals",
    "99": "99th percentile cap (parameter)",
    "25": "25 spatial cross-validation folds (parameter)",
    "5": "5-year ACS / five-year window (definition)",
    "10": "10-fold / 10 km (parameter)",
    "0.5": "50% area-overlap test (parameter)",
    "1.1.0": "software version",
    "2.0": "NLCD product version",
    "1.20": "NRI version",
    "0.895": "AUC reported by Mobley et al. 2021 (literature)",
    "0.75": "AUC reported by Collins et al. 2022 (literature)",
    "30,523": "study area reported by Mobley et al. 2021 (literature)",
    "1976": "start of claims used by Mobley et al. 2021 (literature)",
    "56": "share of at-risk structures outside SFHAs, Yu et al. 2025 abstract (literature)",
    "100,000": "over 100,000 flood-prone buildings, Yu et al. 2025 abstract (literature)",
    "63.7": "share of vulnerability variance within census tracts, Yu et al. 2027 abstract (literature)",
}

NUM = re.compile(r"(?<![\w.])[-−]?\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![\w])|(?<![\w.])[-−]?\d+(?:\.\d+)?(?![\w])")


def pool() -> list[float]:
    vals: list[float] = []

    def walk(o):
        if isinstance(o, bool):
            return
        if isinstance(o, (int, float)):
            vals.append(float(o))
        elif isinstance(o, dict):
            for k, v in o.items():
                walk(v)
                walk_text(str(k))
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str):
            walk_text(o)

    def walk_text(t: str):
        for m in NUM.finditer(t):
            try:
                vals.append(float(m.group(0).replace(",", "").replace("−", "-")))
            except ValueError:
                pass

    files = list((ROOT / "outputs").glob("*.json")) + list((ROOT / "outputs" / "tables").glob("*.json")) \
        + list((ROOT / "data" / "derived").glob("*.json"))
    for f in files:
        walk(json.loads(f.read_text(encoding="utf-8")))
    for f in (ROOT / "outputs" / "tables").glob("*.csv"):
        with f.open(encoding="utf-8") as fh:
            for row in csv.reader(fh):
                for cell in row:
                    walk_text(cell)
    for f in (ROOT / "outputs" / "tables").glob("*.md"):
        walk_text(f.read_text(encoding="utf-8"))
    for f in (ROOT / "outputs" / "notes").glob("*.md"):
        if f.name.startswith(PIPELINE_NOTES):
            walk_text(f.read_text(encoding="utf-8"))
    for f in (ROOT / "outputs" / "figures").glob("captions*.md"):
        walk_text(f.read_text(encoding="utf-8"))
    return vals


def rounds_to(v: float, shown: str) -> bool:
    d = shown.split(".")[1] if "." in shown else ""
    q = Decimal(1).scaleb(-len(d))
    target = Decimal(shown)
    for x in (v, v * 100, -v):
        try:
            if Decimal(repr(x)).quantize(q, rounding=ROUND_HALF_UP) == target:
                return True
        except Exception:
            pass
    return False


def manuscript_text(md: str) -> str:
    text = md.split("## Abstract", 1)[1]
    text = re.sub(r"^## References\n.*?(?=^## Figure captions)", "", text, flags=re.S | re.M)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"\[\d+(?:[–,]\d+)*\]", "", text)  # citation numbers
    text = re.sub(r"\b(?:Figures?|Tables?|Sections?|Text|panel)\s+S?\d+(?:\.\d+)*(?:[a-z]\b)?"
                  r"(?:(?:, | and | or |–|-)S?\d+(?:\.\d+)*)*", "", text)
    text = re.sub(r"^#+ .*$", "", text, flags=re.M)  # headings
    text = re.sub(r"\b\d{1,2} (?:January|February|March|April|May|June|July|August|September|October|November|"
                  r"December) \d{4}\b", "", text)
    text = re.sub(r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December)"
                  r" \d{4}\b", "", text)
    text = re.sub(r"\b(?:19[0-9]{2}|20[0-4][0-9])(?:[-–](?:19[0-9]{2}|20[0-4][0-9]))?\b", "", text)  # years
    text = re.sub(r"\b\d{2}:\d{2}\b", "", text)
    text = re.sub(r"(?:\b(?:EPSG|NAVD|SB|HB|ver\.|v)|§)\s?\d+(?:\.\d+)*", "", text)
    text = re.sub(r"\b\d{11}\b|\b\d{8}\b", "", text)  # tract GEOIDs, USGS site numbers
    text = re.sub(r"\b(?:86th|87th|89th)\b", "", text)
    return text


# Headline numbers pinned to their output fields: the formatted value must appear in the manuscript.
def _j(*parts):
    return json.loads(ROOT.joinpath(*parts).read_text(encoding="utf-8"))


def _r(x: float, nd: int) -> str:
    return str(Decimal(repr(float(x))).quantize(Decimal(1).scaleb(-nd), rounding=ROUND_HALF_UP))


def checks() -> list[tuple[str, str]]:
    kf = {f["id"]: f for f in _j("outputs", "key_findings.json")["findings"]}
    vs = _j("outputs", "validation_summary.json")
    var = {v["variant"]: v for v in vs["variants"]}
    a = next(v for k, v in var.items() if k.startswith("A: pre-2017"))
    b = next(v for k, v in var.items() if k.startswith("B: pre-2017"))
    ratios = [v["ratio_hidden_neither"] for k, v in var.items() if not k.startswith("Reference")]
    u = vs["usgs_check"]
    facts = _j("outputs", "tables", "phase10_facts.json")
    res = _j("outputs", "reservoirs_summary.json")
    ev = facts.get("claims_by_event", {})
    out = [
        (f"{kf['hidden_risk_parcels']['value']:,}", "key_findings hidden_risk_parcels"),
        (f"{kf['residential_parcels']['value']:,}", "key_findings residential_parcels"),
        (_r(kf["claims_share_non_sfha_tracts"]["value"], 1) + "%", "key_findings claims_share_non_sfha_tracts"),
        (f"{vs['harvey_claims_total']:,}", "validation harvey_claims_total"),
        (_r(a["ratio_hidden_neither"], 2), "validation primary ratio"),
        (f"{_r(a['ratio_ci95'][0], 2)}-{_r(a['ratio_ci95'][1], 2)}", "validation primary ratio CI"),
        (_r(a["pct_outside_parcels_in_hidden"], 1) + "%", "validation share of outside-SFHA homes flagged"),
        (_r(a["pct_outside_claims_in_hidden"], 1) + "%", "validation share of outside-SFHA Harvey claims"),
        (_r(b["ratio_hidden_neither"], 2), "validation NRI-added ratio"),
        (_r(min(ratios), 2), "validation min ratio over variants"),
        (_r(max(ratios), 2), "validation max ratio over variants"),
        (_r(u["inside"]["ratio_hidden_neither"], 2), "USGS polygon ratio"),
        (_r(u["hwm within 250 m"]["ratio_hidden_neither"], 2), "HWM 250 m ratio"),
        (f"{_r(u['hwm within 500 m']['ratio_ci95'][0], 2)}-{_r(u['hwm within 500 m']['ratio_ci95'][1], 2)}",
         "HWM 500 m CI (A9)"),
        (f"{res['parcels_in_radar_extent']:,}", "reservoirs parcels_in_radar_extent"),
        (_r(res["pct_in_extent_improved_after_2017"], 1) + "%", "reservoirs pct improved after 2017"),
        (_r(facts["harvey_insurance_split"]["per_insured_home_ratio"], 2), "insurance split per insured home"),
        (_r(facts["harvey_insurance_split"]["policies_per_home_ratio"], 2), "insurance split policies per home"),
    ]
    ss = _j("outputs", "sensitivity_summary.json")
    out.append((f"{_r(ss['claims_only_min_pct'], 1)}% to {_r(ss['claims_only_max_pct'], 1)}%",
                "sensitivity grid range, claims trigger alone (main definition, B11)"))
    out.append((f"{_r(ss['with_nri_min_pct'], 1)}% to {_r(ss['with_nri_max_pct'], 1)}%",
                "sensitivity grid range with the NRI Very High trigger added (Table 3 minimum incl. area-overlap rows)"))
    out.append((_r(kf["hidden_risk_parcels"]["pct"], 1) + "% of those outside it",
                "key_findings hidden_risk_parcels pct of non-SFHA (abstract)"))
    # revision 2: housing stock as of 2017, older claims only (validation_summary.json)
    def ci(v):
        return f"{_r(v['ratio_hidden_neither'], 2)} ({_r(v['ratio_ci95'][0], 2)}-{_r(v['ratio_ci95'][1], 2)})"
    st = next(v for k, v in var.items() if k.startswith("A, today's parcels (trigger and rates"))
    so = next(v for k, v in var.items() if k.startswith("A, today's parcels in the rates only"))
    e15 = var["A, trigger from claims before 2015"]
    e10 = var["A, trigger from claims before 2010"]
    out += [(ci(a), "validation primary (housing stock as of 2017)"),
            (ci(st), "validation today's parcels (trigger and rates)"),
            (ci(so), "validation today's parcels (rates only)"),
            (ci(e15), "validation trigger from claims before 2015"), (ci(e10), "validation trigger from claims before 2010"),
            (f"agreement {_r(vs['trigger_jaccard_pre_vs_allyears'], 3)}", "primary trigger agreement with all-years"),
            (f"Jaccard {_r(vs['early_trigger']['2015']['jaccard_with_pre2017'], 3)}", "pre-2015 trigger agreement"),
            (f"{vs['yr_impr']['improved_after_2017']:,} homes", "parcels improved after 2017"),
            (f"{vs['yr_impr']['parcels_2017']:,}", "housing stock as of 2017"),
            (_r(vs["pre2017_threshold_per1k"], 1), "pre-2017 threshold"),
            (_r(u["inside"]["ratio_hidden_neither"], 2) + f" ({_r(u['inside']['ratio_ci95'][0], 2)}-{_r(u['inside']['ratio_ci95'][1], 2)})",
             "USGS polygon ratio with CI")]
    # revision 2: capture curves (capture_summary.json)
    cs = _j("outputs", "capture_summary.json")
    cm = {m["key"]: m for m in cs["methods"]}
    c = cm["claims"]
    out += [(f"{_r(c['captured_pct'], 1)}% ({_r(c['captured_ci95'][0], 1)}-{_r(c['captured_ci95'][1], 1)})",
             "capture: claims score captured at the flag's share"),
            (f"flag's {_r(cs['flag_pct_parcels'], 1)}%", "capture: flag's share of outside-SFHA parcels"),
            (f"{_r(c['area'], 3)}, against {_r(cm['z500']['area'], 3)}", "capture: areas, claims vs 500-year zone"),
            (f"captured {_r(cm['z500']['captured_pct'], 1)}%", "capture: 500-year zone"),
            (f"estimate {_r(cm['model']['captured_pct'], 1)}%", "capture: model"),
            (f"score {_r(cm['nri']['captured_pct'], 1)}%", "capture: NRI"),
            (f"captured {_r(cm['stream']['captured_pct'], 1)}%, no better", "capture: stream distance"),
            (f"{_r(cm['z500']['diff_a_captured_pts'], 1)}", "capture: smallest paired difference"),
            (f"({_r(cm['z500']['diff_a_captured_ci95'][0], 1)}-{_r(cm['z500']['diff_a_captured_ci95'][1], 1)})",
             "capture: smallest paired difference CI"),
            (f"{_r(c['captured_pct'], 0)}% of those claims in {_r(cs['flag_pct_parcels'], 0)}% of homes, against "
             f"{_r(cm['z500']['captured_pct'], 0)}% for the 500-year zone and {_r(cm['nri']['captured_pct'], 0)}%",
             "abstract: capture clause"),
            (f"inconclusive (1.92, 95% CI {_r(u['inside']['ratio_ci95'][0], 2)}-{_r(u['inside']['ratio_ci95'][1], 2)}"
             .replace("1.92", _r(u["inside"]["ratio_hidden_neither"], 2)), "USGS polygon called inconclusive")]
    rx = _j("data", "derived", "renter_exposure.json")
    rf = rx["finding"]
    out.append((f"{_r(rf['value'], 1)}% (±{_r(rf['moe'], 1)})", "renter_exposure renter share (Results 3.6)"))
    out.append((f"{_r(rf['compare_value'], 1)}% (±{_r(rf['compare_moe'], 1)})", "renter_exposure owner share"))
    out.append((f"ratio of {_r(rf['ratio'], 2)}", "renter_exposure ratio"))
    s1 = {r["variant"]: r for r in csv.DictReader(open(ROOT / "outputs" / "tables" / "phase6_sensitivity.csv",
                                                      encoding="utf-8"))}
    p90 = s1["claims: top decile (P90)"]
    out.append((f"{_r(float(p90['pct_of_residential']), 1)}% of residential parcels", "P90 variant share (A9)"))
    out.append((f"{int(p90['hidden_parcels']):,}", "P90 variant count"))
    rt = list(csv.DictReader(open(ROOT / "outputs" / "tables" / "reservoirs.csv", encoding="utf-8")))[:-1]
    km = sorted(float(r["min_km_to_government_owned_land"]) for r in rt)
    out.append((f"{_r(km[0], 1)}-{_r(km[-2], 1)} km", "reservoirs: western tracts' distance range"))
    out.append((f"{_r(km[-1], 1)} km", "reservoirs: east tract distance"))
    for e, n in ev.items():
        out.append((f"{n:,}", f"phase10_facts claims_by_event {e}"))
    return out


STALE = ["26.4% to 12.9%", "(56.2%)", "1.80-4.17", "far west Harris",  # values corrected in the December 2026 revision
         # B11: definition before the switch to the claims trigger alone
         "256,821 residential parcels lie", "256,821 lie outside", "23.6% of homes", "2.6 such homes",
         "2.6 homes for every", "ratio of 0.96 (±0.02)", "or a *Very High* NRI",
         # revision 2: revision-history wording and the old map label
         "before December 2026", "definition first planned", "initial threshold", "study plan also used",
         "or risk rating (outside", "across the six variants", "across seven variants", "Heavy tract-level",
         # headline rebase to the 2017 housing stock (17 Dec 2026)
         "2.95-4.69", "1.56-2.41", "3.7 times", "14.9%", "39.5%", "39.7%", "1.02-3.82", "1.24-2.32",
         "nearly reaches 1", "16 tracts are flagged", "point the same way, one of them clearly"]


def main() -> int:
    md = DRAFT.read_text(encoding="utf-8")
    text = manuscript_text(md)
    vals = pool()
    found = sorted(set(m.group(0).replace("−", "-") for m in NUM.finditer(text)), key=lambda s: (len(s), s))
    bad = []
    for shown in found:
        plain = shown.replace(",", "").lstrip("-")
        if shown in KNOWN or plain in KNOWN:
            continue
        if any(rounds_to(v, plain) for v in vals):
            continue
        bad.append(shown)
    print(f"{DRAFT.relative_to(ROOT)}: {len(found)} distinct numbers, {len(vals):,} output values in the pool")
    pinned_bad = 0
    for t, src in checks():
        hit = t in md
        pinned_bad += not hit
        print(f"  pinned {t:>12}  {'ok' if hit else 'NOT IN TEXT'}  ({src})")
    for t in STALE:
        if t in md:
            pinned_bad += 1
            print(f"  stale value still in text: {t}")
    if bad:
        print(f"{len(bad)} number(s) not found in the outputs:")
        for b in bad:
            ctx = re.search(r".{0,60}(?<![\w.])" + re.escape(b) + r"(?![\w]).{0,40}", text)
            print(f"  {b:>10}  …{ctx.group(0).strip() if ctx else ''}…")
        return 1
    if pinned_bad:
        print(f"{pinned_bad} pinned check(s) failed")
        return 1
    print("all numbers found in the outputs; all pinned checks pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
