#!/bin/bash
# Run the deterministic profile seed inside the pretix container:
#   railway ssh --service pretix -- bash /pretix/seed/run.sh [setup events orders counts plan]
set -e
cd /pretix/src
export DJANGO_SETTINGS_MODULE=production_settings DATA_DIR=/data/ HOME=/pretix PYTHONPATH=/pretix/src
exec python3 /pretix/seed/seed_profile.py "$@"
