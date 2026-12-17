"""Extra paper tables built from saved outputs (the trigger table re-applies the shared rule to the parcels).

  outputs/tables/table_triggers.{csv,md}      hidden-risk parcels by FEMA class, and what an NRI trigger would add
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
    """Main definition (claims trigger) by FEMA class, and the parcels an NRI 'Very High' trigger would add
    (the alternative definition), both from the shared rule engine (src/common.py)."""
    import sys
    from dataclasses import replace
    sys.path.insert(0, str(ROOT / "src"))
    from common import PROCESSED, HiddenRiskRule, apply_rule
    parcels = pd.read_parquet(PROCESSED / "parcels_risk.parquet")
    tracts = pd.read_parquet(PROCESSED / "tracts_risk.parquet").drop(columns="geometry")
    main_rule = HiddenRiskRule()
    old_rule = replace(main_rule, use_nri=True)
    a, b = apply_rule(parcels, tracts, main_rule), apply_rule(parcels, tracts, old_rule)
    thr = a.attrs["claims_threshold"]
    groups = [("Main definition: claims trigger", a.hidden_risk),
              ("Added by an NRI Very High trigger (not flagged)", b.hidden_risk & ~a.hidden_risk),
              ("Claims OR NRI Very High (alternative definition)", b.hidden_risk)]
    rows = []
    for label, m in groups:
        cls = a.loc[m, "class_point"]
        rows.append({"Parcels outside the SFHA": label, "Parcels": f"{int(m.sum()):,}",
                     "% of residential": r(100 * m.sum() / len(a), 1),
                     "Tracts": f"{a.loc[m, 'GEOID'].nunique():,}",
                     "Minimal-hazard area": f"{int((cls == 'MINIMAL').sum()):,}",
                     "500-year zone": f"{int((cls == 'ZONE_500YR').sum()):,}"})
    df = pd.DataFrame(rows)
    df.to_csv(TABLES / "table_triggers.csv", index=False)
    md = ["# Table. Hidden-risk parcels by FEMA flood-zone class, and the parcels an NRI trigger would add", "",
          f"Claims trigger: the tract has at least {thr:.1f} NFIP claims per 1,000 residential parcels (top quarter "
          "of tracts with at least 50 residential parcels). NRI: the tract's National Risk Index flood rating (higher "
          "of inland and coastal) is Very High; it is not part of the main definition. FEMA class by the parcel's "
          "interior point; all parcels are outside the SFHA. Tracts: tracts containing at least one such parcel.", ""]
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
          "1,017 tracts with at least 50 residential parcels; target: the tract meets the all-years claims trigger used "
          "on the map (255 tracts). The model's Harvey test, trained on the pre-2017 trigger, is reported separately. "
          "Spatial cross-validation (CV): 10 k-means clusters of tract centroids held out in 5 folds, repeated with 5 "
          "seeds (25 folds). Random stratified CV is shown only for comparison. AUC: area under the receiver operating "
          "characteristic curve. SD: standard deviation over folds.", ""]
    (TABLES / "table_model_auc.md").write_text("\n".join(md + md_table(df)) + "\n", encoding="utf-8")


SCRIPTS = [
    ("01_download.py, 01_download_acs.py", "Downloads every public source; records URL, time, size and SHA-256",
     "data/download_manifest.csv"),
    ("01_inspect_raw.py", "Inventory of the raw files and fields", "outputs/notes/phase1_inventory.md"),
    ("01_verify_inputs.py", "Checks the raw files against the manifest checksums (stops the web build if a source changed)", "-"),
    ("02_prepare.py", "Residential parcels, interior points, reprojection to EPSG:3081", "data/processed/"),
    ("03_classify.py", "FEMA flood-zone class of each parcel (interior point and area overlap)",
     "outputs/tables/phase3_*.csv"),
    ("04_join_risk.py", "Claims crosswalk to 2020 tracts; claims per 1,000 parcels; NRI ratings",
     "outputs/tables/phase4_*.csv"),
    ("common.py", "The hidden-risk rule (one implementation used by every step)", "-"),
    ("05_analysis.py", "Hidden-risk counts by FEMA class; where claims fall", "outputs/key_findings.json"),
    ("06_sensitivity.py, 06_sensitivity_grid.py", "One-parameter variants; 12-run grid",
     "outputs/tables/phase6_sensitivity.csv, sensitivity.csv"),
    ("06_validation_harvey.py", "Hurricane Harvey test: claims (incl. housing stock as of 2017, older claims only), "
     "Copernicus, USGS", "outputs/validation_summary.json"),
    ("06_policies.py", "Policies in force at landfall; claims per insured home", "outputs/tables/policies.csv"),
    ("06_buyouts.py", "HCFCD buyout lots matched to parcels", "outputs/buyouts_summary.json"),
    ("06_reservoirs.py", "Copernicus extent tested against the Addicks and Barker Harvey pools (Figure S3)",
     "outputs/reservoirs_summary.json"),
    ("06_renter_exposure.py", "Renter and owner households in hidden-risk tracts",
     "outputs/tables/table4_renter_exposure.csv"),
    ("07_figures.py, 07_figures_renters.py, 07_tables_paper.py", "Figures and tables", "outputs/figures/, outputs/tables/"),
    ("08_export.py, 08_tiles.sh", "Web export and PMTiles vector tiles", "web/data/"),
    ("09_ml_optional.py", "Model estimate with spatial cross-validation", "outputs/tables/phase9_*.csv"),
    ("09_ml_harvey.py", "Harvey test of the model estimate (trained on pre-2017 claims)", "outputs/ml_harvey_summary.json"),
    ("09_capture_curve.py", "Harvey capture curves: the flag's score against simple baselines (Figure 6, Table 5)",
     "outputs/capture_summary.json"),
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
