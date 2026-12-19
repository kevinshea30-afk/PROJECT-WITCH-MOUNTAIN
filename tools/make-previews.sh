#!/bin/bash
# Screenshots under a real X server (Xvfb) with a throw-away home folder.
# Writes screenshots-review/*.jpg (for review) and docs/previews/*.jpg (shipped with the README).
set -euo pipefail
cd "$(dirname "$0")/.."
PY=$(command -v "$PWD/.venv/bin/python" || command -v python3)
TMPH=$(mktemp -d /tmp/wm-shots-XXXXXX)
trap 'rm -rf -- "$TMPH"' EXIT
mkdir -p screenshots-review docs/previews
shot() {  # shot <name> <args...>
  local name=$1; shift
  HOME="$TMPH" XDG_CONFIG_HOME="$TMPH/.config" XDG_DATA_HOME="$TMPH/.local/share" XDG_CACHE_HOME="$TMPH/.cache" \
  PYTHONPATH=src timeout 120 xvfb-run -a -s "-screen 0 1440x900x24" "$PY" -m witchmountain \
    --screenshot "screenshots-review/$name.jpg" "$@" 2>&1 | grep -E "saved|Error|Traceback" || true
}
shot title --view title
shot title-page --view titlepage
shot play --view play --choices 2,1
shot adventure-sheet --view play --choices 2,1,2 --size 1100x720
shot dice --view dice --section 2
shot popup --view popup --section 13
shot ending --view ending --choices 3
shot editor-pages --view editor --section 7
shot editor-character --view character
shot editor-meters --view meters
shot editor-items --view items
shot editor-endings --view endings
shot editor-map --view map
shot editor-check --view check
for n in title title-page play dice popup ending editor-pages editor-meters editor-map; do
  cp "screenshots-review/$n.jpg" "docs/previews/$n.jpg"
done
find screenshots-review docs/previews -maxdepth 1 -name '*.jpg' | wc -l
