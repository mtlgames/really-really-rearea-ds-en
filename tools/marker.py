"""marker.py: fill script documents (in memory) with marker text, for the marker build (tools/build.py --marker).

Every string becomes "[its id] The quick brown fox ..." in its own box, about as long as real English would be: the
Japanese character count times GROWTH, never less than one full line where the box has one. Overrides (id -> text)
replace single strings, for the measuring and torture lines in tools/qa/box_lines.tsv; the text "{box}" there means
"every row of this box, with a bar at its first and last allowed pixel".
"""
from __future__ import annotations

from pathlib import Path

import entext
import extract

FILLER = "The quick brown fox jumps over the lazy dog while five wizards mix jugs of blue ink. ".split(" ")
GROWTH = 2.3
NL = extract.JSON_NL


def box_lines(label: str, box: dict) -> str:
    """Every row of the box at its full width: |label ... |"""
    rows = []
    for i in range(1, box["rows"] + 1):
        text = "|" + (label if i == 1 else f"row {i}")
        room = (box["last"] if i == box["rows"] else box["px"]) - entext.width(text + "|", box["cell"])
        rows.append(text + entext.blank(room) + "|")
    return NL.join(rows)


def fill(prefix: str, box: dict, letters: int) -> str:
    """prefix + filler, at least `letters` long, last line as full as the box allows, inside the box's rows."""
    if box["columns"]:
        return "Yes No"
    cell, limit = box["cell"], min(box["px"], box["last"])
    space = entext.word_width(" ", cell)
    words = prefix.split(" ")
    used, rows, count = entext.width(prefix, cell), 1, len(prefix)
    i = 0
    while True:
        word = FILLER[i % (len(FILLER) - 1)]
        w = entext.word_width(word, cell)
        if used + space + w > limit:            # the next word opens a new line, so this one is full
            if rows == box["rows"] or count >= letters:
                return " ".join(words)
            rows, used = rows + 1, w
        else:
            used += space + w
        words.append(word)
        count += 1 + len(word)
        i += 1


def short_id(e: dict) -> str:
    """ids short enough for one-line fields: keywords_012 -> kw12."""
    id_ = e["id"]
    for long, short in (("keywords_", "kw"), ("system_", "sys"), ("mg_prize_desc_", "pz")):
        if id_.startswith(long):
            return short + id_[len(long):]
    return id_


def fill_docs(sc: dict[int, dict], speakers: dict, exe: dict[str, dict], boxes: dict, overrides: dict[str, str]) -> None:
    used = set()

    def pick(e: dict, text: str) -> str:
        if e["id"] in overrides:
            used.add(e["id"])
            text = overrides[e["id"]]
            return box_lines(short_id(e), boxes[e.get("box", "speaker")]) if text == "{box}" else text
        return text

    for doc in sc.values():
        for e in doc["entries"]:
            if e["kind"] == "choice":
                text = f"[{e['id']}] fox"
            else:
                text = fill(f"[{e['id']}]", boxes[e["box"]], int(len(e["jp"].replace(NL, "")) * GROWTH))
            e["en"] = pick(e, text)
    for e in speakers["entries"]:
        e["en"] = pick(e, f"[{e['id']}] Name")
    for doc in exe.values():
        for e in doc["entries"]:
            if not e["jp"].replace(NL, "").strip("\u3000 "):
                continue
            box = boxes[e["box"]]
            e["en"] = pick(e, fill(f"[{short_id(e)}]", box, int(len(e["jp"].replace(NL, "")) * GROWTH)))
    if set(overrides) - used:
        raise ValueError(f"no such string id: {sorted(set(overrides) - used)}")


def read_overrides(path: Path) -> dict[str, str]:
    """TSV of id<TAB>text, # comments."""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            id_, text, *_ = line.split("\t")
            out[id_] = text
    return out
