# Node.js v26.14.0 for Windows 7 SP1 (x64)

A source build of Node.js v26.14.0 that runs on Windows 7 SP1 x64.

Upstream dropped Windows 7 / 8.1 support in Node 16, and current official
binaries import Windows 8+ kernel APIs that the Windows 7 loader refuses to
resolve, so `node.exe` never reaches `main()`. This repository holds the
patch series, the build scripts and the verification tooling needed to produce
a working build from the unmodified upstream tarball. No JavaScript is
changed, no feature is removed and the Node version is not downgraded.

Prebuilt packages (zip) are attached to the releases of this repository.

## Verified on Windows 7 SP1 x64

Test machine: Windows 7 SP1 (6.1.7601), 8 vCPU, 59 GB RAM, KB2999226 installed.

| Check | Result |
| --- | --- |
| `node -v` | `v26.14.0` |
| `npm -v` | `11.21.3` |
| `test/smoke.js` | `SUMMARY ok=25 fail=0` |
| `npm install lodash` | 1 package, `require("lodash").VERSION` = 4.18.1 |
| PE import table | 12 DLLs / 446 imports, **0 missing** on Windows 7 |
| `os.hostname()` | returns the machine name (upstream libuv fails here on Win7) |
| Environment | clean: no `NODE_SKIP_PLATFORM_CHECK`, no shim DLL next to `node.exe` |

The smoke suite covers the subsystems most likely to touch post-Windows-7
APIs: V8 JIT, WebAssembly, `worker_threads`, `Atomics.wait/notify`,
`child_process`, `net`/`http`/`fetch`, TLS against nodejs.org, crypto
(SHA-256, PBKDF2, randomBytes), zlib, fs, Intl/ICU, DNS and a 200 MB buffer.

## What differs from an official v26.14.0 build

1. `src/node_main.cc`: upstream's "Windows 10 or higher" startup check is
   removed. It exits with code 216 on anything older unless
   `NODE_SKIP_PLATFORM_CHECK=1` is set, which would make every invocation fail
   on the very systems this build targets.
2. `libuv`: `uv_os_gethostname()` falls back to ANSI `gethostname()` when
   `GetHostNameW` is unavailable, instead of returning `ENOSYS`.
3. `libuv`: `GetSystemTimePreciseAsFileTime` is resolved at run time and falls
   back to `GetSystemTimeAsFileTime`, so `node.exe` no longer has a static
   import the Windows 7 loader cannot resolve.
4. `OpenSSL` is built with `--openssl-no-asm`: functional parity, some
   algorithms are slower than the official build.
5. V8 `Temporal` is disabled at configure time because it needs a Rust
   toolchain.

Everything else is upstream code. Details in [docs/WIN7-COMPAT.md](docs/WIN7-COMPAT.md).

## Repository layout

```
patches/                 11-patch series against the v26.14.0 tarball
build/                   wine build driver (env / configure / build / fixup)
build/tools/             fixups for the files gyp's ninja generator produces
tools/                   PE import scanner, target-side import probe, runner
test/smoke.js            the 25-check Windows 7 smoke suite
docs/BUILD.md            how to reproduce the build
docs/WIN7-COMPAT.md      what breaks on Windows 7 and why
```

## Using a prebuilt package

```bat
set PATH=C:\node;%PATH%
node -v
node test\smoke.js
```

## Building it yourself

See [docs/BUILD.md](docs/BUILD.md). A full build takes roughly two hours on
8 vCPU (wine + clang-cl + `-j4`).

## License

The scripts and documentation in this repository are MIT licensed, see
[LICENSE](LICENSE). The patches apply to Node.js, which is MIT licensed and
carries its own notices in `LICENSE` inside the source tarball; the resulting
binaries are subject to Node.js' license, including the OpenSSL and ICU
notices bundled there.
