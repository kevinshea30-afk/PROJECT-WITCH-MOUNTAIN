# Installing Witch Mountain

For **Ubuntu 22.04 or 24.04**. You need an internet connection (apt fetches the free helper packages) and your password.

## Install

Download `witch-mountain-1.0.0-install.zip` from the
[latest release](https://github.com/kevinshea30-afk/PROJECT-WITCH-MOUNTAIN/releases/latest) into your **Downloads**
folder. Then open a terminal (Ctrl+Alt+T) and type:

```bash
cd ~/Downloads
unzip witch-mountain-1.0.0-install.zip -d witch-mountain
cd witch-mountain
bash install.sh
```

Run `install.sh` as yourself, **not** with sudo — it asks for your password when it needs it.
It checks the files against `SHA256SUMS`, installs `witch-mountain_1.0.0_all.deb` together with Python 3, PyQt5,
Qt Multimedia, GStreamer and the DejaVu fonts, and finishes with a self-test.

## Start

* From the app menu: press the Super (Windows) key and type **Witch**, or
* in a terminal: `witch-mountain`  (old or slow computer: `witch-mountain --low-spec`).

The sample adventure *Beneath Witch Mountain* is on the shelf the first time it starts.

## Uninstall

```bash
cd ~/Downloads/witch-mountain
bash uninstall.sh
```

Your adventures (`Documents/Witch Mountain`) and saved games are never deleted. You'll be asked whether to delete
settings and safety copies as well.

## Something went wrong?

See **Troubleshooting** in README.md, or run `witch-mountain --self-test` and `witch-mountain --verbose`.
