"""Character methods: senses (PYTHON_PORT.md §8.8). A mixin: Character (or MobTemplate, for the
*Template class) inherits it; its methods annotate self as that class, which pyright allows only
with reportGeneralTypeIssues off here."""

# pyright: reportGeneralTypeIssues=false
# ruff: noqa: E501 - made from the C++ one for one (as character_utils.py was)

from __future__ import annotations

from typing import TYPE_CHECKING

from dbat.consts import AdminLevel, ConnectionState
lazy from dbat.consts import INTRO_FILE, SENSE_FILE, AffFlag, ExtraFlag, PlayerFlag, PrefFlag
lazy from dbat.entities import Character, Object
lazy from dbat.entities.flags import has_flag, set_flag
lazy from dbat.entities.room_utils import room_is_light
lazy from dbat.races import Race
lazy from dbat.skills import Skill
lazy from dbat.util.formatting import str_format
lazy from dbat.util.log import mud_log
lazy from dbat.util.stringutils import str_eq_nocase
lazy from dbat.vnum import opt_gt, opt_lt, raw_or_none, room_vnum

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
                or (self.race is Race.MUTANT and self.has_genome(4))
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
            or (self.race is Race.MUTANT and (self.genome[0] == 4 or self.genome[1] == 4))
            or has_flag(self, PlayerFlag.AURALIGHT)
        )

    def create_sense_memory(self: Character) -> None:
        from dbat.db.fileop import player_path
        from dbat.io.writer import text_writer

        path = player_path(SENSE_FILE, self.display_name())
        if path is None:
            return
        out = text_writer(path, True)
        out.write("0\n")
        if not out.commit():
            mud_log("ERROR: could not save sense memory of, {}, to filename, {}.", self.display_name(), path)

    def read_sense_memory(self: Character, vict: Character | None) -> int:
        """Whether ch has sensed vict before (1) or not (0), or has no sense file (2)."""
        from dbat.db.fileop import player_path
        from dbat.io.load_error import load_error
        from dbat.io.reader import line_cursor, scan_ints, text_reader

        if vict is None:
            mud_log("Noone.")
            return 0
        path = player_path(SENSE_FILE, self.display_name())
        if path is None:
            self.create_sense_memory()
            return 2
        try:
            file = text_reader.open(path)
        except load_error:
            return 2
        if vict is self:
            return 0
        known = False
        idnums = [-1337]  # a player's id or a mob's vnum
        lines = line_cursor(file)
        while not lines.eof:
            lines.next()
            scan_ints(lines.line.split("\0", 1)[0], idnums)
            if vict.is_npc():
                if idnums[0] == raw_or_none(vict.mob_vnum()):
                    known = True
            elif idnums[0] == vict.id:
                known = True
        return 1 if known else 0

    def write_sense_memory(self: Character, vict: Character) -> None:
        """This writes a player's sense memory to file: vict, remembered last."""
        from dbat.db.fileop import player_path
        from dbat.io.load_error import load_error
        from dbat.io.reader import line_cursor, scan_ints, text_reader
        from dbat.io.writer import text_writer

        id_sample = [0]

        # Read Sense File
        path = player_path(SENSE_FILE, self.display_name())
        if path is None:
            self.create_sense_memory()
            return
        try:
            file = text_reader.open(path)
        except load_error:
            return
        # At least 498 ids are read, the last one standing in for those past the end (quirk); a file of more lines than
        # that is read whole, where the old fixed list ran past its end
        idnums: list[int] = []
        lines = line_cursor(file)
        while not lines.eof or len(idnums) < 498:
            lines.next()
            scan_ints(lines.line.split("\0", 1)[0], id_sample)
            idnums.append(id_sample[0])

        # Write Sense File
        remembered = raw_or_none(vict.mob_vnum()) if vict.is_npc() else vict.id
        out = text_writer(path, True)
        for x in range(len(idnums)):
            if (x == 0 or idnums[x - 1] != idnums[x]) and idnums[x] != remembered:
                out.print("{:d}\n", idnums[x])

        out.print("{:d}\n", remembered)

        if not out.commit():
            mud_log("ERROR: could not save sense memory file, {}, to filename, {}.", self.display_name(), path)

    def sense_location(self: Character) -> str:
        """The name of the place where ch is, by its zone (and room), as a sense or a scouter tells it."""
        g = self.world
        from dbat.olc.genzon import find_zone_by_thing

        message: str = ""  # a place none of the cases name
        roomnum = self.in_room
        zone = find_zone_by_thing(g, roomnum)
        num = zone.place() if zone is not None else -1  # no zone: zone_place()'s -1
        if num == 2:
            message = "East of Nexus City"
        elif num in (3, 4, 5, 6, 7):
            message = "Nexus City" if opt_lt(roomnum, room_vnum(795)) else "South Ocean"
        elif num in (8, 9, 10, 11):
            if opt_lt(roomnum, room_vnum(1133)):
                message = "South Ocean"
            elif opt_lt(roomnum, room_vnum(1179)):
                message = "Nexus Field"
            else:
                message = "Cherry Blossom Mountain"
        elif num in (12, 13):
            message = "Cherry Blossom Mountain" if opt_lt(roomnum, room_vnum(1287)) else "Sandy Desert"
        elif num == 14:
            if opt_lt(roomnum, room_vnum(1428)):
                message = "Sandy Desert"
            elif opt_lt(roomnum, room_vnum(1484)):
                message = "Northern Plains"
            elif opt_lt(roomnum, room_vnum(1496)):
                message = "Korin's Tower"
            else:
                message = "Kami's Lookout"
        elif num == 15:
            if opt_lt(roomnum, room_vnum(1577)):
                message = "Kami's Lookout"
            elif opt_lt(roomnum, room_vnum(1580)):
                message = "Northern Plains"
            elif opt_lt(roomnum, room_vnum(1589)):
                message = "Kami's Lookout"
            else:
                message = "Shadow Forest"
        elif num == 16:
            message = "Shadow Forest"
        elif num in (17, 18):
            message = "Decrepit Area" if opt_lt(roomnum, room_vnum(1715)) else "Inside Cherry Blossom Mountain"
        elif num == 19:
            message = "West City"
        elif num == 20:
            if opt_lt(roomnum, room_vnum(2012)) or opt_gt(roomnum, room_vnum(2070)):
                message = "West City"
            else:
                message = "Silver Mine"
        elif num == 21:
            message = "West City" if opt_lt(roomnum, room_vnum(2141)) else "Hercule Beach"
        elif num == 22:
            message = "Vegetos City"
        elif num in (23, 24):
            if opt_lt(roomnum, room_vnum(2334)) or opt_gt(roomnum, room_vnum(2462)):
                message = "Vegetos City"
            else:
                message = "Vegetos Palace"
        elif num in (25, 26):
            message = "Blood Dunes" if opt_lt(roomnum, room_vnum(2616)) else "Ancestral Mountains"
        elif num == 27:
            if opt_lt(roomnum, room_vnum(2709)):
                message = "Ancestral Mountains"
            elif opt_lt(roomnum, room_vnum(2736)):
                message = "Destopa Swamp"
            else:
                message = "Swamp Base"
        elif num == 28:
            message = "Pride Forest"
        elif num in (29, 30, 31):
            message = "Pride Tower"
        elif num == 32:
            message = "Ruby Cave"
        elif num == 34:
            message = "Utatlan City"
        elif num == 35:
            message = "Zenith Jungle"
        elif num in (40, 41, 42):
            message = "Ice Crown City"
        elif num == 43:
            message = "Ice Highway" if opt_lt(roomnum, room_vnum(4351)) else "Topica Snowfield"
        elif num in (44, 45):
            message = "Glug's Volcano"
        elif num in (46, 47):
            message = "Platonic Sea"
        elif num == 48:
            message = "Slave City"
        elif num == 49:
            if opt_lt(roomnum, room_vnum(4915)):
                message = "Descent Down Icecrown"
            elif roomnum != room_vnum(4915) and opt_lt(roomnum, room_vnum(4994)):
                message = "Topica Snowfield"
            else:
                message = "Ice Highway"
        elif num == 50:
            message = "Mirror Shard Maze"
        elif num == 51:
            if opt_lt(roomnum, room_vnum(5150)):
                message = "Acturian Woods"
            elif opt_lt(roomnum, room_vnum(5165)):
                message = "Desolate Demesne"
            else:
                message = "Chateau Ishran"
        elif num == 52:
            message = "Wyrm Spine Mountain"
        elif num in (53, 54):
            message = "Aromina Hunting Preserve"
        elif num == 55:
            message = "Cloud Ruler Temple"
        elif num == 56:
            message = "Koltoan Mine"
        elif num == 78:
            message = "Orium Cave"
        elif num == 79:
            message = "Crystalline Forest"
        elif num in (80, 81, 82):
            message = "Tiranoc City"
        elif num == 83:
            message = "Great Oroist Temple"
        elif num == 84:
            message = "Elsthuan Forest" if opt_lt(roomnum, room_vnum(8447)) else "Mazori Farm"
        elif num == 85:
            message = "Dres"
        elif num == 86:
            message = "Colvian Farm"
        elif num == 87:
            message = "Saint Alucia"
        elif num == 88:
            message = "Meridius Memorial" if opt_lt(roomnum, room_vnum(8847)) else "Battlefields"
        elif num == 89:
            message = "Desert of Illusion" if opt_lt(roomnum, room_vnum(8954)) else "Plains of Confusion"
        elif num == 90:
            message = "Shadowlas Temple"
        elif num == 92:
            message = "Turlon Fair"
        elif num == 97:
            message = "Wetlands"
        elif num == 98:
            if opt_lt(roomnum, room_vnum(9855)):
                message = "Wetlands"
            elif opt_lt(roomnum, room_vnum(9866)):
                message = "Kerberos"
            else:
                message = "Shaeras Mansion"
        elif num == 99:
            if opt_lt(roomnum, room_vnum(9907)):
                message = "Slavinos Ravine"
            elif opt_lt(roomnum, room_vnum(9960)):
                message = "Kerberos"
            else:
                message = "Furian Citadel"
        elif num in (100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112, 113, 114, 115):
            message = "Namekian Wilderness"
        elif num == 116:
            if opt_lt(roomnum, room_vnum(11672)) or (
                opt_gt(roomnum, room_vnum(11672)) and opt_lt(roomnum, room_vnum(11698))
            ):
                message = "Senzu Village"
            else:
                message = "Guru's House"
        elif num in (117, 118, 119):
            message = "Crystalline Cave"
        elif num == 120:
            message = "Haven City"
        elif num == 121:
            message = "Haven City" if opt_lt(roomnum, room_vnum(12103)) else "Serenity Lake"
        elif num == 122:
            message = "Serenity Lake"
        elif num == 123:
            message = "Kaiju Forest"
        elif num == 124:
            message = "Ortusian Temple" if opt_lt(roomnum, room_vnum(12480)) else "Silent Glade"
        elif num == 125:
            message = "Near Serenity Lake"
        elif num in (130, 131):
            if opt_lt(roomnum, room_vnum(13153)):
                message = "Satan City"
            elif roomnum == room_vnum(13153):
                message = "West City"
            elif roomnum == room_vnum(13154):
                message = "Nexus City"
            else:
                message = "South Ocean"
        elif num == 132:
            message = "Frieza's Ship" if opt_lt(roomnum, room_vnum(13232)) else "Namekian Wilderness"
        elif num == 133:
            message = "Elder Village"
        elif num == 134:
            message = "Satan City"
        elif num == 140:
            message = "Yardra City"
        elif num == 141:
            message = "Jade Forest"
        elif num == 142:
            message = "Jade Cliff"
        elif num == 143:
            message = "Mount Valaria"
        elif num in (149, 150):
            message = "Aquis City"
        elif num in (151, 152, 153):
            message = "Kanassan Ocean"
        elif num == 154:
            message = "Kakureta Village"
        elif num == 155:
            message = "Captured Aether City"
        elif num == 156:
            message = "Yunkai Pirate Base"
        elif num in (160, 161):
            message = "Janacre"
        elif num == 165:
            message = "Arlian Wasteland"
        elif num == 166:
            message = "Arlian Mine"
        elif num == 167:
            message = "Kilnak Caverns"
        elif num == 168:
            message = "Kemabra Wastes"
        elif num == 169:
            message = "Dark of Arlia"
        elif num == 174:
            message = "Fistarl Volcano"
        elif num in (175, 176):
            message = "Cerria Colony"
        elif num == 182:
            message = "Below Tiranoc"
        elif num == 196:
            message = "Ancient Castle"
        else:
            message = "Unknown."
        return message

    def introduced_name(self: Character, vict: Character | None) -> str:
        """What ch knows vict as, by their introductions file: the last line naming vict (quirk: a line short of a word
        keeps the last line's, as sscanf() left them), or vict's apparent race."""
        from dbat.db.fileop import player_path
        from dbat.io.load_error import load_error
        from dbat.io.reader import fields, line_cursor, text_reader

        if vict is None or vict is self:
            return ""
        if self.is_npc() or vict.is_npc():
            return vict.apparent_race_name(True)
        path = player_path(INTRO_FILE, self.display_name())
        if path is None:
            return vict.apparent_race_name(True)
        try:
            file = text_reader.open(path)
        except load_error:
            return vict.apparent_race_name(True)
        filler = scrap = ""
        known: str | None = None
        lines = line_cursor(file)
        while not lines.eof:
            lines.next()
            f = fields(lines.line)
            filler = f.word(filler, 49)
            if f.count == 1:
                scrap = f.word(scrap, 99)
            if str_eq_nocase(vict.display_name(), filler):
                known = scrap[:49]  # as it fit in the name returned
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
        from dbat.commands.informative.rp import readIntro

        disguised = has_flag(self, PlayerFlag.DISGUISED)
        if disguised and not (vict.admlevel >= AdminLevel.IMMORTAL or vict.is_npc()):
            return self.true_race_name()
        if not vict.can_see(self):
            return "Someone"
        introd = (
            vict is self
            or readIntro(vict, self) == 1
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
            act(g, revealed, True, self, None, None, act_target(act_to.actor))
            act(g, "@M$n moves a little and you notice them!@n", True, self, None, None, act_target(act_to.room))
            set_flag(self, AffFlag.HIDE, False)
        elif type_ == 1:
            if self.skill(Skill.HIDE) + bonus < axion_dice(g, 0):
                act(g, revealed, True, self, None, None, act_target(act_to.actor))
                act(g, "@M$n moves a little and you notice them!@n", True, self, None, None, act_target(act_to.room))
                set_flag(self, AffFlag.HIDE, False)
        elif type_ == 2:
            for d in g.each_connection():
                if d.connected != ConnectionState.PLAYING:
                    continue
                tch = d.character
                assert tch is not None
                if tch is self or tch.in_room != self.in_room:
                    continue
                if tch.skill(Skill.SPOT) + rand1 >= self.skill(Skill.HIDE) + rand2:
                    set_flag(self, AffFlag.HIDE, False)
                    act(g, "@M$N seems to notice you!@n", True, self, None, tch, act_target(act_to.actor))
                    act(
                        g,
                        "@MYou notice $n's movements reveal $s hiding spot!@n",
                        True,
                        self,
                        None,
                        tch,
                        act_target(act_to.vict),
                    )
                    act(g, "@MYou notice $N look keenly somewhere nearby. At that spot you see $n hiding!@n", True, self, None,
                        tch, act_target(act_to.notvict))  # fmt: skip
                    return
        elif type_ == 3:
            act(g, "@MThe scouter makes some beeping sounds as you tinker with its buttons.@n", True, self, None, None,
                act_target(act_to.actor))  # fmt: skip
            for d in g.each_connection():
                if d.connected != ConnectionState.PLAYING:
                    continue
                tch = d.character
                assert tch is not None
                if tch is self or tch.in_room != self.in_room:
                    continue
                if tch.skill(Skill.LISTEN) > axion_dice(g, 0):
                    act(g, "@MYou notice some beeping sounds that sound really close by.@n", True, self, None, tch,
                        act_target(act_to.vict))  # fmt: skip
                    break
        elif type_ == 4:
            set_flag(self, AffFlag.HIDE, False)
