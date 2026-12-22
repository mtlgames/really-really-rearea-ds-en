"""The redrawn pictures on their way into the archives."""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import archive  # noqa: E402
import build  # noqa: E402
import gfx  # noqa: E402
import gfx_survey  # noqa: E402
import nitrogfx  # noqa: E402
import pictures  # noqa: E402

pytestmark = pytest.mark.skipif(not build.ROM.exists(), reason="needs the dump")


def test_pause_buttons_reach_both_tile_sections():
    was = gfx.load(166)
    bank = nitrogfx.Tiles(was)
    for k in range(32, 38):
        cell = bank.cells()[k]
        px = bank.cell(cell)[0].copy()
        bank.set_cell(cell, np.where(px > 0, 5, px))        # any change will do
    resident = archive.lz10_decompress(gfx_survey.raw_entries("data/pr.bin")[2])
    out = pictures.pause_buttons(bytes(bank.entry), was, resident)
    assert len(out) == len(resident) and out != resident
    for slot in (3, 4):
        t = nitrogfx.Tiles(out, slot)
        for k in range(6):
            assert (t.cell(t.cells()[6 + k])[0] == bank.cell(bank.cells()[32 + k])[0]).all()


def test_pause_buttons_need_the_original():
    resident = archive.lz10_decompress(gfx_survey.raw_entries("data/pr.bin")[2])
    changed = pictures.pause_buttons(archive.lz10_decompress(pictures.redrawn()[166]), gfx.load(166), resident)
    with pytest.raises(ValueError, match="is not the button"):
        pictures.pause_buttons(gfx.load(166), gfx.load(166), changed)


def test_banks_that_do_not_fit_are_reported():
    assert pictures.no_room(166, gfx.load(166)) == ""
    assert "buffer" in pictures.no_room(166, bytes(pictures.SCRATCH + 1))
