# Limitations

Draft limitations text for the paper. Numbers come from `outputs/notes/phase*.md`,
`outputs/notes/renter_exposure.md`, `outputs/notes/validation.md`, `outputs/sensitivity_summary.json` and `outputs/tables/phase10_facts.json` (written by `src/10_facts.py`).

## 1. Claims and risk ratings are tract-level, not parcel-level

The two signals behind the hidden-risk flag describe a **census tract**, not a home.

- **NFIP claims** are published with a block-group ID and coordinates rounded to 0.1° (about 11 km north-south), for privacy.
  They can only be placed in a tract, and this study aggregates them to 2020 tracts. A hidden-risk flag
  therefore means "this home is outside the FEMA 100-year floodplain in a neighbourhood with a heavy claims
  history". It does **not** mean that this home has flooded or will flood. Homes on high ground in a flagged
  tract are flagged too; low homes in an unflagged tract are not. This is an ecological measure and must not be
  read as a property-level finding.
- **Claims reflect insurance as well as flooding.** A claim requires an NFIP policy. Policy take-up is much lower
  outside the SFHA, where insurance is not required by lenders, so claims under-count flooding exactly where this
  study looks for hidden risk. Tracts with few policies can look safe. The rule's rate uses residential parcels, not
  policies, as the denominator, because policies are available only from 2009 while claims start in 1978. The
  Harvey test measures the effect of insurance take-up separately with the NFIP policies file (section 3).
- **The claims history is long and mixed.** Years of loss run from 1978 to 2026. Some claimed homes have since
  been elevated, bought out or rebuilt, and flood-control projects have changed some areas. The "since 2000"
  variant changes the hidden-risk count by only -1.4%. Buyouts are checked with the HCFCD buyout lots
  (`outputs/notes/buyouts.md`): almost all bought-out lots are now exempt and so are not residential parcels; only 21
  residential parcels match a lot, and removing them changes the hidden-risk count by 1. Elevation and other
  mitigation of individual homes cannot be checked with public data.
- **The crosswalk adds uncertainty.** The census vintage of the claims' `censusGeoid` is undocumented and the IDs
  mix 2010 and 2020 tracts. 49,721 claims with 2010 IDs were split over 2020 tracts by residential-parcel shares,
  and 921 claims (0.54%) could not be placed. Assignments of individual claims near changed tract boundaries may
  be wrong; county totals are not affected.
- **Small tracts.** Tracts with fewer than 50 residential parcels cannot meet the claims trigger, because a few
  claims would give an extreme rate. Varying this minimum (none, 25, 100) changes the hidden-risk count by
  -16.8% to +1.8%.

## 2. The National Risk Index is a national, tract-level model

Since December 2026 the NRI is not part of the main definition (claims trigger only); it is shown on the map for
information and tested as a sensitivity variant. The reasons:

- The NRI rates every census tract **relative to all US tracts**. 42.9% of Harris County tracts with residential
  parcels, holding 55.8% of residential parcels, rate *Relatively High* or above: the brief's original trigger would flag 55.2% of all
  residential parcels. Even a *Very High* trigger (73 tracts) would raise the count by 56.5% (12.9% to 26.4% of
  parcels across the sensitivity grid, against 4.4% to 19.6% with the claims trigger alone).
- The NRI is a **modelled** risk score (expected annual loss combined with social vulnerability and community
  resilience), not observed flooding. In Phase 9 the NRI inland flood score alone separated high-claims tracts
  from the rest only weakly (held-out AUC 0.566 ± 0.058, where 0.5 is chance), and adding it to the model did
  not improve it. Under claims OR *Very High*, 92,717 of 256,820 parcels (36.1%) would be flagged by the NRI
  alone, on modelled national risk rather than local loss history, and the Harvey ratio would fall from 3.30 to 3.11.
  Leaving the NRI out means the flag cannot point to tracts rated risky by a model but without a claims history;
  the map's optional NRI layer shows them.
- In NRI v1.20 the former *Riverine Flooding* hazard is called *Inland Flooding*; the brief's "riverine
  flooding" is implemented with the Inland Flooding fields.

## 3. What the Harvey validation shows and does not show

- The validation (Table 3, Figure 4, `outputs/notes/validation.md`) is **tract-level**: Harvey claims, like all
  claims, can be placed only in a tract. It shows that Harvey claims outside the SFHA were concentrated in tracts the
  pre-2017 flag would have marked (rate ratio 3.30), not that flagged homes flooded.
