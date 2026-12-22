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
- `0x10`: LZ10 (`0x0202c3e4`) — greedy earliest longest match, `disp >= 2` (overlapping allowed). Implemented in `tools/archive.py` (`lz10_compress`), verified **byte-identical** on `sc.bin` (240/240), `pr.bin` (8/8), and sampled `pt.bin`/`bk.bin`/`sp.bin`.
- `0x20`: Huffman (`0x0202c4e4`)
- `0x30`: RLE (`0x0202c5dc`)
- Otherwise: uncompressed.

## File & Archive Checksum (`0x01ff8000`, **verified**)
ARM9 `0x020014dc(unused, buf, len)` tail-calls ITCM `0x01ff8000(buf, len)` (called from `0x0200c578` on every archive entry read, `0x0200c974` on font files, `0x0200c540`, `0x020084ec`, `0x0200fac8`, `0x0200fb84`, `OV9_0 0x02088fd4`, and `OV9_3 0x0207a3d4`). If it returns `0`, loading fails with `-1`.
- Formula: `s = 0x11111111`; while `len - 16 - pos > 0`, add the four `<I` words at `pos..pos+16` mod `2^32` and advance `pos += 16`; compare against `<I` at `data[len - 4]`.
- Padding rule (0 mismatches across all 2,280 LZ10 entries in `sc`/`pt`/`bk`/`sp`): zero-pad to `((len(payload) + 0x10) + 0x1ff) & ~0x1ff`, then write the `<I` checksum in the last 4 bytes.
- Verified matches:
  - Whole files: `sc.bin`, `pr.bin`, `LC12.bin`, `lt12.bin`, `ipl.bin` (5/5). `sc.bin` also has an extra `0x200` zero sector before the file checksum (`0xecc00..0xed000`).
  - Entries: `sc.bin` (240/240), `pt.bin` (1,315/1,315), `bk.bin` (445/445), `sp.bin` (406/406), `pr.bin[7..13]` (7/7; `pr.bin[0..6]` are 4-byte zero-padded with no per-entry trailer).
- Helpers: `tools/archive.py` (`file_checksum`, `verify_checksum`, `sign_block`, `unpack_archive`, `pack_archive`).

## BLZ Roundtrip (ARM9 & OV9, **verified**)
- ARM9: `ndspy.codeCompression.compress(arm9_dec, isArm9=True)` is **byte-identical** to `rom.arm9`.
- OV9: 9/9 decompress identically and keep the exact compressed size; 6/9 are byte-identical. `OV9_1`, `OV9_3`, and `OV9_7` differ by 1 byte in the BLZ footer (`-8`, compressed-size byte covering trailing `0xFF` padding).

## Room for longer strings (**verified**: marker build boots and runs every scene)
- The overlays end at `0x020d7a20`, which is also the start of the main arena; the literal is at ARM9 `0x0202b000`.
- `tools/insert.py` puts English executable strings into the Japanese strings' space first. The rest goes into an extra
  ARM9 autoload section at `0x020d7a20` (at most `0x8000` bytes), and the arena literal moves up behind it.

## Identity Build Verification (**verified**)
`tests/test_build.py` (Phase 3 check) asserts byte-identical unedited ROM save (`ndsrom.save`), ITCM checksums across all 5 whole files and 2,413 entries, byte-identical LZ10 unpack/repack of `sc.bin` (240/240) and `pr.bin` (14/14), `pt`/`bk`/`sp` archive repack + sampled LZ10 byte-exact roundtrips, and ARM9/OV9 BLZ roundtrips.
