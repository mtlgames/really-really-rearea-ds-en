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
- `0x0d80..0x0dd6` (87 glyphs used in `sc.bin`; font renderer `max_glyphs = 0x0dd8` = 3,544): custom / Level 2 kanji (`0x0d80`=`―`, `0x0daa`=`璧`, `0x0db0`=`稟`, etc.). Full mapping to be finalized in Phase 4 (`tbl/jp.tbl`).
- `0x0dd7..0x0de4` exist in `LC12.bin` (14 unused glyphs past `sc.bin`'s max).
- `0xff00..0xffff`: control codes.

## `data/sc.bin` Script Blocks (**verified** across all 237 active blocks)
Each of the 240 entries is LZ10-compressed.
- Entries `26`, `180`, `239` are dummy `voice_not_exist` blocks (2,202–2,350 B).
- The remaining **237 blocks** contain **16,010** lines (`0xfff0` entries), 1,908,140 B decompressed total (968,704 B compressed).
- Block layout:
  - `0x0000..0x007f`: 128-byte header (`u32 base_line_id` at `+0x00`, strictly increasing across blocks).
  - `0x0080..0x008f`: `t_off` (always `0x10`), `line_count`, `sub_off` (relative to `0x80`), `n_sub` (count of choice/branch sub-tables).
  - `0x0090..0x0090 + 4*line_count`: `u32` offsets for each line, relative to **`0x880`**.
  - `0x0080 + sub_off`: `n_sub` choice/branch tables (0x20-byte stride headers containing `u32 count` + `u32` offsets relative to **`0x880`**). Example in `sc[0]`: `0x660` holds `count=1`, offsets `0x764a` (`回想する` at `0x7eca`) and `0x7658` (`回想しない` at `0x7ed8`).
  - **`0x0880..EOF`**: bytecode and text stream (confirmed `0x880` across **all 237** blocks). Check whether `0x880` is hardcoded in `OV9_0` before growing any table past `0x87f`.

### Verified Line Structure
Every line starts at `0x880 + line_ptr[i]` with:
`0xfff0 <line_id> <speaker_glyphs...> 0xffff <text_and_inline_codes...> <0xfffb | 0xfffd>`
- `15,882` lines end with `0xfffb` (normal page wait) + `128` end with `0xfffd` (choice prompt) = **`16,010`** exact match.
- `0xfffe`: newline (49,961 occurrences)
- `0xffff`: speaker terminator / string terminator (18,626 occurrences)
- `0xff00..0xffef`: 42 additional script/presentation codes (voice, face, BG, shake, pause, ruby/color — **argument counts to be verified in Phase 4** before extraction roundtrip). Notable counts: `0xff65` (6,647), `0xffc1` (4,388), `0xffbe` (2,049), `0xff67` (1,170), `0xff66` (1,010), `0xfff8`/`0xfff9` (894/892 paired), `0xff28`/`0xff2b` (782/782 paired), `0xffc0` (667), `0xfffc` (491).

### Speaker Names (84 unique, top shown)
`''` (narration: 6,092), `稟` (3,289), `楓` (2,024), `亜沙` (815), `桜` (779), `麻弓` (550), `樹` (403), `プリムラ` (375), `幹夫` (241), `撫子` (202), `紅葉` (149), `リシアンサス` (147), `ネリネ` (145), `魔王` (117), `カレハ` (112), `亜麻` (94), `神王` (89), `セージ` (64). Note: `テスト` appears 10× (speaker name in a block — check in Phase 4).

## Embedded Executable String Tables (**verified**)
All encoded in the same 16-bit JIS glyph index format, terminated by `0xffff`:
- **ARM9**: pointer table at `0x02064670`, **28** system/save/load/name-entry strings at `0x020459bc..0x02045cf0` (e.g., `セーブしています`, `ロードしています`, `はい　　　いいえ`, `名前を入力してください`, corruption messages).
- **OV9_0** (`AppAdventure`): 5 voice-recognition prompt strings at `0x0208c696..0x0208c700` (`なにぬねの`, `『おーい楓』`, `『誓います』`, `『似合ってるよな制服』`, `『おーいプリムラさーん？』`).
- **OV9_1** (Keyword / Really! Zone): ~208 strings around `0x020aa882..` (pointer table starting at `0x020abb8c`, e.g., `嘘つき`, `三日目`, `幼馴染`).
- **OV9_3** (`AppOmake`): character profiles around `0x0207c000..` (height, 3 sizes, birthday, hobby, bio). Exact count & pointer table to map in Phase 4.
- **OV9_4** (Minigames): ~369 cheering/result strings around `0x02097ab2..` (pointer table starting at `0x0209e9cc`, e.g., `がんばれ楓！`, `「ハイスコア更新！」`).
- **OV9_2, 5, 6, 7, 8**: 0 glyph strings found.
- **Note**: `data/dic/dic_*.txt` (10 files) are Shift-JIS hiragana speech-recognition phrases for the DS mic minigames.
