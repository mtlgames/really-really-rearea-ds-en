"""Full Phase 8 text coverage runner (tools/qa/cover.py).

Runs:
  1. All 238 sc.bin blocks (16,013 lines + 83 speakers + 9 choices) across 8 parallel workers
     via tools/qa/cover_sc.lua and $SKILL/scripts/pool.py.
  2. All 806 exe strings across every UI/minigame screen via tools/qa/cover_exe.lua (--debugger)
     and $SKILL/scripts/pool.py.
  3. Copies build/strings.tsv into work/qa/cover/strings.tsv and verifies
     $SKILL/scripts/textcover.py work/qa/cover build/strings.tsv exits 0.
"""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import insert  # noqa: E402
from skill import SKILL  # noqa: E402

sys.path.append(str(Path(SKILL) / "scripts"))
import pool  # noqa: E402

ROM = ROOT / "build" / "rearea_en.nds"
STRINGS = ROOT / "build" / "strings.tsv"
OUT = ROOT / "work" / "qa" / "cover"
EMU = Path(SKILL) / "scripts" / "emu.py"
TEXTCOVER = Path(SKILL) / "scripts" / "textcover.py"


def build_key() -> str:
    h = hashlib.sha1()
    for p in [STRINGS, ROOT / "tools" / "engine.py", ROOT / "tools" / "font.py", ROOT / "tools" / "qa" / "cover_sc.lua", ROOT / "tools" / "qa" / "cover_exe.lua"]:
        if p.exists():
            h.update(p.read_bytes())
    return h.hexdigest()[:16]


def write_speakers_lut() -> Path:
    boxes = insert.load_boxes()
    speakers = json.loads((ROOT / "script" / "speakers.json").read_text(encoding="utf-8"))
    by_key: dict[str, list[int]] = {}
    for i, e in enumerate(speakers["entries"]):
        words = insert.layout(e["en"], boxes["speaker"], e["id"], trailing_nl=False)
        key = "".join(f"{w:04X}" for w in words)
        by_key.setdefault(key, []).append(i)
    lines = ["return {"]
    for key, idxs in by_key.items():
        lines.append(f'  ["{key}"] = {{{",".join(map(str, idxs))}}},')
    lines.append("}")
    path = OUT / "speakers_lut.lua"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return path


def load_exe_addrs_by_table() -> dict[str, list[int]]:
    id_to_addr = {}
    for line in STRINGS.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            i, a = line.split("\t")
            id_to_addr[i] = int(a, 16)
    by_table: dict[str, list[int]] = {}
    for p in sorted((ROOT / "script" / "exe").glob("*.json")):
        doc = json.loads(p.read_text(encoding="utf-8"))
        for e in doc["entries"]:
            t = e["table"]
            if t == "mg_prize_desc":
                t = e["box"]  # split title/desc/list cleanly
            by_table.setdefault(t, []).append(id_to_addr[e["id"]])
    # Preserve order, dedupe addresses
    out = {t: list(dict.fromkeys(v)) for t, v in by_table.items()}
    if "mg_result_c" in out:
        out["mg_result_c_rev"] = list(reversed(out["mg_result_c"]))
    return out


def write_cycle_lut(name: str, addrs: list[int]) -> Path:
    lines = ["return {", "  trigger = {"]
    for a in addrs:
        lines.append(f"    [0x{a:08X}] = true,")
    lines += ["  },", "  list = {"]
    for a in addrs:
        lines.append(f"    0x{a:08X},")
    lines += ["  },", "}"]
    path = OUT / f"lut_{name}.lua"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return path


