#!/usr/bin/env python3
"""Make gyp-win-tool tolerant of non-UTF-8 linker output.

gyp-win-tool decodes the compiler's output as strict UTF-8. With a localized
MSVC toolchain the bytes are CP1252 and the build dies with
UnicodeDecodeError inside the wrapper, hiding the real error. Switching to
errors="replace" keeps the message visible.

Usage: patch-gyp-win-tool.py <node-root>
"""
import os
import sys


def main(root):
    path = os.path.join(root, "out", "Release", "gyp-win-tool")
    text = open(path, encoding="utf-8", newline="").read()
    n = text.count('.decode("utf-8")')
    text = text.replace('.decode("utf-8")', '.decode("utf-8", errors="replace")')
    open(path, "w", encoding="utf-8", newline="").write(text)
    print("gyp-win-tool: patched %d decode() call(s)" % n)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/home/wine/.wine/drive_c/node")
