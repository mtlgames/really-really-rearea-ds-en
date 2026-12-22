"""Extraction, table roundtrip, and full sc.bin / executable coverage tests."""
import json
import struct
import sys
from collections import Counter
from pathlib import Path

import ndspy.codeCompression
import ndspy.rom
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))  # first: PyPI has a "build" package too

import archive
import build
import extract


@pytest.fixture(scope="module")
def jp_table():
    assert extract.TBL_PATH.is_file(), "missing tbl/jp.tbl"
    return extract.load_table(extract.TBL_PATH)


@pytest.fixture(scope="module")
def orig_rom():
    if not build.ROM.is_file():
        pytest.skip("needs the dump in rom/")
    rom = ndspy.rom.NintendoDSRom.fromFile(str(build.ROM))
    arm9_dec = bytes(ndspy.codeCompression.decompress(rom.arm9))
    return rom, arm9_dec


def test_jp_tbl_complete_and_unique(jp_table):
    # All 3,544 glyphs (0x0000..0x0dd7) + 4 control codes, zero duplicate Unicode values
    assert len(jp_table.dec) == extract.MAX_GLYPH + 1
    assert len(jp_table.enc) == extract.MAX_GLYPH + 1
    assert len(jp_table.ctrl) == len(extract.CTRL_ENTRIES)
    for gid in range(extract.MAX_GLYPH + 1):
        raw = struct.pack("<H", gid)
        text, used = jp_table.decode(raw, 0, length=2)
        assert used == 2
        assert "[" not in text, f"unexpected escape for glyph {gid:#x}: {text!r}"
        assert jp_table.encode(text) == raw, f"roundtrip failed for glyph {gid:#x}"
    # Spot-check key characters (including verified custom L2 kanji)
    for gid, ch in [
        (0x0000, "\u3000"), (0x0035, "「"), (0x0036, "」"),
        (0x0091, "¶"), (0x0092, "０"), (0x00D0, "ぁ"), (0x0123, "ァ"),
        (0x01EB, "亜"), (0x0D7F, "腕"), (0x0D80, "\u2500"),
        (0x0D88, "呟"), (0x0DAA, "璧"), (0x0DAF, "祟"), (0x0DB0, "稟"),
        (0x0DC5, "贄"), (0x0DC6, "贅"), (0x0DCB, "躙"), (0x0DCC, "辣"),
        (0x0DCD, "逅"), (0x0DCE, "逡"), (0x0DCF, "迸"), (0x0DD0, "邂"),
        (0x0DD1, "遽"), (0x0DD6, "凜"), (0x0DD7, "穢"),
    ]:
        assert jp_table.decode(struct.pack("<H", gid), 0, length=2)[0] == ch


def test_sc_bin_full_coverage(orig_rom):
    rom, arm9_dec = orig_rom
    sc_blob = bytes(rom.getFileByName("data/sc.bin"))
    cov = extract.check_sc_coverage(arm9_dec, sc_blob)
    assert cov["blocks"] == 240
    assert cov["body_bytes"] == cov["covered_bytes"]
    assert cov["unhandled"] == 0
    assert cov["extra_lines"] == 0
    assert cov["line_ptrs_seen"] == cov["line_ptrs_total"] == 16013
    assert cov["sub_ptrs_seen"] == cov["sub_ptrs_total"] == 9


