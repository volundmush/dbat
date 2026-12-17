"""dbat.skills: the Skill and Spell enums. They were checked against the table mag_assign_spells() built, id by id,
before it went (PORT_HISTORY.md §8.7); what find_skill_num() answered for these names is kept here."""

from __future__ import annotations

from dbat.skills import C_NAMES, UNUSED_LABEL, Skill, Spell, ability_by_id

# name -> (find_skill_num(name, SKILL), find_skill_num(name, SPELL)), -1 for none, from the old table
_FOUND = {"zan": (463, -1), "kame": (464, -1), "ki ball": (-1, -1), "k b": (518, -1), "poi": (421, -1),
          "!UN": (-1, -1), "x": (-1, -1), "s s": (437, -1), "": (400, 1), "heal": (414, 28), "b": (404, 3),
          "d d s": (486, -1), "tough": (406, -1), "sol": (402, -1), "fix": (432, -1), "a": (413, 45),
          "s": (402, 19), "c l": (-1, 6), "inv": (-1, 29), "det": (-1, 18)}  # fmt: skip


def test_find_is_find_skill_num() -> None:
    for name, (skill, spell) in _FOUND.items():
        s, p = Skill.find(name), Spell.find(name)
        assert ((s.id if s else -1), (p.id if p else -1)) == (skill, spell), name
    for m in (*Skill, *Spell):
        if m.label != UNUSED_LABEL:
            found = type(m).find(m.label)
            assert found is not None and found.id <= m.id  # its own label finds it, or an earlier one it abbreviates


def test_names_and_ids() -> None:
    assert len(Skill) == 154 and len(Spell) == 91
    assert Skill.TOUGH_SKIN.label == "tough skin" and str(Skill.SOLAR_FLARE) == "solar flare"
    assert Skill.by_id(406) is Skill.TOUGH_SKIN and Skill.by_id(0) is None and Spell.by_id(406) is None
    assert (
        ability_by_id(406) is Skill.TOUGH_SKIN and ability_by_id(28) is Spell.by_id(28) and ability_by_id(9999) is None
    )
    assert C_NAMES["SKILL_TSKIN"] is Skill.TOUGH_SKIN and C_NAMES["SPELL_POISON"] is Spell.POISON
    assert Spell.POISON.label == UNUSED_LABEL  # the C++ filled poison's entry under SKILL_POISON's number
    assert all(400 <= s.id < 600 for s in Skill) and all(0 < s.id < 400 for s in Spell)
