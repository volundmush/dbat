"""dbat.races and dbat.senseis: the registries, the data the old tables held (checked against them, id by id, before
they went), and the rules that depend on the character."""

from __future__ import annotations

from dbat.consts import SEX_FEMALE, SEX_MALE, SEX_NEUTRAL, PlayerFlag
from dbat.races import SOFT_CAP_DEMON, SOFT_CAP_FIXED, SOFT_CAP_VARIABLE, Race
from dbat.senseis import Sensei
from dbat.structs import char_data, player_special_data


def _ch(race: Race, *flags: PlayerFlag) -> char_data:
    ch = char_data()
    ch.race = race
    ch.player_specials = player_special_data()
    for f in flags:
        ch.player_specials.player_flags |= f
    return ch


def test_registries() -> None:
    assert [r.id for r in Race.all()] == list(range(24))
    assert [s.id for s in Sensei.all()] == [*range(14), 28]
    assert Sensei.by_id(14) is Sensei.COMMONER and Sensei.by_id(30) is Sensei.COMMONER  # the old d20 and NPC classes
    for r in Race.all():
        assert Race.by_id(r.id) is r and Race.by_key(r.key) is r and str(r) == r.name
    for s in Sensei.all():
        assert Sensei.by_id(s.id) is s and Sensei.by_key(s.key) is s and str(s) == s.name
    assert Race.by_id(24) is None and Sensei.by_id(-1) is None
    assert Race.SAIYAN.name == "Saiyan" and Race.BIO.name == "BioAndroid" and Race.BIO.pc_name == "Bioandroid"
    assert Sensei.ANDSIX.name == "Android 16" and Sensei.ANDSIX.short == "16" and Sensei.COMMONER.short == "--"
    assert Sensei.JINTO.style == "Star's Radiance" and Sensei.COMMONER.style == "\n"  # Commoner: past the old table's end


def test_what_players_may_choose() -> None:
    assert [r.name for r in Race.all() if not r.playable] == [
        "Animal", "Saiba", "Serpent", "Ogre", "Yardratian", "Dragon", "Mechanical", "Spirit"]  # fmt: skip
    assert [r.name for r in Race.all() if r.mimicable] == [
        "Human", "Saiyan", "Konatsu", "Mutant", "Kanassan", "Halfbreed", "Android", "Kai", "Truffle"]  # fmt: skip
    assert Race.NAMEK.allows_sex(SEX_NEUTRAL) and not Race.NAMEK.allows_sex(SEX_MALE)
    assert Race.HUMAN.allows_sex(SEX_FEMALE)
    assert not Sensei.COMMONER.pc_ok and Sensei.ROSHI.pc_ok
    assert Sensei.DABURA.available_for(Race.DEMON) and not Sensei.DABURA.available_for(Race.HUMAN)
    assert Sensei.ROSHI.available_for(Race.HUMAN) and not Sensei.ROSHI.available_for(Race.ANDROID)


def test_rules_that_depend_on_the_character() -> None:
    assert Race.SAIYAN.max_transform_tier(_ch(Race.SAIYAN)) == 4
    assert Race.SAIYAN.max_transform_tier(_ch(Race.SAIYAN, PlayerFlag.LSSJ)) == 2
    assert Race.ANDROID.soft_caps(_ch(Race.ANDROID)) == SOFT_CAP_VARIABLE
    assert Race.ANDROID.soft_caps(_ch(Race.ANDROID, PlayerFlag.ABSORB)) == SOFT_CAP_FIXED
    assert Race.DEMON.soft_caps(_ch(Race.DEMON)) == SOFT_CAP_DEMON
    assert Race.BIO.form_names(_ch(Race.BIO))[2] == ("perfect", 3)
    assert Race.HUMAN.form_names(_ch(Race.HUMAN)) == (("first", 1), ("second", 2), ("third", 3), ("fourth", 4))
    assert Race.DEMON.trans_table(_ch(Race.DEMON)) == []
    assert len(Race.SAIYAN.trans_table(_ch(Race.SAIYAN))) == 7


def test_copies_are_the_same_instance() -> None:
    import copy

    assert copy.deepcopy(Race.SAIYAN) is Race.SAIYAN and copy.copy(Sensei.ROSHI) is Sensei.ROSHI
    ch = copy.deepcopy(_ch(Race.ANDROID))
    assert ch.race is Race.ANDROID


def test_partial_names_in_chargen_and_mimic() -> None:
    """The choices chargen and mimic offer, matched as players type them (partial, ignoring case; a tie goes to the
    first alphabetically)."""
    from dbat.util.match import partial_match

    playable = [r for r in Race.all() if r.playable and r.allows_sex(SEX_MALE)]
    assert partial_match("sai", playable) is Race.SAIYAN
    assert partial_match("ka", playable) is Race.KAI  # Kai before Kanassan
    assert partial_match("kan", playable) is Race.KANASSAN
    assert partial_match("nam", playable) is None  # a Namekian is never male
    assert partial_match("bioandroid", playable) is Race.BIO
    senseis = [s for s in Sensei.all() if s.pc_ok and s.available_for(Race.HUMAN)]
    assert partial_match("ro", senseis) is Sensei.ROSHI
    assert partial_match("dab", senseis) is None  # Dabura teaches only demons
    assert partial_match("com", senseis) is None  # nobody chooses Commoner
    mimicable = [r for r in Race.all() if r.mimicable and r.allows_sex(SEX_MALE)]
    assert partial_match("hum", mimicable) is Race.HUMAN and partial_match("ice", mimicable) is None
