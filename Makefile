PYTHON ?= .venv/bin/python
RUFF := .venv/bin/ruff

.PHONY: setup data features mine report dash test lint all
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
features mine report dash all:
	@echo "$@ is gated: Stage 1 only; obtain approval for subsequent stages."
	@exit 2
