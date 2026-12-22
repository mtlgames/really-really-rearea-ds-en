"""mobiclip.py: the DS's Mobiclip movies (.mods): the container, a decoder and (mobiclip_enc.py) an encoder.

  python -X utf8 tools/mobiclip.py MOVIE.mods [FRAME:MACROBLOCK]   decode it, compare with ffmpeg, print what the stream uses.
                                                                  FRAME:MACROBLOCK: damage it has to have (ed_0.mods: 723:183)

The bitstream is the one of ffmpeg's libavcodec/mobiclip.c. A frame's packet is the video, then its SX audio packets; nothing in
the packet says where the video ends, the player goes on reading from there.

Frames are flat yuv420p arrays (W*H luma, then two planes of W*H/4). Everything that runs per pixel is numba.
"""
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
from numba import njit

# ---- tables --------------------------------------------------------------------------------------------------------------

ZIGZAG4 = np.array([0, 4, 1, 2, 5, 8, 12, 9, 6, 3, 7, 10, 13, 14, 11, 15])
ZIGZAG8 = np.array([
    0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5, 12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6, 7, 14, 21, 28,
    35, 42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51, 58, 59, 52, 45, 38, 31, 39, 46, 53, 60, 61, 54, 47, 55, 62, 63])
# H.264's scaling tables, in zigzag order
QUANT4 = np.array([[[a, b, c][k] for k in (0, 1, 1, 0, 2, 0, 1, 1, 1, 1, 2, 0, 2, 1, 1, 2)]
                   for a, b, c in ((10, 13, 16), (11, 14, 18), (13, 16, 20), (14, 18, 23), (16, 20, 25), (18, 23, 29))])
_Q8 = ((20, 19, 25, 18, 24, 32), (22, 21, 28, 19, 26, 35), (26, 24, 33, 23, 31, 42), (28, 26, 35, 25, 33, 45),
       (32, 30, 40, 28, 38, 51), (36, 34, 46, 32, 43, 58))
_Q8_AT = "0112321441035301144112323232144114413530353441144323231441353443"
QUANT8 = np.array([[row[int(c)] for c in _Q8_AT] for row in _Q8])

# which 4x4 blocks of an 8x8 block carry coefficients: code number -> flags (intra: number + 1)
FLAGS4_INTRA = np.array([15, 0, 2, 1, 4, 8, 12, 3, 11, 13, 14, 7, 10, 5, 9, 6])
FLAGS4_INTER = np.array([0, 4, 1, 8, 2, 12, 3, 5, 10, 15, 7, 13, 14, 11, 9, 6])
# which of a macroblock's 4 luma + 2 chroma blocks carry coefficients
FLAGS8_INTRA = np.array([
    0x00, 0x1F, 0x3F, 0x0F, 0x08, 0x04, 0x02, 0x01, 0x0B, 0x0E, 0x1B, 0x0D, 0x03, 0x07, 0x0C, 0x17, 0x1D, 0x0A, 0x1E, 0x05, 0x10,
    0x2F, 0x37, 0x3B, 0x13, 0x3D, 0x3E, 0x09, 0x1C, 0x06, 0x15, 0x1A, 0x33, 0x11, 0x12, 0x14, 0x18, 0x20, 0x3C, 0x35, 0x19, 0x16,
    0x3A, 0x30, 0x31, 0x32, 0x27, 0x34, 0x2B, 0x2D, 0x39, 0x38, 0x23, 0x36, 0x2E, 0x21, 0x25, 0x22, 0x24, 0x2C, 0x2A, 0x28, 0x29,
    0x26])
FLAGS8_INTER = np.array([
    0x00, 0x0F, 0x04, 0x01, 0x08, 0x02, 0x0C, 0x03, 0x05, 0x0A, 0x0D, 0x07, 0x0E, 0x0B, 0x1F, 0x09, 0x06, 0x10, 0x3F, 0x1E, 0x17,
    0x1D, 0x1B, 0x1C, 0x13, 0x18, 0x1A, 0x12, 0x11, 0x14, 0x15, 0x20, 0x2F, 0x16, 0x19, 0x37, 0x3D, 0x3E, 0x3B, 0x3C, 0x33, 0x35,
    0x21, 0x24, 0x22, 0x28, 0x23, 0x2C, 0x30, 0x27, 0x2D, 0x25, 0x3A, 0x2B, 0x2E, 0x2A, 0x31, 0x34, 0x38, 0x32, 0x29, 0x26, 0x39,
    0x36])


def _runs(*pairs):
    """64 values from (value, how many) pairs; the last value fills up."""
    out = []
    for value, n in pairs:
        out += [value] * n
    return out + [out[-1]] * (64 - len(out))


