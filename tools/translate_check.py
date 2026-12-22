"""translate_check.py: phase 6's done-when, one command. Exit 1 if any part fails.

1. text      batches.py lint: every line has English and breaks no rule.
2. story     qa_gate.py check: every chapter, as the script stands now, has an ok/fixed story-pass verdict.
             The chapters are written afresh into work/ and compared with docs/story/verdicts.tsv, so a script edit after
             the review shows up, also in a fresh clone. No line of docs/polish.md is left unticked.
3. graphics  every row of docs/re/graphics.tsv is redrawn by its gfx/<group>.tsv or marked `keep: reason`, and every group
             renders without an error.

  python -X utf8 tools/translate_check.py
  python -X utf8 tools/translate_check.py record     after the story pass: work/qa/story/verdicts -> docs/story/verdicts.tsv
"""
import hashlib
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import credits
import gfx
from skill import SKILL

ROOT = Path(__file__).resolve().parents[1]
SURVEY = ROOT / "docs/re/graphics.tsv"
VERDICTS = ROOT / "docs/story/verdicts.tsv"
POLISH = ROOT / "docs/polish.md"
PY = [sys.executable, "-X", "utf8"]


def run(*cmd) -> tuple[int, str]:
    done = subprocess.run([*PY, *cmd], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return done.returncode, (done.stdout + done.stderr).strip()


def text() -> list[str]:
    code, out = run("tools/batches.py", "lint")
    return out.splitlines()[-20:] if code else []


def chapters() -> dict[str, str]:
    """chapter -> sha1 of its text, from the script as it is now."""
    with tempfile.TemporaryDirectory() as tmp:
        code, out = run("tools/batches.py", "chapters", "--synopsis", "docs/synopsis.md", "--out", tmp)
        if code:
            raise ValueError(out[-600:])
        return {p.stem: hashlib.sha1(p.read_bytes()).hexdigest() for p in sorted(Path(tmp).glob("*.txt"))}


def story() -> list[str]:
    try:
        now = chapters()
    except ValueError as err:
        return [f"chapters: {err}"]
    if not VERDICTS.exists():
        return ["docs/story/verdicts.tsv is missing (translate_check.py record)"]
    rows = [line.split("\t") for line in VERDICTS.read_text(encoding="utf-8").splitlines() if line and line[0] != "#"]
    have = {r[0]: r for r in rows}
    bad = [f"story: {name} has no verdict" for name in now if name not in have]
    bad += [f"story: {name} changed since its verdict" for name in now if name in have and have[name][2] != now[name]]
    bad += [f"story: {name} is no chapter any more" for name in have if name not in now]
    open_ = [line for line in POLISH.read_text(encoding="utf-8").splitlines() if line.lstrip().startswith("- [ ]")]
    bad += [f"story: docs/polish.md: not ticked: {line[:90]}" for line in open_]
    return bad + [f"story: {r[0]} is {r[1]}" for r in rows if r[1] not in ("ok", "fixed")]


def survey() -> list[tuple[str, str]]:
    rows = [line.split("\t") for line in SURVEY.read_text(encoding="utf-8").splitlines() if line and line[0] != "#"]
    bad = [r for r in rows if len(r) != 3]
    if bad:
        raise ValueError(f"graphics.tsv: not 3 columns: {bad[:3]}")
    return [(r[0], r[2]) for r in rows]


def spans(target: str) -> list[tuple[int, list[int]]]:
    """`235.3,5,26` or `149-151` or `bk436` -> [(entry, cells)]"""
    m = re.fullmatch(r"(bk)?(\d+)(?:-(\d+))?(?:\.([\d,-]+))?", target)
    if not m:
        raise ValueError(f"graphics.tsv: target {target!r}")
    cells = []
    for part in (m[4] or "").split(","):
        if part:
            a, _, b = part.partition("-")
            cells += range(int(a), int(b or a) + 1)
    return [(e + gfx.BK * bool(m[1]), cells) for e in range(int(m[2]), int(m[3] or m[2]) + 1)]


def graphics() -> list[str]:
    todo = [(t, g) for t, g in survey() if not g.startswith("keep: ")]
    groups = sorted({g for _, g in todo})
    bad = [f"graphics: gfx/{g}.tsv is missing" for g in groups if not (ROOT / f"gfx/{g}.tsv").exists()]
    if bad:
        return bad
    for target, group in todo:
        if group == "credits":
            continue
        rows = gfx.all_rows([group])
        for entry, cells in spans(target):
            mine = [r for r in rows if r.entry == entry]
            if not mine:
                bad.append(f"graphics: {target}: no row for {gfx.name_of(entry)} in gfx/{group}.tsv")
            drawn = {c for r in mine for c in r.cells + r.twins}
            left = [c for c in cells if c not in drawn]
            if mine and left and drawn:
                bad.append(f"graphics: {target}: cells {left[:12]} of {entry} have no row in gfx/{group}.tsv")

    def render(group):
        if group == "credits":
            return [] if credits.english(credits.LAST + 400).any() else ["graphics: credits.tsv draws nothing"]
        code, out = run("tools/gfx.py", "render", group)
        return [f"graphics: {group}: {line}" for line in out.splitlines()[-6:]] if code else []

    with ThreadPoolExecutor(4) as pool:
        for lines in pool.map(render, groups):
            bad += lines
    return bad


def record():
    """Keep the verdicts with the hash of the chapter text they judge. Refuses when a chapter was edited after its verdict:
    the gate knows (file times), the fresh hash written here would hide it."""
    now = chapters()
    work = ROOT / "work/qa/story"
    old = [n for n in now if not (p := work / f"chapters/{n}.txt").exists()
           or hashlib.sha1(p.read_bytes()).hexdigest() != now[n]]
    if old:
        sys.exit(f"work/qa/story/chapters is behind the script (batches.py chapters, qa_gate.py init): {old}")
    code, out = run(f"{SKILL}/scripts/qa_gate.py", "check", str(work / "manifest.tsv"), str(work / "verdicts"))
    if code:
        sys.exit(f"qa_gate.py check fails, nothing recorded:\n{out[-2000:]}")
    seen = {}
    for path in sorted((ROOT / "work/qa/story/verdicts").glob("*.tsv"), key=lambda p: p.stat().st_mtime):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                name, verdict, *note = line.split("\t")
                seen[name] = (verdict, note[0] if note else "")
    gone = [n for n in now if n not in seen]
    if gone:
        sys.exit(f"no verdict for {gone}")
    lines = ["# Story pass (docs/story-reviewer-brief.md): chapter, verdict, sha1 of the chapter text it judged, note"]
    lines += [f"{n}\t{seen[n][0]}\t{now[n]}\t{seen[n][1]}" for n in now]
    VERDICTS.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(len(now), "verdicts ->", VERDICTS.relative_to(ROOT).as_posix())


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["record"]:
        return record()
    parts = {"text": text, "story": story, "graphics": graphics}
    with ThreadPoolExecutor(3) as pool:
        found = {name: pool.submit(fn) for name, fn in parts.items()}
        found = {name: job.result() for name, job in found.items()}
    for name, bad in found.items():
        print(f"== {name}: {'ok' if not bad else f'{len(bad)} problems'}", *bad, sep="\n  ")
    sys.exit(any(found.values()))


if __name__ == "__main__":
    main()
