"""Extra paper tables built from saved outputs (no recomputation).

  outputs/tables/table_triggers.{csv,md}      hidden-risk parcels by trigger and FEMA class (phase5_hidden_by_trigger.csv)
  outputs/tables/table_model_auc.{csv,md}     held-out AUC and Brier score by model (phase9_auc.csv)
  outputs/tables/tableS2_scripts.md           scripts and the outputs they write (supplementary Table S2)

The paper assembler (src/11_paper.py) gives each table its number, so headings here read "# Table. <title>".
Run after src/05_analysis.py and src/09_ml_optional.py:  python src/07_tables_paper.py
"""
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "outputs" / "tables"


def r(x: float, nd: int) -> str:
    """Round half-up once from the full-precision value (avoids double rounding, e.g. 4.175017 -> 4.18)."""
    return str(Decimal(repr(float(x))).quantize(Decimal(1).scaleb(-nd), rounding=ROUND_HALF_UP))


def md_table(df: pd.DataFrame) -> list[str]:
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    out += ["| " + " | ".join(str(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return out


def triggers() -> None:
    t = pd.read_csv(TABLES / "phase5_hidden_by_trigger.csv")
    order = {"claims only": "Claims only", "NRI only": "NRI only", "claims + NRI": "Both"}
    total = t.parcels.sum()
    rows = []
    for key, label in order.items():
        s = t[t.trigger == key]
        n = int(s.parcels.sum())
        rows.append({"Trigger": label, "Parcels": f"{n:,}", "Share of flagged (%)": r(100 * n / total, 1),
                     "Minimal-hazard area": f"{int(s[s.class_point == 'MINIMAL'].parcels.sum()):,}",
                     "500-year zone": f"{int(s[s.class_point == 'ZONE_500YR'].parcels.sum()):,}"})
    rows.append({"Trigger": "All hidden-risk parcels", "Parcels": f"{int(total):,}", "Share of flagged (%)": "100.0",
                 "Minimal-hazard area": f"{int(t[t.class_point == 'MINIMAL'].parcels.sum()):,}",
                 "500-year zone": f"{int(t[t.class_point == 'ZONE_500YR'].parcels.sum()):,}"})
    df = pd.DataFrame(rows)
    df.to_csv(TABLES / "table_triggers.csv", index=False)
    md = ["# Table. Hidden-risk parcels by trigger and FEMA flood-zone class", "",
          "Claims: the tract has at least 203.4 NFIP claims per 1,000 residential parcels (top quarter of tracts with "
          "at least 50 residential parcels). NRI: the tract's National Risk Index flood rating is Very High. FEMA "
          "class by the parcel's interior point; all parcels are outside the SFHA.", ""]
    (TABLES / "table_triggers.md").write_text("\n".join(md + md_table(df)) + "\n", encoding="utf-8")


def model_auc() -> None:
    a = pd.read_csv(TABLES / "phase9_auc.csv")
    sets = {"P": "physical predictors", "A": "physical + FEMA zone shares", "B": "set A + NRI scores"}
    rows = []
    for model, feats in [("Random forest", "A"), ("Random forest", "B"), ("Random forest", "P"),
                         ("Logistic regression", "A"), ("Logistic regression", "B"), ("Logistic regression", "P"),
                         ("FEMA 100-yr share only", "-"), ("NRI inland score only", "-")]:
        sp = a[(a.cv == "spatial") & (a.model == model) & (a.features == feats)].iloc[0]
        rd = a[(a.cv == "random") & (a.model == model) & (a.features == feats)].iloc[0]
        name = {"FEMA 100-yr share only": "SFHA share alone", "NRI inland score only": "NRI inland score alone"}.get(
            model, f"{model}, set {feats} ({sets.get(feats, '')})")
        rows.append({"Model": name, "AUC, spatial CV (mean ± SD)": f"{r(sp['mean'], 3)} ± {r(sp['std'], 3)}",
                     "Brier score, spatial CV": "" if pd.isna(sp.brier_mean) else r(sp.brier_mean, 3),
                     "AUC, random CV": r(rd["mean"], 3)})
    df = pd.DataFrame(rows)
    df.to_csv(TABLES / "table_model_auc.csv", index=False)
    md = ["# Table. Held-out performance of the model estimate", "",
          "1,017 tracts with at least 50 residential parcels; target: the tract meets the claims trigger (255 tracts). "
          "Spatial cross-validation (CV): 10 k-means clusters of tract centroids held out in 5 folds, repeated with 5 "
          "seeds (25 folds). Random stratified CV is shown only for comparison. AUC: area under the receiver operating "
          "characteristic curve. SD: standard deviation over folds.", ""]
    (TABLES / "table_model_auc.md").write_text("\n".join(md + md_table(df)) + "\n", encoding="utf-8")


SCRIPTS = [
    ("01_download.py, 01_download_acs.py", "Downloads every public source; records URL, time, size and SHA-256",
     "data/download_manifest.csv"),
    ("01_inspect_raw.py", "Inventory of the raw files and fields", "outputs/notes/phase1_inventory.md"),
    ("02_prepare.py", "Residential parcels, interior points, reprojection to EPSG:3081", "data/processed/"),
    ("03_classify.py", "FEMA flood-zone class of each parcel (interior point and area overlap)",
     "outputs/tables/phase3_*.csv"),
    ("04_join_risk.py", "Claims crosswalk to 2020 tracts; claims per 1,000 parcels; NRI ratings",
     "outputs/tables/phase4_*.csv"),
    ("common.py", "The hidden-risk rule (one implementation used by every step)", "-"),
    ("05_analysis.py", "Hidden-risk counts by trigger and class; where claims fall", "outputs/key_findings.json"),
    ("06_sensitivity.py, 06_sensitivity_grid.py", "One-parameter variants; 12-run grid",
     "outputs/tables/phase6_sensitivity.csv, sensitivity.csv"),
    ("06_validation_harvey.py", "Hurricane Harvey test: claims, Copernicus, USGS", "outputs/validation_summary.json"),
    ("06_policies.py", "Policies in force at landfall; claims per insured home", "outputs/tables/policies.csv"),
    ("06_buyouts.py", "HCFCD buyout lots matched to parcels", "outputs/buyouts_summary.json"),
    ("06_reservoirs.py", "Copernicus extent tested against the Addicks and Barker Harvey pools (Figure S3)",
     "outputs/reservoirs_summary.json"),
    ("06_renter_exposure.py", "Renter and owner households in hidden-risk tracts",
     "outputs/tables/table4_renter_exposure.csv"),
    ("07_figures.py, 07_figures_renters.py, 07_tables_paper.py", "Figures and tables", "outputs/figures/, outputs/tables/"),
    ("08_export.py, 08_tiles.sh", "Web export and PMTiles vector tiles", "web/data/"),
    ("09_ml_optional.py", "Model estimate with spatial cross-validation", "outputs/tables/phase9_*.csv"),
    ("10_facts.py", "Facts quoted in the limitations", "outputs/tables/phase10_facts.json"),
]


def scripts() -> None:
    df = pd.DataFrame(SCRIPTS, columns=["Script (src/)", "What it does", "Main output"])
    md = ["# Table. Scripts and outputs", "",
          "All scripts are in the code archive (https://doi.org/10.5281/zenodo.25237213). `make all` (or "
          "`python tasks.py all` on Windows) runs them in order; a GitHub Actions workflow rebuilds the web map.", ""]
    (TABLES / "tableS2_scripts.md").write_text("\n".join(md + md_table(df)) + "\n", encoding="utf-8")


if __name__ == "__main__":
    triggers()
    model_auc()
    scripts()
    print("wrote table_triggers, table_model_auc, tableS2_scripts")
