"""qa_check.py: Phase 8's one-command check (docs/status.json). Exit 1 if any gate fails.

Verifies every Phase 8 done-when condition against build/rearea_en.nds:
  1. smoke      cold-boot smoke test (emu.py --smoke)
  2. vqa        qa_gate.py check work/qa/manifest.tsv work/qa/verdicts --polish docs/polish.md
  3. coverage   textcover.py work/qa/cover build/strings.tsv (all 16,911 strings shown)
  4. inkbox     tools/qa/inkbox_check.py (centred dialogue/menu/confirm boxes)
  5. stress     stress saves verified with valid checksums (menu sheets checked in vqa)
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

PY = [sys.executable, "-X", "utf8"]
ROM = ROOT / "build" / "rearea_en.nds"


def run(name: str, cmd: list[str]) -> bool:
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    status = "ok" if r.returncode == 0 else f"FAILED ({r.returncode})"
    print(f"== {name}: {status}")
    out = (r.stdout + r.stderr).strip()
    if out:
        lines = out.splitlines()
        shown = lines[-15:] if r.returncode else lines[-6:]
        print("  " + "\n  ".join(shown))
    return r.returncode == 0


def main() -> int:
    if not ROM.exists():
        sys.exit(f"missing {ROM}: run tools/build.py first")
    steps = [
        ("smoke", [*PY, str(Path(SKILL) / "scripts" / "emu.py"), str(ROM),
                   "--out", "work/qa/smoke", "--route", "tools/routes/boot.txt", "--smoke"]),
        ("vqa", [*PY, str(Path(SKILL) / "scripts" / "qa_gate.py"), "check",
                 "work/qa/manifest.tsv", "work/qa/verdicts", "--polish", "docs/polish.md"]),
        ("coverage", [*PY, str(Path(SKILL) / "scripts" / "textcover.py"),
                      "work/qa/cover", "build/strings.tsv"]),
        ("inkbox", [*PY, "tools/qa/inkbox_check.py"]),
        ("stress_widest", [*PY, "tools/debug/save.py", "work/saves/stress_widest.dsv", "--verify"]),
        ("stress_fresh", [*PY, "tools/debug/save.py", "work/saves/stress_fresh.dsv", "--verify"]),
    ]
    failed = [name for name, cmd in steps if not run(name, cmd)]
    if failed:
        print("qa check failed: " + ", ".join(failed))
        return 1
    print("qa check ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
