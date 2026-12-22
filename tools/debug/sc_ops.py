"""sc_ops.py: list the commands of story script blocks, to see how a scene branches and where it hands over.

  python -X utf8 tools/debug/sc_ops.py 20 21          every command except pictures, sound and waits, with the lines between
  python -X utf8 tools/debug/sc_ops.py --all 20       every command
  python -X utf8 tools/debug/sc_ops.py --find ff70    the blocks that hold a command, with its arguments

Reads the dump. Offsets are from the block's label table (body offset), as in script/sc/*.json `off` - 0x880.
"""
import struct
import sys
from pathlib import Path

import ndspy.codeCompression
import ndspy.rom

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "tools"))
import archive  # noqa: E402
from extract import SC_BODY_BASE, SC_OP_WORDS  # noqa: E402

FLOW = {0xFF27, 0xFF2D, 0xFF2E, 0xFF2F, 0xFF5F, 0xFF70, 0xFF71, 0xFF73, 0xFF7B, 0xFF7D, 0xFF7F, 0xFFEC, 0xFFEF, 0xFFED, 0xFFEE,
        0xFFDB, 0xFFFD, 0xFFFF}


def blocks():
    rom = ndspy.rom.NintendoDSRom.fromFile(str(next((ROOT / "rom").glob("*.nds"))))
    arm9 = ndspy.codeCompression.decompress(rom.arm9)
    raw = archive.unpack_archive(arm9, rom.getFileByName("data/sc.bin"), archive.ARCHIVES["data/sc.bin"])
    return [archive.lz10_decompress(r) for r in raw]


def walk(dec):
    """(offset, opcode, argument words) of one block; a line is opcode 0xfff0 with its number."""
    sub_off, ns = struct.unpack_from("<2I", dec, 0x88)
    subs = {v for si in range(ns) for v in struct.unpack_from("<8I", dec, 0x80 + sub_off + si * 0x20)[1:] if v}
    body = dec[SC_BODY_BASE:]
    words = struct.unpack_from(f"<{len(body) // 2}H", body, 0)
    pos = struct.unpack_from("<I", body, 0)[0] // 2
    while pos < len(words):
        w, p = words[pos], pos + 1
        if pos * 2 in subs:
            p = words.index(0xFFFF, pos) + 3
            yield pos * 2, "choice", words[p - 2:p]
        elif w == 0xFFF0:
            while words[p] not in (0xFFFB, 0xFFFD):
                p += 1
            p += 1
            yield pos * 2, w, (words[pos + 1],)
        elif w in (0xFF2B, 0xFFDE):
            p = words.index(0xFFFF, pos) + 1
            yield pos * 2, w, ()
        else:
            p = pos + SC_OP_WORDS.get(w, 1)
            yield pos * 2, w, words[pos + 1:p]
        pos = p


def main(argv):
    if not argv:
        sys.exit(__doc__)
    decs = blocks()
    if argv[0] == "--find":
        op = int(argv[1], 16)
        for b, dec in enumerate(decs):
            hits = [" ".join(f"{a:x}" for a in args) for _, w, args in walk(dec) if w == op]
            if hits:
                print(f"{b}: {', '.join(hits)}")
        return
    everything = argv[0] == "--all"
    for b in map(int, argv[1:] if everything else argv):
        dec = decs[b]
        n = struct.unpack_from("<I", dec, SC_BODY_BASE)[0] // 4
        labels = struct.unpack_from(f"<{n}I", dec, SC_BODY_BASE)
        used = [f"{i}={v:x}" for i, v in enumerate(labels) if v]
        print(f"== block {b}: labels {' '.join(used)}")
        lines = 0
        for off, w, args in walk(dec):
            if w == 0xFFF0:
                lines += 1
                continue
            if not everything and w not in FLOW and w != "choice":
                continue
            if lines:
                print(f"   ... {lines} lines")
                lines = 0
            name = w if isinstance(w, str) else f"{w:04x}"
            print(f"  {off:05x} {name} {' '.join(f'{a:x}' for a in args)}")
        if lines:
            print(f"   ... {lines} lines")


if __name__ == "__main__":
    main(sys.argv[1:])
