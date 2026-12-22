"""Phase 8 visual QA tour runner (tools/qa/tour.py).

Runs every tour recipe on a ROM (EN build -> work/qa/tour, or original dump -> work/qa/tour_jp),
using $SKILL/scripts/pool.py for parallelism, timeouts, and hash-based skip, then builds readable
2x-zoomed sheets for qa_gate.py + vqa.py:
  - mode=dlg: bottom text-box screen (0,192,256,192) cropped at 2x zoom (512x384 per tile, 2 cols = 1024px)
  - mode=band: rows 20..120 of the top screen at 2x zoom (the notices)
  - mode=full: full dual-screen (256x384) at 2x zoom (512x768 per tile, 2 cols = 1024px)

Usage:
  python -X utf8 tools/qa/tour.py build/rearea_en.nds work/qa/tour [SHEET_ID ...]
  python -X utf8 tools/qa/tour.py "rom/Really Really! - ReaRea DS (Japan).nds" work/qa/tour_jp [SHEET_ID ...]
"""
import hashlib
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

sys.path.append(str(Path(SKILL) / "scripts"))
import pool  # noqa: E402

EMU = Path(SKILL) / "scripts" / "emu.py"


def notices(first: int, last: int) -> tuple[str, str, list[str], int, str, str]:
    """Pictures first..last of data/sp.bin, shown one after the other by tools/debug/notices.lua from frame 501, 101 each"""
    at = [591 + 101 * k for k in range(last - first + 1)]
    return (f"sp{first}", "tools/debug/warp.lua+tools/debug/notices.lua", ["SCENE='sc'", "SC=2", f"FIRST={first}", f"LAST={last}"],
            at[-1] + 60, ",".join(map(str, at)), "-")


