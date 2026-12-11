"""Constants of guilds and their trainers: the C++'s dbat/gengld.hpp, dbat/guild.hpp."""

from __future__ import annotations

from typing import Final

__all__ = [
    "MSG_TRAINER_DISLIKE_ALIGN",
    "MSG_TRAINER_DISLIKE_CLASS",
    "MSG_TRAINER_DISLIKE_RACE",
    "MSG_TRAINER_MINLVL",
    "MSG_TRAINER_NOT_OPEN",
    "MSG_TRAINER_NO_SEE_CH",
    "guild_default_no_gold",
    "guild_default_no_skill",
]


MSG_TRAINER_NOT_OPEN: Final = "I'm busy! Come back later!"
MSG_TRAINER_NO_SEE_CH: Final = "I don't train someone I can't see!"
MSG_TRAINER_DISLIKE_ALIGN: Final = "Get out of here before I get angry, you are not aligned with me!"
MSG_TRAINER_DISLIKE_CLASS: Final = "I won't train those of your discipline!"
MSG_TRAINER_DISLIKE_RACE: Final = "Get out of here, I don't help your kind!"
MSG_TRAINER_MINLVL: Final = "You are not of a skilled enough level to receive my training."


guild_default_no_skill: Final = "%s Sorry, but I don't know that one."
guild_default_no_gold: Final = "%s Sorry, but I'm gonna need more zenni first."
