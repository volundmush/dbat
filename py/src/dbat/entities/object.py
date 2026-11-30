"""An object in the game, as libs/dbat/include/dbat/objects.hpp's obj_data. (Not Python's `object`:
the legacy names, obj_to_char() and the like, and the C++'s comments call these objects.)"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dbat.consts import AffFlag, ExtraFlag, WearFlag
from dbat.registry import id_list
from dbat.skills import Skill
from dbat.structs import obj_affected_type
from dbat.vnum import obj_vnum, room_vnum, trig_vnum

if TYPE_CHECKING:
    from dbat.entities import Character
    from dbat.structs import extra_descr_data, obj_spellbook_spell, script_data

__all__ = ["Object"]


@dataclass(slots=True, eq=False)
class Object:
    """dbat/objects.hpp"""

    item_number: obj_vnum | None = obj_vnum(0)
    in_room: room_vnum | None = room_vnum(0)
    room_loaded: room_vnum | None = room_vnum(0)
    value: list[int] = field(default_factory=lambda: [0] * 16)
    type_flag: int = 0
    level: int = 0
    wear_flags: WearFlag = field(default_factory=lambda: WearFlag(0))
    extra_flags: ExtraFlag = field(default_factory=lambda: ExtraFlag(0))
    weight: int = 0
    cost: int = 0
    timer: int = 0
    bitvector: AffFlag = field(default_factory=lambda: AffFlag(0))
    size: int = 0
    affected: list[obj_affected_type] = field(default_factory=lambda: [obj_affected_type() for _ in range(6)])
    name: str = ""
    description: str = ""
    short_description: str = ""
    action_description: str = ""
    ex_description: list[extra_descr_data] = field(default_factory=lambda: [])
    carried_by: Character | None = None
    worn_by: Character | None = None
    worn_on: int = 0
    in_obj: Object | None = None
    contains: id_list = field(default_factory=lambda: id_list())
    id: int = 0
    generation: int = 0
    unique_id: int = 0
    proto_script: list[trig_vnum] = field(default_factory=lambda: [])
    script: script_data | None = None
    sitting_uid: int = 0
    scoutfreq: int = 0
    lload: int = 0
    healcharge: int = 0
    kicharge: int = 0
    kitype: Skill | None = None  # the ki attack that made it
    user_uid: int = 0
    target_uid: int = 0
    distance: int = 0
    foob: int = 0
    aucter: int = 0
    curBidder: int = 0
    aucTime: int = 0
    bid: int = 0
    startbid: int = 0
    auctname: str = ""
    posttype: int = 0
    posted_to_uid: int = 0
    fellow_wall_uid: int = 0
    cost_per_day: int = 0
    sbinfo: list[obj_spellbook_spell] | None = None
