"""Phase 10 - facts for the write-up that no earlier phase computes.

  outputs/tables/phase10_firm_panels.csv   FIRM panels of the NFHL used, by effective year (map age)
  outputs/tables/phase10_facts.json        the same, plus NFHL product date and claims year range

Inputs: data/raw/nfhl/NFHL_48201C.zip (official FEMA product), data/interim/nfip_harris.parquet.
"""
from __future__ import annotations

import json
import sys
import zipfile

import pandas as pd
import pyogrio

from common import INTERIM, ROOT, TABLES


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

    cl = pd.read_parquet(INTERIM / "nfip_harris.parquet", columns=["yearOfLoss"])
    facts = {
        "nfhl_product_date": product,  # from the metadata file name, e.g. 48201C_20260517_metadata.xml
        "firm_panels": int(len(pan)),
        "panel_effective_min": str(eff.min().date()), "panel_effective_max": str(eff.max().date()),
        "panel_effective_median": str(eff.median().date()),
        "panels_by_year": dict(zip(by_year.effective_year.astype(int).astype(str), by_year.panels.astype(int))),
        "claims_year_min": int(cl.yearOfLoss.min()), "claims_year_max": int(cl.yearOfLoss.max()),
    }
    (TABLES / "phase10_facts.json").write_text(json.dumps(facts, indent=2), encoding="utf-8")
    print(json.dumps(facts, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
