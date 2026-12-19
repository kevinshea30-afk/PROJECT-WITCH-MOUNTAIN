#!/bin/bash
# Witch Mountain installer for Ubuntu 22.04 / 24.04.
# Run it from the folder that holds the .deb:   bash install.sh
# Options: --yes (accepted for scripting; the installer asks no questions)
set -euo pipefail

for a in "$@"; do
  case "$a" in
    --yes|-y) ;;
    -h|--help) sed -n '2,4p' "$0"; exit 0 ;;
    *) echo "Unknown option: $a"; exit 2 ;;
  esac
done

say()  { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
fail() { printf '\n\033[1;31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }

[ "$(id -u)" -ne 0 ] || fail "Please run this as yourself, not with sudo:  bash install.sh
(It will ask for your password when it needs it.)"

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
DEB=$(find "$HERE" -maxdepth 1 -name 'witch-mountain_*_all.deb' | sort -V | tail -n 1)
[ -n "$DEB" ] || fail "Can't find witch-mountain_..._all.deb next to install.sh ($HERE). Put both files in the same folder."

command -v apt-get >/dev/null || fail "This installer needs apt (Ubuntu or Debian)."
command -v sudo >/dev/null || fail "This installer needs sudo."

if [ -r /etc/os-release ]; then
  # shellcheck source=/dev/null
  . /etc/os-release
  case "${VERSION_ID:-}" in
    22.04|24.04) ;;
    *) echo "Note: Witch Mountain is tested on Ubuntu 22.04 and 24.04; you have ${PRETTY_NAME:-an unknown system}. Trying anyway." ;;
  esac
fi

if [ -f "$HERE/SHA256SUMS" ] && command -v sha256sum >/dev/null; then
  say "Checking the download isn't damaged"
  (cd "$HERE" && sha256sum --check --ignore-missing --quiet SHA256SUMS) || fail "The files don't match SHA256SUMS. Please download the zip again."
  echo "OK"
fi

say "Installing Witch Mountain and the free helper programs it uses (needs your password)"
echo "    Python 3, PyQt5 (the window toolkit), Qt Multimedia + GStreamer (sound effects), DejaVu fonts"
sudo apt-get update -qq || echo "(Couldn't refresh the package list - continuing with what's there.)"
sudo apt-get install -y "$DEB"

command -v witch-mountain >/dev/null || fail "Install finished but the 'witch-mountain' command wasn't found."
say "Installed: $(witch-mountain --version)"

say "Checking everything works"
if witch-mountain --self-test; then :; else
  echo "Some checks failed (see above). The app may still start; see Troubleshooting in README.md."
fi

say "All done!"
cat <<'MSG'
  • Open Witch Mountain from your app menu (press the Super/Windows key and type Witch), or
  • in a terminal type:   witch-mountain
  • Double-click any .wmadv adventure file to open it.
  Your adventures live in Documents/Witch Mountain/Adventures (the sample is copied there on first start).
  Slow or old computer?   witch-mountain --low-spec   (or Settings > Low-spec preset)
  To remove Witch Mountain later:   bash uninstall.sh
MSG
