"""half_sheet.py: one screen of every shot of a tools/shots.py run, on sheets small enough to read.

  python -X utf8 tools/half_sheet.py work/qa/RUN [--top] [--all] [--same] [NAME...]

Writes RUN/low_N.png (RUN/top_N.png with --top): 6 x 6 screens, only each run's final shot unless --all. A shot equal to the
one before it is left out unless --same.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

COLS, ROWS, W, H = 6, 6, 256, 192


def main():
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    run, *names = [a for a in sys.argv[1:] if not a.startswith("--")]
    run, top = Path(run), "--top" in flags
    dirs = [run / n for n in names] or sorted(p for p in run.iterdir() if p.is_dir())
    shots, last = [], None
    for d in dirs:
        files = [f for f in [*sorted(d.glob("f[0-9]*.png")), d / "final.png"] if f.exists()]
        for f in files if "--all" in flags else files[-1:]:
            im = Image.open(f).convert("RGB").crop((0, 0, W, H) if top else (0, H, W, 2 * H))
            if im.tobytes() != last or "--same" in flags:
                shots.append((d.name + ("" if f.stem == "final" else " " + f.stem.lstrip("f0")), im))
            last = im.tobytes()
    for old in run.glob(("top" if top else "low") + "_*.png"):
        old.unlink()
    for n in range(0, len(shots), COLS * ROWS):
        part = shots[n:n + COLS * ROWS]
        sheet = Image.new("RGB", (COLS * (W + 4), -(-len(part) // COLS) * (H + 14)), (40, 40, 40))
        draw = ImageDraw.Draw(sheet)
        for i, (label, im) in enumerate(part):
            x, y = i % COLS * (W + 4), i // COLS * (H + 14)
            sheet.paste(im, (x, y + 12))
            draw.text((x + 2, y), label, fill=(255, 255, 0))
        path = run / f"{'top' if top else 'low'}_{n // (COLS * ROWS)}.png"
        sheet.save(path)
        print(path.as_posix(), len(part), "shots")


if __name__ == "__main__":
    main()
