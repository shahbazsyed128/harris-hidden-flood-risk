# Reproducible pipeline. On Windows without GNU make use the equivalent: python tasks.py <target>
PYTHON ?= python
NFHL_FALLBACK ?= none

.PHONY: all setup download acs inspect prepare classify join analyze sensitivity validation renters figures facts webdata tiles web serve mldata ml policies buyouts reservoirs clean

all: download prepare analyze figures facts

setup:
	$(PYTHON) -m pip install -r requirements.lock

download:
	$(PYTHON) src/01_download.py --nfhl-fallback $(NFHL_FALLBACK)
	$(PYTHON) src/01_download_acs.py
	$(PYTHON) src/01_inspect_raw.py

acs:
	$(PYTHON) src/01_download_acs.py

inspect:
	$(PYTHON) src/01_inspect_raw.py

prepare:
	$(PYTHON) src/02_prepare.py

classify: prepare
	$(PYTHON) src/03_classify.py

join:
	$(PYTHON) src/04_join_risk.py

analyze: classify join
	$(PYTHON) src/05_analysis.py
	$(PYTHON) src/06_sensitivity.py
	$(PYTHON) src/06_sensitivity_grid.py
	$(PYTHON) src/06_validation_harvey.py
	$(PYTHON) src/06_renter_exposure.py

sensitivity:
	$(PYTHON) src/06_sensitivity.py
	$(PYTHON) src/06_sensitivity_grid.py

validation:
	$(PYTHON) src/06_validation_harvey.py

renters:
	$(PYTHON) src/06_renter_exposure.py

figures:
	$(PYTHON) src/07_figures.py
	$(PYTHON) src/07_figures_renters.py
	$(PYTHON) src/07_tables_paper.py

facts:
	$(PYTHON) src/10_facts.py

webdata:
	$(PYTHON) src/08_export.py

tiles: webdata
	bash src/08_tiles.sh

web: tiles
	@echo "Static site is in web/. Preview locally with: make serve"

serve:
	$(PYTHON) src/serve.py

mldata:
	$(PYTHON) src/01_download.py --only dem nhd nlcd

ml: mldata
	$(PYTHON) src/09_ml_optional.py
	$(PYTHON) src/09_ml_harvey.py
	$(PYTHON) src/09_capture_curve.py

policies:
	$(PYTHON) src/01_download.py --only nfip_policies
	$(PYTHON) src/06_policies.py

buyouts:
	$(PYTHON) src/01_download.py --only hcfcd_buyouts
	$(PYTHON) src/06_buyouts.py

reservoirs:
	$(PYTHON) src/01_download.py --only reservoirs
	$(PYTHON) src/06_reservoirs.py

clean:
	rm -rf data/interim/* data/processed/* outputs/tables/* outputs/figures/*
