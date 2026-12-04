#!/usr/bin/env python3
"""Run a Windows binary on the test machine over SSH and capture its output.

Windows suppresses console output for GUI-subsystem processes and shows a modal
dialog for loader errors, so a plain `ssh host <exe>` hides what happened. This
helper disables the error dialog and reports the exit code, which distinguishes
a crash (0xC0000139 = STATUS_ENTRYPOINT_NOT_FOUND, 0xC0000135 =
STATUS_DLL_NOT_FOUND) from a normal failure.

Usage:
    WIN7_HOST=yuki@192.168.111.3 tools/win7-run.py C:\\node-src\\node.exe -v
"""
import ctypes
import os
import subprocess
import sys

ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)

if len(sys.argv) < 2:
    raise SystemExit(__doc__)

exe, args = sys.argv[1], sys.argv[2:]
try:
    r = subprocess.run([exe] + args, capture_output=True, timeout=180)
    print("RC=%d (0x%08X)" % (r.returncode, r.returncode & 0xFFFFFFFF))
    print("OUT:", r.stdout.decode("utf-8", "replace")[:4000])
    print("ERR:", r.stderr.decode("utf-8", "replace")[:4000])
except subprocess.TimeoutExpired:
    print("TIMEOUT (possible modal dialog)")