# Each sheet: id -> (mode, list of (sub_name, scripts, vars, frames, shots, route))
# mode: "full" (256x384 @ 2x), "dlg" (bottom 256x192 @ 2x) or "band" (rows 20..120 of the top screen @ 2x)
SHEETS: dict[str, tuple[str, list[tuple[str, str, list[str], int, str, str]]]] = {
    "01_title_menu": ("full", [
        ("menu", "tools/debug/warp.lua", ["SCENE='title'", "SAV=work/saves/stress_widest.dsv"], 1620,
         "1200,1300,1400,1500", "900 -;6 start;200 -;6 a;100 -;6 down;94 -;6 down;94 -;6 down;94 -"),
    ]),
    "02_start_list": ("full", [
        ("list", "tools/debug/warp.lua", ["SCENE='title'"], 1750,
         "1500", "900 -;6 start;200 -;6 a;200 -;6 a;432 -"),
    ]),
    "03_pause_backlog": ("full", [
        ("pause", "tools/debug/warp.lua", ["SCENE='sc_001_magic'"], 820, "-", "700 -;6 start;114 -"),
        ("backlog", "tools/debug/warp.lua", ["SCENE='sc_001_magic'"], 920, "-", "700 -;6 a;80 -;6 x;128 -"),
    ]),
    "04_options": ("full", [
        ("opt", "tools/debug/warp.lua", ["SCENE='options'"], 760,
         "500,660", "500 -;6 t128,142;150 -;6 t128,142;98 -"),
    ]),
    "05_stress_load_widest": ("full", [
        ("load", "tools/debug/warp.lua", ["SCENE='load_menu'", "SAV=work/saves/stress_widest.dsv"], 1080,
         "650,860,1040", "650 -;6 t140,180;204 -;6 a;180 -"),
    ]),
    "06_stress_save_system": ("full", [
        ("save_confirm", "tools/debug/warp.lua", ["SCENE='sc_238_last'"], 1060,
         "-", "700 -;6 start;80 -;6 a;200 -;6 a;62 -"),
        ("saving", "tools/debug/warp.lua", ["SCENE='sc_238_last'"], 1100,
         "-", "700 -;6 start;80 -;6 a;200 -;6 a;50 -;6 left;10 -;6 a;30 -"),
    ]),
    "07_stress_fresh_load": ("full", [
        ("fresh", "tools/debug/warp.lua", ["SCENE='load_menu'", "SAV=work/saves/stress_fresh.dsv"], 700,
         "-", "700 -"),
    ]),
    "08_extras_menu_cg": ("full", [
        ("hub", "tools/debug/warp.lua", ["SCENE='omake'"], 900,
         "500,700", "500 -;6 a;300 -;6 a;88 -"),
    ]),
    "09_extras_memories": ("full", [
        ("mem", "tools/debug/warp.lua", ["SCENE='memories'"], 1350,
         "600,1080,1300", "600 -;" + "6 right;20 -;" * 18 + "20 -;" + "6 right;20 -;" * 7 + "40 -"),
    ]),
    "10_extras_profiles": ("full", [
        ("prof", "tools/debug/warp.lua", ["SCENE='omake'"], 1320,
         "880,1080,1280", "500 -;6 down;20 -;6 down;20 -;6 a;300 -;6 t30,40;60 -;6 t30,40;200 -;6 x;160 -"),
    ]),
    "11_keywords_tabs_1_3": ("full", [
        ("kw13", "tools/debug/warp.lua+tools/debug/force_box.lua", ["SCENE='sc_238_last'", "OWN_KEYWORDS=1"], 1400,
         "1020,1140,1260", "700 -;6 start;80 -;6 down;12 -;6 down;12 -;6 down;12 -;6 a;200 -;6 t64,18;114 -;6 t104,18;160 -"),
    ]),
    "12_keywords_tabs_4_6": ("full", [
        ("kw46", "tools/debug/warp.lua+tools/debug/force_box.lua", ["SCENE='sc_238_last'", "OWN_KEYWORDS=1"], 1400,
         "1080,1200,1320", "700 -;6 start;80 -;6 down;12 -;6 down;12 -;6 down;12 -;6 a;200 -;6 t144,18;114 -;6 t184,18;114 -;6 t224,18;114 -"),
    ]),
    "13_maps_town": ("full", [
        ("town", "tools/debug/warp.lua", ["SCENE='between'", "STATE=3", "PLACE=60"], 420, "-", "420 -"),
        ("town_c", "tools/debug/warp.lua", ["SCENE='between'", "STATE=3", "PLACE=18"], 420, "-", "420 -"),
        ("block", "tools/debug/warp.lua", ["SCENE='between'", "STATE=3", "PLACE=6"], 420, "-", "420 -"),
    ]),
    "14_maps_schools": ("full", [
        ("verbena", "tools/debug/warp.lua", ["SCENE='between'", "STATE=3", "PLACE=50"], 420, "-", "420 -"),
        ("koyo", "tools/debug/warp.lua", ["SCENE='between'", "STATE=3", "PLACE=30"], 420, "-", "420 -"),
    ]),
    "15_memory_cards": ("full", [
        ("card0", "tools/debug/warp.lua", ["SCENE='between'", "STATE=2", "DOME=0"], 420, "-", "420 -"),
        ("card1", "tools/debug/warp.lua", ["SCENE='between'", "STATE=2", "DOME=1"], 420, "-", "420 -"),
        ("card2", "tools/debug/warp.lua", ["SCENE='between'", "STATE=2", "DOME=2"], 420, "-", "420 -"),
        ("card3", "tools/debug/warp.lua", ["SCENE='between'", "STATE=2", "DOME=3"], 420, "-", "420 -"),
    ]),
    "16_day_cards_zone": ("full", [
        ("day2", "tools/debug/warp.lua", ["SCENE='between'", "STATE=5", "DOME=0"], 460, "400", "460 -"),
        ("day3", "tools/debug/warp.lua", ["SCENE='between'", "STATE=5", "DOME=1"], 460, "400", "460 -"),
        ("day4", "tools/debug/warp.lua", ["SCENE='between'", "STATE=5", "DOME=2"], 460, "400", "460 -"),
        ("zone", "tools/debug/warp.lua+tools/debug/force_box.lua", ["SCENE='sc_001_magic'", "OPS={0xff2e,0,3,0,5,5,2}"], 1250,
         "1150", "1250 -"),
    ]),
    "17_blackboards": ("full", [
        ("bk307", "tools/debug/warp.lua", ["SCENE='sc'", "SC=95"], 850, "-", "850 -"),
        ("bk308", "tools/debug/warp.lua", ["SCENE='sc'", "SC=94"], 850, "-", "850 -"),
        ("bk309", "tools/debug/warp.lua", ["SCENE='sc'", "SC=100"], 1180, "-", "700 -;6 a;60 -;6 a;60 -;6 a;60 -;6 a;220 -"),
    ]),
    "18_minigames_hub": ("full", [
        ("hub", "tools/debug/warp.lua", ["SCENE='minigame'"], 500, "-", "500 -"),
    ]),
    "19_mg_spot": ("full", [
        ("spot", "tools/debug/warp.lua", ["SCENE='minigame'"], 1500,
         "650,1150,1450", "500 -;6 a;200 -;6 a;200 -;6 a;200 -;6 a;50 -;6 t220,165;330 -"),
    ]),
    "20_mg_cooking": ("full", [
        ("select", "tools/debug/warp.lua", ["SCENE='minigame'"], 800, "-", "500 -;6 down;12 -;6 a;276 -"),
        ("cheer_res", "tools/debug/warp.lua",
         ["SCENE='minigame'", "AT={{1500,0x0209F8B6,9},{1500,0x0209F8DE,120},{1500,0x0209F8DD,0}}"], 3000,
         "1650", "500 -;6 down;12 -;6 a;200 -;6 a;30 -;6 right;20 -;6 a;30 -;6 right;20 -;6 a;60 -;6 t30,184;2100 -"),
    ]),
    "21_mg_dash": ("full", [
        ("select", "tools/debug/warp.lua", ["SCENE='minigame'"], 900, "-", "500 -;6 down;12 -;6 down;12 -;6 a;364 -"),
        ("banner", "tools/debug/warp.lua", ["SCENE='minigame'", "AT={{1500,0x0209F53C,0},{1500,0x0209F57A,1}}"], 1580,
         "-", "500 -;6 down;12 -;6 down;12 -;6 a;200 -;6 a;200 -;6 a;626 -"),
        ("cheer", "tools/debug/warp.lua", ["SCENE='minigame'", "AT={{1500,0x0209F53C,0},{1500,0x0209F57A,4}}"], 1560,
         "-", "500 -;6 down;12 -;6 down;12 -;6 a;200 -;6 a;200 -;6 a;606 -"),
        ("result", "tools/debug/warp.lua",
         ["SCENE='minigame'", "AT={{1500,0x0206936C,255},{1500,0x0206936D,255},{1500,0x0209F531,0},{1500,0x0209F530,0},{1500,0x0209F442,4}}"],
         2500, "-", "500 -;6 down;12 -;6 down;12 -;6 a;200 -;6 a;200 -;6 a;1570 -"),
    ]),
    "22_mg_puzzle": ("full", [
        ("puzzle", "tools/debug/warp.lua", ["SCENE='minigame'"], 750, "-",
         "500 -;6 down;12 -;6 down;12 -;6 down;12 -;6 a;196 -"),
    ]),
    "23_mg_slots": ("full", [
        ("slots", "tools/debug/warp.lua", ["SCENE='minigame'"], 1200,
         "800,1050,1160", "500 -;6 down;12 -;6 down;12 -;6 down;12 -;6 down;12 -;6 a;300 -;6 a;200 -;6 t225,185;110 -"),
    ]),
    "24_mg_prize_widest": ("full", [
        ("list", "tools/debug/warp.lua", ["SCENE='minigame'", "SAV=work/saves/stress_widest.dsv"], 2800,
         "900,1850,2750", "500 -;6 down;12 -;6 down;12 -;6 down;12 -;6 down;12 -;6 down;12 -;6 a;300 -;" + "6 down;12 -;" * 102 + "80 -"),
        ("confirm", "tools/debug/warp.lua",
         ["SCENE='minigame'", "SAV=work/saves/stress_widest.dsv", "AT={{900,0x020A0121,0},{900,0x020A0120,3}}"], 1000,
         "-", "500 -;6 down;12 -;6 down;12 -;6 down;12 -;6 down;12 -;6 down;12 -;6 a;400 -"),
    ]),
    "25_mg_prize_fresh": ("full", [
        ("locked", "tools/debug/warp.lua", ["SCENE='minigame_raw'", "SAV=work/saves/stress_fresh.dsv"], 900,
         "-", "500 -;6 down;12 -;6 down;12 -;6 down;12 -;6 down;12 -;6 down;12 -;6 a;300 -"),
    ]),
    "26_dlg_prologue": ("dlg", [
        ("sc000", "tools/debug/warp.lua", ["SCENE='sc_000_recap'", "FAST=1"], 1200,
         "800,920,1040,1160", "700 -;6 a;114 -;6 a;114 -;6 a;114 -;6 a;140 -"),
        ("sc001", "tools/debug/warp.lua", ["SCENE='sc_001_magic'", "FAST=1"], 1200,
         "800,920,1040,1160", "700 -;6 a;114 -;6 a;114 -;6 a;114 -;6 a;140 -"),
    ]),
    "27_dlg_mid": ("dlg", [
        ("sc053", "tools/debug/warp.lua", ["SCENE='sc_053_mid'", "FAST=1"], 1200,
         "800,920,1040,1160", "700 -;6 a;114 -;6 a;114 -;6 a;114 -;6 a;140 -"),
        ("sc103", "tools/debug/warp.lua", ["SCENE='sc_103_mid2'", "FAST=1"], 1200,
         "800,920,1040,1160", "700 -;6 a;114 -;6 a;114 -;6 a;114 -;6 a;140 -"),
    ]),
    "28_dlg_late": ("dlg", [
        ("sc153", "tools/debug/warp.lua", ["SCENE='sc_153_late'", "FAST=1"], 1200,
         "800,920,1040,1160", "700 -;6 a;114 -;6 a;114 -;6 a;114 -;6 a;140 -"),
        ("sc205", "tools/debug/warp.lua", ["SCENE='sc_205_end'", "FAST=1"], 1400,
         "960,1080,1200,1320", "860 -;6 a;114 -;6 a;114 -;6 a;114 -;6 a;180 -"),
    ]),
    "29_dlg_widest_7row": ("dlg", [
        ("sc095_84", "tools/debug/string_viewer.lua", ["SC_BLOCK=95", "START_LINE=84", "END_LINE=84", "HOLD=120", "FAST=1"], 1200, "-", "-"),
        ("sc067_18", "tools/debug/string_viewer.lua", ["SC_BLOCK=67", "START_LINE=18", "END_LINE=18", "HOLD=120", "FAST=1"], 1200, "-", "-"),
        ("sc156_18", "tools/debug/string_viewer.lua", ["SC_BLOCK=156", "START_LINE=18", "END_LINE=18", "HOLD=120", "FAST=1"], 1200, "-", "-"),
        ("sc022_54", "tools/debug/string_viewer.lua", ["SC_BLOCK=22", "START_LINE=54", "END_LINE=54", "HOLD=120", "FAST=1"], 1200, "-", "-"),
    ]),
    "30_dlg_choices": ("dlg", [
        ("ch_238", "tools/debug/warp.lua", ["SCENE='sc_238_last'"], 900, "-", "700 -;6 a;194 -"),
        ("ch_003", "tools/debug/warp.lua", ["SCENE='sc_003_choice'"], 800, "-", "800 -"),
    ]),
    "31_dlg_voice_prompts": ("full", [
        ("vp0", "tools/debug/warp.lua+tools/debug/force_box.lua", ["SCENE='sc_001_magic'", "OPS={0xff26,0,0,0,0}"], 1430,
         "1410", "1200 -;6 a;224 -"),
        ("vp1", "tools/debug/warp.lua+tools/debug/force_box.lua", ["SCENE='sc_001_magic'", "OPS={0xff26,1,0,0,0}"], 1430,
         "1410", "1200 -;6 a;224 -"),
        ("vp3", "tools/debug/warp.lua+tools/debug/force_box.lua", ["SCENE='sc_001_magic'", "OPS={0xff26,3,0,0,0}"], 1430,
         "1410", "1200 -;6 a;224 -"),
    ]),
    "32_dlg_d9_cg": ("full", [
        ("sc011", "tools/debug/string_viewer.lua", ["SC_BLOCK=11", "START_LINE=30", "END_LINE=30", "HOLD=120"], 750, "-", "-"),
        ("sc038", "tools/debug/string_viewer.lua", ["SC_BLOCK=38", "START_LINE=50", "END_LINE=50", "HOLD=120"], 750, "-", "-"),
        ("sc062", "tools/debug/string_viewer.lua", ["SC_BLOCK=62", "START_LINE=10", "END_LINE=10", "HOLD=120"], 750, "-", "-"),
        ("sc075", "tools/debug/string_viewer.lua", ["SC_BLOCK=75", "START_LINE=15", "END_LINE=15", "HOLD=120"], 750, "-", "-"),
    ]),
    "33_credits": ("full", [
        ("cred", "tools/debug/warp.lua", ["SCENE='credits'"], 3900,
         "700,1300,2600,3800", "3900 -"),
    ]),
    "34_notices_result": ("full", [notices(322, 323)]),
    "35_notices_keywords_a": ("band", [notices(325, 339)]),
    "36_notices_keywords_b": ("band", [notices(340, 353)]),
    "37_notices_memories_a": ("band", [notices(354, 371)]),
    "38_notices_memories_b": ("band", [notices(372, 389)]),
    "39_notices_memories_c": ("band", [notices(390, 405)]),
}


