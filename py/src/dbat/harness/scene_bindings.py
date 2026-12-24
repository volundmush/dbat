"""What the scene files' names are, as libs/dbat/tests/scene_bindings.cpp's registry has them: the functions they may
call (dbat.harness.scene_names lists them), the roles, and the constants.

A function is the scene file's own helper (dbat.harness.scene_parts), else scene_kit's, else the game's own function
of that C++ name, found in the port; a command (do_x) is its class's run(). A
bound name the port doesn't have yet raises NotImplementedError when it is called, so the case is pending. A name no
C++ registry binds is an error, as the C++ finds it when it reads the file.
"""

from __future__ import annotations

import importlib
import inspect
import pkgutil
from collections.abc import Callable
from typing import Any

from dbat.flags import GameFlag
from dbat.harness.scene_names import GAME, KIT, PARTS, WORLD_FIELDS
from dbat.harness.scenes import SceneError
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill, Spell

__all__ = ["function", "game_index", "name_value"]

_index: dict[str, Callable[..., Any]] | None = None

# Where a name is in more than one module, the first of these wins; these come last
_LAST: tuple[str, ...] = ()

# Not looked in: the process's settings, the message protocol and the world's files' formats define no game function,
# and import pydantic (a tenth of a second, in each forked case that asks for the index)
_SKIP: tuple[str, ...] = ("dbat.settings", "dbat.net.protocol", "dbat.net.message_link", "dbat.net.web",
                          "dbat.net.rest", "dbat.net.admin", "dbat.net.admin_schema", "dbat.net.admin_rules",
                          "dbat.net.admin_writes", "dbat.net.admin_kinds", "dbat.net.admin_content",
                          "dbat.net.admin_game", "dbat.storage.game_json",
                          "dbat.database", "dbat.portal", "dbat.import_accounts", "dbat.staff_level",
                          "dbat.convert_world", "dbat.import_world", "dbat.export", "dbat.storage.world_files",
                          "dbat.storage.world_json", "dbat.storage.structure_json",
                          "dbat.storage.content_json", "dbat.storage.character_json", "dbat.storage.state_files",
                          "dbat.storage.kept_json", "dbat.import_state", "dbat.storage.etc_json",
                          "dbat.storage.planets", "dbat.storage.landing", "dbat.net.admin_landing",
                          "dbat.migrate")  # fmt: skip


def game_index() -> dict[str, Callable[..., Any]]:
    """Every function the port defines, by name (the harness's own aside)."""
    global _index
    if _index is not None:
        return _index
    import dbat

    found: dict[str, Callable[..., Any]] = {}
    late: dict[str, Callable[..., Any]] = {}
    for m in pkgutil.walk_packages(dbat.__path__, "dbat."):
        if m.name.startswith(("dbat.harness", "dbat.database.", "dbat.portal.", "dbat.migrate.")) or m.name in _SKIP:
            continue
        mod = importlib.import_module(m.name)
        into = late if m.name in _LAST else found
        for name, f in vars(mod).items():
            if inspect.isfunction(f) and f.__module__ == m.name:
                into.setdefault(name, f)
    from dbat.harness import legacy_api  # the accessors the game's code no longer calls

    for name, f in vars(legacy_api).items():
        if inspect.isfunction(f) and f.__module__ == legacy_api.__name__:
            late.setdefault(name, f)
    for name, f in late.items():
        found.setdefault(name, f)
    _index = found
    return found


def _not_ported(name: str) -> Callable[..., Any]:
    def missing(*args: Any) -> Any:
        raise NotImplementedError(f"the game's {name}(): P5")

    missing.__name__ = name
    return missing


_RESOLVED: dict[tuple[str, str], Callable[..., Any]] = {}


def function(name: str, part: str, where: str) -> Callable[..., Any]:
    """The function a scene of part calls by name."""
    key = (part, name)
    fn = _RESOLVED.get(key)
    if fn is not None:
        return fn
    from dbat.harness import scene_kit, scene_parts

    if name in PARTS.get(part, ()):
        fn = scene_parts.helper(part, name)
    elif name in KIT or name in GAME:
        fn = getattr(scene_kit, "range_" if name == "range" else name, None)
        if fn is None and name.startswith("do_"):
            from dbat.harness.legacy_api import command_function

            fn = command_function(name)
        if fn is None:
            fn = game_index().get(name) or _not_ported(name)
    else:
        raise SceneError(f"{where}: no function {name} is bound")
    _RESOLVED[key] = fn
    return fn


_WORLD_FIELDS = frozenset(WORLD_FIELDS)


def name_value(name: str, f: Any) -> Any:
    """A name that isn't a local: a role, or a constant (enum members spelled as in C++: aff_flag::zanzoken)."""
    from dbat.harness import scene_kit, scene_parts
    from dbat.harness.scene_run import to_value

    if name == "att":
        return f.att
    if name == "victim":
        return f.victim
    if name == "helper":
        return scene_kit.cast.helper
    if name == "android":
        return scene_kit.cast.android
    if name == "chest":
        return scene_kit.cast.chest
    if name == "world":
        return f.g
    if name in ("std::nullopt", "NO_ROOM"):
        return None
    if name == "ARENA":
        return to_value(scene_kit.ARENA)
    own = scene_parts.constant(f.part, name)
    if own is not None:
        return own
    return to_value(_constant(name, f.where))


_CONSTANTS: dict[str, Any] = {}


def renamed_constant(name: str) -> Race | Sensei | Skill | Spell | None:
    """The scenes (shared with the C++) name races, senseis, skills and spells by the C++'s constants: RACE_SAIYAN,
    CLASS_ROSHI, SKILL_TSKIN (dbat.skills.C_NAMES)."""
    from dbat.skills import C_NAMES

    if name in C_NAMES:
        return C_NAMES[name]
    if name.startswith("RACE_"):
        found = getattr(Race, name[5:], None)
        return found if isinstance(found, Race) else None
    if name.startswith("CLASS_"):
        found = getattr(Sensei, name[6:], None)
        return found if isinstance(found, Sensei) else None
    return None


def _constant(name: str, where: str) -> Any:
    found = _CONSTANTS.get(name)
    if found is not None:
        return found
    from dbat.harness.legacy_api import SCENE_CONSTANTS

    found = renamed_constant(name)
    if found is None:
        found = SCENE_CONSTANTS.get(name)
    if found is not None:
        _CONSTANTS[name] = found
        return found
    import keyword

    from dbat import consts

    if "::" in name:
        family, member = name.split("::", 1)
        e = getattr(consts, family, None)
        flags = getattr(consts, "".join(p.capitalize() for p in family.split("_")), None)
        if isinstance(flags, type) and issubclass(flags, GameFlag):  # the scenes name the C++'s enum: room_flag::dark
            found = flags[member.rstrip("_").upper()]
            _CONSTANTS[name] = found
            return found
        if e is None:
            raise SceneError(f"{where}: no enum {family}")
        py = member + "_" if keyword.iskeyword(member) or not hasattr(e, member) else member
        if not hasattr(e, py):
            raise SceneError(f"{where}: {family} has no {member}")
        found = getattr(e, py)
    else:
        if not hasattr(consts, name):
            raise SceneError(f"{where}: no constant {name}")
        found = getattr(consts, name)
    _CONSTANTS[name] = found
    return found
