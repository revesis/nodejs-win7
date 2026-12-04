#!/usr/bin/env python3
"""Replace the embedded.S object with an empty translation unit.

v8.gyp feeds the generated GAS source embedded.S to the MASM rule on Windows
(ml64), which cannot parse it, and clang-cl rejects the __asm__ twin. The
inline-asm twin (embedded.cc -> embedded.obj) already carries the snapshot
blob, so the .S object only has to exist as a valid empty object file: rewrite
its ninja edge to compile an empty .c file instead.

Note: patch 0004 removes the corresponding source from v8.gyp so the blob is
not defined twice. Both halves are needed.

Usage: empty-asm-object.py <node-root> [clang.exe]
"""
import os
import re
import sys

DEFAULT_CLANG = r"Z:\work\toolchain\clang19\bin\clang.exe"


def main(root, clang):
    out_dir = os.path.join(root, "out", "Release")
    ninja = os.path.join(out_dir, "obj", "tools", "v8_gypfiles", "v8_snapshot.ninja")
    open(os.path.join(out_dir, "empty_asm.c"), "w").write(
        "/* empty TU: embedded.S is unused, see docs/BUILD.md */\n")

    src = open(ninja, encoding="utf-8", newline="").read()
    if "rule asm_empty" in src:
        print("already patched")
        return

    rule = ("rule asm_empty\r\n"
            "  command = " + clang + " -c empty_asm.c -o $out\r\n"
            "  description = ASM_SKIP $out\r\n\r\n")

    out = rule + src
    pat = re.compile(r"\n    asm [^\r\n]*embedded\.S[^\r\n]*? \|\| \$")
    out, n = pat.subn(lambda m: "\n    asm_empty empty_asm.c || $", out)
    print("rewrote %d embedded.S edge(s)" % n)
    if n == 0:
        raise SystemExit("embedded.S edge not found - did the build layout change?")
    open(ninja, "w", encoding="utf-8", newline="").write(out)


if __name__ == "__main__":
    root = sys.argv[1] if len(sys.argv) > 1 else "/home/wine/.wine/drive_c/node"
    clang = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("CLANG_EXE", DEFAULT_CLANG)
    main(root, clang)
