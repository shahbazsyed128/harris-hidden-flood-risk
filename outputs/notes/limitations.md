# Limitations

Draft limitations text for the paper. Numbers come from `outputs/notes/phase*.md`,
`outputs/notes/renter_exposure.md`, `outputs/notes/validation.md`, `outputs/notes/policies.md`,
`outputs/notes/buyouts.md`, `outputs/sensitivity_summary.json` and `outputs/tables/phase10_facts.json`. Shortened on
16 December 2026 to fit the paper's length; points that the discussion already makes are not repeated.

## 1. The flag describes tracts, not homes

NFIP claims are published only with a block-group ID and coordinates rounded to 0.1°, so they can be placed only in
a tract. A flag therefore means "outside the FEMA 100-year floodplain, in a neighbourhood with a heavy claims history
or a *Very High* NRI rating". It does not mean the home has flooded or will flood. Homes on high ground in a flagged
tract are flagged, and low homes in an unflagged tract are not. This is an ecological measure.

The claims assignment adds further uncertainty:

- **Crosswalk.** The census vintage of the claims' block-group IDs is undocumented. 49,721 claims with 2010 IDs were
  split over 2020 tracts by residential-parcel shares, and 921 claims (0.54%) could not be placed.
- **Small tracts.** Tracts with fewer than 50 residential parcels cannot meet the claims trigger. Varying this minimum
  changes the count by -9.8% to +1.1%.

## 2. Claims measure insurance as well as flooding

A claim requires a policy, and take-up is low outside the SFHA, so claims under-count flooding exactly where this
study looks. Tracts with few policies can look safe. The rule divides by residential parcels because policy records
start only in 2009, while claims start in 1978.

The record also spans nearly fifty years (1978-2026). Some claimed homes have since been elevated, rebuilt or bought
out:

- **Claims since 2000 only.** This variant changes the count by -2.7%.
- **Buyouts.** Almost all bought-out lots are now exempt land and not residential parcels. Removing the 21 that
  match changes the count by one.
- **Elevation of individual homes.** This cannot be checked with public data.

## 3. The Harvey test

The test is tract-level and is affected by insurance take-up (Section 4.3). It uses today's flood maps and today's
parcels: 28.0% of residential parcels are on FIRM panels that took effect after Harvey, and homes built since 2017 are
in the denominators. Restricting the test to tracts on pre-Harvey panels gives a ratio of 3.02. None of the
independent flood extents is complete:

- **Copernicus radar extent.** It misses most urban flooding.
- **USGS inundation polygon.** It covers only the San Jacinto basin, where 16 tracts are flagged, so its interval
  nearly reaches 1.
- **High-water marks.** They are placed where flooding left surveyable evidence, not at random.
- **FEMA 3 m depth grid.** It is no longer on FEMA's host.
- **PRIMo hindcast.** It was calibrated against NFIP claims, so using it here would be circular.

## 4. The National Risk Index

The NRI is a national, modelled score. Its ratings are relative to all US tracts, so the threshold had to be set at
*Very High*. At *Relatively High* or above, 55.2% of all residential parcels would be flagged. Its inland flood score
barely separates high-claims tracts (AUC 0.566), yet 36.1% of flagged parcels are flagged by the NRI alone. Those flags
rest on a different kind of evidence from the claims flags, and the map's popups say which trigger applies. In NRI
v1.20, *Riverine Flooding* is called *Inland Flooding*.

## 5. Maps and parcels

- **FEMA maps.** The effective panels date from 2007 to 2019, and they map riverine and coastal sources, not
  drainage flooding.
- **Parcel placement.** Parcels are classed by one interior point, which agrees with the area-overlap test for 99.65%
  of parcels. A parcel's zone is not the zone of the building on it.
- **Parcel data.** HCAD outlines are approximate. Residential status comes from the state class of linked accounts,
  so mixed or mis-coded parcels may be misclassified.
- **Renter data.** ACS tenure counts are survey estimates; 48 of the 283 hidden-risk tracts have unreliable renter
  shares.
- **Model.** The model predicts past claims and inherits their limits. Its terrain measure is a straight-line height
  above the nearest stream, not a hydrologically conditioned HAND.

## 6. Not an official flood determination

The map and the flag are not an official flood zone determination, an insurance rating or professional advice. Before
buying or renting, check the current FEMA flood map, ask for an elevation certificate and the seller's or landlord's
flood disclosure, and get an insurance quote. The web map says this in its About dialog, the model legend and every
popup.
