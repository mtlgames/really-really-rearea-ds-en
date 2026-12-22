"""font.py: the English glyphs for data/lt12.bin (16x16 cells) and data/LC12.bin (12x12 cells).

English text is stored as one byte per letter, two letters per 16-bit text word (tools/entext.py). Letter byte c
(0x20..0x91) is drawn from glyph slot GLYPH0 + (c - 0x20): the game's Greek and Cyrillic rows, which no string uses
(tests/test_engine.py checks that against script/). Both font files get the same letters, so one string can go to
either font.

  python -X utf8 tools/font.py --subset SRC.bdf   write fonts/rearea12.bdf, the letters we use, from a full BDF
  python -X utf8 tools/font.py --preview OUT.png  draw the sample text of --preview at 2x
"""
from __future__ import annotations

import argparse
import struct
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / "fonts" / "rearea12.bdf"

GLYPH0 = 0x179      # first Greek slot
FIRST, LAST = 0x20, 0x91
PAD = 0x7F          # fills the second half of a word when a run has an odd number of letters: no ink, no width
SPACER = 0x91       # one blank pixel, for centring
NSLOTS = LAST - FIRST + 1

# Letters outside ASCII, by byte. The rest of 0x80..0x90 is free.
EXTRA = {
    0x80: "\u201c", 0x81: "\u201d", 0x82: "\u2018", 0x83: "\u2019", 0x84: "\u2014", 0x85: "\u2026", 0x86: "\u00e9",
    0x87: "\u266a", 0x88: "\u2605", 0x89: "\u2606", 0x8A: "\u2665", 0x8B: "\u00d7", 0x8C: "\u00b0", 0x8D: "\u2192",
}
CHARS = {c: chr(c) for c in range(0x20, 0x7F)} | EXTRA
BYTE_OF = {ch: c for c, ch in CHARS.items()}


@dataclass(frozen=True)
class Glyph:
    advance: int
    left: int                 # x of the first column
    top: int                  # rows above the baseline of the first row
    rows: tuple[str, ...]     # "#." strings


def read_bdf(path: Path) -> dict[int, Glyph]:
    out: dict[int, Glyph] = {}
    code = adv = None
    box = None
    lines = iter(path.read_text(encoding="utf-8").splitlines())
    for line in lines:
        key, _, val = line.partition(" ")
        if key == "ENCODING":
            code = int(val.split()[0])
        elif key == "DWIDTH":
            adv = int(val.split()[0])
        elif key == "BBX":
            box = [int(v) for v in val.split()]
        elif key == "BITMAP":
            w, h, x, y = box
            rows = []
            for _ in range(h):
                hexrow = next(lines).strip()
                bits = bin(int(hexrow, 16))[2:].zfill(len(hexrow) * 4)[:w] if hexrow else ""
                rows.append(bits.replace("0", ".").replace("1", "#"))
            out[code] = Glyph(adv, x, y + h, tuple(rows))
    return out


def write_bdf(path: Path, glyphs: dict[int, Glyph], comment: str) -> None:
    out = ["STARTFONT 2.1", f"COMMENT {comment}", "FONT -rearea-ReaReaTwelve-Medium-R-Normal--12-120-75-75-P-60-ISO10646-1",
           "SIZE 12 75 75", "FONTBOUNDINGBOX 12 12 0 -2", "STARTPROPERTIES 2", "FONT_ASCENT 10", "FONT_DESCENT 2",
           "ENDPROPERTIES", f"CHARS {len(glyphs)}"]
    for code, g in sorted(glyphs.items()):
        w, h = len(g.rows[0]) if g.rows else 0, len(g.rows)
        out += [f"STARTCHAR U+{code:04X}", f"ENCODING {code}", f"SWIDTH {g.advance * 80} 0", f"DWIDTH {g.advance} 0",
                f"BBX {w} {h} {g.left} {g.top - h}", "BITMAP"]
        nb = (w + 7) // 8
        for r in g.rows:
            out.append(f"{int(r.replace('.', '0').replace('#', '1').ljust(nb * 8, '0'), 2):0{nb * 2}X}")
        out.append("ENDCHAR")
    out.append("ENDFONT")
    path.parent.mkdir(exist_ok=True)
    path.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")


