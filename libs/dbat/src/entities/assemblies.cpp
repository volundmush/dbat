/* ******************************************************************** *
 * FILE        : assemblies.c                  Copyright (C) 1999 Geoff Davis
*
 * USAGE: Implementation for assembly engine.                          *
 * -------------------------------------------------------------------- *
 * 1999 MAY 07 gdavis/azrael@laker.net Initial implementation.         *
 * ******************************************************************** */
#include <algorithm>
#include <cctype>
#include <optional>
#include <string>

#include "dbat/arrays.hpp"
#include "dbat/assemblies.hpp"
#include "dbat/consts/maximums.hpp"
#include "dbat/consts/assemblytypes.hpp"
#include "dbat/comm.hpp"
#include "dbat/handler.hpp"
#include "dbat/fileop.hpp"
#include "dbat/db.hpp"
#include "dbat/stringutils.hpp"
#include "dbat/log.hpp"
#include "dbat/object_utils.hpp"
#include "dbat/room_utils.hpp"
#include "dbat/character_utils.hpp"
#include "dbat/extract.hpp"
#include "dbat/relocate.hpp"
#include "dbat/search.hpp"
#include "dbat/args.hpp"
#include "dbat/io/reader.hpp"
#include "dbat/io/writer.hpp"
#include "dbat/game_world.hpp"

static long assemblyGetAssemblyIndex(GameWorld *g, obj_vnum lVnum);

/* Local global variables. */

/* The assemblies file, etc/assemblies:
 *
 *   Vnum      #<the assembled object's vnum> <its type, as AssemblyTypes[] names it>
 *   Component #<a part's vnum> <whether it is used up> <whether it may be in the room>
 *   ...
 *
 * with a blank line between assemblies. */
void assemblyBootAssemblies(GameWorld *g)
{
  io::loaded<io::text_reader> file = io::text_reader::open(ASSEMBLIES_FILE);
  if (!file) {
    mud_log("SYSERR: assemblyBootAssemblies(): Couldn't open file '{}' for reading.", ASSEMBLIES_FILE);
    return;
  }

  std::optional<obj_vnum> lVnum; /* the assembly being read, or none */
  while (std::optional<std::string_view> line = file->line()) {
    std::string_view rest = *line;
    std::string tag       = take_word(rest);
    rest                  = skip_spaces(rest);
    int lineno            = file->line_number();
    if (tag.empty())
      continue;

    if (str_eq_nocase(tag, "Component")) {
      int part = 0, extract = 0, in_room = 0;
      io::fields f(rest.substr(rest.starts_with('#') ? 1 : rest.size()));
      if (!(f.number(part) && f.number(extract) && f.number(in_room))) {
        mud_log("SYSERR: bootAssemblies(): Invalid format in file {}, line {:d}: szTag={}, szLine={}.",
                ASSEMBLIES_FILE, lineno, tag, rest);
      } else if (!lVnum || !assemblyAddComponent(g, *lVnum, obj_vnum{part}, extract, in_room)) {
        mud_log("SYSERR: bootAssemblies(): Could not add component #{:d} to assembly #{:d}.", part, raw_or_none(lVnum));
      }
    } else if (str_eq_nocase(tag, "Vnum")) {
      std::string type;
      auto lower_case = [](std::string w) { /* as search_block() left it, lowered in place */
        for (char &c : w)
          c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
        return w;
      };
      io::fields f(rest.substr(rest.starts_with('#') ? 1 : rest.size()));
      int iType = -1, raw = -1;
      bool read = f.number(raw);
      lVnum     = obj_vnum{raw};
      if (!(read && f.word(type))) {
        mud_log("SYSERR: bootAssemblies(): Invalid format in file {}, line {:d}.", ASSEMBLIES_FILE, lineno);
        lVnum = std::nullopt;
      } else if ((iType = search_block(type, AssemblyTypes, true)) < 0) {
        mud_log("SYSERR: bootAssemblies(): Invalid type '{}' for assembly vnum #{:d} at line {:d}.", lower_case(type),
                raw, lineno);
        lVnum = std::nullopt;
      } else if (!assemblyCreate(g, *lVnum, iType)) {
        mud_log("SYSERR: bootAssemblies(): Could not create assembly for vnum #{:d}, type {}.", raw, lower_case(type));
        lVnum = std::nullopt;
      }
    } else {
      mud_log("SYSERR: Invalid tag '{}' in file {}, line #{:d}.", tag, ASSEMBLIES_FILE, lineno);
    }
  }
}

