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
- `tools/gfx.py` redraws the lettering from `gfx/<group>.tsv` (`render` shows original above English). How to work with it:
  [../graphics-brief.md](../graphics-brief.md).

## Things that bite

- A highlighted copy of a label is usually a second cell with the same tiles and another palette: name it with `+TWIN`.
- Cells share tiles in unexpected places (the start list's 2/3/4日目から share 日目から). The tool reports it.
- Two palettes in `PALETTE_OF` still look wrong (165, 296/297); it only matters for previews of those banks.
- The movies need a Mobiclip encoder to change. Only `ed_0.mods` (the credits) is worth it; `gfx/credits.tsv` has the text.
