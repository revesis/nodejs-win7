#!/usr/bin/env python3
"""Copy gyp's static archives into out/Release/lib.

node.gypi links the zlib, libuv and OpenSSL archives through
"/WHOLEARCHIVE:<(PRODUCT_DIR)/lib/<name>.lib", but gyp's ninja generator leaves
them in out/Release/obj/** and the link fails with

    LNK1356: library "lib/zlib.lib" specified for /WholeArchive was not found

Copy every produced .lib to out/Release/lib. Re-run it after any target that
rebuilds an archive (and force a relink by removing node.exe), otherwise the
linker silently uses the previous copy.

Usage: copy-static-libs.py <node-root>
"""
import os
import shutil
import sys


def main(root):
    out = os.path.join(root, "out", "Release")
    libdir = os.path.join(out, "lib")
    os.makedirs(libdir, exist_ok=True)
    copied = 0
    for dirpath, _dirnames, filenames in os.walk(os.path.join(out, "obj")):
        for name in filenames:
            if not name.endswith(".lib"):
                continue
            dst = os.path.join(libdir, name)
            src = os.path.join(dirpath, name)
            if not os.path.exists(dst) or os.path.getmtime(src) > os.path.getmtime(dst):
                shutil.copy2(src, dst)
                copied += 1
    print("refreshed %d archive(s) in %s" % (copied, libdir))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/home/wine/.wine/drive_c/node")
