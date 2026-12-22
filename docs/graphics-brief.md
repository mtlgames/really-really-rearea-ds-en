# Graphics brief - Really? Really! ReaRea DS

You redraw one group of Japanese labels in English. You don't paint pixels: you write `gfx/<group>.tsv`, one row per label, and
`tools/gfx.py` draws it into the game's own cells and palettes. Work only on the group named in your dispatch. No subagents, no git.

## Inputs
- `docs/re/graphics.tsv`: the rows whose last column is your group are your work, all of them.
- `python -X utf8 tools/gfx.py` (no arguments): the format and every style key. Read it first.
- `gfx/menus.tsv` and `tools/gfx_styles.py`: a finished group and its styles.
- `work/gfx/jp/`: the originals as PNG (`pt_NNN.png`, `pt_NNN_cCC.png`, `cut_NNNN.png`, `bk_NNN.png`). Make a zoomed sheet of your
  originals with a small Pillow script in your scratch folder before you start; small lettering can't be read at 1x.
- `glossary.md`: names and terms are binding. A label that also exists as text (scene titles, keywords, dishes, places) must read
  the same: grep the Japanese in `script/exe/*.json` and `script/sc/*.json` and use its `en`.

## Method
1. `python -X utf8 tools/gfx.py info 307.6 bk437 ...` gives size, OBJs and colours. Take fill and outline from the original lettering.
2. Pick the erase that leaves no trace: `clear` for lettering that stands alone, `rowX` / `rowX@CELL` / `cellC` for plates, a flat
   colour, or `ink=` for lettering on a pattern.
3. Define your group's styles at the top of your TSV: `%name<TAB>base;key=value;..` (base = a style of gfx_styles.py or an earlier `%`
   line). Don't edit files in `tools/`.
4. `python -X utf8 tools/gfx.py render <group>` until it reports nothing. Then look at every `work/gfx/cmp_<group>_N.png` it names,
   with your image-reading tool, and fix what you see. Repeat until each label passes the list below.

## Every label
- English full words, no abbreviations. Too long: smaller `size` (not below 8), a narrower `minx` (not below 0.55), two lines with `|`,
  or `wide=` for plate labels. If nothing helps, pick a shorter faithful wording and report it.
- One look per class: all labels of a list share font, size, colours and baseline, also when some would fit bigger.
- Same weight, colours and position as the original (centred stays centred). Readable at 1x: check the small ones there.
- Nothing left of the Japanese, no halo, no letter cut off, no stray pixels, no damaged plate edge or picture.
- Selected and unselected copies agree.

## Report (reply with only this)
Rows done, sheets to look at, then any lines `TERM: jp -> en` (names you had to choose), `PROBLEM: target - what`, `TOOL: what the
tool could not do`.
