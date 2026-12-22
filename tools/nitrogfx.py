"""nitrogfx.py: pictures of data/pt.bin (NCB bundles) as palette-index arrays, and back into the same bytes.

An NCB entry holds up to six sections (offset, size pairs at 0x10): RECN cells, RNAN animation, RGCN tiles, RLCN palette.
- Screens: RGCN with a tile width and height, 8x8 tiles in reading order.
- Sprites: RGCN without a size; each RECN cell is a list of OAM entries whose tile numbers count in 128-byte steps.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass

import numpy as np

OBJ_SIZES = {(0, 0): (8, 8), (0, 1): (16, 16), (0, 2): (32, 32), (0, 3): (64, 64),
             (1, 0): (16, 8), (1, 1): (32, 8), (1, 2): (32, 16), (1, 3): (64, 32),
             (2, 0): (8, 16), (2, 1): (8, 32), (2, 2): (16, 32), (2, 3): (32, 64)}


@dataclass(frozen=True)
class Obj:
    x: int
    y: int
    w: int
    h: int
    tile: int
    hflip: bool
    vflip: bool
    pal: int
    at: int = 0     # offset of the OAM entry in the file


def sections(entry: bytes) -> dict[str, int]:
    """Section magic -> offset in the entry."""
    if entry[:4] != b"NCB\0":
        return {}
    out = {}
    for k in range(10):
        off, _size = struct.unpack_from("<II", entry, 0x10 + k * 8)
        if off != 0xFFFFFFFF:
            out[entry[off:off + 4].decode("ascii")] = off
    return out


def palette(rlcn: bytes) -> np.ndarray:
    """RLCN -> (n, 3) RGB888, scaled the way the DS shows them (0..31 -> 0..255)."""
    size = struct.unpack_from("<I", rlcn, 0x20)[0]
    raw = np.frombuffer(rlcn, "<u2", min(size, len(rlcn) - 0x28) // 2, 0x28).astype(int)
    rgb = np.stack([raw & 31, raw >> 5 & 31, raw >> 10 & 31], axis=1)
    return (rgb * 255 // 31).astype(np.uint8)


class Tiles:
    """The RGCN of an entry, writable in place. slot: which section, for entries with two (pr[0..2]: 3 tiled, 4 linear)."""

    def __init__(self, entry: bytes, slot: int | None = None):
        self.entry = bytearray(entry)
        at = sections(entry)["RGCN"] if slot is None else struct.unpack_from("<I", entry, 0x10 + slot * 8)[0]
        self.h, self.w, fmt = struct.unpack_from("<HHI", entry, at + 0x18)
        self.bpp = 8 if fmt == 4 else 4
        linear, self.size = struct.unpack_from("<II", entry, at + 0x24)
        self.linear = linear & 0xFF == 1    # slot machine banks: each OBJ is stored row by row, not in 8x8 tiles
        self.at = at + 0x30

    @property
    def is_screen(self) -> bool:
        return self.w != 0xFFFF

    def read(self, off: int, w: int, h: int) -> np.ndarray:
        """w x h pixels whose 8x8 tiles start at byte off of the tile data, in reading order."""
        if self.linear:
            raw = np.frombuffer(self.entry, np.uint8, w * h * self.bpp // 8, self.at + off)
            if self.bpp == 4:
                raw = np.stack([raw & 15, raw >> 4], axis=1)
            return raw.reshape(h, w).copy()
        bytes_per = 8 * self.bpp
        out = np.zeros((h, w), np.uint8)
        for n in range(w * h // 64):
            raw = np.frombuffer(self.entry, np.uint8, bytes_per, self.at + off + n * bytes_per)
            if self.bpp == 4:
                raw = np.stack([raw & 15, raw >> 4], axis=1).reshape(-1)
            y, x = divmod(n, w // 8)
            out[y * 8:y * 8 + 8, x * 8:x * 8 + 8] = raw.reshape(8, 8)
        return out

    def write(self, off: int, px: np.ndarray) -> None:
        h, w = px.shape
        if self.bpp == 4 and px.max() > 15:
            raise ValueError("colour index over 15 in a 16-colour picture")
        px = px.astype(np.uint8)
        if self.linear:
            blocks = px.reshape(-1)
        else:
            blocks = px.reshape(h // 8, 8, w // 8, 8).transpose(0, 2, 1, 3).reshape(-1)
        if self.bpp == 4:
            blocks = blocks[::2] | blocks[1::2] << 4
        start = self.at + off
        self.entry[start:start + len(blocks)] = blocks.tobytes()

    # screens
    def screen(self) -> np.ndarray:
        return self.read(0, self.w * 8, self.h * 8)

    def set_screen(self, px: np.ndarray) -> None:
        if px.shape != (self.h * 8, self.w * 8):
            raise ValueError(f"picture is {px.shape[::-1]}, the screen {self.w * 8}x{self.h * 8}")
        self.write(0, px)

    # sprites
    def cells(self) -> list[list[Obj]]:
        at = sections(bytes(self.entry))["RECN"]
        count, attr, data = struct.unpack_from("<HHI", self.entry, at + 0x18)
        first = at + 0x18 + data
        step = 16 if attr & 1 else 8
        oam = first + count * step
        out = []
        for c in range(count):
            n, _attr, off = struct.unpack_from("<HHI", self.entry, first + c * step)
            objs = []
            for k in range(n):
                a0, a1, a2 = struct.unpack_from("<HHH", self.entry, oam + off + k * 6)
                w, h = OBJ_SIZES[a0 >> 14, a1 >> 14]
                y = (a0 & 0xFF) - 256 if a0 & 0x80 else a0 & 0xFF
                x = (a1 & 0x1FF) - 512 if a1 & 0x100 else a1 & 0x1FF
                affine = bool(a0 & 0x100)
                if not affine and a0 & 0x200:   # switched off
                    continue
                objs.append(Obj(x, y, w, h, a2 & 0x3FF, not affine and bool(a1 & 0x1000),
                                not affine and bool(a1 & 0x2000), a2 >> 12, oam + off + k * 6))
            out.append(objs)
        return out

    def cell(self, objs: list[Obj], step: int = 128) -> tuple[np.ndarray, np.ndarray, int, int]:
        """(pixels, palette bank per pixel, left, top) of one cell; the first OAM entry is in front."""
        x0, y0 = min(o.x for o in objs), min(o.y for o in objs)
        x1, y1 = max(o.x + o.w for o in objs), max(o.y + o.h for o in objs)
        px = np.zeros((y1 - y0, x1 - x0), np.uint8)
        bank = np.zeros_like(px)
        for o in reversed(objs):
            part = self.read(o.tile * step, o.w, o.h)
            part = part[::-1] if o.vflip else part
            part = part[:, ::-1] if o.hflip else part
            at = np.s_[o.y - y0:o.y - y0 + o.h, o.x - x0:o.x - x0 + o.w]
            px[at] = np.where(part, part, px[at])
            bank[at] = np.where(part, o.pal, bank[at])
        return px, bank, x0, y0

    def move(self, o: Obj, x: int) -> None:
        """Change the x of one OAM entry."""
        a1 = struct.unpack_from("<H", self.entry, o.at + 2)[0]
        struct.pack_into("<H", self.entry, o.at + 2, a1 & ~0x1FF | x & 0x1FF)

    def hide(self, o: Obj) -> None:
        """Switch off one OAM entry (OBJ disable bit; the entry must not be rotated or scaled)."""
        a0 = struct.unpack_from("<H", self.entry, o.at)[0]
        if a0 & 0x100:
            raise ValueError("a rotated OBJ can't be switched off")
        struct.pack_into("<H", self.entry, o.at, a0 | 0x200)

    def set_cell(self, objs: list[Obj], px: np.ndarray, step: int = 128, rect=None) -> None:
        """Write a cell's picture into its tiles; with rect (x, y, w, h), only the OBJs it touches.

        Fails if the cell shows a tile twice with different pixels."""
        x0, y0 = min(o.x for o in objs), min(o.y for o in objs)
        done: dict[int, np.ndarray] = {}
        for o in objs:
            if rect and (o.x - x0 >= rect[0] + rect[2] or o.x - x0 + o.w <= rect[0]
                         or o.y - y0 >= rect[1] + rect[3] or o.y - y0 + o.h <= rect[1]):
                continue
            part = px[o.y - y0:o.y - y0 + o.h, o.x - x0:o.x - x0 + o.w]
            part = part[:, ::-1] if o.hflip else part
            part = part[::-1] if o.vflip else part
            if o.tile in done and not np.array_equal(done[o.tile], part):
                raise ValueError(f"tile {o.tile} is used twice in the cell with different pixels")
            done[o.tile] = part
            self.write(o.tile * step, part)
