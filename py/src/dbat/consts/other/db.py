"""Generated from dbat/db.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.flag_set import flag_family, flag_traits
from dbat.name_table import name_table

__all__ = [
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
    "HELP_FILE",
    "INDEX_FILE",
    "KILLSCRIPT_FILE",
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
    "MINDEX_FILE",
    "PAUSE_FILE",
    "SLASH",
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
    "pindex_bits",
    "pindex_flag",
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
HELP_FILE: Final = "help.hlp"
pindex_bits: Final = name_table(
    (
        "DELETED",
        "NODELETE",
        "SELFDELETE",
        "NOWIZLIST",
    )
)


class pindex_flag(flag_family):
    deleted = 0
    nodelete = 1
    selfdelete = 2
    nowizlist = 3
    count_ = 4


DISABLED_FILE: Final = "disabled.cmds"
END_MARKER: Final = "END"
flag_traits(pindex_flag, pindex_bits)
