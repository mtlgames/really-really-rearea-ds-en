# Font and text renderer

## Font Files (**verified**, rendered visually to PNG sheets)
All three fonts store **2bpp LSB-first** bitmaps using only pixel values `0` (transparent) and `1` (ink) — `2` and `3` have count 0 across all three files:
| File | Size | Cell | Bytes/glyph | Glyphs | Use |
|---|---:|---|---:|---:|---|
| `data/LC12.bin` | 128,512 B (`0x1f600`) | 12×12 | 36 | ~3,557 (ends `0x0de4` + 4B tail `46e62bee`) | System / save-load UI (`0x0200c8f4`, refcounted at `[0x020683f4+0x14]`) |
| `data/lt12.bin` | 227,328 B (`0x37800`) | 16×16 | 64 | 3,552 exact (ends `0x0ddf`) | Main dialogue & UI font (loaded at boot by `AppInit`, `0x0206493c`) |
| `data/ipl.bin` | 16,896 B (`0x4200`) | 12×12 | 36 | ~469 | DS button icons (A/B/X/Y/L/R/D-pad), symbols, ASCII, Latin-1, kana |

Glyph order in `LC12.bin` and `lt12.bin` is identical: JIS X 0208 Rows 1–7 + Level 1 (minus Row 2 col 94) + custom kanji `0x0d80+`.

## Shared Font Renderer in ARM9 (**verified**, disassembled)
Both ARM9 UI dialogs and `OV9_0` (`CAdvFont`, vtable `0x020a58c0`) call the shared font renderer vtable at **`0x02045994`**:
- `[0]` `0x02005524` — setup preset
- `[1]` `0x020053cc` — init font buffer
- `[2]` `0x020054d8` — helper
- `[3]` `0x02005280` — **draw single glyph** `(glyph_id, font_data, ctx, color)`
  - Reads `bytes_per_glyph` from `[ctx+0x16]` (`36` or `64`).
  - Checks `glyph_id < max_glyphs` where **`max_glyphs` at `0x020052dc` = `3544` (`0x0dd8`)**.
  - Dispatches on bit 31 of `[ctx+0x08]` to `0x02004fbc` or `0x020050f4` (the two 2bpp pixel blitters).
- `[4]` `0x020052e0` — **draw string** `(u16 *str, u8 *font_data, ctx, color, keep_x)`
  - Terminates on `0xffff`.
  - On `0xfffe`: resets `x` (`ctx+0x0c`), adds `line_h` (`[ctx+0x11]`) to `y` (`ctx+0x0e`).
  - Otherwise: calls `0x02005280` and advances `x` by fixed **`[ctx+0x10]`** (`advance_x`).
- `[5]` `0x02005580` — helper

### Font Size Presets Table (`0x02045980`, **verified**)
5 entries, 4 bytes each `(advance_x, line_h, char_w, char_h)`:
- Presets 0 and 1: `16, 16, 16, 16`
- Preset 2: `8, 8, 8, 8`
- Presets 3 and 4: `12, 14, 12, 12` (12 px advance, 14 px lines)

Context: `+0` buffer, `+4` width, `+6` height, `+8` size and flags (bit 31 = linear, else 4bpp tiles), `+0xc` x, `+0xe` y,
then the preset bytes at `+0x10..0x13`, `+0x16` bytes per glyph. Pixel = value + colour * 3. The original blitters only
draw at an even x.

## English text engine (**verified**: `tests/test_engine.py`, `tools/marker_check.py`; code in `tools/engine.py`)
- **Encoding:** one 16-bit word = two letters, low byte first, each `0x20..0x91` (`tools/font.py` `CHARS`; `0x7f` = pad,
  `0x91` = one blank pixel). As a glyph number such a word is above `0x0dd8`, so Japanese and English mix freely.
- **Glyphs:** letter `c` lives in slot `0x179 + (c - 0x20)` of `lt12.bin` and `LC12.bin` (Greek and Cyrillic, used by no
  string). Widths are a table in ARM9.
- **Code:** `0x02004fbc..0x020053a0`, over the old blitters and draw functions; the vtable at `0x02045994` points to it.
  With Japanese text the screens equal the original's pixel for pixel, except the name plate: it is now centred by
  pixels, 8 px right of the original's column maths.
- **Dialogue (ARM9 state `0x020684a4`: `+4` column, `+5` row, `+6/+7` limits, `+8` next word, `+0xc` timer):**
  `0x0200dd78` draws one word per typewriter tick, `0x0200de0c` a whole page (backlog, instant text), `0x0200dab4` the name
  plate. The column is now a pixel. A tick draws one word, so English types two letters at a time.
- **OV9_0:** the typewriter at `0x020788b4` counted columns itself; it now copies the ARM9 cursor. `0x0207b8f8` draws up to
  3 choice bars, each up to 32 words (64 letters).
- **System dialogs (`0x02005910`):** up to 4 strings per dialog from the table at `0x02045d34`, `LC12.bin`, x 0 or 6.
- **Boxes:** sizes are in `docs/boxes.tsv`, proven by the shots in `docs/boxes/`; `tools/insert.py` wraps and centres to
  them at build time and rejects what doesn't fit. The game never has to wrap a line itself.

### Reaching rare boxes (`tools/qa/recipes.tsv`)
- Voice prompt: opcode `0xff26 <index>` written at the script PC (`tools/debug/force_box.lua`).
- Keyword texts (`profiles_bio`): own the keywords, 0x87 bits at `0x02068844`.
- Minigames: phase byte `0x0209f442` (2 select, 3 play, 4 result), then a mode and a state byte per game: race
  `0x0209f530/1` (its cheer state is `0x0209f57a`), cooking `0x0209f8a0/1`, prize shop `0x020a0120/1` (mode 3 = confirm).
