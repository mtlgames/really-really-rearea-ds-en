"""Save editor for Really? Really! ReaRea DS (BRRJ) DeSmuME .dsv / raw 64 KiB saves.

Always start from a game-written base save (work/saves/base.dsv), never zeros.
See tools/debug/save_layout.md for the verified field map.

Usage:
    python -X utf8 tools/debug/save.py work/saves/base.dsv --out work/saves/edited.dsv \\
        --slot 0 --block 10 --line 0 --minutes 120 --unlock-all --clear
"""
import argparse
import struct
from pathlib import Path

DSV_MARKER = b"|<--Snip"
RAW_SIZE = 0x10000
SLOT_SIZE = 0x320
SLOT_COUNT = 25
SYS_A = 0x9C40
SYS_B = 0xAC70
SYS_LEN = 0x96C
SYS_CRC_LEN = 0x96A
HDR_CRC_LEN = 0x52
BODY_OFF = 0x54
BODY_CRC_LEN = 0x242


def rearea_checksum(data: bytes) -> int:
    s = (0x5555 + sum(data)) & 0xFFFF
    return ((s << 4) | (s >> 12)) & 0xFFFF


def split_dsv(raw: bytes) -> tuple[bytearray, bytes]:
    idx = raw.find(DSV_MARKER)
    if idx >= 0:
        return bytearray(raw[:idx]), raw[idx:]
    return bytearray(raw), b""


def latest_phys_slot(buf: bytearray, logical_slot: int) -> int:
    a = logical_slot
    b = logical_slot + SLOT_COUNT
    oa, ob = a * SLOT_SIZE, b * SLOT_SIZE
    valid_a = buf[oa + 0x48 : oa + 0x4C] == b"REY\x00" and buf[oa + 0x4C] == logical_slot
    valid_b = buf[ob + 0x48 : ob + 0x4C] == b"REY\x00" and buf[ob + 0x4C] == logical_slot
    if valid_a and valid_b:
        return b if buf[ob + 0x4D] >= buf[oa + 0x4D] else a
    if valid_b:
        return b
    return a


def latest_sys_off(buf: bytearray) -> int:
    sa, sb = buf[SYS_A + 0x969], buf[SYS_B + 0x969]
    if sa == 0 and sb == 0xFF:
        return SYS_A
    if sb == 0 and sa == 0xFF:
        return SYS_B
    return SYS_A if sa >= sb else SYS_B


def fix_slot_checksums(buf: bytearray, phys_slot: int) -> None:
    off = phys_slot * SLOT_SIZE
    hdr_crc = rearea_checksum(buf[off : off + HDR_CRC_LEN])
    struct.pack_into("<H", buf, off + HDR_CRC_LEN, hdr_crc)
    body_crc = rearea_checksum(buf[off + BODY_OFF : off + BODY_OFF + BODY_CRC_LEN])
    struct.pack_into("<H", buf, off + BODY_OFF + BODY_CRC_LEN, body_crc)


def fix_sys_checksum(buf: bytearray, sys_off: int) -> None:
    crc = rearea_checksum(buf[sys_off : sys_off + SYS_CRC_LEN])
    struct.pack_into("<H", buf, sys_off + SYS_CRC_LEN, crc)


