"""jp_check.py: Japanese text left in the finished ROM. A release gate; exit 1 on any string not in docs/jp_kept.txt.

  python -X utf8 tools/jp_check.py [ROM]        default build/rearea_en.nds

Text is packed, and a byte scan of the unpacked code (the skill's jp_left.py) gives hundreds of false runs, because
ARM code decodes to stray kana. So this follows the game's own structure, not the list the extractor made:
  sc.bin       every word of every block belongs to a text line, a choice or an opcode; all text in them is read
  code images  every aligned word in ARM9, its autoload blocks and the overlays that points at a string: glyph codes
               only, ended by 0xffff. A table the extractor missed shows up here.
A string counts as Japanese when it holds a kana or a kanji. docs/jp_kept.txt: `where<TAB>its kana and kanji<TAB>why` for
what stays (the first two columns are what this prints).
It reads text only: pictures with Japanese are covered by docs/re/graphics.tsv and the visual QA sheets.
"""
import struct
import sys
from pathlib import Path

import ndspy.rom

import archive
import extract
import font
import insert

ROOT = Path(__file__).resolve().parents[1]
KNOWN = ROOT / "docs" / "jp_kept.txt"
END, NL = 0xFFFF, 0xFFFE
NITRO_CODE = bytes.fromhex("2106c0de")     # ends the module parameters, after the code's end address and the SDK version
LONGEST = 400      # glyphs; the longest string in the dump has fewer


def is_japanese(ch: str) -> bool:
    return "\u3041" <= ch <= "\u3096" or "\u30a1" <= ch <= "\u30fa" or "\u4e00" <= ch <= "\u9fff"


def text_of(words, glyphs) -> str:
    return "".join(glyphs.get(w, "") for w in words)


def script_strings(arm9: bytes, blob: bytes, glyphs):
    """(where, text) of every line, choice and opcode with a string argument in sc.bin."""
    for b, raw in enumerate(archive.unpack_archive(arm9, blob, archive.ARCHIVES["data/sc.bin"])):
        dec = archive.lz10_decompress(raw)
        body = dec[insert.BODY:]
        for start, end, kind in insert.segments(dec)[1]:
            words = struct.unpack_from(f"<{(end - start) // 2}H", body, start)
            if kind == "choice":
                words = words[:-2]          # jump target
            elif kind == "op":
                if words[-1] != END:
                    continue                # numbers
                words = words[1:]
            yield f"sc{b:03d}+{start:#x}", text_of(words[2:] if kind == "line" else words, glyphs)


def without_code_end(arm9: bytes) -> bytes:
    """The module parameters hold the end address of the compressed code. It moves with every build and can fall on a
    number table that reads as kana: it is no pointer to a string."""
    at = arm9.find(NITRO_CODE) - 8
    if at < 0:
        raise ValueError("no module parameters in the ARM9")
    return arm9[:at] + bytes(4) + arm9[at + 4:]


def pointed_strings(sections: list[tuple[str, int, bytes]], glyphs):
    """(where, text) of every string some aligned word points at. Overlays share addresses: a pointer is tried in each."""
    seen = set()
    for _, _, data in sections:
        for (va,) in struct.iter_unpack("<I", data[:len(data) & ~3]):
            if va & 1 or not 0x01FF8000 <= va < 0x02400000:
                continue
            for name, base, there in sections:
                at = va - base
                if not 0 <= at < len(there) - 2 or (name, va) in seen:
                    continue
                seen.add((name, va))
                words = []
                for (w,) in struct.iter_unpack("<H", there[at:at + 2 * LONGEST & ~1]) if (len(there) - at) % 2 == 0 else ():
                    if w == END:
                        break
                    if w != NL and w not in glyphs:
                        words = []
                        break
                    words.append(w)
                else:
                    words = []
                if words:
                    yield f"{name}:{va:08x}", text_of(words, glyphs)


def main() -> int:
    built = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "build" / "rearea_en.nds"
    rom = ndspy.rom.NintendoDSRom.fromFile(str(built))
    glyphs = extract.build_glyph_map()
    letters = {c: font.CHARS.get(c, "") for c in [*font.CHARS, font.PAD, font.SPACER]}      # two per word (entext.py)
    glyphs |= {a | b << 8: letters[a] + letters[b] for a in letters for b in letters}
    main_code = rom.loadArm9().sections
    sections = [("arm9" if k == 0 else f"autoload{k}", s.ramAddress, bytes(s.data)) for k, s in enumerate(main_code)]
    sections[0] = (*sections[0][:2], without_code_end(sections[0][2]))
    sections += [(f"overlay{n}", o.ramAddress, bytes(o.data)) for n, o in sorted(rom.loadArm9Overlays().items())]
    kept = set()
    if KNOWN.exists():
        rows = [line.split("\t") for line in KNOWN.read_text(encoding="utf-8").splitlines() if line and line[0] != "#"]
        kept = {(r[0], r[1]) for r in rows}
    script = list(script_strings(sections[0][2], bytes(rom.getFileByName("data/sc.bin")), glyphs))
    code = list(pointed_strings(sections, glyphs))
    found = {(at, "".join(filter(is_japanese, t))): t for at, t in script + code if any(map(is_japanese, t))}
    left = [key for key in found if key not in kept]
    for at, jp in left:
        print(f"{at}\t{jp}\t{found[at, jp]}")
    gone = kept - set(found)
    if gone and built.name == "rearea_en.nds":
        print(f"{len(gone)} lines of {KNOWN.name} match nothing any more, first: {min(gone)[0]}")
    print(f"{built.name}: {len(script):,} script strings and {len(code):,} pointed strings read, "
          f"{len(left)} hold Japanese, {len(kept)} kept on purpose")
    return bool(left)


if __name__ == "__main__":
    sys.exit(main())
