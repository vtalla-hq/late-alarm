#!/usr/bin/env bash
# This computer has no C++ compiler on Windows. Copy the working tree into WSL and run one command there.
#   MSYS_NO_PATHCONV=1 wsl -d Ubuntu -- bash /mnt/c/Users/talla/portfolio/late-alarm/scripts/wsl.sh <lane> <command> [args]
set -euo pipefail
src=$(cd "$(dirname "$0")/.." && pwd)
dst="$HOME/late-alarm-$1"; shift
export PATH="$HOME/late-alarm-tools:$PATH"
mkdir -p "$dst"
rsync -a --delete --exclude .git --exclude .venv --exclude __pycache__ --exclude build "$src/" "$dst/"
cd "$dst"
"$@"
