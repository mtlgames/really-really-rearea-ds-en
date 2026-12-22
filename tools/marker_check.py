"""marker_check.py: the engine and every text box, checked on fresh builds (phase 5; rerun after engine, font or box edits).

  python -X utf8 tools/marker_check.py             check
  python -X utf8 tools/marker_check.py --update    rewrite docs/boxes/*.png after looking at the new shots

1. Width gate: every text group has a row in docs/boxes.tsv with a shot (the skill's boxes.py on work/text.tsv).
2. Marker ROM: every string replaced by "[id] ..." builds, and the debug-warp scenes boot on it (no blank text screen).
3. Box ROM (tools/qa/box_lines.tsv: bars at each box's limits, torture lines): one cold-boot shot per recipe of
   tools/qa/recipes.tsv must match its reference in docs/boxes/.
Exit 1 if anything fails.
"""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

import shots
from skill import SKILL

ROOT = Path(__file__).resolve().parents[1]
REFS = ROOT / "docs" / "boxes"
TEXT = ROOT / "work" / "text.tsv"
OUT = ROOT / "work" / "qa" / "marker_check"
MAX_DIFF = 30           # pixels; the runs are deterministic, and one letter is about 15
# scenes whose last frame is a picture or a black screen by design
NO_TEXT = {"title", "options", "omake", "minigame", "credits", "save_menu", "load_menu", "sc_205_end", "pause_menu"}


def entries():
    for path in sorted((ROOT / "script").rglob("*.json")):
        for e in json.loads(path.read_text(encoding="utf-8"))["entries"]:
            yield e


def export_text():
    """id, group, jp, en: what boxes.py reads."""
    rows = [(e["id"], e.get("box", "speaker"), e["jp"], e["en"]) for e in entries()]
    TEXT.parent.mkdir(exist_ok=True)
    TEXT.write_text("".join("\t".join(r) + "\n" for r in rows), encoding="utf-8", newline="\n")
    return len(rows)


def run(*args):
    r = subprocess.run([sys.executable, "-X", "utf8", *map(str, args)], cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    return r.returncode, (r.stdout + r.stderr).strip()


def need_save():
    """The slot-title recipes load a save in block 10; rebuild it from the game-written base save when it's missing."""
    saves = ROOT / "work" / "saves"
    if (saves / "test_block10.dsv").exists():
        return
    if not (saves / "base.dsv").exists():
        sys.exit("work/saves/base.dsv is missing: save once in the game, see tools/debug/save_layout.md")
    code, text = run("tools/debug/save.py", saves / "base.dsv", "--out", saves / "test_block10.dsv",
                     "--slot", 0, "--block", 10, "--line", 0, "--minutes", 123)
    if code:
        sys.exit(f"save.py failed:\n{text}")


def shoot(rom, out, recipes):
    with ThreadPoolExecutor(shots.WORKERS) as ex:
        codes = list(ex.map(lambda n: shots.run(rom, out, n, recipes[n]), recipes))
    return [f"{n}: emulator exit {c} ({out / n / 'emu.txt'})" for n, c in zip(recipes, codes) if c]


def bright(path):
    """Near-white pixels: the letters."""
    return int((np.asarray(Image.open(path).convert("RGB")).min(axis=2) > 230).sum())


def check_scenes(rom):
    out = OUT / "scenes"
    recipes = shots.scene_recipes()
    bad = shoot(rom, out, recipes)
    for name in recipes:
        final = out / name / "final.png"
        if name not in NO_TEXT and final.exists() and bright(final) < 200:
            bad.append(f"{name}: no text on {final}")
    return bad


def check_boxes(rom, update):
    out = OUT / "boxes"
    recipes = shots.read_recipes()
    bad = shoot(rom, out, recipes)
    REFS.mkdir(exist_ok=True)
    for name in recipes:
        final, ref = out / name / "final.png", REFS / f"{name}.png"
        if not final.exists():
            continue
        new = Image.open(final).convert("RGB")
        if update:
            new.save(ref, optimize=True)
        elif not ref.exists():
            bad.append(f"{name}: no reference {ref} (--update)")
        else:
            count = int((np.asarray(Image.open(ref).convert("RGB")) != np.asarray(new)).any(axis=2).sum())
            if count > MAX_DIFF:
                bad.append(f"{name}: {count} pixels differ from {ref.name}: look at {final}")
    shots.sheet(out, list(recipes))
    return bad


def main():
    update = "--update" in sys.argv
    bad = []
    need_save()
    n = export_text()
    marker, boxes = ROOT / "build" / "rearea_marker.nds", ROOT / "build" / "rearea_boxes.nds"
    for args in (["--marker", "--out", marker], ["--marker", "--lines", "tools/qa/box_lines.tsv", "--out", boxes]):
        code, text = run("tools/build.py", *args)
        if code:
            sys.exit(f"build {' '.join(map(str, args))} failed:\n{text[-1500:]}")
    print(f"{n} strings; marker ROM and box ROM built")
    # Never put both emulator batches side by side: emu.py caps the emulators, this keeps the machine usable.
    bad += check_scenes(marker)
    bad += check_boxes(boxes, update)
    code, text = run(Path(SKILL) / "scripts" / "boxes.py", TEXT, ROOT / "docs" / "boxes.tsv", "--root", ROOT)
    print(text[-1500:])
    if code:
        bad.append(f"width gate: boxes.py exit {code}")
    if bad:
        sys.exit("marker check failed:\n  " + "\n  ".join(bad))
    print("marker check ok")


if __name__ == "__main__":
    main()
