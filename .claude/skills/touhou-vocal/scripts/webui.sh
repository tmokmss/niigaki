#!/bin/bash
# Web UI（試聴・追加生成）を起動する: webui.sh [staged|streaming]   停止: webui.sh stop
set -euo pipefail
source "$(dirname "$0")/env.sh"
if [ "${1:-}" = stop ]; then exec acemusic service stop; fi
mkdir -p "$XDG_CONFIG_HOME/acemusic"
"$ACEMUSIC_PYTHON" - "$XDG_CONFIG_HOME/acemusic/settings.json" "${1:-streaming}" <<'PY'
import json, sys, pathlib
p = pathlib.Path(sys.argv[1])
s = json.loads(p.read_text()) if p.exists() else {}
s["launch"] = {"mode": "manual", "staged": sys.argv[2] == "staged"}
p.write_text(json.dumps(s, indent=2, ensure_ascii=False))
PY
acemusic service stop -q || true
acemusic service start --models "$ACE_MODELS" --out "$ACE_SONGS"
acemusic ps
