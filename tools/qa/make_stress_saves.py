"""Build Phase 8 stress saves in work/saves/ from game-written work/saves/base.dsv.

- stress_widest.dsv: all 25 save slots populated (page 1 & page 5 carry the widest slot_title
  blocks: 193, 160, 234, 237, 179; playtimes 999:59, 00:00, 00:01, 123:45), all CGs /
  memories / keywords unlocked, clear flag set, max coins (999999).
- stress_fresh.dsv: 00:00 play time, block 0, no unlocks, 0 coins (tests locked/empty lists).
"""
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "debug"))
import save as save_mod  # noqa: E402

BASE = ROOT / "work" / "saves" / "base.dsv"
OUT_DIR = ROOT / "work" / "saves"

# Widest slot_title block IDs (verified via boxes/width scan) + edge playtimes (minutes)
WIDEST_SLOTS = [
    (0, None, 999 * 60 + 59),  # keep base.dsv's live block so Continue loads cleanly + max time 999:59
    (1, 193, 0),               # "The Sleeping Princess with Twin Tails" + 00:00
    (2, 160, 1),               # "A Koyo Town the Girl Never Came To" + 00:01
    (3, 234, 123),             # "Memory: A New Member of the Family" + 02:03
    (4, 237, 59999),           # "Memory: From Now On, and Until Now" + 999:59
]


def copy_slot(buf: bytearray, src_bytes: bytes, dst_logical: int, block: int | None, minutes: int) -> None:
    dst_off = dst_logical * save_mod.SLOT_SIZE
    buf[dst_off : dst_off + save_mod.SLOT_SIZE] = src_bytes
    buf[dst_off + 0x4C] = dst_logical
    buf[dst_off + 0x4D] = 1
    buf[dst_off + 0x4E] = dst_logical
    if block is not None:
        struct.pack_into("<H", buf, dst_off + 0x30, block)
        struct.pack_into("<H", buf, dst_off + save_mod.BODY_OFF + 0x30, block)
        struct.pack_into("<H", buf, dst_off + save_mod.BODY_OFF + 0xB6, block)
        struct.pack_into("<H", buf, dst_off + 0x32, 0)
        struct.pack_into("<H", buf, dst_off + save_mod.BODY_OFF + 0x32, 0)
    frames = minutes * 60 * 60
    struct.pack_into("<I", buf, dst_off + 0x08, frames)
    struct.pack_into("<I", buf, dst_off + save_mod.BODY_OFF + 0x08, frames)
    save_mod.fix_slot_checksums(buf, dst_logical)


def make_stress_widest() -> Path:
    buf, footer = save_mod.split_dsv(BASE.read_bytes())
    src_phys = save_mod.latest_phys_slot(buf, 0)
    src_bytes = bytes(buf[src_phys * save_mod.SLOT_SIZE : (src_phys + 1) * save_mod.SLOT_SIZE])
    # Clear bank B mirrors so bank A slots 0..24 are unambiguous latest
    for s in range(save_mod.SLOT_COUNT):
        boff = (s + save_mod.SLOT_COUNT) * save_mod.SLOT_SIZE
        buf[boff : boff + save_mod.SLOT_SIZE] = b"\x00" * save_mod.SLOT_SIZE
    # Populate all 25 slots (page 1..5); slots 0..4 and 20..24 get the widest stress entries
    widest_map = {s: (b, m) for s, b, m in WIDEST_SLOTS}
    for s in range(save_mod.SLOT_COUNT):
        if s in widest_map:
            blk, mins = widest_map[s]
        elif s >= 20:
            blk, mins = WIDEST_SLOTS[s - 20][1], WIDEST_SLOTS[s - 20][2]
        else:
            blk, mins = (s * 11) % 238, s * 61
        copy_slot(buf, src_bytes, s, blk, mins)
    sys_off = save_mod.latest_sys_off(buf)
    for i in range(0x900):
        buf[sys_off + i] = 0xFF
    struct.pack_into("<I", buf, sys_off + 0x960, 999999)
    buf[sys_off + 0x965] = 1
    save_mod.fix_sys_checksum(buf, sys_off)
    out = OUT_DIR / "stress_widest.dsv"
    out.write_bytes(bytes(buf) + footer)
    print(f"wrote {out} (25 slots, unlocked, 999999 coins)")
    return out


def make_stress_fresh() -> Path:
    out = OUT_DIR / "stress_fresh.dsv"
    save_mod.edit_save(BASE, out, logical_slot=0, block=0, line=0, minutes=0, unlock_all=False, clear_flag=True)
    return out


def main() -> None:
    if not BASE.exists():
        sys.exit(f"missing base save: {BASE}")
    make_stress_widest()
    make_stress_fresh()


if __name__ == "__main__":
    main()
