"""check.py: the repo's one-command check (the pre-commit hook runs it). Exit 1 if any step fails.

Steps run at the same time."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS = {
    # one process per test file: the same tests in a third less time
    **{f.stem: [sys.executable, "-X", "utf8", "-m", "pytest", "-q", f"tests/{f.name}"]
       for f in sorted((ROOT / "tests").glob("test_*.py"))},
    "text": [sys.executable, "-X", "utf8", "tools/batches.py", "lint"],
}


def main():
    runs = {name: subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, encoding="utf-8", errors="replace")
            for name, cmd in STEPS.items()}
    failed = []
    for name, run in runs.items():
        out, _ = run.communicate()
        print(f"== {name}: {'ok' if run.returncode == 0 else f'FAILED ({run.returncode})'}\n{out.rstrip()}")
        if run.returncode:
            failed.append(name)
    if failed:
        sys.exit("check failed: " + ", ".join(failed))
    print("check ok")


if __name__ == "__main__":
    main()
