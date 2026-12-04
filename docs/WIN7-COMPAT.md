# Windows 7 compatibility notes

## Why official binaries do not run on Windows 7

The Windows loader resolves every entry of a PE file's import table before the
process starts. If any imported function does not exist in the DLLs the OS
provides, the process dies with `STATUS_ENTRYPOINT_NOT_FOUND` (0xC0000139)
before a single instruction of Node.js runs, so no environment variable or
command line flag can help.

Scanning the import table of an official `node.exe` v26.14.0 shows four
functions that Windows 7 SP1 does not have:

| DLL | Function | Used by |
| --- | --- | --- |
| `api-ms-win-core-synch-l1-2-0.dll` | `WaitOnAddress` | V8/STL futex emulation (`Atomics`, `worker_threads`) |
| `api-ms-win-core-synch-l1-2-0.dll` | `WakeByAddressSingle` | same |
| `api-ms-win-core-synch-l1-2-0.dll` | `WakeByAddressAll` | same |
| `KERNEL32.dll` | `GetSystemTimePreciseAsFileTime` | libuv (`uv_clock_gettime` on `UV_CLOCK_REALTIME`) |

A fifth gap does not break the loader but does break a public API:
`uv_os_gethostname()` needs `GetHostNameW` (Windows 8+) and upstream returns
`UV_ENOSYS` when it is missing, which makes `os.hostname()` throw
`ERR_SYSTEM_ERROR`.

On top of the loader problem, upstream `src/node_main.cc` refuses to start on
anything below Windows 10 and exits with code 216.

## Two ways to fix it

**A. Patch the official binary.** Rewrite the import table so that
`api-ms-win-core-synch-l1-2-0.dll` points at a shim DLL (`win7synch.dll`, a
small C implementation of the address-wait primitives on top of
`SleepConditionVariableSRW`/`SetEvent`) and
`GetSystemTimePreciseAsFileTime` becomes `GetSystemTimeAsFileTime`; additionally
set `NODE_SKIP_PLATFORM_CHECK=1`.

This works and needs no compiler, but it ships a second DLL next to `node.exe`,
cannot fix `os.hostname()`, and any other Windows 8 API call inside V8 can
still fail at run time rather than at load time.

**B. Build from source (this repository).** Do the same substitutions in C++,
where the fallbacks can be written properly:

- `deps/uv/src/win/util.c`: resolve `GetSystemTimePreciseAsFileTime` with
  `GetProcAddress` and fall back to `GetSystemTimeAsFileTime`; implement the
  `GetHostNameW` path with ANSI `gethostname()` plus `MultiByteToWideChar`.
- `src/node_main.cc`: drop the Windows 10 startup floor.

The resulting binary needs no shim DLL, no environment variable and has no
post-Windows-7 import left at all.

## Verifying a build

1. Dump the import table on the build host:

   ```bash
   tools/pe-imports.py scan out/Release/node.exe
   tools/pe-imports.py json out/Release/node.exe imports.json
   ```

2. Run the probe on the Windows 7 machine. It loads every imported DLL with
   `LoadLibrary` and resolves every function with `GetProcAddress`; anything it
   prints would have stopped the loader.

   ```bat
   python probe-imports.py imports.json
   ```

   Expected output for a good build:

   ```
   {}
   OS: sys.getwindowsversion(major=6, minor=1, build=7601, ...)
   ```

3. Run the functional suite:

   ```bat
   node test\smoke.js
   ```

   It covers the subsystems that touch the APIs above (threads, `Atomics`,
   timers, DNS, TLS, crypto, ICU) plus `os.hostname()`, and prints
   `SUMMARY ok=25 fail=0`.

## Measured results

Build from this repository, Windows 7 SP1 x64 (6.1.7601, 8 vCPU):

```
PE import table        12 DLLs, 446 imports, 0 missing
node -v                v26.14.0
npm -v                 11.21.3
test/smoke.js          SUMMARY ok=25 fail=0
npm install lodash     added 1 package in 2s
os.hostname()          WIN-IQ2EESSHESU
TLS to nodejs.org      HTTP 200
```

## Known differences and limits

- **OpenSSL without assembly.** `--openssl-no-asm` is required because
  `OPENSSL_cleanse` is only generated in OpenSSL's no-asm source list for this
  configuration. Functionality is identical; symmetric crypto throughput is
  lower than in the official build.
- **No V8 `Temporal`.** It needs a Rust toolchain at build time.
- **No code signature.** The binary is unsigned; expect SmartScreen prompts.
- **Native addons** built by node-gyp against these headers work normally, as
  long as the addon itself does not import Windows 8+ APIs - that is outside
  what this build can fix.
- **Test binaries.** `cctest` and `embedtest` sometimes fail to link under wine
  (`LNK1000`); they are not part of the release package.
