"""credits.py: the ending credits (data/ed_0.mods): what the original shows, and the same frames with English text.

  python -X utf8 tools/credits.py strip      work/movies/credits_N.png: the scrolling text of the original as one long strip,
                                             with its y in the strip
  python -X utf8 tools/credits.py render     the movie with the text of gfx/credits.tsv, as the build makes it:
                                             work/movies/ed_0_en.mods and the sheet credits_en.png

gfx/credits.tsv: y<TAB>x (or `centre`)<TAB>English. y and x: where the original line starts on the strip.
The text part of a frame is black behind the letters, so a frame = original with x >= TEXT_X blanked + the strip at its offset.
"""
import hashlib
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import gfx
import gfx_survey
import mobiclip
import mobiclip_enc

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "work/movies"
CACHE = ROOT / "build/cache"
NAME = "data/ed_0.mods"
# The original stream is damaged, also in the dump No-Intro lists: from ROM offset 0xC10010 on, frame 723 is noise up to its
# sound, and the original game freezes there. Only macroblocks of the text are lost (the last row, from the seventh on).
BAD_FRAME, BAD_BLOCK, BAD_SOUND = 723, 183, 2062
QUANT = 18      # the original's is 22: finer, so that coding the pictures a second time costs nothing visible
BIGGEST = 6016  # bytes of the original's biggest packet
W, H = 256, 192
TEXT_X = 84     # the pictures on the left are 84 px wide
GAP = 24        # frames between two measurements of the scroll
TSV = ROOT / "gfx/credits.tsv"
STYLE = gfx.DEFAULTS | {"size": 11, "minx": 0.8}
RIGHT = 5       # margin at the right edge
TITLE_GONE = 280    # the first line stands alone, screen wide; the pictures come after it has left
LAST = 3600     # strip y after the last line


def original() -> bytes:
    return bytes(gfx_survey.rom()[0].getFileByName(NAME))


