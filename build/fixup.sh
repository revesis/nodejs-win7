#!/usr/bin/env bash
# Post-configure fixups for the wine + clang-cl + gyp-ninja build.
#
# Everything here works on *generated* files (build.ninja, per-target .ninja,
# gyp-win-tool) or on the ninja command lines, so it has to be re-run after
# every `configure.py`. Source-level problems are fixed by the patch series in
# patches/ instead.
#
# Usage: build/fixup.sh [node-root-inside-the-container]
set -euo pipefail

NODE_ROOT="${1:-/home/wine/.wine/drive_c/node}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLANG_CL="${CLANG_CL:-Z:\\work\\toolchain\\clang19\\bin\\clang-cl.exe}"
B="$NODE_ROOT/out/Release/build.ninja"

# 1. Point every gyp "cl_<arch>" variable at clang-cl: the ninja generator emits
#    plain cl.exe for the MSVS-override toolchain, and only the CXX variable is
#    honoured down the tree.
sed -i "s#^cl_x64 = .*#cl_x64 = \"$CLANG_CL\" -m64#" "$B"
sed -i "s#^cl_x86 = .*#cl_x86 = \"$CLANG_CL\" -m32#" "$B"
sed -i "s#^cl_arm64 = .*#cl_arm64 = \"$CLANG_CL\" -m64#" "$B"
grep -n "^cl_" "$B"

# 2. Generated-file fixes.
python3 "$HERE/tools/patch-gyp-win-tool.py" "$NODE_ROOT"
python3 "$HERE/tools/strip-pch.py" "$NODE_ROOT"
python3 "$HERE/tools/empty-asm-object.py" "$NODE_ROOT"
python3 "$HERE/tools/serialise-links.py" "$NODE_ROOT"

echo "fixup: done"