def test_sc_script_roundtrip_and_counts(orig_rom, jp_table):
    rom, arm9_dec = orig_rom
    sc_blob = bytes(rom.getFileByName("data/sc.bin"))
    spec = archive.ARCHIVES["data/sc.bin"]
    raw_entries = archive.unpack_archive(arm9_dec, sc_blob, spec)

    sc_files = sorted((extract.SCRIPT_DIR / "sc").glob("sc_*.json"))
    assert len(sc_files) == 238  # 240 minus empty dummy blocks sc[26] and sc[180]

    total_lines = 0
    total_choices = 0
    spk_counts: Counter[str] = Counter()

    for path in sc_files:
        raw_text = path.read_text(encoding="utf-8")
        assert "\r" not in raw_text, f"CRLF in {path}"
        doc = json.loads(raw_text)
        bi = doc["meta"]["block"]
        dec = archive.lz10_decompress(raw_entries[bi])
        seen_ids = set()
        for e in doc["entries"]:
            assert e["id"] not in seen_ids, f"dup id {e['id']} in {path}"
            seen_ids.add(e["id"])
            off = extract.SC_BODY_BASE + int(e["off"], 16)
            ptr_off = int(e["ptr"], 16)
            assert struct.unpack_from("<I", dec, ptr_off)[0] == int(e["off"], 16)
            if e["kind"] == "line":
                total_lines += 1
                op, line_id = struct.unpack_from("<HH", dec, off)
                assert op == 0xFFF0 and line_id == e["line_id"]
                p = off + 4
                spk_start = p
                while struct.unpack_from("<H", dec, p)[0] != 0xFFFF:
                    p += 2
                assert extract.encode_slice(jp_table, e["speaker"]) == dec[spk_start:p]
                assert extract.decode_slice(jp_table, dec[spk_start:p]) == e["speaker"]
                if e["speaker"]:
                    spk_counts[e["speaker"]] += 1
                p += 2
                txt_start = p
                term = int(e["term"], 16)
                while struct.unpack_from("<H", dec, p)[0] != term:
                    p += 2
                assert extract.encode_slice(jp_table, e["jp"]) == dec[txt_start:p]
                assert extract.decode_slice(jp_table, dec[txt_start:p]) == e["jp"]
            elif e["kind"] == "choice":
                total_choices += 1
                p = off
                while struct.unpack_from("<H", dec, p)[0] != 0xFFFF:
                    p += 2
                assert extract.encode_slice(jp_table, e["jp"]) == dec[off:p]
                assert extract.decode_slice(jp_table, dec[off:p]) == e["jp"]
            else:
                pytest.fail(f"unknown kind {e['kind']}")

    assert total_lines == 16013
    assert total_choices == 9

    spk_doc = json.loads((extract.SCRIPT_DIR / "speakers.json").read_text(encoding="utf-8"))
    assert len(spk_doc["entries"]) == len(spk_counts)
    assert {e["jp"]: e["count"] for e in spk_doc["entries"]} == dict(spk_counts)


def test_exe_tables_roundtrip_and_coverage(orig_rom, jp_table):
    rom, arm9_dec = orig_rom
    bins = extract.get_exe_binaries(rom, arm9_dec)

    by_bin_expected = {}
    for spec in extract.EXE_TABLES:
        by_bin_expected.setdefault(spec.binary, []).append(spec)

    for bname, specs in sorted(by_bin_expected.items()):
        stem = bname.lower().replace("ov9_", "ov")
        path = extract.SCRIPT_DIR / "exe" / f"{stem}.json"
        assert path.is_file(), f"missing {path}"
        raw_text = path.read_text(encoding="utf-8")
        assert "\r" not in raw_text, f"CRLF in {path}"
        doc = json.loads(raw_text)
        base_va, data = bins[bname]

        expected_total = sum(s.count for s in specs)
        assert len(doc["entries"]) == expected_total
        seen_ids = set()
        counts = Counter()
        for e in doc["entries"]:
            assert e["id"] not in seen_ids
            seen_ids.add(e["id"])
            counts[e["table"]] += 1
            slot_va = int(e["ptr"], 16)
            str_va = int(e["addr"], 16)
            assert struct.unpack_from("<I", data, slot_va - base_va)[0] == str_va
            off = str_va - base_va
            p = off
            while struct.unpack_from("<H", data, p)[0] != 0xFFFF:
                p += 2
            raw = data[off:p]
            assert extract.decode_slice(jp_table, raw) == e["jp"]
            assert extract.encode_slice(jp_table, e["jp"]) == raw
        for s in specs:
            assert counts[s.name] == s.count


def test_script_files_lf_and_no_clobber_guard():
    res = extract.main([])
    assert res == 0
    # Verify non-empty leading blank preserved in ARM9 system[0]
    arm9_doc = json.loads((extract.SCRIPT_DIR / "exe" / "arm9.json").read_text(encoding="utf-8"))
    assert arm9_doc["entries"][0]["jp"].startswith("\u3000\u3000")
