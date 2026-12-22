"""mobiclip_enc.py: encodes the frames after a movie's first one (P frames) for tools/mobiclip.py's container.

The first frame stays the original's. Every macroblock is copied from the frame before, in parts down to 4x4 with their own motion,
plus coefficients; intra blocks are never needed: a scene that changes gets its new picture as coefficients. Choices are made by
rate-distortion: squared error + LAMBDA(quantizer) * bits. The reconstruction runs the decoder's own functions, so what is
predicted from is what the player will have.
"""
import numpy as np
from numba import njit

import mobiclip as m
from mobiclip import (BAD, ESCAPE, FLAGS4_INTER, FLAGS8_INTER, MAT, MOTION, POS, QUANT, RESIDUE, RL_LEN, RL_SYM, ST_SIZE, TAB, ZIGZAG4,
                      ZIGZAG8, add_residual, chroma, copy_all, dequant, guess_motion, mv_ok, size_index)

# ---- code tables ---------------------------------------------------------------------------------------------------------


def _run_codes():
    """(bits, how many) of every (last, run, |level|) in table 0, the one of P frames, without the sign; 0 bits = only as raw."""
    plain = {sym: (code, n) for k, (code, n, sym) in enumerate(zip(m.codes(RL_LEN), RL_LEN, RL_SYM[0])) if sym}
    esc, n_esc = m.codes(RL_LEN)[ESCAPE], RL_LEN[ESCAPE]
    out = np.zeros((2, 64, 64, 2), np.int64)
    for last in range(2):
        for run in range(64):
            for level in range(1, 64):
                ways = []
                if level < 32 and (last << 11 | run << 5 | level) in plain:
                    ways.append(plain[last << 11 | run << 5 | level])
                less = level - RESIDUE[0, last * 64 + run]
                if 0 < less < 32 and (last << 11 | run << 5 | less) in plain:
                    code, n = plain[last << 11 | run << 5 | less]
                    ways.append(((esc << 1) << n | code, n_esc + 1 + n))
                short = run - RESIDUE[0, 128 + last * 64 + level]
                if 0 <= short < 64 and level < 32 and (last << 11 | short << 5 | level) in plain:
                    code, n = plain[last << 11 | short << 5 | level]
                    ways.append(((esc << 2 | 2) << n | code, n_esc + 2 + n))
                if ways:
                    out[last, run, level] = min(ways, key=lambda w: w[1])
    return out


def _kind_codes():
    """[size of the part][kind] -> (bits, how many)."""
    out = np.zeros((16, 10, 2), np.int64)
    for j, (lengths, syms) in enumerate(m.MV_CODES[0]):
        lengths = [int(c) for c in lengths]
        for code, n, sym in zip(m.codes(lengths), lengths, syms):
            out[j, int(sym)] = code, n
    return out


def _forward(size):
    """The matrix that turns pixels into the coefficients whose inverse transform gives them back."""
    st = np.zeros(ST_SIZE, np.int64)
    basis = np.zeros((size, size))
    for k in range(size):
        st[:] = 0
        st[k] = 4096
        m.idct(st, 0, size)
        basis[k] = st[:size] / 4096
    return 8 * basis / (basis ** 2).sum(1, keepdims=True)


RUNS, KINDS = _run_codes(), _kind_codes()
RAW = int(m.codes(RL_LEN)[ESCAPE]) << 2 | 3, RL_LEN[ESCAPE] + 2
FORWARD4, FORWARD8 = _forward(4), _forward(8)
CODE4 = np.array([FLAGS4_INTER.tolist().index(k) if k else 0 for k in range(16)])
CODE8 = np.array([FLAGS8_INTER.tolist().index(k) for k in range(64)])

# ---- bits ----------------------------------------------------------------------------------------------------------------


@njit(cache=True)
def put(out, st, value, n):
    for k in range(n - 1, -1, -1):
        if value >> k & 1:
            out[st[POS] >> 3] |= 128 >> (st[POS] & 7)
        st[POS] += 1


@njit(cache=True)
def ue_bits(v):
    n = 1
    while (v + 1) >> n:
        n += 1
    return 2 * n - 1


@njit(cache=True)
def put_ue(out, st, v):
    put(out, st, v + 1, ue_bits(v))


@njit(cache=True)
def se_code(v):
    return 2 * v - 1 if v > 0 else -2 * v


# ---- one block of coefficients ---------------------------------------------------------------------------------------------
# co: levels in zigzag order. For each of a macroblock's 6 blocks: 64 of the 8x8 transform, then 4 x 16 of the 4x4 ones.


