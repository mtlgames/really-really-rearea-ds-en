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
5 entries, 4 bytes each `(char_w, char_h, advance_x, line_h)`:
- Preset 0: `16, 16, 16, 16`
- Preset 1: `16, 16, 16, 16`
- Preset 2: `8, 8, 8, 8`
- Preset 3: `12, 14, 12, 12` (note byte order: `0x02045980..83` = `[w, h, adv, lh]` **guess** — verify in Phase 5)
- Preset 4: `12, 14, 12, 12`

## In-Game Box Measurements (preliminary, from `work/qa/msg.png` & `boot_a/sheet.png`)
- Dialogue box is on the bottom screen (256×192), book-shaped frame, ~220 px usable width × ~110 px usable height.
- Original Japanese draws ~10–11 fullwidth characters/line at ~16 px advance (`『ＳＨＵＦＦＬＥ！』`).
- Name plate sits above the box (top-left), centered speaker name.
- Choice bars are full-width boxed bars below top edge of the box.
- **Engine plan for Phase 5**: hook `0x020052e0` / `0x02005280` (with a small VWF width table indexed by glyph ID) so ASCII/Latin characters in `LC12.bin` and `lt12.bin` render proportionally (4–8 px wide instead of 16 px), fitting ~30–40 chars/line across 5–6 lines with zero abbreviation. Check name-plate centering routine separately.
