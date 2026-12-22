"""entext.py: English script text -> the game's 16-bit words, and pixel wrapping.

A run of letters (font.CHARS) is packed two per word, low byte first; an odd run ends in font.PAD. Any other character
is looked up in tbl/jp.tbl and stays one Japanese glyph. A line break is the two characters \\n, as in script/*.json.
"""
from __future__ import annotations

from functools import lru_cache

import extract
import font

NL_WORD = 0xFFFE
JP_ADVANCE = {16: 16, 12: 12}
SPACER = "\ue000"               # one blank pixel (insert.py and marker.py only; never in script/*.json)


@lru_cache(maxsize=1)
def _jp() -> dict[str, int]:
    return {ch: gid for gid, ch in extract.build_glyph_map().items()}


@lru_cache(maxsize=1)
def _widths() -> bytes:
    return font.widths()


def width(text: str, cell: int = 16) -> int:
    """Pixels a single line advances."""
    w = _widths()
    return sum(w[font.BYTE_OF[ch] - font.FIRST] if ch in font.BYTE_OF else 1 if ch == SPACER else JP_ADVANCE[cell]
               for ch in text)


@lru_cache(maxsize=100_000)
def word_width(word: str, cell: int) -> int:
    return width(word, cell)


def blank(px: int) -> str:
    """Exactly px blank pixels in as few letters as possible (the typewriter spends time on each)."""
    n, rest = divmod(px, word_width(" ", 16))
    return " " * n + SPACER * rest


def encode(text: str, *, indent: int = 0) -> list[int]:
    """Words for text; indent = blank pixels before every line (centring)."""
    out: list[int] = []
    run: list[int] = []

    def flush():
        if len(run) % 2:
            run.append(font.PAD)
        out.extend(a | b << 8 for a, b in zip(run[::2], run[1::2]))
        run.clear()

    for i, line in enumerate(text.split(extract.JSON_NL)):
        if i:
            out.append(NL_WORD)
        for ch in blank(indent) + line if line else "":
            if ch in font.BYTE_OF:
                run.append(font.BYTE_OF[ch])
            elif ch == SPACER:
                run.append(font.SPACER)
            else:
                flush()
                if ch not in _jp():
                    raise ValueError(f"no glyph for {ch!r} (U+{ord(ch):04X}) in {text!r}")
                out.append(_jp()[ch])
        flush()
    return out


def wrap(text: str, limit: int, cell: int = 16) -> list[str]:
    """Break text at spaces so that every line fits limit pixels; existing breaks stay."""
    lines = []
    space = word_width(" ", cell)
    for para in text.split(extract.JSON_NL):
        cur: list[str] = []
        used = 0
        for word in para.split(" "):
            w = word_width(word, cell)
            if cur and used + space + w > limit:
                lines.append(" ".join(cur))
                cur, used = [], 0
            used += w + (space if cur else 0)
            cur.append(word)
        lines.append(" ".join(cur))
    return lines
