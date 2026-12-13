#!/bin/bash
# generate.py を ACE_ROOT の環境で動かす。引数は generate.py と同じ。
set -euo pipefail
source "$(dirname "$0")/env.sh"
exec "$ACEMUSIC_PYTHON" "$SKILL_SCRIPTS/generate.py" "$@"
