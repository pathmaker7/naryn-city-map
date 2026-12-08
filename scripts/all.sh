#!/bin/sh
# Full clean rebuild: download sources, vendor web assets, extract, audit, test.
set -eu
cd "$(dirname "$0")/.."
scripts/fetch.sh
scripts/vendor.sh
uv sync
uv run playwright install chromium
uv run python scripts/build.py
uv run python scripts/audit.py
uv run python scripts/benchmark.py
uv run python scripts/fieldwork.py
uv run pytest -q
