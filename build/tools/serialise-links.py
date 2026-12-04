#!/usr/bin/env python3
"""Serialise the link steps in the generated build.ninja.

MSVC's link.exe under wine fails with "LNK1000: Internal error during
SetupPhase" when several links run at the same time. Forcing the link pool to
a depth of one makes the build reliable; the link steps are a small part of the
total build time.

Usage: serialise-links.py <node-root>
"""
import os
import re
import sys


def main(root):
    path = os.path.join(root, "out", "Release", "build.ninja")
    text = open(path, encoding="utf-8", newline="").read()
    new, n = re.subn(r"(pool link_pool\r?\n  depth = )\d+", r"\g<1>1", text)
    open(path, "w", encoding="utf-8", newline="").write(new)
    print("link_pool depth set to 1 (%d occurrences)" % n)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/home/wine/.wine/drive_c/node")
