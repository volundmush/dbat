"""Registers every ported command function under its C++ name (dbat.commands.command.PORTED), for the command table's
entries to find when they run. A command joins this list when it is ported."""

from __future__ import annotations

from dbat.commands import combat, objects, socials  # noqa: F401  # pyright: ignore[reportUnusedImport] - they register themselves
