# Skill gotchas

One line each: the reference file it belongs in, then the fact.

- `scripts/emu.py` / `references/setup.md`: `--selfcheck` presses Start at frame 900; a DS visual novel that boots straight into a message box ignores it. `--mash-key a --frames 2000` passes.
- `scripts/doctor.py`: `--smoke` goes through `cmd.exe` on Windows, so the template's `"$(python tools/skill.py)/scripts/emu.py"` smoke line can't be passed to it as is; use a repo wrapper (`tools/setup_check.py`).
- `references/setup.md`: DeSmuME's GUI keyboard check: `PrintWindow` shots of the window come out blank. Run it with `--lua` and log `joypad.get(1)` changes instead: that proves the key reached the core.
- `scripts/emu.py` / `references/emulator-qa.md`: On DeSmuME, `joypad.set` inside `L.on_frame` is cleared by the driver's `emu.registerbefore` callback before the frame runs; use `L.press(key, frames)` or `L.on_before(fn)`.
- `references/platform-nds.md`: keystone 0.9.2 assembles a conditional `bl` to a label (`blhi label`) as a branch to itself, without an error. Write a plain branch around a `bl`, and read back every branch target after assembling.
- `references/platform-nds.md`: Unicorn's lazy memory mapping makes pytest's faulthandler print "Windows fatal exception: access violation" on passing tests; `-p no:faulthandler` silences it. Add `--tb=short`, or a failure with a ROM-sized argument takes a minute to print.
- `scripts/emu.py`: the driver has its own Lua global `KEYS`; a `--var KEYS=1` breaks it ("bad argument #1 to 'pairs'"). Give your own globals longer names.
- `references/emulator-qa.md`: rare minigame boxes are quicker to reach by writing the game's phase, mode and state bytes at a set frame than by playing; find them from the jump tables whose targets call the string draw.
- `references/pipeline.md` (marker build): a second marker build with a bar at the first and last allowed pixel of every row proves a box's size in one look; sample text alone doesn't.
- `assets/batches.py`: `needs_english()` skips lines that are only punctuation, so 407 silent 「……」 lines passed lint and would have shown Japanese brackets. Only a line of blanks should pass.
- `assets/batches.py`: add a lint rule for `*`, `_` and backticks in the English: 15 lines came back with *stress* markup, and one with a reviewer's note glued on.
- `references/translation.md` (review): reviewers' "keep the literal meaning" fixes break scenes that were softened on purpose. Put that ruling into the reviewer brief, and check the seams (the lines before and after a rewrite) in the story pass.
- `references/platform-nds.md`: NCB entries can hold ten sections, not six; the tile map (`RCSN`) is the last. Screens that look like scrambled tile sheets are drawn through it.
- `references/platform-nds.md`: more tiles in a sprite bank can be overwritten by the next bank, which the game loads at a fixed offset. A preview can't show it: look in the game.
- `references/graphics.md` (survey): list what a second look at every *unlisted* bank shows; the first pass missed a lamp, a record screen and half letters beside numbers.
- `references/translation.md` (story pass): one check script that hashes the chapters as the script makes them now works in a fresh clone, where `work/` is missing.
- translation.md (story pass): polish edits after the last review make chapters stale; `qa_gate.py check` sees it by file time, a script that re-hashes the chapters hides it. Record verdicts only after the gate exits 0.
- translation.md (story pass): full rounds don't run dry (100, 55, 27 findings), re-reviewing only the changed chapters does: 49 findings, then 16, 10, 7, 6, 1, 0 in six short rounds. Leave Minors in a chapter that is otherwise clean, each edit costs a review; give a finding that contradicts an earlier one a written ruling.
- translation.md (story pass): don't let `fixed` be typed by hand. A script that writes verdicts only from a report whose input hash is the chapter's present one (`tools/verdicts.py` here) makes skipping the re-review impossible.
- graphics.md (review): a reviewer reading kana off a contact sheet missed a フ and saw a dakuten that isn't there. Compare the glyph's pixels with the same kana elsewhere in the bank before changing a redraw.
- platform-nds.md (graphics): NCB sprite entries can hold two RGCN tile sections (in tiles and row by row); a reader keyed by section name sees only the last. Redraw both.
- platform-nds.md (graphics): a widened sprite bank needs room in video memory. Look for fixed offsets at the load calls and hard-coded texture sizes (`mov r1,#size`) in the overlays, and make the build fail when a bank passes its limit.
- platform-nds.md (movies): Mobiclip (.mods) can be encoded: P frames only, first frame and sound kept. `tools/mobiclip.py` and `tools/mobiclip_enc.py` here (numpy, numba) are worth moving into the skill.
- pipeline.md (identity): a dump that matches No-Intro can still hold damaged data. ffmpeg dropped the bad movie frame without an error at `-v quiet`: count decoded frames against the header.
- pipeline.md (tools): numba 0.68.1 on Python 3.14 corrupted memory in code with array slices, recursion or small arrays made in loops. One flat state array and plain indices were stable.
- graphics.md (survey): find second copies of redrawn lettering by looking up the original's changed tiles in every unpacked entry (`tools/gfx_copies.py`): the pause menu was stored twice.
- emulator-qa.md (DeSmuME string viewer): saving a single state at the title screen with `L.save_state` and calling `L.load_state` between blocks switches all 238 script blocks cleanly in one run without app-teardown hangs.
- emulator-qa.md (centring): `batches.py lint` enforces matching leading blanks against JP; strip leading/trailing spaces inside the builder when centring a box so lint stays green and `inkbox.py` stays dead-centre.
- graphics.md (survey): a survey is only complete when every entry of every archive was rendered. Ours skipped `data/sp.bin` ("standing characters"): 83 notices ("New KeyWord", "New Memories", success/failure) were still Japanese after phases 1, 6, 7 and 8 had passed. Visual QA and text coverage could not see it, because warps skip the scenes that show them. Check: list the archive's entry numbers against the ones the survey rendered.
- graphics.md (survey): a file loader hook doesn't see every picture. The notices are read by another routine; looking for the picture's bytes in RAM while it was on screen found them.
- pipeline.md (jp_left): on an ARM9 the byte scan reports hundreds of false strings. A structural scan (follow the build's own string pointers and script segments, `tools/jp_check.py`) has none, and on the dump it finds 16,650, which proves it looks in the right places.
- emulator-qa.md (playtest): an A-mashing autoplayer "stalls" on interactive scenes. Take the commands that start them out of the script in RAM (`tools/qa/play_through.lua`, SKIP), then every stall left is a real freeze. The same commands' arguments are the answers to the game's puzzles: give them to the playtesters.
- emulator-qa.md (pool): emulators run at below-normal priority in 10 machine-wide slots. When the owner's other work fills the CPU, a 40 s job takes 10 minutes: use generous --timeout in the background, not a retry.
