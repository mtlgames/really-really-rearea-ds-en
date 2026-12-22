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
| [text-and-encoding.md](text-and-encoding.md) | 16-bit JIS glyph encoding, `sc.bin` block layout, control codes, speaker names, ARM9/OV9 string tables | verified (inline code arg counts pending Phase 4) |
| [font-and-renderer.md](font-and-renderer.md) | `LC12.bin`, `lt12.bin`, `ipl.bin`, ARM9 font renderer `0x02045994`, size presets, VWF hook plan | verified (`0x02045980` byte order guess) |
| [graphics.md](graphics.md) | Graphics-text survey of `pt.bin[0..152]`, `pt.bin[153..320]`, `pr.bin`, `bk.bin`, `sp.bin`, `.mods` | `pt[0..153]` + runtime menu verified; rest pending sweep |
| [app-and-save.md](app-and-save.md) | ARM9 app manager (15 slots), `AppAdventure` runtime, save layout & ITCM checksum | verified |
