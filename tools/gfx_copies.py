"""gfx_copies.py: is the original artwork of a redrawn picture still somewhere else in the game?

  python -X utf8 tools/gfx_copies.py [--all]

Every tile (32 bytes, or 64 in 8-bit pictures) that a redraw changed is looked up in every unpacked entry of the archives and
in the code. An entry that still holds many of an original's changed tiles, and that the build leaves alone, is a second copy
that shows Japanese in the game. Copies in entries the build redraws too are left out (--all lists them).
"""
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

import archive
import gfx
import gfx_survey
import nitrogfx
import pictures

STEP = 32
LEAST = 6       # tiles of one picture found again: fewer is chance (edges, plain fills)...
SHARE = 0.3     # ... unless they are this much of a small picture's changed tiles
NAMES = ("data/pt.bin", "data/pr.bin", "data/sp.bin")       # not bk.bin: its photo textures only give chance hits
HANDLED = {("data/pr.bin", 2)}      # pictures.pause_buttons


def tile_data(entry: bytes) -> bytes:
    """The tile bytes of an NCB entry; the whole entry when it is something else."""
    at = nitrogfx.sections(entry).get("RGCN")
    return entry[at + 0x30:] if at is not None else entry


def changed_tiles(e: int, new: bytes) -> list[bytes]:
    old = tile_data(gfx.load(e))
    now = tile_data(new)
    out = []
    for i in range(0, len(old) - STEP + 1, STEP):
        t = old[i:i + STEP]
        if t != now[i:i + STEP] and len(set(t)) >= 4:
            out.append(t)
    return out


def scan(job):
    """(archive name, entry numbers) -> [(archive, entry, Counter of tiles found)]"""
    name, numbers, tiles = job
    out = []
    for i in numbers:
        raw = gfx_survey.raw_entries(name)[i]
        data = archive.lz10_decompress(raw) if raw[0] & 0xF0 == 0x10 else raw
        body = data             # all of it: pr[0..2] have two tile sections
        # tiles lie on a 4-byte grid at any phase
        found = {body[j:j + STEP] for j in range(0, len(body) - STEP + 1, 4)} & tiles
        if found:
            out.append((name, i, found))
    return out


def main():
    new = {e: archive.lz10_decompress(b) for e, b in pictures.redrawn().items() if e < gfx.BK}
    owner, total = defaultdict(set), {}
    for e, data in new.items():
        changed = set(changed_tiles(e, data))
        total[e] = len(changed)
        for t in changed:
            owner[t].add(e)

    def many(e, n):
        return n >= LEAST or n >= 2 and n >= SHARE * total[e]

    tiles = set(owner)
    jobs = []
    for name in NAMES:
        n = len(gfx_survey.raw_entries(name))
        jobs += [(name, range(k, n, 6), tiles) for k in range(6)]
    code = [bytes(s.data) for s in gfx_survey.rom()[0].loadArm9().sections]
    code += [bytes(o.data) for o in gfx_survey.rom()[0].loadArm9Overlays().values()]
    bad = 0
    with ProcessPoolExecutor(6) as pool:
        for part in pool.map(scan, jobs):
            for name, i, found in part:
                mine = name == "data/pt.bin" and i in new or (name, i) in HANDLED
                if mine and "--all" not in sys.argv:
                    continue
                for e, n in Counter(o for t in found for o in owner[t] if not (name == "data/pt.bin" and o == i)).items():
                    if many(e, n):
                        bad += 1
                        print(f"{name}[{i}] holds {n} original tiles of {gfx.name_of(e)}")
    for k, data in enumerate(code):
        found = {data[j:j + STEP] for j in range(0, len(data) - STEP + 1, 4)} & tiles
        for e, n in Counter(o for t in found for o in owner[t]).items():
            if many(e, n):
                bad += 1
                print(f"code[{k}] holds {n} original tiles of {gfx.name_of(e)}")
    print(f"{len(tiles)} changed tiles of {len(new)} pictures looked up, {bad} copies")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
