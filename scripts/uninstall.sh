#!/bin/bash
# Witch Mountain uninstaller.   bash uninstall.sh   [--yes] [--delete-settings]
# Your adventures (Documents/Witch Mountain) and saved games are never deleted.
set -euo pipefail
YES=0; DELETE=ask
for a in "$@"; do
  case "$a" in
    --yes|-y) YES=1 ;;
    --delete-settings) DELETE=yes ;;
    --keep-settings) DELETE=no ;;
    -h|--help) sed -n '2,3p' "$0"; exit 0 ;;
    *) echo "Unknown option: $a"; exit 2 ;;
  esac
done
say() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
[ "$(id -u)" -ne 0 ] || { echo "Please run this as yourself, not with sudo:  bash uninstall.sh"; exit 1; }

say "Removing the Witch Mountain app (needs your password)"
if dpkg -s witch-mountain >/dev/null 2>&1; then
  sudo apt-get remove -y witch-mountain
else
  echo "Witch Mountain isn't installed."
fi

# Settings, the log, unsaved-work safety copies and the temporary working folders. Saved games are kept.
CONF="${XDG_CONFIG_HOME:-$HOME/.config}/witch-mountain"
CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/witch-mountain"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}/witch-mountain"
EXTRA=()
for d in "$CONF" "$CACHE" "$DATA/recovery"; do
  [ -e "$d" ] && EXTRA+=("$d")
done
if [ "${#EXTRA[@]}" -gt 0 ]; then
  if [ "$DELETE" = ask ]; then
    DELETE=no
    if [ "$YES" = 0 ] && [ -t 0 ]; then
      read -r -p "Also delete Witch Mountain's settings, log and safety copies (not your adventures or saved games)? [y/N] " r || true
      case "$r" in [yY]*) DELETE=yes ;; esac
    fi
  fi
  if [ "$DELETE" = yes ]; then
    for d in "${EXTRA[@]}"; do rm -rf -- "$d"; done
    echo "Settings and safety copies deleted."
  else
    echo "Settings were kept (in ~/.config/witch-mountain)."
  fi
fi
DOCS=$(xdg-user-dir DOCUMENTS 2>/dev/null || true)
# xdg-user-dir falls back to $HOME when no Documents folder is configured; the app then uses ~/Documents
if [ -z "$DOCS" ] || [ "$DOCS" = "$HOME" ]; then DOCS="$HOME/Documents"; fi
LIB="$DOCS/Witch Mountain"
[ -d "$LIB" ] && echo "Your adventures are still in: $LIB"
[ -d "$DATA/saves" ] && echo "Your saved games are still in: $DATA/saves"
say "Witch Mountain has been removed."
echo "Helper programs it installed (Qt, GStreamer...) are left in place; 'sudo apt autoremove' clears any nobody else needs."
