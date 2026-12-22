# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 4. Extract, not started (3, Identity build, passed 2026-12-22). Last build: no edits, identical to the dump.
- **Done:** Phase 0 (Setup), Phase 1 (Research and recon), Phase 2 (Debug tool), and Phase 3 (Identity build).
  - Phase 3 identity build (`tools/archive.py`, `tests/test_build.py`):
    - Discovered and verified the ITCM `0x01ff8000` file/entry checksum (called via ARM9 `0x020014dc` on archive
      reads, font loads, and overlay loads; failure returns `-1`). Verified on all 5 whole files (`sc.bin`, `pr.bin`,
      `LC12.bin`, `lt12.bin`, `ipl.bin`) and all 2,413 signed entries (`sc` 240/240, `pr[7..13]` 7/7, `pt` 1,315/1,315,
      `bk` 445/445, `sp` 406/406), with exact padding rule `((len + 0x10) + 0x1ff) & ~0x1ff`.
    - Implemented exact Nintendo `MI_CompressLZ` LZ10 codec (`disp >= 2`, earliest longest match) and archive
      unpack/repack in [archive.py](../tools/archive.py).
    - Verified via `python -X utf8 -m pytest -q tests/test_build.py` (7/7 passed: ROM save byte-identical, checksums,
      `sc.bin` 240/240 and `pr.bin` 14/14 byte-identical LZ10 repack, `pt`/`bk`/`sp` repack + sampled LZ10, ARM9/OV9
      BLZ roundtrip). See [rom-and-archives.md](re/rom-and-archives.md).
  - Phase 2 debug tool (`tools/debug/`):
    - [warp.lua](../tools/debug/warp.lua) + [scenes.tsv](../tools/debug/scenes.tsv): 19 cold-boot warp scenes covering
      `title`, `proceed`, `sc_000..sc_238` (incl. choices & dev test block `238`), `pause_menu`, `backlog`, `options`,
      `save_menu`, `load_menu`, `omake`, `memories`, `minigame`, `credits`.
    - [string_viewer.lua](../tools/debug/string_viewer.lua): steps through any `sc.bin` block's `0xfff0` lines inside
      the real dialogue box at full JIT speed by writing `AppAdventure` PC (`0x020a64ec + 4`).
    - [save.py](../tools/debug/save.py) + [save_layout.md](../tools/debug/save_layout.md): verified `.dsv` layout and
      ITCM checksum (`0x01ff8060`). Game-written `work/saves/base.dsv` and edited `work/saves/test_unlocked.dsv`
      (gitignored) both load cleanly in-game.
    - [app-and-save.md](re/app-and-save.md): ARM9 15-slot app table, `AppAdventure` runtime, save checksum.
    - Verified via `python -X utf8 tools/debug_check.py` (20/20 ok: 19 scenes + 1 edited save).
  - Phase 1 RE remains in [docs/re/](re/README.md).
- **Next:** Phase 4: extract `sc.bin`, ARM9, and OV9 strings to `script/` with `tbl/jp.tbl` and full roundtrip + range
  coverage tests (check the 3 extra blocks containing `voice_not_exist` and the `sc[238]` `テスト` block; verify inline
  control code argument counts). Note: every modified archive entry, font file, and whole-signed archive (`sc.bin`,
  `pr.bin`) must be re-signed with `tools/archive.py` `sign_block()` (ITCM `0x01ff8000` checksum).
- **Open bugs:** none.
- **Waiting on the user:** nothing.
