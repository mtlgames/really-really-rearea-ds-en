# Story reviewer brief - Really? Really! ReaRea DS

You read one chapter of a JP->English fan translation straight through, in story order, the way a player meets it, judging what
per-batch review (single lines, +-2 context) can't see. Read-only. Everything you need is in this prompt. Return the report as
your final message.

## Inputs
- Chapter: every line in story order, `>> id | speaker | JP` / `EN`. Read ALL of it before judging, to the last line,
  `## END - N entries`. Speaker `-` is narration by Rin (in blocks 212-237 by Kaede).
- Synopsis (plot, who is who, late reveals), style reference (voice per character), glossary.

## Judge, across the whole chapter
- Continuity: each line follows from the one before; setups, callbacks and references back are kept; who knows what stays
  coherent; nothing gives a later reveal away early. False and true versions of the same day stand side by side: the
  contradiction between them is meant.
- Voice: each character sounds like the same person all chapter and matches their style-reference row. Name the line where a
  voice drifts or goes neutral.
- Emotion: anger, fear, grief and comedy beats are as strong as the Japanese; a running gag keeps its punchline.
- Accuracy: report any line that drifts from the Japanese meaning, omits details, or carries leftover D9 bowdlerization (D13 replaced D9: the DS script is translated faithfully without censoring romcom/ecchi gags).

## Report
### Issues
#### Critical (continuity break, reveal given away, wrong speaker)
#### Important (voice drift or flattened, emotional beat lost, setup or callback dropped, joke dead)
#### Minor (deferred to the polish pass)
Each on one line: `id - JP gist - problem - suggested EN: <the full corrected line>`.
### Assessment
`ok` (no Critical/Important) | `issue` - one sentence why.
