"""review.py: run the review agent (docs/decisions.md) over translation batches or story chapters, several at a time.

  python -X utf8 tools/review.py batch b010 b011 ...   work/review/bNNN.txt (pairs) -> work/review/bNNN.md
  python -X utf8 tools/review.py story c01 c02 ...     work/qa/story/chapters/cNN*.txt -> work/review/story_cNN.md
  python -X utf8 tools/review.py story stale           every chapter whose text changed since its last report
  python -X utf8 tools/review.py issues b010 ...     print the Critical and Important lines of finished reports
  python -X utf8 tools/review.py fixes b010 ...        their suggested lines as work/review/fix_bNNN.tsv (read them, edit,
                                                       then `batches.py fix`), and the Minors into docs/polish.md

The prompt holds the brief, glossary, style reference, synopsis and the text: the reviewer can't open files.
A finished report is skipped unless its input changed; exit 1 if a review fails.
"""
import hashlib
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import batches
from skill import SKILL

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "work/review"
AGENT = "antigravity:gemini-4-neon-high"
WORKERS = 8


def text(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def prompt(kind: str, body: str) -> str:
    brief = "docs/reviewer-brief.md" if kind == "batch" else "docs/story-reviewer-brief.md"
    parts = [text(brief)]
    for title, rel in (("GLOSSARY", "glossary.md"), ("STYLE REFERENCE", "docs/style-reference.md"),
                       ("SYNOPSIS", "docs/synopsis.md")):
        parts.append(f"\n===== {title} =====\n{text(rel)}")
    parts.append(f"\n===== TEXT TO REVIEW =====\n{body}")
    return "\n".join(parts)


def run(kind: str, name: str) -> tuple[str, bool]:
    if kind == "batch":
        src = OUT / f"{name}.txt"
        done = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "tools/batches.py"), "pairs", name, "--out", str(src)],
                              capture_output=True, text=True, encoding="utf-8")
        if done.returncode:
            return f"{name}: {done.stderr or done.stdout}", False
        out = OUT / f"{name}.md"
    else:
        hits = sorted((ROOT / "work/qa/story/chapters").glob(f"{name}*.txt"))
        if len(hits) != 1:
            return f"{name}: {len(hits)} chapter files match", False
        src, out = hits[0], OUT / f"story_{name}.md"
    body = src.read_text(encoding="utf-8")
    stamp, key = out.with_suffix(".sha"), hashlib.sha1(body.encode()).hexdigest()
    if out.exists() and stamp.exists() and stamp.read_text() == key:
        return f"{name}: already reviewed", True
    done = subprocess.run([sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts/review_agent.py"), AGENT, "--out", str(out)],
                          input=prompt(kind, body), capture_output=True, text=True, encoding="utf-8")
    if done.returncode or not out.exists():
        return f"{name}: FAILED {(done.stderr or done.stdout)[-400:]}", False
    stamp.write_text(key)
    report = out.read_text(encoding="utf-8")
    return f"{name}: {len(report)} chars, {len(issues(report))} critical/important", True


def stale() -> list[str]:
    """Numbers of the chapter files (batches.py chapters) that no finished report has read as they are now."""
    out = []
    for path in sorted((ROOT / "work/qa/story/chapters").glob("*.txt")):
        n = path.name[:2]
        stamp = OUT / f"story_{n}.sha"
        key = hashlib.sha1(path.read_text(encoding="utf-8").encode()).hexdigest()
        if not (OUT / f"story_{n}.md").exists() or not stamp.exists() or stamp.read_text() != key:
            out.append(n)
    return out


def issues(report: str) -> list[str]:
    """Lines under the Critical and Important headings."""
    out, on = [], False
    for line in report.splitlines():
        if re.match(r"#+\s", line):
            on = bool(re.search(r"critical|important", line, re.I))
        elif on and re.search(r"\w+_\d{3}", line):
            out.append(line.strip())
    return out


def suggestions(lines: list[str]) -> list[tuple[str, str]]:
    """(id, suggested English) of report lines; speech gets back the quotation marks its present English has."""
    now = {e["id"]: e["en"] for e in batches.index().values()}
    out = []
    for line in lines:
        m = re.search(r"suggested EN:\W{0,3}?\s*(.+)$", line)
        ident = re.search(r"\w+_\d{3,4}(?:_\d+)?", line)
        if not m or not ident or ident[0] not in now:
            continue
        en = m[1].strip().strip("`").strip()
        old = now[ident[0]]
        if old.startswith('"') and not en.startswith('"'):
            en = f'"{en}"'
        elif not old.startswith('"') and en.startswith('"') and en.endswith('"') and en.count('"') == 2:
            en = en[1:-1]
        if en != old:
            out.append((ident[0], en))
    return out


def minors(report: str) -> list[str]:
    out, on = [], False
    for line in report.splitlines():
        if re.match(r"#+\s", line):
            on = bool(re.search(r"minor", line, re.I))
        elif on and re.search(r"\w+_\d{3}", line):
            out.append(line.strip().lstrip("-* "))
    return out


def write_fixes(names: list[str]):
    """work/review/fix_NAME.tsv from the Critical and Important suggestions, and the Minors into docs/polish.md."""
    polish = ROOT / "docs/polish.md"
    text_now = polish.read_text(encoding="utf-8") if polish.exists() else (
        "# Polish pass\n\nMinor points from the reviews. Tick each one when it is fixed or judged fine as it is.\n")
    for n in names:
        report = (OUT / f"{n}.md").read_text(encoding="utf-8")
        found = suggestions(issues(report))
        (OUT / f"fix_{n}.tsv").write_text("".join(f"{i}\t{en}\n" for i, en in found), encoding="utf-8", newline="\n")
        print(f"{n}: {len(found)} of {len(issues(report))} suggestions -> work/review/fix_{n}.tsv")
        if f"\n## {n}\n" not in text_now and minors(report):
            text_now += f"\n## {n}\n" + "".join(f"- [ ] {m}\n" for m in minors(report))
    polish.write_text(text_now, encoding="utf-8", newline="\n")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    kind, *names = sys.argv[1:]
    OUT.mkdir(parents=True, exist_ok=True)
    if kind == "fixes":
        return write_fixes(names)
    if kind == "issues":
        for n in names:
            print(f"== {n}", *issues((OUT / f"{n}.md").read_text(encoding="utf-8")), sep="\n")
        return
    if kind == "story" and names == ["stale"]:
        names = stale()
        print(len(names), "chapters changed since their last review:", *names, flush=True)
    bad = 0
    with ThreadPoolExecutor(WORKERS) as pool:
        for msg, ok in pool.map(lambda n: run(kind, n), names):
            print(msg, flush=True)
            bad += not ok
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
