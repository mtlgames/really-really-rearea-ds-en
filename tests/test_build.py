"""Identity build tests: unedited ROM, archives, LZ10/BLZ codecs, and ITCM checksums.

Skipped without the dump (rom/ is gitignored)."""
import sys
from pathlib import Path

import ndspy.codeCompression
import ndspy.rom
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))  # first: PyPI has a "build" package too
import archive
import banner
import build
import check_rom
import ndsrom

pytestmark = pytest.mark.skipif(not build.ROM.is_file(), reason="needs the dump in rom/")


@pytest.fixture(scope="module")
def orig_rom():
    orig = build.ROM.read_bytes()
    rom = ndspy.rom.NintendoDSRom(orig)
    arm9_dec = bytes(ndspy.codeCompression.decompress(rom.arm9))
    return orig, rom, arm9_dec


def test_dump_is_the_supported_one():
    check_rom.check()


def test_unedited_rom_saves_identical(orig_rom):
    orig, _, _ = orig_rom
    assert ndsrom.save(ndspy.rom.NintendoDSRom(orig), orig) == orig


def test_banner_gets_the_english_title(orig_rom):
    _, rom, _ = orig_rom
    old = bytes(rom.iconBanner)
    new = banner.english(old)
    assert set(banner.titles(old)) == {"really?really!\nリアリアDS\n(c)KADOKAWA"}
    assert banner.titles(new) == [banner.TITLE] * 6
    assert new[0x20:banner.TITLES] == old[0x20:banner.TITLES]
    assert int.from_bytes(new[2:4], "little") == banner.crc16(new[0x20:banner.END])
    with pytest.raises(ValueError):
        banner.english(new[:2] + b"\0\0" + new[4:])


def test_whole_file_and_archive_checksums(orig_rom):
    _, rom, arm9_dec = orig_rom
    for name in archive.WHOLE_FILE_SIGNED:
        data = bytes(rom.getFileByName(name))
        assert archive.verify_checksum(data), f"whole-file checksum mismatch: {name}"
    for name, spec in archive.ARCHIVES.items():
        entries = archive.unpack_archive(arm9_dec, bytes(rom.getFileByName(name)), spec)
        assert len(entries) == spec.count
        for i in range(spec.entry_signed_from, spec.count):
            assert archive.verify_checksum(entries[i]), f"entry checksum mismatch: {name}[{i}]"


def test_sc_bin_identity_repack(orig_rom):
    _, rom, arm9_dec = orig_rom
    spec = archive.ARCHIVES["data/sc.bin"]
    orig_blob = bytes(rom.getFileByName(spec.name))
    orig_table = arm9_dec[spec.table_va - archive.ARM9_BASE : spec.table_va - archive.ARM9_BASE + spec.count * 8]
    entries = archive.unpack_archive(arm9_dec, orig_blob, spec)
    rebuilt_entries = [archive.repack_entry_lz10(e, signed=True, align=spec.align) for e in entries]
    rebuilt_blob, rebuilt_table = archive.pack_archive(rebuilt_entries, spec)
    assert rebuilt_table == orig_table
    assert rebuilt_blob == orig_blob


def test_pr_bin_identity_repack(orig_rom):
    _, rom, arm9_dec = orig_rom
    spec = archive.ARCHIVES["data/pr.bin"]
    orig_blob = bytes(rom.getFileByName(spec.name))
    orig_table = arm9_dec[spec.table_va - archive.ARM9_BASE : spec.table_va - archive.ARM9_BASE + spec.count * 8]
    entries = archive.unpack_archive(arm9_dec, orig_blob, spec)
    rebuilt_entries = []
    for i, e in enumerate(entries):
        if (e[0] & 0xF0) == 0x10:
            rebuilt_entries.append(archive.repack_entry_lz10(e, signed=(i >= spec.entry_signed_from), align=0x200))
        else:
            rebuilt_entries.append(e)
    rebuilt_blob, rebuilt_table = archive.pack_archive(rebuilt_entries, spec)
    assert rebuilt_table == orig_table
    assert rebuilt_blob == orig_blob


def test_pt_bk_sp_identity_samples(orig_rom):
    _, rom, arm9_dec = orig_rom
    for name in ("data/pt.bin", "data/bk.bin", "data/sp.bin"):
        spec = archive.ARCHIVES[name]
        orig_blob = bytes(rom.getFileByName(name))
        orig_table = arm9_dec[spec.table_va - archive.ARM9_BASE : spec.table_va - archive.ARM9_BASE + spec.count * 8]
        entries = archive.unpack_archive(arm9_dec, orig_blob, spec)
        rebuilt_blob, rebuilt_table = archive.pack_archive(entries, spec)
        assert rebuilt_table == orig_table
        assert rebuilt_blob == orig_blob
        # Verify byte-exact LZ10 roundtrip across sampled entries (including edge sizes)
        sample = sorted(set(list(range(0, min(spec.count, 100), 10)) + list(range(100, spec.count, 100))))
        for i in sample:
            e = entries[i]
            if (e[0] & 0xF0) == 0x10:
                assert archive.repack_entry_lz10(e, signed=True, align=spec.align) == e, f"{name}[{i}]"


def test_arm9_and_overlay_blz_roundtrip(orig_rom):
    _, rom, arm9_dec = orig_rom
    arm9_re = ndspy.codeCompression.compress(arm9_dec, isArm9=True)
    assert arm9_re == rom.arm9

    ovs = rom.loadArm9Overlays()
    assert len(ovs) == 9
    for oid, ov in sorted(ovs.items()):
        raw = rom.files[ov.fileID]
        dec = ndspy.codeCompression.decompress(raw)
        re = ndspy.codeCompression.compress(dec, isArm9=False)
        assert ndspy.codeCompression.decompress(re) == dec, f"OV9_{oid} BLZ decode mismatch"
        assert len(re) == len(raw), f"OV9_{oid} BLZ size mismatch"
