# Really? Really! ReaRea DS English translation

Unofficial English fan translation of **Really? Really! ReaRea DS** (Nintendo DS, Kadokawa Shoten, 2009): the source text
and tools that build the patch.

**Just want to play?** Download the patch from [Releases](../../releases) and follow its README. This repository holds
no game data you can play; you need your own dump of the Japanese game.

**Found a bug?** [Report it](../../issues/new/choose): untranslated text, typos, overflow, crashes. Attaching a savestate
helps most.

## Translation status

| Part | Status |
|---|---|
| Story, choices, memory cards, keywords | English |
| Menus, options, save screens, profiles, minigames | English |
| Pictures with text (title menu, maps, day cards, blackboards, help pages, notices) | English |
| Ending credits movie | English, but the game never plays it: like the original, it returns to the title after the last chapter |
| Game and company logos | Japanese, as in the original |
| Voices and songs | Japanese, no subtitles for songs |

The dialogue, profiles, and minigames are translated faithfully to the Japanese DS script (see [docs/adapted-lines.md](docs/adapted-lines.md) for credit romanization notes).

Known issues: see [Issues](../../issues) and [docs/bugs.md](docs/bugs.md). Tested in the DeSmuME emulator only, not on a
real DS.

## Playing

- **Microphone:** three scenes ask you to say something aloud. The last one, the vow near the end of the story, repeats until
  the game hears a voice, as in the Japanese game. In an emulator without a microphone, turn on its microphone noise.
- **Minigames and Really! Zones in the story** must be won to go on. You can try as often as you like, but too many wrong
  answers in one Zone end the game: save first.
- **Nothing new at the marked place on the map?** The next scene is on another page of the map or in another memory: use the
  buttons at the bottom of the map.

## Base ROM

`Really Really! - ReaRea DS (Japan)`, game code BRRJ. The patch works on this dump only:

| | |
|---|---|
| Size | 268,435,456 bytes |
| CRC32 | `66D6F3AD` |
| MD5 | `490b46bf943f64c202615d88b05bc027` |
| SHA-1 | `e2c1a94ea7f15bc127091c22d8123e7a54bb42c6` |

## What's here

| Path | What it is |
|---|---|
| `script/` | Every text block: original Japanese and English. Translation fixes go here. |
| `glossary.md` | Binding names, terms and style rules. |
| `tools/` | Python build chain: extract, insert, lint, release. |
| `tests/` | pytest suite (ROM-dependent tests skip when the ROM is absent). |
| `docs/re/` | Reverse-engineering notes. |
| `docs/decisions.md`, `docs/status.md`, `docs/status.json` | Rulings with their reasons; current progress and open bugs; each phase's check and whether it passed. |
| `docs/fonts.md` | Fonts used and their licences. |
| `AGENTS.md` | Instructions for coding agents (`CLAUDE.md` points to it). |
| `.codex/agents/`, `.opencode/agents/` | Subagent types (translator, reviewer, visual QA, playtester, graphics) for Codex and opencode; Claude Code gets them from the plugin. |

## Build your own patched ROM

Needs Python 3.12+ and your own dump of the Japanese game.

```sh
git clone https://github.com/mtlgames/really-really-rearea-ds-en
cd really-really-rearea-ds-en
pip install ndspy pytest numpy numba pillow keystone-engine unicorn capstone
# copy your dump to: rom/Really Really! - ReaRea DS (Japan).nds
#   (268435456 bytes, SHA-1 e2c1a94ea7f15bc127091c22d8123e7a54bb42c6; the build refuses any other dump, see rom.sha1)
python -X utf8 tools/build.py                          # -> build/rearea_en.nds
python -X utf8 tools/check.py                          # tests + text lint
```

## Support

If you enjoy this translation, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/minhnhattonthat)

## Licence

Tools and English translation: MIT. The original Japanese text in `script/` is Kadokawa's and is included only so
the translation can be checked against it. Really? Really! ReaRea DS is (c) Kadokawa; this project is not affiliated with them.
Do not share patched ROMs.

The translation was made with extensive AI assistance (Claude by Anthropic and Gemini by Google). Corrections are very welcome.
