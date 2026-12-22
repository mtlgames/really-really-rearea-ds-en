"""setup_check.py: phase 0's check. Build, then the skill's doctor.py with the guard canary and a headless smoke boot.

One command for any shell: doctor runs --smoke through cmd.exe on Windows, where $(python tools/skill.py) fails."""
import subprocess
import sys
from pathlib import Path

from skill import SCRIPTS

ROOT = Path(__file__).resolve().parents[1]
PY = [sys.executable, "-X", "utf8"]


def main():
    subprocess.run([*PY, "tools/build.py"], cwd=ROOT, check=True)
    smoke = (f'"{sys.executable}" -X utf8 "{SCRIPTS}/emu.py" build/rearea_en.nds --out work/qa/smoke '
             "--route tools/routes/boot.txt --smoke")
    sys.exit(subprocess.run([*PY, f"{SCRIPTS}/doctor.py", ".", "--guard", "--smoke", smoke], cwd=ROOT).returncode)


if __name__ == "__main__":
    main()
