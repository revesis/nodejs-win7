#!/usr/bin/env python3
"""Check every import of a PE file against the DLLs on this machine.

Run it *on the target* (Windows 7) and feed it the JSON produced by
tools/pe-imports.py. Anything it reports is missing is an API the OS does not
have, which is exactly what the loader would trip over at startup.

Usage (on the target):
    python probe-imports.py node-v26-imports.json
"""
import ctypes
import json
import sys

if len(sys.argv) < 2:
    raise SystemExit(__doc__)

data = json.load(open(sys.argv[1]))
missing = {}
for dll, funcs in data.items():
    try:
        handle = ctypes.WinDLL(dll)
    except OSError as exc:
        missing[dll] = ["<dll missing: %s>" % exc]
        continue
    gone = []
    for name in funcs:
        # ordinals ("#12") cannot be resolved by name; the loader finds them by
        # number and every shipped Windows has them.
        if not isinstance(name, str) or name.startswith("#"):
            continue
        try:
            if ctypes.cast(getattr(handle, name), ctypes.c_void_p).value is None:
                gone.append(name)
        except AttributeError:
            gone.append(name)
    if gone:
        missing[dll] = gone
print(json.dumps(missing, indent=1))
print("OS:", sys.getwindowsversion())
