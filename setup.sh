#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
[[ -f config.toml ]] || cp config.example.toml config.toml
echo "Ready. Run .venv/bin/python run.py"
