"""Debian changelog for /usr/share/doc/witch-mountain (points at the full CHANGELOG.md)."""
import sys

version = sys.argv[1]
print("witch-mountain (%s) stable; urgency=medium\n" % version)
print("  * Release %s. See /usr/share/doc/witch-mountain/CHANGELOG.md and README.md.\n" % version)
print(" -- Witch Mountain <witchmountain@localhost>  Tue, 15 Dec 2026 12:00:00 -0500")
