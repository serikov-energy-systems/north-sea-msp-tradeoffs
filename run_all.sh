#!/usr/bin/env bash
# From the downloads to the map with one command.
set -euo pipefail
cd "$(dirname "$0")"; export PYTHONPATH=src
bash scripts/01_download.sh
for s in 02_wind 03_grid 04_economy 05_mcda; do python scripts/$s.py; done
python scripts/06_plan.py      # about 40 minutes
python scripts/07_plan_map.py
