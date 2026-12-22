"""pictures.py: put the redrawn pictures (gfx/*.tsv) into data/pt.bin, bk.bin and sp.bin (called by tools/build.py).

gfx.redraw() draws them; this module spreads the entries over processes, checks that they fit the game's memory, compresses
and signs them, and keeps the result in build/cache under a hash of everything the drawing depends on, so a build without a
graphics change takes no extra time.
"""
from __future__ import annotations

import hashlib
import zipfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import archive
import engine
import gfx
import insert
import nitrogfx
import nitromap

ROOT = Path(__file__).resolve().parents[1]
WORKERS = 6
PT, BK, PR, SP = (archive.ARCHIVES[f"data/{n}.bin"] for n in ("pt", "bk", "pr", "sp"))
NAMES = (PT.name, BK.name, PR.name, SP.name)
# what a picture depends on besides the dump
SOURCES = ("gfx/*.tsv", "tools/gfx*.py", "tools/nitro*.py", "tools/archive.py", "tools/engine.py", "tools/pictures.py",
           "fonts/*.ttf")
SCRATCH = 0x20000       # the game unpacks every entry into one buffer of this size (allocated at 0x020130dc)


def cache_key() -> str:
    h = hashlib.sha1()
    for pattern in SOURCES:
        for path in sorted(ROOT.glob(pattern)):
            h.update(path.name.encode() + b"\0" + path.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def buckets(rows: list[gfx.Row]) -> list[list[gfx.Row]]:
    """Rows grouped by what has to be drawn together: one entry, or the pictures that share a tile sheet."""
    out = defaultdict(list)
    for r in rows:
        out[nitromap.SHEET_OF.get(r.entry, r.entry)].append(r)
    return sorted(out.values(), key=len, reverse=True)      # long ones first keeps the workers evenly busy


def no_room(entry: int, data: bytes) -> str:
    """Does the entry still fit in the memory the game gives it? Returns the complaint."""
    if len(data) > SCRATCH:
        return f"{gfx.name_of(entry)}: {len(data):#x} bytes unpacked, the game's buffer holds {SCRATCH:#x}"
    if entry >= gfx.BK or "RGCN" not in nitrogfx.sections(data):
        return ""
    old, new = (nitrogfx.Tiles(d).size for d in (gfx.load(entry), data))
    room = engine.BANK_ROOM.get(entry, old)
    return f"{entry}: {new:#x} bytes of tiles, there is room for {room:#x} (engine.BANK_ROOM)" if new > room else ""


def draw(rows: list[gfx.Row]) -> tuple[dict[int, bytes], list[str]]:
    """entry -> compressed and signed bytes, and what went wrong."""
    try:
        new = gfx.redraw(rows)
    except ValueError as err:
        return {}, [str(err)]
    tight = [err for e, d in new.items() if (err := no_room(e, d))]
    return {e: archive.sign_block(archive.lz10_compress(d)) for e, d in new.items() if not tight}, tight


def redrawn() -> dict[int, bytes]:
    path = insert.CACHE / f"pictures-{cache_key()}.zip"
    if path.exists():
        with zipfile.ZipFile(path) as z:
            return {int(n): z.read(n) for n in z.namelist()}
    out, errors = {}, []
    with ProcessPoolExecutor(WORKERS) as pool:
        for part, err in pool.map(draw, buckets(gfx.all_rows())):
            out |= part
            errors += err
    if errors:
        raise ValueError("pictures:\n" + "\n".join(errors))
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part")
    with zipfile.ZipFile(part, "w") as z:
        for e, packed in sorted(out.items()):
            z.writestr(str(e), packed)
    part.replace(path)      # a build that is stopped halfway leaves no broken cache
    return out


def pause_buttons(bank: bytes, was: bytes, resident: bytes) -> bytes:
    """pr[2], always in memory, has its own copy of the pause menu buttons of pt[166], as tiles (section 3) and row by row
    (section 4). bank, was: pt[166] redrawn and original."""
    new, old = nitrogfx.Tiles(bank), nitrogfx.Tiles(was)
    for slot in (3, 4):
        t = nitrogfx.Tiles(resident, slot)
        for k in range(6):
            mine, theirs = t.cells()[6 + k], old.cells()[32 + k]
            if not np.array_equal(t.cell(mine)[0], old.cell(theirs)[0]):
                raise ValueError(f"pr[2].{6 + k} is not the button pt[166].{32 + k}")
            t.set_cell(mine, new.cell(new.cells()[32 + k])[0])
        resident = bytes(t.entry)
    return resident


def insert_pictures(img: engine.Image, blobs: dict[str, bytes]) -> tuple[dict[str, bytes], int]:
    """blobs: the four archives of the dump. Writes their tables into the ARM9 image, returns the archives and a count."""
    new = redrawn()
    out = {}
    entries = archive.unpack_archive(bytes(img.data), blobs[PR.name], PR)
    buttons = pause_buttons(archive.lz10_decompress(new[166]), gfx.load(166), archive.lz10_decompress(entries[2]))
    packed = archive.lz10_compress(buttons)
    entries[2] = packed + bytes(-len(packed) % 4)       # pr[0..6] have no checksum of their own
    out[PR.name], table = archive.pack_archive(entries, PR)
    img.put(PR.table_va, table)
    for spec, first in ((PT, 0), (BK, gfx.BK), (SP, gfx.SP)):
        entries = archive.unpack_archive(bytes(img.data), blobs[spec.name], spec)
        for e, packed in new.items():
            if e // gfx.BK == first // gfx.BK:
                entries[e - first] = packed
        out[spec.name], table = archive.pack_archive(entries, spec)
        img.put(spec.table_va, table)
    return out, len(new)
