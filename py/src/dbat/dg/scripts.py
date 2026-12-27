"""An owner's triggers (owner.scripts, a view as the entities' components are), and freeing them once taken out of the
game."""

from __future__ import annotations

from dataclasses import dataclass, field

from dbat.dg.triggers import Trigger
from dbat.dg.variables import Variables
from dbat.entities import Character, MobTemplate, Object, ObjectTemplate, Room
from dbat.entities.areas import Tile
from dbat.entities.place import Place
from dbat.structs import GameWorld
from dbat.vnum import trig_vnum

__all__ = ["ScriptData", "ScriptMemory", "Scripts", "delete_saved", "extract_trigger", "free_extracted"]


@dataclass(slots=True, eq=False)
class ScriptData:
    """dbat/dg_scripts.hpp"""

    types: int = 0
    triggers: list[Trigger] = field(default_factory=lambda: [])  # first to last, as the C++'s list ran
    global_vars: Variables = field(default_factory=lambda: Variables())
    context: int = 0


@dataclass(slots=True, eq=False)
class ScriptMemory:
    """dbat/dg_scripts.hpp"""

    id: int = 0
    cmd: str = ""


@dataclass(slots=True, eq=False)
class Scripts:
    """owner.scripts: a mob's, object's, room's or tile's triggers. A view over owner.script (made when first needed)
    and owner.proto_script, the trigger vnums each new copy of a prototype gets (a tile's, its override's)."""

    owner: Character | Object | Place

    def triggers(self) -> list[Trigger]:
        """The owner's triggers, first to last (none if it has no script)."""
        sc = self.owner.script
        return sc.triggers if sc is not None else []

    def ensure(self) -> ScriptData:
        """The owner's script, made if it has none."""
        sc = self.owner.script
        if sc is None:
            sc = self.owner.script = ScriptData()
        return sc

    def attach(self, trig: Trigger, loc: int = -1) -> None:
        """trig added at place loc: 0 is first, and a negative place (or one past the end) is last. Gives trig an id
        if it has none, and registers it."""
        g = self.owner.world
        sc = self.ensure()
        count = len(sc.triggers)
        sc.triggers.insert(0 if not loc else count if loc < 0 else min(loc, count - 1) + 1, trig)
        sc.types |= trig.trigger_type
        if not trig.id:
            g.max_trig_id += 1
            trig.id = g.max_trig_id
        g.triggers.add(trig.id, trig)

    def detach(self, name: str) -> bool:
        """Removes the trigger name names: "N.name" is the Nth trigger by that name, and a plain name the first; a
        number is the trigger in that place or with that vnum, whichever comes first. False if there's none."""
        from dbat.systems.search import isname
        from dbat.util.ctype import is_digit
        from dbat.util.stringutils import parse_int

        sc = self.owner.script
        if sc is None:
            return False
        by_name = False
        num = 0  # a count, or a trigger's vnum
        dot = name.find(".")
        word = name
        if dot != -1 or not name or not is_digit(name[0]):
            by_name = True
            if dot != -1:
                num = parse_int(name[:dot])
                word = name[dot + 1 :]
        else:
            num = parse_int(word)

        found: Trigger | None = None
        n = 0
        for i in sc.triggers:
            if by_name:
                if isname(word, i.name):
                    n += 1
                    if n >= num:
                        found = i
                        break
            else:
                n += 1
                if n >= num or i.vnum() == trig_vnum(num):
                    found = i
                    break
        if found is None:
            return False
        at = sc.triggers.index(found)
        found.removed_next = sc.triggers[at + 1] if at + 1 < len(sc.triggers) else None
        del sc.triggers[at]
        extract_trigger(self.owner.world, found)
        sc.types = 0
        for t in sc.triggers:
            sc.types |= t.trigger_type
        return True

    def extract(self) -> None:
        """All the owner's triggers taken out of the game, and its script with them."""
        owner = self.owner
        sc = owner.script
        if sc is None:
            return
        owner.script = None
        triggers = list(sc.triggers)
        for at, trig in enumerate(triggers):
            trig.removed_next = triggers[at + 1] if at + 1 < len(triggers) else None
        for trig in triggers:
            trig.owner_gone = True
            extract_trigger(owner.world, trig)
        sc.triggers.clear()

    def assign_from_prototype(self, proto: MobTemplate | ObjectTemplate | Room | None = None) -> None:
        """A new instance's triggers, from its proto_script (copied from proto's first, if given): each attached, or
        logged if it no longer exists."""

        owner = self.owner
        if proto is not None:
            assert not isinstance(owner, Tile), "a tile's triggers are its override's"
            owner.proto_script = list(proto.proto_script)
        g = owner.world
        for vnum in owner.proto_script:
            trigger = g.trigger_prototypes.find(vnum)
            if trigger is None:
                owner.log_missing_trigger(vnum)
                continue
            self.attach(trigger.spawn())


def extract_trigger(g: GameWorld, trig: Trigger) -> None:
    """trig taken out of the game: freed now, or, if a script is running (it may be this trigger), once none is."""
    if trig.wait_event is not None:
        g.scheduler.cancel(trig.wait_event)
        trig.wait_event = None
    assert trig.prototype is not None
    trig.prototype.number -= 1
    g.triggers.remove(trig.id, trig)
    # A running script may be this trigger, or be about to read it, so it can't go yet.
    if g.script_depth > 0:
        trig.extracted = True
        g.extracted_triggers.append(trig)
        return
    # free_trigger(): its memory, which Python frees itself


def free_extracted(g: GameWorld) -> None:
    """Frees the triggers extract_trigger() left, once no script can be using them."""
    if g.script_depth > 0:
        return
    g.extracted_triggers = []


def delete_saved(g: GameWorld, charname: str) -> None:
    """A player's saved script variables, removed."""
    from dbat.storage.players import delete_variables

    delete_variables(charname, g)
