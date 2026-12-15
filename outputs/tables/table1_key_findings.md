# Table 1. Key findings

Source: `outputs/key_findings.json` (build 99ddcb4). Hidden-risk rule: `NOT (class_point == SFHA_100YR) AND (claims_all_per1k >= P75 of tracts with >= 50 res. parcels OR nri_flood_rating >= 'Very High')`.

| Measure | Value | Share | How computed |
|---|---|---|---|
| Residential parcels | 1,187,482 |  | Count of HCAD residential parcels (data/processed/parcels_risk.parquet). |
| Inside the FEMA 100-year floodplain (SFHA) | 97,259 | 8.2% of residential parcels | Parcels whose interior point falls in FLD_ZONE A, AE, AH, AO, AR, A99, V or VE (class_point == SFHA_100YR). |
| In the 500-year (0.2% annual chance) zone | 147,874 | 12.4% of residential parcels | Parcels with class_point == ZONE_500YR (interior point in a 0.2% annual chance flood area). |
| Hidden-risk parcels | 256,821 | 23.6% of residential parcels outside the SFHA | Parcels outside the SFHA meeting the rule above (256,821 of 1,090,223 outside the SFHA). |
| NFIP claims in tracts where most homes are outside the SFHA | 77.7% |  | Claims allocated to 2020 tracts in which more than 50% of residential parcels are outside the SFHA (132,804 claims in 1,014 tracts), divided by all 170,862 Harris County NFIP claims (78.15% of the 169,941 claims that could be assigned to a tract). |
| Tracts meeting the claims threshold | 255 |  | Tracts with at least 50 residential parcels and 203.4 or more NFIP claims per 1,000 residential parcels (all years). |
| Tracts meeting the NRI threshold | 73 |  | Tracts whose NRI flood rating (higher of Inland and Coastal) is 'Very High' or above. |

