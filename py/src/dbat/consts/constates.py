"""Generated from dbat/consts/constates.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.name_table import name_table

__all__ = [
    "CON_AEDIT",
    "CON_ALIGN",
    "CON_ALPHA",
    "CON_ALPHA2",
    "CON_ANDROID",
    "CON_ASSEDIT",
    "CON_AURA",
    "CON_BONUS",
    "CON_CEDIT",
    "CON_CHPWD_GETNEW",
    "CON_CHPWD_GETOLD",
    "CON_CHPWD_VRFY",
    "CON_CLASS_HELP",
    "CON_CLOSE",
    "CON_CNFPASSWD",
    "CON_DELCNF1",
    "CON_DELCNF2",
    "CON_DISCONNECT",
    "CON_DISTFEA",
    "CON_EXDESC",
    "CON_EYE",
    "CON_GEDIT",
    "CON_GENOME",
    "CON_GET_EMAIL",
    "CON_GET_NAME",
    "CON_GET_USER",
    "CON_HAIRC",
    "CON_HAIRL",
    "CON_HAIRS",
    "CON_HEDIT",
    "CON_HSEDIT",
    "CON_HW",
    "CON_IEDIT",
    "CON_LEVELUP",
    "CON_MEDIT",
    "CON_MENU",
    "CON_NAME_CNFRM",
    "CON_NEGATIVE",
    "CON_NEWPASSWD",
    "CON_NEWSEDIT",
    "CON_OEDIT",
    "CON_PASSWORD",
    "CON_PLAYING",
    "CON_POBJ",
    "CON_Q1",
    "CON_Q2",
    "CON_Q3",
    "CON_Q4",
    "CON_Q5",
    "CON_Q6",
    "CON_Q7",
    "CON_Q8",
    "CON_Q9",
    "CON_QANSI",
    "CON_QCLASS",
    "CON_QRACE",
    "CON_QROLLSTATS",
    "CON_QSEX",
    "CON_QSTATS",
    "CON_QX",
    "CON_RACE_HELP",
    "CON_RACIAL",
    "CON_REDIT",
    "CON_RMOTD",
    "CON_SEDIT",
    "CON_SKILLS",
    "CON_SKIN",
    "CON_TEDIT",
    "CON_TRIGEDIT",
    "CON_UMENU",
    "CON_USER_CONF",
    "CON_USER_TITLE",
    "CON_ZEDIT",
    "NUM_CON_TYPES",
    "connected_types",
]

CON_PLAYING: Final = 0
CON_CLOSE: Final = 1
CON_GET_NAME: Final = 2
CON_NAME_CNFRM: Final = 3
CON_PASSWORD: Final = 4
CON_NEWPASSWD: Final = 5
CON_CNFPASSWD: Final = 6
CON_QSEX: Final = 7
CON_QCLASS: Final = 8
CON_RMOTD: Final = 9
CON_MENU: Final = 10
CON_EXDESC: Final = 11
CON_CHPWD_GETOLD: Final = 12
CON_CHPWD_GETNEW: Final = 13
CON_CHPWD_VRFY: Final = 14
CON_DELCNF1: Final = 15
CON_DELCNF2: Final = 16
CON_DISCONNECT: Final = 17
CON_OEDIT: Final = 18
CON_REDIT: Final = 19
CON_ZEDIT: Final = 20
CON_MEDIT: Final = 21
CON_SEDIT: Final = 22
CON_TEDIT: Final = 23
CON_CEDIT: Final = 24
CON_QRACE: Final = 25
CON_ASSEDIT: Final = 26
CON_AEDIT: Final = 27
CON_TRIGEDIT: Final = 28
CON_RACE_HELP: Final = 29
CON_CLASS_HELP: Final = 30
CON_QANSI: Final = 31
CON_GEDIT: Final = 32
CON_QROLLSTATS: Final = 33
CON_IEDIT: Final = 34
CON_LEVELUP: Final = 35
CON_QSTATS: Final = 36
CON_HAIRL: Final = 37
CON_HAIRS: Final = 38
CON_HAIRC: Final = 39
CON_SKIN: Final = 40
CON_EYE: Final = 41
CON_Q1: Final = 42
CON_Q2: Final = 43
CON_Q3: Final = 44
CON_Q4: Final = 45
CON_Q5: Final = 46
CON_Q6: Final = 47
CON_Q7: Final = 48
CON_Q8: Final = 49
CON_Q9: Final = 50
CON_QX: Final = 51
CON_HSEDIT: Final = 52
CON_ALPHA: Final = 53
CON_ALPHA2: Final = 54
CON_ANDROID: Final = 55
CON_HEDIT: Final = 56
CON_GET_USER: Final = 57
CON_GET_EMAIL: Final = 58
CON_UMENU: Final = 59
CON_USER_CONF: Final = 60
CON_DISTFEA: Final = 61
CON_HW: Final = 62
CON_AURA: Final = 63
CON_BONUS: Final = 64
CON_NEGATIVE: Final = 65
CON_NEWSEDIT: Final = 66
CON_RACIAL: Final = 67
CON_POBJ: Final = 68
CON_ALIGN: Final = 69
CON_SKILLS: Final = 70
CON_USER_TITLE: Final = 71
CON_GENOME: Final = 72
NUM_CON_TYPES: Final = 73
connected_types: Final = name_table(
    (
        "Playing",
        "Disconnecting",
        "Get name",
        "Confirm name",
        "Get password",
        "Get new PW",
        "Confirm new PW",
        "Select sex",
        "Select class",
        "Reading MOTD",
        "Main Menu",
        "Get descript.",
        "Changing PW 1",
        "Changing PW 2",
        "Changing PW 3",
        "Self-Delete 1",
        "Self-Delete 2",
        "Disconnecting",
        "Object edit",
        "Room edit",
        "Zone edit",
        "Mobile edit",
        "Shop edit",
        "Text edit",
        "Config edit",
        "Select race",
        "Assembly Edit",
        "Social edit",
        "Trigger Edit",
        "Race help",
        "Class help",
        "Query ANSI",
        "Guild edit",
        "Reroll stats",
        "iObject Edit",
        "Level Up",
        "Qstats",
        "Hair Length",
        "Hair Color",
        "Hair Style",
        "Skin Color",
        "Eye Color",
        "Start Q1",
        "Start Q2",
        "Start Q3",
        "Start Q4",
        "Start Q5",
        "Start Q6",
        "Start Q7",
        "Start Q8",
        "Start Q9",
        "Start Q10",
        "House Edit",
        "Alpha",
        "Alpha 2",
        "Android Menu",
        "Help Edit",
        "Get User",
        "Get Email",
        "Get UMenu",
        "Confirm User",
        "Dist. Feature",
        "Height/Weight",
        "Aura",
        "Bonus/Neg",
        "Bonus/Neg",
        "News Edit",
        "Racial Pref",
        "Player Obj Edit",
        "Align Menu",
        "Skills Menu",
        "User Title",
        "Genome Selection",
    )
)
