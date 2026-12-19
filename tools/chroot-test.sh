#!/bin/bash
# Fresh-chroot install/uninstall test.   usage: tools/chroot-test.sh 22.04|24.04
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck source=tools/chroot-lib.sh
. tools/chroot-lib.sh
V="$1"; T="chroots/t$V"; LOG="work/chroot-test-$V.log"
TARBALL="${TARBALL:-chroots/ubuntu-base-$V.5-base-amd64.tar.gz}"
[ -f "$TARBALL" ] || { echo "missing $TARBALL"; exit 1; }
ZIP=$(find release -maxdepth 1 -name 'witch-mountain-*-install.zip' 2>/dev/null | sort -V | tail -n 1)
[ -n "$ZIP" ] || { echo "run tools/make-release.sh first"; exit 1; }
mkdir -p work chroots
safe_remove_chroot "$T"
sudo mkdir -p "$T"
sudo tar -xzf "$TARBALL" -C "$T"
sudo mkdir -p "$T/tmp/rel" "$T/tmp/src"
sudo cp "$ZIP" "$T/tmp/rel/"
sudo cp -a src tests "$T/tmp/src/"
sudo find "$T/tmp/src" -name __pycache__ -prune -exec rm -rf {} +
sudo cp tools/chroot-inner.sh "$T/tmp/inner.sh"
sudo rm -f "$T/etc/resolv.conf"; sudo cp -L /etc/resolv.conf "$T/etc/resolv.conf"
cleanup() { unmount_all_under "$T" || echo "WARNING: check findmnt for leftovers under $T" >&2; }
trap cleanup EXIT
mount_chroot "$T"
set +e
sudo env -i HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8 \
  chroot "$T" bash /tmp/inner.sh 2>&1 | tee "$LOG"
rc=${PIPESTATUS[0]}
set -e
mkdir -p "work/chroot-shots-$V"
sudo sh -c "cp $T/tmp/shot-*.jpg work/chroot-shots-$V/ 2>/dev/null" || true
sudo chown -R "$(id -u):$(id -g)" "work/chroot-shots-$V"
cleanup
trap - EXIT
[ -z "$(mounts_under "$T")" ] && echo "mounts under $T: none (verified with findmnt)"
exit "$rc"
