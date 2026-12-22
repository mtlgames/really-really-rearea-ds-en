"""archive.py: archive unpack/repack, Nintendo LZ10 codec, and ITCM file checksum for ReaRea DS (BRRJ).

All five NitroFS archives (bk, sp, pr, pt, sc) and the font files (LC12, lt12, ipl) are checked by the
ITCM routine at 0x01ff8000 (called through ARM9 0x020014dc):
  - Entry-checked (0x200-aligned, padded via ((size + 0x10) + 0x1ff) & ~0x1ff, u32 LE sum in last 4 B):
    sc.bin (240/240), pt.bin (1315/1315), bk.bin (445/445), sp.bin (406/406), pr.bin[7..13] (7/7).
  - Whole-file checked (same checksum in last 4 B of file):
    sc.bin, pr.bin, LC12.bin, lt12.bin, ipl.bin.

LZ10 streams match Nintendo's MI_CompressLZ byte-for-byte: greedy earliest longest match, disp >= 2.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass

import ndspy.lz10

ARM9_BASE = 0x02000000
CHECKSUM_INIT = 0x11111111


@dataclass(frozen=True)
class ArchiveSpec:
    name: str
    table_va: int
    count: int
    align: int
    entry_signed_from: int  # first entry index carrying the 0x01ff8000 trailer (count = none)
    file_signed: bool
    file_extra_pad: int = 0


ARCHIVES: dict[str, ArchiveSpec] = {
    "data/bk.bin": ArchiveSpec("data/bk.bin", 0x02048E2C, 445, 0x200, 0, False),
    "data/sp.bin": ArchiveSpec("data/sp.bin", 0x0204817C, 406, 0x200, 0, False),
    "data/pr.bin": ArchiveSpec("data/pr.bin", 0x02046E4C, 14, 1, 7, True),
    "data/pt.bin": ArchiveSpec("data/pt.bin", 0x02049C14, 1315, 0x200, 0, False),
    "data/sc.bin": ArchiveSpec("data/sc.bin", 0x02046EBC, 240, 0x200, 0, True, file_extra_pad=0x200),
}

WHOLE_FILE_SIGNED = (
    "data/sc.bin",
    "data/pr.bin",
    "data/LC12.bin",
    "data/lt12.bin",
    "data/ipl.bin",
)


def file_checksum(data: bytes | bytearray) -> int:
    """Compute the 32-bit checksum checked by ITCM 0x01ff8000(buf, len)."""
    s = CHECKSUM_INIT
    rem = len(data) - 16
    pos = 0
    while rem > 0:
        a, b, c, d = struct.unpack_from("<4I", data, pos)
        s = (s + a + b + c + d) & 0xFFFFFFFF
        pos += 16
        rem -= 16
    return s


def verify_checksum(data: bytes | bytearray) -> bool:
    """Return True if data ends with the matching ITCM 0x01ff8000 checksum."""
    return len(data) >= 4 and struct.unpack_from("<I", data, len(data) - 4)[0] == file_checksum(data)


def sign_block(payload: bytes, *, align: int = 0x200, min_gap: int = 0x10) -> bytes:
    """Zero-pad payload to align with at least min_gap trailing bytes and write the 0x01ff8000 checksum."""
    size = ((len(payload) + min_gap) + (align - 1)) & ~(align - 1)
    out = bytearray(size)
    out[: len(payload)] = payload
    struct.pack_into("<I", out, size - 4, file_checksum(out))
    return bytes(out)


def resign(blob: bytes) -> bytes:
    """Recompute the trailing checksum of a file whose size stays the same (the fonts)."""
    out = bytearray(blob)
    struct.pack_into("<I", out, len(out) - 4, file_checksum(out))
    return bytes(out)


def lz10_stream_len(buf: bytes) -> int:
    """Return exact encoded byte length of an LZ10 stream (ignoring trailing padding/checksum)."""
    if not buf or (buf[0] & 0xF0) != 0x10:
        raise ValueError("not an LZ10 stream")
    target = struct.unpack_from("<I", buf, 0)[0] >> 8
    pos = 4
    out_len = 0
    while out_len < target:
        flags = buf[pos]
        pos += 1
        for bit in range(8):
            if out_len >= target:
                break
            if flags & (0x80 >> bit):
                hi = buf[pos]
                pos += 2
                out_len += (hi >> 4) + 3
            else:
                pos += 1
                out_len += 1
    return pos


def lz10_decompress(buf: bytes) -> bytes:
    """Decompress a Nitro LZ10 stream."""
    return bytes(ndspy.lz10.decompress(buf))


def lz10_compress(data: bytes) -> bytes:
    """Compress with greedy earliest longest match and disp >= 2 (byte-exact with MI_CompressLZ)."""
    n = len(data)
    out = bytearray(struct.pack("<I", (n << 8) | 0x10))
    pos = 0
    while pos < n:
        flag_pos = len(out)
        out.append(0)
        flags = 0
        for bit in range(8):
            if pos >= n:
                break
            best_len = 0
            best_disp = 0
            win_start = max(0, pos - 0x1000)
            max_len = min(18, n - pos)
            if max_len >= 3 and pos >= 2:
                pat3 = data[pos : pos + 3]
                search = win_start
                limit3 = pos - 3
                while search <= limit3:
                    idx = data.find(pat3, search, pos)
                    if idx < 0:
                        break
                    disp = pos - idx
                    length = 3
                    while length < max_len and data[pos + length] == data[pos + length - disp]:
                        length += 1
                    if length > best_len:
                        best_len = length
                        best_disp = disp
                        if length == 18:
                            break
                    search = idx + 1
                if best_len < max_len:
                    length = 0
                    while length < max_len and data[pos + length] == data[pos + length - 2]:
                        length += 1
                    if length >= 3 and length > best_len:
                        best_len = length
                        best_disp = 2
            if best_len >= 3:
                flags |= 0x80 >> bit
                out.append(((best_len - 3) << 4) | ((best_disp - 1) >> 8))
                out.append((best_disp - 1) & 0xFF)
                pos += best_len
            else:
                out.append(data[pos])
                pos += 1
        out[flag_pos] = flags
    return bytes(out)


def read_table(arm9_dec: bytes, spec: ArchiveSpec) -> list[tuple[int, int]]:
    """Read (offset, size) pairs for spec from decompressed ARM9 bytes."""
    off = spec.table_va - ARM9_BASE
    return [struct.unpack_from("<II", arm9_dec, off + i * 8) for i in range(spec.count)]


def unpack_archive(arm9_dec: bytes, blob: bytes, spec: ArchiveSpec) -> list[bytes]:
    """Slice raw archive entries using its ARM9 offset/size table."""
    return [blob[off : off + size] for off, size in read_table(arm9_dec, spec)]


def pack_archive(raw_entries: list[bytes], spec: ArchiveSpec) -> tuple[bytes, bytes]:
    """Pack raw (already encoded/padded/signed) entries into (archive_blob, arm9_table_bytes)."""
    if len(raw_entries) != spec.count:
        raise ValueError(f"{spec.name}: expected {spec.count} entries, got {len(raw_entries)}")
    out = bytearray()
    table = bytearray(spec.count * 8)
    for i, entry in enumerate(raw_entries):
        if spec.align > 1 and (len(out) % spec.align):
            out.extend(bytes(spec.align - (len(out) % spec.align)))
        struct.pack_into("<II", table, i * 8, len(out), len(entry))
        out.extend(entry)
    if spec.file_signed:
        if spec.file_extra_pad:
            out.extend(bytes(spec.file_extra_pad))
        out = bytearray(sign_block(bytes(out), align=0x200, min_gap=0x10))
    return bytes(out), bytes(table)


def repack_entry_lz10(raw_entry: bytes, *, signed: bool, align: int = 0x200) -> bytes:
    """Decompress then recompress an LZ10 entry, preserving its padding/checksum contract."""
    dec = lz10_decompress(raw_entry)
    comp = lz10_compress(dec)
    if signed:
        return sign_block(comp, align=align, min_gap=0x10)
    # pr.bin[0..5] are 4-byte zero-padded with no trailer
    pad = (-len(comp)) & 3
    return comp + bytes(pad)
