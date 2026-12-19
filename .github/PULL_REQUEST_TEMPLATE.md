## What does this change?

<!-- A short description, and the issue it fixes (e.g. "Fixes #12") -->

## How was it tested?

<!-- Commands you ran, OS you tried it on -->

## Checklist

- [ ] `python -m pytest tests` passes
- [ ] `ruff check src tests` is clean
- [ ] `shellcheck scripts/*.sh tools/*.sh packaging/debian/postinst packaging/debian/prerm packaging/debian/postrm` is clean
- [ ] `tools/build-deb.sh` builds the .deb
- [ ] Adventures stay portable: no absolute paths, user or host names saved in `.wmadv` files
- [ ] I'm happy for this contribution to be released under the project's MIT license
