#!/bin/bash
# shellcheck disable=SC1091
# Runs inside the fresh chroot (as root).
set -uo pipefail
step() { printf '\n######## %s\n' "$*"; }
check() { if "$@"; then echo "PASS: $*"; else echo "FAIL: $*"; FAILS=$((FAILS+1)); fi; }
FAILS=0
. /etc/os-release; echo "Testing on $PRETTY_NAME"
cp -L /etc/resolv.conf /tmp/resolv.conf.orig
step "apt update + a normal desktop-style user with sudo"
apt-get update -qq
apt-get install -y -qq sudo unzip >/dev/null 2>&1
useradd -m -s /bin/bash player
echo "player ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/player && chmod 440 /etc/sudoers.d/player
mkdir -p /tmp/rt && chown player /tmp/rt && chmod 700 /tmp/rt
H=/home/player
U() { runuser -u player -- env HOME=$H USER=player PATH=/usr/bin:/bin LANG=C.UTF-8 XDG_RUNTIME_DIR=/tmp/rt "$@"; }
mkdir -p $H/Downloads && cp /tmp/rel/*.zip $H/Downloads/ && chown -R player $H/Downloads

step "unzip in ~/Downloads and run install.sh as the user (exactly the README commands)"
U bash -c 'cd ~/Downloads && unzip -q witch-mountain-1.0.0-install.zip -d witch-mountain && ls witch-mountain'
(cd $H/Downloads/witch-mountain && U bash install.sh) > /tmp/install.log 2>&1; rc=$?
grep -vE "^(Get|Selecting|Preparing|Unpacking|Setting up|Processing|\(Reading)" /tmp/install.log | tail -30
check test "$rc" = 0
check dpkg -s witch-mountain
dpkg -s witch-mountain | grep -E "^(Status|Version)"
grep -E "newly installed" /tmp/install.log
check grep -q "Self-test passed" /tmp/install.log
step "install.sh refuses sudo"
(cd $H/Downloads/witch-mountain && bash install.sh) >/dev/null 2>&1; check test "$?" != 0

step "files"
check test -x /usr/bin/witch-mountain
check test -f /usr/share/applications/io.github.witchmountain.desktop
check test -f /usr/share/icons/hicolor/scalable/apps/io.github.witchmountain.svg
check test -f /usr/share/icons/hicolor/256x256/apps/io.github.witchmountain.png
check test -f /usr/share/mime/packages/io.github.witchmountain.xml
check test -f /usr/share/mime/application/x-witch-mountain-adventure.xml
check test -f /usr/share/metainfo/io.github.witchmountain.metainfo.xml
if grep -qs "usr/share/man" /etc/dpkg/dpkg.cfg.d/*; then
  echo "(this minimal image skips man pages; checking the .deb has it instead)"
  check sh -c "dpkg-deb -c $H/Downloads/witch-mountain/witch-mountain_*_all.deb | grep -q man1/witch-mountain.1.gz"
else check test -f /usr/share/man/man1/witch-mountain.1.gz; fi
check test -d /usr/lib/python3/dist-packages/witchmountain/__pycache__
check test -f /usr/lib/python3/dist-packages/witchmountain/data/adventures/beneath-witch-mountain.wmadv
check test -f /usr/lib/python3/dist-packages/witchmountain/data/fonts/OFL-IM-FELL.txt
check desktop-file-validate /usr/share/applications/io.github.witchmountain.desktop
check grep -q "application/x-witch-mountain-adventure=io.github.witchmountain.desktop" /usr/share/applications/mimeinfo.cache

step "command line as the user"
check U witch-mountain --version
check U witch-mountain --validate /usr/lib/python3/dist-packages/witchmountain/data/adventures/beneath-witch-mountain.wmadv
echo 'not a zip' > /tmp/bad.wmadv; chmod 644 /tmp/bad.wmadv
U witch-mountain --validate /tmp/bad.wmadv; check test "$?" = 2
U env QT_QPA_PLATFORM=offscreen witch-mountain --self-test > /tmp/selftest.log 2>&1; rc=$?
cat /tmp/selftest.log; check test "$rc" = 0
check grep -q "Qt Multimedia (sound) available" /tmp/selftest.log

step "sound backend: playing every bundled sound must not crash (no sound card here)"
cat > /tmp/sndtest.py <<'PY'
import glob, os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from witchmountain.app import make_app
from witchmountain import audio
from PyQt5.QtTest import QTest
app = make_app(["t"])
s = audio.sounds()
print("audio available:", s.available, s.reason)
for f in sorted(glob.glob("/usr/lib/python3/dist-packages/witchmountain/data/sounds/*.wav")):
    s.play(f)
    QTest.qWait(150)
QTest.qWait(1500)
s.stop_all()
print("sound test finished without crashing")
PY
U python3 /tmp/sndtest.py > /tmp/snd.log 2>&1; rc=$?
grep -v "^$" /tmp/snd.log | sort | uniq -c | head; check test "$rc" = 0

step "real X server (Xvfb): first start seeds the library, screenshots"
apt-get install -y -qq xvfb xauth python3-pytest >/dev/null 2>&1
X() { U xvfb-run -a -s "-screen 0 1440x900x24" "$@"; }
X witch-mountain --screenshot /tmp/shot-title.jpg --view title > /tmp/x.log 2>&1; check test -s /tmp/shot-title.jpg
check test -f "$H/Documents/Witch Mountain/Adventures/beneath-witch-mountain.wmadv"
X witch-mountain --screenshot /tmp/shot-play.jpg --view play --choices 2,1 >> /tmp/x.log 2>&1; check test -s /tmp/shot-play.jpg
X witch-mountain --screenshot /tmp/shot-editor.jpg --view editor --section 7 >> /tmp/x.log 2>&1; check test -s /tmp/shot-editor.jpg
X witch-mountain --low-spec --screenshot /tmp/shot-ending-lowspec.jpg --view ending --choices 3 >> /tmp/x.log 2>&1
check test -s /tmp/shot-ending-lowspec.jpg
grep -v "^$" /tmp/x.log | sort | uniq -c | head

step "unit tests from source against the installed package ($(python3 --version))"
(cd /tmp/src && U env WM_TEST_INSTALLED=1 QT_QPA_PLATFORM=offscreen python3 -m pytest -q -p no:cacheprovider tests 2>&1 | tail -4)
check test "${PIPESTATUS[0]}" = 0
apt-get purge -y -qq xvfb xauth python3-pytest >/dev/null 2>&1; apt-get autoremove --purge -y -qq >/dev/null 2>&1

step "uninstall.sh keeps adventures and saved games, deletes settings when asked"
echo x > "$H/Documents/Witch Mountain/Adventures/mine.wmadv"; chown player "$H/Documents/Witch Mountain/Adventures/mine.wmadv"
mkdir -p $H/.local/share/witch-mountain/saves && echo '{}' > $H/.local/share/witch-mountain/saves/keep.wmsave
chown -R player $H/.local
ls -d $H/.config/witch-mountain $H/.cache/witch-mountain $H/.local/share/witch-mountain 2>/dev/null
(cd $H/Downloads/witch-mountain && U bash uninstall.sh --delete-settings) > /tmp/uninstall.log 2>&1; rc=$?
grep -vE "^(\(Reading|Removing|Processing)" /tmp/uninstall.log | tail -8
check test "$rc" = 0
check test ! -e /usr/bin/witch-mountain
check test ! -e /usr/lib/python3/dist-packages/witchmountain
check test -f "$H/Documents/Witch Mountain/Adventures/mine.wmadv"
check test -f "$H/Documents/Witch Mountain/Adventures/beneath-witch-mountain.wmadv"
check test -f $H/.local/share/witch-mountain/saves/keep.wmsave
check test ! -e $H/.config/witch-mountain
check test ! -e $H/.cache/witch-mountain

step "plain apt install, then remove + purge, then leftovers check"
apt-get install -y $H/Downloads/witch-mountain/witch-mountain_*_all.deb > /tmp/apt2.log 2>&1; check test "$?" = 0
check U witch-mountain --version
apt-get remove -y witch-mountain > /tmp/rm.log 2>&1; check test "$?" = 0; grep -E "^E:|^W:|warning" /tmp/rm.log
if dpkg -l witch-mountain 2>/dev/null | grep -q '^rc'; then apt-get purge -y witch-mountain > /tmp/purge.log 2>&1; check test "$?" = 0; fi
dpkg -l | grep -w " witch-mountain " && { echo "FAIL: still in dpkg"; FAILS=$((FAILS+1)); }
check test ! -e /usr/share/mime/application/x-witch-mountain-adventure.xml
find / -xdev \( -path /proc -o -path /dev -o -path /tmp -o -path /home -o -path /var/cache -o -path /var/lib/apt/lists \) -prune -o \( -iname '*witch*mountain*' -o -iname '*witchmountain*' \) -print 2>/dev/null > /tmp/left
echo "leftover files outside /home: $(wc -l < /tmp/left)"; cat /tmp/left
check test ! -s /tmp/left
cp /tmp/resolv.conf.orig /etc/resolv.conf 2>/dev/null || true

step "RESULT"
if [ "$FAILS" = 0 ]; then echo "ALL CHECKS PASSED on $PRETTY_NAME"; else echo "$FAILS CHECK(S) FAILED on $PRETTY_NAME"; fi
exit "$FAILS"
