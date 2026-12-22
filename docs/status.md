# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 6. Translate, not started (5, Engine spike and marker build, passed 2026-12-22). Last build: English text
  engine with the Japanese script; it passes the smoke run and looks like the original.
- **Done:** phases 0 to 5.
  - Phase 5, engine and marker build. Notes: [font-and-renderer.md](re/font-and-renderer.md).
    - Proportional English in every text box (about 36 letters per dialogue row, 7 rows). No abbreviations needed.
    - `tools/build.py` puts `script/*.json` into the game: it wraps, centres, moves script offsets and finds room for longer
      strings. A string with an empty `en` stays Japanese. A line that doesn't fit stops the build with its id.
    - `tools/build.py --marker` replaces every string by `[id] ...`; `--lines FILE.tsv` sets single strings.
    - [boxes.tsv](boxes.tsv): 19 boxes measured in the game, each with a shot in `docs/boxes/`. Every script entry names
      its box in its `box` field.
    - `tools/marker_check.py` (25 s): width gate, marker ROM through all 19 warp scenes, 19 box shots against
      `docs/boxes/`. After an intended change of engine, font or box: look at the sheet it leaves in
      `work/qa/marker_check/boxes/`, then run it with `--update`.
    - `tools/shots.py` runs any list of emulator recipes at once; `tools/qa/recipes.tsv` reaches every kind of text box.
  - Phase 4, extraction: `script/sc/` (238 blocks, 16,013 lines, 9 choices), `script/speakers.json` (83), `script/exe/`
    (806 strings, 14 tables). Notes: [text-and-encoding.md](re/text-and-encoding.md).
  - Phase 3, identity build and archive codecs: [rom-and-archives.md](re/rom-and-archives.md).
  - Phase 2, debug tool: `tools/debug/` (warps, string viewer, save editor), checked by `tools/debug_check.py`.
  - Phase 1, recon: [docs/re/](re/README.md).
- **Next:** phase 6. Copy the skill's `batches.py` into `tools/`, write the briefs, split the script into batches, translate,
  review, story pass; redraw the graphics text beside it. What the text has to respect:
  - A line break is `\n` in the JSON. Leave dialogue unbroken: the build wraps it. Break by hand only for effect.
  - Dialogue: 216 px a row, 7 rows, the 7th only 200 px. `tools/entext.py` `width()` and `wrap()` measure text exactly.
  - Letters: ASCII and `“ ” ‘ ’ — … é ♪ ★ ☆ ♥ × ° →`. Any other character must be in `tbl/jp.tbl` and draws 16 px wide.
  - `system` strings are centred by the build, so drop the Japanese leading spaces. `system_018` must be two words
    (`Yes No`). `mg_prize_ui_001` is two question rows, then `Yes`, then `No`.
  - `mg_prize_desc`: 104 prizes x 3: description (its 5th row is the coin price), title, list name (156 px).
  - `keywords_NNN` are the scene titles in the save slots, not keywords. The keyword texts are `profiles_bio_NNN`.
  - `mg_result_a` to `_d` are four copies of the same three strings: translate them alike.
  - `voice_prompts` are read aloud into the microphone, and the game listens for Japanese (`data/dic/`). Decide in phase 6
    how to show them (romaji plus meaning fits: 2 rows of 216 px).
  - A script block may grow to 0xc000 bytes. The marker text, 2.3 times the Japanese length, fits every block.
- **Open bugs:** none.
- **Not checked yet:** a real microphone cheer or voice prompt (their boxes were opened by the debug tool), the result box
  of the puzzle and spot-the-difference games (same code and position as the two that were shot), real hardware.
- **Waiting on the user:** nothing.
