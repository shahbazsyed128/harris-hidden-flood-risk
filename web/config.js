// Site configuration. At deploy time the GitHub Actions workflow sets `pmtiles` to the tiles file in
// Cloudflare R2 and `pmtilesFallback` to a backup copy on GitHub Pages (used when R2 cannot be reached;
// only while the file is under GitHub Pages' 100 MB file limit). For a local preview, put flood.pmtiles
// in web/data/.
window.FLOOD_CONFIG = {
  pmtiles: "data/flood.pmtiles",
  pmtilesFallback: null,
  tracts: "data/tracts.json",
  meta: "data/meta.json",
  keyFindings: "data/key_findings.json",
  sensitivity: "data/sensitivity_summary.json",
  renterExposure: "data/renter_exposure.json",
  basemapStyle: "https://tiles.openfreemap.org/styles/positron",
  geocoder: "https://photon.komoot.io/api/",
};
