#!/usr/bin/env python3
"""Make the in-app guide (src/witchmountain/data/guide.md) from docs/README.md: same text, no screenshots."""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(ROOT, "docs", "README.md"), encoding="utf-8").read()
out = []
for line in src.splitlines():
    if line.startswith("!["):
        continue
    out.append(line)
text = re.sub(r"\n{3,}", "\n\n", "\n".join(out)) + "\n"
with open(os.path.join(ROOT, "src", "witchmountain", "data", "guide.md"), "w", encoding="utf-8") as f:
    f.write(text)
print("guide.md written")
