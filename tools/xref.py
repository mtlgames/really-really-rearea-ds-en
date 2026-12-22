"""xref.py TARGET...: BL/B calls and literal-pool words that reach each address, in ARM9 and all overlays.

One process, vectorised: all targets over all binaries in about a second.
xref.py --dis BIN ADDR [COUNT] ...: disassemble ranges (BIN = arm9, ov0..ov8) into work/dis/<BIN>_<ADDR>.txt."""
import struct
import sys
from pathlib import Path

import capstone
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RECON = ROOT / "work" / "recon"
BASES = {"arm9": 0x02000000, "ov0": 0x02073300, "ov1": 0x020A7D20, "ov2": 0x020A7D20, "ov3": 0x02073300,
         "ov4": 0x02073300, "ov6": 0x020A7F80, "ov7": 0x020A7D20, "ov8": 0x020B7F80}


def load(name):
    f = "arm9_dec.bin" if name == "arm9" else f"ov9_{name[2:]}.bin"
    return (RECON / f).read_bytes()


def xref(targets):
    for name, base in BASES.items():
        data = load(name)
        w = np.frombuffer(data[: len(data) & ~3], "<u4").astype(np.int64)
        va = base + 4 * np.arange(len(w), dtype=np.int64)
        off = w & 0xFFFFFF
        off = np.where(off & 0x800000, off - 0x1000000, off)
        dest = va + 8 + off * 4
        kind = (w >> 24) & 0xF
        for t in targets:
            for label, hit in (("bl", (kind == 0xB) & (dest == t)), ("b", (kind == 0xA) & (dest == t)), ("ptr", w == t)):
                hits = va[hit]
                if len(hits):
                    print(f"{t:08x} {name:5}{label:4}" + " ".join(f"{h:08x}" for h in hits))


def dis(name, addr, count):
    data, base = load(name), BASES[name]
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)
    out = []
    for i in range(count):
        off = addr - base + 4 * i
        if off + 4 > len(data):
            break
        ins = next(md.disasm(data[off: off + 4], base + off), None)
        if ins is None:
            out.append(f"{base + off:08X} .word {struct.unpack_from('<I', data, off)[0]:08X}")
            continue
        line = f"{base + off:08X} {ins.mnemonic} {ins.op_str}"
        if ins.mnemonic.startswith("ldr") and "[pc, #" in ins.op_str:
            lit = off + 8 + int(ins.op_str.split("[pc, #")[1].split("]")[0], 0)
            if 0 <= lit <= len(data) - 4:
                line += f" ; ={struct.unpack_from('<I', data, lit)[0]:08X}"
        out.append(line)
    p = ROOT / "work" / "dis" / f"{name}_{addr:08x}.txt"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print(p.relative_to(ROOT).as_posix())


def main(argv):
    if argv and argv[0] == "--dis":
        a = argv[1:]
        while a:
            name, addr, count = a[0], int(a[1], 16), int(a[2])
            a = a[3:]
            dis(name, addr, count)
    else:
        xref([int(t, 16) for t in argv])


if __name__ == "__main__":
    main(sys.argv[1:])
