"""Registers every ported command function under its C++ name (dbat.commands.command.PORTED), for the command table's
entries to find when they run. A command joins this list when it is ported."""

from __future__ import annotations

from dbat.commands import act_attack, act_comm, act_item, act_movement, act_social  # noqa: F401  # pyright: ignore[reportUnusedImport] - they register themselves