@njit(cache=True)
def quantize(diff, at, stride, co, to, size, quant, keep):
    """Levels of diff's block; returns how many are not zero. keep: what a level rounds up from is 1 - keep."""
    f = FORWARD4 if size == 4 else FORWARD8
    count = 0
    for pos in range(size * size):
        z = ZIGZAG4[pos] if size == 4 else ZIGZAG8[pos]
        across, down = z // size, z % size
        c = 0.0
        for y in range(size):
            row = 0.0
            for x in range(size):
                row += diff[at + y * stride + x] * f[across, x]
            c += row * f[down, y]
        q = dequant(quant, size, pos)
        level = int(abs(c) / q + keep)
        level = min(level, 2047)
        co[to + pos] = level if c > 0 else -level
        count += level > 0
    return count


@njit(cache=True)
def run_length(co, at, size, out, st, write):
    """Bits of a block with at least one level; writes them if write."""
    n = size * size
    end = n - 1
    while co[at + end] == 0:
        end -= 1
    run = bits = 0
    for pos in range(end + 1):
        v = co[at + pos]
        if v == 0:
            run += 1
            continue
        last, level = int(pos == end), abs(v)
        if level < 64 and RUNS[last, run, level, 1]:
            bits += RUNS[last, run, level, 1] + 1
            if write:
                put(out, st, RUNS[last, run, level, 0], RUNS[last, run, level, 1])
                put(out, st, int(v < 0), 1)
        else:
            bits += RAW[1] + 19
            if write:
                put(out, st, RAW[0], RAW[1])
                put(out, st, last, 1)
                put(out, st, run, 6)
                put(out, st, v & 4095, 12)
        run = 0
    return bits


@njit(cache=True)
def rebuild(st, co, at, size, buf, to, stride):
    for pos in range(size * size):
        if co[at + pos]:
            st[MAT + (ZIGZAG4[pos] if size == 4 else ZIGZAG8[pos])] = co[at + pos] * dequant(st[QUANT], size, pos)
    add_residual(st, size, buf, to, stride)


@njit(cache=True)
def block_error(src, a, buf, b, stride, buf_stride, size):
    total = 0
    for y in range(size):
        for x in range(size):
            d = int(src[a + y * stride + x]) - int(buf[b + y * buf_stride + x])
            total += d * d
    return total


@njit(cache=True)
def code_block(st, out, src, s, pics, p, stride, co, base, diff, lam, scratch):
    """Choose how to code the 8x8 block at src[s], predicted at pics[p]: 0 not at all, 1 as 8x8, 16 + flags as 4x4 ones. Leaves the
    picture in pics and the levels in co."""
    none = block_error(src, s, pics, p, stride, stride, 8)
    if none <= 4 * lam:
        return 0
    for y in range(8):
        for x in range(8):
            diff[y * 8 + x] = float(src[s + y * stride + x]) - float(pics[p + y * stride + x])
            pics[scratch + y * 8 + x] = pics[scratch + 64 + y * 8 + x] = pics[p + y * stride + x]
    best, how = float(none), 0
    if quantize(diff, 0, 8, co, base, 8, st[QUANT], 0.25):
        rebuild(st, co, base, 8, pics, scratch, 8)
        cost = block_error(src, s, pics, scratch, stride, 8, 8) + lam * (2 + run_length(co, base, 8, out, st, False))
        if cost < best:
            best, how = cost, 1
    flags, cost = 0, lam * 5.0
    for k in range(4):
        at, to = 4 * (k & 1) + 32 * (k >> 1), base + 64 + 16 * k
        there = s + 4 * (k & 1) + 4 * (k >> 1) * stride
        plain = block_error(src, there, pics, scratch + 64 + at, stride, 8, 4)
        if quantize(diff, at, 8, co, to, 4, st[QUANT], 0.25):
            rebuild(st, co, to, 4, pics, scratch + 64 + at, 8)
            coded = block_error(src, there, pics, scratch + 64 + at, stride, 8, 4) + lam * run_length(co, to, 4, out, st, False)
            if coded < plain:
                flags |= 1 << k
                cost += coded
                continue
            for y in range(4):
                for x in range(4):
                    pics[scratch + 64 + at + 8 * y + x] = pics[p + (4 * (k >> 1) + y) * stride + 4 * (k & 1) + x]
        cost += plain
    if flags and cost < best:
        best, how = cost, 16 + flags
    if how:
        chosen = scratch if how == 1 else scratch + 64
        for y in range(8):
            for x in range(8):
                pics[p + y * stride + x] = pics[chosen + y * 8 + x]
    return how


# ---- motion --------------------------------------------------------------------------------------------------------------
# A part is (w, h) out of 16, 8, 4 at a place on that grid. PARTS lists all 49, small ones first.

SIDES = (4, 8, 16)
PARTS = np.array([(x, y, w, h) for w, h in sorted(((w, h) for w in SIDES for h in SIDES), key=lambda s: s[0] * s[1])
                  for y in range(0, 16, h) for x in range(0, 16, w)])