void assemblySaveAssemblies(GameWorld *g)
{
  io::text_writer out(ASSEMBLIES_FILE);
  for (long i = 0; i < g->g_lNumAssemblies; i++) {
    ASSEMBLY *pAssembly = g->g_pAssemblyTable + i;
    out.print("Vnum                #{:d} {}\n", pAssembly->lVnum, type_name(AssemblyTypes, pAssembly->uchAssemblyType));
    for (long j = 0; j < pAssembly->lNumComponents; j++)
      out.print("Component           #{:d} {:d} {:d}\n", pAssembly->pComponents[j].lVnum,
                (pAssembly->pComponents[j].bExtract ? 1 : 0), (pAssembly->pComponents[j].bInRoom ? 1 : 0));
    if (i < g->g_lNumAssemblies - 1)
      out.write("\n");
  }
  out.commit();
}

void assemblyListToChar(GameWorld *g, struct char_data *pCharacter)
{
  std::string szBuffer;
  std::string szAssmType;
  long i                            = 0; // Outer iterator.
  long j                            = 0; // Inner iterator.
  obj_vnum lRnum{0};                     // An object vnum, checked against obj_proto.

  if (pCharacter == nullptr) {
    mud_log("SYSERR: assemblyListAssembliesToChar(): NULL 'pCharacter'.");
    return;
  }
  if (g->g_pAssemblyTable == nullptr) {
    send_to_char(g, pCharacter, "No assemblies exist.\r\n");
    return;
  }

  /* Send out a "header" of sorts. */
  send_to_char(g, pCharacter, "The following assemblies exists:\r\n");

  for (i = 0; i < g->g_lNumAssemblies; i++) {
    if (!obj_proto_of(g, lRnum = g->g_pAssemblyTable[i].lVnum)) {
      send_to_char(g, pCharacter, "[-----] ***RESERVED***\r\n");
      mud_log("SYSERR: assemblyListToChar(): Invalid vnum #{:d} in assembly table.", g->g_pAssemblyTable[i].lVnum);
    } else {
      szAssmType = type_name(AssemblyTypes, g->g_pAssemblyTable[i].uchAssemblyType);
      szBuffer   = str_format("[{:>5d}] {} ({})\r\n", g->g_pAssemblyTable[i].lVnum,
                              obj_get_short_description(obj_proto_of(g, lRnum)), szAssmType);
      send_to_char(g, pCharacter, szBuffer);

      for (j = 0; j < g->g_pAssemblyTable[i].lNumComponents; j++) {
        if (!obj_proto_of(g, lRnum = g->g_pAssemblyTable[i].pComponents[j].lVnum)) {
          send_to_char(g, pCharacter, " -----: ***RESERVED***\r\n");
          mud_log("SYSERR: assemblyListToChar(): Invalid component vnum #{:d} in assembly for vnum #{:d}.",
                  g->g_pAssemblyTable[i].pComponents[j].lVnum, g->g_pAssemblyTable[i].lVnum);
        } else {
          szBuffer = str_format(" {:>5d}: {:<20.20} Extract={:<3.3} InRoom={:<3.3}\r\n", g->g_pAssemblyTable[i].pComponents[j].lVnum,
                                obj_get_short_description(obj_proto_of(g, lRnum)),
                                (g->g_pAssemblyTable[i].pComponents[j].bExtract ? "Yes" : "No"),
                                (g->g_pAssemblyTable[i].pComponents[j].bInRoom ? "Yes" : "No"));
          send_to_char(g, pCharacter, szBuffer);
        }
      }
    }
  }
}

bool assemblyAddComponent(GameWorld *g, obj_vnum lVnum, obj_vnum lComponentVnum, bool bExtract, bool bInRoom)
{
  ASSEMBLY *pAssembly = nullptr;

  if ((pAssembly = assemblyGetAssemblyPtr(g, lVnum)) == nullptr) {
    mud_log("SYSERR: assemblyAddComponent(): Invalid 'lVnum' #{:d}.", lVnum);
    return (false);
  }
  if (!obj_proto_of(g, lComponentVnum)) {
    mud_log("SYSERR: assemblyAddComponent(): Invalid 'lComponentVnum' #{:d}.",
            lComponentVnum);
    return (false);
  }
  /* Removed as of 1.02.29 release */
  /* else if( assemblyHasComponent( lVnum, lComponentVnum ) )
  {
    log( "SYSERR: assemblyAddComponent(): Assembly for vnum #%ld already "
      "has component vnum #%ld.", lVnum, lComponentVnum );
    return (FALSE);
  } */

  /* Create a new component table with room for one more entry. */
  if (pAssembly->pComponents == nullptr)
    pAssembly->pComponents = new COMPONENT[pAssembly->lNumComponents + 1]();
  else
    resize_array(pAssembly->pComponents, pAssembly->lNumComponents, pAssembly->lNumComponents + 1);

  /*
   * Assign the new component table and setup the new component entry. Then
   * add increment the number of components.
   */

  pAssembly->pComponents[pAssembly->lNumComponents].lVnum    = lComponentVnum;
  pAssembly->pComponents[pAssembly->lNumComponents].bExtract = bExtract;
  pAssembly->pComponents[pAssembly->lNumComponents].bInRoom  = bInRoom;
  pAssembly->lNumComponents += 1;

  return (true);
}

