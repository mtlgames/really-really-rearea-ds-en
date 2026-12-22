# Skill gotchas

One line each: the reference file it belongs in, then the fact.

- `scripts/emu.py` / `references/setup.md`: `--selfcheck` presses Start at frame 900; a DS visual novel that boots straight into a message box ignores it. `--mash-key a --frames 2000` passes.
- `scripts/doctor.py`: `--smoke` goes through `cmd.exe` on Windows, so the template's `"$(python tools/skill.py)/scripts/emu.py"` smoke line can't be passed to it as is; use a repo wrapper (`tools/setup_check.py`).
- `references/setup.md`: DeSmuME's GUI keyboard check: `PrintWindow` shots of the window come out blank. Run it with `--lua` and log `joypad.get(1)` changes instead: that proves the key reached the core.
- `scripts/emu.py` / `references/emulator-qa.md`: On DeSmuME, `joypad.set` inside `L.on_frame` is cleared by the driver's `emu.registerbefore` callback before the frame runs; use `L.press(key, frames)` or `L.on_before(fn)`.
