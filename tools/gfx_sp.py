"""gfx_sp.py: data/sp.bin pictures as palette pictures, for tools/gfx.py: standing characters (0..317) and the notices
that slide in over the story (318..405).

Entry: "MAP\\0", then u16s. [0] offset of the end of the piece list, [1] number of 16x16 pieces, [11] not 0 when the entry has a
second list (a character's faces), [12] [13] size of the sheet. At 0x30 the pieces: u16 x, y of each on a 256x256 canvas,
in the order they lie on the sheet. At 0x400 the sheet, a DS 4x4-compressed texture like those of bk.bin.
Only the 4x4 blocks that changed are encoded again. Colours no block uses any more are dropped, so an entry stays small.
"""
import struct

import numpy as np

import gfx_flat
import gfx_survey

HEAD = 0x400
CLEAR = (0, 255, 0)         # how a transparent pixel looks here
MAX_COLOURS = 4288          # bytes of colours in the biggest notice (sp[321])


def layout(data: bytes, faces: bool = False) -> tuple[int, int, np.ndarray]:
    """(sheet width, sheet height, x and y of every piece). faces: take a character too, only its first list"""
    h = struct.unpack_from("<14H", data, 4)
    if data[:4] != b"MAP\0" or h[11] and not faces:
        raise ValueError("not a sp.bin picture with one piece list")
    return h[12], h[13], np.frombuffer(data, "<u2", 2 * h[1], 0x30).reshape(-1, 2).astype(int)


def pieces(data: bytes, faces: bool = False):
    """(place on the canvas, place on the sheet) of every piece"""
    w, _, at = layout(data, faces)
    for k, (x, y) in enumerate(at.tolist()):
        sx, sy = k % (w // 16) * 16, k // (w // 16) * 16
        yield np.s_[y:y + 16, x:x + 16], np.s_[sy:sy + 16, sx:sx + 16]


def sheet(data: bytes, faces: bool = False) -> np.ndarray:
    w, h, _ = layout(data, faces)
    return gfx_survey.tex4x4(data, w, h, CLEAR)


def canvas(data: bytes, faces: bool = False) -> np.ndarray:
    """RGB, 256x256"""
    tex = sheet(data, faces)
    out = np.full((256, 256, 3), CLEAR, np.uint8)
    for there, here in pieces(data, faces):
        out[there] = tex[here]
    return out


def read(data: bytes, extra=()) -> tuple[np.ndarray, np.ndarray]:
    """(indices, colours) of the canvas; colour 0 is transparent. extra: as gfx_flat.read_bk"""
    img = canvas(data)
    ink = img[(img != CLEAR).any(2)].astype(int)
    pal = np.concatenate([ink, gfx_flat.blends(extra)]) if len(extra) else ink
    pal = np.unique(pal, axis=0)
    pal = np.concatenate([[CLEAR], pal[(pal != CLEAR).any(1)]])
    key = {tuple(c): k for k, c in enumerate(pal.tolist())}
    px = np.array([key[tuple(c)] for c in img.reshape(-1, 3).tolist()]).reshape(256, 256)
    return px, pal.astype(np.uint8)


def block(new: np.ndarray) -> tuple[int, bytes, int]:
    """4x4 RGB pixels -> (mode, colour words, 2-bit pixels)"""
    flat = new.reshape(16, 3).astype(int)
    clear = (flat == CLEAR).all(1)
    if clear.all():
        return 0, bytes(8), 0xFFFFFFFF
    n = 3 if clear.any() else 4
    five = gfx_flat.four_colours(flat[~clear], n)
    words = (five[:, 0] | five[:, 1] << 5 | five[:, 2] << 10).astype("<u2").tobytes()
    pick = ((flat[:, None] - (five * 255 // 31)[None]) ** 2).sum(2).argmin(1)
    pick[clear] = 3
    return (0 if n == 3 else 2), words + bytes(8 - len(words)), sum(int(p) << 2 * k for k, p in enumerate(pick))


def write(data: bytes, new: np.ndarray) -> bytes:
    """data with its canvas changed to RGB picture new"""
    old, tex = sheet(data), sheet(data)
    covered = np.zeros((256, 256), bool)
    for there, here in pieces(data):
        tex[here] = new[there]
        covered[there] = True
    if (new[~covered] != CLEAR).any():
        raise ValueError("ink outside the pieces of the picture")
    w, h, _ = layout(data)
    n = w * h // 16
    count, pal_at, info_at, bits_at, end = struct.unpack_from("<5I", data, HEAD)
    was = data[HEAD + pal_at:HEAD + info_at] + bytes(8)
    info = np.frombuffer(data, "<u2", n, HEAD + info_at).copy()
    bits = np.frombuffer(data, "<u4", n, HEAD + bits_at).copy()
    if info_at + 2 * n > bits_at or bits_at + 4 * n > end:
        raise ValueError("the sheet is not where it should be")
    colours, known = bytearray(), {}
    for b in range(n):
        y, x = b // (w // 4) * 4, b % (w // 4) * 4
        at = np.s_[y:y + 4, x:x + 4]
        if np.array_equal(old[at], tex[at]):
            mode, first = int(info[b]) >> 14, (int(info[b]) & 0x3FFF) * 4
            words = was[first:first + (4 if mode & 1 else 8)]       # modes 1 and 3 blend two colours, 0 and 2 have four
        else:
            mode, words, bits[b] = block(tex[at])
        if words not in known:
            hit = colours.find(words)
            while hit >= 0 and hit % 4:
                hit = colours.find(words, hit + 1)
            if hit < 0:
                hit = len(colours)
                colours += words
            known[words] = hit
        info[b] = mode << 14 | known[words] // 4
    if len(colours) > MAX_COLOURS:
        raise ValueError(f"needs {len(colours)} bytes of colours, the biggest original has {MAX_COLOURS}")
    size = 32 + len(colours)
    assert pal_at == 32
    header = struct.pack("<5I", count, 32, size, size + (bits_at - info_at), size + (end - info_at))
    body = data[HEAD + info_at:HEAD + end]
    body = info.tobytes() + body[2 * n:bits_at - info_at] + bits.tobytes() + body[bits_at - info_at + 4 * n:]
    return data[:HEAD] + header + data[HEAD + 20:HEAD + 32] + bytes(colours) + body + data[HEAD + end:]
