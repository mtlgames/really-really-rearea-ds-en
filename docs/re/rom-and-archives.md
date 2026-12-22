# ROM layout and archives

ROM: `rom/Really Really! - ReaRea DS (Japan).nds` (268,435,456 B / 256 MiB, SHA-1 in `rom.sha1`).
Prior work: web search found no public English translation patch or script dump for *ReaRea DS* (`BRRJ`).

## NDS Header (**verified**, read directly from header bytes)
- Title: `REAREA DS`
- Game code: `BRRJ` (`NTR-P-BRRJ`)
- Maker code: `8J` (Kadokawa Shoten)
- Unit code: `0x00`, Device capacity: `0x0b` (256 MiB)
- ROM version: `0`, Header CRC16 (`0x15e`): `0x8a6e` (preserve with `tools/ndsrom.py` `save()` for flashcart compatibility)
- ARM9: ROM `0x4000`, RAM `0x02000000`, entry `0x02000800`, compressed size `0x45540` (283,968 B)
- ARM7: ROM `0xa1400`, RAM `0x02380000`, entry `0x02380000`, size `0x270f0` (159,984 B)
- FNT: `0xc8600` (`0x15a` B), FAT: `0xc8800` (`0x128` B), OV9 table: `0x49600` (`0x120` B)
- Last non-`0xFF` byte: `0x0bf58c46` (200,641,606 B) -> **64.65 MiB** (`67,793,850` B) trailing `0xFF` padding.

## ARM9 and Overlays (**verified**, decompressed with `ndspy`)
- ARM9 is BLZ-compressed: `0x45540` -> `0x658f8` (415,992 B), ends at `0x020658f8`.
- `arm9PostData`: `2106c0de 9c0b0000 00000000` (`moduleParams` at `0x02000b9c`).
  - `autoload_start`: `0x020658e0`, `autoload_list`: `0x020658f8`, `autoload_end`: `0x020654c0`
  - `bss_start`: `0x020654c0`, `bss_end`: `0x02073300`
  - `compressed_end`: `0x02045540`, `sdk_ver`: `0x04027536`, `nitrocode`: `0xdec00621`
- 9 ARM9 overlays (all marked compressed in FAT, loaded directly by `ndspy`):
  | ID | RAM addr | Size | BSS | Role (from RTTI/strings) |
  |---:|---|---|---|---|
  | 0 | `0x02073300` | `0x33180` | `0x18a0` | `AppAdventure`, `CAdvFont`, main VN script & mic (`dic_adv%d.txt`) |
  | 1 | `0x020a7d20` | `0x04060` | `0x0000` | Keyword / Really! Zone strings & logic |
  | 2 | `0x020a7d20` | `0x00240` | `0x0020` | `AppRoll` (credits) |
  | 3 | `0x02073300` | `0x23b40` | `0x0000` | `AppOmake` (profiles, extras) |
  | 4 | `0x02073300` | `0x2c140` | `0x0f80` | Minigames (`dic_dash%d.txt`, `dic_cook%d.txt`) |
  | 5 | `0x02073300` | `0x00020` | `0x0000` | Stub |
  | 6 | `0x020a7f80` | `0x0ff60` | `0x00a0` | Mobiclip movie player (`op.mods`, `st0.mods`, `ed_0.mods`) |
  | 7 | `0x020a7d20` | `0x0c9a0` | `0x1a80` | System/minigame overlay (no glyph strings found) |
  | 8 | `0x020b7f80` | `0x1c100` | `0x39a0` | `CriSS` (CRI voice streaming) |

## NitroFS (28 files, all under `data/`, **verified**)
| File | Size | Purpose |
|---|---:|---|
| `data/bk.bin` | 10,013,184 B | 445 LZ10 background archives (3 sections each, `s1=0x1800`, `s2=0x3000`) |
| `data/sp.bin` | 4,968,960 B | 406 LZ10 sprite archives (`MAP\x00`) |
| `data/pr.bin` | 19,968 B | 14 UI archives (7 LZ10 `NCB\x00`, 1 LZ10 raw, 6 `RLCN` palettes) |
| `data/pt.bin` | 12,223,488 B | 1,315 picture/UI entries (1,189 LZ10 + 126 raw `RLCN`) |
| `data/sc.bin` | 970,752 B | 240 LZ10 script blocks (237 active + 3 `voice_not_exist` dummies: 26, 180, 239) |
| `data/vss.bin` | 137,150,332 B | CRI voice stream archive (offset table likely `0x0204c52c`, **guess**) |
| `data/LC12.bin` | 128,512 B (`0x1f600`) | 12×12 2bpp LSB-first font (loaded by `0x0200c8f4`) |
| `data/lt12.bin` | 227,328 B (`0x37800`) | 16×16 2bpp LSB-first font (3,552 glyphs, loaded at boot by `AppInit`) |
| `data/ipl.bin` | 16,896 B (`0x4200`) | 12×12 2bpp LSB-first font with DS button icons & Latin-1 |
| `data/sound.sdat` | 16,489,152 B | Standard Nitro SDAT audio (BGM/SFX) |
| `data/op.mods`, `st0.mods`, `ed_0.mods` | 5.4 / 5.2 / 6.5 MB | Mobiclip videos (opening, interlude, ending/credits) |
| `data/dic/dic_*.txt` | 10 files (2,830 B) | Shift-JIS hiragana voice-recognition dictionaries (`adv0`, `cook0..1`, `dash0..6`) |
| `data/lang/{jp,us}_{l,s}.bin`, `str.bin` | 5 files (531 KB) | Voice-recognition acoustic models (**guess**: JP/US acoustic data; `us_*` unused in JP build) |

## Archive Offset/Size Tables in ARM9 (**verified**, zero gaps on all 5 archives)
ARM9 file descriptor table at `0x020643a0` (10 entries, stride `0x28`: 32-byte name + `u32 size` + `u32 0`):
`0:bk.bin`, `1:sp.bin`, `2:pr.bin`, `3:pt.bin`, `4:sp.bin`, `5:sc.bin`, `6:vss.bin`, `7:lt12.bin`, `8:ipl.bin`, `9:LC12.bin`.

Lookup dispatcher `0x02013b4c(arch_id, entry_id, field)` jumps via `0x020649d0` to read `(u32 offset, u32 size)` pairs:
| Arch ID | File | Table VA (ARM9) | Entries | Compression |
|---:|---|---|---:|---|
| 0 | `bk.bin` | `0x02048e2c` | 445 | All `0x10` (LZ10), `0x200`-aligned |
| 1, 4 | `sp.bin` | `0x0204817c` | 406 | All `0x10` (LZ10), `0x200`-aligned |
| 2 | `pr.bin` | `0x02046e4c` | 14 | 8 LZ10 + 6 raw `RLCN`, packed (not `0x200`-aligned) |
| 3 | `pt.bin` | `0x02049c14` | 1,315 | 1,189 LZ10 + 126 raw `RLCN`, `0x200`-aligned |
| 5 | `sc.bin` | `0x02046ebc` | 240 | All `0x10` (LZ10), `0x200`-aligned (`0x00000..0xec800`; `0xec800..0xed000` has dummy/pad) |

Archive loader `0x0200c74c` supports three compression headers (`byte[0] & 0xf0`):
- `0x10`: LZ10 (`0x0202c3e4`)
- `0x20`: Huffman (`0x0202c4e4`)
- `0x30`: RLE (`0x0202c5dc`)
- Otherwise: uncompressed.
