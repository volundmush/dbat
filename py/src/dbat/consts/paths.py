"""Constants of the game's files and directories: the C++'s dbat/db.hpp, dbat/fileop.hpp."""

from __future__ import annotations

from typing import Final

from dbat.flags import GameFlag
from dbat.game_enum import GameEnum

__all__ = [
    "ALIAS_FILE",
    "AREA_FILES",
    "ASSEMBLIES_FILE",
    "AUCTION_FILE",
    "BACKGROUND_FILE",
    "BAN_FILE",
    "BUG_FILE",
    "CONFIG_FILE",
    "CONTEXT_HELP_FILE",
    "CRASH_FILE",
    "CREDITS_FILE",
    "CUSTOME_FILE",
    "CUSTOM_FILE",
    "DISABLED_FILE",
    "END_MARKER",
    "ETEXT_FILE",
    "FASTBOOT_FILE",
    "GLD_PREFIX",
    "GREETANSI_FILE",
    "GREETINGS_FILE",
    "GUILD_FILES",
    "HANDBOOK_FILE",
    "HCONTROL_FILE",
    "HELP_FILE",
    "HELP_PAGE_FILE",
    "HLP_PREFIX",
    "IDEA_FILE",
    "IHELP_PAGE_FILE",
    "IMMLIST_FILE",
    "IMOTD_FILE",
    "INDEX_FILE",
    "INFO_FILE",
    "INTRO_FILE",
    "KILLSCRIPT_FILE",
    "LANDING_FILES",
    "LEVEL_CONFIG",
    "LIB_HOUSE",
    "LIB_INTRO",
    "LIB_PLRALIAS",
    "LIB_PLRFILES",
    "LIB_PLROBJS",
    "LIB_PLRTEXT",
    "LIB_PLRVARS",
    "LIB_SENSE",
    "LIB_STRUCTURES",
    "LIB_USER",
    "LIB_VEHICLES",
    "MAIL_FILE",
    "MAX_FILES",
    "MINDEX_FILE",
    "MOB_FILES",
    "MOB_PREFIX",
    "MOTD_FILE",
    "NAMED_PLACES_FILE",
    "NEWS_FILE",
    "NEW_OBJ_FILES",
    "OBJECT_FILES",
    "OBJ_PREFIX",
    "PAUSE_FILE",
    "PET_FILE",
    "PLR_FILE",
    "POLICIES_FILE",
    "REQUEST_FILE",
    "SCRIPT_VARS_FILE",
    "SENSE_FILE",
    "SHOP_FILES",
    "SHP_PREFIX",
    "SLASH",
    "SOCMESS_FILE",
    "SOCMESS_FILE_NEW",
    "STRUCTURE_PROTOTYPE_FILES",
    "SUF_ALIAS",
    "SUF_CUSTOM",
    "SUF_INTRO",
    "SUF_MEM",
    "SUF_OBJS",
    "SUF_PET",
    "SUF_PLR",
    "SUF_SENSE",
    "SUF_TEXT",
    "SUF_USER",
    "TIME_FILE",
    "TRG_PREFIX",
    "TRIGGER_FILES",
    "TYPO_FILE",
    "USER_FILE",
    "VEHICLE_PROTOTYPE_FILES",
    "WIZLIST_FILE",
    "WLD_PREFIX",
    "XNAME_FILE",
    "ZONE_FILES",
    "ZON_PREFIX",
    "BootMode",
    "PindexFlag",
]


