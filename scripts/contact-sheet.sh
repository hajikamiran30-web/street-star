#!/usr/bin/env bash
set -euo pipefail
out="${1:?usage: contact-sheet.sh <out.png> <frame.png> [frame.png ...]}"; shift
[[ "$#" -ge 1 ]] || { echo "need at least one frame"; exit 1; }
if [[ "$#" -eq 1 ]]; then cp "$1" "$out"; else
  inputs=()
  for frame in "$@"; do inputs+=(-i "$frame"); done
  ffmpeg -y "${inputs[@]}" -filter_complex "hstack=inputs=$#" "$out" -loglevel error
fi
echo "CONTACT_SHEET_OK $out"
