# Figure captions

**Figure 1.** Residential parcels in Harris County, Texas, (a) inside the FEMA 100-year floodplain (Special Flood Hazard Area, SFHA) and (b) outside the SFHA but classified as hidden-risk: located in a census tract whose NFIP claims per 1,000 residential parcels are in the top quartile (among tracts with at least 50 residential parcels) or whose FEMA National Risk Index flood rating is 'Very High'. Parcels (interior points) are aggregated to hexagons 1 km across (~0.87 km²); both panels share one colour scale (capped at the 99th percentile of hexagon counts, 527 parcels). Projection EPSG:3081. Provisional: FEMA zones from a development copy of the NFHL.

**Figure 2.** Residential parcels by FEMA flood-zone class (interior-point method). Bars outside the SFHA are split into hidden-risk parcels and parcels not flagged. Hidden-risk: 254,389 parcels. Provisional: FEMA zones from a development copy of the NFHL.

**Figure 3.** Architecture of the reproducible pipeline and the open web map: public data are downloaded with checksums, processed in Python (GeoParquet, EPSG:3081), summarised for the paper and exported to vector tiles (PMTiles) served from object storage to a static MapLibre GL JS site.

