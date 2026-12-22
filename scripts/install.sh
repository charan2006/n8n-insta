#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/manage.py init
docker compose build
docker compose up -d purffle
bash scripts/import-workflows.sh
curl -fsS --retry 20 --retry-delay 1 --retry-all-errors --max-time 5 \
  -o /dev/null http://127.0.0.1:5678/form/reel-factory
echo 'Form: http://127.0.0.1:5678/form/reel-factory'
echo 'Next: complete SETUP.md and run python3 scripts/manage.py doctor'
