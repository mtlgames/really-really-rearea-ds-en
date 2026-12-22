"""verdicts.py: rule on the story reports and write the verdict files the gate reads.

  python -X utf8 tools/verdicts.py RULINGS.tsv     work/review/story_NN.md -> work/qa/story/verdicts/<chapter>.tsv,
                                                   and the reports' Minors, ticked with their ruling, into docs/polish.md
  python -X utf8 tools/verdicts.py minors          print the Minors that docs/polish.md doesn't have yet

RULINGS.tsv: id<TAB>reason, one row for each finding that stays as it is; the id `minor` gives the reason for every Minor
without a row of its own (read them first: `minors` lists them). A chapter is `ok` when its report has no Critical or
Important finding, `fixed` when every one it has is ruled on (the note names them). It refuses (exit 1):
- a chapter edited since its report was written: `review.py story stale` first;
- a Critical or Important finding without a ruling: fix the line, which makes the chapter stale again, or give a reason.
Only chapters whose verdict is missing or older than their report are written.
"""
import hashlib
import re
import sys
from pathlib import Path

import review

ROOT = Path(__file__).resolve().parents[1]
CHAPTERS = ROOT / "work/qa/story/chapters"
VERDICTS = ROOT / "work/qa/story/verdicts"
POLISH = ROOT / "docs/polish.md"
ID = re.compile(r"\w+_\d{3,4}(?:_\d+)?")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    if sys.argv[1] == "minors":
        polish = POLISH.read_text(encoding="utf-8")
        for path in sorted(CHAPTERS.glob("*.txt")):
            report = (ROOT / f"work/review/story_{path.name[:2]}.md").read_text(encoding="utf-8")
            print(*(f"{path.name[:2]}  {m}" for m in review.minors(report) if m not in polish), sep="\n", end="\n")
        return
    rows =[line.split("\t") for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines() if line.strip()]
    kept = {r[0]: r[1] for r in rows}
    if old := review.stale():
        sys.exit(f"chapters edited since their review: {old}")
    polish = POLISH.read_text(encoding="utf-8")
    todo, open_ = [], []
    for path in sorted(CHAPTERS.glob("*.txt")):
        report = ROOT / f"work/review/story_{path.name[:2]}.md"
        out = VERDICTS / f"{path.stem}.tsv"
        if out.exists() and out.stat().st_mtime >= max(report.stat().st_mtime, path.stat().st_mtime):
            continue
        text = report.read_text(encoding="utf-8")
        found = [ID.search(line)[0] for line in review.issues(text)]
        said = re.search(r"### Assessment\s*\W*(ok|issue)", text, re.I)
        if not said or (said[1].lower() == "issue" and not found):
            open_.append(f"{path.stem}: read the report by hand, its assessment and its findings don't match")
        open_ += [f"{path.stem}: {i} has no ruling" for i in found if i not in kept]
        note = "; ".join(f"{i} kept: {kept.get(i)}" for i in dict.fromkeys(found)) or "no Critical or Important finding"
        # the gate dates a verdict by its content: without the report's hash the same result again counts as the old one
        note += f" (report {hashlib.sha1(report.read_bytes()).hexdigest()[:8]})"
        todo.append((out, f"{path.stem}\t{'fixed' if found else 'ok'}\t{note}\n",
                     review.minors(text)))
    if open_:
        sys.exit("\n".join(open_))
    VERDICTS.mkdir(parents=True, exist_ok=True)
    for out, line, minors in todo:
        out.write_text(line, encoding="utf-8", newline="\n")
        fresh = [m for m in minors if m not in polish]
        if fresh:
            polish += f"\n## {out.stem}, last review\n"
            for m in fresh:
                why = kept.get(ID.search(m)[0], kept.get("minor"))
                polish += f"- [x] {m} - kept: {why}\n" if why else f"- [ ] {m}\n"
    POLISH.write_text(polish, encoding="utf-8", newline="\n")
    print(len(todo), "verdicts ->", VERDICTS.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
