"""nitrocell.py: give sprite cells of an NCB entry new OBJ lists and more tiles (nitrogfx.py edits them in place).

rebuild()  new OAM lists for some cells, extra tile bytes at the end of the tile data
widen()    a label at a new width: text OBJs alone, or in front of a plate made of end pieces and repeated middle pieces
"""
import struct

import nitrogfx

STEP = 128      # bytes per tile number
WIDTHS = {32: (1, 2), 16: (0, 1), 8: (2, 0)}    # OBJ width -> shape, size, all 16 high


def oam_words(entry: bytes, obj: nitrogfx.Obj) -> tuple[int, int, int]:
    return struct.unpack_from("<HHH", entry, obj.at)


def put_x(words, x: int):
    a0, a1, a2 = words
    return a0, a1 & ~0x1FF | x & 0x1FF, a2


def shift(entry: bytes, cells: list[int], dx: int) -> bytes:
    """Move every OBJ of `cells` horizontally by dx pixels in place (0 extra tile bytes)."""
    e = bytearray(entry)
    all_cells = nitrogfx.Tiles(entry).cells()
    for c in cells:
        for o in all_cells[c]:
            a0, a1, a2 = put_x(oam_words(entry, o), o.x + dx)
            struct.pack_into("<HHH", e, o.at, a0, a1, a2)
    return bytes(e)


def add_solid(entry: bytes, cells: list[int], x: int, y: int, w: int, h: int, idx: int) -> bytes:
    """Append one solid w x h (h=16) 8bpp tile of palette index `idx` and add its OBJ at (x, y) behind `cells`."""
    t = nitrogfx.Tiles(entry)
    tile = t.size // STEP
    all_cells = t.cells()
    shape, size = WIDTHS[w]
    new_cells = {}
    for c in cells:
        objs = all_cells[c]
        a0, a1, a2 = oam_words(entry, objs[0])
        na0 = (a0 & ~0xC0FF) | (shape << 14) | (y & 0xFF)
        na1 = (a1 & ~0xC1FF) | (size << 14) | (x & 0x1FF)
        na2 = (a2 & ~0x03FF) | tile
        new_cells[c] = [oam_words(entry, o) for o in objs] + [(na0, na1, na2)]
    return rebuild(entry, new_cells, bytes([idx]) * (w * h))


def rebuild(entry: bytes, cells: dict[int, list[tuple[int, int, int]]], tiles: bytes = b"") -> bytes:
    """cells: number -> OAM words in drawing order (first = front). Their lists go to the end of the pool."""
    e = bytearray(entry)
    recn = nitrogfx.sections(entry)["RECN"]
    kbec = recn + 0x10
    count, attr, data = struct.unpack_from("<HHI", e, kbec + 8)
    first = kbec + 8 + data
    step = 16 if attr & 1 else 8
    pool = first + count * step
    kbec_size = struct.unpack_from("<I", e, kbec + 4)[0]
    end = kbec + kbec_size
    extra = bytearray()
    for c, words in cells.items():
        at = first + c * step
        struct.pack_into("<H", e, at, len(words))
        struct.pack_into("<I", e, at + 4, end - pool + len(extra))
        extra += b"".join(struct.pack("<HHH", *w) for w in words)
    extra += b"\0" * (-len(extra) % 4)
    e[end:end] = extra
    struct.pack_into("<I", e, kbec + 4, kbec_size + len(extra))
    struct.pack_into("<I", e, recn + 8, struct.unpack_from("<I", e, recn + 8)[0] + len(extra))
    for k in range(6):
        off, size = struct.unpack_from("<II", e, 0x10 + k * 8)
        if off == 0xFFFFFFFF:
            continue
        if off == recn:
            struct.pack_into("<I", e, 0x14 + k * 8, size + len(extra))
        elif off > recn:
            struct.pack_into("<I", e, 0x10 + k * 8, off + len(extra))
    if tiles:
        s = nitrogfx.sections(bytes(e))
        rgcn = s["RGCN"]
        size = struct.unpack_from("<I", e, rgcn + 0x28)[0]
        tiles += b"\0" * (-len(tiles) % STEP)
        at = rgcn + 0x30 + size
        e[at:at] = tiles
        struct.pack_into("<I", e, rgcn + 0x28, size + len(tiles))
        for f in (rgcn + 8, rgcn + 0x14):       # section size, RAHC size
            struct.pack_into("<I", e, f, struct.unpack_from("<I", e, f)[0] + len(tiles))
        for k in range(6):
            off, sec = struct.unpack_from("<II", e, 0x10 + k * 8)
            if off == rgcn:
                struct.pack_into("<I", e, 0x14 + k * 8, sec + len(tiles))
            elif off != 0xFFFFFFFF and off > rgcn:
                struct.pack_into("<I", e, 0x10 + k * 8, off + len(tiles))
    struct.pack_into("<I", e, 4, len(e))
    return bytes(e)


