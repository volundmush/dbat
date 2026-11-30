"""Generated from dbat/db.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.flags import GameFlag
from dbat.name_table import name_table

__all__ = [
    "ASSEMBLIES_FILE",
    "AUCTION_FILE",
    "BACKGROUND_FILE",
    "BAN_FILE",
    "BUG_FILE",
    "CONFIG_FILE",
    "CONTEXT_HELP_FILE",
    "CREDITS_FILE",
    "CUSTOM_FILE",
    "DB_BOOT_GLD",
    "DB_BOOT_HLP",
    "DB_BOOT_MOB",
    "DB_BOOT_OBJ",
    "DB_BOOT_SHP",
    "DB_BOOT_TRG",
    "DB_BOOT_WLD",
    "DB_BOOT_ZON",
    "DISABLED_FILE",
    "END_MARKER",
    "FASTBOOT_FILE",
    "GLD_PREFIX",
    "GREETANSI_FILE",
    "GREETINGS_FILE",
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
    "KILLSCRIPT_FILE",
    "LEVEL_CONFIG",
    "LIB_ETC",
    "LIB_HOUSE",
    "LIB_INTRO",
    "LIB_MISC",
    "LIB_PLRALIAS",
    "LIB_PLRFILES",
    "LIB_PLROBJS",
    "LIB_PLRTEXT",
    "LIB_PLRVARS",
    "LIB_SENSE",
    "LIB_TEXT",
    "LIB_TEXT_HELP",
    "LIB_USER",
    "LIB_WORLD",
    "MAIL_FILE",
    "MESS_FILE",
    "MINDEX_FILE",
    "MOB_PREFIX",
    "MOTD_FILE",
    "NEWS_FILE",
    "OBJ_PREFIX",
    "PAUSE_FILE",
    "PLAYER_FILE",
    "POLICIES_FILE",
    "REQUEST_FILE",
    "SHP_PREFIX",
    "SLASH",
    "SOCMESS_FILE",
    "SOCMESS_FILE_NEW",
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
    "TYPO_FILE",
    "WIZLIST_FILE",
    "WLD_PREFIX",
    "XNAME_FILE",
    "ZON_PREFIX",
    "PindexFlag",
    "pindex_bits",
]

DB_BOOT_WLD: Final = 0
DB_BOOT_MOB: Final = 1
DB_BOOT_OBJ: Final = 2
DB_BOOT_ZON: Final = 3
DB_BOOT_SHP: Final = 4
DB_BOOT_HLP: Final = 5
DB_BOOT_TRG: Final = 6
DB_BOOT_GLD: Final = 7
LIB_USER: Final = "user/"
LIB_INTRO: Final = "intro/"
LIB_SENSE: Final = "sense/"
LIB_WORLD: Final = "world/"
LIB_TEXT: Final = "text/"
LIB_TEXT_HELP: Final = "text/help/"
LIB_MISC: Final = "misc/"
LIB_ETC: Final = "etc/"
LIB_PLRTEXT: Final = "plrtext/"
LIB_PLROBJS: Final = "plrobjs/"
LIB_PLRVARS: Final = "plrvars/"
LIB_PLRALIAS: Final = "plralias/"
LIB_PLRFILES: Final = "plrfiles/"
LIB_HOUSE: Final = "house/"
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
ZON_PREFIX: Final = "world/zon/"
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
MESS_FILE: Final = "misc/messages"
SOCMESS_FILE: Final = "misc/socials"
SOCMESS_FILE_NEW: Final = "misc/socials.new"
XNAME_FILE: Final = "misc/xnames"
CONFIG_FILE: Final = "etc/config"
PLAYER_FILE: Final = "etc/players"
MAIL_FILE: Final = "etc/plrmail"
BAN_FILE: Final = "etc/badsites"
HCONTROL_FILE: Final = "etc/hcontrol"
TIME_FILE: Final = "etc/time"
AUCTION_FILE: Final = "etc/auction"
ASSEMBLIES_FILE: Final = "etc/assemblies"
LEVEL_CONFIG: Final = "etc/levels"
pindex_bits: Final = name_table(
    (
        "DELETED",
        "NODELETE",
        "SELFDELETE",
        "NOWIZLIST",
    )
)


DISABLED_FILE: Final = "disabled.cmds"
END_MARKER: Final = "END"


class PindexFlag(GameFlag):
    """dbat/db.hpp"""

    DELETED = 0, "DELETED", "deleted player"
    NODELETE = 1, "NODELETE", "protected player"
    SELFDELETE = 2, "SELFDELETE", "player is selfdeleting"
    NOWIZLIST = 3, "NOWIZLIST", "Player shouldn't be on wizlist"
