"""The movie codec: what the encoder writes, the decoder reads back exactly."""
import struct
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import build  # noqa: E402
import credits  # noqa: E402
import mobiclip as m  # noqa: E402
import mobiclip_enc as enc  # noqa: E402
import ndspy.rom  # noqa: E402


@pytest.fixture(scope="module")
def movie():
    if not build.ROM.exists():
        pytest.skip("needs the dump")
    return bytes(ndspy.rom.NintendoDSRom(build.ROM.read_bytes()).getFileByName(credits.NAME))


@pytest.mark.parametrize("size", [4, 8])
def test_coefficients_survive(size):
    """Small and big levels, short and long runs: every way of writing them (code, two escapes, raw)."""
    rng = np.random.default_rng(size)
    for trial in range(200):
        co = np.zeros(size * size, np.int64)
        filled = rng.random(size * size) < rng.choice([0.05, 0.3, 0.9])
        filled[rng.integers(size * size)] = True
        co[filled] = rng.integers(1, rng.choice([2, 6, 40, 90]), filled.sum()) * rng.choice([-1, 1], filled.sum())
        out, st = np.zeros(4096, np.uint8), np.zeros(m.ST_SIZE, np.int64)
        bits = enc.run_length(co, 0, size, out, st, True)
        assert st[m.POS] == bits
        want, got = np.full(64, 128, np.uint8), np.full(64, 128, np.uint8)
        st[m.QUANT] = 20
        enc.rebuild(st, co, 0, size, want, 0, 8)
        st[m.POS] = 0
        m.coefficients(out, st, got, 0, 8, size)
        assert st[m.BAD] == 0 and st[m.POS] == bits
        assert (want == got).all(), trial


@pytest.mark.parametrize("size", [4, 8])
def test_transform_gives_the_picture_back(size):
    rng = np.random.default_rng(1)
    diff = rng.integers(-90, 90, 64).astype(float)
    co, st, buf = np.zeros(64, np.int64), np.zeros(m.ST_SIZE, np.int64), np.full(64, 128, np.uint8)
    st[m.QUANT] = 12
    enc.quantize(diff, 0, 8, co, 0, size, 12, 0.5)
    enc.rebuild(st, co, 0, size, buf, 0, 8)
    part = np.s_[:size, :size]
    assert np.abs(buf.reshape(8, 8).astype(float)[part] - 128 - diff.reshape(8, 8)[part]).max() <= 3


def test_container_repacks_identical(movie):
    mods = m.Mods(movie)
    assert mods.with_packets(mods.packets) == movie


def test_encoded_frames_decode_to_what_the_encoder_saw(movie):
    mods = m.Mods(movie)
    _, starts = credits.decoded(mods)
    n = 10
    mods.count, mods.packets = n, mods.packets[:n]
    rng = np.random.default_rng(2)
    strip = np.where(rng.random((400, 32)) < 0.3, 235, 0).astype(np.uint8).repeat(4, 0).repeat(4, 1)[:, :128]
    frames = np.zeros((n, 256 * 192 * 3 // 2), np.uint8)
    frames[:, 256 * 192:] = 128
    for k in range(1, n):       # text that scrolls, and a picture that changes every frame
        luma = frames[k][:256 * 192].reshape(192, 256)
        luma[:, 100:228] = strip[3 * k:3 * k + 192]
        luma[:, :84] = np.add.outer(np.arange(192), np.arange(84)) // 2 + 6 * k
    packets, shown, used = enc.encode(mods, frames, np.full(n, 3), starts, 18, 6016)
    assert max(len(p) for p, _ in packets) <= 6016 and used[-1] == 18
    again = m.Mods.__new__(m.Mods)
    again.__dict__ |= mods.__dict__ | {"packets": packets}
    got, ends, _ = m.decode(again)
    assert (got == shown).all()
    assert np.abs(got[-1].astype(int) - frames[-1]).mean() < 3
    for (p, _), (q, _), at, end in zip(mods.packets, packets, starts, ends):
        assert q[(end + 15) // 16 * 2:].startswith(p[at:])


def test_bad_streams_are_refused(movie):
    broken = bytearray(movie)
    struct.pack_into("<I", broken, 12, 4096)
    with pytest.raises(ValueError, match="not a DS movie"):
        m.Mods(bytes(broken))
    with pytest.raises(ValueError, match="frame 723"):      # the damage in the dump itself
        m.decode(m.Mods(movie))
