"""insert.py: put script/*.json text back into the game (called by tools/build.py).

- data/sc.bin: every block is rebuilt from its segments; line, choice and label offsets follow. The offsets are relative
  to 0x880, which stays fixed (the game computes it, docs/re/text-and-encoding.md).
- ARM9 and overlay strings: English goes into the space of the Japanese strings of the same binary; what doesn't fit
  goes into a resident block at the start of the main arena, added to ARM9 as an autoload section.
- Strings without English stay Japanese, so a half-translated build works.
"""
from __future__ import annotations

import hashlib
import json
import struct
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import archive
import engine
import entext
import extract

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "build" / "cache"
BOXES = ROOT / "docs" / "boxes.tsv"

SC_SPEC = archive.ARCHIVES["data/sc.bin"]
BODY = extract.SC_BODY_BASE

RESIDENT = 0x020D7A20           # end of the highest overlay = start of the main arena
RESIDENT_MAX = 0x8000
ARENA_LO_LITERAL = 0x0202B000   # OS_GetInitArenaLo(OS_ARENA_MAIN)

NL = extract.JSON_NL


def load_boxes() -> dict[str, dict]:
    """docs/boxes.tsv by group.

    px = widest line, last = widest line on the box's bottom row (an icon may sit there), cell = 16 (lt12.bin) or 12
    (LC12.bin). centre = 0 (left-aligned), "+N" (left-aligned, N px in: a Japanese glyph has that margin built in), "N" (every row centred in N px), "N,M,.." (one width per row), or
    "A|B" (one row of words, centred on A and B px: a yes/no line under a cursor with fixed positions).
    """
    out = {}
    for line in BOXES.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        group, _wrap, px, _shot, rows, last, cell, centre, *_ = line.split("\t")
        box = {"px": int(px), "rows": int(rows), "last": int(last), "cell": int(cell), "centre": None, "columns": None,
               "indent": 0}
        if centre.startswith("+"):
            box["indent"] = int(centre)
        elif "|" in centre:
            box["columns"] = [int(c) for c in centre.split("|")]
        elif centre != "0":
            widths = [int(c) for c in centre.split(",")]
            box["centre"] = widths * box["rows"] if len(widths) == 1 else widths
        out[group] = box
    return out


def columns_line(text: str, box: dict, id_: str) -> list[int]:
    """'Yes No' -> each word centred on its column."""
    words = text.split()
    if len(words) != len(box["columns"]):
        raise ValueError(f"{id_}: needs {len(box['columns'])} words, one per column: {text!r}")
    out, at = "", 0
    for word, centre in zip(words, box["columns"]):
        left = centre - entext.width(word, box["cell"]) // 2
        if left < at:
            raise ValueError(f"{id_}: {word!r} runs into the word before it")
        out += entext.blank(left - at) + word
        at = left + entext.width(word, box["cell"])
    if at > box["px"]:
        raise ValueError(f"{id_}: {at} px in a {box['px']} px box: {text!r}")
    return entext.encode(out)


