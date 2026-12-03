"""Mutations and genomes (PYTHON_PORT.md §8.12): at most two, never the same twice, and only of the race having them."""

from __future__ import annotations

import io

import pytest

from dbat.consts import Mutation
from dbat.db.players.pfile import PFILE_TAGS, genome_numbers, pfile_writer, read_pfile_tags
from dbat.entities import Character
from dbat.entities.game_world import game_world_create
from dbat.io.reader import text_reader
from dbat.races import GENOMES, Race, genome_by_id, genome_id, genome_name
from dbat.structs import player_special_data


def _of(race: Race) -> Character:
    ch = Character(game_world_create())
    ch.player_specials = player_special_data()
    ch.race = race
    return ch


def test_the_numbers() -> None:
    names = ["Human", "Saiyan", "Namek", "Icer", "Truffle", "Arlian", "Kai", "Konatsu"]
    assert [genome_name(r) for r in GENOMES] == names
    assert [genome_id(r) for r in GENOMES] == list(range(1, 9))
    assert genome_by_id(3) is Race.NAMEK and genome_by_id(0) is None and genome_by_id(9) is None
    assert [m.id for m in Mutation] == list(range(1, 11))


def test_none_twice_and_at_most_two() -> None:
    ch = _of(Race.MUTANT)
    assert ch.add_mutation(Mutation.INNATE_TELEPATHY) and not ch.add_mutation(Mutation.INNATE_TELEPATHY)
    assert ch.add_mutation(Mutation.POISONOUS) and not ch.add_mutation(Mutation.NATURAL_CAMO)
    assert ch.mutations == [Mutation.INNATE_TELEPATHY, Mutation.POISONOUS]
    bio = _of(Race.BIO)
    assert bio.add_genome(Race.KAI) and not bio.add_genome(Race.KAI) and not bio.add_genome(Race.MAJIN)
    assert bio.add_genome(Race.NAMEK) and not bio.add_genome(Race.ICER)


def test_only_the_race_that_has_them() -> None:
    ch = _of(Race.MUTANT)
    ch.add_mutation(Mutation.EXTREME_REFLEXES)  # 3, a Namek genome's number
    assert ch.has_mutation(Mutation.EXTREME_REFLEXES) and not ch.has_genome(Race.NAMEK)
    ch.race = Race.BIO
    assert not ch.has_mutation(Mutation.EXTREME_REFLEXES) and not ch.has_genome(Race.NAMEK)


@pytest.mark.parametrize(
    ("race", "lines", "numbers"),
    [
        (Race.MUTANT, "Geno: 9\nGen1: 2\n", [9, 2]),
        (Race.BIO, "Gen1: 8\nGeno: 5\n", [5, 8]),
        (Race.MUTANT, "Geno: 7\nGen1: 7\n", [7]),  # the same twice
        (Race.BIO, "Geno: 3\nGen1: 9\n", [3]),  # a number of no genome
        (Race.NAMEK, "Geno: 11\n", []),  # kyodaika, as it once was
    ],
)
def test_a_players_file(race: Race, lines: str, numbers: list[int]) -> None:
    ch = _of(Race.HUMAN)
    read_pfile_tags(ch.world, ch, text_reader("x", f"{lines}Race: {race.id}\n"))  # the race may come after
    assert ch.race is race and genome_numbers(ch) == numbers
    out = io.StringIO()
    for tag in PFILE_TAGS:
        if tag.tag in ("Geno", "Gen1") and tag.write is not None:
            tag.write(pfile_writer(ch.world, ch, out, []), tag.tag)  # pyright: ignore[reportArgumentType]
    assert out.getvalue() == "".join(f"{t}: {n}\n" for t, n in zip(("Geno", "Gen1"), numbers, strict=False))