_AT = {tuple(p): k for k, p in enumerate(PARTS.tolist())}
WHOLE = _AT[0, 0, 16, 16]
# the two halves of each part: [part][0] one above the other (kind 8), [part][1] side by side (kind 9); -1: too small
HALVES = np.array([[[_AT[x, y, w, h // 2], _AT[x, y + h // 2, w, h // 2]] if h > 4 else [-1, -1],
                    [_AT[x, y, w // 2, h], _AT[x + w // 2, y, w // 2, h]] if w > 4 else [-1, -1]] for x, y, w, h in PARTS.tolist()])
MAX_MOVES = 64


@njit(cache=True)
def cell_errors(src, pics, ref, w, h, x, y, mx, my, cells, n):
    """Squared error of each 4x4 cell of a macroblock's luma under a motion; a cell that leaves the picture gets a huge one."""
    kind = (mx & 1) | (my & 1) << 1
    total = 0
    for c in range(16):
        cx, cy = x + 4 * (c & 3), y + 4 * (c >> 2)
        if not mv_ok(w, h, cx, cy, 4, 4, mx, my):
            cells[n, c] = 1 << 40
            total += 1 << 40
            continue
        e = 0
        for r in range(4):
            a, b = (cy + r) * w + cx, ref + (cy + r + (my >> 1)) * w + cx + (mx >> 1)
            for k in range(4):
                d = int(src[a + k]) - m.moved(pics, b + k, w, kind)
                e += d * d
        cells[n, c] = e
        total += e
    return total


@njit(cache=True)
def add_move(moves, n, mx, my):
    if n >= MAX_MOVES:
        return n
    for k in range(n):
        if moves[k, 0] == mx and moves[k, 1] == my:
            return n
    moves[n, 0], moves[n, 1] = mx, my
    return n + 1


@njit(cache=True)
def choose_motion(st, src, pics, ref, w, h, x, y, lam, moves, cells, best, scroll):
    """Fills best[part] = (motion number or -1 / -2 for halves, cost) for the macroblock."""
    gx, gy = st[MOTION], st[MOTION + 1]
    n = add_move(moves, 0, gx, gy)
    n = add_move(moves, n, 0, 0)
    n = add_move(moves, n, 0, 2 * scroll)
    top, done = 0, 0
    low = 1 << 60
    # the listed motions, then small steps around the best one while that helps
    for step in range(12):
        while done < n:
            e = cell_errors(src, pics, ref, w, h, x, y, moves[done, 0], moves[done, 1], cells, done)
            if e < low:
                low, top = e, done
            done += 1
        if low <= 256 * 2 or n >= MAX_MOVES - 4:
            break
        d = 2 if step < 6 else 1
        bx, by = moves[top, 0], moves[top, 1]
        n = add_move(moves, n, bx + d, by)
        n = add_move(moves, n, bx - d, by)
        n = add_move(moves, n, bx, by + d)
        n = add_move(moves, n, bx, by - d)
        if n == done and d == 1:
            break
    for k in range(len(PARTS)):
        px, py, pw, ph = PARTS[k, 0], PARTS[k, 1], PARTS[k, 2], PARTS[k, 3]
        table = size_index(ph) * 4 + size_index(pw)
        cost, how = 1e18, 0
        for v in range(n):
            e = 0
            for cy in range(py // 4, (py + ph) // 4):
                for cx in range(px // 4, (px + pw) // 4):
                    e += cells[v, cy * 4 + cx]
            if v == 0:
                bits = KINDS[table, 0, 1]
            else:
                bits = KINDS[table, 1, 1] + ue_bits(se_code(moves[v, 0] - gx)) + ue_bits(se_code(moves[v, 1] - gy))
            # a part that is copied badly gets coefficients: they cost about this much less than the error they take away
            c = min(float(e), lam * pw * ph + 0.35 * e) + lam * bits
            if c < cost and mv_ok(w, h, x + px, y + py, pw, ph, moves[v, 0], moves[v, 1]):
                cost, how = c, v
        for s in range(2):
            a, b = HALVES[k, s, 0], HALVES[k, s, 1]
            if a >= 0:
                c = best[a, 1] + best[b, 1] + lam * KINDS[table, 8 + s, 1]
                if c < cost:
                    cost, how = c, -1 - s
        best[k, 0], best[k, 1] = how, cost


@njit(cache=True)
def put_motion(st, out, pics, ref, dst, w, h, i, x, y, moves, best, stack):
    """Write the chosen parts and copy them."""
    stack[0] = WHOLE
    n = 1
    while n:
        n -= 1
        k = stack[n]
        px, py, pw, ph = PARTS[k, 0], PARTS[k, 1], PARTS[k, 2], PARTS[k, 3]
        table, how = size_index(ph) * 4 + size_index(pw), int(best[k, 0])
        kind = 7 - how if how < 0 else int(how > 0)
        put(out, st, KINDS[table, kind, 0], KINDS[table, kind, 1])
        if how < 0:
            stack[n], stack[n + 1] = HALVES[k, kind - 8, 1], HALVES[k, kind - 8, 0]
            n += 2
            continue
        mx, my = moves[how, 0], moves[how, 1]
        if kind:
            put_ue(out, st, se_code(mx - st[MOTION]))
            put_ue(out, st, se_code(my - st[MOTION + 1]))
        st[MOTION + 2 * i + 4], st[MOTION + 2 * i + 5] = mx, my
        copy_all(pics, ref, dst, w, h, x + px, y + py, pw, ph, mx, my)


# ---- frame ---------------------------------------------------------------------------------------------------------------


@njit(cache=True)
def encode_frame(st, src, pics, cur, w, h, quant, scroll, out, co, diff, moves, cells, best, stack, how):
    """One P frame into out (cleared by the caller); st[POS]: its bits. pics: the six frames, then 128 bytes of scratch."""
    frame = w * h * 3 // 2
    ref, dst, scratch = (cur - 1) % 6 * frame, cur * frame, 6 * frame
    lam = 0.85 * 2.0 ** ((quant - 12) / 3)
    st[POS] = st[TAB] = 0
    put(out, st, 0, 1)
    put_ue(out, st, se_code(quant - st[QUANT]))
    st[QUANT] = quant
    for k in range(MOTION, MOTION + w // 8 + 6):
        st[k] = 0
    for mb in range(w * h // 256):
        i, x, y = mb % (w // 16), mb % (w // 16) * 16, mb // (w // 16) * 16
        guess_motion(st, i)
        choose_motion(st, src, pics, ref, w, h, x, y, lam, moves, cells, best, scroll)
        put_motion(st, out, pics, ref, dst, w, h, i, x, y, moves, best, stack)
        flags = 0
        for k in range(6):
            if k < 4:
                at, stride = (y + 8 * (k >> 1)) * w + x + 8 * (k & 1), w
            else:
                at, stride = chroma(st, w, h, k - 4) + (y >> 1) * (w >> 1) + (x >> 1), w >> 1
            how[k] = code_block(st, out, src, at, pics, dst + at, stride, co, 128 * k, diff, lam, scratch)
            if how[k]:
                flags |= 1 << k
        put_ue(out, st, CODE8[flags])
        for k in range(6):
            if how[k] == 1:
                put_ue(out, st, 0)
                run_length(co, 128 * k, 8, out, st, True)
            elif how[k]:
                put_ue(out, st, CODE4[how[k] - 16])
                for b in range(4):
                    if how[k] >> b & 1:
                        run_length(co, 128 * k + 64 + 16 * b, 4, out, st, True)


def encode(mods: m.Mods, frames, scroll, starts, quant: int, limit: int):
    """The movie with other frames: (packets for Mods.with_packets, what the player will show, quantizers).

    frames: yuv420p per frame, the first one as good as the original's. scroll[n]: pixels the text moved up since frame n - 1.
    starts[n]: where the sound starts in packet n. quant: the quantizer; a frame over `limit` bytes gets a coarser one."""
    w, h, size = mods.w, mods.h, frames.shape[1]
    pics, st = np.zeros(6 * size + 128, np.uint8), np.zeros(ST_SIZE, np.int64)
    m.decode_frame(m.swap(mods.packets[0][0]), st, pics, 0, w, h)
    if st[BAD]:
        raise ValueError("the first frame does not decode")
    out = np.zeros(1 << 17, np.uint8)
    work = (np.zeros(6 * 128, np.int64), np.zeros(64), np.zeros((MAX_MOVES, 2), np.int64), np.zeros((MAX_MOVES, 16), np.int64),
            np.zeros((len(PARTS), 2)), np.zeros(64, np.int64), np.zeros(6, np.int64))
    packets, shown, used = [mods.packets[0]], np.zeros_like(frames), [int(st[QUANT])]
    shown[0] = pics[:size]
    for n in range(1, len(frames)):
        payload, count = mods.packets[n]
        sound = payload[starts[n]:]
        q, before = quant, int(st[QUANT])
        while True:
            out[:] = 0
            st[QUANT] = before
            encode_frame(st, frames[n], pics, n % 6, w, h, q, int(scroll[n]), out, *work)
            words = (int(st[POS]) + 15) // 16
            total = 2 * words + len(sound)
            total += total & 2
            if total <= limit:
                break
            q += 2
            if q > 51:
                raise ValueError(f"frame {n} does not fit in {limit} bytes")
        video = m.swap(out[:2 * words].tobytes()).tobytes()
        packets.append(((video + sound).ljust(total, b"\0"), count))
        shown[n] = pics[n % 6 * size:(n % 6 + 1) * size]
        used.append(q)
    return packets, shown, used
