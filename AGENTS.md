# Really? Really! ReaRea DS (Nintendo DS) English translation

Skill: translate-retro-game; `python tools/skill.py` prints its folder. Read its SKILL.md before ROM, text or QA work. `"$(python tools/skill.py)"` works in bash and PowerShell; never paste a `plugins/cache/<hash>` path.

## Commands (run from repo root)
- Build:    `python -X utf8 tools/build.py`  -> build/rearea_en.nds (checks the dump against `rom.sha1` first)
- Check:    `python -X utf8 tools/check.py`  (tests + lint; the pre-commit hook runs this)
- Smoke:    `python -X utf8 "$(python tools/skill.py)/scripts/emu.py" build/rearea_en.nds --out work/qa/smoke --route tools/routes/boot.txt --smoke`
- States:   `python -X utf8 tools/debug_check.py`  (regenerates `work/states/` and checks `work/saves/test_unlocked.dsv`)
- Boxes:    `python -X utf8 tools/marker_check.py`  (marker build, every text box against `docs/boxes/`; run after engine, font or box edits)
- Insert:   `python -X utf8 tools/insert_check.py`  (build, finished ROM against the dump, every check above except smoke and states)
- Human QA: `python -X utf8 "$(python tools/skill.py)/scripts/humanqa.py" serve --orca --rom build/rearea_en.nds --play-arg=--strings=build/strings.tsv --play-arg=--hook=tools/qa/human_text.lua` (background; the user plays, `humanqa.py watch` prints the reports; skill `references/human-qa.md`)
- Release:  `python -X utf8 tools/release.py --version X.Y` (`--force` overwrites that version; build, all checks, patch, zip in `release/`; never publish without the user)
- Clean:    `python -X utf8 tools/clean.py` (lists rebuildable/downloadable files; `--yes` deletes)
- Fresh clone: `git config core.hooksPath tools/hooks`, `pip install ndspy pytest numpy numba pillow keystone-engine unicorn capstone`, then `fetch_emu.py desmume --version qa-5` and `fetch_emu.py xdelta3 --version v3.1.0` (skill `scripts/`).

## Paths
- Original ROM: `rom/Really Really! - ReaRea DS (Japan).nds` (gitignored; SHA-1 in `rom.sha1`, checked by `tools/check_rom.py`). Emulator: this repo's own copy in `tools/desmume/` (DeSmuME QA fork qa-5; gitignored; URL in its `SOURCE.txt`; default settings and keys). Savestates: `work/states/`. Proof shots: `work/qa/shots/`; `docs/screenshots/` holds only the 4 project-page images.
- Text: `script/` (from phase 4). Glossary: `glossary.md`. RE notes index: `docs/re/README.md`. Fonts and their licences: `docs/fonts.md`.

## Rulings
- **Run the emulator headless only** (`desmume-headless.exe`, which `emu.py` picks by itself). Never open the DeSmuME window (user, D8), except for the user's own human QA sessions (D11).
- Edit source files (.py .lua .asm .tbl .json) only with the file-edit tool; scripts here read and analyse, never `.replace()` and write back.
- Subagents: dispatch the agent types (translator, reviewer, visual-qa, playtester, graphics) shipped by the plugin as `translate-retro-game:<type>` (Claude Code), `.codex/agents/` (Codex) or `.opencode/agents/` (opencode), never general-purpose.
- The user's decisions, with the options and reasons: `docs/decisions.md`. Read it before asking the user anything; add each new ruling there the same session.
- Player bug reports: GitHub issues (`gh issue list --label bug`). Copy the attached save into `work/states/`, reproduce in the emulator, fix, commit with `Fixes #N`, and update `docs/status.md`.
- A cold boot with no save shows no title screen: logos, then a yes/no question at ~frame 1200 that ignores Start. Press A (`--mash-key a` for `emu.py --selfcheck`).

## Status
`docs/status.md`: done, next, open bugs. `docs/status.json`: each phase's check and whether it passed (rules inside); flip `passes` only after its check exits 0. Update both at the end of every session.
