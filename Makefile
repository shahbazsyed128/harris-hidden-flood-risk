# Reproducible pipeline. On Windows without GNU make use the equivalent: python tasks.py <target>
PYTHON ?= python
NFHL_FALLBACK ?= none

.PHONY: all setup download acs inspect prepare classify join analyze sensitivity renters figures webdata tiles web serve ml clean

all: download prepare analyze figures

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
	$(PYTHON) src/06_renter_exposure.py

sensitivity:
	$(PYTHON) src/06_sensitivity.py

renters:
	$(PYTHON) src/06_renter_exposure.py

figures:
	$(PYTHON) src/07_figures.py
	$(PYTHON) src/07_figures_renters.py

webdata:
	$(PYTHON) src/08_export.py

tiles: webdata
	bash src/08_tiles.sh

web: tiles
	@echo "Static site is in web/. Preview locally with: make serve"

serve:
	$(PYTHON) src/serve.py

ml:
	$(PYTHON) src/09_ml_optional.py

clean:
	rm -rf data/interim/* data/processed/* outputs/tables/* outputs/figures/*
