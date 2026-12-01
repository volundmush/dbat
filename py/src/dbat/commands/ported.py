"""Registers every ported command function under its C++ name (dbat.commands.command.PORTED), for the command table's
entries to find when they run. A command joins this list when it is ported."""

from __future__ import annotations

from dbat.commands import act_attack, act_comm, act_item, act_movement, act_social  # noqa: F401  # pyright: ignore[reportUnusedImport] - they register themselves
from dbat.commands.command import PORTED
from dbat.commands.informative import help, look, map, rp, show, status, who  # noqa: F401  # pyright: ignore[reportUnusedImport] - they register themselves
from dbat.commands.misc import crafting, rpp, songs, techniques  # noqa: F401  # pyright: ignore[reportUnusedImport] - its commands register themselves

# isort: off
from dbat.commands.offense import attack, barrages, beams, general, kiballs  # noqa: F401  # pyright: ignore[reportUnusedImport]
from dbat.commands.offense import kiblasts, melee, melee_special, slashes  # noqa: F401  # pyright: ignore[reportUnusedImport]
from dbat.commands.offense import special_beams  # noqa: F401  # pyright: ignore[reportUnusedImport]

# isort: on
from dbat.commands.other import abilities, dragonballs, focus, grapple, items, player, scouter, training  # noqa: F401  # pyright: ignore[reportUnusedImport] - they register themselves
from dbat.commands.other import rp as other_rp  # noqa: F401  # pyright: ignore[reportUnusedImport] - its commands register themselves
from dbat.commands.wizard import comm, info, players, server, world  # noqa: F401  # pyright: ignore[reportUnusedImport] - they register themselves
from dbat.db import disabled, house
from dbat.db.etc import bans
from dbat.db.players import aliases
from dbat.db.text import textfiles
from dbat.dg.commands import acting, loading, messages, moving  # noqa: F401  # pyright: ignore[reportUnusedImport] - a mob's commands register themselves
from dbat.dg.commands import world as dg_world  # noqa: F401  # pyright: ignore[reportUnusedImport] - mdoor registers itself
from dbat.dg.wizard import do_attach, do_detach, do_tcheck, do_tstat, do_vdelete
from dbat.olc import genolc, modify, oasis, oasis_copy
from dbat.systems import (
    graph,
    guild,  # noqa: F401  # pyright: ignore[reportUnusedImport] - its commands register themselves
    vehicles,
)

PORTED.update(
    {
        "do_attach": do_attach,
        "do_detach": do_detach,
        "do_vdelete": do_vdelete,
        "do_tstat": do_tstat,
        "do_tcheck": do_tcheck,
        "do_oasis": oasis.do_oasis,
        "do_iedit": oasis.do_iedit,
        "do_assedit": oasis.do_assedit,
        "do_tedit": oasis.do_tedit,
        "do_astat": oasis.do_astat,
        "do_hindex": oasis.do_hindex,
        "do_helpcheck": oasis.do_helpcheck,
        "do_ban": bans.do_ban,
        "do_unban": bans.do_unban,
        "do_disable": disabled.do_disable,
        "do_show_save_list": genolc.do_show_save_list,
        "do_skillset": modify.do_skillset,
        "do_reboot": textfiles.do_reboot,
        "do_alias": aliases.do_alias,
        "do_house": house.do_house,
        "do_hcontrol": house.do_hcontrol,
        "do_dig": oasis_copy.do_dig,
        "do_rcopy": oasis_copy.do_rcopy,
        "do_track": graph.do_track,
        "do_radar": graph.do_radar,
        "do_sradar": graph.do_sradar,
        "do_drive": vehicles.do_drive,
        "do_warp": vehicles.do_warp,
    }
)
