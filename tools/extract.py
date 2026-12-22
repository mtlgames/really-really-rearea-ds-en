"""extract.py: build tbl/jp.tbl and extract all ReaRea DS (BRRJ) text to script/ with exact roundtrip checks.

Usage:
    python -X utf8 tools/extract.py --write-tbl     # write tbl/jp.tbl from verified JIS X 0208 + L2 custom table
    python -X utf8 tools/extract.py                 # dump missing script/*.json files (never clobbers English)
    python -X utf8 tools/extract.py --force           # overwrite existing script/*.json files
    python -X utf8 tools/extract.py --verify          # verify roundtrip and full byte coverage without writing

All text uses 16-bit LE glyph indices matching data/LC12.bin and data/lt12.bin (0x0000..0x0dd7).
Opcode lengths match OV9_0's switch table at 0x02075e88 (see docs/re/text-and-encoding.md).
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import ndspy.codeCompression
import ndspy.rom

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import archive
import tbl

ROM_PATH = ROOT / "rom" / "Really Really! - ReaRea DS (Japan).nds"
TBL_PATH = ROOT / "tbl" / "jp.tbl"
SCRIPT_DIR = ROOT / "script"

ARM9_BASE = 0x02000000
MAX_GLYPH = 0x0DD7
SC_BODY_BASE = 0x880

# Verified OV9_0 bytecode opcode lengths in 16-bit words (including opcode word itself).
# Variable-length opcodes handled explicitly: 0xff2b, 0xffde (0xffff-terminated), 0xfff0 (line record).
SC_OP_WORDS: dict[int, int] = {
    0xFF26: 5,
    0xFF27: 5,
    0xFF28: 3,
    0xFF29: 6,
    0xFF2A: 3,
    0xFF2C: 4,
    0xFF2D: 2,
    0xFF2E: 7,
    0xFF2F: 2,
    0xFF5F: 3,
    0xFF62: 2,
    0xFF63: 2,
    0xFF65: 3,
    0xFF66: 3,
    0xFF67: 2,
    0xFF70: 2,
    0xFF71: 2,
    0xFF73: 2,
    0xFF7B: 3,
    0xFF7D: 3,
    0xFF7F: 2,
    0xFFB4: 1,
    0xFFB5: 2,
    0xFFBC: 3,
    0xFFBE: 3,
    0xFFC0: 4,
    0xFFC1: 3,
    0xFFC8: 4,
    0xFFDA: 1,
    0xFFDB: 2,
    0xFFEC: 2,
    0xFFED: 1,
    0xFFEE: 1,
    0xFFEF: 2,
    0xFFF4: 2,
    0xFFF5: 2,
    0xFFF6: 2,
    0xFFF7: 2,
    0xFFF8: 2,
    0xFFF9: 2,
    0xFFFB: 1,
    0xFFFC: 1,
    0xFFFD: 1,
    0xFFFE: 1,
    0xFFFF: 1,
}

# Verified visually against data/lt12.bin and checked in sc.bin / overlay context.
CUSTOM_GLYPHS: dict[int, str] = {
    0x0D80: "\u2500",  # ─ full-width joining dash (distinct from 0x001c ― U+2015)
    0x0D81: "丼", 0x0D82: "佇", 0x0D83: "俯", 0x0D84: "凛", 0x0D85: "几",
    0x0D86: "刹", 0x0D87: "咎", 0x0D88: "呟", 0x0D89: "咄", 0x0D8A: "咤",
    0x0D8B: "唸", 0x0D8C: "嗚", 0x0D8D: "嗟", 0x0D8E: "嘲", 0x0D8F: "噪",
    0x0D90: "囁", 0x0D91: "奢", 0x0D92: "嬌", 0x0D93: "巫", 0x0D94: "彷",
    0x0D95: "彿", 0x0D96: "惧", 0x0D97: "悸", 0x0D98: "慄", 0x0D99: "憫",
    0x0D9A: "憮", 0x0D9B: "拗", 0x0D9C: "拉", 0x0D9D: "揉", 0x0D9E: "晰",
    0x0D9F: "梳", 0x0DA0: "鬱", 0x0DA1: "毯", 0x0DA2: "淹", 0x0DA3: "滲",
    0x0DA4: "炒", 0x0DA5: "炸", 0x0DA6: "焉", 0x0DA7: "煌", 0x0DA8: "熾",
    0x0DA9: "爛", 0x0DAA: "璧", 0x0DAB: "痍", 0x0DAC: "眩", 0x0DAD: "眸",
    0x0DAE: "睨", 0x0DAF: "祟", 0x0DB0: "稟", 0x0DB1: "絆", 0x0DB2: "絨",
    0x0DB3: "綺", 0x0DB4: "緘", 0x0DB5: "緻", 0x0DB6: "羞", 0x0DB7: "翔",
    0x0DB8: "翳", 0x0DB9: "腑", 0x0DBA: "腱", 0x0DBB: "芻", 0x0DBC: "苺",
    0x0DBD: "茹", 0x0DBE: "薔", 0x0DBF: "薇", 0x0DC0: "蜃", 0x0DC1: "蠢",
    0x0DC2: "褪", 0x0DC3: "訝", 0x0DC4: "誅", 0x0DC5: "贄", 0x0DC6: "贅",
    0x0DC7: "贖", 0x0DC8: "蹂", 0x0DC9: "躇", 0x0DCA: "躊", 0x0DCB: "躙",
    0x0DCC: "辣", 0x0DCD: "逅", 0x0DCE: "逡", 0x0DCF: "迸", 0x0DD0: "邂",
    0x0DD1: "遽", 0x0DD2: "闊", 0x0DD3: "雉", 0x0DD4: "頷", 0x0DD5: "騙",
    0x0DD6: "凜", 0x0DD7: "穢",
}

CTRL_ENTRIES: list[tuple[int, str]] = [
    (0xFFFB, "{wait}"),
    (0xFFFD, "{choice}"),
    (0xFFFE, "{nl}"),
    (0xFFFF, "{end}"),
]


@dataclass(frozen=True)
class ExeTableSpec:
    binary: str    # "ARM9" or "OV9_0" etc.
    name: str
    box: str
    ptr_va: int
    count: int


EXE_TABLES: tuple[ExeTableSpec, ...] = (
    ExeTableSpec("ARM9", "system", "system", 0x02064670, 28),
    ExeTableSpec("ARM9", "profiles_bio", "profile_bio", 0x02064A68, 30),
    ExeTableSpec("ARM9", "chapters_desc", "chapter_desc", 0x02064B2C, 26),
    ExeTableSpec("OV9_0", "voice_prompts", "voice_prompt", 0x020A59A8, 5),
    ExeTableSpec("OV9_1", "keywords", "slot_title", 0x020AB998, 243),   # scene titles in the save/load slots
    ExeTableSpec("OV9_3", "omake_profiles", "omake_profile", 0x02096CAC, 57),
    ExeTableSpec("OV9_4", "mg_result_a", "mg_result", 0x0209E960, 3),
    ExeTableSpec("OV9_4", "mg_cheer_dash", "mg_cheer_dash",0x0209E9CC, 70),
    ExeTableSpec("OV9_4", "mg_result_b", "mg_result", 0x0209EB04, 3),
    ExeTableSpec("OV9_4", "mg_cheer_cook", "mg_cheer_cook",0x0209EB68, 20),
    ExeTableSpec("OV9_4", "mg_result_c", "mg_result", 0x0209EBD8, 3),
    ExeTableSpec("OV9_4", "mg_result_d", "mg_result", 0x0209EC60, 3),
    ExeTableSpec("OV9_4", "mg_prize_ui", "mg_prize_ui", 0x0209ECB8, 3),
    ExeTableSpec("OV9_4", "mg_prize_desc", "mg_prize_desc", 0x0209ED04, 312),
)

def exe_box(spec: ExeTableSpec, i: int) -> str:
    """Layout (row of docs/boxes.tsv) of one table entry: some tables mix strings that are drawn in different boxes."""
    if spec.name == "system" and i == 18:
        return "system_yesno"               # yes/no line, cursor at fixed positions
    if spec.name == "system" and i in (10, 11, 14, 15, 21, 22, 23):
        return "system_x6"                  # the dialog code (0x02005998) starts these 6 px further right
    if spec.name == "mg_prize_ui":
        return ("mg_prize_desc", "mg_prize_confirm", "mg_prize_list")[i]
    if spec.name == "mg_prize_desc":        # 104 prizes: description, title bar, shop list row
        return ("mg_prize_desc", "mg_prize_title", "mg_prize_list")[i // 104]
    return spec.box


EXE_NOTES: dict[tuple[str, str, int], str] = {
    ("ARM9", "profiles_bio", 29): "debug/unused (reads: if this displays, that is a bug)",
}

SC_BLOCK_NOTES: dict[int, str] = {
    28: "voice_not_exist header (voiced-off story block)",
    31: "voice_not_exist header (voiced-off story block)",
    192: "voice_not_exist header (voiced-off story block)",
    238: "dev test block (テスト)",
    239: "dev test block (テスト), voice_not_exist header",
}

JSON_NL = "\\n"  # literal 2-char \n matching tools/batches.py NEWLINE


def build_glyph_map() -> dict[int, str]:
    """Return exact mapping 0x0000..0x0dd7 -> Unicode char (3,544 unique glyphs)."""
    gmap: dict[int, str] = {}
    idx = 0
    for row in list(range(1, 8)) + list(range(16, 48)):
        for col in range(1, 95):
            if row == 2 and col == 94:
                continue  # ◯ omitted in LC12.bin / lt12.bin
            try:
                gmap[idx] = bytes([0xA0 + row, 0xA0 + col]).decode("euc-jp")
                idx += 1
            except UnicodeDecodeError:
                pass
    assert idx == 0x0D80, f"expected 0x0d80 base glyphs, got {idx:#x}"
    gmap.update(CUSTOM_GLYPHS)
    assert len(gmap) == MAX_GLYPH + 1
    assert len(set(gmap.values())) == len(gmap), "duplicate Unicode values in glyph map"
    return gmap


def format_jp_tbl() -> str:
    """Format tbl/jp.tbl using 16-bit little-endian hex keys for tools/tbl.py."""
    gmap = build_glyph_map()
    lines = [
        "# Really? Really! ReaRea DS (BRRJ) Japanese glyph table",
        "# 16-bit little-endian indices matching data/LC12.bin and data/lt12.bin (max_glyphs = 0x0dd8).",
        "# 0x0000..0x0d7f: JIS X 0208 Rows 1-7 + Level 1 (Row 2 col 94 omitted).",
        "# 0x0d80..0x0dd7: custom / Level 2 kanji (verified visually and in script context).",
    ]
    for gid in range(MAX_GLYPH + 1):
        key = struct.pack("<H", gid).hex().upper()
        lines.append(f"{key}={gmap[gid]}")
    lines.append("# Control codes")
    for code, name in CTRL_ENTRIES:
        key = struct.pack("<H", code).hex().upper()
        lines.append(f"{key}={name}")
    return "\n".join(lines) + "\n"


def load_table(path: Path = TBL_PATH) -> tbl.Table:
    return tbl.Table.load(path)


def decode_slice(table: tbl.Table, raw: bytes) -> str:
    """Decode raw 16-bit LE glyph bytes (no terminator) to script JSON text ({nl} -> \\n)."""
    if len(raw) % 2:
        raise ValueError(f"odd raw byte length: {len(raw)}")
    text, used = table.decode(raw, 0, length=len(raw))
    assert used == len(raw)
    return text.replace("{nl}", JSON_NL)


def encode_slice(table: tbl.Table, text: str) -> bytes:
    """Encode script JSON text (\\n -> {nl}) back to exact raw 16-bit LE glyph bytes."""
    return table.encode(text.replace(JSON_NL, "{nl}"))


def check_sc_coverage(arm9_dec: bytes, sc_blob: bytes) -> dict[str, int]:
    """Walk all 240 sc.bin blocks from header/bytecode table and assert 100% body byte coverage."""
    spec = archive.ARCHIVES["data/sc.bin"]
    raw_entries = archive.unpack_archive(arm9_dec, sc_blob, spec)
    stats = {
        "blocks": len(raw_entries),
        "body_bytes": 0,
        "covered_bytes": 0,
        "line_ptrs_total": 0,
        "line_ptrs_seen": 0,
        "sub_ptrs_total": 0,
        "sub_ptrs_seen": 0,
        "unhandled": 0,
        "extra_lines": 0,
    }
    for bi, raw in enumerate(raw_entries):
        dec = archive.lz10_decompress(raw)
        t_off, lc, sub_off, ns = struct.unpack_from("<4I", dec, 0x80)
        line_ptrs = set(struct.unpack_from(f"<{lc}I", dec, 0x90)) if lc else set()
        stats["line_ptrs_total"] += len(line_ptrs)
        sub_ptrs: set[int] = set()
        if ns:
            sp = 0x80 + sub_off
            for si in range(ns):
                vals = struct.unpack_from("<8I", dec, sp + si * 0x20)
                for v in vals[1:]:
                    if v:
                        sub_ptrs.add(v)
        stats["sub_ptrs_total"] += len(sub_ptrs)

        body = dec[SC_BODY_BASE:]
        if len(body) % 2:
            raise ValueError(f"sc[{bi}]: odd body length {len(body)}")
        stats["body_bytes"] += len(body)
        words = struct.unpack_from(f"<{len(body) // 2}H", body, 0)
        h0 = struct.unpack_from("<I", body, 0)[0]
        if h0 % 4 or h0 > len(body):
            raise ValueError(f"sc[{bi}]: bad label table size {h0:#x}")
        pos = h0 // 2
        stats["covered_bytes"] += h0

        while pos < len(words):
            bo = pos * 2
            if bo in sub_ptrs:
                stats["sub_ptrs_seen"] += 1
                p = pos
                while p < len(words) and words[p] != 0xFFFF:
                    p += 1
                if p + 3 > len(words):
                    raise ValueError(f"sc[{bi}]@{bo:#x}: truncated choice entry")
                p += 3  # 0xffff + u32 target
                stats["covered_bytes"] += (p - pos) * 2
                pos = p
                continue
            w = words[pos]
            if w == 0xFFF0:
                if bo in line_ptrs:
                    stats["line_ptrs_seen"] += 1
                else:
                    stats["extra_lines"] += 1
                p = pos + 2
                while p < len(words) and words[p] != 0xFFFF:
                    if words[p] >= 0xFF00:
                        raise ValueError(f"sc[{bi}]@{p*2:#x}: opcode {words[p]:#x} inside speaker")
                    p += 1
                if p >= len(words):
                    raise ValueError(f"sc[{bi}]@{bo:#x}: unterminated speaker")
                p += 1
                while p < len(words) and words[p] not in (0xFFFB, 0xFFFD):
                    if words[p] >= 0xFF00 and words[p] != 0xFFFE:
                        raise ValueError(f"sc[{bi}]@{p*2:#x}: opcode {words[p]:#x} inside line text")
                    p += 1
                if p >= len(words):
                    raise ValueError(f"sc[{bi}]@{bo:#x}: unterminated line")
                p += 1
                stats["covered_bytes"] += (p - pos) * 2
                pos = p
            elif w in (0xFF2B, 0xFFDE):
                p = pos + 1
                while p < len(words) and words[p] != 0xFFFF:
                    p += 1
                if p >= len(words):
                    raise ValueError(f"sc[{bi}]@{bo:#x}: unterminated {w:#x}")
                p += 1
                stats["covered_bytes"] += (p - pos) * 2
                pos = p
            elif w in SC_OP_WORDS:
                n_w = SC_OP_WORDS[w]
                if pos + n_w > len(words):
                    raise ValueError(f"sc[{bi}]@{bo:#x}: truncated {w:#x}")
                stats["covered_bytes"] += n_w * 2
                pos += n_w
            else:
                stats["unhandled"] += 1
                pos += 1
    return stats


def extract_sc_bin(arm9_dec: bytes, sc_blob: bytes, table: tbl.Table) -> tuple[dict[int, dict], dict]:
    """Extract all sc.bin blocks (lines + choices) and deduplicated speakers."""
    spec = archive.ARCHIVES["data/sc.bin"]
    raw_entries = archive.unpack_archive(arm9_dec, sc_blob, spec)
    blocks: dict[int, dict] = {}
    speaker_counts: Counter[str] = Counter()

    for bi, raw in enumerate(raw_entries):
        dec = archive.lz10_decompress(raw)
        t_off, lc, sub_off, ns = struct.unpack_from("<4I", dec, 0x80)
        if lc == 0 and ns == 0:
            continue
        entries: list[dict] = []
        ptrs = struct.unpack_from(f"<{lc}I", dec, 0x90) if lc else ()
        for li, rel in enumerate(ptrs):
            off = SC_BODY_BASE + rel
            op, line_id = struct.unpack_from("<HH", dec, off)
            if op != 0xFFF0:
                raise ValueError(f"sc[{bi}][{li}]@{rel:#x}: expected 0xfff0, got {op:#x}")
            p = off + 4
            spk_start = p
            while struct.unpack_from("<H", dec, p)[0] != 0xFFFF:
                p += 2
            spk_raw = dec[spk_start:p]
            p += 2  # skip 0xffff
            txt_start = p
            while True:
                w = struct.unpack_from("<H", dec, p)[0]
                if w in (0xFFFB, 0xFFFD):
                    term = w
                    break
                p += 2
            txt_raw = dec[txt_start:p]

            spk_jp = decode_slice(table, spk_raw)
            txt_jp = decode_slice(table, txt_raw)
            if encode_slice(table, spk_jp) != spk_raw:
                raise ValueError(f"sc[{bi}][{li}]: speaker roundtrip failed")
            if encode_slice(table, txt_jp) != txt_raw:
                raise ValueError(f"sc[{bi}][{li}]: text roundtrip failed")
            if spk_jp:
                speaker_counts[spk_jp] += 1

            entries.append({
                "id": f"sc{bi:03d}_{li:04d}",
                "kind": "line",
                "block": bi,
                "line_idx": li,
                "line_id": line_id,
                "off": f"0x{rel:x}",
                "ptr": f"0x{0x90 + li * 4:x}",
                "speaker": spk_jp,
                "term": f"{term:04x}",
                "box": "dialogue" if spk_jp else "narration",
                "jp": txt_jp,
                "en": "",
                "status": "todo",
            })

        if ns:
            sp = 0x80 + sub_off
            for si in range(ns):
                vals = struct.unpack_from("<8I", dec, sp + si * 0x20)
                line_ref = vals[0]
                for ci, rel in enumerate(vals[1:]):
                    if not rel:
                        continue
                    off = SC_BODY_BASE + rel
                    p = off
                    while struct.unpack_from("<H", dec, p)[0] != 0xFFFF:
                        p += 2
                    ch_raw = dec[off:p]
                    ch_jp = decode_slice(table, ch_raw)
                    if encode_slice(table, ch_jp) != ch_raw:
                        raise ValueError(f"sc[{bi}] sub[{si}][{ci}]: choice roundtrip failed")
                    target_raw = struct.unpack_from("<I", dec, p + 2)[0]
                    entries.append({
                        "id": f"sc{bi:03d}_ch{si:02d}_{ci}",
                        "kind": "choice",
                        "block": bi,
                        "sub_idx": si,
                        "choice_idx": ci,
                        "line_ref": line_ref,
                        "target": f"0x{target_raw:x}",
                        "off": f"0x{rel:x}",
                        "ptr": f"0x{sp + si * 0x20 + 4 + ci * 4:x}",
                        "speaker": "",
                        "box": "choice",
                        "jp": ch_jp,
                        "en": "",
                        "status": "todo",
                    })

        meta: dict = {
            "source": "data/sc.bin",
            "block": bi,
            "line_count": lc,
            "sub_count": ns,
            "decompressed_size": len(dec),
            "voice_not_exist": b"voice_not_exist" in dec[:0x80],
        }
        if bi in SC_BLOCK_NOTES:
            meta["notes"] = SC_BLOCK_NOTES[bi]
        blocks[bi] = {"meta": meta, "entries": entries}

    # Sort speakers by frequency desc, then codepoint for deterministic IDs
    spk_entries = []
    for si, (jp, cnt) in enumerate(sorted(speaker_counts.items(), key=lambda kv: (-kv[1], kv[0]))):
        spk_entries.append({
            "id": f"spk_{si:03d}",
            "speaker": jp,
            "box": "speaker",
            "count": cnt,
            "jp": jp,
            "en": "",
            "status": "todo",
        })
    speakers_doc = {
        "meta": {"source": "data/sc.bin", "kind": "speakers", "count": len(spk_entries)},
        "entries": spk_entries,
    }
    return blocks, speakers_doc


def get_exe_binaries(rom: ndspy.rom.NintendoDSRom, arm9_dec: bytes) -> dict[str, tuple[int, bytes]]:
    bins: dict[str, tuple[int, bytes]] = {"ARM9": (ARM9_BASE, arm9_dec)}
    ovs = rom.loadArm9Overlays()
    for oid, ov in sorted(ovs.items()):
        dec = bytes(ndspy.codeCompression.decompress(rom.files[ov.fileID]))
        bins[f"OV9_{oid}"] = (ov.ramAddress, dec)
    return bins


def extract_exe_tables(rom: ndspy.rom.NintendoDSRom, arm9_dec: bytes, table: tbl.Table) -> dict[str, dict]:
    """Extract all verified 16-bit glyph pointer tables from ARM9 and overlays."""
    bins = get_exe_binaries(rom, arm9_dec)
    by_bin: dict[str, list[dict]] = {}
    meta_tables: dict[str, list[dict]] = {}

    for spec in EXE_TABLES:
        base_va, data = bins[spec.binary]
        by_bin.setdefault(spec.binary, [])
        meta_tables.setdefault(spec.binary, []).append({
            "name": spec.name,
            "box": spec.box,
            "ptr_va": f"0x{spec.ptr_va:08x}",
            "count": spec.count,
        })
        for i in range(spec.count):
            slot_va = spec.ptr_va + i * 4
            str_va = struct.unpack_from("<I", data, slot_va - base_va)[0]
            off = str_va - base_va
            p = off
            while struct.unpack_from("<H", data, p)[0] != 0xFFFF:
                p += 2
            raw = data[off:p]
            jp = decode_slice(table, raw)
            if encode_slice(table, jp) != raw:
                raise ValueError(f"{spec.binary}.{spec.name}[{i}]@{str_va:#x}: roundtrip failed")
            entry: dict = {
                "id": f"{spec.name}_{i:03d}",
                "table": spec.name,
                "index": i,
                "ptr": f"0x{slot_va:08x}",
                "addr": f"0x{str_va:08x}",
                "speaker": "",
                "box": exe_box(spec, i),
                "jp": jp,
                "en": "",
                "status": "todo",
            }
            note = EXE_NOTES.get((spec.binary, spec.name, i))
            if note:
                entry["notes"] = note
            by_bin[spec.binary].append(entry)

    out: dict[str, dict] = {}
    for bname, entries in by_bin.items():
        out[bname] = {
            "meta": {"source": bname, "tables": meta_tables[bname], "count": len(entries)},
            "entries": entries,
        }
    return out


def _write_json(path: Path, doc: dict, *, force: bool) -> bool:
    if path.exists() and not force:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return True


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write-tbl", action="store_true", help="write tbl/jp.tbl")
    ap.add_argument("--force", action="store_true", help="overwrite existing script/*.json files")
    ap.add_argument("--verify", action="store_true", help="verify coverage and roundtrip without writing")
    args = ap.parse_args(argv)

    if args.write_tbl:
        TBL_PATH.parent.mkdir(parents=True, exist_ok=True)
        TBL_PATH.write_text(format_jp_tbl(), encoding="utf-8", newline="\n")
        print(f"wrote {TBL_PATH.relative_to(ROOT).as_posix()} ({MAX_GLYPH + 1} glyphs + {len(CTRL_ENTRIES)} controls)")
        if not args.verify and not args.force:
            return 0

    table = load_table(TBL_PATH)
    rom = ndspy.rom.NintendoDSRom.fromFile(str(ROM_PATH))
    arm9_dec = bytes(ndspy.codeCompression.decompress(rom.arm9))
    sc_blob = bytes(rom.getFileByName("data/sc.bin"))

    cov = check_sc_coverage(arm9_dec, sc_blob)
    if (cov["body_bytes"] != cov["covered_bytes"] or cov["unhandled"] or cov["extra_lines"]
            or cov["line_ptrs_seen"] != cov["line_ptrs_total"]
            or cov["sub_ptrs_seen"] != cov["sub_ptrs_total"]):
        sys.exit(f"sc.bin coverage failed: {cov}")

    blocks, speakers_doc = extract_sc_bin(arm9_dec, sc_blob, table)
    exe_docs = extract_exe_tables(rom, arm9_dec, table)

    n_lines = sum(1 for b in blocks.values() for e in b["entries"] if e["kind"] == "line")
    n_choices = sum(1 for b in blocks.values() for e in b["entries"] if e["kind"] == "choice")
    n_exe = sum(len(d["entries"]) for d in exe_docs.values())
    print(f"verified: sc.bin {cov['covered_bytes']}/{cov['body_bytes']} B, "
          f"{len(blocks)} blocks, {n_lines} lines, {n_choices} choices, "
          f"{speakers_doc['meta']['count']} speakers, {n_exe} exe entries across {len(EXE_TABLES)} tables")

    if args.verify:
        return 0

    written = skipped = 0
    for bi, doc in sorted(blocks.items()):
        if _write_json(SCRIPT_DIR / "sc" / f"sc_{bi:03d}.json", doc, force=args.force):
            written += 1
        else:
            skipped += 1
    if _write_json(SCRIPT_DIR / "speakers.json", speakers_doc, force=args.force):
        written += 1
    else:
        skipped += 1
    for bname, doc in sorted(exe_docs.items()):
        stem = bname.lower().replace("ov9_", "ov")
        if _write_json(SCRIPT_DIR / "exe" / f"{stem}.json", doc, force=args.force):
            written += 1
        else:
            skipped += 1
    print(f"dump complete: {written} written, {skipped} skipped (pass --force to overwrite)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
