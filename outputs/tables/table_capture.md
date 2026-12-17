# Table. Harvey claims outside the SFHA captured by ranking tracts on each score

1,010 2020 tracts with at least 50 residential parcels improved by 2017; 954,996 such parcels and 22,896 Harvey NFIP claims outside the SFHA (claims placed by their current flood zone and tract, as in Table 4). Captured: share of those claims in the top-ranked tracts holding 16.1% of the parcels, the share flagged by the pre-2017 claims trigger. Area: area under the capture curve (Figure 6); 0.5 for random order. Differences: the flag's score minus the other score (positive: the flag's score captures more); 95% intervals from a cluster bootstrap over tracts (2,000 resamples, the same resamples for every score). Source: `outputs/capture_summary.json` (src/09_capture_curve.py).

| Ranking score | Claims captured, % (95% CI) | Area under the curve (95% CI) | Difference in claims captured, points (95% CI) | Difference in area (95% CI) |
|---|---|---|---|---|
| Pre-2017 claims per 1,000 parcels (the flag's score) | 39.0 (33.6-44.6) | 0.703 (0.676-0.728) |  |  |
| Share of parcels in 500-year zone | 29.8 (22.8-34.7) | 0.607 (0.577-0.634) | 9.2 (4.1-17.8) | 0.096 (0.063-0.129) |
| Distance to nearest stream | 13.6 (10.9-18.0) | 0.514 (0.485-0.544) | 25.4 (17.8-32.1) | 0.189 (0.149-0.229) |
| NRI flood risk score | 24.8 (19.1-31.5) | 0.581 (0.543-0.616) | 14.2 (6.0-21.6) | 0.122 (0.080-0.168) |
| Model estimate (out-of-fold) | 25.0 (18.4-30.2) | 0.574 (0.535-0.609) | 14.0 (8.5-22.1) | 0.129 (0.093-0.165) |
| Random order (expected) | 16.1 | 0.500 |  |  |

