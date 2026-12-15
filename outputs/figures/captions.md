# Figure captions

**Figure 1.** Residential parcels in Harris County, Texas, (a) inside the FEMA 100-year floodplain (Special Flood Hazard Area, SFHA) and (b) outside the SFHA but classified as hidden-risk: located in a census tract whose NFIP claims per 1,000 residential parcels are in the top quartile (among tracts with at least 50 residential parcels) or whose FEMA National Risk Index flood rating is 'Very High'. Parcels (interior points) are aggregated to hexagons 1 km across (~0.87 km²); both panels share one colour scale (capped at the 99th percentile of hexagon counts, 527 parcels). (c) Parcel-level detail for northeast Houston (box c in a and b; 73,938 residential parcels, each drawn at its interior point). Projection EPSG:3081.

**Figure 2.** Residential parcels by FEMA flood-zone class (interior-point method). Bars outside the SFHA are split into hidden-risk parcels and parcels not flagged. Hidden-risk: 256,821 parcels.

**Figure 3.** Architecture of the reproducible pipeline and the open web map: public data are downloaded with checksums, processed in Python (GeoParquet, EPSG:3081), summarised for the paper and exported to vector tiles (PMTiles) served from object storage to a static MapLibre GL JS site.

**Figure 4.** Hurricane Harvey validation. The hidden-risk flag was rebuilt from NFIP claims before 2017 only and compared with the claims tagged "Hurricane Harvey". (a) Harvey claims per 1,000 residential parcels inside the SFHA, in the hidden-risk group and outside the SFHA without the flag (claims placed by their current flood zone and 2020 tract). (b) Rate ratio, hidden-risk vs not flagged, for the primary classification (3.72) and robustness variants; grey: the all-years trigger used on the map, which includes Harvey (circular, for reference). Whiskers: 95% intervals from a cluster bootstrap over tracts.

