# Text, encoding, and script format

## Encoding (**verified**, decoded against `boot_a/sheet.png` and `recon_tour/f003600.png`)
All game text (scripts, ARM9 system prompts, overlay strings) uses **16-bit little-endian glyph indices** matching `LC12.bin` / `lt12.bin` order:
- `0x0000..0x0d7f` (3,456 glyphs): **JIS X 0208 Rows 1–7 + Level 1 kanji (Rows 16–47)** in exact EUC-JP order, **with Row 2 col 94 (`◯`) omitted**:
  - `0x0000..0x005d`: Row 1 symbols (`　、。，．・：；？！...`, `0x0035`=`「`, `0x0036`=`」`, `0x0037`=`『`, `0x0038`=`』`)
  - `0x005e..0x0091`: Row 2 symbols (52 glyphs, ending at `0x0091`=`¶`)
  - `0x0092..0x00cf`: Row 3 fullwidth `０–９`, `Ａ–Ｚ`, `ａ–ｚ` (62 glyphs)
  - `0x00d0..0x0122`: Row 4 hiragana `ぁ–ん` (83 glyphs)
  - `0x0123..0x0178`: Row 5 katakana `ァ–ヶ` (86 glyphs)
  - `0x0179..0x01a8`: Row 6 Greek (48 glyphs)
  - `0x01a9..0x01ea`: Row 7 Cyrillic (66 glyphs)
  - `0x01eb..0x0d7f`: Level 1 kanji (`亜`..`腕`, 2,965 glyphs)
- `0x0d80..0x0dd7` (88 glyphs; font renderer `max_glyphs = 0x0dd8` = 3,544): custom / Level 2 kanji, verified visually against `data/lt12.bin` and in script/overlay context (`0x0d80`=`─` U+2500 full-width joining dash distinct from `0x001c`=`―`, `0x0d88`=`呟`, `0x0daa`=`璧`, `0x0daf`=`祟`, `0x0db0`=`稟`, `0x0dc5`=`贄`, `0x0dc6`=`贅`, `0x0dcb`=`躙`, `0x0dcc`=`辣`, `0x0dcd`=`逅`, `0x0dce`=`逡`, `0x0dcf`=`迸`, `0x0dd0`=`邂`, `0x0dd1`=`遽`, `0x0dd6`=`凜`, `0x0dd7`=`穢`). All 3,544 glyphs (`0x0000..0x0dd7`) are unique in `tbl/jp.tbl` with zero roundtrip escapes.
- `0x0dd8..0x0de4` in `LC12.bin` / `lt12.bin`: past `max_glyphs` (padding / checksum trailer).
- `0xff00..0xffff`: control codes (`0xfffe`=`{nl}`, `0xfffb`=`{wait}`, `0xfffd`=`{choice}`, `0xffff`=`{end}`).

## `data/sc.bin` Script Blocks (**verified** across all 240 blocks, 1,390,304 / 1,390,304 body bytes)
Each of the 240 entries is LZ10-compressed.
- `voice_not_exist` is the 128-byte header placeholder when a block has no voice archive (6 blocks: `26, 28, 31, 180, 192, 239`).
  - Only **`26`** and **`180`** are empty 0-line dummy blocks (`line_count = 0, n_sub = 0`).
  - **`28`** (18 lines), **`31`** (16 lines), and **`192`** (5 lines) are real voiced-off story blocks.
  - **`238`** (7 lines + 5 choices) and **`239`** (3 lines) are dev test blocks (`テスト`, `テスト１だよ。`, etc.).
- Total across the **238** non-empty blocks: **16,013** lines (`0xfff0` entries) + **9** choice strings (`sub_ptrs` in `sc[0]` (2), `sc[209]` (2), `sc[238]` (5)).
- Block layout:
  - `0x0000..0x007f`: 128-byte header (`u32 base_line_id` at `+0x00`, or `voice_not_exist`).
  - `0x0080..0x008f`: `t_off` (`0x10`, or `0x0` for empty `26`/`180`), `line_count`, `sub_off` (relative to `0x80`), `n_sub` (count of choice sub-tables).
  - `0x0090..0x0090 + 4*line_count`: `u32` offsets for each line, relative to **`0x880`**.
  - `0x0080 + sub_off`: `n_sub` choice sub-tables (`0x20`-byte stride: `u32 line_ref` + `u32` offsets relative to **`0x880`**, zero-padded).
  - **`0x0880..EOF`**: starts with a label offset table (`h0 = u32[0x880]`, `hdrs = u32[0x880..0x880+h0]`, offsets relative to `0x880`), followed by the bytecode/text stream.
  - `0x880` is hardcoded in OV9_0 (buffer + `0x80` + `0x800`), so it stays put and blocks grow after it. All 480 labels fall
    on a segment boundary; the `u32` after a choice is a label index `<< 16`, not an offset (`tests/test_insert.py`).
  - Blocks are unpacked into one fixed buffer, allocated at OV9_0 `0x020734a4`: `0x8800` bytes (largest Japanese block:
    `sc[1]`, 33,474), raised to `0xc000` by `tools/engine.py`. The build fails if a block outgrows it.

