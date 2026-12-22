"""play_blocks.py: play every script block from its first line to its end by pressing A. Exit 1 if one stalls.

  python -X utf8 tools/qa/play_blocks.py [ROM] [--out DIR] [BLOCK...]     default build/rearea_en.nds, all blocks

Each block is warped to from a cold boot (tools/debug/warp.lua) and played by tools/qa/play_through.lua until the game
leaves it: into the next block, or back to the title. Finds freezes and scenes that don't end. It steps over the 34 Really!
Zones and 5 minigames in the story (SKIP), and reads no text: both are the playtesters' job. Prints one line per failed block; DIR/<block>/log.txt has the rest.
"""
import argparse
import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

sys.path.append(str(Path(SKILL) / "scripts"))
import pool  # noqa: E402

SKIP = {26, 180, 239}       # dummies without lines
LUA = ["tools/debug/warp.lua", "tools/qa/play_through.lua"]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("rom", nargs="?", default="build/rearea_en.nds")
    ap.add_argument("blocks", nargs="*", type=int)
    ap.add_argument("--out", type=Path, default=ROOT / "work" / "playtest" / "blocks")
    a = ap.parse_args()
    blocks = a.blocks or [b for b in range(240) if b not in SKIP]
    key = hashlib.sha1(Path(a.rom).read_bytes() + b"".join((ROOT / f).read_bytes() for f in LUA)).hexdigest()

    def play(b):
        d = a.out / f"{b:03d}"
        d.mkdir(parents=True, exist_ok=True)
        (d / "log.txt").unlink(missing_ok=True)
        cmd = [sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts" / "emu.py"), a.rom, "--out", str(d),
               "--frames", "60000", "--timeout", "300", "--var", "SCENE='sc'", "--var", f"SC={b}", "--var", f"LAST={b}",
               "--var", "ONCE=1", "--var", "FAST=1", "--var", "STALL=1500", "--var", "SKIP=1", "--var", "PARTS=1"]
        for f in LUA:
            cmd += ["--script", f]
        subprocess.run(cmd, cwd=ROOT, capture_output=True)
        return 0 if re.search(r"\bDONE ", read_log(b)) else 1

    def read_log(b):
        log = a.out / f"{b:03d}" / "log.txt"
        return log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""

    size = {b: (ROOT / "script" / "sc" / f"sc_{b:03d}.json").stat().st_size for b in blocks}
    done = pool.run_pool(blocks, play, workers=8, cost=size.get, key=lambda b: key,
                         marker=lambda b: a.out / f"{b:03d}" / "done")
    bad = [b for b in blocks if done[b].startswith("FAIL")]
    for b in bad:
        print(f"block {b}: {(read_log(b).strip().splitlines() or ['no log'])[-1]}")
    print(f"{len(blocks) - len(bad)}/{len(blocks)} blocks played to their end")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
