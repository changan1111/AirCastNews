#!/bin/bash
# mac/license_mac.sh                 prints "activated" or this Mac's Client ID
# mac/license_mac.sh activate KEY    activates
cd "$(dirname "$0")/.." || exit 1
set -a; . ./.env.mac; set +a
cd backend || exit 1
if [ $# -eq 0 ]; then .venv/bin/python -m app.cli license; else .venv/bin/python -m app.cli "$@"; fi