# escape 1 adds RESIDUE[tab][last*64+run] to the level, escape 2 adds RESIDUE[tab][128+last*64+level] to the run
RESIDUE = np.array([
    _runs((12, 1), (6, 1), (4, 1), (3, 4), (2, 4), (1, 16), (0, 1)) + _runs((3, 1), (2, 1), (1, 39), (0, 1))
    + _runs((1, 1), (27, 1), (11, 1), (7, 1), (3, 1), (2, 2), (1, 1)) + _runs((1, 1), (41, 1), (2, 1), (1, 1)),
    _runs((27, 1), (10, 1), (5, 1), (4, 1), (3, 4), (2, 2), (1, 5), (0, 1)) + _runs((8, 1), (3, 1), (2, 5), (1, 14), (0, 1))
    + _runs((1, 1), (15, 1), (10, 1), (8, 1), (4, 1), (3, 1), (2, 5), (1, 1)) + _runs((1, 1), (21, 1), (7, 1), (2, 1), (1, 1))])

RL_LEN = [9] + [11] * 4 + [10] * 12 + [11] * 8 + [12] * 16 + [7] + [10] * 2 + [9] * 21 + [8] * 13 + [7] * 8 + [6] * 10 + [5] * 3 + [
    4, 2, 3, 4, 4]
RL_SYM = [[
    0x0, 0x822, 0x803, 0xB, 0xA, 0xB81, 0xB61, 0xB41, 0xB21, 0x122, 0x102, 0xE2, 0xC2, 0xA2, 0x63, 0x43, 0x24, 0xC, 0x25, 0x2E1,
    0x301, 0xBA1, 0xBC1, 0xBE1, 0xC01, 0x26, 0x44, 0x83, 0xA3, 0xC3, 0x142, 0x321, 0x341, 0xC21, 0xC41, 0xC61, 0xC81, 0xCA1, 0xCC1,
    0xCE1, 0xD01, 0x0, 0x9, 0x8, 0xB01, 0xAE1, 0xAC1, 0xAA1, 0xA81, 0xA61, 0xA41, 0xA21, 0x802, 0x2C1, 0x2A1, 0x281, 0x261, 0x241,
    0x221, 0x201, 0x1E1, 0x82, 0x62, 0x7, 0x6, 0xA01, 0x9E1, 0x9C1, 0x9A1, 0x981, 0x961, 0x941, 0x921, 0x1C1, 0x1A1, 0x42, 0x23,
    0x5, 0x901, 0x8E1, 0x8C1, 0x8A1, 0x181, 0x161, 0x141, 0x4, 0x881, 0x861, 0x841, 0x821, 0x121, 0x101, 0xE1, 0xC1, 0x22, 0x3,
    0xA1, 0x81, 0x61, 0x801, 0x1, 0x21, 0x41, 0x2], [
    0x0, 0x807, 0x806, 0x16, 0x15, 0x842, 0x823, 0x805, 0x1A1, 0xA3, 0x102, 0x83, 0x64, 0x44, 0x27, 0x14, 0x13, 0x17, 0x18, 0x28,
    0x122, 0x862, 0x882, 0x9E1, 0xA01, 0x19, 0x1A, 0x1B, 0x29, 0xC3, 0x2A, 0x45, 0xE3, 0x1C1, 0x808, 0x8A2, 0x8C2, 0xA21, 0xA41,
    0xA61, 0xA81, 0x0, 0x12, 0x11, 0x9C1, 0x9A1, 0x981, 0x961, 0x941, 0x822, 0x804, 0x181, 0x161, 0xE2, 0xC2, 0xA2, 0x63, 0x43,
    0x26, 0x25, 0x10, 0x82, 0xF, 0xE, 0xD, 0x901, 0x8E1, 0x8C1, 0x803, 0x141, 0x121, 0x101, 0x921, 0x62, 0x24, 0xC, 0xB, 0xA,
    0x881, 0x861, 0xC1, 0x8A1, 0xE1, 0x42, 0x23, 0x9, 0x802, 0xA1, 0x841, 0x821, 0x81, 0x61, 0x8, 0x7, 0x22, 0x6, 0x41, 0x5, 0x4,
    0x801, 0x1, 0x2, 0x21, 0x3]]
ESCAPE = 41     # the symbol 0 the streams use: seven bits

# how a P macroblock or a part of it is predicted, by its size: (code lengths, symbols); [0] DS movies, [1] moflex (3DS)
MV_CODES = [[
    ("2335544552", "1894327560"), ("23443442", "09542381"), ("34424432", "39504821"), ("1345533", "1348520"),
    ("24433442", "05482391"), ("23444432", "03594821"), ("23444432", "03958421"), ("2234552", "0234851"),
    ("23443442", "03842591"), ("24434432", "28935401"), ("23355432", "04389521"), ("2344332", "0485321"),
    ("1443344", "1942053"), ("2344332", "2495301"), ("2344332", "0495321"), ("332233", "541032")], [
    ("3455356641", "8236175490"), ("23455233", "92354180"), ("24433442", "05429381"), ("1443443", "1542830"),
    ("33245532", "29835401"), ("34433332", "35429801"), ("13344455", "12098354"), ("1443344", "1852043"),
    ("24433442", "05428391"), ("13344455", "12098354"), ("23444432", "03985421"), ("2334432", "0438521"),
    ("1443344", "1542093"), ("1443344", "1952043"), ("2334432", "0539421"), ("233332", "045321")]]


