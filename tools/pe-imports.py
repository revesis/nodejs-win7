#!/usr/bin/env python3
"""Minimal PE import-table scanner / renamer (x86-64, PE32+).

Used to (a) list every DLL and imported function of a built node.exe so we can
prove which post-Windows-7 APIs it still depends on, and (b) rewrite import
names in place so a Windows 8+ import can be redirected to a shipped shim DLL.

The rewrite only replaces NUL-terminated ASCII names inside the import
directory with a new name of equal-or-shorter length (the remainder is
NUL-padded), which the loader accepts.

The scan output feeds tools/probe-imports.py, which is run on the target to
see which of those imports the OS does not provide. rename-* is the escape
hatch used by the prebuilt-binary approach (see docs/WIN7-COMPAT.md).

Usage:
  pe-imports.py scan   <exe>
  pe-imports.py rename-dll <exe> <old-dll> <new-dll>
  pe-imports.py rename-func <exe> <dll> <old-func> <new-func>
"""
import struct
import sys


def parse(data):
    e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
    assert data[e_lfanew:e_lfanew + 4] == b"PE\0\0", "not a PE file"
    coff = e_lfanew + 4
    machine, nsec, _, _, _, opt_size, _ = struct.unpack_from("<HHIIIHH", data, coff)
    opt = coff + 20
    magic = struct.unpack_from("<H", data, opt)[0]
    assert magic == 0x20B, "expected PE32+ (x86-64), got 0x%x" % magic
    dd = opt + 112  # data directories start here for PE32+
    imp_rva, imp_size = struct.unpack_from("<II", data, dd + 8)  # entry 1
    sections = []
    sec = opt + opt_size
    for i in range(nsec):
        off = sec + i * 40
        name = data[off:off + 8].rstrip(b"\0").decode("latin-1")
        vsize, vaddr, rsize, roff = struct.unpack_from("<IIII", data, off + 8)
        sections.append((name, vaddr, max(vsize, rsize), roff))

    def rva2off(rva):
        for name, vaddr, size, roff in sections:
            if vaddr <= rva < vaddr + size:
                return rva - vaddr + roff
        raise ValueError("RVA 0x%x not mapped" % rva)

    imports = {}
    d = rva2off(imp_rva)
    while True:
        oft, ts, fwd, name_rva, ft = struct.unpack_from("<IIIII", data, d)
        if name_rva == 0:
            break
        dll = _cstr(data, rva2off(name_rva))
        funcs = []
        thunk_off = rva2off(oft or ft)
        while True:
            v = struct.unpack_from("<Q", data, thunk_off)[0]
            if v == 0:
                break
            if v & (1 << 63):
                funcs.append(("ordinal", v & 0xFFFF))
            else:
                hdr = rva2off(v & 0x7FFFFFFF)
                funcs.append(_cstr(data, hdr + 2))
            thunk_off += 8
        imports.setdefault(dll, []).extend(funcs)
        d += 20
    return imports


def _cstr(data, off):
    end = data.index(b"\0", off)
    return data[off:end].decode("latin-1")


def _rewrite(data, off, old, new):
    """Overwrite a NUL-terminated ASCII name at `off` (if it matches `old`)."""
    cur = _cstr(data, off)
    if cur != old:
        return False
    assert len(new) <= len(old), "new name must not be longer than %r" % old
    raw = new.encode("ascii") + b"\0" * (len(old) - len(new))
    data[off:off + len(old)] = raw
    return True


def rename_dll(path, old, new):
    data = bytearray(open(path, "rb").read())
    imports = parse(bytes(data))
    assert old in imports, "%s not imported" % old
    # Walk the import descriptors again to find the name RVA.
    e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
    opt = e_lfanew + 4 + 20
    imp_rva = struct.unpack_from("<I", data, opt + 112 + 8)[0]
    off = _rva_to_off(data, imp_rva)
    done = False
    while True:
        oft, ts, fwd, name_rva, ft = struct.unpack_from("<IIIII", data, off)
        if name_rva == 0:
            break
        if _cstr(bytes(data), _rva_to_off(data, name_rva)) == old:
            done = _rewrite(data, _rva_to_off(data, name_rva), old, new)
            break
        off += 20
    assert done, "descriptor for %s not found" % old
    open(path, "wb").write(bytes(data))
    print("renamed dll %s -> %s" % (old, new))


def rename_func(path, dll, old, new):
    data = bytearray(open(path, "rb").read())
    e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
    opt = e_lfanew + 4 + 20
    imp_rva = struct.unpack_from("<I", data, opt + 112 + 8)[0]
    off = _rva_to_off(data, imp_rva)
    done = False
    while True:
        oft, ts, fwd, name_rva, ft = struct.unpack_from("<IIIII", data, off)
        if name_rva == 0:
            break
        if _cstr(bytes(data), _rva_to_off(data, name_rva)) == dll:
            thunk = _rva_to_off(data, oft or ft)
            while True:
                v = struct.unpack_from("<Q", data, thunk)[0]
                if v == 0:
                    break
                if not v & (1 << 63):
                    hdr = _rva_to_off(data, v & 0x7FFFFFFF)
                    if _cstr(bytes(data), hdr + 2) == old:
                        done = _rewrite(data, hdr + 2, old, new)
                        break
                thunk += 8
        off += 20
    assert done, "%s!%s not found" % (dll, old)
    open(path, "wb").write(bytes(data))
    print("renamed func %s!%s -> %s" % (dll, old, new))


def _rva_to_off(data, rva):
    e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
    coff = e_lfanew + 4
    nsec = struct.unpack_from("<H", data, coff + 2)[0]
    opt_size = struct.unpack_from("<H", data, coff + 16)[0]
    sec = coff + 20 + opt_size
    for i in range(nsec):
        off = sec + i * 40
        vsize, vaddr, rsize, roff = struct.unpack_from("<IIII", data, off + 8)
        if vaddr <= rva < vaddr + max(vsize, rsize):
            return rva - vaddr + roff
    raise ValueError("RVA 0x%x not mapped" % rva)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "scan":
        imps = parse(open(sys.argv[2], "rb").read())
        total = 0
        for dll, funcs in sorted(imps.items()):
            total += len(funcs)
            print("%-34s %3d  %s" % (dll, len(funcs), " ".join(
                f if isinstance(f, str) else "#%d" % f[1] for f in funcs)))
        print("TOTAL dlls=%d imports=%d" % (len(imps), total))
    elif cmd == "json":
        imps = parse(open(sys.argv[2], "rb").read())
        out = {dll: [f if isinstance(f, str) else "#%d" % f[1] for f in funcs]
               for dll, funcs in imps.items()}
        import json
        json.dump(out, open(sys.argv[3], "w"), indent=1)
        print("wrote %s (%d dlls)" % (sys.argv[3], len(out)))
    elif cmd == "rename-dll":
        rename_dll(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == "rename-func":
        rename_func(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
    else:
        raise SystemExit(__doc__)
