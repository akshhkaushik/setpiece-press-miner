PYTHON ?= .venv/bin/python
RUFF := .venv/bin/ruff

.PHONY: setup sources-plan fetch-sources data features mine validate report history web portfolio reproduce dash test lint all
setup:
	python3 -m venv .venv
	$(PYTHON) -m pip install -r requirements.lock
	$(PYTHON) -m pip install --no-deps --no-build-isolation -e .
sources-plan:
	$(PYTHON) scripts/fetch_sources.py
fetch-sources:
	$(PYTHON) scripts/fetch_sources.py --download
data:
	$(PYTHON) scripts/import_archive.py
	$(PYTHON) scripts/coverage_report.py
test:
	$(PYTHON) -m pytest
lint:
	$(RUFF) check .
	$(RUFF) format --check .
features:
	$(PYTHON) scripts/stage2_extract.py
	$(PYTHON) scripts/render_zones.py
mine:
	$(PYTHON) scripts/stage3_mine.py
	$(PYTHON) scripts/stage4_mine.py
report:
	$(PYTHON) scripts/stage5_present.py
history:
	$(PYTHON) scripts/season_web.py
validate:
	$(PYTHON) scripts/stage6_validate.py
web:
	$(PYTHON) scripts/club_web.py
	$(PYTHON) scripts/season_web.py
portfolio:
	$(PYTHON) scripts/portfolio.py
reproduce:
	$(PYTHON) scripts/reproduce.py $(REPRO_ARGS)
dash:
	$(PYTHON) -m streamlit run src/spm/dash/app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
all:
	$(PYTHON) scripts/check_environment.py
	$(MAKE) data
	$(MAKE) features
	$(MAKE) mine
	$(MAKE) validate
	$(MAKE) report
	$(MAKE) web
	$(MAKE) portfolio
	$(MAKE) test lint
