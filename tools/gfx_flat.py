"""gfx_flat.py: the two flat picture formats as palette pictures, for tools/gfx.py.

cut   data/pt.bin[321..1188]: 256 colours, then 8-bit rows (256 px wide in pt[350], else 128). Colour 0 (pure green) is transparent.
bk    data/bk.bin: 256x192 DS 4x4-compressed texture (layout in gfx_survey.tex4x4). Read as RGB; only the 4x4 blocks that
      changed are encoded again, so the rest of the picture stays bit-exact.
"""
import struct

import numpy as np

import gfx_survey

FIRST_CUT = 321
MAX_COLOURS = 17096     # bytes of colours in the biggest original entry (bk[434])


def bgr555(raw: np.ndarray) -> np.ndarray:
    raw = raw.astype(int)
    return (np.stack([raw & 31, raw >> 5 & 31, raw >> 10 & 31], -1) * 255 // 31).astype(np.uint8)


def cut_width(i: int) -> int:
    return 256 if i == 350 else 128


def read_cut(i: int, data: bytes) -> tuple[np.ndarray, np.ndarray]:
    w = cut_width(i)
    body = np.frombuffer(data, np.uint8, offset=512)
    return body[:len(body) // w * w].reshape(-1, w).copy(), bgr555(np.frombuffer(data, "<u2", 256))


def write_cut(data: bytes, px: np.ndarray) -> bytes:
    body = px.astype(np.uint8).tobytes()
    return data[:512] + body + data[512 + len(body):]


def blends(extra) -> np.ndarray:
    """RGB colours and the steps between each two of them, as the DS can show them."""
    extra = [np.asarray(c, float) for c in extra]
    cols = [np.zeros((0, 3))] + [np.array([a + (b - a) * k / 8 for k in range(9)]) for i, a in enumerate(extra) for b in extra[i:]]
    return np.concatenate(cols).round().astype(int) * 31 // 255 * 255 // 31


def read_bk(data: bytes, extra=()) -> tuple[np.ndarray, np.ndarray]:
    """(indices, colours); extra = RGB colours to add to those the picture has, with the blends between them."""
    img = gfx_survey.tex4x4(data)
    pal = np.unique(np.concatenate([img.reshape(-1, 3).astype(int) * 31 // 255 * 255 // 31, blends(extra)]), axis=0)
    # the picture's own colours (blends of 5-bit colours) must survive exactly
    pal = np.unique(np.concatenate([pal, img.reshape(-1, 3).astype(int)]), axis=0)
    key = {tuple(c): k for k, c in enumerate(pal.tolist())}
    px = np.array([key[tuple(c)] for c in img.reshape(-1, 3).tolist()]).reshape(192, 256)
    return px, pal.astype(np.uint8)


def four_colours(block: np.ndarray, most: int = 4) -> np.ndarray:
    """Up to four (most) 5-bit colours for 16 pixels (k-means from the farthest points)."""
    cols, n = np.unique(block.reshape(-1, 3), axis=0, return_counts=True)
    if len(cols) > most:
        cols, n = cols.astype(float), n.astype(float)
        c = [cols[n.argmax()]]
        while len(c) < most:
            d = np.min([((cols - k) ** 2).sum(1) for k in c], 0)
            c.append(cols[(d * n ** 0.5).argmax()])
        c = np.array(c)
        for _ in range(8):
            who = ((cols[:, None] - c[None]) ** 2).sum(2).argmin(1)
            for k in range(most):
                if (who == k).any():
                    c[k] = np.average(cols[who == k], 0, n[who == k])
        cols = c
    five = np.unique((cols.astype(float) * 31 / 255).round().astype(int), axis=0)
    return np.concatenate([five, np.repeat(five[-1:], most - len(five), 0)])


def write_bk(data: bytes, old: np.ndarray, new: np.ndarray) -> bytes:
    """Encode the blocks of RGB picture new that differ from old."""
    head = 0x400
    _, pal_at, info_at, bits_at, end = struct.unpack_from("<5I", data, head)
    colours = bytearray(data[head + pal_at:head + info_at])
    info = np.frombuffer(data, "<u2", 3072, head + info_at).copy()
    bits = np.frombuffer(data, "<u4", 3072, head + bits_at).copy()
    if len(colours) % 4:
        colours += b"\0\0"
    known: dict[bytes, int] = {}
    for b in range(3072):
        y, x = b // 64 * 4, b % 64 * 4
        at = np.s_[y:y + 4, x:x + 4]
        if np.array_equal(old[at], new[at]):
            continue
        four = four_colours(new[at])
        words = (four[:, 0] | four[:, 1] << 5 | four[:, 2] << 10).astype("<u2").tobytes()
        if words not in known:
            hit = colours.find(words)
            while hit >= 0 and hit % 4:
                hit = colours.find(words, hit + 1)
            if hit < 0:
                hit = len(colours)
                colours += words
            known[words] = hit
        rgb = four * 255 // 31
        pick = ((new[at].reshape(16, 1, 3).astype(int) - rgb[None]) ** 2).sum(2).argmin(1)
        info[b] = 2 << 14 | known[words] // 4
        bits[b] = sum(int(p) << 2 * k for k, p in enumerate(pick))
    if len(colours) > MAX_COLOURS:
        raise ValueError(f"needs {len(colours)} bytes of colours, the biggest original has {MAX_COLOURS}")
    grow = len(colours) - (info_at - pal_at)
    header = struct.pack("<5I", 3, pal_at, info_at + grow, bits_at + grow, end + grow)
    return (data[:head] + header + data[head + 20:head + pal_at] + bytes(colours) + info.tobytes() + bits.tobytes()
            + data[head + end:])
