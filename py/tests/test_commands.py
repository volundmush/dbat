"""The command classes and their table (PYTHON_PORT.md §8.10).

reference/command_winners.txt.zst was made from the old table's order (CMD_INFO, at K1): for every prefix of every
command name, the command it picked at each level (-1 to 2) and admin level (0 to 6). Sorting by priority and name
must pick the same."""

from __future__ import annotations

from compression import zstd
from dataclasses import dataclass
from pathlib import Path

from dbat.commands.base import Command, all_commands
from dbat.commands.table import CommandTable
from dbat.structs import social_messg

WINNERS = Path(__file__).parent / "reference" / "command_winners.txt.zst"
LEVELS = [(level, admin) for level in (-1, 0, 1, 2) for admin in range(7)]


@dataclass
class _Someone:
    level: int
    admlevel: int

    def total_level(self) -> int:
        return self.level


def test_every_prefix_picks_what_the_old_table_did() -> None:
    table = CommandTable(all_commands())
    wrong: list[str] = []
    for line in zstd.decompress(WINNERS.read_bytes()).decode().splitlines():
        prefix, cells = line.split("\t")
        for (level, admin), want in zip(LEVELS, cells.split(" "), strict=True):
            match = table.find(_Someone(level, admin), prefix)  # type: ignore[arg-type]
            got = match.name if match is not None else "-"
            if got != want:
                wrong.append(f"{prefix!r} at level {level}, admin {admin}: {got}, not {want}")
    assert not wrong, "\n".join(wrong[:20])


def test_every_old_name_has_its_command() -> None:
    names = {e.name for e in CommandTable(all_commands()).entries}
    cells = zstd.decompress(WINNERS.read_bytes()).decode()
    old = {w for line in cells.splitlines() for w in line.split("\t")[1].split(" ")} - {"-"}
    assert old <= names
    assert len(names) == 533  # the old table's rows, less RESERVED and the end marker


def test_each_class_names_itself_and_priorities_step_by_five() -> None:
    for cls in all_commands():
        assert cls.names, cls
        assert cls.priority % 5 == 0, cls


def test_socials_follow_the_commands_in_their_order() -> None:
    a = social_messg(command="zzhug", sort_as="zzhug")
    b = social_messg(command="aahug", sort_as="aahug")
    table = CommandTable(all_commands(), [a, b], Command)
    assert [e.data for e in table.entries[-2:]] == [a, b]
    assert table.find(_Someone(0, 0), "aah").data is b  # type: ignore[arg-type, union-attr]


def test_each_name_keeps_its_old_rows_limits() -> None:
    """Every name's sort_as, position, level and admin level are its old row's (until K8, CMD_INFO is still there to
    compare with)."""
    from dbat.commands.command import CMD_INFO

    now = {e.name: (e.sort_as, e.min_position, e.min_level, e.min_admin) for e in CommandTable(all_commands()).entries}
    old = {r.command: (r.sort_as, r.minimum_position, r.minimum_level, r.minimum_admlevel) for r in CMD_INFO[1:-1]}
    assert {name: limits for name, limits in old.items() if now[name] != limits} == {}


def test_old_function_names_find_their_class() -> None:
    """acmd("do_x") still runs what do_x became, for the callers that name it (scenes, the mobs' attack tables)."""
    from dbat.commands.legacy import class_of

    look = class_of("do_look", 0)
    search = class_of("do_look", 2)
    assert look is not None and look.key() == "look"
    assert search is not None and search.key() == "search"
    assert class_of("do_nothing_like_it", 0) is None
