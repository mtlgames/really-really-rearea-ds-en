# Decisions

The user's rulings on scope, style and trade-offs, newest last. Read before asking the user anything; if a later
decision replaces one, mark the old one "replaced by D<n>" instead of deleting it. Binding term spellings live in
`glossary.md`; this file holds the why.

D1-D7 come from the owner's standing answers for every project (given in the run prompt, no per-game reasons).

| # | Date | Question | Options offered | Decision and reason |
|---|---|---|---|---|
| D1 | 2026-12-22 | Honorifics and name order | keep (-san), drop; JP or Western order | Keep honorifics; Western order (given name first). |
| D2 | 2026-12-22 | Romanization source for names | official art, earlier patch, Hepburn | Official English names where they exist, else an earlier fan patch, else Hepburn without macrons. |
| D3 | 2026-12-22 | Credits | stay Japanese, translate | English. |
| D4 | 2026-12-22 | Abbreviations | engine work first (default), abbreviate | Skill default: full names and terms, engine work first (not asked). |
| D5 | 2026-12-22 | Graphics text left in Japanese | none (default), list | Translate all of it (titles, menus, banners, cards). The original Japanese logo stays only if it has no official English version. |
| D6 | 2026-12-22 | Specs and plans | need approval, pre-approved | Pre-approved; keep going through checkpoints. Never run `gh release create` or change the repo's visibility: the run ends at a built, verified release zip. |
| D7 | 2026-12-22 | Review agent for independent reviews | claude, codex, opencode, antigravity | `antigravity:gemini-helium-high`, run with the skill's `review_agent.py`. Changed the same day by the harness's setting, which wins: `antigravity:gemini-4-neon-high`, then for phase 9 `claude:claude-opus-5-6:high`. |
| D8 | 2026-12-22 | Emulator window or headless | - | Headless only: the user asked for it while a DeSmuME window was open for the one-off keyboard check. |
| D9 | 2026-12-22 | Lines that sexualise school-age characters (most of the cast are middle or high school pupils, Primula is written as a child) | - | **Replaced by D13.** Decided by the agent (Claude), not by the user: it did not write sexualised text about minors, turning those lines into harmless comedy and omitting body measurements. Every changed line was listed in `docs/adapted-lines.md`. |
| D10 | 2026-12-23 | The credits movie, which the original game never plays | leave it as in the original, start it after the last chapter | **Decided by the agent (Claude), not by the user:** as in the original. The movie is in English and can be started with the debug tool; playing it after block 211 would need one changed word (`ff70 1` to `ff70 3`) and a check that the save still happens. |
| D11 | 2026-12-24 | Human QA sessions open the DeSmuME window, which D8 rules out | - | The user asked to start a human QA session. **Read by the agent (Claude) as an exception to D8** for the sessions the user plays; every run by an agent stays headless. |
| D12 | 2026-12-24 | Publish 1.0 | - | The user, after a short human QA session with no reports: "publish then clean up". The repo is made public and `v1.0` released. D6 still holds for later versions: each one needs the user's word. |
| D13 | 2026-12-25 | Faithful re-translation of D9-adapted dialog, profiles, and minigame lines (replaces D9) | revert D9 + scan for unrecorded rewrites; full audit; full from-scratch re-translation | Revert D9 censorship across all adapted scenes (~126 blocks) plus profiles/minigames, and scan for any unrecorded rewrites, keeping the already-faithful rest of the script. Faithful meaning + natural English matching `glossary.md` and `docs/style-reference.md`, followed by full build, review, and emulator QA verification. |
| D14 | 2026-12-25 | Publish 1.1 | - | The user asked to "commit then release and publish" after the D13 faithful re-translation and full QA verification. D6 still holds for later versions: each one needs the user's word. |
