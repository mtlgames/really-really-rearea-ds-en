# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 7. Insert, fit, check: not started (6, Translate, passed 2026-12-22). `tools/build.py` builds the ROM with the
  English script; it passes the smoke run and `marker_check.py`. The redrawn graphics are not in the build yet.
- **Done:** phases 0 to 6.
  - Phase 6, translation. `python -X utf8 tools/translate_check.py` proves it.
    - Text: all 16,911 lines in English (`script/`), no lint problems. Every batch went through the review agent, and so did
      every one of the 36 chapters (numbered 03 to 38) as its text stands now: 33 without a Critical or Important finding,
      3 with one finding kept on purpose (`docs/story/rulings.tsv`). The Minors are ruled on in `docs/polish.md`.
    - After any script edit the chapter's verdict is stale. In this order: `batches.py chapters --synopsis docs/synopsis.md`,
      `review.py story stale` (reviews what changed), fix or add a line to `docs/story/rulings.tsv`, `qa_gate.py init
      work/qa/story/manifest.tsv work/qa/story/chapters --glob "*.txt"`, `verdicts.py docs/story/rulings.tsv`,
      `translate_check.py record`. Never write a verdict by hand. `work/` is not in git: a fresh clone reviews all 36.
    - D9 lines (rewritten because the characters are minors): [adapted-lines.md](adapted-lines.md).
    - Graphics text: [re/graphics.tsv](re/graphics.tsv) lists every picture with Japanese; `gfx/<group>.tsv` redraws it,
      `tools/gfx.py render` shows it above the original. Notes: [re/graphics.md](re/graphics.md).
    - Ending credits: `tools/credits.py render` writes the English frames to `work/movies/ed_0_en.mkv`.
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
- **Next:** phase 7.
  1. Insert the graphics in `tools/build.py`: `gfx.redraw(gfx.all_rows())` gives entry -> decompressed bytes for `pt.bin`
     (`bk.bin` pictures at 10000+); compress and repack like the script blocks.
  2. Banks widened with `wide=` are bigger, and the game loads some of them at fixed offsets in video memory. One patch is
     known (overlay 4, `0x0207D094`); the list of grown banks to look at in the game is in re/graphics.md, "Things that bite".
  3. Credits movie: write a Mobiclip encoder (ffmpeg only decodes) for `ed_0.mods`, or decide it can't be done and say so.
  4. `romdiff.py` with allowed ranges, and one check command that runs everything.
- **For phase 8:** compare the event pictures with the D9 scenes they stand behind (blocks 000, 011, 020-021, 038-040, 046-056,
  062, 075, 113, 134). sc211_0056-58 may be choice labels. The speaker labels of sc007_0087 and sc151_0012 are the original's.
  The ingredient card "MEET" is the original's spelling. `system_018`: the Japanese has wide gaps between Yes and No, the
  English one space; look at it in the game. `312.16`, the slot machine's number plate, reads "101 Unit" if the game draws the
  number left of it, as the Japanese suggests: look, then put the word first or choose another. The phase 6 review misread
  two dish pictures (297.4, 297.50): "Shisa Salad" and "Kare Hare Fuyukai" are right, see re/graphics.md.
- **Open bugs:** none.
- **Not checked yet:** any redrawn picture in the game except three dish names; a real microphone cheer or voice prompt (their
  boxes were opened by the debug tool), the result box of the puzzle and spot-the-difference games (same code and position as
  the two that were shot), real hardware.
- **Waiting on the user:** nothing blocks. Good to know: decision D9 was made by the agent, not by you: lines that sexualise the
  school-age cast are harmless comedy in this version. The list is in adapted-lines.md.