LIB_USER: Final = "user/"
LIB_INTRO: Final = "intro/"
LIB_SENSE: Final = "sense/"
LIB_PLRTEXT: Final = "plrtext/"
LIB_PLROBJS: Final = "plrobjs/"
LIB_PLRVARS: Final = "plrvars/"
LIB_PLRALIAS: Final = "plralias/"
LIB_PLRFILES: Final = "plrfiles/"
LIB_HOUSE: Final = "house/"
LIB_STRUCTURES: Final = "structures/"  # a Structure a file, <number>.json, and index.json (storage/structures.py)
LIB_VEHICLES: Final = "vehicles/"
SLASH: Final = "/"
SUF_OBJS: Final = "new"
SUF_TEXT: Final = "text"
SUF_ALIAS: Final = "alias"
SUF_MEM: Final = "mem"
SUF_PLR: Final = "plr"
SUF_PET: Final = "pet"
SUF_USER: Final = "usr"
SUF_INTRO: Final = "itr"
SUF_SENSE: Final = "sen"
SUF_CUSTOM: Final = "cus"
FASTBOOT_FILE: Final = "../.fastboot"
KILLSCRIPT_FILE: Final = "../.killscript"
PAUSE_FILE: Final = "../pause"
INDEX_FILE: Final = "index"
MINDEX_FILE: Final = "index.mini"
WLD_PREFIX: Final = "world/wld/"
MOB_PREFIX: Final = "world/mob/"
OBJ_PREFIX: Final = "world/obj/"
ZON_PREFIX: Final = "world/zon/"  # (these two are the old files: see dbat.convert_world)
ZONE_FILES: Final = "world/zones/"
AREA_FILES: Final = "world/areas/"  # an Area a file, <number>.json, and index.json for the next number
STRUCTURE_PROTOTYPE_FILES: Final = "world/structure_prototypes/"  # as the Areas' (entities/structures.py)
VEHICLE_PROTOTYPE_FILES: Final = "world/vehicle_prototypes/"
LANDING_FILES: Final = "world/landing/"  # a landing site a file, <number>.json (entities/landing.py)
NAMED_PLACES_FILE: Final = "world/named_places.json"  # every named place, by name (g.named_place())
# the world's content, a file a zone, <zone>.json (storage/content_json.py); the old files are MOB_PREFIX and the rest
MOB_FILES: Final = "world/mobs/"
OBJECT_FILES: Final = "world/objects/"
SHOP_FILES: Final = "world/shops/"
GUILD_FILES: Final = "world/guilds/"
TRIGGER_FILES: Final = "world/triggers/"
SHP_PREFIX: Final = "world/shp/"
HLP_PREFIX: Final = "text/help/"
TRG_PREFIX: Final = "world/trg/"
GLD_PREFIX: Final = "world/gld/"
CREDITS_FILE: Final = "text/credits"
NEWS_FILE: Final = "text/news"
MOTD_FILE: Final = "text/motd"
IMOTD_FILE: Final = "text/imotd"
GREETINGS_FILE: Final = "text/greetings"
GREETANSI_FILE: Final = "text/greetansi"
HELP_PAGE_FILE: Final = "text/help/screen"
CONTEXT_HELP_FILE: Final = "text/contexthelp"
INFO_FILE: Final = "text/info"
WIZLIST_FILE: Final = "text/wizlist"
IMMLIST_FILE: Final = "text/immlist"
BACKGROUND_FILE: Final = "text/background"
POLICIES_FILE: Final = "text/policies"
HANDBOOK_FILE: Final = "text/handbook"
IHELP_PAGE_FILE: Final = "text/help/iscreen"
HELP_FILE: Final = "help.hlp"
IDEA_FILE: Final = "misc/ideas"
TYPO_FILE: Final = "misc/typos"
BUG_FILE: Final = "misc/bugs"
REQUEST_FILE: Final = "misc/request"
CUSTOM_FILE: Final = "misc/customs"
SOCMESS_FILE: Final = "misc/socials"
SOCMESS_FILE_NEW: Final = "misc/socials.new"
XNAME_FILE: Final = "misc/xnames"
CONFIG_FILE: Final = "etc/config"
MAIL_FILE: Final = "etc/plrmail"
BAN_FILE: Final = "etc/badsites"
HCONTROL_FILE: Final = "etc/hcontrol"
TIME_FILE: Final = "etc/time"
AUCTION_FILE: Final = "etc/auction"
ASSEMBLIES_FILE: Final = "etc/assemblies"
LEVEL_CONFIG: Final = "etc/levels"


DISABLED_FILE: Final = "disabled.cmds"
END_MARKER: Final = "END"


class PindexFlag(GameFlag):
    """dbat/db.hpp"""

    DELETED = 0, "DELETED", "deleted player"
    NODELETE = 1, "NODELETE", "protected player"
    SELFDELETE = 2, "SELFDELETE", "player is selfdeleting"
    NOWIZLIST = 3, "NOWIZLIST", "Player shouldn't be on wizlist"


class BootMode(GameEnum):
    """A kind of world file."""

    WLD = 0, "wld"
    MOB = 1, "mob"
    OBJ = 2, "obj"
    ZON = 3, "zon"
    SHP = 4, "shp"
    HLP = 5, "hlp"
    TRG = 6, "trg"
    GLD = 7, "gld"


CRASH_FILE: Final = 0
ETEXT_FILE: Final = 1
ALIAS_FILE: Final = 2
SCRIPT_VARS_FILE: Final = 3
NEW_OBJ_FILES: Final = 4
PLR_FILE: Final = 5
PET_FILE: Final = 6
USER_FILE: Final = 8
INTRO_FILE: Final = 9
SENSE_FILE: Final = 10
CUSTOME_FILE: Final = 11
MAX_FILES: Final = 12
