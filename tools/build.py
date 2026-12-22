"""build.py: rom/<dump> -> build/rearea_en.nds. Refuses any dump not listed in rom.sha1.

  python -X utf8 tools/build.py                  the English build (untranslated strings stay Japanese)
  python -X utf8 tools/build.py --marker         build/rearea_marker.nds: every string shows its own id
      [--lines FILE.tsv]                         replace single marker strings (id<TAB>text)
  python -X utf8 tools/build.py --out PATH       write somewhere else
"""
import argparse
import hashlib
from pathlib import Path

import ndspy.code
import ndspy.rom

import archive
import banner
import check_rom
import credits
import engine
import font
import insert
import marker
import ndsrom
import pictures

ROOT = Path(__file__).resolve().parents[1]
ROM = ROOT / "rom" / "Really Really! - ReaRea DS (Japan).nds"
OUT = ROOT / "build" / "rearea_en.nds"
MARKER_OUT = ROOT / "build" / "rearea_marker.nds"


def set_file(rom, name, data):
    rom.files[rom.filenames.idOf(name)] = data


def cached(code, make):
    """make() is ndspy's slow BLZ compressor; its result depends only on the uncompressed file."""
    key = hashlib.sha1(bytes(code.save(compress=False))).hexdigest()
    path = insert.CACHE / (key + ".blz")
    if not path.exists():
        insert.CACHE.mkdir(parents=True, exist_ok=True)
        path.write_bytes(bytes(make()))
    return path.read_bytes()


def apply(rom, markers=False, overrides=None):
    """Every change to the game goes here, on the ndspy ROM object. Returns a report line."""
    boxes = insert.load_boxes()
    sc_docs, speakers, exe_docs = insert.load_docs()
    if markers:
        marker.fill_docs(sc_docs, speakers, exe_docs, boxes, overrides or {})

    main_code = rom.loadArm9()
    arm9 = engine.Image(main_code.sections[0].data, engine.ARM9_BASE)
    overlays = rom.loadArm9Overlays()
    images = {"ARM9": arm9}
    for n in (0, 1, 3, 4):
        images[f"OV9_{n}"] = engine.Image(overlays[n].data, overlays[n].ramAddress)

    engine.patch_arm9(arm9)
    engine.patch_ov0(images["OV9_0"])
    for name, cell in (("data/lt12.bin", 16), ("data/LC12.bin", 12)):
        set_file(rom, name, archive.resign(font.patch(bytes(rom.getFileByName(name)), cell)))

    set_file(rom, "data/sc.bin", insert.build_sc(arm9, bytes(rom.getFileByName("data/sc.bin")), sc_docs, speakers, boxes))
    addrs: dict[str, int] = {}
    resident, overflow = insert.insert_exe(images, exe_docs, boxes, addrs=addrs)
    drawn = 0
    if not markers:         # the marker build measures text boxes: it keeps the original pictures
        _write_exports(sc_docs, speakers, exe_docs, addrs)
        engine.patch_ov3(images["OV9_3"])
        engine.patch_ov4(images["OV9_4"])
        blobs = {name: bytes(rom.getFileByName(name)) for name in pictures.NAMES}
        blobs, drawn = pictures.insert_pictures(arm9, blobs)
        for name, data in blobs.items():
            set_file(rom, name, data)
        set_file(rom, credits.NAME, credits.movie(bytes(rom.getFileByName(credits.NAME))))

    if resident:
        arm9.word(insert.ARENA_LO_LITERAL, insert.RESIDENT + len(resident), insert.RESIDENT)
        main_code.sections.append(ndspy.code.MainCodeFile.Section(resident, insert.RESIDENT, 0))
    main_code.sections[0].data = bytes(arm9.data)
    rom.arm9 = cached(main_code, lambda: main_code.save(compress=True))
    for n in (0, 1, 3, 4):
        ov = overlays[n]
        ov.data = bytes(images[f"OV9_{n}"].data)
        packed = cached(ov, lambda: ov.save(compress=True))
        ov.compressed, ov.compressedSize = True, len(packed)
        rom.files[ov.fileID] = packed
    rom.arm9OverlayTable = ndspy.code.saveOverlayTable(overlays)
    return f"resident text {len(resident):#x} bytes, overflow {overflow or 'none'}, {drawn} pictures drawn"


def _write_exports(sc_docs, speakers, exe_docs, exe_addrs):
    """Write build/strings.tsv (id<TAB>hex for textcover.py) and build/text.tsv (for qa_gate.py / boxes.py)."""
    out_dir = ROOT / "build"
    out_dir.mkdir(exist_ok=True)
    str_lines = ["# id\taddr"]
    txt_lines = []
    for bi in sorted(sc_docs):
        for e in sc_docs[bi]["entries"]:
            if e["kind"] == "choice":
                tag = 0x20000000 | (bi << 12) | (e["sub_idx"] << 4) | e["choice_idx"]
            else:
                tag = 0x10000000 | (bi << 12) | e["line_idx"]
            str_lines.append(f"{e['id']}\t{tag:08X}")
            txt_lines.append(f"{e['id']}\t{e['box']}\t{e['jp']}\t{e['en']}")
    for i, e in enumerate(speakers["entries"]):
        str_lines.append(f"{e['id']}\t{0x30000000 | i:08X}")
        txt_lines.append(f"{e['id']}\t{e.get('box', 'speaker')}\t{e['jp']}\t{e['en']}")
    for stem in sorted(exe_docs):
        for e in exe_docs[stem]["entries"]:
            str_lines.append(f"{e['id']}\t{exe_addrs[e['id']]:08X}")
            txt_lines.append(f"{e['id']}\t{e['box']}\t{e['jp']}\t{e['en']}")
    (out_dir / "strings.tsv").write_text("\n".join(str_lines) + "\n", encoding="utf-8", newline="\n")
    (out_dir / "text.tsv").write_text("\n".join(txt_lines) + "\n", encoding="utf-8", newline="\n")


def build(orig, **kw):
    rom = ndspy.rom.NintendoDSRom(orig)
    report = apply(rom, **kw)
    rom.iconBanner = banner.english(rom.iconBanner)
    return ndsrom.save(rom, orig), report


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--marker", action="store_true")
    ap.add_argument("--lines", type=Path)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    check_rom.check()
    overrides = marker.read_overrides(a.lines) if a.lines else None
    out, report = build(ROM.read_bytes(), markers=a.marker, overrides=overrides)
    path = (a.out or (MARKER_OUT if a.marker else OUT)).resolve()
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(out)
    print(report)
    print(f"{path.relative_to(ROOT).as_posix()}  {len(out)} bytes  sha1 {hashlib.sha1(out).hexdigest()}")


if __name__ == "__main__":
    main()
