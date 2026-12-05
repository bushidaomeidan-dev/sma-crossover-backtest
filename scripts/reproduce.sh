#!/usr/bin/env bash
# Download is optional. The committed CSV files reproduce the published report.
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ ! -d .venv ]]; then
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest backtest.test_engine
if [[ "${1:-}" == "--download" ]]; then
  python -m backtest.download
fi
python -m backtest.run
echo "Wrote public/backtest.json"
