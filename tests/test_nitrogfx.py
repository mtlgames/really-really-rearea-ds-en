"""nitrogfx.py: writing back the pictures it reads changes nothing."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import gfx_survey  # noqa: E402
import nitrogfx  # noqa: E402

PT = "data/pt.bin"


@pytest.mark.parametrize("i", [1, 95, 152, 155])
def test_screen_roundtrip(i):
    e = gfx_survey.entry(PT, i)
    t = nitrogfx.Tiles(e)
    px = t.screen()
    t.set_screen(0 * px)
    assert bytes(t.entry) != e
    t.set_screen(px)
    assert bytes(t.entry) == e


@pytest.mark.parametrize("i", [153, 156, 166, 296, 307, 314, 319, 320])
def test_cells_roundtrip(i):
    e = gfx_survey.entry(PT, i)
    t = nitrogfx.Tiles(e)
    for objs in t.cells():
        if objs and not any(a is not b and abs(a.x - b.x) < max(a.w, b.w) and abs(a.y - b.y) < max(a.h, b.h)
                            for a in objs for b in objs):
            t.set_cell(objs, t.cell(objs)[0])
    assert bytes(t.entry) == e
