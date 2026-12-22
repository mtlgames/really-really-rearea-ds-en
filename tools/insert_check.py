"""insert_check.py: phase 7's check. Builds the ROM, reads it back and compares it with the dump. Exit 1 on any fault.

  python -X utf8 tools/insert_check.py           everything
  python -X utf8 tools/insert_check.py rom       only the finished ROM (build it first)

rom        only the files, code ranges and archive entries that are meant to differ do (romdiff.py on the unpacked code); every
           entry of the archives unpacks and has a good checksum; the credits movie decodes to its end with the dump's sound
check      tools/check.py: tests and text lint, control codes included
translate  tools/translate_check.py: phase 6 still holds
boxes      tools/marker_check.py: every text box, after the engine changes
"""
import subprocess
import sys
from pathlib import Path

import ndspy.rom

import archive
import banner
import build
import credits
import extract
import gfx
import insert
import mobiclip
import nitromap
import romdiff

ROOT = Path(__file__).resolve().parents[1]
FILES = {"data/bk.bin", "data/ed_0.mods", "data/LC12.bin", "data/lt12.bin", "data/pr.bin", "data/pt.bin", "data/sc.bin",
         "data/sp.bin"}
OVERLAYS = {0, 1, 3, 4}
# Patched code, address and bytes. What it is: tools/engine.py. Strings and archive tables are added by ranges().
PATCHED = {
    "ARM9": [(0x02000B9C, 0x18),            # start-up parameters: end of the packed code, list of autoload blocks
             (0x02004FBC, 0x3E4),           # the English text engine, over the original blitters
             (0x0200DB18, 4), (0x0200DBA0, 4), (0x0200DBD0, 4), (0x0200DBF0, 4), (0x0200DC04, 4), (0x0200DC2C, 4),     # name plate
             (0x0200DD94, 4), (0x0200DDCC, 24),     # dialogue cursor
             (insert.ARENA_LO_LITERAL, 4),          # the arena starts behind the resident text
             (0x020459A0, 8)],              # font renderer's two entry points
    "OV9_0": [(0x020734A4, 4), (0x02075860, 4), (0x02078A18, 32), (0x02078A68, 4), (0x02078AB4, 4), (0x0207B974, 28), (0x0207F620, 4)],
    "OV9_1": [],
    "OV9_3": [(0x020772C0, 4)],             # room for a texture
    "OV9_4": [(0x0207D094, 4), (0x02094D20, 4)],
}


def ranges(source: str, docs: dict, was: bytes, base: int) -> list[range]:
    """Addresses of a code image that may differ. was: the dump's image at base."""
    out = [range(at, at + n) for at, n in PATCHED[source]]
    table = extract.load_table()
    for doc in docs.values():
        if doc["meta"]["source"] == source:
            for e in doc["entries"]:
                at, ptr = int(e["addr"], 16), int(e["ptr"], 16)
                end = at + len(extract.encode_slice(table, e["jp"])) + 2
                if end % 4 and was[end - base:end - base + 2] == b"\0\0":       # padding before the next string
                    end += 2
                out += [range(at, end), range(ptr, ptr + 4)]
    if source == "ARM9":
        out += [range(s.table_va, s.table_va + 8 * s.count) for s in archive.ARCHIVES.values() if s.name in FILES]
    return out


def names(folder, at="") -> dict[int, str]:
    out = {folder.firstID + k: at + n for k, n in enumerate(folder.files)}
    for name, sub in folder.folders:
        out |= names(sub, f"{at}{name}/")
    return out


def code_errors(old, new) -> list[str]:
    out = []
    a, b = old.loadArm9(), new.loadArm9()
    oa, ob = old.loadArm9Overlays(), new.loadArm9Overlays()
    if len(b.sections) != len(a.sections) + 1 or b.sections[-1].ramAddress != insert.RESIDENT:
        out.append("ARM9: not the dump's autoload blocks plus the resident text")
    out += [f"ARM9 autoload block {k}: changed" for k in range(1, len(a.sections)) if a.sections[k].data != b.sections[k].data]
    pairs = {"ARM9": (a.sections[0], b.sections[0])} | {f"OV9_{n}": (oa[n], ob[n]) for n in oa}
    docs = insert.load_docs()[2]
    for name, (x, y) in pairs.items():
        base = x.ramAddress
        if len(x.data) != len(y.data) or base != y.ramAddress:
            out.append(f"{name}: other size or address")
            continue
        allowed = [range(r.start - base, r.stop - base) for r in ranges(name, docs, bytes(x.data), base)] if name in PATCHED else []
        out += [f"{name} (offsets from {base:#x}): {e}" for e in romdiff.check(bytes(x.data), bytes(y.data), allowed, [])[0]]
    for n in oa:
        for key in ("ramSize", "bssSize", "staticInitStart", "staticInitEnd"):
            if getattr(oa[n], key) != getattr(ob[n], key):
                out.append(f"OV9_{n}: {key} changed")
    return out