def decoded(mods: mobiclip.Mods) -> tuple[np.ndarray, list[int]]:
    """Every frame of the original as yuv420p bytes, and where the sound starts in each packet."""
    data, ends, _ = mobiclip.decode(mods, {BAD_FRAME: BAD_BLOCK})
    starts = [(end + 15) // 16 * 2 for end in ends]
    starts[BAD_FRAME] = BAD_SOUND
    left = {mobiclip.after_sound(p, at, n) for (p, n), at in zip(mods.packets[1:], starts[1:])}
    if not left <= {0, 2}:
        raise ValueError(f"the sound of {NAME} is not where it should be: {left}")
    return data, starts


def frames() -> np.ndarray:
    """Luma of every frame."""
    data, _ = decoded(mobiclip.Mods(original()))
    return data[:, :W * H].reshape(-1, H, W)


def offsets(y: np.ndarray) -> list[int]:
    """How far the text has scrolled up at each frame."""
    # The speed is a fraction of a pixel per frame: matching neighbours drifts, so match frames GAP apart and interpolate.
    text = (y[:, :, TEXT_X + 6:] > 110).astype(np.int32)
    at, pos, speed = [0], [0.0], 1.6
    for k in range(0, len(y) - GAP, GAP):
        a, b = text[k], text[k + GAP]
        guess = round(speed * GAP)
        errs = {}
        for s in range(max(0, guess - 12), guess + 13):
            ink = a[s:].sum() + b[:H - s].sum()
            if ink > 150:
                errs[s] = np.abs(a[s:] - b[:H - s]).sum() / ink
        s = min(errs, key=errs.get) if errs else None
        if s is not None and errs[s] < 0.6:
            speed = s / GAP
        at.append(k + GAP)
        pos.append(pos[-1] + speed * GAP)
    return [round(v) for v in np.interp(np.arange(len(y)), at, pos)]


def strip():
    y = frames()
    off = offsets(y)
    total = off[-1] + H
    acc, n = np.zeros((total, W - TEXT_X), np.float32), np.zeros((total, 1), np.float32)
    for k, o in enumerate(off):
        acc[o + 8:o + H - 8] += y[k][8:H - 8, TEXT_X:]
        n[o + 8:o + H - 8] += 1
    img = np.clip(acc / np.maximum(n, 1), 0, 255).astype(np.uint8)
    OUT.mkdir(parents=True, exist_ok=True)
    print(len(y), "frames, strip height", total)
    ink = np.flatnonzero((img > 90).sum(1) > 0)
    print("text rows", ink.min(), ink.max())
    col, cols = 620, 4
    for page in range(0, total, col * cols):
        sheet = Image.new("L", (cols * 2 * (W - TEXT_X + 24), col * 2))
        d = ImageDraw.Draw(sheet)
        for c in range(cols):
            part = img[page + c * col:page + (c + 1) * col]
            if not len(part):
                continue
            x = c * 2 * (W - TEXT_X + 24)
            sheet.paste(Image.fromarray(part).resize((part.shape[1] * 2, part.shape[0] * 2), Image.LANCZOS), (x + 44, 0))
            for r in range(0, len(part), 20):
                d.text((x + 2, r * 2), str(page + c * col + r), fill=130)
        path = OUT / f"credits_{page // (col * cols)}.png"
        sheet.save(path)
        print(path.relative_to(ROOT).as_posix())


def rows() -> list[tuple[int, int | None, str]]:
    """(y, x, English) of gfx/credits.tsv; x None = centred on the screen."""
    out = []
    for n, line in enumerate(TSV.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip() and not line.startswith("#"):
            cols = line.split("\t")
            if len(cols) != 3:
                raise ValueError(f"credits.tsv:{n}: {len(cols)} columns, not 3")
            out.append((int(cols[0]), None if cols[1] == "centre" else int(cols[1]), cols[2]))
    return out


def english(total: int) -> np.ndarray:
    """The whole strip, screen wide, with the English lines."""
    out = np.zeros((total, W), np.uint8)
    for y, x, text in rows():
        big = gfx.line_mask(text, STYLE, W - RIGHT - (x or RIGHT))
        big = np.pad(big, ((0, -len(big) % gfx.SS), (0, -big.shape[1] % gfx.SS)))
        ink = (gfx.down(big, big.shape[1] // gfx.SS, len(big) // gfx.SS) * 255).astype(np.uint8)
        at = (W - ink.shape[1]) // 2 if x is None else x
        spot = out[y - 2:y - 2 + len(ink), at:at + ink.shape[1]]
        np.maximum(spot, ink, out=spot)
    return out


def translated(data: np.ndarray, off: list[int]) -> np.ndarray:
    """The frames with the English text."""
    text = english(off[-1] + H)
    out = data.copy()
    for frame, o in zip(out, off):
        luma = frame[:W * H].reshape(H, W)
        end = min(H, max(0, LAST - o))      # `fin` below the last line stays
        left = 0 if o < TITLE_GONE else TEXT_X
        luma[:end, left:] = text[o:o + end, left:]
        for plane in frame[W * H:].reshape(2, H // 2, W // 2):
            plane[:end // 2, left // 2:] = 128
    return out


def make(data: bytes) -> tuple[bytes, str]:
    """data/ed_0.mods in English, and a line about it."""
    mods = mobiclip.Mods(data)
    was, starts = decoded(mods)
    off = offsets(was[:, :W * H].reshape(-1, H, W))
    want = translated(was, off)
    if np.abs(want[0].astype(int) - was[0]).max() > 24:
        raise ValueError("the first frame has text: it can't stay the original's")
    packets, shown, used = mobiclip_enc.encode(mods, want, np.diff(off, prepend=0), starts, QUANT, BIGGEST)
    new = mods.with_packets(packets)
    error = ((want.astype(np.int32) - shown) ** 2).mean(1)
    return new, (f"{NAME}: {len(data)} -> {len(new)} bytes, worst frame {10 * np.log10(255 ** 2 / max(error.max(), 1e-9)):.1f} dB "
                 f"({int(error.argmax())}), {sum(q > QUANT for q in used[1:])} frames with a coarser quantizer")


def movie(data: bytes) -> bytes:
    """make(), kept in build/cache under a hash of everything it depends on."""
    key = hashlib.sha1(data)
    for path in [TSV, *(ROOT / "tools" / n for n in ("credits.py", "mobiclip.py", "mobiclip_enc.py", "gfx.py")),
                 *sorted((ROOT / "fonts").glob("*"))]:
        if path.is_file():
            key.update(path.read_bytes())
    path = CACHE / f"credits-{key.hexdigest()[:16]}.mods"
    if not path.exists():
        new, line = make(data)
        print(line)
        CACHE.mkdir(parents=True, exist_ok=True)
        for old in CACHE.glob("credits-*.mods"):
            old.unlink()
        path.write_bytes(new)
    return path.read_bytes()


def render():
    path = OUT / "ed_0_en.mods"
    OUT.mkdir(parents=True, exist_ok=True)
    path.write_bytes(movie(original()))
    data, _, _ = mobiclip.decode(mobiclip.Mods(path.read_bytes()))
    sheet = Image.new("L", (6 * (W + 4), 4 * (H + 4)), 60)
    for n, k in enumerate(np.linspace(60, len(data) - 60, 24).round().astype(int).tolist()):
        sheet.paste(Image.fromarray(data[k][:W * H].reshape(H, W)), (n % 6 * (W + 4), n // 6 * (H + 4)))
    sheet.save(OUT / "credits_en.png")
    print(len(data), "frames ->", path.relative_to(ROOT).as_posix(), "and credits_en.png")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["strip"]:
        strip()
    elif sys.argv[1:] == ["render"]:
        render()
    else:
        print(__doc__)
