# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 2. Debug tool, not started (1, Research and recon, passed 2026-12-22). Last build: no edits, identical to the dump.
- **Done:** Phase 0 (Setup) and Phase 1 (Research and recon). No public fan patch exists for *ReaRea DS* (`BRRJ`);
  official MangaGamer/Funimation character names seeded in `glossary.md`. Full RE documented in `docs/re/`:
  - [rom-and-archives.md](re/rom-and-archives.md): NDS header (`BRRJ`, CRC `0x8a6e`), BLZ-compressed ARM9 (`0x45540` ->
    `0x658f8`), 9 overlays, 28 NitroFS files, all 5 ARM9 archive `(offset, size)` tables (`0x020649d0`), 64.65 MiB tail pad.
  - [text-and-encoding.md](re/text-and-encoding.md): 16-bit LE JIS glyph indices (`0x0000..0x0d7f` = Rows 1–7 + Level 1
    minus Row 2 col 94, `0x0d80..0x0dd6` = 87 custom kanji); `data/sc.bin` = 237 active LZ10 script blocks + 3 dummy
    `voice_not_exist` blocks (26, 180, 239), 16,010 lines (`0xfff0`..`0xfffb`/`0xfffd`), bytecode always starts at `0x880`;
    embedded glyph-string tables in ARM9 (28 strings), OV9_0 (5), OV9_1 (~208), OV9_3 (profiles), OV9_4 (~369).
  - [font-and-renderer.md](re/font-and-renderer.md): `LC12.bin` (12×12 2bpp), `lt12.bin` (16×16 2bpp, 3,552 glyphs),
    `ipl.bin` (12×12 2bpp + DS icons); shared ARM9 font renderer vtable `0x02045994` (`0x02005280` glyph, `0x020052e0`
    string, `max_glyphs=3544` at `0x020052dc`, size presets at `0x02045980`).
  - [graphics.md](re/graphics.md): surveyed all 149 `pt.bin[0..152]` 256×192 screens, `pt[153]` title menu sprite buttons
    (`シナリオで遊ぶ`/`オプションを設定`/`おまけを見る`/`ミニゲームで遊ぶ`), and runtime pause menu buttons
    (`セーブ`/`ロード`/`オプション`/`キーワード`/`タイトル`/`閉じる`). `pt[154..320]`, `bk.bin`, and `*.mods` flagged for
    sweep in Phase 5/6.
- **Next:** Phase 2: build a debug tool / Lua warp script (`tools/debug/scenes.tsv` + `warp.lua`) to jump directly to any
  `sc.bin` block/line, menu, omake, minigame, Really! Zone, or credits from cold boot, plus a string viewer, verified with
  `scene_states.py regen`. Note `tools/ndsrom.py` and `sc.bin` unpacking will feed straight into Phase 3 (identity build)
  and Phase 4 (extract).
- **Open bugs:** none.
- **Waiting on the user:** nothing.
