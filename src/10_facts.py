"""Phase 10 - facts for the write-up that no earlier phase computes.

  outputs/tables/phase10_firm_panels.csv   FIRM panels of the NFHL used, by effective year (map age)
  outputs/tables/phase10_facts.json        the same, plus NFHL product date and claims year range

Inputs: data/raw/nfhl/NFHL_48201C.zip (official FEMA product), data/interim/nfip_harris.parquet.
"""
from __future__ import annotations

import json
import math
import sys
import zipfile

import pandas as pd
import pyogrio

from common import INTERIM, ROOT, TABLES


def harvey_split() -> dict:
    """How the Harvey per-home ratio splits into insurance take-up and claims per insured home, on a log scale.

    Per-home ratio (all Harvey claims per residential parcel, validation_summary.json, primary variant) and
    per-insured-home ratio (residential Harvey claims per residential policy in force, policies_summary.json, t1_res).
    The numerators differ (all vs residential claims), so the split is approximate.
    """
    v = json.loads((ROOT / "outputs" / "validation_summary.json").read_text(encoding="utf-8"))
    p = json.loads((ROOT / "outputs" / "policies_summary.json").read_text(encoding="utf-8"))
    per_home = next(x for x in v["variants"] if x["variant"].startswith("A: pre-2017"))["ratio_hidden_neither"]
    per_insured = p["harvey"]["t1_res"]["ratio"]
    t = p["takeup_outside_by_trigger"]["t1"]
    takeup = t["hidden"] / t["neither"]
    return {"per_home_ratio": round(per_home, 4), "per_insured_home_ratio": round(per_insured, 4),
            "ln_per_home": round(math.log(per_home), 3), "ln_per_insured_home": round(math.log(per_insured), 3),
            "share_per_insured_home_of_log_ratio": round(math.log(per_insured) / math.log(per_home), 3),
            "policies_per_home_ratio": round(takeup, 3), "ln_policies_per_home": round(math.log(takeup), 3)}


def main() -> int:
    z = ROOT / "data" / "raw" / "nfhl" / "NFHL_48201C.zip"
    if not z.exists():
        sys.exit("missing data/raw/nfhl/NFHL_48201C.zip (official FEMA NFHL; see README)")
    names = zipfile.ZipFile(z).namelist()
    product = next((n.split("_")[1] for n in names if n.startswith("48201C_") and n.endswith("_metadata.xml")), "")
    pan = pyogrio.read_dataframe(f"/vsizip/{z.as_posix()}/S_FIRM_PAN.shp", read_geometry=False)
    eff = pd.to_datetime(pan.EFF_DATE, errors="coerce")
    by_year = eff.dt.year.value_counts().sort_index().rename_axis("effective_year").reset_index(name="panels")
    by_year["pct"] = (100 * by_year.panels / len(pan)).round(1)
    by_year.to_csv(TABLES / "phase10_firm_panels.csv", index=False)

    cl = pd.read_parquet(INTERIM / "nfip_harris.parquet", columns=["yearOfLoss", "floodEvent"])
    facts = {
        "nfhl_product_date": product,  # from the metadata file name, e.g. 48201C_20260517_metadata.xml
        "firm_panels": int(len(pan)),
        "panel_effective_min": str(eff.min().date()), "panel_effective_max": str(eff.max().date()),
        "panel_effective_median": str(eff.median().date()),
        "panels_by_year": dict(zip(by_year.effective_year.astype(int).astype(str), by_year.panels.astype(int))),
        "claims_year_min": int(cl.yearOfLoss.min()), "claims_year_max": int(cl.yearOfLoss.max()),
    }
    # claims per named event (OpenFEMA floodEvent), for later-event tests named in the discussion
    events = cl.floodEvent.value_counts()
    facts["claims_by_event"] = {e: int(events.get(e, 0)) for e in
                                ("Hurricane Harvey", "Tropical Storm Imelda", "Hurricane Beryl")}
    facts["harvey_insurance_split"] = harvey_split()
    (TABLES / "phase10_facts.json").write_text(json.dumps(facts, indent=2), encoding="utf-8")
    print(json.dumps(facts, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