def codes(lengths) -> list[int]:
    """Canonical codes in table order."""
    out, at = [], 0
    for n in lengths:
        out.append(at >> (32 - n))
        at += 1 << (32 - n)
    if at != 1 << 32:
        raise ValueError("code lengths don't fill the code space")
    return out


def _tables():
    rl, mv = np.zeros((2, 4096), np.int32), np.zeros((2, 16, 64), np.int32)
    for t in range(2):
        for code, n, sym in zip(codes(RL_LEN), RL_LEN, RL_SYM[t], strict=True):
            rl[t, code << (12 - n):(code + 1) << (12 - n)] = sym << 8 | n
        for j, (lengths, syms) in enumerate(MV_CODES[t]):
            lengths = [int(c) for c in lengths]
            for code, n, sym in zip(codes(lengths), lengths, syms, strict=True):
                mv[t, j, code << (6 - n):(code + 1) << (6 - n)] = int(sym) << 8 | n
    return rl, mv


RL_VLC, MV_VLC = _tables()

# ---- bits ----------------------------------------------------------------------------------------------------------------
# st: everything the decoder remembers, in one int64 array. No slices, no recursion and no small arrays in the numba code: with
# them (numba 0.68.1, Python 3.14) it freed arrays that were in use, and the same run passed, failed or crashed by chance.
POS, TAB, QUANT, MOFLEX, BAD, MB = range(6)
STAT = 8        # 40 counters for the report
MAT = 64        # 64 coefficients
RAMP = 128      # 3 x 16 numbers of the slope prediction
PRE = 192       # 32: the modes of the blocks around
MOTION = 256    # 2 per macroblock column + 6
STACK = 512     # 5 per part of a macroblock still to be read
ST_SIZE = 1024


@njit(cache=True)
def peek(data, pos, n):
    v = 0
    at = pos >> 3
    for k in range(5):
        v = v << 8 | (int(data[at + k]) if at + k < len(data) else 0)
    return (v >> (40 - n - (pos & 7))) & ((1 << n) - 1)


@njit(cache=True)
def get(data, st, n):
    v = peek(data, st[POS], n)
    st[POS] += n
    return v


@njit(cache=True)
def ue(data, st):
    n = 0
    while get(data, st, 1) == 0:
        n += 1
        if n > 24:
            st[BAD] = 1
            return 0
    return (1 << n) - 1 + (get(data, st, n) if n else 0)


@njit(cache=True)
def se(data, st):
    v = ue(data, st)
    return (v + 1) >> 1 if v & 1 else -(v >> 1)


# ---- transform -----------------------------------------------------------------------------------------------------------


@njit(cache=True)
def idct(a, o, size):
    if size == 4:
        p, q, r, s = a[o], a[o + 1], a[o + 2], a[o + 3]
    else:
        p, q, r, s = a[o], a[o + 2], a[o + 4], a[o + 6]
    e, f, g, h = p + r, p - r, q + (s >> 1), (q >> 1) - s
    t0, t1, t2, t3 = e + g, f + h, f - h, e - g
    if size == 4:
        a[o], a[o + 1], a[o + 2], a[o + 3] = t0, t1, t2, t3
        return
    a1, a3, a5, a7 = a[o + 1], a[o + 3], a[o + 5], a[o + 7]
    e = a7 + a1 - a3 - (a3 >> 1)
    f = a7 - a1 + a5 + (a5 >> 1)
    g = a5 - a3 - a7 - (a7 >> 1)
    h = a5 + a3 + a1 + (a1 >> 1)
    x3, x2, x1, x0 = g + (h >> 2), e + (f >> 2), (e >> 2) - f, h - (g >> 2)
    a[o], a[o + 1], a[o + 2], a[o + 3] = t0 + x0, t1 + x1, t2 + x2, t3 + x3
    a[o + 4], a[o + 5], a[o + 6], a[o + 7] = t3 - x3, t2 - x2, t1 - x1, t0 - x0


@njit(cache=True)
def add_residual(st, size, buf, at, stride):
    """Adds the picture that the dequantized coefficients at st[MAT] make to buf, and clears them."""
    st[MAT] += 32
    for y in range(size):
        idct(st, MAT + y * size, size)
    for y in range(size):
        for x in range(y + 1, size):
            a, b = MAT + y * size + x, MAT + x * size + y
            t = st[a]
            st[a] = st[b]
            st[b] = t
        idct(st, MAT + y * size, size)
        for x in range(size):
            v = int(buf[at + x]) + (st[MAT + y * size + x] >> 6)
            buf[at + x] = 0 if v < 0 else 255 if v > 255 else v
        at += stride
    for k in range(size * size):
        st[MAT + k] = 0