def edit_save(
    base_path: Path,
    out_path: Path,
    *,
    logical_slot: int = 0,
    block: int | None = None,
    line: int | None = None,
    minutes: int | None = None,
    unlock_all: bool = False,
    clear_flag: bool = False,
    verify_only: bool = False,
) -> None:
    buf, footer = split_dsv(base_path.read_bytes())
    if len(buf) != RAW_SIZE:
        raise ValueError(f"Expected {RAW_SIZE} raw save bytes, got {len(buf)}")

    phys = latest_phys_slot(buf, logical_slot)
    off = phys * SLOT_SIZE
    sys_off = latest_sys_off(buf)

    if verify_only:
        hdr_ok = struct.unpack_from("<H", buf, off + HDR_CRC_LEN)[0] == rearea_checksum(buf[off : off + HDR_CRC_LEN])
        body_ok = struct.unpack_from("<H", buf, off + BODY_OFF + BODY_CRC_LEN)[0] == rearea_checksum(
            buf[off + BODY_OFF : off + BODY_OFF + BODY_CRC_LEN]
        )
        sys_ok = struct.unpack_from("<H", buf, sys_off + SYS_CRC_LEN)[0] == rearea_checksum(
            buf[sys_off : sys_off + SYS_CRC_LEN]
        )
        blk = struct.unpack_from("<H", buf, off + 0x30)[0]
        ln = struct.unpack_from("<H", buf, off + 0x32)[0]
        frames = struct.unpack_from("<I", buf, off + 0x08)[0]
        print(
            f"slot={logical_slot} (phys={phys}) block={blk} line={ln} frames={frames} "
            f"hdr_crc={hdr_ok} body_crc={body_ok} sys@{hex(sys_off)}_crc={sys_ok}"
        )
        if not (hdr_ok and body_ok and sys_ok):
            raise SystemExit(1)
        return

    if buf[off + 0x48 : off + 0x4C] != b"REY\x00" or buf[off + 0x4C] != logical_slot:
        raise ValueError(f"Base save logical slot {logical_slot} is empty or invalid (phys {phys})")

    if block is not None:
        if not (0 <= block < 240):
            raise ValueError(f"Block ID out of range: {block}")
        struct.pack_into("<H", buf, off + 0x30, block)
        struct.pack_into("<H", buf, off + BODY_OFF + 0x30, block)
        struct.pack_into("<H", buf, off + BODY_OFF + 0xB6, block)

    if line is not None:
        struct.pack_into("<H", buf, off + 0x32, line)
        struct.pack_into("<H", buf, off + BODY_OFF + 0x32, line)

    if minutes is not None:
        frames = minutes * 60 * 60
        struct.pack_into("<I", buf, off + 0x08, frames)
        struct.pack_into("<I", buf, off + BODY_OFF + 0x08, frames)

    if unlock_all:
        # Fill unlock bitfields (CGs, memories, keywords) in active system save
        for i in range(0x00, 0x900):
            buf[sys_off + i] = 0xFF
        buf[sys_off + 0x965] = 1

    if clear_flag:
        buf[sys_off + 0x965] = 1

    fix_slot_checksums(buf, phys)
    fix_sys_checksum(buf, sys_off)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(bytes(buf) + footer)
    print(f"wrote {out_path} ({len(buf) + len(footer)} bytes, phys={phys}, sys@{hex(sys_off)})")


def main() -> None:
    p = argparse.ArgumentParser(description="Edit Really? Really! ReaRea DS save files.")
    p.add_argument("base", type=Path, help="Game-written base .dsv or raw .sav")
    p.add_argument("--out", type=Path, help="Output .dsv or .sav path")
    p.add_argument("--slot", type=int, default=0, help="Logical save slot 0..24")
    p.add_argument("--block", type=int, help="sc.bin script block ID (0..239)")
    p.add_argument("--line", type=int, help="Line / resume index")
    p.add_argument("--minutes", type=int, help="Play time in minutes")
    p.add_argument("--unlock-all", action="store_true", help="Set all system unlock bits (CG/memories/keywords)")
    p.add_argument("--clear", action="store_true", help="Set game clear flag")
    p.add_argument("--verify", action="store_true", help="Verify checksums only")
    args = p.parse_args()
    if not args.verify and args.out is None:
        p.error("--out is required unless --verify is set")
    edit_save(
        args.base,
        args.out or args.base,
        logical_slot=args.slot,
        block=args.block,
        line=args.line,
        minutes=args.minutes,
        unlock_all=args.unlock_all,
        clear_flag=args.clear,
        verify_only=args.verify,
    )


if __name__ == "__main__":
    main()