bool assemblyCheckComponents(GameWorld *g, obj_vnum lVnum, struct char_data *pCharacter, bool extract_yes)
{
  bool bOk                             = true;
  long i                               = 0;
  obj_vnum lRnum{0};
  struct obj_data **ppComponentObjects = nullptr;
  ASSEMBLY *pAssembly                  = nullptr;

  if (pCharacter == nullptr) {
    mud_log("SYSERR: NULL assemblyCheckComponents(): 'pCharacter'.");
    return (false);
  }
  if ((pAssembly = assemblyGetAssemblyPtr(g, lVnum)) == nullptr) {
    mud_log("SYSERR: NULL assemblyCheckComponents(): Invalid 'lVnum' #{:d}.", lVnum);
    return (false);
  }

  if (pAssembly->pComponents == nullptr)
    return (false);
  else if (pAssembly->lNumComponents <= 0)
    return (false);

  ppComponentObjects = new obj_data *[pAssembly->lNumComponents]();

  for (i = 0; i < pAssembly->lNumComponents && bOk; i++) {
    if (!obj_proto_of(g, lRnum = pAssembly->pComponents[i].lVnum))
      bOk = false;
    else {
      if (pAssembly->pComponents[i].bInRoom) {
        if ((ppComponentObjects[i] = get_obj_in_list_num(g, lRnum,
                                                         room_get_contents(g, char_get_in_room(pCharacter)))) == nullptr)
          bOk = false;
        else {
          obj_from_room(g, ppComponentObjects[i]);
        }
      } else {
        if ((ppComponentObjects[i] = get_obj_in_list_num(g, lRnum,
                                                         char_get_inventory(pCharacter))) == nullptr)
          bOk = false;
        else {
          obj_from_char(g, ppComponentObjects[i]);
        }
      }
    }
  }

  for (i = 0; i < pAssembly->lNumComponents; i++) {
    if (ppComponentObjects[i] == nullptr)
      continue;

    if (pAssembly->pComponents[i].bExtract && bOk && extract_yes)
      extract_obj(g, ppComponentObjects[i]);
    else if (pAssembly->pComponents[i].bInRoom)
      obj_to_room(g, ppComponentObjects[i], char_get_in_room(pCharacter));
    else
      obj_to_char(g, ppComponentObjects[i], pCharacter);
  }

  delete[] ppComponentObjects;

  return (bOk);
}

bool assemblyCreate(GameWorld *g, obj_vnum lVnum, int iAssembledType)
{
  long lBottom                = 0;
  long lMiddle                = 0;
  long lTop                   = 0;
  ASSEMBLY *pNewAssemblyTable = nullptr;

  if (lVnum.value < 0)
    return (false);
  else if (iAssembledType < 0 || iAssembledType >= MAX_ASSM)
    return (false);

  if (g->g_pAssemblyTable == nullptr) {
    g->g_pAssemblyTable = new ASSEMBLY[1]();
    g->g_lNumAssemblies = 1;
  } else {
    lTop = g->g_lNumAssemblies - 1;

    for (;;) {
      lMiddle = (lBottom + lTop) / 2;

      if (g->g_pAssemblyTable[lMiddle].lVnum == lVnum)
        return (false);
      else if (lBottom >= lTop)
        break;
      else if (g->g_pAssemblyTable[lMiddle].lVnum > lVnum)
        lTop = lMiddle - 1;
      else
        lBottom = lMiddle + 1;
    }

    if (g->g_pAssemblyTable[lMiddle].lVnum <= lVnum)
      lMiddle += 1;

    pNewAssemblyTable = new ASSEMBLY[g->g_lNumAssemblies + 1]();

    if (lMiddle > 0)
      std::copy_n(g->g_pAssemblyTable, lMiddle, pNewAssemblyTable);

    if (lMiddle <= g->g_lNumAssemblies - 1)
      std::copy_n(g->g_pAssemblyTable + lMiddle, g->g_lNumAssemblies - lMiddle, pNewAssemblyTable + lMiddle + 1);

    delete[] g->g_pAssemblyTable;
    g->g_pAssemblyTable = pNewAssemblyTable;
    g->g_lNumAssemblies += 1;
  }

  g->g_pAssemblyTable[lMiddle].lNumComponents  = 0;
  g->g_pAssemblyTable[lMiddle].lVnum           = lVnum;
  g->g_pAssemblyTable[lMiddle].pComponents     = nullptr;
  g->g_pAssemblyTable[lMiddle].uchAssemblyType = (unsigned char)iAssembledType;
  return (true);
}

