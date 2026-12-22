# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 8. QA in the emulator: not started (7, Insert, fit, check, passed 2026-12-22). `tools/build.py` builds the whole
  translation: script, engine, redrawn pictures and the English credits movie.
- **Done:** phases 0 to 7.
  - Phase 7, insertion. `python -X utf8 tools/insert_check.py` proves it: it builds, compares the finished ROM with the dump
    (only the listed files, code ranges and archive entries differ) and runs `check.py`, `translate_check.py`, `marker_check.py`.
    - Pictures: `tools/pictures.py` draws `gfx/*.tsv` into the archives and stops when a sprite bank outgrows its room in video
      memory. Patches in overlays 3 and 4 made room for the bigger banks: [re/graphics.md](re/graphics.md), "Room in video memory".
    - The pause menu buttons exist twice in the game; both are English. `tools/gfx_copies.py` finds no other copies.
    - Credits: `tools/credits.py` makes the English movie with our own encoder, [re/movies.md](re/movies.md). The original game
      freezes 48 seconds into its credits in the emulator, because the movie is damaged in the released ROM. The English one
      plays to the end.
    - Seen in the game: `tools/shots.py build/rearea_en.nds OUT --recipes tools/qa/pictures.tsv` (27 screens), all town and
      school map labels, the five memory cards, the credits to "fin".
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
- **Next:** phase 8. Tour every scene, then visual QA verdicts by the review agent. Start with the pictures under "Not checked yet".
- **For phase 8:** compare the event pictures with the D9 scenes they stand behind (blocks 000, 011, 020-021, 038-040, 046-056,
  062, 075, 113, 134). sc211_0056-58 may be choice labels. The speaker labels of sc007_0087 and sc151_0012 are the original's.
  The ingredient card "MEET" is the original's spelling. `system_018`: the Japanese has wide gaps between Yes and No, the
  English one space; look at it in the game. The phase 6 review misread
  two dish pictures (297.4, 297.50): "Shisa Salad" and "Kare Hare Fuyukai" are right, see re/graphics.md.
- **Open bugs:** none.
- **Not checked yet:** these redrawn pictures in the game: slot machine quiz (320), bonus lamp (113, 311.26), guide (149-151),
  saving notice (152), demo cut-ins (763-917) and 351; cheering banners (223-228); cooking coach (235), success and failure
  (238.29-30, 338, 382), the longest dish names (296, 297); "Touch the differences!"; Zone leaves (28, 175); help pages
  (`bk` 435-439); blackboard (`bk` 307-309); the title menu's Options, Extras and Minigames; day cards (173, 174); most keyword
  pages. Also a real microphone cheer or voice prompt (their boxes were opened by the debug tool), the result box of the puzzle and spot-the-difference games (same code and position as
  the two that were shot), real hardware.
- **Waiting on the user:** nothing blocks. Good to know: decision D9 was made by the agent, not by you: lines that sexualise the
  school-age cast are harmless comedy in this version. The list is in adapted-lines.md.
