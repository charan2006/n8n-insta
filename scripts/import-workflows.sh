#!/usr/bin/env bash
# Import offline: no second n8n process writing to the database during import.
set -euo pipefail
cd "$(dirname "$0")/.."
compose=(docker compose)
if [[ "${1:-}" == "--mock" ]]; then
  compose+=(-p reel-factory-test -f docker-compose.yml -f docker-compose.mock.yml)
elif [[ -d data/state/reel.lock ]]; then
  echo "A reel is in progress. Wait until it finishes." >&2
  exit 1
fi
"${compose[@]}" stop n8n
"${compose[@]}" run --rm --no-deps -T --entrypoint sh n8n -ec '
  n8n import:workflow --separate --input=/workflows/
  n8n publish:workflow --id=rfErrorWf0000001
  n8n publish:workflow --id=rfMainWf00000001
'
"${compose[@]}" up -d --no-deps n8n
