# Table. Harvey claims outside the SFHA captured by ranking tracts on each score

1,017 2020 tracts with at least 50 residential parcels; 1,089,337 residential parcels and 22,914 Harvey NFIP claims outside the SFHA (claims placed by their current flood zone and tract, as in Table 4). Captured: share of those claims in the top-ranked tracts holding 14.9% of the parcels, the share flagged by the pre-2017 claims trigger. Area: area under the capture curve (Figure 6); 0.5 for random order. Differences: the flag's score minus the other score (positive: the flag's score captures more); 95% intervals from a cluster bootstrap over tracts (2,000 resamples, the same resamples for every score). Source: `outputs/capture_summary.json` (src/09_capture_curve.py).

| Ranking score | Claims captured, % (95% CI) | Area under the curve (95% CI) | Difference in claims captured, points (95% CI) | Difference in area (95% CI) |
|---|---|---|---|---|
| Pre-2017 claims per 1,000 parcels (the flag's score) | 39.7 (34.1-45.5) | 0.720 (0.693-0.744) |  |  |
| Share of parcels in 500-year zone | 28.4 (21.9-34.0) | 0.607 (0.577-0.637) | 11.3 (4.9-19.3) | 0.113 (0.080-0.145) |
| Distance to nearest stream | 13.7 (10.8-17.7) | 0.515 (0.485-0.545) | 26.0 (18.6-33.0) | 0.204 (0.164-0.245) |
| NRI flood risk score | 22.7 (16.2-29.5) | 0.572 (0.533-0.610) | 17.0 (8.6-25.7) | 0.148 (0.102-0.196) |
| Model estimate (out-of-fold) | 23.3 (18.0-29.1) | 0.574 (0.531-0.610) | 16.3 (9.4-23.5) | 0.146 (0.112-0.184) |
| Random order (expected) | 14.9 | 0.500 |  |  |