def build_sheet(sheet_id: str, mode: str, run_root: Path, out_dir: Path, subs: list[str]) -> Path:
    tiles = []
    for sub in subs:
        d = run_root / f"{sheet_id}__{sub}"
        files = sorted(d.glob("f[0-9]*.png"))
        if not files and (d / "final.png").exists():
            files = [d / "final.png"]
        elif (d / "final.png").exists() and len(files) < 4:
            # Include final.png only when shots wasn't an explicit multi-frame list
            pass
        for f in files:
            im = Image.open(f).convert("RGB")
            if mode == "dlg":
                im = im.crop((0, 192, 256, 384))
            elif mode == "band":
                im = im.crop((0, 20, 256, 120))
            im = im.resize((im.width * 2, im.height * 2), Image.NEAREST)
            label = f"{sub}" + ("" if f.stem == "final" else f" {f.stem.lstrip('f0')}")
            tiles.append((label, im))
    if not tiles:
        raise RuntimeError(f"{sheet_id}: no screenshots produced")
    cols = 1 if len(tiles) == 1 else 2
    rows = -(-len(tiles) // cols)
    tw, th = tiles[0][1].size
    pad = 4
    lh = 18
    sheet = Image.new("RGB", (cols * (tw + pad) + pad, rows * (th + lh + pad) + pad), (32, 32, 32))
    draw = ImageDraw.Draw(sheet)
    for i, (label, im) in enumerate(tiles):
        x = pad + (i % cols) * (tw + pad)
        y = pad + (i // cols) * (th + lh + pad)
        draw.text((x + 2, y + 2), label, fill=(255, 255, 0))
        sheet.paste(im, (x, y + lh))
    out_path = out_dir / f"{sheet_id}.png"
    sheet.save(out_path, optimize=True)
    return out_path


def main() -> int:
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    rom = Path(sys.argv[1]).resolve()
    out_dir = Path(sys.argv[2]).resolve()
    wanted = sys.argv[3:] or list(SHEETS)
    for w in wanted:
        if w not in SHEETS:
            sys.exit(f"unknown sheet id: {w}")

    out_dir.mkdir(parents=True, exist_ok=True)
    run_root = out_dir / "_runs"
    run_root.mkdir(parents=True, exist_ok=True)

    rom_sig = hashlib.sha1(rom.read_bytes()).hexdigest()[:12]
    jobs = {}
    for sid in wanted:
        _, items = SHEETS[sid]
        for sub, scripts, vars_, frames, shots_arg, route in items:
            jname = f"{sid}__{sub}"
            d = run_root / jname
            d.mkdir(parents=True, exist_ok=True)
            cmd = [
                sys.executable, "-X", "utf8", str(EMU), str(rom),
                "--out", str(d), "--frames", str(frames), "--timeout", "160",
            ]
            for s in scripts.split("+"):
                cmd += ["--script", s]
            for v in vars_:
                cmd += ["--sav", v[4:]] if v.startswith("SAV=") else ["--var", v]
            if shots_arg != "-":
                cmd += ["--shots", shots_arg]
            if route != "-":
                cmd += ["--route-str", route]
            jkey = hashlib.sha1(f"{rom_sig}|{scripts}|{vars_}|{frames}|{shots_arg}|{route}".encode()).hexdigest()[:16]
            jobs[jname] = (cmd, jkey, d)

    res = pool.run_pool(
        list(jobs),
        lambda n: pool.run_cmd(jobs[n][0], jobs[n][2] / "emu.txt", 180),
        workers=6,
        key=lambda n: jobs[n][1],
        marker=lambda n: jobs[n][2] / "done",
    )
    bad = [f"{n}: {v}" for n, v in res.items() if v not in ("ok", "skipped")]
    if bad:
        print("failed runs:", ", ".join(bad))
        return 1

    for sid in wanted:
        mode, items = SHEETS[sid]
        p = build_sheet(sid, mode, run_root, out_dir, [it[0] for it in items])
        print(f"  {sid:24s} -> {p.name}")
    print(f"{len(wanted)} tour sheets ok -> {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
