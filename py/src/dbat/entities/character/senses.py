"""Character methods: senses (PYTHON_PORT.md §8.8). A mixin: Character (or MobTemplate, for the
*Template class) inherits it; its methods annotate self as that class, which pyright allows only
with reportGeneralTypeIssues off here."""

# pyright: reportGeneralTypeIssues=false
# ruff: noqa: E501 - made from the C++ one for one (as character_utils.py was)

from __future__ import annotations

from typing import TYPE_CHECKING

from dbat.consts import AdminLevel, ConnectionState, Mutation
lazy from dbat.consts import AffFlag, ExtraFlag, PlayerFlag, PrefFlag
lazy from dbat.entities import Character, Object
lazy from dbat.entities.flags import has_flag, set_flag
lazy from dbat.entities.room_utils import room_is_light
lazy from dbat.races import Race
lazy from dbat.skills import Skill
lazy from dbat.util.formatting import str_format

if TYPE_CHECKING:
    pass

__all__ = ["Senses"]


class Senses:
    __slots__ = ()

    def _light_ok(self: Character) -> bool:
        g = self.world
        return (
            not has_flag(self, AffFlag.BLIND)
            and not has_flag(self, PlayerFlag.EYEC)
            and (
                room_is_light(g, self.in_room)
                or has_flag(self, AffFlag.INFRAVISION)
                or self.has_mutation(Mutation.INFRAVISION)
                or has_flag(self, PlayerFlag.AURALIGHT)
            )
        )

    def _invisibility_ok(self: Character, obj: Character) -> bool:
        return not has_flag(obj, AffFlag.INVISIBLE) or has_flag(self, AffFlag.DETECT_INVIS)

    def _mortal_can_see(self: Character, obj: Character) -> bool:
        return self._light_ok() and self._invisibility_ok(obj)

    def _immortal_can_see(self: Character, obj: Character) -> bool:
        return self._mortal_can_see(obj) or (not self.is_npc() and has_flag(self, PrefFlag.HOLYLIGHT))

    def _invisibility_ok_object(self: Character, obj: Object) -> bool:
        return ExtraFlag.INVISIBLE not in obj.extra_flags or has_flag(self, AffFlag.DETECT_INVIS)

    def _can_see_object_carrier(self: Character, obj: Object) -> bool:
        return (obj.carried_by is None or self.can_see(obj.carried_by)) and (
            obj.worn_by is None or self.can_see(obj.worn_by)
        )

    def can_see(self: Character, obj: Character) -> bool:
        """Whether sub can see obj: itself always; otherwise by obj's invisibility level, the light, and hiding."""
        return self is obj or (
            self.admlevel >= (0 if obj.is_npc() else obj.invis_level)
            and self._immortal_can_see(obj)
            and (not has_flag(obj, AffFlag.HIDE) or self.admlevel >= AdminLevel.IMMORTAL)
        )

    def can_see_object(self: Character, obj: Object) -> bool:
        mort = (
            (self._light_ok() or obj.carried_by is self or obj.worn_by is not None)
            and self._invisibility_ok_object(obj)
            and self._can_see_object_carrier(obj)
        )
        return mort or (not self.is_npc() and has_flag(self, PrefFlag.HOLYLIGHT))

    def can_see_in_dark(self: Character) -> bool:
        return (
            has_flag(self, AffFlag.INFRAVISION)
            or (not self.is_npc() and has_flag(self, PrefFlag.HOLYLIGHT))
            or self.has_mutation(Mutation.INFRAVISION)
            or has_flag(self, PlayerFlag.AURALIGHT)
        )

    def sense_location(self: Character) -> str:
        """The name of the place where ch is, by its zone (and room), as a sense or a scouter tells it."""
        g = self.world
        room = self.in_room
        zone = g.zone_holding(room)
        if zone is None or room is None:
            return "Unknown."
        ranges = _PLACE_NAMES.get(zone.place())  # by the zone's place among the zones, not its vnum (quirk S1)
        if ranges is None:
            return "Unknown."
        return next(name for below, name in ranges if below is None or room.value < below)

    def introduced_name(self: Character, vict: Character | None) -> str:
        """What ch knows vict as, by their introductions file: the last line naming vict (quirk: a line short of a word
        keeps the last line's, as sscanf() left them), or vict's apparent race."""
        from dbat.storage.players import introduced_name

        if vict is None or vict is self:
            return ""
        if self.is_npc() or vict.is_npc():
            return vict.apparent_race_name(True)
        known = introduced_name(self, vict)
        return known if known is not None else vict.apparent_race_name(True)

    def unintroduced_description(self: Character) -> str:
        """How ch looks to someone it hasn't been introduced to: "a male saiyan"."""
        from dbat.util.stringutils import AN

        if self.is_npc():  # How the hell...
            return "IAMERROR"
        sex = self.male_female()
        race = self.apparent_race_name(True)
        if self.race is Race.HALFBREED:
            if self.racial_preference() == 1:
                race = "human"
            elif self.racial_preference() == 2:
                race = "saiyan"
        elif self.race is Race.ANDROID:
            if self.racial_preference() == 1:
                race = "android"
            elif self.racial_preference() == 2:
                race = "human"
            elif self.racial_preference() == 3:
                race = "robotic-humanoid"
        return str_format("{} {} {}", AN(sex), sex, race)

    def name_seen_by(self: Character, vict: Character) -> str:
        """What vict sees ch as: its true race through a disguise, Someone, how it looks before an introduction, the
        name vict knows it by, or its name."""
        from dbat.storage.players import intro_known

        disguised = has_flag(self, PlayerFlag.DISGUISED)
        if disguised and not (vict.admlevel >= AdminLevel.IMMORTAL or vict.is_npc()):
            return self.true_race_name()
        if not vict.can_see(self):
            return "Someone"
        introd = (
            vict is self
            or intro_known(vict, self) == 1
            or (
                self.is_npc()
                or vict.is_npc()
                or (vict.admlevel >= AdminLevel.IMMORTAL or self.admlevel >= AdminLevel.IMMORTAL)
            )
        )
        if not introd:
            return self.unintroduced_description()
        iswiz = (
            self is vict
            or self.admlevel >= AdminLevel.IMMORTAL
            or vict.admlevel >= AdminLevel.IMMORTAL
            or vict.is_npc()
            or self.is_npc()
        )
        if not iswiz:
            return vict.introduced_name(self)
        return self.display_name()  # empty for a mob with no short description

    def apparent_race_name(self: Character, capitalized: bool) -> str:
        """The race ch seems to be: a Hoshijin's mimicked one, a halfbreed's or android's chosen look, a Saiyan with a
        hidden tail as a human."""
        apparent = self.race
        if apparent == Race.HOSHIJIN:
            if self.mimic is not None:
                apparent = self.mimic
        elif apparent == Race.HALFBREED:
            pref = self.racial_preference()
            if pref == 1:
                apparent = Race.HUMAN
            elif pref == 2:
                apparent = Race.SAIYAN
        elif apparent == Race.ANDROID:
            pref = self.racial_preference()
            if pref == 2:
                apparent = Race.HUMAN
            elif pref == 3:
                return "Robotic-Humanoid" if capitalized else "robotic-humanoid"
        elif apparent == Race.SAIYAN and has_flag(self, PlayerFlag.TAILHIDE):
            apparent = Race.HUMAN
        return apparent.pc_name if capitalized else apparent.lower_name

    def reveal_hiding(self: Character, type_: int) -> None:
        """Whether what ch did gave away their hiding spot: 0 surely, 1 by a roll, 2 to a player who spots them, 3 a
        scouter's beeping heard, 4 surely and quietly."""
        g = self.world
        from dbat.consts import act_to
        from dbat.net.messages import act, act_target
        from dbat.util.rng import axion_dice, rand_number

        if self.is_npc() or not has_flag(self, AffFlag.HIDE):
            return
        rand1 = rand_number(g, -5, 5)
        rand2 = rand_number(g, -5, 5)
        bonus = 10 if has_flag(self, AffFlag.LIQUEFIED) else 0
        revealed = "@MYou feel as though what you just did may have revealed your hiding spot...@n"
        if type_ == 0:
            act(revealed, True, self, None, None, act_target(act_to.actor))
            act("@M$n moves a little and you notice them!@n", True, self, None, None, act_target(act_to.room))
            set_flag(self, AffFlag.HIDE, False)
        elif type_ == 1:
            if self.skill(Skill.HIDE) + bonus < axion_dice(g, 0):
                act(revealed, True, self, None, None, act_target(act_to.actor))
                act("@M$n moves a little and you notice them!@n", True, self, None, None, act_target(act_to.room))
                set_flag(self, AffFlag.HIDE, False)
        elif type_ == 2:
            for d in g.each_connection():
                if d.state != ConnectionState.PLAYING:
                    continue
                tch = d.character
                assert tch is not None
                if tch is self or tch.in_room != self.in_room:
                    continue
                if tch.skill(Skill.SPOT) + rand1 >= self.skill(Skill.HIDE) + rand2:
                    set_flag(self, AffFlag.HIDE, False)
                    act("@M$N seems to notice you!@n", True, self, None, tch, act_target(act_to.actor))
                    act(
                        "@MYou notice $n's movements reveal $s hiding spot!@n",
                        True,
                        self,
                        None,
                        tch,
                        act_target(act_to.vict),
                    )
                    act("@MYou notice $N look keenly somewhere nearby. At that spot you see $n hiding!@n", True, self, None,
                        tch, act_target(act_to.notvict))  # fmt: skip
                    return
        elif type_ == 3:
            act("@MThe scouter makes some beeping sounds as you tinker with its buttons.@n", True, self, None, None,
                act_target(act_to.actor))  # fmt: skip
            for d in g.each_connection():
                if d.state != ConnectionState.PLAYING:
                    continue
                tch = d.character
                assert tch is not None
                if tch is self or tch.in_room != self.in_room:
                    continue
                if tch.skill(Skill.LISTEN) > axion_dice(g, 0):
                    act("@MYou notice some beeping sounds that sound really close by.@n", True, self, None, tch,
                        act_target(act_to.vict))  # fmt: skip
                    break
        elif type_ == 4:
            set_flag(self, AffFlag.HIDE, False)


