# Security Policy

## Reporting a vulnerability

**Please do not open a public issue for security problems.**

Report them privately with GitHub's private vulnerability reporting:

1. Go to the [**Security** tab](https://github.com/kevinshea30-afk/PROJECT-WITCH-MOUNTAIN/security) of this repository.
2. Click **Report a vulnerability**, or use this direct link: <https://github.com/kevinshea30-afk/PROJECT-WITCH-MOUNTAIN/security/advisories/new>.
3. Describe what you found, how to reproduce it, and what you think the impact is. Please leave out real personal
   data (user names, file paths that contain your name, addresses).

This is a small personal project maintained in spare time. You can expect an acknowledgement within about a week and a
fix or a clear answer as soon as reasonably possible. Reporters are credited in the release notes unless they prefer not to be.

## Scope

* Opening untrusted adventure (`.wmadv`) or saved-game (`.wmsave`) files: these are ZIP/JSON files from other people,
  so anything that lets a crafted file write outside the app's folders, run code, or crash into an unsafe state is in scope.
* The installer and uninstaller scripts (`scripts/install.sh`, `scripts/uninstall.sh`) and the `.deb` maintainer scripts.
* Witch Mountain runs as your normal user and never needs root except through `apt` during install.

## Supported versions

Only the latest release (and the `main` branch) receives fixes.
