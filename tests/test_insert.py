"""insert.py, entext.py, marker.py: script blocks keep their structure when text grows, and boxes reject what won't fit."""
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import archive  # noqa: E402
import build  # noqa: E402
import engine  # noqa: E402
import entext  # noqa: E402
import extract  # noqa: E402
import insert  # noqa: E402
import marker  # noqa: E402

NL = extract.JSON_NL
BOX = {"px": 100, "rows": 3, "last": 60, "cell": 16, "centre": None, "columns": None}


@pytest.fixture(scope="module")
def blocks():
    rom = build.ndspy.rom.NintendoDSRom(build.ROM.read_bytes())
    arm9 = next(bytes(s.data) for s in rom.loadArm9().sections)
    raw = archive.unpack_archive(arm9, rom.getFileByName("data/sc.bin"), insert.SC_SPEC)
    return [archive.lz10_decompress(raw[i]) for i in (0, 1, 53, 209, 238)]


def test_rebuild_without_new_text_is_identical(blocks):
    for dec in blocks:
        assert insert.rebuild_block(dec, {}) == dec


def test_offsets_follow_grown_text(blocks):
    """Every label, line and choice offset still lands on the segment it named before."""
    text = entext.encode("Longer than before, on purpose. " * 3)
    for dec in blocks:
        h0, old = insert.segments(dec)
        new = {s: (None, text) for s, _, kind in old if kind != "op"}
        out = insert.rebuild_block(dec, new)
        h1, segs = insert.segments(out)
        assert h1 == h0 and [k for *_, k in segs] == [k for *_, k in old]
        number = {s: i for i, (s, _, _) in enumerate(old)}
        number_new = {s: i for i, (s, _, _) in enumerate(segs)}
        body, body_new = dec[insert.BODY:], out[insert.BODY:]
        number[len(body)] = number_new[len(body_new)] = "end"
        for i in range(h0 // 4):
            a, b = (struct.unpack_from("<I", x, 4 * i)[0] for x in (body, body_new))
            assert number[a] == number_new[b]
        for (s, e, kind), (s2, e2, _) in zip(old, segs):
            if kind == "op":
                assert body[s:e] == body_new[s2:e2]
        lines = struct.unpack_from("<I", dec, 0x84)[0]
        for i in range(lines):
            a, b = (struct.unpack_from("<I", x, 0x90 + 4 * i)[0] for x in (dec, out))
            assert number[a] == number_new[b]


def test_block_too_big_for_the_buffer(blocks):
    _, segs = insert.segments(blocks[1])
    text = entext.encode("x" * 400)
    with pytest.raises(ValueError, match="buffer"):
        insert.rebuild_block(blocks[1], {s: (None, text) for s, _, kind in segs if kind == "line"})
    assert engine.SCRIPT_BUFFER > 0x8800


def test_encode_pairs_and_pads():
    assert entext.encode("AB") == [0x4241]
    assert entext.encode("ABC") == [0x4241, 0x7F43]
    assert entext.encode("A" + NL + "B") == [0x7F41, entext.NL_WORD, 0x7F42]
    assert all(w < 0xFF00 or w == entext.NL_WORD for w in entext.encode("é♥→~" + NL + "桜"))
    with pytest.raises(ValueError, match="no glyph"):
        entext.encode("ß")


def test_wrap_fits_and_keeps_spaces():
    text = "The quick brown fox  jumps over the lazy dog"
    lines = entext.wrap(text, 100)
    assert " ".join(lines) == text
    assert all(entext.width(line) <= 100 for line in lines)
    assert entext.width(entext.blank(37)) == 37


def test_wrap_keeps_a_title_with_its_name():
    text = "If you'd listen after being told once, Ms. Beni's job would be easier"
    limit = entext.width("If you'd listen after being told once, Ms.")
    lines = entext.wrap(text, limit)
    assert lines[0].endswith("once,") and lines[1].startswith("Ms. Beni's")
    assert " ".join(lines) == text and all(entext.width(line) <= limit for line in lines)


def test_layout_rejects_overflow():
    insert.layout("two short" + NL + "rows", BOX, "t", trailing_nl=False)
    with pytest.raises(ValueError, match="rows in a 3 row box"):
        insert.layout(NL.join("abcd"), BOX, "t", trailing_nl=False)
    with pytest.raises(ValueError, match="px, the box takes 100"):
        insert.layout("W" * 40, BOX, "t", trailing_nl=False)
    with pytest.raises(ValueError, match="row 3 .* takes 60"):
        insert.layout(NL.join(["a", "b", "m" * 13]), BOX, "t", trailing_nl=False)


def test_yes_no_line_is_centred_on_its_columns():
    box = insert.load_boxes()["system_yesno"]
    words = insert.layout("Yes No", box, "t", trailing_nl=False)
    letters = [b for w in words for b in (w & 0xFF, w >> 8)]
    widths = entext._widths()
    x, spans = 0, []
    for b in letters:
        w = widths[b - 0x20]
        if chr(b) in "YesNo":
            spans.append((chr(b), x, x + w))
        x += w
    yes, no = spans[:3], spans[3:]
    for word, centre in ((yes, 60), (no, 126)):
        assert abs((word[0][1] + word[-1][2]) / 2 - centre) <= 1
    with pytest.raises(ValueError, match="needs 2 words"):
        insert.layout("Yes", box, "t", trailing_nl=False)


def test_every_string_has_a_box():
    boxes = insert.load_boxes()
    sc, speakers, exe = insert.load_docs()
    used = {e["box"] for doc in [*sc.values(), *exe.values()] for e in doc["entries"]} | {"speaker"}
    assert used == set(boxes)


def test_marker_box_lines_fill_the_box():
    for group, box in insert.load_boxes().items():
        if box["columns"] or group == "mg_prize_confirm":
            continue
        rows = marker.box_lines("id", box).split(NL)
        assert len(rows) == box["rows"]
        assert [entext.width(r, box["cell"]) for r in rows] == [box["px"]] * (box["rows"] - 1) + [box["last"]]
