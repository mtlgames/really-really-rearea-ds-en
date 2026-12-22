"""nitromap.py: pictures drawn through a tile map (RCSN), for tools/gfx.py.

Entry 152 of pt.bin holds its tiles and its map; 113 and 114 hold only a map, over the tiles of 112 (which has a map
of its own too); 96 and 97 over 95. A map is 32x32 words: tile number, flips (bits 10, 11), palette (bits 12-15).
"""
import struct

import numpy as np

import nitrogfx

SHEET_OF = {96: 95, 97: 95, 113: 112, 114: 112, 152: 152}
SIZE = 32


def map_at(entry: bytes) -> int | None:
    at = nitrogfx.sections(entry).get("RCSN")
    return None if at is None else at + 0x24


def words(entry: bytes) -> np.ndarray:
    return np.frombuffer(entry, "<u2", SIZE * SIZE, map_at(entry)).copy()


def tiles(sheet: bytes) -> np.ndarray:
    t = nitrogfx.Tiles(sheet)
    n = t.size // (8 * t.bpp)
    return t.read(0, 8, 8 * n).reshape(n, 8, 8)


def read(entry: bytes, sheet: bytes) -> np.ndarray:
    """The 256x256 picture as colour numbers (palette * 16 + colour on a 16-colour sheet)."""
    bank, w = tiles(sheet), words(entry)
    out = bank[w & 1023]
    out = np.where((w & 1024 > 0)[:, None, None], out[:, :, ::-1], out)
    out = np.where((w & 2048 > 0)[:, None, None], out[:, ::-1], out)
    if nitrogfx.Tiles(sheet).bpp == 4:
        out = out + (w >> 12 << 4).astype(np.uint8)[:, None, None]
    return out.reshape(SIZE, SIZE, 8, 8).transpose(0, 2, 1, 3).reshape(SIZE * 8, SIZE * 8)


def write(number: int, entry: bytes, sheet: bytes, others: list[bytes], px: np.ndarray) -> tuple[bytes, bytes]:
    """(entry, sheet) that show px. others: the other entries with a map over this sheet, whose tiles must stay."""
    t, bank, w = nitrogfx.Tiles(sheet), tiles(sheet), words(entry)
    cells = px.reshape(SIZE, 8, SIZE, 8).transpose(0, 2, 1, 3).reshape(-1, 8, 8)
    old = read(entry, sheet).reshape(SIZE, 8, SIZE, 8).transpose(0, 2, 1, 3).reshape(-1, 8, 8)
    changed = [k for k in range(len(w)) if not np.array_equal(cells[k], old[k])]
    kept = {int(v) & 1023 for k, v in enumerate(w) if k not in set(changed)}
    for o in others:
        kept |= {int(v) & 1023 for v in words(o)}
    was = {int(w[k]) & 1023 for k in changed}
    free = sorted(n for n in range(len(bank)) if n not in kept and (n in was or (bank[n] == bank[n][0, 0]).all()))
    known = {bank[n].tobytes(): n for n in sorted(kept, reverse=True)}
    for k in changed:
        tile, pal = cells[k], 0
        if t.bpp == 4:
            pals = set((tile >> 4).reshape(-1).tolist())
            if len(pals) > 1:
                raise ValueError(f"{number}: tile {k % SIZE},{k // SIZE} mixes palettes {pals}")
            pal, tile = pals.pop(), tile & 15
        n = known.get(tile.astype(np.uint8).tobytes())
        if n is None:
            if not free:
                raise ValueError(f"{number}: the new picture needs more tiles than the sheet has free")
            n = free.pop(0)
            bank[n] = tile
            known[bank[n].tobytes()] = n
        w[k] = n | pal << 12
    t.write(0, bank.reshape(-1, 8))
    at = map_at(entry)
    if entry is sheet:
        t.entry[at:at + 2 * len(w)] = w.astype("<u2").tobytes()
        return bytes(t.entry), bytes(t.entry)
    return entry[:at] + struct.pack(f"<{len(w)}H", *w.tolist()) + entry[at + 2 * len(w):], bytes(t.entry)
