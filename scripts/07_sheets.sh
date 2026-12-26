#!/usr/bin/env bash
# 07_sheets.sh - Build 3x2 contact sheets from the preview MP4s.
#
# Run from the project root:
#   bash scripts/07_sheets.sh
#
# Output:
#   output/preview/<Action>_sheet.png  (720x480, six 240px thumbnails)
#
# Requires ffmpeg on PATH or at /opt/homebrew/bin/ffmpeg.

set -euo pipefail
cd "$(dirname "$0")/.."

FFMPEG="$(command -v ffmpeg || echo /opt/homebrew/bin/ffmpeg)"
OUT="output/preview"

# Six representative frames per action (0-based frame numbers in the MP4).
make_sheet() {
  local name="$1"
  shift
  local select=""
  local n
  for n in "$@"; do
    [ -n "$select" ] && select="${select}+"
    select="${select}eq(n\\,${n})"
  done
  "${FFMPEG}" -y -loglevel error -i "${OUT}/${name}.mp4" \
    -vf "select='${select}',scale=240:240:flags=lanczos,tile=3x2" \
    -frames:v 1 "${OUT}/${name}_sheet.png"
  echo "wrote ${OUT}/${name}_sheet.png"
}

make_sheet Idle 0 10 20 30 40 50
make_sheet Walk 0 4 8 12 16 20
make_sheet Run 0 3 6 9 12 15
make_sheet Jump 0 7 13 21 24 29
make_sheet Wave 0 8 16 24 32 39
