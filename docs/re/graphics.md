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
| `data/pr.bin`, `data/sp.bin` | | window frames and icons; standing characters. No Japanese lettering |
| `data/*.mods` | op, st0, ed_0 | Mobiclip movies, 256x192, 15 fps (ffmpeg decodes them; it can't encode them) |

## Tools

- `tools/nitrogfx.py` reads and writes screens and cells; `tools/nitrocell.py` gives cells new OBJ lists and more tiles;
  `tools/gfx_flat.py` reads and writes cuts and `bk` pictures.
- `tools/nitromap.py` reads and writes pictures shown through a tile map; `tools/credits.py` redraws the ending credits.
- `gfx.redraw(gfx.all_rows())` returns entry -> new decompressed bytes (`bk` entries at 10000+): what the build inserts.
- `tools/gfx.py` redraws the lettering from `gfx/<group>.tsv` (`render` shows original above English). How to work with it:
  [../graphics-brief.md](../graphics-brief.md).

## Things that bite

- **Read small lettering from the pixels, not from a contact sheet.** The phase 6 review took 297.4 for シーザーサラダ and
  297.50 for カレハレユカイ. Zoomed, they are シーサーサラダ (its サ is the サ of サムシング, 297.39; ダ in the same picture shows
  what a dakuten looks like) and カレハレフユカイ. "Shisa Salad" and "Kare Hare Fuyukai" are right.
- A highlighted copy of a label is usually a second cell with the same tiles and another palette: name it with `+TWIN`.
- Cells share tiles in unexpected places (the start list's 2/3/4日目から share 日目から). The tool reports it.
- The palette of bank 165 in `PALETTE_OF` still looks wrong; it only matters for previews.
- **Widened banks need room in video memory.** `wide=` adds tiles, and the game loads some banks at fixed offsets behind each
  other, so a grown bank can be overwritten. Known case: overlay 4 loads 297 right behind 296. At `0x0207D094` change
  `mov r3,#0xD500` to `mov r3,#0xED00` (`ed 3c a0 e3`): tested, holds while 296 stays under 0xAD00 bytes. Banks that grew
  (old -> new bytes), each to be looked at in the game: 168 4780 -> 5B00, 170 3300 -> 4700, 176 4400 -> 5E80,
  296 9500 -> AC80, 297 8F00 -> B700, 299 B200 -> BC00, 300 9780 -> A580, 301 D480 -> E080, 302 11580 -> 13380,
  305 2900 -> 2A80, 307 5800 -> 7180, 309 6380 -> 7080, 310 4280 -> 4900, 319 2700 -> 3280, 320 8200 -> FE80 (hex; the
  banner banks 303-306 grew a little too).
- Some screens are drawn through a tile map (`tools/nitromap.py`): 113 and 114 over the tiles of 112, 152 over its own. A
  redraw changes the map entry and the sheet entry: put both back.
- The movies need a Mobiclip encoder to change. Only `ed_0.mods` (the credits) is worth it. `tools/credits.py render` writes
  the English frames, lossless, to `work/movies/ed_0_en.mkv` (2412 frames, 15 fps); encoding them is the open job.
