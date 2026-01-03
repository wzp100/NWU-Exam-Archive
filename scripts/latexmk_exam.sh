#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 ]]; then
  echo "Usage: scripts/latexmk_exam.sh <path-to-main.tex>" >&2
  exit 2
fi

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MAIN_TEX="$1"

if [[ ! -f "$MAIN_TEX" ]]; then
  echo "File not found: $MAIN_TEX" >&2
  exit 2
fi

export TEXINPUTS="$ROOT_DIR/common//:$ROOT_DIR/common/logos//:${TEXINPUTS:-}"

latexmk -xelatex -interaction=nonstopmode -file-line-error -halt-on-error -cd "$MAIN_TEX"

