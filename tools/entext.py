"""entext.py: English script text -> the game's 16-bit words, and pixel wrapping.

A run of letters (font.CHARS) is packed two per word, low byte first; an odd run ends in font.PAD. Any other character
is looked up in tbl/jp.tbl and stays one Japanese glyph. A line break is the two characters \\n, as in script/*.json.
"""
from __future__ import annotations

import re
from functools import lru_cache

import extract
import font

NL_WORD = 0xFFFE
JP_ADVANCE = {16: 16, 12: 12}
TITLE = re.compile(r"\b(?:Ms|Mr|Mrs|Dr)\.$")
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


def wrap(text: str, limit: int, cell: int = 16, *, last: int | None = None, rows: int | None = None) -> list[str]:
    """Break text at spaces so that every line fits limit pixels; existing breaks stay.

    When a wrapped paragraph ends in a single orphan word, pull the last word of the preceding line
    down if it still fits without adding a row. "Ms." and the like stay with their name on the same terms.
    """
    lines = []
    space = word_width(" ", cell)

    def fill(words: list[str], keep_titles: bool) -> list[list[str]]:
        out: list[list[str]] = []
        cur: list[str] = []
        used = 0
        for word in words:
            w = word_width(word, cell)
            if cur and used + space + w > limit:
                title = cur.pop() if keep_titles and len(cur) > 1 and TITLE.search(cur[-1]) else None
                out.append(cur)
                cur, used = ([title], word_width(title, cell)) if title else ([], 0)
            used += w + (space if cur else 0)
            cur.append(word)
        return [*out, cur]

    for para in text.split(extract.JSON_NL):
        words = para.split(" ")
        plines = fill(words, False)
        if any(TITLE.search(row[-1]) for row in plines[:-1]):
            kept = fill(words, True)
            if len(kept) == len(plines) and all(width(" ".join(r), cell) <= limit for r in kept):
                plines = kept
        if len(plines) >= 2 and len(plines[-1]) == 1 and len(plines[-2]) >= 3 and "" not in plines[-2]:
            cand = [plines[-2][-1], plines[-1][0]]
            row_lim = last if (last is not None and rows is not None and len(lines) + len(plines) == rows) else limit
            if width(" ".join(cand), cell) <= row_lim:
                plines[-2] = plines[-2][:-1]
                plines[-1] = cand
        lines.extend(" ".join(r) for r in plines)
    return lines
