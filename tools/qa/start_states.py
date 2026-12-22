"""start_states.py: savestates for the playtesters, from the build under test. Exit 1 if one can't be made.

  python -X utf8 tools/qa/start_states.py ROM [--out DIR] [--workers N]     default DIR work/playtest/start
  python -X utf8 tools/qa/start_states.py ROM --list                    only print the Really! Zones and their answers

DIR/ch<NN>.dst: first line of each chapter (docs/playtest.tsv: chapter, first block, last block).
DIR/zone<BBB>.dst: in script block BBB, the last line before its first Really! Zone or minigame, with every keyword owned.
A state holds the code of the ROM it was made with: make them again after every build.

A Really! Zone is script command ff2e: zone, number of the false statement (from 1), keyword that proves it, number of
statements, mistakes allowed, seconds. A minigame is ff27.
"""
import argparse
import hashlib
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import ndspy.rom  # noqa: E402

import archive  # noqa: E402
import insert  # noqa: E402
from skill import SKILL  # noqa: E402

sys.path.append(str(Path(SKILL) / "scripts"))
import pool  # noqa: E402

SC = "data/sc.bin"
LUA = ["tools/debug/warp.lua", "tools/qa/play_through.lua"]


def games(rom_path: str):
    """(block, line before it, command, its arguments) of every Really! Zone and minigame in the story"""
    rom = ndspy.rom.NintendoDSRom.fromFile(rom_path)
    arm9 = bytes(rom.loadArm9().sections[0].data)
    for b, packed in enumerate(archive.unpack_archive(arm9, bytes(rom.getFileByName(SC)), archive.ARCHIVES[SC])):
        if not packed:
            continue
        data = archive.lz10_decompress(packed)
        line = -1
        try:
            parts = insert.segments(data)[1]
        except (IndexError, ValueError, struct.error):
            continue            # a dummy block
        for start, end, kind in parts:
            if kind == "line":
                line += 1
                continue
            w = struct.unpack_from(f"<{(end - start) // 2}H", data, insert.BODY + start)
            if w and w[0] in (0xFF2E, 0xFF27):
                yield b, line, w[0], w[1:]


def keywords() -> list[str]:
    rows = [r.split("\t") for r in (ROOT / "gfx" / "names.tsv").read_text(encoding="utf-8").splitlines()]
    return [r[3] for r in rows if r[0].startswith("170.")]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("rom")
    ap.add_argument("--out", type=Path, default=ROOT / "work" / "playtest" / "start")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--only", nargs="+", default=[], help="just these: ch33 zone127 ..")
    ap.add_argument("--workers", type=int, default=3, help="emulators at once; each holds the whole 256 MB ROM in memory")
    a = ap.parse_args()
    found = list(games(a.rom))
    if a.list:
        names = keywords()
        print("block\tline\twhat\tfalse statement\tkeyword")
        for b, line, op, w in found:
            print(f"{b}\t{line}\t" + (f"zone {w[0]}\t{w[1]} of {w[3]}\t{names[w[2]]}" if op == 0xFF2E else f"minigame {w[0]}\t\t"))
        return 0
    rows = [r.split("\t") for r in (ROOT / "docs" / "playtest.tsv").read_text(encoding="utf-8").splitlines()]
    jobs = [(f"ch{int(r[0]):02d}", int(r[1]), "STATE_AT_START") for r in rows if r[0].isdigit()]
    jobs += [(f"zone{b:03d}", b, "STATE_AT_GAME") for b in dict.fromkeys(g[0] for g in found)]
    jobs = [j for j in jobs if not a.only or j[0] in a.only]
    kind = {"STATE_AT_START": "start", "STATE_AT_GAME": "game"}
    key = hashlib.sha1(Path(a.rom).read_bytes() + b"".join((ROOT / f).read_bytes() for f in LUA)).hexdigest()

    def make(job):
        name, block, what = job
        d = a.out / name
        d.mkdir(parents=True, exist_ok=True)
        state = d / f"{kind[what]}.dst"
        state.unlink(missing_ok=True)
        cmd = [sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts" / "emu.py"), a.rom, "--out", str(d),
               "--frames", "20000", "--timeout", "400", "--var", "SCENE='sc'", "--var", f"SC={block}", "--var", f"{what}=1"]
        if what == "STATE_AT_GAME":
            cmd += ["--var", "FAST=1", "--var", "PARTS=1"]
        else:
            cmd += ["--var", "EVERY=1000000"]       # no presses: they run through a short block and into a new game
        for f in LUA:
            cmd += ["--script", f]
        subprocess.run(cmd, cwd=ROOT, capture_output=True)
        if not state.exists():
            return 1
        seen = [r.split()[1] for r in (d / "log.txt").read_text(encoding="utf-8").splitlines() if r.startswith("BLOCK ")]
        if what == "STATE_AT_START" and (not seen or int(seen[-1]) != block):
            return 1
        state.replace(a.out / f"{name}.dst")
        return 0

    done = pool.run_pool(jobs, make, workers=a.workers, key=lambda j: key, marker=lambda j: a.out / j[0] / "done")
    bad = [j[0] for j in jobs if done[j].startswith("FAIL")]
    print(f"{len(jobs) - len(bad)}/{len(jobs)} states in {a.out}" + (f"; missing: {' '.join(bad)}" if bad else ""))
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
