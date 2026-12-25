"""Turning an old world's mobs, objects, shops, guilds and triggers into the content files (dbat/convert_content.py)."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from dbat import convert_content as convert
from dbat.convert_content import ConvertFailed, convert_content, differences, main, read_old_content
from dbat.convert_world import convert_world
from dbat.entities.game_world import game_world_create
from dbat.import_world import ImportFailed, import_world
from dbat.load_error import LoadError
from dbat.storage.world import NOT_CONVERTED_CONTENT, load_content_files, load_zone_files

FIXTURE = Path(__file__).resolve().parents[2] / "libs/dbat/tests/fixtures/world"
KINDS = ("mobs", "objects", "shops", "guilds", "triggers")


@pytest.fixture
def old(tmp_path: Path) -> Path:
    """The fixture world with its zones converted, as convert_content needs."""
    data = tmp_path / "data"
    shutil.copytree(FIXTURE, data)
    convert_world(data)
    return data


def _tree(data: Path) -> dict[str, bytes]:
    return {str(p.relative_to(data)): p.read_bytes() for p in data.rglob("*") if p.is_file()}


def test_convert(old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    before = _tree(old)
    report = convert_content(old)
    assert report.counts == {"mobs": 26, "objects": 145, "shops": 1, "guilds": 1, "triggers": 73}
    after = _tree(old)
    assert {name: after[name] for name in before} == before  # the old files as they were
    new = sorted(after.keys() - before.keys())
    assert new == [f"world/{kind}/{zone}.json" for kind in sorted(KINDS) for zone in (0, 3, 4)]
    assert not (old / "world/content.new").exists()
    with pytest.raises(ConvertFailed, match="has been converted"):
        convert_content(old)

    monkeypatch.chdir(old)
    ours, theirs = game_world_create(), game_world_create()
    read_old_content(ours)
    load_content_files(theirs, "triggers")
    load_zone_files(theirs)
    for kind in ("mobs", "objects", "shops", "guilds"):
        load_content_files(theirs, kind)
    assert differences(ours, theirs) == []


def test_the_zones_first(tmp_path: Path) -> None:
    data = tmp_path / "data"
    shutil.copytree(FIXTURE, data)
    with pytest.raises(ConvertFailed, match="convert the zones first"):
        convert_content(data)


def test_nothing_is_left_behind_when_it_fails(old: Path, monkeypatch: pytest.MonkeyPatch,
                                              capsys: pytest.CaptureFixture[str]) -> None:  # fmt: skip
    before = _tree(old)
    monkeypatch.setattr(convert, "differences", lambda a, b: ["mob #1 differs (name)"])  # pyright: ignore[reportUnknownArgumentType, reportUnknownLambdaType]
    assert main([str(old)]) == 1
    assert "Nothing was converted: 1 things" in capsys.readouterr().err
    assert _tree(old) == before
    monkeypatch.undo()
    (old / "world/mob/3.mob").write_text("#300\nCut short")
    with pytest.raises(ConvertFailed, match=r"3\.mob"):
        convert_content(old)
    assert _tree(old) == {**before, "world/mob/3.mob": b"#300\nCut short"}


def test_a_record_in_no_zone_is_refused(old: Path) -> None:
    zone = old / "world/zones/4.json"
    zone.write_text(zone.read_text().replace('"highest": 99999', '"highest": 499'))
    with pytest.raises(ConvertFailed, match=r"71 are in no zone's range, so no file would hold them: mob #3010"):
        convert_content(old)


def test_text_that_was_never_text_is_told(old: Path, capsys: pytest.CaptureFixture[str]) -> None:
    mob = old / "world/mob/3.mob"
    raw = mob.read_bytes()
    at = raw.index(b"~", raw.index(b"#300"))  # the end of its keywords
    mob.write_bytes(raw[:at] + b"\xd8" + raw[at:])
    assert main([str(old)]) == 0
    out = capsys.readouterr().out
    assert "In the old files, mob #300's text has bytes that were never text, written as �." in out
    assert "Converted 26 mobs, 145 objects, 1 shops, 1 guilds and 73 triggers." in out


def test_the_import_says_to_convert(old: Path) -> None:
    with pytest.raises(ImportFailed) as caught:
        import_world(old)
    assert NOT_CONVERTED_CONTENT in str(caught.value)


def test_a_content_file_is_named_by_its_zone(old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    convert_content(old)
    monkeypatch.chdir(old)
    (old / "world/triggers/4.json").unlink()
    (old / "world/triggers/3.json").rename(old / "world/triggers/4.json")
    with pytest.raises(LoadError, match="must agree"):
        load_content_files(game_world_create(), "triggers")


def test_a_sensei_the_game_doesnt_know_is_a_commoner(old: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """As the game has always loaded such a mob, and so it's saved: counted, not told as a problem."""
    mob = old / "world/mob/3.mob"
    text = mob.read_text()
    at = text.index("0 0 0 0\n", text.index("#300"))  # gold, experience, race, sensei
    mob.write_text(text[:at] + "0 0 0 99\n" + text[at + len("0 0 0 0\n") :])
    assert main([str(old)]) == 0
    out = capsys.readouterr().out
    assert "1 mobs had a sensei the game doesn't know, and are Commoners, as it loaded them." in out
    assert "Invalid class" not in out
    assert '"sensei": "commoner"' in (old / "world/mobs/3.json").read_text()
