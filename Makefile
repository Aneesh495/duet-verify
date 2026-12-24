SHELL := /bin/bash
export QT_QPA_PLATFORM := offscreen
export UV_PYTHON_DOWNLOADS := never
export UV_CACHE_DIR ?= $(CURDIR)/.uv-cache
export UV_LINK_MODE := hardlink
PY := .venv/bin/python
DUET := .venv/bin/duet
EVIDENCE ?= work/evidence.json
export DUET_REVISION ?= $(shell git rev-parse HEAD)

.PHONY: bootstrap demo desktop test acceptance verify release
bootstrap:
	uv sync --locked --python 3.13.11
demo:
	$(DUET) demo
desktop:
	env -u QT_QPA_PLATFORM $(DUET) desktop
test:
	.venv/bin/ruff check src tests
	.venv/bin/ruff format --check src tests
	$(PY) -m pytest -q
acceptance:
	mkdir -p "$(dir $(EVIDENCE))"
	$(DUET) acceptance "$(EVIDENCE)"
verify:
	$(DUET) check "$(EVIDENCE)"
release:
	$(PY) tools/release.py
