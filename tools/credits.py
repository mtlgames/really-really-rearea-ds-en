"""credits.py: the ending credits (data/ed_0.mods): what the original shows, and the same frames with English text.

  python -X utf8 tools/credits.py strip      work/movies/credits_N.png: the scrolling text of the original as one long strip,
                                             with its y in the strip (offsets per frame go to work/movies/scroll.json)
  python -X utf8 tools/credits.py render     frames with the text of gfx/credits.tsv: work/movies/ed_0_en.mkv (lossless) and
                                             the sheet credits_en.png. Run strip first. Encoding it back is the build's job.

gfx/credits.tsv: y<TAB>x (or `centre`)<TAB>English. y and x: where the original line starts on the strip.
The text part of a frame is black behind the letters, so a frame = original with x >= TEXT_X blanked + the strip at its offset.
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import gfx
import gfx_survey

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "work/movies"
W, H = 256, 192
TEXT_X = 84     # the pictures on the left are 84 px wide
GAP = 24        # frames between two measurements of the scroll
TSV = ROOT / "gfx/credits.tsv"
STYLE = gfx.DEFAULTS | {"size": 11, "minx": 0.8}
RIGHT = 5       # margin at the right edge
TITLE_GONE = 280    # the first line stands alone, screen wide; the pictures come after it has left
LAST = 3600     # strip y after the last line


def frames(whole=False) -> np.ndarray:
    """Luma of every frame, decoded with ffmpeg; whole: each frame's yuv420p bytes."""
    src = OUT / "ed_0.mods"
    if not src.exists():
        OUT.mkdir(parents=True, exist_ok=True)
        src.write_bytes(bytes(gfx_survey.rom()[0].getFileByName("data/ed_0.mods")))
    raw = subprocess.run(["ffmpeg", "-v", "quiet", "-i", str(src), "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"],
                         capture_output=True).stdout
    size = W * H * 3 // 2
    n = len(raw) // size
    data = np.frombuffer(raw, np.uint8, n * size).reshape(n, size)
    return data if whole else data[:, :W * H].reshape(n, H, W)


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
    (OUT / "scroll.json").write_text(json.dumps(off))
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


def render():
    data = frames(whole=True)
    off = json.loads((OUT / "scroll.json").read_text())
    text = english(off[-1] + H)
    sheet = Image.new("L", (6 * (W + 4), 4 * (H + 4)), 60)
    shown = np.linspace(60, len(data) - 60, 24).round().astype(int).tolist()
    path = OUT / "ed_0_en.mkv"
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{W}x{H}", "-r", "15",
                           "-i", "-", "-c:v", "ffv1", str(path)], stdin=subprocess.PIPE)
    for k, o in enumerate(off):
        frame = data[k].copy()
        luma = frame[:W * H].reshape(H, W)
        end = min(H, max(0, LAST - o))      # `fin` below the last line stays
        left = 0 if o < TITLE_GONE else TEXT_X
        luma[:end, left:] = text[o:o + end, left:]
        for plane in frame[W * H:].reshape(2, H // 2, W // 2):
            plane[:end // 2, left // 2:] = 128
        ff.stdin.write(frame.tobytes())
        if k in shown:
            n = shown.index(k)
            sheet.paste(Image.fromarray(luma), (n % 6 * (W + 4), n // 6 * (H + 4)))
    ff.stdin.close()
    if ff.wait():
        sys.exit("ffmpeg failed")
    sheet.save(OUT / "credits_en.png")
    print(len(off), "frames ->", path.relative_to(ROOT).as_posix(), "and credits_en.png")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["strip"]:
        strip()
    elif sys.argv[1:] == ["render"]:
        render()
    else:
        print(__doc__)
