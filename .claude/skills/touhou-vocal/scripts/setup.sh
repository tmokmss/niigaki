#!/bin/bash
# ACE Music v1 Flash（MLX）と SheetSage2 を ACE_ROOT に入れる。再実行すると済んだ手順は飛ばす。
set -euo pipefail
source "$(dirname "$0")/env.sh"
VERSION=v0.1.1
mkdir -p "$ACE_ROOT"/{bin,dl,models,xdg/config,xdg/data,sheetsage2}
cd "$ACE_ROOT"

[ -d repo/.git ] || git clone https://github.com/ACE-Music/ACE-Music-V1-Flash.git repo
git -C repo checkout -q "$VERSION"

if ! bin/acemusic --version 2>/dev/null | grep -q "${VERSION#v}"; then
  base="https://github.com/ACE-Music/ACE-Music-V1-Flash/releases/download/$VERSION"
  curl -fsSL -o dl/acemusic-darwin-arm64.tar.gz "$base/acemusic-darwin-arm64.tar.gz"
  curl -fsSL -o dl/acemusic-darwin-arm64.tar.gz.sha256 "$base/acemusic-darwin-arm64.tar.gz.sha256"
  (cd dl && shasum -a 256 -c acemusic-darwin-arm64.tar.gz.sha256)
  tar xzf dl/acemusic-darwin-arm64.tar.gz -C bin
  xattr -cr bin/acemusic
fi

(cd repo && uv sync --extra mlx --locked)
acemusic download --models "$ACE_MODELS"

cd sheetsage2
export HF_HOME="$PWD/.hf"
uvx --from huggingface_hub hf download m-a-p/SheetSage2 --local-dir SheetSage2
uvx --from huggingface_hub hf download m-a-p/MERT-v2-FullSong --local-dir MERT-v2-FullSong
[ -x .venv/bin/python ] || uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python torch==2.8.0 torchaudio==2.8.0 -r SheetSage2/requirements.txt
acemusic sheetsage2 "$PWD"
acemusic hardware
