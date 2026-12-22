# Save File Layout (*ReaRea DS*, `BRRJ`)

Raw backup memory is 64 KiB (`0x10000` bytes). DeSmuME `.dsv` appends a 122-byte footer starting with `|<--Snip`.

## Checksum (`0x1ff8060`, **verified** against game-written `work/saves/base.dsv`)

```python
def rearea_checksum(data: bytes) -> int:
    s = (0x5555 + sum(data)) & 0xFFFF
    return ((s << 4) | (s >> 12)) & 0xFFFF
```

## Regions

| Offset | Size | Count | Contents |
|---|---:|---:|---|
| `0x0000` | `0x320` | 25 | Save slots bank A (logical slots `0..24`) |
| `0x4e20` | `0x320` | 25 | Save slots bank B (ping-pong mirror of `0..24`, indices `25..49`) |
| `0x9c40` | `0x1030` | 1 | System save copy A (`0x96c` bytes active) |
| `0xac70` | `0x1030` | 1 | System save copy B (`0x96c` bytes active) |

On save, the game alternates between bank A (`s`) and bank B (`s + 25`), incrementing `write_seq` (`+0x4d`).

## Save Slot Record (`0x320` bytes, **verified** from `0x200ac94..0x200af04`)

Header (`0x00..0x53`, checksummed over `0x00..0x51`):
- `+0x00..+0x07`: state header bytes
- `+0x08`: `u32` play time in frames (60 fps)
- `+0x0c..+0x0d`: flags
- `+0x0e`: `u8` current app ID (`0x02` = `AppAdventure`)
- `+0x0f`: `u8` return app ID (`0x01` = `AppTitle`)
- `+0x10..+0x13`: flags (`+0x13` = chapter/progress counter capped at `0x1d`)
- `+0x14..+0x2f`: 28-byte copy of `0x2068810`
- `+0x30`: `u16` `sc.bin` script block ID (`0..239`)
- `+0x32`: `u16` line / resume index
- `+0x34..+0x47`: display/scene metadata copied from `0x20687fc + 0x34..0x47`
- `+0x48..+0x4b`: magic `b"REY\x00"`
- `+0x4c`: `u8` logical slot index (`0x00..0x18`, or `0xff` when empty)
- `+0x4d`: `u8` write sequence counter (`1+`)
- `+0x4e`: `u8` physical record index (`0x00..0x31`, or `0xff` when empty)
- `+0x50`: `u16` valid marker (`1`)
- `+0x52`: `u16` header checksum

Body (`0x54..0x297`, `0x244` bytes, checksummed over `0x54..0x295`, length `0x242`):
- Copy of in-RAM active game state `0x20687fc` (first `0x242` bytes; note `+0x30` inside body = `0x54 + 0x30 = 0x84` matches header `+0x30` `sc.bin` block ID; `+0x32` = `0x86` matches header `+0x32`).
- `+0x296`: `u16` body checksum (`rearea_checksum(slot[0x54:0x296])`)

## System Save (`0x96c` bytes active, **verified** from `0x200aa38..0x200abbc`)

- `+0x000..+0x8ff`: unlock & read-line bitfields (CGs, memories, keywords, read lines)
- `+0x900..+0x92b`: minigame records / high-score ranks (`+0x918..+0x92b` = 20 bytes)
- `+0x92c..+0x95f`: 26 `u16` minigame clear times (init: `[0]=0x4650`, `[1..25]=0xea24`)
- `+0x960`: `u32` system points/counter
- `+0x965`: `u8` game clear flag (unlocks credits / post-clear extras)
- `+0x966..+0x967`: option bytes
- `+0x969`: `u8` sequence byte (higher wins; `0x00` vs `0xff` prefers `0x00`)
- `+0x96a`: `u16` checksum (`rearea_checksum(sys[0x000:0x96a])`)
