"""polish.py: work through docs/polish.md (the reviewers' Minor findings).

  python -X utf8 tools/polish.py split N        the open findings as work/polish/pNN.txt, N parts in script order: note,
                                                Japanese, present English and the suggestion, for an agent to rule on
  python -X utf8 tools/polish.py tick pNN ..    tick the findings of those parts (after their fixes are merged)
"""
import re
import sys
from pathlib import Path

import batches

ROOT = Path(__file__).resolve().parents[1]
POLISH = ROOT / "docs/polish.md"
OUT = ROOT / "work/polish"
IDENT = re.compile(r"\b[a-z]\w*_\d{3,4}(?:_\d+)?\b")


def open_findings() -> list[tuple[int, str]]:
    return [(n, line[6:]) for n, line in enumerate(POLISH.read_text(encoding="utf-8").splitlines()) if line.startswith("- [ ] ")]


def split(parts: int):
    entries = {str(e["id"]): e for e in batches.index().values()}
    order = {key: k for k, key in enumerate(entries)}
    found = {}      # id -> [(line number, note)]
    rest = []
    for n, note in open_findings():
        m = IDENT.search(note)
        if m and m[0] in entries:
            found.setdefault(m[0], []).append((n, note))
        else:
            rest.append((n, note))
    ids = sorted(found, key=order.get)
    OUT.mkdir(parents=True, exist_ok=True)
    total = sum(len(note) for v in found.values() for _, note in v)
    part, used, text, lines = 1, 0, [], []

    def save():
        (OUT / f"p{part:02}.txt").write_text("\n".join(text), encoding="utf-8", newline="\n")
        (OUT / f"p{part:02}.lines").write_text(" ".join(map(str, lines)), encoding="utf-8")
        print(f"p{part:02}: {len(lines)} findings")

    for key in ids:
        e = entries[key]
        text.append(f"## {key}\nJP: {batches.joined(e)}\nEN: {e['en']}")
        for n, note in found[key]:
            text.append(f"NOTE: {note}")
            lines.append(n)
            used += len(note)
        if used > total * part / parts and part < parts:
            save()
            part, text, lines = part + 1, [], []
    save()
    print(len(rest), "findings name no line:")
    for n, note in rest:
        print(f"  {n + 1}: {note[:200]}")


def tick(names: list[str]):
    lines = POLISH.read_text(encoding="utf-8").splitlines()
    done = 0
    for name in names:
        for n in map(int, (OUT / f"{name}.lines").read_text().split()):
            if lines[n].startswith("- [ ] "):
                lines[n] = "- [x] " + lines[n][6:]
                done += 1
    POLISH.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(done, "ticked,", sum(line.startswith("- [ ] ") for line in lines), "open")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) == 3 and sys.argv[1] == "split":
        split(int(sys.argv[2]))
    elif len(sys.argv) > 2 and sys.argv[1] == "tick":
        tick(sys.argv[2:])
    else:
        sys.exit(__doc__)
