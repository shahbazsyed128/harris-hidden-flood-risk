# Table 2. Sensitivity of the hidden-risk count (12-run grid)

Every combination of claims threshold, NRI threshold and SFHA test; all else as in the main definition. Source: `outputs/tables/sensitivity.csv` (src/06_sensitivity_grid.py). One-parameter variants: Table S1.

| Claims threshold | NRI threshold | SFHA test | Hidden-risk parcels | % of residential | % of non-SFHA | Change vs main (%) | Agreement with main (Jaccard) | Claims threshold (per 1,000) | Tracts: claims trigger | Tracts: NRI trigger |
|---|---|---|---|---|---|---|---|---|---|---|
| top tercile (P66.7) | Very High only | interior point | 314,036 | 26.4 | 28.8 | 22.3 | 0.82 | 158.6 | 339 | 73 |
| top tercile (P66.7) | Very High only | >= 50% area overlap | 313,702 | 26.4 | 28.8 | 22.1 | 0.81 | 158.6 | 339 | 73 |
| top tercile (P66.7) | Relatively High and above | interior point | 684,852 | 57.7 | 62.8 | 166.7 | 0.38 | 158.6 | 339 | 476 |
| top tercile (P66.7) | Relatively High and above | >= 50% area overlap | 684,415 | 57.6 | 62.8 | 166.5 | 0.37 | 158.6 | 339 | 476 |
| top quarter (P75) (main) | Very High only | interior point | 256,821 | 21.6 | 23.6 | 0.0 | 1.00 | 203.4 | 255 | 73 |
| top quarter (P75) | Very High only | >= 50% area overlap | 256,552 | 21.6 | 23.5 | -0.1 | 1.00 | 203.4 | 255 | 73 |
| top quarter (P75) | Relatively High and above | interior point | 655,719 | 55.2 | 60.1 | 155.3 | 0.39 | 203.4 | 255 | 476 |
| top quarter (P75) | Relatively High and above | >= 50% area overlap | 655,304 | 55.2 | 60.1 | 155.2 | 0.39 | 203.4 | 255 | 476 |
| top decile (P90) | Very High only | interior point | 153,786 | 13.0 | 14.1 | -40.1 | 0.60 | 453.3 | 102 | 73 |
| top decile (P90) | Very High only | >= 50% area overlap | 153,601 | 12.9 | 14.1 | -40.2 | 0.60 | 453.3 | 102 | 73 |
| top decile (P90) | Relatively High and above | interior point | 612,251 | 51.6 | 56.2 | 138.4 | 0.33 | 453.3 | 102 | 476 |
| top decile (P90) | Relatively High and above | >= 50% area overlap | 611,849 | 51.5 | 56.1 | 138.2 | 0.32 | 453.3 | 102 | 476 |

