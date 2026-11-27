"""ANSI escape pieces, as libs/dbat/include/dbat/screen.hpp."""

from __future__ import annotations

ANSISTART = "\x1b["
ANSISEP = ";"
ANSIEND = "m"

# Attributes
AA_NORMAL = "0"
AA_BOLD = "1"
AA_UNDERLINE = "4"
AA_BLINK = "5"
AA_REVERSE = "7"
AA_INVIS = "8"
# Foreground colours
AF_BLACK = "30"
AF_RED = "31"
AF_GREEN = "32"
AF_YELLOW = "33"
AF_BLUE = "34"
AF_MAGENTA = "35"
AF_CYAN = "36"
AF_WHITE = "37"
# Background colours
AB_BLACK = "40"
AB_RED = "41"
AB_GREEN = "42"
AB_YELLOW = "43"
AB_BLUE = "44"
AB_MAGENTA = "45"
AB_CYAN = "46"
AB_WHITE = "47"

KNRM = "\x1b[0m"
KRED = "\x1b[31m"
KGRN = "\x1b[32m"
KYEL = "\x1b[33m"
KBLU = "\x1b[34m"
KMAG = "\x1b[35m"
KCYN = "\x1b[36m"
KWHT = "\x1b[37m"
KNUL = ""
