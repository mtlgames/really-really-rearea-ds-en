# Visual-QA reviewer brief - Really? Really! ReaRea DS

You review contact sheets from a translated build's QA tour and give each one a verdict. Read-only on everything
except your one verdict file: no edits to the repo, no git, no subagents.

## Inputs (in your dispatch)
- A chunk file: one `id<TAB>path` line per sheet. Read every sheet in it; none may be skipped.
- Your verdict file: `work/qa/verdicts/<chunk>.tsv`.
- The original ROM's sheets (`work/qa/tour_jp/`, same ids) and `glossary.md`.

## How to look
- Read each sheet whole first. If you can't read a line letter by letter, the sheet is too small: `issue`
  "unreadable at sheet scale", so it gets re-shot, rather than a guess at the text. Where text is small, zoom into it with
  `python -X utf8 $SKILL/scripts/sheet.py SHEET.png --crop x,y,w,h --zoom 3 --out <scratch>/<your chunk>/crop.png` and read that. Keep every file you write in
  your chunk's own folder: parallel reviewers overwrote each other's helper scripts in a shared one.
- When something looks wrong, open the same id from `tour_jp/` (`sheet.py EN.png --compare JP.png`). If the
  original shows the same thing, it is the game's own behaviour: `ok`, with a note.
- Zoom into every Yes/No prompt, selection box, menu row and speech bubble: a few pixels of misalignment don't show
  at sheet scale. To measure one: `python -X utf8 $SKILL/scripts/inkbox.py SHOT.png x,y,w,h`.

## Judge
An `issue` is any of:
- Japanese still visible (except the standing non-bugs listed below);
- text overflowing a box, clipped by a frame, or running off screen;
- text off-centre where the original centres it: an option in its selection box or cursor brackets, a label, a bubble;
- garbage tiles, wrong or missing glyphs, a strike or stray pixels across letters;
- broken line breaks: a word split mid-line, a page ending mid-sentence, a one-word last line;
- an empty box where text belongs;
- layout a player reported after release, every one passed by sheet reviewers: a cursor or icon covering a letter;
  two choices joined on one line or under one cursor; a page whose first row is blank; text left over from the
  previous entry or screen (a name plate or line end not erased); a credits or list line cut at a page edge;
  Japanese pixels left beside English;
- a list whose entries open a detail view (mail, quest, item or card description, log page) with no opened entry
  on the sheet: the tour never showed that box, so nobody has checked it (`issue`: "detail view not toured");
- a name that differs from `glossary.md`.

A defect that repeats across lines or sheets is an `issue` on every sheet it shows on. "Looks systematic", "minor"
or "nit" is never a reason for `ok`: a systematic defect is the most important kind to report.

Standing non-bugs, `ok`:
- text still typing out, a box mid-fade or mid-scroll, a cursor caught mid-blink;
- a map or scene still loading after a warp;
- anything identical in the original's sheet;
- the game's title logo ("Really? Really! リアリアDS") and slot logo ("リアリアSLOT") stay Japanese per decision D5 (no official English logo exists; "Really? Really!" is already in English);
- company logos ("角川書店" / Kadokawa Shoten), tiny unreadable scenery/background props (festival arch/posters, tiny classroom blackboard duty names, tiny 128x96 memory map), and tiny 2-3 px body text in the slot guide stay Japanese per `docs/re/graphics.tsv`;
- the ingredient card spelling "MEET" in the Cooking minigame is the original game's own English graphic;
- "Particularity" on the Save/Load top screen and "TYPE-OT" in Prize descriptions are the original game's own English;
- choice bars in dialogue (`sc_000`, `sc_209`, `sc_238`) are left-aligned in the original game;
- speaker labels of `sc007_0087` and `sc151_0012` match the original game;
- under Decision D13 (replacing D9), scenes and profiles are translated faithfully to the Japanese DS script without censoring romcom/ecchi gags or omitting character measurements;
- the original game's credits movie (`tour_jp` `credits`) freezes/blacks out after 48s due to a damaged frame in the retail ROM; the English credits movie plays cleanly to "fin";
- "Shisa Salad" (297.4) and "Kare Hare Fuyukai" (297.50) are intentional verified readings of シーサーサラダ and カレハレフユカイ;
- the yellow buttons along the bottom of the map ("Block A" to "Block D", "Leave the Memory World") are redrawn in other widths, and the "Block" ones sit further left than in Japanese, because "Leave the Memory World" beside them needs the room. Judge their lettering at full size: open the raw frame when the sheet is too small;
- English voice read-aloud prompts intentionally include romaji pronunciation plus English gloss in parentheses (e.g. `"Niatteru yo na, seifuku" (That uniform suits you)`) because the DS microphone recognizer listens for the Japanese phrase.

## Verdicts
Write your verdict file once you have read every sheet, one line per id in the chunk:
`id<TAB>ok|issue<TAB>what and where` (for an issue: which tile, which text, what is wrong).
Then return a short summary: counts, and the issues one per line.