- **Insurance take-up affects both sides.** Tracts with many NFIP policies produce many claims before and during
  Harvey, which inflates the association. Measured with the NFIP policies file (`outputs/notes/policies.md`):
  outside the SFHA, flagged tracts had 1.8 times the take-up (282 vs 160 residential policies per 1,000 parcels at
  landfall), and the Harvey ratio falls from 3.30 per parcel to 1.92 per insured home (95% CI 1.53-2.37). About half
  of the signal is insurance; the rest is more flooding per insured home.
- **Today's maps; the 2017 housing stock.** Parcel classes and `floodZoneCurrent` use the current FIRMs (28.0% of
  residential parcels are on panels that took effect on or after 25 August 2017); restricting to tracts on pre-Harvey
  panels gives a ratio of 2.81. The test keeps parcels with HCAD `yr_impr` <= 2017 as the 2017 housing stock; that
  year can record a rebuild or major remodel, so some homes that stood in 2017 drop out, and demolished homes are not
  in the 2026 inventory at all. With today's parcels, including homes improved after Harvey, the ratio is 3.72.
- **The only independent flood extent is weak.** The Copernicus EMSR229 radar extent (100 m) misses most flooding
  between buildings and contains only 1.5% of residential parcels, 90.6% of them improved after 2017. On it the flag
  does not hold up (ratio 0.04), and among older homes the result is inconclusive. It does show a real gap: land in
  far west Harris County that flooded in Harvey had little earlier claims history, so a claims-history trigger could
  not flag it, and it has since been built on. A missing flag is not evidence of safety.
- **The USGS checks are partial.** The USGS inundation polygon, built from high-water marks, supports the flag
  (ratio 1.92, 95% CI 0.92-3.49) but covers only the San Jacinto basin in north Harris, where 17 tracts are flagged,
  so the interval is wide and includes 1: consistent in direction but inconclusive. It also uses a terrain model, as FEMA studies do. The high-water-mark
  check is county-wide (ratio 3.58 within 250 m) but marks are placed where flooding left evidence that could be
  surveyed, so it measures nearness to recorded flooding rather than flooding.
- Modeled Harvey depth grids were not used. The 3 m PRIMo hindcast for Harris County (doi:10.7280/D1NX1W) had its
  forecasts evaluated against FEMA damage claims (Schubert et al. 2022), so it is not fully independent of the claims record.

## 4. FEMA flood maps are old and incomplete

- The NFHL product used is dated 2026-05-17, but its 161 FIRM panels took effect between **2007-06-18 and
  2019-11-15**; 72 panels (44.7%) date from 2007 and 98 (60.9%) took effect before 2015. Much of the map is
  therefore older than recent major floods and much of the county's recent development.
- FEMA maps show riverine and coastal flooding from mapped sources. They do not show flooding from overwhelmed
  street drainage or ponding, a common cause of flooding outside mapped floodplains. In the claims data,
  53.7% of Harris County claims were on policies rated outside the SFHA.
- Parcels are classed by one interior point. The area-overlap check agrees on 99.65% of parcels, and
  counting any overlap with the SFHA as "inside" changes the hidden-risk count by -7.1%. A parcel's flood zone
  is not the same as the zone of the building on it, and is not an official determination (see 6).

## 5. Data and processing

- **Parcels.** HCAD outlines are approximate and not a survey. Residential status comes from the HCAD state
  class of linked accounts; parcels with mixed or mis-coded classes may be misclassified. One account with an
  implausible state class was treated as non-residential.
- **Development fallback.** During development the official FEMA product could not be downloaded from outside
  the US. All published results use the official product (fetched on a US runner, checksum in the manifest);
  an Esri redistribution was used only for development and is flagged in every output when used.
- **Renter extension.** ACS tenure counts are survey estimates for whole tracts with margins of error. 200 of
  1,115 tracts (35 of the 243 hidden-risk tracts) have unreliable renter-share estimates (coefficient of
  variation above 30%). The result says where renter households live relative to hidden-risk tracts, not that
  any renter is at risk.
- **Model estimate (Phase 9).** The model predicts a tract's past claims history, so it inherits every claims
  limitation above. Most of its skill comes from the FEMA map shares (SFHA share alone: AUC 0.757; full model
  0.762), and physical predictors alone reach 0.677. Its terrain measure is a straight-line "height above
  nearest stream", not a hydrologically conditioned HAND. It is shown on the map as an experimental estimate,
  off by default.

## 6. Not a substitute for an official flood determination

This is a research product. The map and the hidden-risk flag are **not** an official flood zone determination,
a flood insurance rating, or a substitute for professional advice. For a property decision, a buyer or renter
should check the current FEMA flood map (Flood Map Service Center), ask for an elevation certificate and the
seller's or landlord's flood disclosure, and get a flood-insurance quote. The web map states this in its About
dialog, the legend of the model layer, and the footer of every popup.
