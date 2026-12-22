# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 1. Research and recon, not started (0, Setup, passed 2026-12-22). Last build: no edits, identical to the dump.
- **Done:** repo wiring, hooks, DeSmuME QA fork qa-5 and xdelta3 in `tools/`, build/check/smoke commands. The plugin's
  guard blocked the in-session canary; `emu.py --selfcheck --mash-key a` passes on the original; the DeSmuME window
  took keyboard input (X = DS A, seen by the game through `joypad.get`). That was the one check that needs a window:
  headless only from now on (D8).
- **Seen so far:** a visual novel, sequel to SHUFFLE! (Navel, (c) KADOKAWA; game code BRRJ, ARM9 title `REAREA DS`).
  Boot logos show Mobiclip video and CRIWARE middleware. Text is on the bottom screen, up to ~10 full-width characters
  seen per line in a thin font, with a name plate above it and five icon buttons below. Choices are boxed bars.
  With no save there is no title screen: logos, then 『SHUFFLE!』の流れを回想しますか？ (recall the story of SHUFFLE!?),
  yes/no, then the story starts. Touch at 128,96 advanced the message but did not pick a choice; A does both.
- **Next:** phase 1: earlier patches and official SHUFFLE! names (an English release of SHUFFLE! exists: check its
  spellings, D2), file system, compression, script format, text encoding, font, graphics-text survey, in `docs/re/`.
- **Open bugs:** none.
- **Waiting on the user:** nothing.
