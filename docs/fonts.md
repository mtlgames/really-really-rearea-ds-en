# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| fonts/rearea12.bdf | Ark Pixel Font, 12px proportional, latin; https://github.com/TakWolf/ark-pixel-font v2026.11.10 | OFL 1.1 (fonts/OFL.txt) | yes, as rendered glyphs | all English text (`lt12.bin` and `LC12.bin`) | subset of 109 glyphs under our own name (the licence reserves no font name) |

`tools/font.py --subset` makes the subset from the original BDF; `tools/font.py --preview` draws it.
