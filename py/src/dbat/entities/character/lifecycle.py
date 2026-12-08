"""Character methods: lifecycle (PYTHON_PORT.md §8.8). A mixin: Character (or MobTemplate, for the
*Template class) inherits it; its methods annotate self as that class, which pyright allows only
with reportGeneralTypeIssues off here."""

# pyright: reportGeneralTypeIssues=false
# ruff: noqa: E501 - made from the C++ one for one (as character_utils.py was)

from __future__ import annotations

from typing import TYPE_CHECKING

from dbat.consts import AdminLevel, Condition, ConnectionState, Position, WearSlot
lazy from dbat.combat.fighting import stop_fighting
lazy from dbat.commands.misc.techniques import handle_multi_merge
lazy from dbat.commands.wizard.world import CmdReturn
lazy from dbat.consts import (
    NO_LAST_TELL,
    SKILL_LANG_COMMON,
    AffFlag,
    MobFlag,
    PlayerFlag,
    act_to,
)
lazy from dbat.dg.registry import unregister_character
lazy from dbat.entities import Character
lazy from dbat.entities.characters import desc_is_playing
lazy from dbat.entities.flags import has_flag, set_flag
lazy from dbat.entities.objects import obj_get_vnum
lazy from dbat.entities.relocate import obj_to_room
lazy from dbat.net.messages import act, act_target
lazy from dbat.races import Race
lazy from dbat.skills import Skill
lazy from dbat.storage.players import save_player
lazy from dbat.storage.rent import delete_if_crash
lazy from dbat.structs import player_special_data
lazy from dbat.systems.class_ import max_age
lazy from dbat.systems.races import set_height_and_weight_by_race
lazy from dbat.util.asserts import nn
lazy from dbat.util.log import mud_log
lazy from dbat.util.rng import rand_number
lazy from dbat.vnum import mob_vnum, obj_vnum, room_vnum

if TYPE_CHECKING:
    pass

__all__ = ["Lifecycle"]


