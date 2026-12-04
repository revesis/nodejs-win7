#!/usr/bin/env python3
"""Drop gyp's precompiled-header flags from the generated ninja files.

gyp writes ".. /Yutools/msvs/pch/node_pch.h /FItools/msvs/pch/node_pch.h
/Fp${pchprefix}.node_pch.h.pch" - a *relative* path that only resolves when the
compiler's working directory is the source root. Ninja runs compiles from
out/Release, so clang-cl stops with "required for precompiled header not
found". Dropping PCH usage from the node targets costs compile time and
nothing else; V8's own PCH has absolute paths and is left alone.

Usage: strip-pch.py <node-root>
"""
import glob
import os
import re
import sys

PATTERNS = [
    # /Yu<header> /FI<header> $ \n   /Fp${pchprefix}<anything>
    re.compile(r"/Yu[^\s$]*\s+/FI[^\s$]*\s*\$\s*\r?\n\s*/Fp[^\s$]*"),
    re.compile(r"/Yu[^\s$]*"),
    re.compile(r"/FI[^\s$]*"),
    re.compile(r"/Yc[^\s$]*"),
    re.compile(r"/Fp[^\s]*"),
    re.compile(r"\$\{pchprefix\}[^\s]*"),
]


def main(root):
    total = 0
    pattern = os.path.join(root, "out", "Release", "obj", "**", "*.ninja")
    for path in glob.glob(pattern, recursive=True):
        # V8's own pch resolves fine; only node_pch.h needs the workaround.
        if "/deps/v8/" in path or "/v8_gypfiles/" in path:
            continue
        text = open(path, encoding="utf-8", newline="").read()
        orig = text
        for pat in PATTERNS:
            text = pat.sub("", text)
        # collapse "cflags_cc = " lines that ended up empty/whitespace-only
        text = re.sub(r"(cflags_cc = )[\t ]+(?=\r?\n)", r"\1", text)
        if text != orig:
            open(path, "w", encoding="utf-8", newline="").write(text)
            total += 1
    print("pch flags stripped from %d ninja files" % total)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/home/wine/.wine/drive_c/node")
