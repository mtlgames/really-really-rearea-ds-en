"""The build with no edits gives back the dump, byte for byte. Skipped without the dump (rom/ is gitignored)."""
import sys
from pathlib import Path

import ndspy.rom
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))  # first: PyPI has a "build" package too
import build
import check_rom
import ndsrom

pytestmark = pytest.mark.skipif(not build.ROM.is_file(), reason="needs the dump in rom/")


def test_dump_is_the_supported_one():
    check_rom.check()


def test_unedited_rom_saves_identical():
    orig = build.ROM.read_bytes()
    assert ndsrom.save(ndspy.rom.NintendoDSRom(orig), orig) == orig