class Lifecycle:
    __slots__ = ()

    def extract(self: Character) -> None:
        """Marks ch to be taken out of the world when the pulse's extractions are finished (finish_extractions()), with
        their charmed followers in the room, whose things they take. Characters stay on the list until then, so that
        loops over it aren't confused."""
        g = self.world
        if self.is_npc():
            if has_flag(self, MobFlag.NOTDEADYET):
                return
            set_flag(self, MobFlag.NOTDEADYET, True)
        else:
            if has_flag(self, PlayerFlag.NOTDEADYET):
                return
            set_flag(self, PlayerFlag.NOTDEADYET, True)

        for fol in self.followers:
            if (
                fol.is_npc()
                and has_flag(fol, AffFlag.CHARM)
                and (fol.in_room == self.in_room or self.in_room == room_vnum(1))
            ):
                # transfer objects to char, if any
                while (obj := fol.inventory.first()) is not None:
                    obj.leave()
                    self.inventory.add(obj)
                # transfer equipment to char, if any
                for i in WearSlot:
                    if fol.equipment[i] is not None:
                        self.inventory.add(nn(fol.equipment.unequip(i)))
                fol.extract()

        g.extractions_pending += 1

    def extract_final(self: Character) -> None:
        """ch out of the world completely, leaving their things behind in their room."""
        g = self.world
        if self.in_room is None:
            mud_log("SYSERR: NOWHERE extracting char {}. ({}, extract_char_final)", self.display_name(), "extract.cpp")
            raise SystemExit(1)
        self._return_switched()
        self._release_ties()
        self._drop_belongings()
        if self.fighting is not None:
            stop_fighting(self)

        for k in g.each_fighting():
            if k.fighting is self:
                stop_fighting(k)

        self.leave()

        if self.is_npc():
            index = g.mob_proto(self.nr) if self.nr is not None else None
            if index is not None:  # prototyped, and still is
                index.number -= 1
            self.forget_attackers()
            self.scripts.extract()
            self.memory = []  # extract_script_mem()
        else:
            save_player(self)
            delete_if_crash(self)

        # If there's a descriptor, they're in the menu now: out of the game, and not to be found by id, until they
        # enter it again.
        if self.is_npc() or self.desc is None:
            self.free()
        else:
            unregister_character(self)

    def _return_switched(self: Character) -> None:
        """Whoever switched into or out of ch put back in their own body, or (with no body to go back to) at the
        menu, booting anyone logging in as ch."""
        g = self.world
        # We're booting the character of someone who has switched so first we need to stuff them back into their own
        # body. This will set ch.desc we're checking below this loop to the proper value.
        if not self.is_npc() and self.desc is None:
            for d in g.each_connection():
                if d.original is self:
                    CmdReturn.run(nn(d.character))
                    break

        if self.desc is not None:
            # This time we're extracting the body someone has switched into (not the body of someone switching as above)
            # so we need to put the switcher back to their own body. If this body is not possessed, the owner won't have
            # a body after the removal so dump them to the main menu.
            if self.desc.original is not None:
                CmdReturn.run(self)
            else:
                # Now we boot anybody trying to log in with the same character, to help guard against duping.
                # CON_DISCONNECT is used to close a descriptor without extracting the d.character associated with it, for
                # being link-dead, so we want CON_CLOSE to clean everything up.
                for d in g.each_connection():
                    if d is self.desc:
                        continue
                    if d.character is not None and self.idnum == d.character.idnum:
                        d.state = ConnectionState.CLOSE
                self.desc.state = ConnectionState.MENU
                self.desc.send(g.config_info.operation.MENU)

    def _release_ties(self: Character) -> None:
        """ch let go of everyone ch is tied to, and they of ch: followers, seats, clones, homing attacks, mind links,
        grapples, carrying, dragging, defending, blocking and absorbing."""
        g = self.world
        # On with the character's assets...
        if self.follower_ids or self.master is not None:
            self.drop_followers()

        chair = self.sits
        if chair is not None:
            chair.sitting = None
            self.sits = None

        if self.is_npc() and self.mob_vnum() == mob_vnum(25) and self.original is not None:
            handle_multi_merge(self)
        if not self.is_npc() and self.clones > 0:
            for clone in g.each_character():
                if clone.is_npc() and clone.mob_vnum() == mob_vnum(25) and clone.original is self:
                    handle_multi_merge(clone)

        self._purge_homing_on_extract()

        mind = self.mindlink
        if mind is not None:
            mind.mindlink = None
            self.mindlink = None

        from dbat.commands.movement import carry_drop
        from dbat.net.messages import act, act_target

        if (grappling := self.grappling) is not None:
            act("@WYou stop grappling with @C$N@W!@n", True, self, None, grappling, act_target(act_to.actor))
            act("@C$n@W stops grappling with @c$N@W!@n", True, self, None, grappling, act_target(act_to.room))
            self.release_held()
        if (grappled := self.grappled) is not None:
            act("@WYou stop being grappled with by @C$N@W!@n", True, self, None, grappled, act_target(act_to.actor))
            act("@C$n@W stops being grappled with by @c$N@W!@n", True, self, None, grappled, act_target(act_to.room))
            self.break_hold()

        if self.carried_character() is not None:
            carry_drop(self, 3)
        if (carrier := self.carrier()) is not None:
            carry_drop(carrier, 3)

        if self.poisonby is not None:
            self.poisonby = None

        if (drag := self.drag) is not None:
            act("@WYou stop dragging @C$N@W!@n", True, self, None, drag, act_target(act_to.actor))
            act("@C$n@W stops dragging @c$N@W!@n", True, self, None, drag, act_target(act_to.room))
            drag.dragged = None
            self.drag = None
        if (dragger := self.dragged) is not None:
            act("@WYou stop being dragged by @C$N@W!@n", True, self, None, dragger, act_target(act_to.actor))
            act("@C$n@W stops being dragged by @c$N@W!@n", True, self, None, dragger, act_target(act_to.room))
            dragger.drag = None
            self.dragged = None

        if (defender := self.defender) is not None:
            defender.defending = None
            self.defender = None
        if (defending := self.defending) is not None:
            defending.defender = None
            self.defending = None

        if (blocked := self.blocked) is not None:
            blocked.blocks = None
            self.blocked = None
        if (blocks := self.blocks) is not None:
            blocks.blocked = None
            self.blocks = None
        if (absorbing := self.absorbing) is not None:
            absorbing.absorbby = None
            self.absorbing = None
        if (absorbby := self.absorbby) is not None:
            absorbby.absorbing = None
            self.absorbby = None

    def _drop_belongings(self: Character) -> None:
        """What ch carries and wears, left in ch's room."""
        g = self.world
        # transfer objects to room, if any
        while self.carrying:
            obj = g.objects.find(self.carrying.newest())
            assert obj is not None
            obj.leave()
            obj_to_room(obj, self.in_room)

        # transfer equipment to room, if any
        for i in WearSlot:
            if self.equipment[i] is not None:
                obj_to_room(self.equipment.unequip(i), self.in_room)

    def free(self: Character) -> None:
        """(characters.cpp) What is left of an extracted character, released."""
        g = self.world
        # first: removing an affect can change skills, which live in the player data freed below
        while self.affected:
            self.remove_affect(self.affected[0])
        self.scripts.extract()
        if self.desc is not None:
            self.desc.character = None
        unregister_character(self)  # if it is the one registered under its id
        g.combat_list.remove(self.id, self)
        self.unlink_from_affect_list()

    def _purge_homing_on_extract(self: Character) -> None:
        """(character_utils.cpp) The homing attacks in ch's room that were after ch, or ch's, fly off."""
        g = self.world
        r = g.room(self.in_room)
        if r is None:
            return
        for id_ in r.contents.ids():
            obj = g.objects.find(id_)
            if obj is None or obj_get_vnum(obj) not in (obj_vnum(80), obj_vnum(81)):
                continue
            if obj.target is self or obj.user is self:
                act("$p @wloses its target and flies off into the distance.@n", True, None, obj, None,
                    act_target(act_to.room))  # fmt: skip
                obj.extract()

    def reset(self: Character) -> None:
        """A character as it enters the game: nowhere, holding and following nothing, standing."""
        g = self.world
        self.worn.clear()
        self.follower_ids.clear()
        self.master = None
        self.in_room = None
        self.carrying.clear()
        self.fighting = None
        self.position = Position.STANDING
        self.mob_specials.default_pos = Position.STANDING
        self.carry_weight = 0
        self.carry_items = 0
        self.time.logon = g.now()
        self.last_tell = NO_LAST_TELL

    def init_new_player(self: Character) -> None:
        """A new player's starting state, as character creation leaves it."""
        g = self.world
        from dbat.systems.local_limits import set_title
        from dbat.systems.rent import save_belongings

        # create a player_special structure
        if self.player_specials is None:
            self.player_specials = player_special_data()

        self.admlevel = AdminLevel.MORTAL
        self.absorbs = 0
        self.absorbing = None
        self.absorbby = None
        self.sits = None
        self.blocked = None
        self.blocks = None

        # If this is our first player make him LVL_IMPL.
        if g.top_of_p_table == 0:
            self.set_admin_level(AdminLevel.IMPLEMENTOR)
            # The implementor never goes through do_start().
            self.baseki = 1000
            self.basepl = 1000
            self.basest = 1000

        set_title(self, "")
        self.short_descr = ""
        self.long_descr = ""
        self.description = ""

        self.time.created = g.now()
        self.time.logon = self.time.created
        self.time.maxage = self.time.birth + max_age(self)
        self.time.played = 0

        self.hometown = room_vnum(1)
        self.armor = 0

        set_height_and_weight_by_race(self)

        i = g.player_index(self.display_name())
        if i != -1:
            g.top_idnum += 1
            self.idnum = g.top_idnum
            g.player_table[i].id = self.idnum
        else:
            mud_log("SYSERR: init_char: Character '{}' not found in player table.", self.display_name())

        for i in Skill:
            self.set_skill_base(i, 0 if self.admlevel < AdminLevel.IMPLEMENTOR else 100)
            self.set_skill_mod(i, 0)

        self.affected_by = AffFlag(0)

        for i in Condition:
            # admin_set() above may have made it the implementor (pyright keeps the narrowing across that call)
            self.set_condition(i, -1 if self.admlevel == AdminLevel.IMPLEMENTOR else 24)  # pyright: ignore[reportUnnecessaryComparison]

        self.load_room = None
        self.set_speaking(SKILL_LANG_COMMON)
        self.feat_points = 1
        # initialize plrobjs so it doesn't complain on startup.
        save_belongings(self)

    def roll_mob_stats(self: Character) -> None:
        """An E mob's abilities, rolled for its level and race."""
        g = self.world
        start = int(self.total_level() * 0.5)
        finish = self.total_level()
        if finish < 20:
            finish = 20
        a = self.real_abils

        def roll(lo: int, hi: int) -> int:
            return rand_number(g, lo, hi)

        # each in the order the C++ rolls them: str, intel, wis, dex, con, cha
        if not self.is_humanoid():
            a.str = roll(start, finish)
            a.intel = roll(start, finish) - 30
            a.wis = roll(start, finish) - 30
            a.dex = roll(start + 5, finish)
            a.con = roll(start + 5, finish)
            a.cha = roll(start, finish)
        elif self.race is Race.SAIYAN:
            a.str = roll(start + 10, finish)
            a.intel = roll(start, finish - 10)
            a.wis = roll(start, finish - 5)
            a.dex = roll(start, finish)
            a.con = roll(start + 5, finish)
            a.cha = roll(start + 5, finish)
        elif self.race is Race.KONATSU:
            a.str = roll(start, finish - 10)
            a.intel = roll(start, finish)
            a.wis = roll(start, finish)
            a.dex = roll(start + 10, finish)
            a.con = roll(start, finish)
            a.cha = roll(start, finish)
        elif self.race is Race.ANDROID:
            a.str = roll(start, finish)
            a.intel = roll(start, finish)
            a.wis = roll(start, finish - 10)
            a.dex = roll(start, finish)
            a.con = roll(start, finish)
            a.cha = roll(start, finish)
        elif self.race is Race.MAJIN:
            a.str = roll(start, finish)
            a.intel = roll(start, finish - 10)
            a.wis = roll(start, finish - 5)
            a.dex = roll(start, finish)
            a.con = roll(start + 15, finish)
            a.cha = roll(start, finish)
        elif self.race is Race.TRUFFLE:
            a.str = roll(start, finish - 10)
            a.intel = roll(start + 15, finish)
            a.wis = roll(start, finish)
            a.dex = roll(start, finish)
            a.con = roll(start, finish)
            a.cha = roll(start, finish)
        elif self.race is Race.ICER:
            a.str = roll(start + 5, finish)
            a.intel = roll(start, finish)
            a.wis = roll(start, finish)
            a.dex = roll(start, finish)
            a.con = roll(start, finish)
            a.cha = roll(start + 10, finish)
        else:
            a.str = roll(start, finish)
            a.intel = roll(start, finish)
            a.wis = roll(start, finish)
            a.dex = roll(start, finish)
            a.con = roll(start, finish)
            a.cha = roll(start, finish)

        # held to 100, and one under 5 rerolled from 5 to 8, in this order (dex last)
        for name in ("str", "intel", "wis", "con", "cha", "dex"):
            v = getattr(a, name)
            if v > 100:
                setattr(a, name, 100)
            elif v < 5:
                setattr(a, name, roll(5, 8))

    def roll_dragon_level(self: Character) -> None:
        """A dragon's level: the players' average, or a roll if there are none."""
        g = self.world
        level = count = 0
        for _, d in g.descriptors.visit():
            if desc_is_playing(d) and d.character is not None and d.character.admlevel < AdminLevel.IMMORTAL:
                level += d.character.total_level()
                count += 1
        level = level // count if level > 0 and count > 0 else rand_number(g, 60, 110)
        if level < 50:
            level = rand_number(g, 40, 60)
        self.race_level = 0
        self.race_level = level + rand_number(g, 5, 20)