def widen(entry: bytes, cells: list[int], text: list[int], width: int, shift: int = 0, keep: bool = False) -> bytes:
    """Make the text part of a label `width` pixels (a multiple of 8). cells = the cell and its twins (same tiles);
    text = numbers of its text OBJs; the others are its plate, if it has one. The label keeps its centre, moved by shift.
    Tiles that other cells use too are left to them. keep = leave the other OBJs as they are, behind the text."""
    if width % 8:
        raise ValueError(f"wide={width} is not a multiple of 8")
    t = nitrogfx.Tiles(entry)
    all_cells = t.cells()
    shared = {o.tile for c, objs in enumerate(all_cells) if c not in cells for o in objs}
    free: dict[int, list[int]] = {32: [], 16: [], 8: []}
    for k in text:
        o = all_cells[cells[0]][k]
        if o.h != 16 or o.w not in free:
            raise ValueError("wide= needs text OBJs 16 pixels high and at most 32 wide")
        if o.tile not in shared:
            free[o.w].append(o.tile)
    parts, left, new_tiles = [], width, 0
    top = t.size // STEP
    for w in (32, 16, 8):
        while left >= w:
            if free[w]:
                tile = free[w].pop(0)
            else:
                tile = top + new_tiles
                new_tiles += (w * 16 * t.bpp // 8 + STEP - 1) // STEP
            parts.append((w, tile))
            left -= w
    if top + new_tiles > 1024:
        raise ValueError("the bank has more than 1024 tile numbers")
    lists = {}
    for c in cells:
        objs = all_cells[c]
        tx = [objs[k] for k in text]
        plate = [o for k, o in enumerate(objs) if k not in text]
        old = sum(o.w for o in tx)
        x0 = min(o.x for o in tx) + (old - width) // 2 + shift
        a0, a1, a2 = oam_words(entry, tx[0])
        words, x = [], x0
        for w, tile in parts:
            shape, size = WIDTHS[w]
            words.append(put_x((a0 & 0x3FFF | shape << 14, a1 & 0x3FFF | size << 14, a2 & ~0x3FF | tile), x))
            x += w
        if keep or not plate:
            lists[c] = words + [oam_words(entry, o) for o in plate]
            continue
        lo, hi =min(plate, key=lambda o: o.x), max(plate, key=lambda o: o.x + o.w)
        half = (width - old) // 2
        lx, hx = lo.x - half + shift, hi.x + (width - old - half) + shift
        middle = [o for o in plate if o not in (lo, hi)]
        if middle:
            m = middle[0]
            if any(o.tile != m.tile for o in middle):
                raise ValueError("the plate has different middle pieces")
            start, stop = lx + lo.w, hx
            x = start
            while x < stop:
                words.append(put_x(oam_words(entry, m), max(min(x, stop - m.w), lx) if stop - start >= m.w else x))
                x += m.w
        words += [put_x(oam_words(entry, hi), hx), put_x(oam_words(entry, lo), lx)]
        lists[c] = words
    return rebuild(entry, lists, bytes(new_tiles * STEP))
