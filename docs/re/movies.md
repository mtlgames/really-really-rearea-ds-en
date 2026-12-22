# Movies (`data/*.mods`)

Mobiclip video with SX sound, 256x192, 15 fps: `op` and `st0` (2025 frames each), `ed_0` (the ending credits, 2412 frames). The player is
overlay 6. `tools/mobiclip.py` reads them, `tools/mobiclip_enc.py` encodes, `tools/credits.py` makes the English credits.

## Container (**verified**: unpacks and repacks to the same bytes)

| Offset | What |
|---|---|
| 0x00 | `MODSN3\n\0`, then u32 frames, width, height, frame rate (15 << 24) |
| 0x18 | u16 sound codec (1 = SX), u16 channels, u32 32000 Hz |
| 0x20 | u32 biggest packet + 4, u32 end of the packets (= SX codebooks, 0xC34 bytes per channel), u32 key frame list, u32 its length |
| packets | u32 `size << 14 \| sound packets`, then the video, then the sound; size is a multiple of 4 |
| key frames | u32 frame, u32 offset |

- The video's bits run from the top of little-endian 16-bit words. The sound starts at the next 16-bit word: nothing says where.
- The sound count is per channel: walk twice as many. Bits 12-13 of a packet's second word give its length: 20, 14, 12 or 10 bytes.
- ffmpeg's `libavcodec/mobiclip.c` describes the video format; the code tables in overlay 6 are the same ones (compared).

## The credits of the original are damaged

From ROM offset `0xC10010` on, frame 723 of `ed_0.mods` is noise (at most 254 bytes). The dump has the size, CRC-32, MD5 and SHA-1 of
the No-Intro entry, so this is no fault of our copy. **The original game freezes there** in DeSmuME, 48 seconds into the credits,
picture and all; on a real DS it is untested. The other 6,461 frames of the three movies decode.

Only macroblocks of the scrolling text are lost (the last row, from the seventh on). The English movie replaces that text, so it is
whole and plays to "fin".

**The released game never shows this movie** (tested 2026-12-23 on the dump and on the English build, same frames). The story's last
command (`ff70 1`, end of block 211) sets the dispatcher's mode `0x02068600` to 1: app 12 goes to state 10, sets the "cleared" flag,
saves and returns to the title. The credits (app 11) start only from state 9, which needs mode 3 or more, and no script command and no
code we found sets that. The debug tool shows the movie with `warp.lua SCENE='credits'`. We left it that way, as in the original.

ffmpeg drops frame 723 without a word at `-v quiet`, and every later frame is then one too early.

## Encoder

P frames only, the first frame stays the original's. Each macroblock is copied from the frame before in parts down to 4x4, plus
4x4 or 8x8 coefficients, chosen by error and bits. 45 s for the whole movie, cached in `build/cache/`. The result is smaller than the
original, no packet is bigger than the original's biggest, and no block points outside the picture. Checked 2026-12-22: ffmpeg and
`mobiclip.py` decode all 2412 English frames to the same pixels.

Never use array slices, recursion or small temporary arrays in this numba code: numba 0.68.1 on Python 3.14 then freed memory in use,
and the same run passed, failed or crashed by chance.
