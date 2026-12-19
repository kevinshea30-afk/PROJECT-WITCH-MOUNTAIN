#!/bin/bash
# Assemble release/witch-mountain-<version>-install.zip: .deb, install/uninstall scripts, docs, previews, SHA256SUMS.
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION=$(python3 -c 'import sys; sys.path.insert(0, "src"); import witchmountain; print(witchmountain.__version__)')
mkdir -p release
rm -rf release/pkg; rm -f release/*.deb release/*.zip
DEB=$(tools/build-deb.sh)
PKG=release/pkg
mkdir -p "$PKG/previews"
cp "$DEB" "$PKG/"
install -m 0755 scripts/install.sh scripts/uninstall.sh "$PKG/"
install -m 0644 docs/README.md docs/INSTALL.md docs/CHANGELOG.md LICENSE "$PKG/"
for f in docs/previews/*.jpg; do [ -e "$f" ] && install -m 0644 "$f" "$PKG/previews/"; done
(cd "$PKG" && sha256sum "$(basename "$DEB")" install.sh uninstall.sh > SHA256SUMS)
ZIP="release/witch-mountain-$VERSION-install.zip"
(cd "$PKG" && TZ=UTC zip -X -q -r "../$(basename "$ZIP")" .)
echo "$ZIP"
