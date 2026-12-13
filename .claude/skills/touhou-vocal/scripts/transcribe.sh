#!/bin/bash
# 音源を SheetSage2 で楽譜にする: transcribe.sh AUDIO OUT_DIR → OUT_DIR/score.abc と各 .lab
set -euo pipefail
source "$(dirname "$0")/env.sh"
audio="$1"
out="$(mkdir -p "$2" && cd "$2" && pwd)"
"$ACE_ROOT/sheetsage2/.venv/bin/python" "$ACE_ROOT/repo/acemusic/cover/sheetsage2_runner.py" \
  --root "$ACE_ROOT/sheetsage2" --audio "$audio" --out "$out" --result "$out/result.json" 2> "$out/stderr.log"
python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); print({k: v for k, v in r.items() if k != "abc"})' "$out/result.json"
