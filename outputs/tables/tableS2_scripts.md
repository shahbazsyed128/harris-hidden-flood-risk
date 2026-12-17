# Table. Scripts and outputs

All scripts are in the code archive (https://doi.org/10.5281/zenodo.25237213). `make all` (or `python tasks.py all` on Windows) runs them in order; a GitHub Actions workflow rebuilds the web map.

| Script (src/) | What it does | Main output |
|---|---|---|
| 01_download.py, 01_download_acs.py | Downloads every public source; records URL, time, size and SHA-256 | data/download_manifest.csv |
| 01_inspect_raw.py | Inventory of the raw files and fields | outputs/notes/phase1_inventory.md |
| 01_verify_inputs.py | Checks the raw files against the manifest checksums (stops the web build if a source changed) | - |
| 02_prepare.py | Residential parcels, interior points, reprojection to EPSG:3081 | data/processed/ |
| 03_classify.py | FEMA flood-zone class of each parcel (interior point and area overlap) | outputs/tables/phase3_*.csv |
| 04_join_risk.py | Claims crosswalk to 2020 tracts; claims per 1,000 parcels; NRI ratings | outputs/tables/phase4_*.csv |
| common.py | The hidden-risk rule (one implementation used by every step) | - |
| 05_analysis.py | Hidden-risk counts by FEMA class; where claims fall | outputs/key_findings.json |
| 06_sensitivity.py, 06_sensitivity_grid.py | One-parameter variants; 12-run grid | outputs/tables/phase6_sensitivity.csv, sensitivity.csv |
| 06_validation_harvey.py | Hurricane Harvey test: claims (incl. housing stock as of 2017, older claims only), Copernicus, USGS | outputs/validation_summary.json |
| 06_policies.py | Policies in force at landfall; claims per insured home | outputs/tables/policies.csv |
| 06_buyouts.py | HCFCD buyout lots matched to parcels | outputs/buyouts_summary.json |
| 06_reservoirs.py | Copernicus extent tested against the Addicks and Barker Harvey pools (Figure S3) | outputs/reservoirs_summary.json |
| 06_renter_exposure.py | Renter and owner households in hidden-risk tracts | outputs/tables/table4_renter_exposure.csv |
| 07_figures.py, 07_figures_renters.py, 07_tables_paper.py | Figures and tables | outputs/figures/, outputs/tables/ |
| 08_export.py, 08_tiles.sh | Web export and PMTiles vector tiles | web/data/ |
| 09_ml_optional.py | Model estimate with spatial cross-validation | outputs/tables/phase9_*.csv |
| 09_ml_harvey.py | Harvey test of the model estimate (trained on pre-2017 claims) | outputs/ml_harvey_summary.json |
| 09_capture_curve.py | Harvey capture curves: the flag's score against simple baselines (Figure 6, Table 5) | outputs/capture_summary.json |
| 10_facts.py | Facts quoted in the limitations | outputs/tables/phase10_facts.json |