def make_jobs() -> tuple[list[str], dict[str, tuple[list[str], int]]]:
    spk_lut = write_speakers_lut().as_posix()
    by_table = load_exe_addrs_by_table()
    jobs: dict[str, tuple[list[str], int]] = {}

    # 1. sc.bin blocks (all 238 blocks with entries, split into 8 balanced chunks by line count)
    sc_blocks = []
    for p in sorted((ROOT / "script" / "sc").glob("sc_*.json")):
        doc = json.loads(p.read_text(encoding="utf-8"))
        if doc["entries"]:
            sc_blocks.append((doc["meta"]["block"], len(doc["entries"])))
    # Greedy bin-pack into 8 chunks
    chunks: list[list[int]] = [[] for _ in range(8)]
    loads = [0] * 8
    for bi, n in sorted(sc_blocks, key=lambda x: -x[1]):
        k = loads.index(min(loads))
        chunks[k].append(bi)
        loads[k] += n
    for k, blks in enumerate(chunks):
        blks.sort()
        name = f"sc_chunk_{k}"
        d = OUT / name
        d.mkdir(parents=True, exist_ok=True)
        blk_lua = "{" + ",".join(map(str, blks)) + "}"
        state_path = (d / "title.dst").as_posix()
        cmd = [
            sys.executable, "-X", "utf8", str(EMU), str(ROM),
            "--out", str(d),
            "--script", "tools/qa/cover_sc.lua",
            "--var", f"BLOCKS={blk_lua}",
            "--var", f'SPK_LUT="{spk_lut}"',
            "--var", f'TITLE_STATE="{state_path}"',
            "--frames", "60000",
            "--timeout", "300",
        ]
        jobs[name] = (cmd, 320)

    # 2. exe tables (each rendered in its real screen with --debugger + draw_string hook)
    def exe_job(name, warp_vars, frames, route, cycle_tables=None, extra_scripts=None, sav=None, repeat_at=None, timeout=240):
        d = OUT / name
        d.mkdir(parents=True, exist_ok=True)
        cmd = [
            sys.executable, "-X", "utf8", str(EMU), str(ROM),
            "--out", str(d), "--debugger",
            "--script", "tools/debug/warp.lua",
            "--script", "tools/qa/cover_exe.lua",
        ]
        for s in (extra_scripts or []):
            cmd += ["--script", s]
        for v in warp_vars:
            cmd += ["--var", v]
        if cycle_tables:
            addrs = []
            for t in cycle_tables:
                addrs += by_table.get(t, [])
            addrs = list(dict.fromkeys(addrs))
            lut_path = write_cycle_lut(name, addrs).as_posix()
            cmd += ["--var", f'CYCLE_LUT="{lut_path}"']
        if repeat_at:
            cmd += ["--var", f"REPEAT_AT={repeat_at}"]
        if sav:
            cmd += ["--sav", sav]
        if route:
            cmd += ["--route-str", route]
        cmd += ["--frames", str(frames), "--timeout", str(timeout)]
        jobs[name] = (cmd, timeout + 20)

    # Memories: 26 chapters_desc (scroll down through all 26 memories)
    exe_job(
        "exe_memories", ["SCENE='memories'"], 2000,
        "520 -;" + "6 down;36 -;" * 28,
        cycle_tables=["chapters_desc"],
    )
    # Keywords: 30 profiles_bio (touch all 6 tabs + right presses)
    kw_route = "700 -;6 start;80 -;6 down;12 -;6 down;12 -;6 down;12 -;6 a;220 -;" + "6 right;24 -;" * 32
    exe_job(
        "exe_keywords", ["SCENE='sc_238_last'", "OWN_KEYWORDS=1"], 2100,
        kw_route, cycle_tables=["profiles_bio"], extra_scripts=["tools/debug/force_box.lua"],
    )
    # Omake profiles: 57 omake_profiles (open profile + flip pages via X / right)
    omake_route = "500 -;6 down;20 -;6 down;20 -;6 a;300 -;6 t30,40;60 -;6 t30,40;180 -;" + "6 x;24 -;" * 60
    exe_job("exe_omake", ["SCENE='omake'"], 2900, omake_route, cycle_tables=["omake_profiles"])

    # Slot titles (keywords): 243 entries in Load menu (flip pages 1..5 repeatedly = 5 draws per flip)
    page_clicks = "6 t48,182;18 -;6 t72,182;18 -;6 t96,182;18 -;6 t120,182;18 -;6 t24,182;18 -;"
    exe_job(
        "exe_slots", ["SCENE='load_menu'"], 3600,
        "580 -;" + page_clicks * 24,
        cycle_tables=["keywords"], sav="work/saves/stress_widest.dsv",
    )

    # System dialogs: 28 entries in Load menu confirm (a opens dialog, b closes dialog, 2 draws per open)
    exe_job(
        "exe_system", ["SCENE='load_menu'"], 2200,
        "620 -;" + "6 a;24 -;6 b;24 -;" * 22,
        cycle_tables=["system"], sav="work/saves/stress_widest.dsv",
    )

    # Prize exchange unlocked: all 104 prizes (312 strings) + buy confirm (mg_prize_ui_001)
    prize_open = "500 -;6 down;12 -;6 down;12 -;6 down;12 -;6 down;12 -;6 down;12 -;6 a;300 -;"
    exe_job(
        "exe_prizes", ["SCENE='minigame'"], 3200,
        prize_open + "6 down;14 -;" * 106 + "6 t128,182;80 -",
        sav="work/saves/stress_widest.dsv",
    )
    # Prize exchange locked + buy confirm (mg_prize_ui_000, 001, 002)
    exe_job(
        "exe_prizes_locked", ["SCENE='minigame_raw'", "AT={{900,0x020A0121,0},{900,0x020A0120,3}}"], 1100,
        prize_open + "200 -",
        sav="work/saves/stress_fresh.dsv",
    )

    # Voice prompts: all 5 via force_box.lua
    for i in range(5):
        exe_job(
            f"exe_voice_{i}", ["SCENE='sc_001_magic'", f"OPS={{0xff26,{i},0,0,0}}"], 1400,
            "1200 -;6 a;194 -", extra_scripts=["tools/debug/force_box.lua"],
        )

    # Minigame result (dash draws _000 and _001; cook draws _002 so all 3 result messages render in real boxes)
    exe_job(
        "exe_mg_result", ["SCENE='minigame'"], 3000,
        "500 -;6 down;12 -;6 down;12 -;6 a;200 -;6 a;200 -;6 a;2000 -",
        cycle_tables=["mg_result_a", "mg_result_b", "mg_result_c", "mg_result_d"],
        repeat_at="{1500,750,2,{{0x0206936C,255},{0x0206936D,255},{0x0209F531,0},{0x0209F530,0},{0x0209F442,4}}}",
    )
    exe_job(
        "exe_mg_result_cook",
        ["SCENE='minigame'", "AT={{1500,0x0209F8B6,9},{1500,0x0209F8DE,120},{1500,0x0209F8DD,0}}"],
        3000,
        "500 -;6 down;12 -;6 a;200 -;6 a;30 -;6 right;20 -;6 a;30 -;6 right;20 -;6 a;60 -;6 t30,184;2100 -",
        cycle_tables=["mg_result_c_rev"],
    )

    # Minigame cheer dash (70 strings)
    exe_job(
        "exe_cheer_dash", ["SCENE='minigame'"], 3200,
        "500 -;6 down;12 -;6 down;12 -;6 a;200 -;6 a;200 -;6 a;2200 -",
        cycle_tables=["mg_cheer_dash"],
        repeat_at="{1450,22,74,{{0x0209F53C,0},{0x0209F57A,4}}}",
    )

    # Minigame cheer cook (20 strings)
    exe_job(
        "exe_cheer_cook", ["SCENE='minigame'"], 2400,
        "500 -;6 down;12 -;6 a;200 -;6 a;30 -;6 right;20 -;6 a;30 -;6 right;20 -;6 a;60 -;6 t30,184;1500 -",
        cycle_tables=["mg_cheer_cook"],
        repeat_at="{1450,35,24,{{0x0209F8B6,9},{0x0209F8DE,120},{0x0209F8DD,0}}}",
    )

    return list(jobs), jobs


def main() -> int:
    if not STRINGS.exists():
        sys.exit("build/strings.tsv is missing: run tools/build.py first")
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copy2(STRINGS, OUT / "strings.tsv")

    names, jobs = make_jobs()
    key = build_key()
    res = pool.run_pool(
        names,
        lambda n: pool.run_cmd(jobs[n][0], OUT / n / "emu.txt", jobs[n][1]),
        workers=8,
        key=lambda n: f"{key}:{n}",
        marker=lambda n: OUT / n / "done",
    )
    bad = [f"{n}: {v}" for n, v in res.items() if v not in ("ok", "skipped")]
    for n, v in sorted(res.items()):
        print(f"  {n:20s} {v}")
    if bad:
        print("failed jobs:", ", ".join(bad))
        return 1

    r = subprocess.run([sys.executable, "-X", "utf8", str(TEXTCOVER), str(OUT), str(STRINGS)], cwd=ROOT)
    return r.returncode


if __name__ == "__main__":
    raise SystemExit(main())
