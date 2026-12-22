# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 5. Engine spike and marker build, not started (4, Extract, passed 2026-12-22). Last build: no edits, identical to the dump.
- **Done:** Phase 0 (Setup), Phase 1 (Research and recon), Phase 2 (Debug tool), Phase 3 (Identity build), and Phase 4 (Extract).
  - Phase 4 extraction (`tbl/jp.tbl`, `tools/extract.py`, `tests/test_extract.py`, `script/`):
    - Built `tbl/jp.tbl` (3,544 unique 16-bit LE glyphs `0x0000..0x0dd7` + 4 controls; zero duplicates, zero roundtrip
      escapes). Verified all 88 custom/L2 glyphs (`0x0d80..0x0dd7`) visually against `lt12.bin` and in script/overlay
      context (caught and fixed `0x0d88=呟`, `0x0daf=祟`, `0x0dc5=贄`, `0x0dc6=贅`, `0x0dcb=躙`, `0x0dcc=辣`, `0x0dcd=逅`,
      `0x0dce=逡`, `0x0dcf=迸`, `0x0dd0=邂`, `0x0dd1=遽`, `0x0dd7=穢`; `0x0d80=─` U+2500 distinct from `0x001c=―`).
    - Disassembled OV9_0's script VM switch table at `0x02075e88` (`0xff26..0xffff`) and verified exact byte lengths of
      all 49 used opcodes across all 240 `sc.bin` blocks: **1,390,304 / 1,390,304** body bytes covered, `0` unhandled,
      `0` extra lines, `16,013 / 16,013` `line_ptrs`, `9 / 9` `sub_ptrs`.
    - Clarified `voice_not_exist` (header placeholder in 6 blocks): only `sc[26]` and `sc[180]` are empty 0-line
      dummies; `sc[28]`, `sc[31]`, `sc[192]` are voiced-off story blocks; `sc[238]`/`sc[239]` are dev test blocks.
    - Extracted **238** `script/sc/sc_NNN.json` files (16,013 lines + 9 choices), `script/speakers.json` (83 unique
      non-empty speakers), and **5** `script/exe/*.json` files covering **14** executable pointer tables / **806**
      entries (ARM9 3 tables/84, OV9_0 5, OV9_1 243, OV9_3 57, OV9_4 8 tables/417). Swept ARM9 and OV9_0..8 for missed
      unpointed strings: 0 found.
    - Verified via `python -X utf8 -m pytest -q tests/test_extract.py` (5/5 passed). Updated
      [text-and-encoding.md](re/text-and-encoding.md).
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
- **Next:** Phase 5: engine spike (VWF hook on ARM9 `0x020052e0` / `0x02005280`, verify `0x02045980` preset byte
  order, verify whether `0x880` is hardcoded in OV9_0 before growing script blocks) and marker build + `boxes.py`
  width gate across every box group (`dialogue`, `narration`, `speaker`, `choice`, `system`, `profile_bio`,
  `chapter_desc`, `voice_prompt`, `keyword`, `omake_profile`, `mg_result`, `mg_cheer`, `mg_prize_ui`, `mg_prize_desc`).
  Remember every modified archive entry, font file, and whole-signed archive (`sc.bin`, `pr.bin`) must be re-signed
  with `tools/archive.py` `sign_block()` (ITCM `0x01ff8000` checksum), and `script/exe/ov4.json` has 4 separate
  copies of `mg_result` in OV9_4.
- **Open bugs:** none.
- **Waiting on the user:** nothing.
