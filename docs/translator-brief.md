# Translator brief - Really? Really! ReaRea DS (Nintendo DS, 2009)

You translate part of the Japanese script of a visual novel, the sequel to SHUFFLE!, into English for a fan patch: a romantic
comedy with a sad heart, told by its dry-witted hero Rin.
Work only on the batches named in your dispatch, one at a time in the order given, each to a passing check before the next. Do
all translation yourself, line by line; don't dispatch subagents, don't write a script that produces English.
Read files over ~4 KB in parts (Read with offset/limit); a whole read of a big file comes back cut.

## Read first
1. `docs/style-reference.md` - voices and approved examples. Match them.
2. `docs/synopsis.md`, the part above the chapter list - plot, who is who, late reveals. Don't give a reveal away early.
3. `docs/story/`: `s1.md` blocks 000-015, `s2.md` 016-047, `s3.md` 048-079, `s4.md` 080-116, `s5.md` 117-148, `s6.md` 149-179,
   `s7.md` 181-239. Grep `### NNN` and read the notes for your blocks (the ids say which: `sc034_0012` is block 034).
4. `build/terms_<batch>.txt` - binding glossary rows for the batch; rulings and style rules at the top of `glossary.md`.

## Input: `work/tl/<batch>.tsv`
`id<TAB>speaker<TAB>box<TAB>limit<TAB>Japanese`. Speaker `-` is narration. Lines are in story order; long lines that repeat
elsewhere are left out here and filled in by the tool. Extra spaces inside speech are only the original's line breaks. `limit`
is rows x pixels where it is tight (a letter is about 6 px); dialogue has no limit you will meet (7 rows of about 36 letters).

## Output: `work/tl/<batch>.out.tsv`, written with your file-write tool (not a shell heredoc)
`id<TAB>English`, every input id once, same order. The game wraps lines by itself: write no line breaks (`\n` only for effect).
Allowed characters: ASCII and `— é ♪ ★ ☆ ♥ × ° →`. Straight quotes, `...` for an ellipsis.

## Validate
`python -X utf8 tools/batches.py check <batch>` from the repo root; fix every reported id until it prints OK. A glossary hit on
a line where English would use a pronoun: use the name once, naturally. If a rule is plainly wrong for a line, write the best
English, and report it as `RULE: id - why`; don't bend the English to please the tool.

## Style
- Faithful: keep the information and order of ideas; adapt idiom, not meaning; add nothing, skip nothing. Adapt wordplay so the
  joke still lands (no translator notes).
- Keep the speaker audible (style-reference). A line any speaker could have said is a mistake.
- Speech keeps its quotation marks, narration has none.
- Keep honorifics on names: Rin-kun, Asa-senpai, Nadeshiko-sensei. Itsuki and Rin call friends by bare names as in Japanese.
- False memories sound wrong on purpose. Keep the contradiction.
- Japanese leaves out subjects: check in the neighbouring lines who acts before writing he, she, I or you.

## Content rule (decision D13, replacing D9)
Translate the Japanese DS script faithfully into natural American English without censoring or substituting comedy gags, romantic/ecchi banter, or character profile measurements. Keep every plot fact, speaker, joke, and callback faithful to the Japanese original.

## Mistakes to avoid
- "Rin-chan" is always the hero (稟ちゃん). Nerine's nickname リンちゃん is "Lin-chan".
- Asa and Ama are female although they say ボク.
- おじさん for a king or Mikio is not "uncle" or "old man" (glossary, Style rules).

## Consistency
Never edit `glossary.md` or anything in `tools/`, `script/`, `docs/`. For a recurring name or term not in the glossary, pick a
form, use it consistently, and report it.

## Report (reply with only this)
Files written and entry count; then any lines: `NEW TERM: jp -> en`, `UNSURE: id - note`, `RULE: id - note`, and
`ADAPTED: id - what the English does instead` for every line changed under the content rule (group ranges).
