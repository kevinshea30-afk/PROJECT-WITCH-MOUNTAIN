# Contributing to Witch Mountain

Thanks for wanting to help! This is a small hobby project, so contributions of any size are welcome: bug reports,
documentation fixes, tests, new sample adventures and code.

By taking part you agree to follow the [Code of Conduct](CODE_OF_CONDUCT.md).
Security problems: please follow [SECURITY.md](SECURITY.md) instead of opening an issue.

## Reporting a bug or asking for a feature

Open an [issue](https://github.com/kevinshea30-afk/PROJECT-WITCH-MOUNTAIN/issues/new/choose) and fill in the template. The more detail, the better
(versions, logs, steps). **Remove personal data first**: user names, file paths that contain your name, and anything
private in an adventure you attach.

## Working on the code

1. Fork the repository and create a branch from `main`.
2. Make your change, keeping it focused.
3. Run the checks:

```bash
sudo apt install python3-pyqt5 python3-pyqt5.qtmultimedia libqt5multimedia5-plugins shellcheck zip
python3 -m venv --system-site-packages .venv && . .venv/bin/activate
pip install pytest ruff
python -m pytest tests             # unit and GUI tests (run offscreen)
ruff check src tests               # lint
shellcheck scripts/*.sh tools/*.sh packaging/debian/postinst packaging/debian/prerm packaging/debian/postrm
PYTHONPATH=src python3 -m witchmountain    # run the app from the source tree
tools/build-deb.sh                 # build release/witch-mountain_<version>_all.deb
tools/make-release.sh              # release/: .deb, install zip, scripts, docs, SHA256SUMS
```

* Everything about an adventure is stored in the adventure itself. Keep new features customisable rather than
  hardcoding titles, stats, rules or pictures.
* Adventures and saved games must stay portable: never store absolute paths, user names or host names in them.
* If you change the README, regenerate the in-app guide with `python3 tools/make-guide.py`
  (it is built from `docs/README.md`, the copy of the guide that ships inside the package).
* `tools/chroot-test.sh 22.04|24.04` does a fresh-chroot install/uninstall test (needs sudo and an Ubuntu base
  tarball, by default `chroots/ubuntu-base-<version>.5-base-amd64.tar.gz`).

4. Open a pull request and fill in the template. Small, well-explained pull requests are the easiest to review.

CI runs the same checks on every pull request; it needs to be green before merging.

## License

Contributions are released under the project's [MIT License](LICENSE).
