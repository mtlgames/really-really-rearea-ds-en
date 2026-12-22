# Graphics text

The list of every picture with Japanese lettering, and what happens to it: [graphics.tsv](graphics.tsv). Complete since 2026-12-22:
every picture of the game was looked at (`tools/gfx_survey.py` dumps them, `sheets` makes contact sheets).

## Where the pictures are

| Archive | Entries | Format |
|---|---|---|
| `data/pt.bin` | 0..152 | `NCB` screens, 256x192, 8 bits per pixel, own palette |
| | 153..313 | `NCB` sprite banks: `RECN` cells, `RNAN`, `RGCN` tiles; tile numbers count in 128-byte steps. Their palettes are entries 1189..1314, stored in the same order (`PALETTE_OF` in `tools/gfx_survey.py`) |
| | 314..320 | sprite banks with their own palette; some are linear (each OBJ row by row, not in 8x8 tiles) |
| | 321..1188 | cuts: 256 colours, then 8-bit rows, 128 px wide (350: 256 px). Colour 0 = transparent. 513..1188 are the frames of the slot game's demo movie |
| `data/bk.bin` | 0..444 | 256x192 textures, DS 4x4 compression. 0x400 zero bytes, u32 count 3, then the offsets of colours, block words (mode, colour offset), 2-bit pixels |
| `data/pr.bin` | 0..13 | window frames and icons, always in memory. `pr[2]` cells 6-11 are a second copy of the pause menu buttons (`pt[166]` cells 32-37). `pr[0..2]` hold their tiles twice: section slot 3 in 8x8 tiles, slot 4 row by row |
| `data/sp.bin` | 0..317 | standing characters. No Japanese lettering |
| | 318..405 | notices that slide in over the story, drawn as textures: Rin pointing (318-321), failure and Success! (322, 323), Really Zone (324), New KeyWord (325-353), New Memories (354-405, two per memory: closed card, open card). Format: `tools/gfx_sp.py`. The archive loader's log doesn't show them: they are read by another routine. **Phase 1 missed these**, because it dumped every archive but this one |
| `data/*.mods` | op, st0, ed_0 | Mobiclip movies, 256x192, 15 fps: [movies.md](movies.md) |

## Tools

- `tools/nitrogfx.py` reads and writes screens and cells; `tools/nitrocell.py` gives cells new OBJ lists and more tiles;
  `tools/gfx_flat.py` reads and writes cuts and `bk` pictures.
- `tools/nitromap.py` reads and writes pictures shown through a tile map; `tools/credits.py` redraws the ending credits.
- `gfx.redraw(gfx.all_rows())` returns entry -> new decompressed bytes (`bk` entries at 10000+). `tools/pictures.py` does this
  in six processes, checks the room, compresses, signs and packs for `build.py`; the result is cached in `build/cache/`.
- `tools/gfx_copies.py` looks for a second copy of redrawn lettering elsewhere in the game (only `pr[2]` has one, handled).
- In the game: `tools/shots.py build/rearea_en.nds OUT --recipes tools/qa/pictures.tsv`, then `tools/half_sheet.py OUT [--top]`.
  `tools/debug/sprite_log.lua` logs which bank is loaded where.
- `tools/gfx.py` redraws the lettering from `gfx/<group>.tsv` (`render` shows original above English). How to work with it:
  [../graphics-brief.md](../graphics-brief.md).

## Things that bite

- **Read small lettering from the pixels, not from a contact sheet.** The phase 6 review took 297.4 for シーザーサラダ and
  297.50 for カレハレユカイ. Zoomed, they are シーサーサラダ (its サ is the サ of サムシング, 297.39; ダ in the same picture shows
  what a dakuten looks like) and カレハレフユカイ. "Shisa Salad" and "Kare Hare Fuyukai" are right.
- A highlighted copy of a label is usually a second cell with the same tiles and another palette: name it with `+TWIN`.
- Cells share tiles in unexpected places (the start list's 2/3/4日目から share 日目から). The tool reports it.
- The palette of bank 165 in `PALETTE_OF` still looks wrong; it only matters for previews.
- **Widened banks need room in video memory:** see the next section. The build stops when a bank outgrows it.
- Small text on a transparent OBJ gets uneven stems, because a pixel there is solid or absent ("Hallway" read "Halfway"). When
  the label always lies on a plate of one colour, `on=RRGGBB` blends the edges with it.
- Some screens are drawn through a tile map (`tools/nitromap.py`): 113 and 114 over the tiles of 112, 152 over its own. A
  redraw changes the map entry and the sheet entry: put both back.

## Room in video memory

Each engine has 0x20000 bytes for sprite tiles. The loader `0x02003C48(obj, archive, entry, main offset or -1, .., sub offset or
-1)` puts a bank at a fixed offset, so a bank may grow until the next one starts. `engine.BANK_ROOM` holds the limits. All hex:

| Banks | Where | Notes |
|---|---|---|
| 168 | sub 1480 | alone |
| 169, 170 | sub 14000, 1B400 | 170 ends at 1FB00 now: full |
| 177, 176 | sub 1480, 10780 | |
| 299-302, 303-306 | sub 1480, main 1480 | tables `0x020463EC`, `0x02046400` |
| 308, then 307 / 309 / 310 | sub 1480, 8D80 | table `0x02046414` |
| 295, 296, 297 | main 1480, 4000, D500 -> **ED00** | overlay 4; patched at `0x0207D094` |
| 311 / 312 | sub 18200 / 10000 | overlay 4 (`312` alone on stage select: `0x10000` room) |
| 314-320 | textures, taken from the top while running | the size is a constant in the code: 319 2700 -> **3280** (`0x020772C0`, overlay 3), 320 8200 -> **FF00** (`0x02094D20`, overlay 4) |

Every entry is unpacked into one buffer of 0x20000 bytes (pointer at `0x02068760`).
