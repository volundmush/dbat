"""The level configuration, etc/levels, as libs/dbat/src/db/text/levels.cpp: sections, each "#<name>" and its
lines, up to a line starting with "$".

  #version      the line after it is the file's version
  #vernum       its version number
  #experience   the experience multiplier
  #fortitude, #reflex, #will, #basehit
                "<class number> <value>" a line: a saving throw, or the base hit, for each class

The lines are read as fgets() into a READ_SIZE buffer read them, with their line ends: no line is passed over but a
"*" comment (quirk: a blank line in #version is the version).
"""

from __future__ import annotations

from dbat.consts import LEVEL_CONFIG, NUM_CLASSES, READ_SIZE, SAVING_FORTITUDE, SAVING_WILL
from dbat.io.load_error import load_error
from dbat.io.paths import why_unreadable
from dbat.io.reader import c_atol, fgets_piece, fields, text_reader
from dbat.structs import GameWorld
from dbat.util.cfloat import float32
from dbat.util.cint import int32
from dbat.util.ctype import is_digit, lower
from dbat.util.log import mud_log
from dbat.util.stringutils import search_block, until_nul

__all__ = ["load_levels"]

_SECTIONS = ("version", "experience", "vernum", "fortitude", "reflex", "will", "basehit")
_VERSION, _EXPERIENCE, _VERNUM, _FORTITUDE, _REFLEX, _WILL, _BASEHIT = range(7)


def _atoi(text: str) -> int:
    return int32(c_atol(text))


def load_levels(g: GameWorld) -> int:
    """Reads etc/levels; 0, or -1 if it couldn't (as logged)."""
    try:
        reader = text_reader.open(LEVEL_CONFIG)
    except load_error:
        mud_log("SYSERR: Could not open level configuration file, error: {}!", why_unreadable(LEVEL_CONFIG))
        return -1
    for cls in range(NUM_CLASSES):
        for tp in range(SAVING_WILL + 1):
            g.save_classes[tp][cls] = 0
        g.basehit_classes[cls] = 0

    sect_name = ""
    sect_type = -1
    rest = reader.text
    linenum = 0
    while True:
        linenum += 1
        if not rest:
            mud_log("SYSERR: Unexpected EOF in file {}.", LEVEL_CONFIG)
            return -1
        piece, rest = fgets_piece(rest)
        line = until_nul(piece)
        if line.startswith("$"):  # end of file
            break
        if line.startswith("*"):  # comment line
            continue
        if line.startswith("#"):  # start of a section
            f = fields(line[1:])
            word = f.word("")
            if not f.count:
                mud_log("SYSERR: Format error in file {}, line number {:d} - text: {}.", LEVEL_CONFIG, linenum, line)
                return -1
            sect_name = lower(word)  # as search_block() left it
            sect_type = search_block(sect_name, _SECTIONS, False)
            if sect_type == -1:
                mud_log("SYSERR: Invalid section in file {}, line number {:d}: {}.", LEVEL_CONFIG, linenum, sect_name)
                return -1
        elif sect_type == _VERSION:
            if line.startswith("Suntzu"):
                mud_log("SYSERR: Suntzu {} config files are not compatible with rasputin", LEVEL_CONFIG)
                return -1
            g.level_version = until_nul(line)[: READ_SIZE - 1]
        elif sect_type == _VERNUM:
            g.level_vernum = _atoi(line)
        elif sect_type == _EXPERIENCE:
            g.exp_multiplier = float32(float(_atoi(line)))
        elif _FORTITUDE <= sect_type <= _WILL or sect_type == _BASEHIT:
            at = 0
            while at < len(line) and not is_digit(line[at]):
                at += 1
            if at >= len(line):
                mud_log("SYSERR: Cannot find class number in file {}, line number {:d}, section {}.", LEVEL_CONFIG,
                        linenum, sect_name)  # fmt: skip
                return -1
            cls = _atoi(line[at:])
            while at < len(line) and is_digit(line[at]):
                at += 1
            while at < len(line) and not is_digit(line[at]):
                at += 1
            if at >= len(line):
                mud_log("SYSERR: Need 1 value in {}, line number {:d}, section {}.", LEVEL_CONFIG, linenum, sect_name)
                return -1
            tp = _atoi(line[at:])
            if cls < 0 or cls >= NUM_CLASSES:
                mud_log("SYSERR: Invalid class number {:d} in file {}, line number {:d}.", cls, LEVEL_CONFIG, linenum)
                return -1
            if sect_type == _BASEHIT:
                g.basehit_classes[cls] = tp
            else:
                g.save_classes[SAVING_FORTITUDE + sect_type - _FORTITUDE][cls] = tp
        else:
            mud_log("Unsupported level config option")
    return 0