# What a sense or a scouter calls each place: by the zone's place among the zones, the names of its rooms as
# (below, name) ranges, the first whose `below` is past the room's vnum (None: the rest)
type _Ranges = tuple[tuple[int | None, str], ...]


def _expand(places: tuple[tuple[tuple[int, ...] | int, _Ranges | str], ...]) -> dict[int, _Ranges]:
    out: dict[int, _Ranges] = {}
    for keys, ranges in places:
        for key in keys if isinstance(keys, tuple) else (keys,):
            out[key] = ((None, ranges),) if isinstance(ranges, str) else ranges
    return out


_PLACE_NAMES = _expand((
    (2, "East of Nexus City"),
    ((3, 4, 5, 6, 7), ((795, "Nexus City"), (None, "South Ocean"))),
    ((8, 9, 10, 11), ((1133, "South Ocean"), (1179, "Nexus Field"), (None, "Cherry Blossom Mountain"))),
    ((12, 13), ((1287, "Cherry Blossom Mountain"), (None, "Sandy Desert"))),
    (14, ((1428, "Sandy Desert"), (1484, "Northern Plains"), (1496, "Korin's Tower"), (None, "Kami's Lookout"))),
    (15, ((1577, "Kami's Lookout"), (1580, "Northern Plains"), (1589, "Kami's Lookout"), (None, "Shadow Forest"))),
    (16, "Shadow Forest"),
    ((17, 18), ((1715, "Decrepit Area"), (None, "Inside Cherry Blossom Mountain"))),
    (19, "West City"),
    (20, ((2012, "West City"), (2071, "Silver Mine"), (None, "West City"))),
    (21, ((2141, "West City"), (None, "Hercule Beach"))),
    (22, "Vegetos City"),
    ((23, 24), ((2334, "Vegetos City"), (2463, "Vegetos Palace"), (None, "Vegetos City"))),
    ((25, 26), ((2616, "Blood Dunes"), (None, "Ancestral Mountains"))),
    (27, ((2709, "Ancestral Mountains"), (2736, "Destopa Swamp"), (None, "Swamp Base"))),
    (28, "Pride Forest"),
    ((29, 30, 31), "Pride Tower"),
    (32, "Ruby Cave"),
    (34, "Utatlan City"),
    (35, "Zenith Jungle"),
    ((40, 41, 42), "Ice Crown City"),
    (43, ((4351, "Ice Highway"), (None, "Topica Snowfield"))),
    ((44, 45), "Glug's Volcano"),
    ((46, 47), "Platonic Sea"),
    (48, "Slave City"),
    (49, ((4915, "Descent Down Icecrown"), (4916, "Ice Highway"), (4994, "Topica Snowfield"), (None, "Ice Highway"))),
    (50, "Mirror Shard Maze"),
    (51, ((5150, "Acturian Woods"), (5165, "Desolate Demesne"), (None, "Chateau Ishran"))),
    (52, "Wyrm Spine Mountain"),
    ((53, 54), "Aromina Hunting Preserve"),
    (55, "Cloud Ruler Temple"),
    (56, "Koltoan Mine"),
    (78, "Orium Cave"),
    (79, "Crystalline Forest"),
    ((80, 81, 82), "Tiranoc City"),
    (83, "Great Oroist Temple"),
    (84, ((8447, "Elsthuan Forest"), (None, "Mazori Farm"))),
    (85, "Dres"),
    (86, "Colvian Farm"),
    (87, "Saint Alucia"),
    (88, ((8847, "Meridius Memorial"), (None, "Battlefields"))),
    (89, ((8954, "Desert of Illusion"), (None, "Plains of Confusion"))),
    (90, "Shadowlas Temple"),
    (92, "Turlon Fair"),
    (97, "Wetlands"),
    (98, ((9855, "Wetlands"), (9866, "Kerberos"), (None, "Shaeras Mansion"))),
    (99, ((9907, "Slavinos Ravine"), (9960, "Kerberos"), (None, "Furian Citadel"))),
    (tuple(range(100, 116)), "Namekian Wilderness"),
    (116, ((11672, "Senzu Village"), (11673, "Guru's House"), (11698, "Senzu Village"), (None, "Guru's House"))),
    ((117, 118, 119), "Crystalline Cave"),
    (120, "Haven City"),
    (121, ((12103, "Haven City"), (None, "Serenity Lake"))),
    (122, "Serenity Lake"),
    (123, "Kaiju Forest"),
    (124, ((12480, "Ortusian Temple"), (None, "Silent Glade"))),
    (125, "Near Serenity Lake"),
    ((130, 131), ((13153, "Satan City"), (13154, "West City"), (13155, "Nexus City"), (None, "South Ocean"))),
    (132, ((13232, "Frieza's Ship"), (None, "Namekian Wilderness"))),
    (133, "Elder Village"),
    (134, "Satan City"),
    (140, "Yardra City"),
    (141, "Jade Forest"),
    (142, "Jade Cliff"),
    (143, "Mount Valaria"),
    ((149, 150), "Aquis City"),
    ((151, 152, 153), "Kanassan Ocean"),
    (154, "Kakureta Village"),
    (155, "Captured Aether City"),
    (156, "Yunkai Pirate Base"),
    ((160, 161), "Janacre"),
    (165, "Arlian Wasteland"),
    (166, "Arlian Mine"),
    (167, "Kilnak Caverns"),
    (168, "Kemabra Wastes"),
    (169, "Dark of Arlia"),
    (174, "Fistarl Volcano"),
    ((175, 176), "Cerria Colony"),
    (182, "Below Tiranoc"),
    (196, "Ancient Castle"),
))  # fmt: skip
