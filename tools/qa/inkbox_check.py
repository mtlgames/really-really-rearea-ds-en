"""Verify all centred boxes on build/rearea_en.nds with the skill's inkbox.py.

Shoots the 5 centred box recipes (speaker, system, system_x6, torture12, mg_prize_confirm)
into work/qa/inkbox/ and checks each text row's left/right margins inside its frame or cursor.
Exit 0 only when every check passes.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import shots  # noqa: E402
from skill import SKILL  # noqa: E402

ROM = ROOT / "build" / "rearea_en.nds"
OUT = ROOT / "work" / "qa" / "inkbox"
INKBOX = Path(SKILL) / "scripts" / "inkbox.py"

# (recipe_name, tol, list of x,y,w,h rects inside box border / cursor brackets)
CHECKS = [
    # Name plate interior: x=23..151 (w=128)
    ("speaker", 2, ["23,210,128,14"]),
    # System dialog: window interior x=14..240 (w=226); Yes/No cursor interiors (avoiding corner dots)
    ("system", 2, ["14,264,226,13", "65,292,51,11", "132,293,51,9"]),
    # System x6 (3 rows: Saving. / Do not turn off the power. / Please wait.; note '.' has 1px right side-bearing)
    ("system_x6", 3, ["14,264,226,13", "14,278,226,13", "14,292,226,11"]),
    # Load confirm + Yes/No cursor
    ("torture12", 2, ["14,264,226,13", "65,292,51,11", "132,293,51,9"]),
    # Prize exchange confirm (2 prompt rows + Yes/No cursor interiors)
    ("mg_prize_confirm", 2, ["14,259,226,13", "14,275,226,13", "69,307,51,11", "141,307,51,11"]),
]


def main() -> int:
    recipes = shots.read_recipes()
    names = [c[0] for c in CHECKS]
    for n in names:
        rc = shots.run(ROM, OUT, n, recipes[n])
        if rc:
            print(f"FAIL {n}: emulator exit {rc}")
            return 1
    failed = 0
    for name, tol, rects in CHECKS:
        shot = OUT / name / "final.png"
        cmd = [
            sys.executable, "-X", "utf8", str(INKBOX), str(shot), *rects,
            "--ink", "255,255,255", "--diff", "40", "--tol", str(tol),
        ]
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        status = "ok" if r.returncode == 0 else "FAIL"
        print(f"== inkbox {name} (tol={tol}): {status}")
        if r.stdout.strip():
            print("  " + "\n  ".join(r.stdout.strip().splitlines()))
        if r.returncode != 0:
            failed += 1
    if failed:
        print(f"inkbox check failed ({failed} boxes)")
        return 1
    print("inkbox check ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
