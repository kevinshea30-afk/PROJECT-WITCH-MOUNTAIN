#!/bin/bash
# Build release/witch-mountain_<version>_all.deb from the source tree (no debhelper needed).
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PYTHON:-python3}
VERSION=$(python3 -c 'import sys; sys.path.insert(0, "src"); import witchmountain; print(witchmountain.__version__)')
STAGE=work/pkgroot
# work/pkgroot is a plain staging folder (never a chroot, never has mounts)
if findmnt -rn -o TARGET | grep -q "^$(pwd)/$STAGE"; then echo "refusing: mounts under $STAGE" >&2; exit 1; fi
rm -rf "$STAGE"; mkdir -p "$STAGE/DEBIAN" release work
inst() { install -D -m "$1" "$2" "$STAGE/$3"; }

"$PY" tools/render-icons.py >/dev/null
python3 tools/make-guide.py >/dev/null
# Python package: sources plus data (fonts, sounds, sample adventure, icon, guide)
while IFS= read -r f; do
  inst 0644 "src/$f" "usr/lib/python3/dist-packages/$f"
done < <(cd src && find witchmountain -type f ! -name '*.pyc' ! -path '*/__pycache__/*' | sort)
inst 0755 packaging/bin/witch-mountain usr/bin/witch-mountain
inst 0644 packaging/io.github.witchmountain.desktop usr/share/applications/io.github.witchmountain.desktop
inst 0644 packaging/io.github.witchmountain.metainfo.xml usr/share/metainfo/io.github.witchmountain.metainfo.xml
inst 0644 packaging/io.github.witchmountain.mime.xml usr/share/mime/packages/io.github.witchmountain.xml
inst 0644 packaging/icons/io.github.witchmountain.svg usr/share/icons/hicolor/scalable/apps/io.github.witchmountain.svg
for d in packaging/icons/hicolor/*x*; do
  s=$(basename "$d"); inst 0644 "$d/apps/io.github.witchmountain.png" "usr/share/icons/hicolor/$s/apps/io.github.witchmountain.png"
done
inst 0644 packaging/debian/lintian-overrides usr/share/lintian/overrides/witch-mountain
inst 0644 packaging/debian/copyright usr/share/doc/witch-mountain/copyright
inst 0644 docs/README.md usr/share/doc/witch-mountain/README.md
inst 0644 docs/CHANGELOG.md usr/share/doc/witch-mountain/CHANGELOG.md
python3 tools/deb-changelog.py "$VERSION" | gzip -9n > work/changelog.gz
inst 0644 work/changelog.gz usr/share/doc/witch-mountain/changelog.gz
gzip -9n -c packaging/witch-mountain.1 > work/witch-mountain.1.gz
inst 0644 work/witch-mountain.1.gz usr/share/man/man1/witch-mountain.1.gz

for s in postinst prerm postrm; do install -m 0755 "packaging/debian/$s" "$STAGE/DEBIAN/$s"; done
SIZE=$(du -sk --exclude=DEBIAN "$STAGE" | cut -f1)
sed -e "s/@VERSION@/$VERSION/" -e "s/@SIZE@/$SIZE/" packaging/debian/control.in > "$STAGE/DEBIAN/control"
(cd "$STAGE" && find usr -type f -print0 | sort -z | xargs -0 md5sum > DEBIAN/md5sums)
chmod 0644 "$STAGE/DEBIAN/md5sums" "$STAGE/DEBIAN/control"
find "$STAGE" -type d -exec chmod 0755 {} +
OUT="release/witch-mountain_${VERSION}_all.deb"
dpkg-deb --root-owner-group -Zxz --build "$STAGE" "$OUT" >/dev/null
echo "$OUT"