bool assemblyDestroy(GameWorld *g, obj_vnum lVnum)
{
  long lIndex                 = 0;
  ASSEMBLY *pNewAssemblyTable = nullptr;

  /* Find the assembly with this vnum. */
  if (g->g_pAssemblyTable == nullptr || (lIndex = assemblyGetAssemblyIndex(g, lVnum)) < 0) {
    mud_log("SYSERR: assemblyDestroy(): Invalid 'lVnum' #{:d}.", lVnum);
    return (false);
  }

  /* Deallocate component array. */
  if (g->g_pAssemblyTable[lIndex].pComponents != nullptr)
    delete[] g->g_pAssemblyTable[lIndex].pComponents;

  if (g->g_lNumAssemblies > 1) {
    /* Create a new table, the same size as the old one less one item. */
    pNewAssemblyTable = new ASSEMBLY[g->g_lNumAssemblies - 1]();

    /* Copy all assemblies before the one removed into the new table. */
    if (lIndex > 0)
      std::copy_n(g->g_pAssemblyTable, lIndex, pNewAssemblyTable);

    /* Copy all assemblies after the one removed into the new table. */
    if (lIndex < g->g_lNumAssemblies - 1) {
      std::copy_n(g->g_pAssemblyTable + lIndex + 1, g->g_lNumAssemblies - lIndex - 1, pNewAssemblyTable + lIndex);
    }
  }

  /* Deallocate the old table. */
  delete[] g->g_pAssemblyTable;

  /* Decrement the assembly count and assign the new table. */
  g->g_lNumAssemblies -= 1;
  g->g_pAssemblyTable = pNewAssemblyTable;

  return (true);
}

int assemblyGetType(GameWorld *g, obj_vnum lVnum)
{
  ASSEMBLY *pAssembly = nullptr;

  if ((pAssembly = assemblyGetAssemblyPtr(g, lVnum)) == nullptr) {
    mud_log("SYSERR: assemblyGetType(): Invalid 'lVnum' #{:d}.", lVnum);
    return (-1);
  }

  return ((int)pAssembly->uchAssemblyType);
}

std::optional<obj_vnum> assemblyFindAssembly(GameWorld *g, std::string_view pszAssemblyName)
{
  long i = 0;
  obj_vnum lRnum{0};

  if (g->g_pAssemblyTable == nullptr)
    return std::nullopt;
  else if (pszAssemblyName.empty())
    return std::nullopt;

  for (i = 0; i < g->g_lNumAssemblies; i++) {
    if (!obj_proto_of(g, lRnum = g->g_pAssemblyTable[i].lVnum))
      mud_log("SYSERR: assemblyFindAssembly(): Invalid vnum #{:d} in assembly table.", g->g_pAssemblyTable[i].lVnum);
    else if (isname(pszAssemblyName, obj_get_name(obj_proto_of(g, lRnum))))
      return (g->g_pAssemblyTable[i].lVnum);
  }

  return std::nullopt;
}

static long assemblyGetAssemblyIndex(GameWorld *g, obj_vnum lVnum)
{
  long lBottom = 0;
  long lMiddle = 0;
  long lTop    = 0;

  lTop = g->g_lNumAssemblies - 1;

  for (;;) {
    lMiddle = (lBottom + lTop) / 2;

    if (g->g_pAssemblyTable[lMiddle].lVnum == lVnum)
      return (lMiddle);
    else if (lBottom >= lTop)
      return (-1);
    else if (g->g_pAssemblyTable[lMiddle].lVnum > lVnum)
      lTop = lMiddle - 1;
    else
      lBottom = lMiddle + 1;
  }
}

ASSEMBLY *assemblyGetAssemblyPtr(GameWorld *g, obj_vnum lVnum)
{
  long lIndex = 0;

  if (g->g_pAssemblyTable == nullptr)
    return (nullptr);

  if ((lIndex = assemblyGetAssemblyIndex(g, lVnum)) >= 0)
    return (g->g_pAssemblyTable + lIndex);

  return (nullptr);
}

#undef __ASSEMBLIES_C__

void free_assemblies(GameWorld *g)
{
  int i;

  if (g->g_pAssemblyTable == nullptr)
    return;

  for (i = 0; i < g->g_lNumAssemblies; i++) {
    if (g->g_pAssemblyTable[i].pComponents)
      delete[] g->g_pAssemblyTable[i].pComponents;

    g->g_pAssemblyTable[i].lNumComponents = 0;
  }

  delete[] g->g_pAssemblyTable;
}
