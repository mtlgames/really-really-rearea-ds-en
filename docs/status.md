# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 3. Identity build, not started (2, Debug tool, passed 2026-12-22). Last build: no edits, identical to the dump.
- **Done:** Phase 0 (Setup), Phase 1 (Research and recon), and Phase 2 (Debug tool).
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
- **Next:** Phase 3: identity build test (`tools/build.py` already calls `ndsrom.save(rom, orig)`; add `tests/test_build.py`
  asserting byte-identical output and set Phase 3 `check`/`passes`), then Phase 4 (extract `sc.bin`, ARM9, OV9 strings;
  check the 3 extra blocks containing `voice_not_exist` and the `sc[238]` `テスト` block).
- **Open bugs:** none.
- **Waiting on the user:** nothing.
