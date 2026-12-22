"""Run the Phase 2 debug-tool check: regenerate all scene savestates and verify edited save loading.

Uses work/saves/test_unlocked.dsv if present (rebuilding it from work/saves/base.dsv if missing),
then runs scene_states.py regen against the original ROM.
"""
import subprocess
import sys
from pathlib import Path

from skill import SKILL

ROOT = Path(__file__).resolve().parents[1]
ROM = ROOT / "rom" / "Really Really! - ReaRea DS (Japan).nds"
SCENES = ROOT / "tools" / "debug" / "scenes.tsv"
WARP = ROOT / "tools" / "debug" / "warp.lua"
OUT = ROOT / "work" / "states"
SAV = ROOT / "work" / "saves" / "test_unlocked.dsv"
BASE_SAV = ROOT / "work" / "saves" / "base.dsv"
SAV_ROUTE = (
    "1200 -;10 start;90 -;10 start;90 -;10 start;90 -;10 a;150 -;"
    "10 start;90 -;10 down;30 -;10 a;150 -;10 t128,24;90 -;10 left;30 -;10 a;420 -"
)


def main() -> int:
    cmd = [
        sys.executable,
        "-X",
        "utf8",
        str(Path(SKILL) / "scripts" / "scene_states.py"),
        "regen",
        str(SCENES),
        "--rom",
        str(ROM),
        "--warp",
        str(WARP),
        "--out",
        str(OUT),
        "--jobs",
        "4",
    ]
    if not SAV.exists() and BASE_SAV.exists():
        r = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                str(ROOT / "tools" / "debug" / "save.py"),
                str(BASE_SAV),
                "--out",
                str(SAV),
                "--minutes",
                "123",
                "--unlock-all",
                "--clear",
            ],
            cwd=ROOT,
        )
        if r.returncode != 0:
            return r.returncode
    if SAV.exists():
        cmd += ["--sav-cases", str(SAV), "--sav-route", SAV_ROUTE, "--sav-flag", "0x0206556e=0x02"]
    return subprocess.run(cmd, cwd=ROOT).returncode


if __name__ == "__main__":
    raise SystemExit(main())
