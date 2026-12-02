"""The commands that only special procedures answer: shops, guilds, banks, the post office and the rest take them before
they run, and elsewhere you can't do that here."""

from __future__ import annotations

from dbat.commands.base import Command, Name
from dbat.consts import Position


class NotHere(Command):
    """A command normally overridden by a special procedure (shop commands, mail commands, etc.)"""

    def execute(self) -> None:
        self.ch.send("Sorry, but you cannot do that here!\r\n")


class CmdAuction(NotHere):
    names = (Name("auction", "auctio"),)
    priority = 10
    min_position = Position.RESTING


class CmdAugment(NotHere):
    names = (Name("augment", "augmen"),)
    min_position = Position.SITTING
    min_level = 1


class CmdBalance(NotHere):
    names = (Name("balance", "bal"),)
    min_position = Position.STANDING
    min_level = 1


class CmdBuy(NotHere):
    names = (Name("buy", "bu"),)
    min_position = Position.STANDING


class CmdCancel(NotHere):
    names = (Name("cancel", "cance"),)
    priority = 30
    min_position = Position.RESTING


class CmdCheck(NotHere):
    names = (Name("check", "ch"),)
    min_position = Position.STANDING
    min_level = 1


class CmdDeposit(NotHere):
    names = (Name("deposit", "depo"),)
    min_position = Position.STANDING
    min_level = 1


class CmdForget(NotHere):
    names = (Name("forget", "forg"),)
    min_position = Position.RESTING


class CmdGain(NotHere):
    names = (Name("gain", "ga"),)
    priority = 20
    min_position = Position.RESTING


class CmdGenerator(NotHere):
    names = (Name("generator", "genr"),)
    min_position = Position.STANDING
    min_level = 1


class CmdGrand(NotHere):
    names = (Name("grand", "gran"),)
    min_position = Position.RESTING


class CmdGravity(NotHere):
    names = (Name("gravity", "grav"),)
    min_position = Position.STANDING
    min_level = 1


class CmdHtank(NotHere):
    names = (Name("htank", "htan"),)
    min_position = Position.STANDING
    min_level = 1


class CmdLearn(NotHere):
    names = (Name("learn", "lear"),)
    min_position = Position.RESTING


class CmdList(NotHere):
    names = (Name("list", "lis"),)
    min_position = Position.STANDING


class CmdMail(NotHere):
    names = ("mail",)
    min_position = Position.STANDING
    min_level = 2


class CmdOffer(NotHere):
    names = (Name("offer", "off"),)
    min_position = Position.STANDING
    min_level = 1


class CmdPickup(NotHere):
    names = (Name("pickup", "picku"),)
    min_position = Position.RESTING


class CmdReceive(NotHere):
    names = (Name("receive", "rece"),)
    min_position = Position.STANDING
    min_level = 1


class CmdRent(NotHere):
    names = ("rent",)
    min_position = Position.STANDING
    min_level = 1


class CmdSell(NotHere):
    names = ("sell",)
    priority = 10
    min_position = Position.STANDING


class CmdStudy(NotHere):
    names = (Name("study", "stu"),)
    min_position = Position.RESTING


class CmdValue(NotHere):
    names = (Name("value", "val"),)
    priority = 10
    min_position = Position.STANDING


class CmdWithdraw(NotHere):
    names = ("withdraw",)
    min_position = Position.STANDING
    min_level = 1


class CmdWire(NotHere):
    names = (Name("wire", "wir"),)
    min_position = Position.STANDING
    min_level = 1
