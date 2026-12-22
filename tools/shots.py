"""shots.py: run several emulator recipes at once and collect their screenshots (marker build measuring, QA).

  python -X utf8 tools/shots.py ROM OUTDIR [NAME...]        recipes from tools/qa/recipes.tsv (all, or the named ones)
  python -X utf8 tools/shots.py ROM OUTDIR --recipes FILE.tsv [NAME...]
  python -X utf8 tools/shots.py ROM OUTDIR --scenes [NAME...]   the debug-warp scenes, final frame each

recipes.tsv: name<TAB>script (a+b for two)<TAB>vars (;-separated NAME=LUA; SAV=path boots with that save)<TAB>frames<TAB>shots (comma list or -)<TAB>route or -
Each run lands in OUTDIR/<name>/; OUTDIR/sheet.png shows every shot. Exit 1 if any run fails.
"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw

from skill import SKILL

ROOT = Path(__file__).resolve().parents[1]
RECIPES = ROOT / "tools" / "qa" / "recipes.tsv"
WORKERS = 6


def read_recipes(path=RECIPES):
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            cols = line.split("\t")
            if len(cols) != 6:
                sys.exit(f"{path}: {len(cols)} columns instead of 6: {line[:80]!r}")
            name, script, vars_, frames, shots, route = cols
            rows[name] = (script, [v for v in vars_.split(";") if v and v != "-"], int(frames), shots, route)
    return rows


def scene_recipes():
    out = {}
    for line in (ROOT / "tools" / "debug" / "scenes.tsv").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            name, _, frames = line.split("\t")
            out[name] = ("tools/debug/warp.lua", [f"SCENE='{name}'"], int(frames), "-", "-")
    return out


def run(rom, out, name, recipe):
    script, vars_, frames, shots, route = recipe
    d = out / name
    d.mkdir(parents=True, exist_ok=True)
    for old in d.glob("*.png"):
        old.unlink()
    cmd = [sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts" / "emu.py"), str(rom), "--out", str(d),
           "--frames", str(frames), "--timeout", "100"]
    for s in script.split("+"):
        cmd += ["--script", s]
    for v in vars_:
        cmd += ["--sav", v[4:]] if v.startswith("SAV=") else ["--var", v]
    if shots != "-":
        cmd += ["--shots", shots]
    if route != "-":
        cmd += ["--route-str", route]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    (d / "emu.txt").write_text(r.stdout + r.stderr, encoding="utf-8")
    return r.returncode


def sheet(out, names, cols=6):
    shots = []
    for n in names:
        files = sorted((out / n).glob("f[0-9]*.png")) + [out / n / "final.png"]
        shots += [(n + ("" if f.stem == "final" else " " + f.stem.lstrip("f0")), f) for f in files if f.exists()]
    if not shots:
        return None
    rows = -(-len(shots) // cols)
    img = Image.new("RGB", (cols * 260, rows * 400), (40, 40, 40))
    draw = ImageDraw.Draw(img)
    for i, (label, f) in enumerate(shots):
        x, y = i % cols * 260, i // cols * 400
        img.paste(Image.open(f).convert("RGB"), (x + 2, y + 14))
        draw.text((x + 4, y + 1), label, fill=(255, 255, 0))
    img.save(out / "sheet.png")
    return out / "sheet.png"


def main():
    rom, out, *rest = sys.argv[1:]
    out = Path(out).resolve()
    source = RECIPES
    if "--recipes" in rest:
        i = rest.index("--recipes")
        source = Path(rest[i + 1])
        del rest[i:i + 2]
    recipes = scene_recipes() if "--scenes" in rest else read_recipes(source)
    names = [n for n in rest if n != "--scenes"] or list(recipes)
    with ThreadPoolExecutor(WORKERS) as ex:
        codes = list(ex.map(lambda n: run(Path(rom).resolve(), out, n, recipes[n]), names))
    print(sheet(out, names))
    bad = [f"{n} (exit {c})" for n, c in zip(names, codes) if c]
    if bad:
        sys.exit("failed: " + ", ".join(bad))
    print(f"{len(names)} runs ok")


if __name__ == "__main__":
    main()
