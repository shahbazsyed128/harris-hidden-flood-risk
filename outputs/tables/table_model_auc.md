# Table. Held-out performance of the model estimate

1,017 tracts with at least 50 residential parcels; target: the tract meets the all-years claims trigger used on the map (255 tracts). The model's Harvey test, trained on the pre-2017 trigger, is reported separately. Spatial cross-validation (CV): 10 k-means clusters of tract centroids held out in 5 folds, repeated with 5 seeds (25 folds). Random stratified CV is shown only for comparison. AUC: area under the receiver operating characteristic curve. SD: standard deviation over folds.

| Model | AUC, spatial CV (mean ± SD) | Brier score, spatial CV | AUC, random CV |
|---|---|---|---|
| Random forest, set A (physical + FEMA zone shares) | 0.762 ± 0.075 | 0.151 | 0.791 |
| Random forest, set B (set A + NRI scores) | 0.759 ± 0.076 | 0.152 | 0.792 |
| Random forest, set P (physical predictors) | 0.677 ± 0.080 | 0.175 | 0.710 |
| Logistic regression, set A (physical + FEMA zone shares) | 0.760 ± 0.064 | 0.155 | 0.772 |
| Logistic regression, set B (set A + NRI scores) | 0.755 ± 0.068 | 0.157 | 0.772 |
| Logistic regression, set P (physical predictors) | 0.641 ± 0.066 | 0.181 | 0.671 |
| SFHA share alone | 0.757 ± 0.060 |  | 0.745 |
| NRI inland score alone | 0.566 ± 0.058 |  | 0.580 |
