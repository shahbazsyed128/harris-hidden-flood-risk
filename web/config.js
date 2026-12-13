// Site configuration. The GitHub Actions workflow overwrites this file at deploy time so that `pmtiles`
// points to the tiles file in Cloudflare R2. For a local preview, put flood.pmtiles in web/data/.
window.FLOOD_CONFIG = {
  pmtiles: "data/flood.pmtiles",
  tracts: "data/tracts.json",
  meta: "data/meta.json",
  basemapStyle: "https://tiles.openfreemap.org/styles/positron",
  geocoder: "https://photon.komoot.io/api/",
};
