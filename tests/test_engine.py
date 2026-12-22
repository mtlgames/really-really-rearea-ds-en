"""The text engine patch, run in a CPU emulator beside the original code: Japanese must come out identical, English must
land where the width table says."""
import json
import struct
import sys
from pathlib import Path

import ndspy.codeCompression
import ndspy.rom
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import archive
import engine
import entext
import extract
import font

unicorn = pytest.importorskip("unicorn")
from unicorn import arm_const as ac

BUF, CTX, STR, FONT, STACK = 0x03000000, 0x03100000, 0x03101000, 0x03200000, 0x03300000


@pytest.fixture(scope="module")
def rom():
    return ndspy.rom.NintendoDSRom.fromFile(str(extract.ROM_PATH))


@pytest.fixture(scope="module")
def arm9(rom):
    return bytes(ndspy.codeCompression.decompress(rom.arm9))


@pytest.fixture(scope="module")
def patched(arm9):
    img = engine.Image(arm9, engine.ARM9_BASE)
    sym = engine.patch_arm9(img)
    return bytes(img.data), sym


@pytest.fixture(scope="module")
def fonts(rom):
    return {16: font.patch(bytes(rom.getFileByName("data/lt12.bin")), 16),
            12: font.patch(bytes(rom.getFileByName("data/LC12.bin")), 12)}


def run(code, entry, args, *, cell=16, font_data=b"", tiled=True, x=0, y=0, w=256, h=112, text=(), keep=0):
    uc = unicorn.Uc(unicorn.UC_ARCH_ARM, unicorn.UC_MODE_ARM)
    uc.mem_map(0x02000000, 0x400000)
    uc.mem_write(0x02000000, code)
    uc.mem_map(BUF, 0x400000)
    uc.mem_write(FONT, font_data)
    uc.mem_write(STR, struct.pack(f"<{len(text)}H", *text))
    adv, lh = (16, 16) if cell == 16 else (12, 14)
    bpg = cell * cell // 4
    uc.mem_write(CTX, struct.pack("<IHHIHHBBBBHH", BUF, w, h, (w * h // 2) | (0 if tiled else 0x80000000), x, y,
                                  adv, lh, cell, cell, bpg * 2, bpg))
    uc.mem_write(STACK, struct.pack("<I", keep))
    for r, v in zip((ac.UC_ARM_REG_R0, ac.UC_ARM_REG_R1, ac.UC_ARM_REG_R2, ac.UC_ARM_REG_R3), args):
        uc.reg_write(r, v)
    uc.reg_write(ac.UC_ARM_REG_SP, STACK)
    uc.reg_write(ac.UC_ARM_REG_LR, 0x023FF000)
    saved = [ac.UC_ARM_REG_R4 + i for i in range(8)]
    for i, r in enumerate(saved):
        uc.reg_write(r, 0x1111 * (i + 1))
    uc.emu_start(entry, 0x023FF000, count=5_000_000)
    assert uc.reg_read(ac.UC_ARM_REG_PC) == 0x023FF000, "routine did not return"
    assert [uc.reg_read(r) for r in saved] == [0x1111 * (i + 1) for i in range(8)], "callee-saved register clobbered"
    assert uc.reg_read(ac.UC_ARM_REG_SP) == STACK
    return uc.reg_read(ac.UC_ARM_REG_R0), bytes(uc.mem_read(BUF, w * h // 2)), bytes(uc.mem_read(CTX, 0x18))


@pytest.mark.parametrize("cell,h", [(16, 112), (12, 128)])
@pytest.mark.parametrize("tiled", [True, False])
@pytest.mark.parametrize("keep", [0, 1])
def test_japanese_draws_the_same(arm9, patched, fonts, cell, h, tiled, keep):
    code, sym = patched
    table = extract.load_table()
    raw = extract.encode_slice(table, "「魔法を使える？\\n　プリムラが、\\nですか？」")
    text = [*struct.unpack(f"<{len(raw) // 2}H", raw), 0x0DD8, 0xFFFF]
    for colour in (0, 1, 4, 7):
        kw = dict(cell=cell, font_data=fonts[cell], tiled=tiled, x=8, y=4, h=h, text=text, keep=keep)
        old = run(arm9, 0x020052E0, (STR, FONT, CTX, colour), **kw)
        new = run(code, sym["draw_string"], (STR, FONT, CTX, colour), **kw)
        assert old == new


def pixels(buf, w, h):
    """4bpp tiles to rows of pixel values."""
    out = [[0] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            b = buf[(y >> 3) * (w * 4) + (y & 7) * 4 + (x >> 3) * 32 + ((x & 7) >> 1)]
            out[y][x] = b >> 4 if x & 1 else b & 15
    return out


@pytest.mark.parametrize("cell,h", [(16, 112), (12, 128)])
def test_english_lands_by_width_table(patched, fonts, cell, h):
    code, sym = patched
    line = "".join(chr(c) for c in range(0x20, 0x7F))
    for part in (line[:32], line[32:64], line[64:], "Odd", "double  space", "\u201cQuote\u201d \u266a\u2026"):
        words = [*entext.encode(part), 0xFFFF]
        n, buf, ctx = run(code, sym["draw_string"], (STR, FONT, CTX, 0), cell=cell, font_data=fonts[cell], x=3, y=5,
                          h=h, text=words)
        assert n == 1 and struct.unpack_from("<HH", ctx, 12) == (3, 5)
        want = [[0] * 256 for _ in range(h)]
        glyphs, x = font.load(), 3
        for ch in part:
            g = glyphs[font.BYTE_OF[ch]]
            for r, row in enumerate(g.rows):
                for i, p in enumerate(row):
                    if p == "#":
                        want[5 + font.CELLS[cell][1] - g.top + r][x + g.left + i] = 1
            x += g.advance
        assert pixels(buf, 256, h) == want, part


def test_glyph_returns_its_advance(patched, fonts):
    code, sym = patched
    kw = dict(font_data=fonts[16], x=7)
    for s in ("Wi", "i", "  ", "m."):
        (word,) = entext.encode(s)
        r0, _, ctx = run(code, sym["draw_glyph"], (word, FONT, CTX, 0), **kw)
        assert r0 == font.text_width(s)
        assert struct.unpack_from("<H", ctx, 12)[0] == 7
    assert run(code, sym["draw_glyph"], (0x200, FONT, CTX, 0), **kw)[0] == 16


def test_ink_past_the_buffer_is_clipped(patched, fonts):
    code, sym = patched
    words = [*entext.encode("W" * 60), 0xFFFF]
    _, buf, _ = run(code, sym["draw_string"], (STR, FONT, CTX, 0), font_data=fonts[16], x=0, y=104, text=words)
    assert any(buf)


def test_overlay_patch_applies(rom):
    ov = rom.loadArm9Overlays()[0]
    img = engine.Image(bytes(ndspy.codeCompression.decompress(rom.files[ov.fileID])), engine.OV0_BASE)
    engine.patch_ov0(img)
    assert img.writes


def test_no_string_uses_the_borrowed_slots():
    gmap = extract.build_glyph_map()
    borrowed = {gmap[font.GLYPH0 + i] for i in range(font.NSLOTS)}
    for f in ROOT.glob("script/**/*.json"):
        for e in json.loads(f.read_text(encoding="utf-8"))["entries"]:
            assert not borrowed & set(e["jp"]), e["id"]


def test_font_files_stay_signed(fonts):
    for blob in fonts.values():
        assert archive.verify_checksum(archive.resign(blob))