### Verified Line Structure & OV9_0 Script VM Opcodes
Every line starts at `0x880 + line_ptr[i]` with:
`0xfff0 <line_id> <speaker_glyphs...> 0xffff <text_and_newlines...> <0xfffb | 0xfffd>`
- `15,885` lines end with `0xfffb` (normal page wait) + `128` end with `0xfffd` (choice prompt) = **`16,013`** exact match.
- Inside a line's body text, **`0xfffe`** (newline, 49,964 occurrences) is the **only** control code; all other `0xffxx` opcodes sit outside lines.
- OV9_0 dispatches `0xff26..0xffff` via a jump table whose entries start at **`0x02075e90`** (branch at `0x02075e88`: `add pc, pc, r0, lsl #2`, `r0 = op - 0xff26`, `cmp r0, #0xd9`). Default branch (`0x020787d4`) draws a glyph (with special handling for `0x0d80`).
- Exact byte lengths of all 49 used opcodes (incl. opcode word, verified by `tools/extract.py` `check_sc_coverage()` with 0 unhandled bytes across 1,390,304 B):
  - Variable (`0xffff`-terminated): `0xff2b`, `0xffde`; line record: `0xfff0`.
  - 2 B (1 w): `0xffb4`, `0xffda`, `0xffed`, `0xffee`, `0xfffb`, `0xfffc`, `0xfffd`, `0xfffe`, `0xffff`.
  - 4 B (2 w): `0xff2d`, `0xff2f`, `0xff62`, `0xff63`, `0xff67`, `0xff70`, `0xff71`, `0xff73`, `0xff7f`, `0xffb5`, `0xffdb`, `0xffec`, `0xffef`, `0xfff4`–`0xfff9`.
  - 6 B (3 w): `0xff28`, `0xff2a`, `0xff5f`, `0xff65`, `0xff66`, `0xff7b`, `0xff7d`, `0xffbc`, `0xffbe`, `0xffc1`.
  - 8 B (4 w): `0xff2c`, `0xffc0`, `0xffc8`.
  - 10 B (5 w): `0xff26`, `0xff27`.
  - 12 B (6 w): `0xff29`.
  - 14 B (7 w): `0xff2e`.
  - Note: `0xff00` appears only as an argument word (e.g., to `0xff29`), and `0xffef <u16>` takes a global ID rather than a local label index.

### Speaker Names (83 unique non-empty + narration `''`, extracted to `script/speakers.json`)
Top: `''` (narration: 6,092), `稟` (3,289), `楓` (2,024), `亜沙` (815), `桜` (779), `麻弓` (550), `樹` (403), `プリムラ` (375), `幹夫` (241), `撫子` (202), `紅葉` (149), `リシアンサス` (147), `ネリネ` (145), `魔王` (117), `カレハ` (112), `亜麻` (94), `神王` (89), `セージ` (64). `テスト` appears 10× across `sc[238]`/`sc[239]`.

## Embedded Executable String Tables (**verified**, 14 tables / 806 entries extracted to `script/exe/`)
All encoded in the same 16-bit JIS glyph index format, terminated by `0xffff`:
- **ARM9** (`script/exe/arm9.json`, 84 entries):
  - `system` @ `0x02064670` (28): system/save/load/name-entry prompts.
  - `profiles_bio` @ `0x02064a68` (30): character profile bios (entry 29 is debug `これ表示でアウト`).
  - `chapters_desc` @ `0x02064b2c` (26): scenario / chapter / memories summaries.
- **OV9_0** (`script/exe/ov0.json`, 5 entries):
  - `voice_prompts` @ `0x020a59a8` (5): voice-recognition prompt strings.
- **OV9_1** (`script/exe/ov1.json`, 243 entries):
  - `keywords` @ `0x020ab998` (243): scene titles in the save and load slots, index = `sc.bin` block (**verified**:
    a save in block 10 shows entry 10). When the slot's byte `+0xe` is `0xc`, the title is entry
    238 + byte `+0x12` instead (`0x020a9938`; **guess**: a save made between days, in app 12). The table name is historic.
- **OV9_3** (`script/exe/ov3.json`, 57 entries):
  - `omake_profiles` @ `0x02096cac` (57): character profiles (stats & bios).
- **OV9_4** (`script/exe/ov4.json`, 417 entries):
  - `mg_result_a/b/c/d` @ `0x0209e960`, `0x0209eb04`, `0x0209ebd8`, `0x0209ec60` (3 each, 4 separate copies).
  - `mg_cheer_dash` @ `0x0209e9cc` (70), `mg_cheer_cook` @ `0x0209eb68` (20): minigame cheering lines.
  - `mg_prize_ui` @ `0x0209ecb8` (3): locked description, exchange question with yes/no rows, locked name.
  - `mg_prize_desc` @ `0x0209ed04` (312 = 104 prizes x 3): `000..103` descriptions, `104..207` names in the title bar,
    `208..311` the same names in the shop list.
- **OV9_2, 5, 6, 7, 8**: 0 glyph strings found.
- **Note**: `data/dic/dic_*.txt` (10 files) are Shift-JIS hiragana speech-recognition phrases for the DS mic minigames (leave untranslated / JP acoustic models in `data/lang/`).
