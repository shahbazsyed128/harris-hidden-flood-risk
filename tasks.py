"""Cross-platform task runner mirroring the Makefile (for Windows, where GNU make is not installed).

    python tasks.py download [--nfhl-fallback esri]
    python tasks.py acs | prepare | classify | join | analyze | sensitivity | validation | renters | figures | facts | webdata | tiles | serve | mldata | ml | policies | buyouts | reservoirs | all
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = sys.executable

TASKS: dict[str, list[list[str]]] = {
    "download": [[PY, "src/01_download.py"], [PY, "src/01_download_acs.py"], [PY, "src/01_inspect_raw.py"]],
    "acs": [[PY, "src/01_download_acs.py"]],
    "inspect": [[PY, "src/01_inspect_raw.py"]],
    "prepare": [[PY, "src/02_prepare.py"]],
    "classify": [[PY, "src/03_classify.py"]],
    "join": [[PY, "src/04_join_risk.py"]],
    "analyze": [[PY, "src/05_analysis.py"], [PY, "src/06_sensitivity.py"], [PY, "src/06_sensitivity_grid.py"],
                [PY, "src/06_validation_harvey.py"], [PY, "src/06_renter_exposure.py"]],
    "sensitivity": [[PY, "src/06_sensitivity.py"], [PY, "src/06_sensitivity_grid.py"]],
    "validation": [[PY, "src/06_validation_harvey.py"]],
    "renters": [[PY, "src/06_renter_exposure.py"]],
    "figures": [[PY, "src/07_figures.py"], [PY, "src/07_figures_renters.py"],
                [PY, "src/07_tables_paper.py"]],
    "webdata": [[PY, "src/08_export.py"]],
    "tiles": [["bash", "src/08_tiles.sh"]],  # needs tippecanoe (Linux/macOS); built in CI
    "serve": [[PY, "src/serve.py"]],
    "facts": [[PY, "src/10_facts.py"]],
    "mldata": [[PY, "src/01_download.py", "--only", "dem", "nhd", "nlcd"]],
    "ml": [[PY, "src/01_download.py", "--only", "dem", "nhd", "nlcd"], [PY, "src/09_ml_optional.py"],
           [PY, "src/09_ml_harvey.py"], [PY, "src/09_capture_curve.py"]],
    "policies": [[PY, "src/01_download.py", "--only", "nfip_policies"], [PY, "src/06_policies.py"]],
    "buyouts": [[PY, "src/01_download.py", "--only", "hcfcd_buyouts"], [PY, "src/06_buyouts.py"]],
    "reservoirs": [[PY, "src/01_download.py", "--only", "reservoirs"], [PY, "src/06_reservoirs.py"]],
}
TASKS["all"] = (TASKS["download"] + TASKS["prepare"] + TASKS["classify"] + TASKS["join"]
                + TASKS["analyze"] + TASKS["figures"] + TASKS["facts"])


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] not in TASKS:
        print(__doc__)
        print("tasks:", ", ".join(TASKS))
        return 2
    name, extra = sys.argv[1], sys.argv[2:]
    for i, cmd in enumerate(TASKS[name]):
        # extra CLI args go to the first command only (e.g. --nfhl-fallback esri for download)
        full = cmd + (extra if i == 0 else [])
        print("$", " ".join(full), flush=True)
        rc = subprocess.call(full, cwd=ROOT)
        if rc:
            return rc
    return 0


if __name__ == "__main__":
    sys.exit(main())