def layout(text: str, box: dict, id_: str, *, trailing_nl: bool) -> list[int]:
    """Wrap to the box, check it, centre if the box is centred, and encode."""
    text = text[: -len(NL)] if text.endswith(NL) else text
    if box["columns"]:
        words = columns_line(text, box, id_)
        return words + [entext.NL_WORD] if trailing_nl else words
    lines = entext.wrap(text, box["px"], box["cell"], last=box["last"], rows=box["rows"])
    if len(lines) > box["rows"]:
        raise ValueError(f"{id_}: {len(lines)} rows in a {box['rows']} row box: {NL.join(lines)!r}")
    for i, line in enumerate(lines, 1):
        w, limit = entext.width(line, box["cell"]), box["last"] if i == box["rows"] else box["px"]
        if w > limit:
            raise ValueError(f"{id_}: row {i} is {w} px, the box takes {limit}: {line!r}")
    if box["centre"]:
        words = []
        for i, (line, width) in enumerate(zip(lines, box["centre"])):
            if i:
                words.append(entext.NL_WORD)
            line = line.strip()
            words += entext.encode(line, indent=max(0, (width - entext.width(line, box["cell"])) // 2))
    else:
        words = entext.encode(NL.join(entext.blank(box.get("indent", 0)) + line for line in lines))
    return words + [entext.NL_WORD] if trailing_nl else words


def segments(dec: bytes) -> tuple[int, list[tuple[int, int, str]]]:
    """Split a block's body into (start, end, kind) byte ranges after its label table."""
    _, lc, sub_off, ns = struct.unpack_from("<4I", dec, 0x80)
    subs = set()
    for si in range(ns):
        subs.update(v for v in struct.unpack_from("<8I", dec, 0x80 + sub_off + si * 0x20)[1:] if v)
    body = dec[BODY:]
    w = struct.unpack(f"<{len(body) // 2}H", body)
    h0 = struct.unpack_from("<I", body)[0]
    pos, out = h0 // 2, []
    while pos < len(w):
        start = pos
        if start * 2 in subs:
            kind = "choice"
            while w[pos] != 0xFFFF:
                pos += 1
            pos += 3
        elif w[pos] == 0xFFF0:
            kind = "line"
            while w[pos] not in (0xFFFB, 0xFFFD):
                pos += 1
            pos += 1
        elif w[pos] in (0xFF2B, 0xFFDE):
            kind = "op"
            while w[pos] != 0xFFFF:
                pos += 1
            pos += 1
        else:
            kind = "op"
            pos += extract.SC_OP_WORDS[w[pos]]
        out.append((start * 2, pos * 2, kind))
    return h0, out


def rebuild_block(dec: bytes, new: dict[int, tuple[list[int] | None, list[int]]]) -> bytes:
    """Rebuild a script block. new: body offset of a line or choice -> (speaker words or None, text words)."""
    _, lc, sub_off, ns = struct.unpack_from("<4I", dec, 0x80)
    if not lc and not ns:
        return dec
    h0, segs = segments(dec)
    body = dec[BODY:]
    out = bytearray(h0)
    moved = {}
    for start, end, kind in segs:
        moved[start] = len(out)
        raw = body[start:end]
        if start in new:
            spk, txt = new[start]
            words = list(struct.unpack(f"<{len(raw) // 2}H", raw))
            if kind == "line":
                stop = words.index(0xFFFF)
                old_spk = words[2:stop]
                words = words[:2] + (old_spk if spk is None else spk) + [0xFFFF] + txt + words[-1:]
            elif kind == "choice":
                words = txt + words[-3:]
            else:
                raise ValueError(f"text for a non-text segment at {start:#x}")
            raw = struct.pack(f"<{len(words)}H", *words)
        out += raw
    if set(new) - set(moved):
        raise ValueError(f"no segment at {sorted(set(new) - set(moved))}")
    moved[len(body)] = len(out)
    for i in range(h0 // 4):
        struct.pack_into("<I", out, i * 4, moved[struct.unpack_from("<I", body, i * 4)[0]])
    head = bytearray(dec[:BODY])
    for i in range(lc):
        at = 0x90 + 4 * i
        struct.pack_into("<I", head, at, moved[struct.unpack_from("<I", dec, at)[0]])
    for si in range(ns):
        for k in range(1, 8):
            at = 0x80 + sub_off + si * 0x20 + 4 * k
            v = struct.unpack_from("<I", dec, at)[0]
            if v:
                struct.pack_into("<I", head, at, moved[v])
    result = bytes(head + out)
    if len(result) > engine.SCRIPT_BUFFER:
        raise ValueError(f"block is {len(result):#x} bytes, the buffer holds {engine.SCRIPT_BUFFER:#x}")
    return result


def _pack_entry(dec: bytes) -> bytes:
    return archive.sign_block(archive.lz10_compress(dec))


def pack_blocks(blocks: list[bytes]) -> list[bytes]:
    """Compress and sign, in parallel, reusing build/cache by content."""
    CACHE.mkdir(parents=True, exist_ok=True)
    paths = [CACHE / (hashlib.sha1(b).hexdigest() + ".lz") for b in blocks]
    todo = [i for i, p in enumerate(paths) if not p.exists()]
    if len(todo) > 8:
        with ProcessPoolExecutor(max_workers=6) as ex:
            packed = list(ex.map(_pack_entry, [blocks[i] for i in todo], chunksize=4))
    else:
        packed = [_pack_entry(blocks[i]) for i in todo]
    for i, data in zip(todo, packed):
        paths[i].write_bytes(data)
    return [p.read_bytes() for p in paths]


def load_docs() -> tuple[dict[int, dict], dict, dict[str, dict]]:
    read = lambda p: json.loads(p.read_text(encoding="utf-8"))
    sc = {int(p.stem[3:]): read(p) for p in sorted((ROOT / "script" / "sc").glob("sc_*.json"))}
    exe = {p.stem: read(p) for p in sorted((ROOT / "script" / "exe").glob("*.json"))}
    return sc, read(ROOT / "script" / "speakers.json"), exe


def build_sc(img: engine.Image, blob: bytes, sc_docs: dict[int, dict], speakers: dict, boxes: dict) -> bytes:
    """Return the new data/sc.bin and write its offset table into the ARM9 image."""
    names = {e["jp"]: layout(e["en"], boxes["speaker"], e["id"], trailing_nl=False)
             for e in speakers["entries"] if e["en"]}
    raw = archive.unpack_archive(bytes(img.data), blob, SC_SPEC)
    blocks = []
    for bi, entry in enumerate(raw):
        dec = archive.lz10_decompress(entry)
        new = {}
        for e in sc_docs.get(bi, {"entries": []})["entries"]:
            spk = names.get(e["speaker"]) if e["kind"] == "line" else None
            if e["en"]:
                txt = layout(e["en"], boxes[e["box"]], e["id"], trailing_nl=e["jp"].endswith(NL))
            elif spk:
                txt = list(struct.unpack(f"<{len(e['jp'].replace(NL, '|'))}H", extract.encode_slice(extract.load_table(), e["jp"])))
            else:
                continue
            new[int(e["off"], 16)] = (spk, txt)
        try:
            blocks.append(rebuild_block(dec, new) if new else dec)
        except ValueError as err:
            raise ValueError(f"sc[{bi}]: {err}") from err
    out, table = archive.pack_archive(pack_blocks(blocks), SC_SPEC)
    img.put(SC_SPEC.table_va, table)
    return out


class Pool:
    """Free byte ranges for strings, first fit; every string starts on an even address."""

    def __init__(self, spans: list[tuple[int, int]]):
        merged: list[list[int]] = []
        for a, b in sorted(spans):
            if merged and a <= merged[-1][1] + 2:
                merged[-1][1] = max(b, merged[-1][1])
            else:
                merged.append([a, b])
        self.free = merged

    def take(self, size: int) -> int | None:
        for span in self.free:
            if span[1] - span[0] >= size:
                va = span[0]
                span[0] += size
                return va
        return None


def insert_exe(
    images: dict[str, engine.Image],
    exe_docs: dict[str, dict],
    boxes: dict,
    addrs: dict[str, int] | None = None,
) -> tuple[bytes, dict[str, int]]:
    """Write the English executable strings. Returns the resident block and per-binary overflow byte counts."""
    resident = bytearray()
    overflow: dict[str, int] = {}
    table = extract.load_table()
    for stem, doc in exe_docs.items():
        img = images[doc["meta"]["source"]]
        spans, todo = [], []
        for e in doc["entries"]:
            if not e["en"]:
                if addrs is not None:
                    addrs[e["id"]] = int(e["addr"], 16)
                continue
            a = int(e["addr"], 16)
            spans.append((a, a + len(extract.encode_slice(table, e["jp"])) + 2))
            words = layout(e["en"], boxes[e["box"]], e["id"], trailing_nl=e["jp"].endswith(NL))
            todo.append((e, struct.pack(f"<{len(words) + 1}H", *words, 0xFFFF)))
        # A string shared by an untranslated slot must survive.
        kept = {int(e["addr"], 16) for e in doc["entries"] if not e["en"]}
        pool = Pool([s for s in spans if s[0] not in kept])
        placed: dict[bytes, int] = {}
        for e, raw in sorted(todo, key=lambda t: -len(t[1])):
            va = placed.get(raw)
            if va is None:
                va = pool.take(len(raw))
                if va is None:
                    va = RESIDENT + len(resident)
                    resident += raw
                    overflow[stem] = overflow.get(stem, 0) + len(raw)
                else:
                    img.put(va, raw)
                placed[raw] = va
            img.word(int(e["ptr"], 16), va, int(e["addr"], 16))
            if addrs is not None:
                addrs[e["id"]] = va
    resident += bytes(-len(resident) % 0x20)
    if len(resident) > RESIDENT_MAX:
        raise ValueError(f"resident text is {len(resident):#x} bytes, limit {RESIDENT_MAX:#x}")
    return bytes(resident), overflow
