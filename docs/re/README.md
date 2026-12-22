# Reverse-engineering notes

One file per subsystem (text engine, pointers, compression, font, graphics). Mark every finding with how far it is
proven, so a later session doesn't build on a guess:

- **verified** - and how: a decoded known string, a corrupt-and-boot test, a breakpoint hit on the drawing path, a
  passing roundtrip test. Name the test or savestate.
- **guess** - and why it seems likely (byte pattern, another game, an earlier patch's notes). Promote it to verified
  before code depends on it.

Addresses are for the dump in `rom.sha1` unless a note says otherwise.

| File | Covers | State |
|---|---|---|
| [rom-and-archives.md](rom-and-archives.md) | NDS header, ARM9/overlays, NitroFS, ARM9 archive offset/size tables, compression, free space | verified (`vss.bin` table guess) |
| [text-and-encoding.md](text-and-encoding.md) | 16-bit JIS glyph encoding, `tbl/jp.tbl`, `sc.bin` VM opcodes & block layout, speaker names, ARM9/OV9 string tables | verified |
| [font-and-renderer.md](font-and-renderer.md) | `LC12.bin`, `lt12.bin`, `ipl.bin`, ARM9 font renderer `0x02045994`, size presets, English text engine, reaching rare text boxes | verified |
| [graphics.md](graphics.md) | Picture formats and tools, room in video memory; every picture with lettering is in [graphics.tsv](graphics.tsv) | verified |
| [movies.md](movies.md) | `.mods` container, Mobiclip encoder, the damaged frame in the original credits | verified |
| [app-and-save.md](app-and-save.md) | ARM9 app manager (15 slots), `AppAdventure` runtime, save layout & ITCM checksum | verified |
