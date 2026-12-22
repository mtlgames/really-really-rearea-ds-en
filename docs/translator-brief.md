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

## Content rule (decision D9)
Nearly everyone is a school pupil, and Primula is childlike. Never write sexualised text about them. No bodies or underwear
described to titillate, no groping, arousal, sexual innuendo, or implied sex, and no adult flirting with a pupil. Romance stays:
confessions, holding hands, hugs, a plain kiss, blushing, jealousy, sharing an umbrella.
Where the Japanese crosses that line, rewrite the line as harmless comedy with the same beat: a bone-crushing hug, a tickle
attack, a pratfall, an embarrassing apron, a terrible pun, someone caught in cat pyjamas. Keep every plot fact, the speaker, and
how the scene starts and ends, and make the neighbouring lines agree with the new version. Jokes about a flat chest become
jokes about her charm or poise, or drop to plain bickering. In the `omake_profile` pages leave out the ３サイズ row for every
pupil, Primula and Tsubomi (keep the joke answers of the men). Report each such line.

## Mistakes to avoid
- "Rin-chan" is always the hero (稟ちゃん). Nerine's nickname リンちゃん is "Lin-chan".
- Asa and Ama are female although they say ボク.
- おじさん for a king or Mikio is not "uncle" or "old man" (glossary, Style rules).

## Scenes already rewritten under D9 (retellings must agree)
- 000: Kaede tripped and lay flat on her back, tied up in her own apron strings, a slipper on her head.
- 002-007: Mayumi's running gag is "zero elegance": the false Mayumi of 005 overflows with elegance, the true one is an "all-natural
  roughneck". Itsuki is punished with a wrestling hold.
- 011: Rin's head landed in Nadeshiko's cloth bag, and he saw her bright red frilly apron with a giant smiling kitten.
- 038: Rin pulled Kaede's fluffy cat pajamas (ears and tail) out of the laundry basket. 040: he popped open Sakura's apron clasp.
- 058: Kaede's secret is a stash of mushy romance manga. 061: the changing room incident is a "Surprise Concert in the Changing Room"
  (duckling pajamas, a hairbrush microphone). 062: she cooks in bear pajamas under her apron.
- 020, 021: the shopping trip with Asa, Kareha and Ama is for Primula's pajamas (a black panther, tiger stripes, a light green frog that
  also comes in Rin's size). Ama's shopping bag holds a secret stash of striped lollipops. 149 and 165 look back at this trip.
- 025, 027: Primula's lap pillow is a plain nap; Rin holds her hand from a seat beside the bed.
- 035: in the locker, Rin stands on Kaede's old gym shoes, a broom handle in his back; she only reties her ribbon at the mirror.
- 046-056: the false memory of Rin and Nadeshiko is a doting teacher and her prize pupil: the accidental kiss is a head-butt, holding
  hands is a tug-of-war over a shopping bag they then carry together.
- 075: Rin walked in on Asa in fluffy cat pajamas; cat ears hit his face.
- 106: the boys at the festival cheer Asa's (then Nadeshiko's) "big loud voice".
- 113: Sakura sits on Rin's shoulders to rescue a kitten; when she turns round her school bag lands over his head with her
  notebook of plush-toy poems open in front of him. In 115 she is still embarrassed that he may have read it.

## Consistency
Never edit `glossary.md` or anything in `tools/`, `script/`, `docs/`. For a recurring name or term not in the glossary, pick a
form, use it consistently, and report it.

## Report (reply with only this)
Files written and entry count; then any lines: `NEW TERM: jp -> en`, `UNSURE: id - note`, `RULE: id - note`, and
`ADAPTED: id - what the English does instead` for every line changed under the content rule (group ranges).
