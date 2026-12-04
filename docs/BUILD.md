# Building Node.js v26.14.0 for Windows 7 SP1

The build runs on Linux inside a Docker container that carries a wine prefix
with a full MSVC installation. Node's Windows build system is gyp + MSVC, so
wine is used as the "Windows" host: `configure.py` runs `gyp`, which emits
ninja files, and `ninja` invokes `clang-cl` (with MSVC's headers, SDK and
libraries) plus MSVC's `link.exe`/`lib.exe`. The build tools that must execute
on the target platform (`torque`, `mksnapshot`, `node_js2c`) are Windows
binaries and run under the same wine prefix.

## Toolchain

| Component | Version / note |
| --- | --- |
| Node.js source | `node-v26.14.0.tar.xz` from nodejs.org, unmodified |
| wine | 11.0, Debian-based container `sistemasbkool/wine-only-msvc-cpp` |
| MSVC | 14.36.32532 (headers, `lib.exe`, `link.exe`) |
| Windows SDK | 10.0.22000.0 |
| clang / clang-cl | 19.1.7 (LLVM's `clang+llvm-19.1.7-x86_64-pc-windows-msvc`) |
| Python | 3.12.16 for Windows (gyp and the generator scripts) |
| ninja | 1.11+ |
| NASM | not required, the build uses `--openssl-no-asm` |

clang 19.1.7 is deliberate: it is the same major version the VS2022 17.14
toolset ships, and older/newer combinations produced V8 codegen and header
mismatches. MSVC's STL and SDK are needed regardless - clang-cl only replaces
the compiler front end.

## Steps

1. **Get the source and place it inside the wine prefix.**

   ```bash
   docker run -d --name node26 \
     -v /root/nodebuild:/work \
     sistemasbkool/wine-only-msvc-cpp:latest sleep infinity
   curl -LO https://nodejs.org/dist/v26.14.0/node-v26.14.0.tar.xz
   tar xf node-v26.14.0.tar.xz -C /root/nodebuild
   docker exec node26 mkdir -p /home/wine/.wine/drive_c/node
   docker cp /root/nodebuild/node-v26.14.0/. node26:/home/wine/.wine/drive_c/node/
   docker exec -u root node26 chown -R wine:root /home/wine/.wine/drive_c/node
   ```

2. **Apply the patch series.** The tree has no `.git` directory (it comes from
   a tarball), so either initialise one or use `patch`:

   ```bash
   docker exec node26 bash -lc 'cd /home/wine/.wine/drive_c/node && \
     for p in /work/nodejs-win7/patches/*.patch; do patch -p1 -s < "$p"; done'
   ```

   With a git checkout `git am /work/nodejs-win7/patches/*.patch` works too.

3. **Copy the build driver into the tree** (`env.bat`, `configure.bat`,
   `build.bat` expect `C:\node`):

   ```bash
   docker cp build/env.bat build/configure.bat build/build.bat node26:/home/wine/.wine/drive_c/node/
   ```

   Adjust the toolchain paths at the top of `env.bat` first.

4. **Configure.**

   ```bash
   docker exec node26 bash -lc 'cd /home/wine/.wine/drive_c/node && WINEDEBUG=-all wine cmd /c configure.bat'
   ```

   Expect one warning about the OpenSSL version probe - patch 0008 makes
   `configure` recover from it.

5. **Fix up the generated build files.** Required after every `configure`:

   ```bash
   docker cp build node26:/tmp/build
   docker exec node26 bash -lc 'bash /tmp/build/fixup.sh /home/wine/.wine/drive_c/node'
   ```

   `fixup.sh` points gyp's `cl_<arch>` variables at clang-cl, then patches the
   generated ninja files (PCH flags, the unassemblable `embedded.S` edge, the
   link pool) and `gyp-win-tool`'s UTF-8 decoding.

6. **Build.**

   ```bash
   docker exec node26 bash -lc 'cd /home/wine/.wine/drive_c/node && \
     WINEDEBUG=-all nohup wine cmd /c build.bat > /home/wine/.wine/drive_c/node/build.log 2>&1 &'
   ```

   About two hours on 8 vCPU with `-j4`. `mksnapshot.exe` is produced before
   `node.exe`; the snapshot step needs the most RAM (roughly 3 GB peak).

7. **Refresh the archives and relink.** node.gypi links zlib, libuv and
   OpenSSL through `/WHOLEARCHIVE:<(PRODUCT_DIR)/lib/<name>.lib`, but gyp's
   ninja generator leaves them under `obj/`:

   ```bash
   docker exec node26 bash -lc 'python3 /tmp/build/tools/copy-static-libs.py /home/wine/.wine/drive_c/node'
   docker exec node26 bash -lc 'rm -f /home/wine/.wine/drive_c/node/out/Release/node.exe'
   # run build.bat again - it only relinks
   ```

   Repeat this whenever a target that produces an archive was recompiled;
   ninja does not track the copies.

8. **Verify** as described in [WIN7-COMPAT.md](WIN7-COMPAT.md):

   ```bash
   python3 tools/pe-imports.py json out/Release/node.exe /tmp/imports.json
   # on the Windows 7 machine:
   python probe-imports.py imports.json     # expect {}
   node test/smoke.js                       # expect ok=25 fail=0
   ```

## Patch series

| # | Files | Why |
| --- | --- | --- |
| 0001 | `deps/v8/src/torque/source-positions.cc` | gyp passes backslash paths to torque; the exact source-id lookup misses and every generated class body is dropped from the output |
| 0002 | `deps/v8/src/torque/torque.cc` | abort the action on `kError` only, not on lint messages |
| 0003 | `tools/v8_gypfiles/GN-scraper.py` | keep `test/` torque inputs out of the production source list |
| 0004 | `deps/v8/src/objects/heap-object.h` | clang enforces the access check on `SkipTypeCheckTag`, MSVC does not |
| 0005 | `tools/js2c.cc` | normalise Windows separators before deriving module ids and C identifiers |
| 0006 | `deps/uv/src/win/util.c` | Windows 7 fallbacks for `GetHostNameW` and `GetSystemTimePreciseAsFileTime` |
| 0007 | `deps/openssl/openssl{,_common}.gypi` | clang-cl rejects the gyp-escaped backslashes in `OPENSSLDIR`/`MODULESDIR` |
| 0008 | `configure.py` | recover the bundled OpenSSL version when the macro probe cannot run |
| 0009 | `common.gypi` | pass `/std:c++20` explicitly; gyp's ninja generator drops `LanguageStandard` |
| 0010 | `deps/v8/third_party/.../code_generator.py`, `tools/v8_gypfiles/v8.gyp` | inspector protocol generation under gyp on Windows |
| 0011 | `src/node_main.cc` | remove upstream's Windows 10 startup floor |

Patches 0001-0010 are build-system fixes: they make the unmodified v26.14.0
source compile with this toolchain, and none of them change runtime behaviour.
Patch 0006 is the actual Windows 7 portability work. Patch 0011 removes the
upstream OS gate that would otherwise abort every invocation on Windows 7.

## Reproducibility notes

- The patch series applies cleanly to the v26.14.0 tarball; the resulting tree
  is byte-identical to the tree this release was built from.
- The build is not bit-reproducible under wine: timestamps and paths end up in
  the PE headers.
- Bumping the Node version means re-testing the series: 0001-0005, 0009-0011
  are stable across minor releases, 0006 tracks libuv and 0007/0008/0010 track
  gyp and V8 build layout.
