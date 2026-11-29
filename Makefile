PYTHON ?= .venv/bin/python
RUFF := .venv/bin/ruff

.PHONY: setup data features mine report history dash test lint all
setup:
	python3 -m venv .venv
	$(PYTHON) -m pip install -r requirements.lock
	$(PYTHON) -m pip install --no-deps --no-build-isolation -e .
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
dash:
	$(PYTHON) -m streamlit run src/spm/dash/app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
all:
	@echo "Full reproducibility and stability validation remains Stage 6 work."
	@exit 2
