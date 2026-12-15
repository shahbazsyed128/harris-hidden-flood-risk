# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).
The version number lives in [`VERSION`](VERSION). The build writes it into `web/data/meta.json`, and the web map
shows it next to the build ID (git commit).

## [Unreleased]
Planned before the v1.0.0 release and Zenodo archive: key-findings panel, header layout, legend and layer
defaults, popup checks, extended sensitivity analysis, Hurricane Harvey validation, paper figures and tables,
performance and accessibility notes, and updated methods and limitations.

## [1.0.0] - not yet tagged
Version 1.0.0 is set in the files. The git tag and GitHub release (which trigger the Zenodo DOI) will be created
once the items under *Unreleased* are done.

### Added
- Author, ORCID and contact details, plus a "How to cite" block (map and code, with version and build ID) in the
  web map's About dialog and in the README.
- `CITATION.cff`, `.zenodo.json`, `CHANGELOG.md` and a `VERSION` file. The build adds `version` to `meta.json`.
- A "Required attribution" section in `DATA_SOURCES.md`.

### Changed
- The `LICENSE` copyright holder is now Shahbaz Ali Syed (MIT license, unchanged).
- The web map's About dialog shows the build ID and date, and names the FEMA NFHL source used
  ("FEMA MSC NFHL_48201C (official)").

## Development history before versioning
These are the development phases as committed to `main`, all dated 2026-12-13 to 2026-12-15.

- Phase 1 (`1e62cc6`): repository setup, reproducible downloads with checksums, inventory of the raw data.
- Phase 2 (`bfe2444`): analysis layers prepared in EPSG:3081.
- Phase 3 (`dd02d94`): residential parcels classified by FEMA flood zone.
- Phase 4 (`0d105c2`): tract claims history and NRI ratings joined to parcels.
- Phase 5 (`aa987a5`): core hidden-risk analysis.
- Phase 6 (`f0e5096`): sensitivity analysis of the hidden-risk count.
- Phase 7 (`5fa2b1f`): figures, tables and the main hidden-risk definition.
- Phase 8 (`a3e1ae2`, `a4cdb6c`, `d23caab`, `7db113a`): web export, PMTiles build, MapLibre web map, deployment
  workflow, local preview server, tile statistics, and a backup copy of the tiles on GitHub Pages.
- `2fd0a65`: Phases 2–7 re-run with the official FEMA NFHL (NFHL_48201C), replacing the development fallback.
