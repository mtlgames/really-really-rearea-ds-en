# App state machine, script runtime, and save format

All addresses are for the dump in `rom.sha1` (`BRRJ`), **verified** by disassembly and live DeSmuME runs
(`tools/debug_check.py`, `work/states/*.png`).

## ARM9 App Manager (`0x02065568`, **verified**)
Main loop `0x0200133c` compares `s16[0x0206556c]` (`next_app`) against `s16[0x0206556e]` (`cur_app`), calls the old
app's `vt[2]` (exit), swaps overlays via `0x02064544` -> `0x02064554`, and calls the new app's `vt[0]` (init).
`0x020014c4(0x02065568, app_id)` triggers a transition; `s8[0x02065568 + 0x1f]` holds the return app id.

15-slot app table at `0x020685c0` (registered at `0x020455b0..0x02045758`):
| ID | Class | Overlay | Role |
|---:|---|---|---|
| 0 | `AppInit` | ARM9 | Boot init (loads `lt12.bin`, `pr.bin`, transitions to 7 or 1) |
| 1 | `AppTitle` | ARM9 | Title screen & opening movie (`op.mods`) |
| 2 | `AppAdventure` | OV0 | Visual novel script runner |
| 3 | `AppBakupmem` | OV1 | Save file menu |
| 4 | `AppBakupmem` | OV1 | Load file menu |
| 5 | `AppOption` | ARM9 | Options menu |
| 6, 8, 9 | `AppBkmauto` | ARM9 | Autosave / backup write helper |
| 7 | `AppBkmcheck` | OV1 | Boot backup memory check |
| 10 | `AppOmake` | OV3 | Extras menu (CG gallery, memories, profiles) |
| 11 | `AppRoll` | OV2 | Staff roll / credits (loads OV6 movie player) |
| 12 | `AppProceed` | ARM9 | Scenario / New Game / chapter flow dispatcher |
| 13 | `AppMinigame` | OV4 | Minigames hub & prize exchange |
| 14 | `AppMemories` | ARM9 | Memories viewer |

## Cross-app Parameters & Runtime State (**verified**)
- `0x02068770` (`0x8c` B): cross-app parameter block
  - `+0x04` (`0x02068774`, `u16`): `sc.bin` script block ID (`0..239`)
  - `+0x13` (`u8`): resume/load-from-save flag (`0` for fresh block warp)
  - `+0x3d` (`u8`): `AppOption` caller flag (`0` from title)
  - `+0x7a` (`u8`), `+0x12` (`u8`): `AppMemories` entry flags
  - `+0x7c` (`u8`): chapter/ending trigger flag (`0` for normal `sc.bin` load)
  - `+0x80..+0x85`: `AppMinigame` entry params (`0xff, 0xff, 0xffff, 0xffff` from title)
- `0x020687fc`: active save/script runtime struct (`+0x30`, `+0xb6` = `u16` current block ID; `+0x36` = return app ID)
- `0x02068a40` (`0x96c` B): system save RAM mirror (`+0x000..+0x8ff` unlock/read bitfields, `+0x965` clear flag)
- `0x02068600` (`u32`): `AppProceed` mode (`0` = New Game / scenario)

## `AppAdventure` Runtime (`0x020a64ec`, OV0, **verified**)
- `+0x000` (`u32`): loaded decompressed `sc.bin` block base pointer
- `+0x004` (`u32`): current script bytecode / text PC (writable for line jumping in `tools/debug/string_viewer.lua`)
- `+0x6e0` (`u8`): state index (`0..15`; `2` loads `u16[0x02068774]` via `0x02073390`, `4` calls `0x020757cc`, `7` active script)
- `+0x704` (`u32`): block pointer (also read by `0x02075394` jump/choice line lookup)
- Controls: `Start` or touch `(224,183)` opens Pause menu; `X` opens Backlog.

## Save Format & Checksum (**verified**)
Full field map in [tools/debug/save_layout.md](../../tools/debug/save_layout.md).
Checksum routine in ITCM at `0x01ff8060`:
```python
s = (0x5555 + sum(data)) & 0xFFFF
crc = ((s << 4) | (s >> 12)) & 0xFFFF
```
Verified against all 4 checksums in game-written `work/saves/base.dsv` (slot header `0x80d5`, slot body `0xf9d8`,
sys copy A `0x5555`, sys copy B `0x0d27`).

## Note on `sc.bin`
Active blocks with `voice_not_exist` in their decompressed bytes: 3 extra blocks besides dummies `26, 180, 239`
(234 non-`voice_not_exist` blocks; last is `sc[238]`, which contains the `テスト` / `テスト１だよ。` dev test block).
Check all 6 during Phase 4 extraction.