def archive_errors(old, new) -> list[str]:
    out = []
    a, b = (bytes(r.loadArm9().sections[0].data) for r in (old, new))
    # entry -> the entry with its tiles: one of the two has to differ, both may
    sheets = {r.entry: nitromap.SHEET_OF.get(r.entry, r.entry) for r in gfx.all_rows()}
    drawn = {"data/pt.bin": {e: s for e, s in sheets.items() if e < gfx.BK},
             "data/bk.bin": {e - gfx.BK: s - gfx.BK for e, s in sheets.items() if gfx.BK <= e < gfx.SP},
             "data/sp.bin": {e - gfx.SP: s - gfx.SP for e, s in sheets.items() if e >= gfx.SP},
             "data/pr.bin": {2: 2}, "data/sc.bin": None}
    for name, want in drawn.items():
        spec = archive.ARCHIVES[name]
        blobs = [bytes(r.getFileByName(name)) for r in (old, new)]
        was, now = archive.unpack_archive(a, blobs[0], spec), archive.unpack_archive(b, blobs[1], spec)
        if spec.file_signed and not archive.verify_checksum(blobs[1]):
            out.append(f"{name}: bad checksum")
        out += [f"{name}[{e}]: should be redrawn, is the original" for e, s in (want or {}).items()
                if was[e] == now[e] and was[s] == now[s]]
        for k, (x, y) in enumerate(zip(was, now, strict=True)):
            if x == y:
                continue
            if want is not None and k not in want and k not in want.values():
                out.append(f"{name}[{k}]: changed, and nothing in gfx/ redraws it")
            if k >= spec.entry_signed_from and not archive.verify_checksum(y):
                out.append(f"{name}[{k}]: bad checksum")
            try:
                size = len(archive.lz10_decompress(y))
            except Exception as err:        # whatever a broken stream raises
                out.append(f"{name}[{k}]: does not unpack: {err}")
                continue
            if want is None and size > 0x20000:
                out.append(f"{name}[{k}]: {size:#x} bytes unpacked")
    return out


def movie_errors(old, new) -> list[str]:
    was, now = (mobiclip.Mods(bytes(r.getFileByName(credits.NAME))) for r in (old, new))
    _, starts = credits.decoded(was)
    _, ends, _ = mobiclip.decode(now)       # raises where the player would fail
    out = []
    if now.tail != was.tail or now.head[:32] != was.head[:32] or now.head[44:] != was.head[44:]:
        out.append(f"{credits.NAME}: header, codebooks or key frame list changed")
    for n, ((p, count), (q, same), at, end) in enumerate(zip(was.packets, now.packets, starts, ends, strict=True)):
        sound = p[at:]
        here = q[(end + 15) // 16 * 2:]
        if count != same or here[:len(sound)] != sound or here[len(sound):].strip(b"\0") or len(q) % 4:
            out.append(f"{credits.NAME} frame {n}: other sound than the dump's")
    if max(len(p) for p, _ in now.packets) > max(len(p) for p, _ in was.packets):
        out.append(f"{credits.NAME}: a frame is bigger than the dump's biggest")
    return out


def rom_errors() -> list[str]:
    old, new = (ndspy.rom.NintendoDSRom(p.read_bytes()) for p in (build.ROM, build.OUT))
    out = []
    if names(old.filenames) != names(new.filenames) or len(old.files) != len(new.files):
        return ["other files than the dump's"]
    allowed = {old.filenames.idOf(n) for n in FILES} | {ov.fileID for n, ov in old.loadArm9Overlays().items() if n in OVERLAYS}
    out += [f"file {n} ({names(old.filenames).get(n, 'overlay')}): changed" for n in range(len(old.files))
            if old.files[n] != new.files[n] and n not in allowed]
    out += [f"{key}: changed" for key in ("arm7", "arm7OverlayTable", "rsaSignature", "name", "idCode", "developerCode")
            if getattr(old, key) != getattr(new, key)]
    if new.iconBanner != banner.english(old.iconBanner):
        out.append("icon and title: not the dump's with the English title")
    return out + code_errors(old, new) + archive_errors(old, new) + movie_errors(old, new)


def main():
    if sys.argv[1:] == ["rom"]:
        errors = rom_errors()
        print("\n".join(errors[:40]) or "only what is meant to differ does")
        sys.exit(bool(errors))
    py = [sys.executable, "-X", "utf8"]
    if subprocess.run([*py, "tools/build.py"], cwd=ROOT).returncode:
        sys.exit("the build failed")
    steps = {"rom": ["tools/insert_check.py", "rom"], "check": ["tools/check.py"], "translate": ["tools/translate_check.py"],
             "boxes": ["tools/marker_check.py"]}
    runs = {name: subprocess.Popen([*py, *cmd], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                   encoding="utf-8", errors="replace") for name, cmd in steps.items()}
    failed = []
    for name, run in runs.items():
        out, _ = run.communicate()
        print(f"== {name}: {'ok' if not run.returncode else 'FAILED'}")
        if run.returncode:
            failed.append(name)
            print("\n".join(out.splitlines()[-25:]))
    if failed:
        sys.exit("insert check failed: " + ", ".join(failed))
    print("insert check ok")


if __name__ == "__main__":
    main()