def load() -> dict[int, Glyph]:
    """Glyph by letter byte."""
    src = read_bdf(FONT)
    missing = [f"U+{ord(ch):04X}" for ch in CHARS.values() if ord(ch) not in src]
    if missing:
        raise SystemExit(f"{FONT.name}: no glyph for {' '.join(missing)}")
    return {c: src[ord(ch)] for c, ch in CHARS.items()}


def widths() -> bytes:
    """Advance in pixels for letter bytes FIRST..LAST."""
    g = load()
    w = bytearray(NSLOTS)
    for c, gl in g.items():
        w[c - FIRST] = gl.advance
    w[SPACER - FIRST] = 1
    return bytes(w)


def text_width(text: str, table: bytes | None = None) -> int:
    table = table or widths()
    return sum(table[BYTE_OF[ch] - FIRST] for ch in text)


def pack_cell(g: Glyph, cell: int, baseline: int) -> bytes:
    """One glyph as the game stores it: 2 bits a pixel, low bits first, ink = 1."""
    out = bytearray()
    for y in range(cell):
        row = 0
        r = y - (baseline - g.top)
        if 0 <= r < len(g.rows):
            for x, ch in enumerate(g.rows[r]):
                if ch == "#":
                    px = g.left + x
                    if not 0 <= px < cell:
                        raise ValueError(f"glyph ink at x={px} leaves the {cell}px cell")
                    row |= 1 << (2 * px)
        out += row.to_bytes(cell // 4, "little")
    ink = range(baseline - g.top, baseline - g.top + len(g.rows))
    if g.rows and (ink.start < 0 or ink.stop > cell):
        raise ValueError(f"glyph rows {ink.start}..{ink.stop} leave the {cell}px cell")
    return bytes(out)


# cell size -> (bytes per glyph, baseline row): the same baselines as the game's own full-width letters
CELLS = {16: (64, 13), 12: (36, 10)}


def patch(blob: bytes, cell: int) -> bytes:
    """Return the font file with the English glyphs in their slots (the caller re-signs it)."""
    size, baseline = CELLS[cell]
    out = bytearray(blob)
    glyphs = load()
    for c in range(FIRST, LAST + 1):
        off = (GLYPH0 + c - FIRST) * size
        out[off: off + size] = pack_cell(glyphs[c], cell, baseline) if c in glyphs else bytes(size)
    struct.pack_into("<I", out, len(out) - 4, 0)
    return bytes(out)


def draw(img, xy, text, fill, glyphs=None):
    """Draw text on a PIL image; xy is the left end of the baseline. For previews."""
    glyphs = glyphs or load()
    x, y = xy
    for ch in text:
        g = glyphs[BYTE_OF[ch]]
        for r, row in enumerate(g.rows):
            for i, p in enumerate(row):
                if p == "#" and 0 <= x + g.left + i < img.width and 0 <= y - g.top + r < img.height:
                    img.putpixel((x + g.left + i, y - g.top + r), fill)
        x += g.advance
    return x


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--subset", type=Path)
    ap.add_argument("--preview", type=Path)
    a = ap.parse_args()
    if a.subset:
        src = read_bdf(a.subset)
        want = {ord(ch) for ch in CHARS.values()}
        miss = sorted(want - set(src))
        if miss:
            raise SystemExit("not in the source font: " + " ".join(f"U+{m:04X}" for m in miss))
        write_bdf(FONT, {c: src[c] for c in want}, "Subset of Ark Pixel Font 12px proportional (latin), OFL 1.1; see fonts/OFL.txt")
        print(f"{FONT.relative_to(ROOT).as_posix()}: {len(want)} glyphs")
    if a.preview:
        from PIL import Image
        lines = ['"You can use magic?', "Primula can, you mean?\u2026\"", "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
                 "abcdefghijklmnopqrstuvwxyz", "0123456789 !?.,:;'\"()-+=/%&@#*", "\u201cquote\u201d \u2018x\u2019 \u2014 \u2026 \u00e9 \u266a\u2605\u2606\u2665\u00d7\u00b0\u2192",
                 "The quick brown fox jumps over the lazy dog."]
        img = Image.new("RGB", (240, 16 * len(lines) + 4), (90, 80, 75))
        for i, t in enumerate(lines):
            draw(img, (4, 16 * i + 14), t, (255, 255, 255))
        img.resize((img.width * 3, img.height * 3), Image.NEAREST).save(a.preview)


if __name__ == "__main__":
    main()