@njit(cache=True)
def dequant(quant, size, pos):
    if size == 4:
        return QUANT4[quant % 6, pos] << (quant // 6)
    return (QUANT8[quant % 6, pos] << (quant // 6)) >> 2


# ---- intra prediction ----------------------------------------------------------------------------------------------------


@njit(cache=True)
def pget(buf, off, w, h, size, ax, ay, x, y):
    if x == -1 and y >= size:
        y = size - 1
    elif x >= -1 and y >= -1:
        pass
    elif x == -1 and y == -2:
        x, y = 0, -1
    elif x == -2 and y == -1:
        x, y = -1, 0
    return int(buf[off + min(max(ay + y, 0), h - 1) * w + min(max(ax + x, 0), w - 1)])


@njit(cache=True)
def half3(a, b, c):
    return ((a + b + b + c) * 2 // 4 + 1) // 2


@njit(cache=True)
def tdiv(a, b):
    return a // b if a >= 0 else -(-a // b)


@njit(cache=True)
def predict(st, buf, off, w, h, ax, ay, size, mode, delta):
    """Fill a block from its neighbours. w is the plane's width and its stride."""
    top, left = off + max(ay - 1, 0) * w + ax, off + ay * w + max(ax - 1, 0)
    at = off + ay * w + ax
    if mode == 3:
        total, n = 0, 0
        if ax >= 1:
            for k in range(size):
                total += int(buf[left + k * w])
            n += size
        if ay >= 1:
            for k in range(size):
                total += int(buf[top + k])
            n += size
        fill = (total * 2 // n + 1) // 2 if n else 0x80
        for y in range(size):
            for x in range(size):
                buf[at + y * w + x] = fill
        return
    if mode == 2:
        last = int(buf[left + (size - 1) * w])
        right = int(buf[top + size - 1])
        avg = (last + right + 1) // 2 + 2 * delta
        r6, r9, shift, half = avg - last, avg - right, 3 if size >= 8 else 2, size == 16
        if half:
            r6, r9 = (r6 + 1) >> 1, (r9 + 1) >> 1
        for k in range(size):
            a = (last - int(buf[top + k])) * (1 << shift) + r6 * (k + 1)
            b = (right - int(buf[left + k * w])) * (1 << shift) + r9 * (k + 1)
            st[RAMP + k], st[RAMP + 16 + k] = ((a + 1) >> 1, (b + 1) >> 1) if half else (a, b)
            st[RAMP + 32 + k] = buf[top + k]
        for y in range(size):
            lead = int(buf[left + y * w])
            for x in range(size):
                v = st[RAMP + 32 + x] + lead + ((st[RAMP + x] * (y + 1) + st[RAMP + 16 + y] * (x + 1)) >> (2 * shift))
                buf[at + y * w + x] = tdiv(v + 1, 2) & 0xFF
        return
    for y in range(size):
        for x in range(size):
            if mode == 0:
                v = pget(buf, off, w, h, size, ax, ay, x, y - 1)
            elif mode == 1:
                v = pget(buf, off, w, h, size, ax, ay, x - 1, y)
            else:
                # one pixel (cx, cy), or a smoothed run of three across or down, or the mean of two
                cx, cy, kind, dx, dy = 0, 0, 0, 0, 0
                if mode == 4:
                    cx, cy = -1, y + x // 2
                    if x % 2 == 0:
                        kind, dx, dy = 3, -1, y + x // 2 + 1
                    else:
                        cy, kind = cy + 1, 2
                elif mode == 5:
                    cx, cy = x - 2, y - 1
                    if x == 0:
                        cx, kind, dx, dy = -1, 3, -1, y
                    elif y == 0:
                        kind = 1
                    elif x == 1:
                        kind = 2
                elif mode == 6:
                    cx, cy = x - 1, y - 2
                    if y == 0:
                        cy, kind, dx, dy = -1, 3, x, -1
                    elif x == 0:
                        kind = 2
                    elif y == 1:
                        kind = 1
                elif mode == 7:
                    cx, cy = x - 1, y - 1
                    if x == 0 or y == 0:
                        kind = 4
                else:
                    cx, cy = x + 1, y - 2
                    if y == 0:
                        cx, cy, kind, dx, dy = x, -1, 3, x + 1, -1
                    elif y == 1:
                        kind = 1
                    elif x < size - 1:
                        pass
                    elif y % 2 == 0:
                        cx, cy, kind, dx, dy = y // 2 + size - 1, -1, 3, y // 2 + size, -1
                    else:
                        cx, cy, kind = y // 2 + size, -1, 1
                v = pget(buf, off, w, h, size, ax, ay, cx, cy)
                if kind == 1:
                    v = half3(pget(buf, off, w, h, size, ax, ay, cx - 1, cy), v, pget(buf, off, w, h, size, ax, ay, cx + 1, cy))
                elif kind == 2:
                    v = half3(pget(buf, off, w, h, size, ax, ay, cx, cy - 1), v, pget(buf, off, w, h, size, ax, ay, cx, cy + 1))
                elif kind == 3:
                    v = (v + pget(buf, off, w, h, size, ax, ay, dx, dy) + 1) // 2
                elif kind == 4:
                    a = pget(buf, off, w, h, size, ax, ay, -1, y) if x == 0 else pget(buf, off, w, h, size, ax, ay, x - 2, -1)
                    b = pget(buf, off, w, h, size, ax, ay, x, -1) if y == 0 else pget(buf, off, w, h, size, ax, ay, -1, y - 2)
                    v = half3(a, v, b)
            buf[at + y * w + x] = v


# ---- motion --------------------------------------------------------------------------------------------------------------


@njit(cache=True)
def mv_ok(w, h, x, y, bw, bh, mx, my):
    """May a block use this motion (half pixels)? The player has no picture outside the frame."""
    for _ in range(2):
        if x + (mx >> 1) < 0 or y + (my >> 1) < 0 or x + bw + ((mx + 1) >> 1) > w or y + bh + ((my + 1) >> 1) > h:
            return False
        x, y, bw, bh, mx, my, w, h = x >> 1, y >> 1, bw >> 1, bh >> 1, mx >> 1, my >> 1, w >> 1, h >> 1
    return True


@njit(cache=True)
def moved(pics, s, w, kind):
    """The pixel at s; kind: + half a pixel across (1), down (2)."""
    if kind == 0:
        return int(pics[s])
    if kind == 1:
        return (int(pics[s]) >> 1) + (int(pics[s + 1]) >> 1)
    if kind == 2:
        return (int(pics[s]) >> 1) + (int(pics[s + w]) >> 1)
    return (((int(pics[s]) >> 1) + (int(pics[s + 1]) >> 1)) >> 1) + (((int(pics[s + w]) >> 1) + (int(pics[s + w + 1]) >> 1)) >> 1)


@njit(cache=True)
def copy_block(pics, ref, dst, w, x, y, bw, bh, mx, my):
    """One plane of a motion block; ref and dst: where the two planes start in pics."""
    s, d = ref + (y + (my >> 1)) * w + x + (mx >> 1), dst + y * w + x
    kind = (mx & 1) | (my & 1) << 1
    for _ in range(bh):
        for k in range(bw):
            pics[d + k] = moved(pics, s + k, w, kind)
        s += w
        d += w


@njit(cache=True)
def copy_all(pics, ref, dst, w, h, x, y, bw, bh, mx, my):
    copy_block(pics, ref, dst, w, x, y, bw, bh, mx, my)
    for p in range(2):
        off = w * h + p * (w * h // 4)
        copy_block(pics, ref + off, dst + off, w >> 1, x >> 1, y >> 1, bw >> 1, bh >> 1, mx >> 1, my >> 1)


@njit(cache=True)
def copy_outside(pics, ref, dst, w, h, x, y, bw, bh, mx, my):
    """copy_all for a block that takes pixels from outside the picture: its edge goes on there. The original credits have some
    (ffmpeg refuses those frames and drops them); the encoder never makes one."""
    for p in range(3):
        for r in range(bh):
            for c in range(bw):
                total = 0
                for k in range(4):
                    sx = min(max(x + c + ((mx + (k & 1)) >> 1), 0), w - 1)
                    sy = min(max(y + r + ((my + (k >> 1)) >> 1), 0), h - 1)
                    total += int(pics[ref + sy * w + sx])
                pics[dst + (y + r) * w + x + c] = total >> 2
        ref, dst = ref + w * h, dst + w * h
        if p == 0:
            x, y, bw, bh, mx, my, w, h = x >> 1, y >> 1, bw >> 1, bh >> 1, mx >> 1, my >> 1, w >> 1, h >> 1


@njit(cache=True)
def size_index(n):
    return 0 if n == 16 else 1 if n == 8 else 2 if n == 4 else 3


@njit(cache=True)
def middle(a, b, c):
    return max(min(a, b), min(max(a, b), c))


# ---- decoder -------------------------------------------------------------------------------------------------------------


@njit(cache=True)
def read_run(data, st):
    v = RL_VLC[st[TAB], peek(data, st[POS], 12)]
    st[POS] += v & 255
    v >>= 8
    return v >> 11, (v >> 5) & 0x3F, v & 0x1F


@njit(cache=True)
def coefficients(data, st, buf, at, stride, size):
    pos = 0
    while True:
        last, run, level = read_run(data, st)
        if level:
            if get(data, st, 1):
                level = -level
        elif not get(data, st, 1):
            last, run, level = read_run(data, st)
            level += RESIDUE[st[TAB], last * 64 + run]
            if get(data, st, 1):
                level = -level
            st[STAT + 20] += 1
        elif not get(data, st, 1):
            last, run, level = read_run(data, st)
            run += RESIDUE[st[TAB], 128 + last * 64 + level]
            if get(data, st, 1):
                level = -level
            st[STAT + 21] += 1
        else:
            last = get(data, st, 1)
            run = get(data, st, 6)
            level = get(data, st, 12)
            if level >= 2048:
                level -= 4096
            st[STAT + 22] += 1
        pos += run
        if pos >= size * size or st[POS] > 8 * len(data) + 32:
            st[BAD] = 2
            return
        st[MAT + (ZIGZAG4[pos] if size == 4 else ZIGZAG8[pos])] = dequant(st[QUANT], size, pos) * level
        if last:
            break
        pos += 1
    add_residual(st, size, buf, at, stride)


@njit(cache=True)
def likely_mode(st, i):
    """The mode a block probably has: the smaller one of the blocks above and to the left. i: its place in the macroblock."""
    m = min(st[PRE + i], 9 if i % 4 == 0 else st[PRE + i + 3])
    return 3 if m == 9 else m


@njit(cache=True)
def set_mode(st, i, size, m):
    st[PRE + i + 4] = m
    if size == 8:
        st[PRE + i + 5] = st[PRE + i + 8] = st[PRE + i + 9] = m


@njit(cache=True)
def intra_block(data, st, buf, w, h, off, x, y, mode, coded):
    if coded:
        code = ue(data, st)
        if code > 16:
            st[BAD] = 3
            return
        size, flags = (8, 1) if code == 0 else (4, FLAGS4_INTRA[code - 1])
    else:
        size, flags = 8, 0
    for k in range(1 if size == 8 else 4):
        bx, by = x + 4 * (k & 1), y + 4 * (k >> 1)
        m = mode
        if mode < 0:
            i = (by & 12) | (bx // 4 % 4)
            m = likely_mode(st, i)
            if not get(data, st, 1):
                v = get(data, st, 3)
                m = v + (v >= m)
            set_mode(st, i, size, m)
        if m < 9:
            predict(st, buf, off, w, h, bx, by, size, m, se(data, st) if m == 2 else 0)
            st[STAT + 24 + m] += 1
        if flags & 1:
            coefficients(data, st, buf, off + by * w + bx, w, size)
        flags >>= 1


@njit(cache=True)
def chroma(st, w, h, k):
    """Where the k-th chroma plane of the stream starts in a frame: the DS movies send the last one first."""
    return w * h * (4 + (k ^ (st[MOFLEX] == 0))) // 4


@njit(cache=True)
def intra_mb(data, st, buf, base, w, h, x, y, each):
    """each: every block names its own mode."""
    code = ue(data, st)
    if code >= 64:
        st[BAD] = 4
        return
    flags = FLAGS8_INTRA[code]
    mode = -1
    if not each:
        mode = get(data, st, 3)
        if mode == 2:
            predict(st, buf, base, w, h, x, y, 16, 2, se(data, st))
            mode = 9
    for k in range(4):
        intra_block(data, st, buf, w, h, base, x + 8 * (k & 1), y + 8 * (k >> 1), mode, flags >> k & 1)
    mode = get(data, st, 3)
    if mode == 2:
        for p in range(2):
            predict(st, buf, base + chroma(st, w, h, p), w >> 1, h >> 1, x >> 1, y >> 1, 8, 2, se(data, st))
        mode = 9
    for p in range(2):
        intra_block(data, st, buf, w >> 1, h >> 1, base + chroma(st, w, h, p), x >> 1, y >> 1, mode, flags >> (4 + p) & 1)


@njit(cache=True)
def push(st, n, x, y, bw, bh):
    at = STACK + 4 * n
    st[at], st[at + 1], st[at + 2], st[at + 3] = x, y, bw, bh


@njit(cache=True)
def motion_mb(data, st, pics, cur, mbx, w, h, x, y):
    """Reads how a macroblock is copied from earlier frames. Returns False for an intra one (st[STACK]: its kind)."""
    frame = w * h * 3 // 2
    push(st, 0, x, y, 16, 16)
    n = 1
    while n:
        n -= 1
        at = STACK + 4 * n
        x, y, bw, bh = st[at], st[at + 1], st[at + 2], st[at + 3]
        v = MV_VLC[st[MOFLEX], size_index(bh) * 4 + size_index(bw), peek(data, st[POS], 6)]
        st[POS] += v & 255
        kind = v >> 8
        if bw == 16 and bh == 16:
            st[STAT + kind] += 1
        if kind == 6 or kind == 7:
            st[STACK] = kind
            return False
        if kind > 7:
            dx, dy = (0, bh // 2) if kind == 8 else (bw // 2, 0)
            push(st, n, x + dx, y + dy, bw - dx, bh - dy)
            push(st, n + 1, x, y, bw - dx, bh - dy)
            n += 2
            continue
        mx, my = st[MOTION], st[MOTION + 1]
        if kind:
            mx += se(data, st)
            my += se(data, st)
        st[MOTION + 2 * mbx + 4], st[MOTION + 2 * mbx + 5] = mx, my
        ref = (cur - max(kind, 1)) % 6 * frame
        if mv_ok(w, h, x, y, bw, bh, mx, my):
            copy_all(pics, ref, cur * frame, w, h, x, y, bw, bh, mx, my)
        else:
            if max(abs(mx), abs(my)) > 1024:
                st[BAD] = 5
                return True
            st[STAT + 23] += 1
            copy_outside(pics, ref, cur * frame, w, h, x, y, bw, bh, mx, my)
        st[STAT + 16 + max(size_index(bh), size_index(bw))] += 1
    return True


@njit(cache=True)
def guess_motion(st, i):
    """st[MOTION]: the motion macroblock i of the row probably has, from the ones to the left, above and above right."""
    m = MOTION + 2 * i
    for k in range(2):
        st[MOTION + k] = middle(st[m + 2 + k], st[m + 4 + k], st[m + 6 + k])
        st[m + 4 + k] = 0


@njit(cache=True)
def inter_residual(data, st, buf, at, stride):
    code = ue(data, st)
    if code == 0:
        coefficients(data, st, buf, at, stride, 8)
        st[STAT + 10] += 1
    elif code < 16:
        st[STAT + 11] += 1
        for k in range(4):
            if FLAGS4_INTER[code] >> k & 1:
                coefficients(data, st, buf, at + 4 * (k & 1) + 4 * (k >> 1) * stride, stride, 4)
    else:
        st[BAD] = 6


@njit(cache=True)
def decode_frame(data, st, pics, cur, w, h):
    """data: the packet with its byte pairs swapped. st[QUANT] and st[MOFLEX] carry over from frame to frame; st[POS] ends where
    the video ends."""
    base = cur * (w * h * 3 // 2)
    st[POS] = st[BAD] = 0
    for k in range(32):
        st[PRE + k] = 9
    if get(data, st, 1):
        st[MOFLEX] = get(data, st, 1)
        st[TAB] = get(data, st, 1)
        st[QUANT] = get(data, st, 6)
        for mb in range(w * h // 256):
            intra_mb(data, st, pics, base, w, h, mb % (w // 16) * 16, mb // (w // 16) * 16, get(data, st, 1))
            if st[BAD]:
                return
        return
    st[TAB] = 0
    st[QUANT] += se(data, st)
    if not 12 <= st[QUANT] <= 161:
        st[BAD] = 7
        return
    for k in range(MOTION, MOTION + w // 8 + 6):
        st[k] = 0
    for mb in range(w * h // 256):
        i, x, y = mb % (w // 16), mb % (w // 16) * 16, mb // (w // 16) * 16
        st[MB] = mb
        guess_motion(st, i)
        if not motion_mb(data, st, pics, cur, i, w, h, x, y):
            intra_mb(data, st, pics, base, w, h, x, y, st[STACK] == 7)
        else:
            code = ue(data, st)
            if code >= 64 or st[BAD]:
                st[BAD] = st[BAD] or 8
                return
            flags = FLAGS8_INTER[code]
            for k in range(4):
                if flags >> k & 1:
                    inter_residual(data, st, pics, base + (y + 8 * (k >> 1)) * w + x + 8 * (k & 1), w)
            for p in range(2):
                if flags >> (4 + p) & 1:
                    inter_residual(data, st, pics, base + chroma(st, w, h, p) + (y >> 1) * (w >> 1) + (x >> 1), w >> 1)
        if st[BAD]:
            return


@njit(cache=True)
def conceal(st, pics, cur, w, h):
    """After a bad macroblock: it and the rest of the frame stay as they were in the frame before."""
    frame = w * h * 3 // 2
    for mb in range(st[MB], w * h // 256):
        copy_all(pics, (cur - 1) % 6 * frame, cur * frame, w, h, mb % (w // 16) * 16, mb // (w // 16) * 16, 16, 16, 0, 0)
    for k in range(MAT, MAT + 64):
        st[k] = 0


def swap(raw: bytes) -> np.ndarray:
    """The bits run from the top of little-endian 16-bit words."""
    a = np.frombuffer(raw + b"\0" * (len(raw) & 1), np.uint8)
    return a.reshape(-1, 2)[:, ::-1].reshape(-1).copy()


# ---- container -----------------------------------------------------------------------------------------------------------


class Mods:
    """head: everything before the first packet; packets: (payload, number of audio packets); tail: SX codebooks, key frames."""

    def __init__(self, data: bytes):
        if data[:8] != b"MODSN3\n\0":
            raise ValueError("not a .mods movie")
        self.count, self.w, self.h, self.fps = struct.unpack_from("<4I", data, 8)
        if not (0 < self.w <= 256 and 0 < self.h <= 192) or self.w % 16 or self.h % 16:       # numba code doesn't check its indices
            raise ValueError(f"{self.w} x {self.h}: not a DS movie")
        self.tail_at, self.keys_at, self.keys = struct.unpack_from("<3I", data, 36)
        at = struct.unpack_from("<I", data, self.keys_at + 4)[0]
        if self.keys != 1 or struct.unpack_from("<I", data, self.keys_at)[0]:
            raise ValueError("more than one key frame, or not the first frame")
        self.head, self.tail, self.packets = data[:at], data[self.tail_at:], []
        while at < self.tail_at:
            size, = struct.unpack_from("<I", data, at)
            self.packets.append((data[at + 4:at + 4 + (size >> 14)], size & 0x3FFF))
            at += 4 + (size >> 14)
        if at != self.tail_at or len(self.packets) != self.count:
            raise ValueError("the packets don't fill the file")

    def with_packets(self, packets) -> bytes:
        """The same movie with other payloads: same number of frames, same sound."""
        if len(packets) != self.count:
            raise ValueError(f"{len(packets)} frames, not {self.count}")
        body = b"".join(struct.pack("<I", len(p) << 14 | n) + p for p, n in packets)
        head = bytearray(self.head)
        struct.pack_into("<3I", head, 32, max(len(p) for p, _ in packets) + 4, len(head) + len(body),
                         len(head) + len(body) + self.keys_at - self.tail_at)
        return bytes(head) + body + self.tail


def decode(mods: Mods, damaged: dict = {}):
    """(frames, bits of video in each packet, counters). damaged: {frame: first bad macroblock} that may fail, and must."""
    size = mods.w * mods.h * 3 // 2
    pics, st = np.zeros(6 * size, np.uint8), np.zeros(ST_SIZE, np.int64)
    out, ends = np.zeros((mods.count, size), np.uint8), []
    for n, (payload, _) in enumerate(mods.packets):
        cur = n % 6
        decode_frame(swap(payload), st, pics, cur, mods.w, mods.h)
        if (st[MB] if st[BAD] else None) != damaged.get(n):
            raise ValueError(f"frame {n}: bad stream ({st[BAD]}) at bit {st[POS]}, macroblock {st[MB]}")
        if st[BAD]:
            conceal(st, pics, cur, mods.w, mods.h)
        out[n] = pics[cur * size:(cur + 1) * size]
        ends.append(int(st[POS]))
    return out, ends, st


def after_sound(payload: bytes, at: int, count: int) -> int:
    """Bytes left after `count` stereo SX sound packets that start at `at`; -1 if they run out of the payload. Between two frames'
    video it is 0 or 2 (padding). The first packets of a movie are longer; this does not know them."""
    for _ in range(2 * count):
        if at + 4 > len(payload):
            return -1
        at += (20, 14, 12, 10)[payload[at + 3] >> 4 & 3]
    return len(payload) - at


def ffmpeg_frames(path: Path, size: int) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, size)


def main():
    path = Path(sys.argv[1])
    mods = Mods(path.read_bytes())
    if mods.with_packets(mods.packets) != path.read_bytes():
        sys.exit("the container does not repack to the same bytes")
    ours, ends, st = decode(mods, {int(a): int(b) for a, b in (x.split(":") for x in sys.argv[2:])})
    theirs = ffmpeg_frames(path, ours.shape[1])
    same = next((n for n, (a, b) in enumerate(zip(ours, theirs)) if (a != b).any()), len(ours))
    print(len(ours), "frames, the first", same, "the same in ffmpeg;", st[STAT + 23], "blocks from outside the picture")
    rest = [after_sound(p, (end + 15) // 16 * 2, n) for (p, n), end in zip(mods.packets, ends)]
    print("bytes left after the sound: frames", {k: rest[1:].count(k) for k in set(rest[1:])})
    print("P macroblocks by kind", dict(enumerate(st[STAT:STAT + 10].tolist())), "parts 16/8/4/2:", st[STAT + 16:STAT + 20].tolist())
    print("8x8 / 4x4 residuals", st[STAT + 10:STAT + 12].tolist(), "escapes", st[STAT + 20:STAT + 23].tolist())
    print("intra modes", st[STAT + 24:STAT + 33].tolist(), "last quantizer", int(st[QUANT]))


if __name__ == "__main__":
    main()
