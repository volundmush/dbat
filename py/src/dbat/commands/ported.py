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
from dbat.dg import dg_mobcmd  # noqa: F401  # pyright: ignore[reportUnusedImport] - its commands register themselves
from dbat.dg.dg_wizcmd import do_attach, do_detach
from dbat.systems import guild  # noqa: F401  # pyright: ignore[reportUnusedImport] - its commands register themselves

PORTED.update(
    {
        "do_attach": do_attach,
        "do_detach": do_detach,
    }
)
