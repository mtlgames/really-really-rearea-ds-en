"""tools/batches.py: what this repo changed in the skill's version."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import batches  # noqa: E402


@pytest.fixture
def repo(tmp_path, monkeypatch):
    script = tmp_path / "script"
    script.mkdir()
    for name, value in {"ROOT": tmp_path, "TL": tmp_path / "work/tl", "SCRIPT": script,
                        "GLOSSARY": tmp_path / "glossary.md"}.items():
        monkeypatch.setattr(batches, name, value)
    batches.GLOSSARY.write_text("| JP | EN | max | notes | Avoid |\n|---|---|---|---|---|\n| 楓 | Kaede | | | Kaeda |\n",
                                encoding="utf-8")
    batches.speaker_names.cache_clear()
    yield script
    batches.speaker_names.cache_clear()


def put(script, rows):
    entries = [{"id": f"a{i}", "speaker": "稟", "box": box, "jp": jp, "en": ""} for i, (box, jp) in enumerate(rows)]
    (script / "s.json").write_text(json.dumps({"entries": entries}), encoding="utf-8")
    (script / "speakers.json").write_text(json.dumps({"entries": [
        {"id": "spk", "speaker": "稟", "box": "speaker", "jp": "稟", "en": "Rin"}]}), encoding="utf-8")


def test_joined_mends_words_split_by_line_breaks():
    assert batches.joined({"box": "dialogue", "jp": "「魔力の制\\n　御が\\n　出来ない」\\n"}) == "「魔力の制御が出来ない」"
    assert batches.joined({"box": "mg_prize_desc", "jp": "あ\\nい\\n"}) == "あ / い"


def test_a_name_inside_a_longer_katakana_word_is_no_name():
    assert batches.inside_word("リンさん", "キリンさんのように")
    assert not batches.inside_word("リンさん", "キリンさんとリンさん")
    assert not batches.inside_word("楓さん", "紅葉楓さん")


def test_repeated_long_lines_are_translated_once(repo):
    long = "ここは記憶の世界の入り口らしい。"
    put(repo, [("narration", long), ("narration", "え？"), ("narration", long), ("narration", "え？")])
    batches.split(3500)
    rows = batches.read_tsv(batches.TL / "b001.tsv")
    assert [r[0] for r in rows] == ["a0", "a1", "a3"] and rows[0][1] == "Rin"
    batches.split(3500)
    assert len(batches.existing()) == 1
    batches.merge({"a0": "The way in.", "a1": "Huh?", "a3": "What?"}, False)
    assert batches.index()["a2"]["en"] == "The way in."
    batches.merge({"a0": "The entrance."}, True)
    assert batches.index()["a2"]["en"] == "The entrance."


def test_problems():
    terms = [(["楓"], ["Kaede"], ["Kaeda"])]
    line = {"id": "x", "box": "dialogue", "jp": "「楓さん\\n　」\\n"}
    assert batches.problems(line, '"Kaede-san..."', terms) == []
    assert batches.problems(line, '"Kaede..."', terms) == ["honorific さん needs -san"]
    assert "glossary: 楓 -> Kaede" in batches.problems(line, '"You-san..."', terms)
    assert any("Japanese left" in p for p in batches.problems(line, "Kaede-san 楓", terms))
    title = {"id": "y", "box": "slot_title", "jp": "雨"}
    assert batches.problems(title, "Rain", []) == []
    assert batches.problems(title, "Rain " * 20, [])[0].startswith("does not fit")
