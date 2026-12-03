"""What being in a group gives."""

from __future__ import annotations

from dbat.consts import AffFlag
from dbat.entities import Character
from dbat.entities.flags import has_flag
from dbat.senseis import Sensei

__all__ = ["comrades_incensed", "leader_sensei"]


def leader_sensei(ch: Character) -> Sensei | None:
    """The sensei of the leader of ch's group, whose teaching helps all of it; None out of one."""
    if not has_flag(ch, AffFlag.GROUP):
        return None
    if ch.follower_ids:  # (one with followers of their own is the leader, to this)
        return ch.sensei if any(has_flag(fol, AffFlag.GROUP) for fol in ch.followers) else None
    master = ch.master
    return master.sensei if master is not None and has_flag(master, AffFlag.GROUP) else None


def comrades_incensed(ch: Character) -> None:
    """One of those who follow ch is stronger for ch's death. (quirk: only the first, and never a leader)"""
    if not has_flag(ch, AffFlag.GROUP):
        return
    for fol in ch.followers:
        if has_flag(fol, AffFlag.GROUP):
            fol.gain_life_force_percent(0.25 if ch.master is None else 0.4, True)
            fol.send("@CIncensed by the death of your comrade your life force swells!@n")
            return
