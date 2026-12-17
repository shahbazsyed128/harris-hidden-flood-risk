# Table 2. Sensitivity of the hidden-risk count (12-run grid)

Every combination of claims threshold, NRI trigger (none in the main definition, or OR NRI Very High, the alternative definition) and SFHA test; all else as in the main definition. Source: `outputs/tables/sensitivity.csv` (src/06_sensitivity_grid.py). One-parameter variants: Table S1.

| Claims threshold | NRI trigger | SFHA test | Hidden-risk parcels | % of residential | % of non-SFHA | Change vs main (%) | Agreement with main (Jaccard) | Claims threshold (per 1,000) | Tracts: claims trigger | Tracts: NRI trigger |
|---|---|---|---|---|---|---|---|---|---|---|
| top tercile (P66.7) | none (claims only) | interior point | 232,458 | 19.6 | 21.3 | 41.7 | 0.71 | 158.6 | 339 | 0 |
| top tercile (P66.7) | none (claims only) | >= 50% area overlap | 232,119 | 19.5 | 21.3 | 41.4 | 0.70 | 158.6 | 339 | 0 |
| top tercile (P66.7) | OR NRI Very High | interior point | 314,035 | 26.4 | 28.8 | 91.4 | 0.52 | 158.6 | 339 | 73 |
| top tercile (P66.7) | OR NRI Very High | >= 50% area overlap | 313,701 | 26.4 | 28.8 | 91.2 | 0.52 | 158.6 | 339 | 73 |
| top quarter (P75) (main) | none (claims only) | interior point | 164,103 | 13.8 | 15.1 | 0.0 | 1.00 | 203.4 | 255 | 0 |
| top quarter (P75) | none (claims only) | >= 50% area overlap | 163,839 | 13.8 | 15.0 | -0.2 | 0.99 | 203.4 | 255 | 0 |
| top quarter (P75) | OR NRI Very High | interior point | 256,820 | 21.6 | 23.6 | 56.5 | 0.64 | 203.4 | 255 | 73 |
| top quarter (P75) | OR NRI Very High | >= 50% area overlap | 256,551 | 21.6 | 23.5 | 56.3 | 0.64 | 203.4 | 255 | 73 |
| top decile (P90) | none (claims only) | interior point | 52,129 | 4.4 | 4.8 | -68.2 | 0.32 | 453.3 | 102 | 0 |
| top decile (P90) | none (claims only) | >= 50% area overlap | 51,959 | 4.4 | 4.8 | -68.3 | 0.32 | 453.3 | 102 | 0 |
| top decile (P90) | OR NRI Very High | interior point | 153,784 | 13.0 | 14.1 | -6.3 | 0.24 | 453.3 | 102 | 73 |
| top decile (P90) | OR NRI Very High | >= 50% area overlap | 153,599 | 12.9 | 14.1 | -6.4 | 0.24 | 453.3 | 102 | 73 |

