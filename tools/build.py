"""build.py: rom/<dump> -> build/rearea_en.nds. Refuses any dump not listed in rom.sha1.

No edits are applied yet, so the output is byte-identical to the dump (tests/test_build.py).
Later phases add their steps to apply()."""
import hashlib
from pathlib import Path

import ndspy.rom

import check_rom
import ndsrom

ROOT = Path(__file__).resolve().parents[1]
ROM = ROOT / "rom" / "Really Really! - ReaRea DS (Japan).nds"
OUT = ROOT / "build" / "rearea_en.nds"


def apply(rom):
    """Every change to the game goes here, on the ndspy ROM object."""


def build(orig):
    rom = ndspy.rom.NintendoDSRom(orig)
    apply(rom)
    return ndsrom.save(rom, orig)


def main():
    check_rom.check()
    out = build(ROM.read_bytes())
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_bytes(out)
    print(f"{OUT.relative_to(ROOT).as_posix()}  {len(out)} bytes  sha1 {hashlib.sha1(out).hexdigest()}")


if __name__ == "__main__":
    main()
