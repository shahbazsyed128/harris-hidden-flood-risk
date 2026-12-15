# Table 2. Sensitivity of the hidden-risk count (12-run grid)

Every combination of claims threshold, NRI threshold and SFHA test; all else as in the main definition. Source: `outputs/tables/sensitivity.csv` (src/06_sensitivity_grid.py). One-parameter variants: Table S1.

| Claims threshold | NRI threshold | SFHA test | Hidden-risk parcels | % of residential | % of non-SFHA | Change vs main (%) | Agreement with main (Jaccard) | Claims threshold (per 1,000) | Tracts: claims trigger | Tracts: NRI trigger |
|---|---|---|---|---|---|---|---|---|---|---|
| top tercile (P66.7) | Very High only | interior point | 314,036 | 26.40 | 28.80 | 22.30 | 0.82 | 158.60 | 339 | 73 |
| top tercile (P66.7) | Very High only | >= 50% area overlap | 313,702 | 26.40 | 28.80 | 22.10 | 0.81 | 158.60 | 339 | 73 |
| top tercile (P66.7) | Relatively High and above | interior point | 684,852 | 57.70 | 62.80 | 166.70 | 0.38 | 158.60 | 339 | 476 |
| top tercile (P66.7) | Relatively High and above | >= 50% area overlap | 684,415 | 57.60 | 62.80 | 166.50 | 0.37 | 158.60 | 339 | 476 |
| top quarter (P75) (main) | Very High only | interior point | 256,821 | 21.60 | 23.60 | 0.00 | 1.00 | 203.40 | 255 | 73 |
| top quarter (P75) | Very High only | >= 50% area overlap | 256,552 | 21.60 | 23.50 | -0.10 | 1.00 | 203.40 | 255 | 73 |
| top quarter (P75) | Relatively High and above | interior point | 655,719 | 55.20 | 60.10 | 155.30 | 0.39 | 203.40 | 255 | 476 |
| top quarter (P75) | Relatively High and above | >= 50% area overlap | 655,304 | 55.20 | 60.10 | 155.20 | 0.39 | 203.40 | 255 | 476 |
| top decile (P90) | Very High only | interior point | 153,786 | 13.00 | 14.10 | -40.10 | 0.60 | 453.30 | 102 | 73 |
| top decile (P90) | Very High only | >= 50% area overlap | 153,601 | 12.90 | 14.10 | -40.20 | 0.60 | 453.30 | 102 | 73 |
| top decile (P90) | Relatively High and above | interior point | 612,251 | 51.60 | 56.20 | 138.40 | 0.33 | 453.30 | 102 | 476 |
| top decile (P90) | Relatively High and above | >= 50% area overlap | 611,849 | 51.50 | 56.10 | 138.20 | 0.32 | 453.30 | 102 | 476 |

