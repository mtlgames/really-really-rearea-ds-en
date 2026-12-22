"""nitrocell.py and gfx_flat.py: what they write reads back, and nothing else moves."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import gfx  # noqa: E402
import gfx_flat  # noqa: E402
import gfx_sp  # noqa: E402
import gfx_survey  # noqa: E402
import nitrocell  # noqa: E402
import nitrogfx  # noqa: E402
import nitromap  # noqa: E402

PT = "data/pt.bin"


def looks(entry: bytes, but=()):
    t = nitrogfx.Tiles(entry)
    return {c: t.cell(objs)[0].tobytes() for c, objs in enumerate(t.cells()) if objs and c not in but}


# a plate label with a twin, a plain label, one whose pieces other labels share, a 256-colour linear bank
@pytest.mark.parametrize("i, cells, text, width", [(307, [6, 27], [0, 1], 104), (170, [25], [0], 56), (170, [4], [0, 1], 72),
                                                   (320, [63], [0, 1], 72)])
def test_widen_leaves_the_other_cells_alone(i, cells, text, width):
    e = gfx_survey.entry(PT, i)
    text = text[:len(nitrogfx.Tiles(e).cells()[cells[0]])]
    old = nitrogfx.Tiles(e).cells()[cells[0]]
    out = nitrocell.widen(e, cells, text, width)
    assert looks(out, cells) == looks(e, cells)
    t = nitrogfx.Tiles(out)
    new = t.cells()[cells[0]]
    parts, left = [], width
    while left > 0:
        parts.append(new[len(parts)])
        left -= parts[-1].w
    assert left == 0 and len({o.tile for o in parts}) == len(parts)
    assert min(o.x for o in parts) + width // 2 == min(old[k].x for k in text) + sum(old[k].w for k in text) // 2
    for n, o in enumerate(parts):   # each part has pixels of its own
        t.write(o.tile * nitrocell.STEP, np.full((16, o.w), n + 1, np.uint8))
    assert looks(bytes(t.entry), cells) == looks(e, cells)
    for n, o in enumerate(parts):
        assert (t.read(o.tile * nitrocell.STEP, o.w, 16) == n + 1).all()


@pytest.mark.parametrize("i", [321, 350, 773])
def test_cut_roundtrip(i):
    e = gfx_survey.entry(PT, i)
    px, _ = gfx_flat.read_cut(i, e)
    assert gfx_flat.write_cut(e, px) == e


def test_all_rows_reads_every_group():
    assert {r.src.split(":")[0] for r in gfx.all_rows()} == {f.name for f in (gfx.ROOT / "gfx").glob("*.tsv")} - {"credits.tsv"}


def test_blackboard_lettering_stays_behind_the_people():
    e = gfx.BK + 307
    old = gfx.flat_picture(e, gfx.load(e)).rgb().astype(int)
    new = gfx.redraw([r for r in gfx.all_rows(["extras"]) if r.entry == e])[e]
    moved = np.abs(gfx.flat_picture(e, new).rgb().astype(int) - old).max(2) > 24
    assert moved[62:78, 34:84].any()            # the English is there
    assert not moved[81:92, 76:83].any()        # dark hair
    assert not moved[82:96, 93:103].any()       # blonde hair
    assert not moved[100:].any()


@pytest.mark.parametrize("n", [322, 323, 325, 353, 354, 405])
def test_notice_unchanged_looks_the_same(n):
    e = gfx.load(gfx.SP + n)
    old = gfx_sp.canvas(e)
    back = gfx_sp.write(e, old)
    assert len(back) <= len(e)
    assert back[:gfx_sp.HEAD] == e[:gfx_sp.HEAD]
    assert (gfx_sp.canvas(back) == old).all()


def test_notice_changes_only_the_blocks_that_changed():
    e = gfx.load(gfx.SP + 325)
    old = gfx_sp.canvas(e)
    new = old.copy()
    new[150:158, 120:180] = (255, 255, 255)
    back = gfx_sp.canvas(gfx_sp.write(e, new))
    assert np.abs(back[150:158, 120:180].astype(int) - 255).max() < 9
    far = np.ones((256, 256), bool)
    far[148:160, 116:184] = False               # the 4x4 blocks around the change may move a little
    assert (back[far] == old[far]).all()


def test_notice_refuses_ink_outside_its_pieces():
    e = gfx.load(gfx.SP + 325)
    new = gfx_sp.canvas(e)
    new[0, 0] = (255, 255, 255)
    with pytest.raises(ValueError):
        gfx_sp.write(e, new)


def test_bk_changes_only_the_blocks_that_changed():
    e = gfx.load(gfx.BK + 437)
    old = gfx.flat_picture(gfx.BK + 437, e).rgb()
    new = old.copy()
    new[80:96, 100:140] = (255, 255, 255)
    back = gfx.flat_picture(gfx.BK + 437, gfx_flat.write_bk(e, old, new)).rgb()
    assert np.abs(back[80:96, 100:140].astype(int) - 255).max() < 9
    back[80:96, 100:140] = old[80:96, 100:140]
    assert (back == old).all()


@pytest.mark.parametrize("i", [114, 152])
def test_map_picture_reads_back_and_other_maps_stay(i):
    sheet = nitromap.SHEET_OF[i]
    old_sheet = gfx.load(sheet)
    entry = old_sheet if i == sheet else gfx.load(i)
    px = nitromap.read(entry, old_sheet)
    maps = [gfx.load(e) for e in (112, 113)] if sheet == 112 else []
    before = [nitromap.read(m, old_sheet) for m in maps]
    px[80:88, 80:120] = px[90, 60]      # wipe some lettering
    new, new_sheet = nitromap.write(i, entry, old_sheet, maps, px)
    assert (nitromap.read(new, new_sheet) == px).all()
    assert len(new) == len(entry) and len(new_sheet) == len(old_sheet)
    for m, b in zip(maps, before):
        assert (nitromap.read(m, new_sheet) == b).all()
