/* Written by tools/gen_py_structs.py: don't edit. Default-constructs each struct the Python port's
   dbat.structs holds and prints its fields, as JSON Lines on stdout, for that script to turn into the
   dataclasses' defaults. */
#include <array>
#include <cstdio>
#include <cstdlib>
#include <deque>
#include <format>
#include <list>
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <string_view>
#include <type_traits>
#include <utility>
#include <vector>

#include "dbat/account.hpp"
#include "dbat/act.attack.hpp"
#include "dbat/act.comm.hpp"
#include "dbat/act.informative.hpp"
#include "dbat/act.item.hpp"
#include "dbat/act.misc.hpp"
#include "dbat/act.movement.hpp"
#include "dbat/act.offensive.hpp"
#include "dbat/act.other.hpp"
#include "dbat/act.social.hpp"
#include "dbat/act.wizard.hpp"
#include "dbat/aedit.hpp"
#include "dbat/affect.hpp"
#include "dbat/affected.hpp"
#include "dbat/alias.hpp"
#include "dbat/args.hpp"
#include "dbat/arrays.hpp"
#include "dbat/assedit.hpp"
#include "dbat/assemblies.hpp"
#include "dbat/auction.hpp"
#include "dbat/ban.hpp"
#include "dbat/boards.hpp"
#include "dbat/broadcast.hpp"
#include "dbat/cedit.hpp"
#include "dbat/character_utils.hpp"
#include "dbat/characters.hpp"
#include "dbat/chargen_draft.hpp"
#include "dbat/class.hpp"
#include "dbat/cmdargs.hpp"
#include "dbat/combat.hpp"
#include "dbat/comm.hpp"
#include "dbat/command.hpp"
#include "dbat/con_states.hpp"
#include "dbat/config.hpp"
#include "dbat/context_help.hpp"
#include "dbat/copyover.hpp"
#include "dbat/db.hpp"
#include "dbat/descriptor.hpp"
#include "dbat/descriptor_utils.hpp"
#include "dbat/dg_event.hpp"
#include "dbat/dg_olc.hpp"
#include "dbat/dg_scripts.hpp"
#include "dbat/disabled.hpp"
#include "dbat/extract.hpp"
#include "dbat/extradesc.hpp"
#include "dbat/feats.hpp"
#include "dbat/fight.hpp"
#include "dbat/fileop.hpp"
#include "dbat/flag_set.hpp"
#include "dbat/format.hpp"
#include "dbat/game_world.hpp"
#include "dbat/gengld.hpp"
#include "dbat/genmob.hpp"
#include "dbat/genobj.hpp"
#include "dbat/genolc.hpp"
#include "dbat/genshp.hpp"
#include "dbat/genwld.hpp"
#include "dbat/genzon.hpp"
#include "dbat/graph.hpp"
#include "dbat/guild.hpp"
#include "dbat/guild_utils.hpp"
#include "dbat/handler.hpp"
#include "dbat/hedit.hpp"
#include "dbat/help.hpp"
#include "dbat/house.hpp"
#include "dbat/hsedit.hpp"
#include "dbat/improved-edit.hpp"
#include "dbat/index.hpp"
#include "dbat/interpreter.hpp"
#include "dbat/iterate.hpp"
#include "dbat/local_limits.hpp"
#include "dbat/log.hpp"
#include "dbat/magic.hpp"
#include "dbat/mail.hpp"
#include "dbat/maputils.hpp"
#include "dbat/medit.hpp"
#include "dbat/mobact.hpp"
#include "dbat/modify.hpp"
#include "dbat/name_table.hpp"
#include "dbat/oasis_copy.hpp"
#include "dbat/oasis_delete.hpp"
#include "dbat/obj_edit.hpp"
#include "dbat/object_records.hpp"
#include "dbat/object_systems.hpp"
#include "dbat/object_utils.hpp"
#include "dbat/objects.hpp"
#include "dbat/objsave.hpp"
#include "dbat/pfdefaults.hpp"
#include "dbat/players.hpp"
#include "dbat/races.hpp"
#include "dbat/random.hpp"
#include "dbat/registry.hpp"
#include "dbat/relocate.hpp"
#include "dbat/reset.hpp"
#include "dbat/room_utils.hpp"
#include "dbat/rooms.hpp"
#include "dbat/screen.hpp"
#include "dbat/search.hpp"
#include "dbat/sedit.hpp"
#include "dbat/ship.hpp"
#include "dbat/shop.hpp"
#include "dbat/shop_utils.hpp"
#include "dbat/social.hpp"
#include "dbat/spec_assign.hpp"
#include "dbat/spec_procs.hpp"
#include "dbat/spell_parser.hpp"
#include "dbat/spells.hpp"
#include "dbat/statedit.hpp"
#include "dbat/stringutils.hpp"
#include "dbat/techniques.hpp"
#include "dbat/tedit.hpp"
#include "dbat/text_files.hpp"
#include "dbat/time.hpp"
#include "dbat/transformations.hpp"
#include "dbat/utils.hpp"
#include "dbat/vehicles.hpp"
#include "dbat/vnum.hpp"
#include "dbat/vnum_lookup.hpp"
#include "dbat/weather.hpp"
#include "dbat/world_audit.hpp"
#include "dbat/world_files.hpp"
#include "dbat/zone_utils.hpp"
#include "dbat/zones.hpp"
#include "dbat/consts/adminflags.hpp"
#include "dbat/consts/admlevel.hpp"
#include "dbat/consts/affflags.hpp"
#include "dbat/consts/aligns.hpp"
#include "dbat/consts/appearance.hpp"
#include "dbat/consts/applies.hpp"
#include "dbat/consts/assemblytypes.hpp"
#include "dbat/consts/attacks.hpp"
#include "dbat/consts/auction.hpp"
#include "dbat/consts/autoexit.hpp"
#include "dbat/consts/bonus.hpp"
#include "dbat/consts/colors.hpp"
#include "dbat/consts/conditions.hpp"
#include "dbat/consts/constates.hpp"
#include "dbat/consts/create.hpp"
#include "dbat/consts/deathtype.hpp"
#include "dbat/consts/directions.hpp"
#include "dbat/consts/exitflags.hpp"
#include "dbat/consts/feats.hpp"
#include "dbat/consts/fightprefs.hpp"
#include "dbat/consts/fish.hpp"
#include "dbat/consts/history.hpp"
#include "dbat/consts/itemdata.hpp"
#include "dbat/consts/magic.hpp"
#include "dbat/consts/materials.hpp"
#include "dbat/consts/maximums.hpp"
#include "dbat/consts/mobflags.hpp"
#include "dbat/consts/npc.hpp"
#include "dbat/consts/playerflags.hpp"
#include "dbat/consts/positions.hpp"
#include "dbat/consts/prefflags.hpp"
#include "dbat/consts/pulse.hpp"
#include "dbat/consts/races.hpp"
#include "dbat/consts/recipes.hpp"
#include "dbat/consts/rents.hpp"
#include "dbat/consts/roomflags.hpp"
#include "dbat/consts/sectortypes.hpp"
#include "dbat/consts/senseis.hpp"
#include "dbat/consts/sex.hpp"
#include "dbat/consts/shadowdragons.hpp"
#include "dbat/consts/shopflags.hpp"
#include "dbat/consts/sizes.hpp"
#include "dbat/consts/skills.hpp"
#include "dbat/consts/songs.hpp"
#include "dbat/consts/time.hpp"
#include "dbat/consts/tradeflags.hpp"
#include "dbat/consts/triggers.hpp"
#include "dbat/consts/types.hpp"
#include "dbat/consts/version.hpp"
#include "dbat/consts/weapons.hpp"
#include "dbat/consts/weather.hpp"
#include "dbat/consts/zoneflags.hpp"

namespace {

std::string js(std::string_view s)
{
  std::string out = "\"";
  for (char ch : s) {
    const auto c = static_cast<unsigned char>(ch);
    if (c == '"')
      out += "\\\"";
    else if (c == '\\')
      out += "\\\\";
    else if (c < 0x20 || c >= 0x7f)
      out += std::format("\\u{:04x}", c);
    else
      out += static_cast<char>(c);
  }
  return out + "\"";
}

[[noreturn]] void refuse(const char *what)
{
  std::fprintf(stderr, "dbat_py_structs: a default %s isn't empty\n", what);
  std::exit(1);
}

template <class T> struct is_vnum : std::false_type {};
template <class Tag> struct is_vnum<vnum<Tag>> : std::true_type {};
template <class T> struct is_flags : std::false_type {};
template <class E> struct is_flags<flag_set<E>> : std::true_type {};
template <class T> struct is_owned : std::false_type {};
template <class T> struct is_owned<owned<T>> : std::true_type {};
template <class T> struct is_smart : std::false_type {};
template <class T> struct is_smart<std::unique_ptr<T>> : std::true_type {};
template <class T> struct is_smart<std::shared_ptr<T>> : std::true_type {};
template <class T> struct is_array : std::false_type {};
template <class T, std::size_t N> struct is_array<std::array<T, N>> : std::true_type {};
template <class T> struct is_optional : std::false_type {};
template <class T> struct is_optional<std::optional<T>> : std::true_type {};
template <class T> struct is_table : std::false_type {};
template <class T> struct is_table<id_table<T>> : std::true_type {};
template <class T, class V> struct is_table<vnum_table<T, V>> : std::true_type {};

std::string dump_struct(const account &x);
std::string dump_struct(const extra_descr_data &x);
std::string dump_struct(const obj_affected_type &x);
std::string dump_struct(const affected_type &x);
std::string dump_struct(const assembly_data &x);
std::string dump_struct(const component_data &x);
std::string dump_struct(const ban_list_element &x);
std::string dump_struct(const board_msg &x);
std::string dump_struct(const board_memory &x);
std::string dump_struct(const board_info &x);
std::string dump_struct(const aging_data &x);
std::string dump_struct(const command_info &x);
std::string dump_struct(const alias_data &x);
std::string dump_struct(const time_data &x);
std::string dump_struct(const pclean_criteria_data &x);
std::string dump_struct(const abil_data &x);
std::string dump_struct(const skill_data &x);
std::string dump_struct(const player_special_data &x);
std::string dump_struct(const mob_special_data &x);
std::string dump_struct(const char_data &x);
std::string dump_struct(const transform_bonus &x);
std::string dump_struct(const transforms_available &x);
std::string dump_struct(const weather_data &x);
std::string dump_struct(const time_info_data &x);
std::string dump_struct(const chargen_draft &x);
std::string dump_struct(const pobj_order &x);
std::string dump_struct(const txt_line &x);
std::string dump_struct(const txt_q &x);
std::string dump_struct(const output_buffer &x);
std::string dump_struct(const descriptor_data &x);
std::string dump_struct(const act_msgs &x);
std::string dump_struct(const con_state &x);
std::string dump_struct(const game_data &x);
std::string dump_struct(const crash_save_data &x);
std::string dump_struct(const room_numbers &x);
std::string dump_struct(const game_operation &x);
std::string dump_struct(const autowiz_data &x);
std::string dump_struct(const tick_data &x);
std::string dump_struct(const advance_data &x);
std::string dump_struct(const creation_data &x);
std::string dump_struct(const config_data &x);
std::string dump_struct(const event &x);
std::string dump_struct(const queue &x);
std::string dump_struct(const q_element &x);
std::string dump_struct(const script_owner &x);
std::string dump_struct(const reset_com &x);
std::string dump_struct(const zone_data &x);
std::string dump_struct(const trig_data &x);
std::string dump_struct(const script_data &x);
std::string dump_struct(const wait_event_data &x);
std::string dump_struct(const script_memory &x);
std::string dump_struct(const run_result &x);
std::string dump_struct(const dg_run_ctx &x);
std::string dump_struct(const disabled_data &x);
std::string dump_struct(const feat_info &x);
std::string dump_struct(const spell_info_type &x);
std::string dump_struct(const attack_hit_type &x);
std::string dump_struct(const help_index_element &x);
std::string dump_struct(const room_direction_data &x);
std::string dump_struct(const room_data &x);
std::string dump_struct(const guild_data &x);
std::string dump_struct(const obj_spellbook_spell &x);
std::string dump_struct(const obj_data &x);
std::string dump_struct(const shop_buy_data &x);
std::string dump_struct(const shop_data &x);
std::string dump_struct(const stack_data &x);
std::string dump_struct(const house_control_rec &x);
std::string dump_struct(const house_control_file &x);
std::string dump_struct(const mail_letter &x);
std::string dump_struct(const mapstruct &x);
std::string dump_struct(const save_list_data &x);
std::string dump_struct(const GameWorld &x);
std::string dump_struct(const player_index_element &x);
std::string dump_struct(const gauntlet_mob &x);
std::string dump_struct(const social_messg &x);
std::string dump_struct(const obj_index_data &x);
std::string dump_struct(const mob_index_data &x);
std::string dump_struct(const trig_index_data &x);

template <class T> std::string dump(const T &x)
{
  if constexpr (std::is_same_v<T, bool>)
    return std::format(R"({{"t":"bool","v":{}}})", x);
  else if constexpr (std::is_same_v<T, char>)
    return std::format(R"({{"t":"char","v":{}}})", static_cast<int>(static_cast<unsigned char>(x)));
  else if constexpr (std::is_integral_v<T>)
    return std::format(R"({{"t":"int","v":{}}})", x);
  else if constexpr (std::is_floating_point_v<T>)
    return std::format(R"({{"t":"float","v":"{}"}})", static_cast<double>(x));
  else if constexpr (std::is_enum_v<T>)
    return std::format(R"({{"t":"enum","v":{}}})", static_cast<long long>(std::to_underlying(x)));
  else if constexpr (std::is_pointer_v<T> || std::is_member_pointer_v<T>) {
    if (x)
      refuse("pointer");
    return R"({"t":"none"})";
  } else if constexpr (std::is_same_v<T, std::string> || std::is_same_v<T, std::string_view>)
    return std::format(R"({{"t":"str","v":{}}})", js(x));
  else if constexpr (is_vnum<T>::value)
    return std::format(R"({{"t":"vnum","v":{}}})", x.value);
  else if constexpr (is_flags<T>::value) {
    auto w = x.words();
    return std::format(R"({{"t":"flags","v":[{},{},{},{}]}})", w[0], w[1], w[2], w[3]);
  } else if constexpr (is_owned<T>::value || is_smart<T>::value) {
    if (x)
      refuse("owned pointer");
    return R"({"t":"none"})";
  } else if constexpr (is_optional<T>::value)
    return x ? dump(*x) : std::string(R"({"t":"none"})");
  else if constexpr (std::is_same_v<T, id_list> || is_table<T>::value) {
    if (!x.empty())
      refuse("table");
    return R"({"t":"empty"})";
  } else if constexpr (requires { dump_struct(x); })
    return dump_struct(x);
  else if constexpr (is_array<T>::value) {
    std::string out = R"({"t":"list","v":[)";
    std::size_t i   = 0;
    for (const auto &e : x)
      out += (i++ ? "," : "") + dump(e);
    return out + "]}";
  } else if constexpr (requires { x.empty(); x.begin(); }) { /* vector, list, deque, map */
    if (!x.empty())
      refuse("container");
    return R"({"t":"empty"})";
  } else
    static_assert(sizeof(T) == 0, "a field gen_py_structs.py can't dump");
}

std::string dump_struct(const account &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"user\":" + dump(x.user);
  out += std::string(out.size() > 1 ? "," : "") + "\"email\":" + dump(x.email);
  out += std::string(out.size() > 1 ? "," : "") + "\"pass\":" + dump(x.pass);
  out += std::string(out.size() > 1 ? "," : "") + "\"total\":" + dump(x.total);
  out += std::string(out.size() > 1 ? "," : "") + "\"rpp\":" + dump(x.rpp);
  out += std::string(out.size() > 1 ? "," : "") + "\"slots\":" + dump(x.slots);
  out += std::string(out.size() > 1 ? "," : "") + "\"level\":" + dump(x.level);
  out += std::string(out.size() > 1 ? "," : "") + "\"customfile\":" + dump(x.customfile);
  out += std::string(out.size() > 1 ? "," : "") + "\"rbank\":" + dump(x.rbank);
  return R"({"t":"struct","s":"account","v":)" + out + "}}";
}

std::string dump_struct(const extra_descr_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"keyword\":" + dump(x.keyword);
  out += std::string(out.size() > 1 ? "," : "") + "\"description\":" + dump(x.description);
  return R"({"t":"struct","s":"extra_descr_data","v":)" + out + "}}";
}

std::string dump_struct(const obj_affected_type &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"location\":" + dump(x.location);
  out += std::string(out.size() > 1 ? "," : "") + "\"specific\":" + dump(x.specific);
  out += std::string(out.size() > 1 ? "," : "") + "\"modifier\":" + dump(x.modifier);
  return R"({"t":"struct","s":"obj_affected_type","v":)" + out + "}}";
}

std::string dump_struct(const affected_type &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"type\":" + dump(x.type);
  out += std::string(out.size() > 1 ? "," : "") + "\"duration\":" + dump(x.duration);
  out += std::string(out.size() > 1 ? "," : "") + "\"modifier\":" + dump(x.modifier);
  out += std::string(out.size() > 1 ? "," : "") + "\"location\":" + dump(x.location);
  out += std::string(out.size() > 1 ? "," : "") + "\"specific\":" + dump(x.specific);
  out += std::string(out.size() > 1 ? "," : "") + "\"bitvector\":" + dump(x.bitvector);
  return R"({"t":"struct","s":"affected_type","v":)" + out + "}}";
}

std::string dump_struct(const assembly_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"lVnum\":" + dump(x.lVnum);
  out += std::string(out.size() > 1 ? "," : "") + "\"lNumComponents\":" + dump(x.lNumComponents);
  out += std::string(out.size() > 1 ? "," : "") + "\"uchAssemblyType\":" + dump(x.uchAssemblyType);
  out += std::string(out.size() > 1 ? "," : "") + "\"pComponents\":" + dump(x.pComponents);
  return R"({"t":"struct","s":"assembly_data","v":)" + out + "}}";
}

std::string dump_struct(const component_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"bExtract\":" + dump(x.bExtract);
  out += std::string(out.size() > 1 ? "," : "") + "\"bInRoom\":" + dump(x.bInRoom);
  out += std::string(out.size() > 1 ? "," : "") + "\"lVnum\":" + dump(x.lVnum);
  return R"({"t":"struct","s":"component_data","v":)" + out + "}}";
}

std::string dump_struct(const ban_list_element &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"site\":" + dump(x.site);
  out += std::string(out.size() > 1 ? "," : "") + "\"type\":" + dump(x.type);
  out += std::string(out.size() > 1 ? "," : "") + "\"date\":" + dump(x.date);
  out += std::string(out.size() > 1 ? "," : "") + "\"name\":" + dump(x.name);
  out += std::string(out.size() > 1 ? "," : "") + "\"next\":" + dump(x.next);
  return R"({"t":"struct","s":"ban_list_element","v":)" + out + "}}";
}

std::string dump_struct(const board_msg &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"timestamp\":" + dump(x.timestamp);
  out += std::string(out.size() > 1 ? "," : "") + "\"subject\":" + dump(x.subject);
  out += std::string(out.size() > 1 ? "," : "") + "\"data\":" + dump(x.data);
  out += std::string(out.size() > 1 ? "," : "") + "\"next\":" + dump(x.next);
  out += std::string(out.size() > 1 ? "," : "") + "\"prev\":" + dump(x.prev);
  out += std::string(out.size() > 1 ? "," : "") + "\"name\":" + dump(x.name);
  return R"({"t":"struct","s":"board_msg","v":)" + out + "}}";
}

std::string dump_struct(const board_memory &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"timestamp\":" + dump(x.timestamp);
  out += std::string(out.size() > 1 ? "," : "") + "\"next\":" + dump(x.next);
  out += std::string(out.size() > 1 ? "," : "") + "\"name\":" + dump(x.name);
  return R"({"t":"struct","s":"board_memory","v":)" + out + "}}";
}

std::string dump_struct(const board_info &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"read_lvl\":" + dump(x.read_lvl);
  out += std::string(out.size() > 1 ? "," : "") + "\"write_lvl\":" + dump(x.write_lvl);
  out += std::string(out.size() > 1 ? "," : "") + "\"remove_lvl\":" + dump(x.remove_lvl);
  out += std::string(out.size() > 1 ? "," : "") + "\"num_messages\":" + dump(x.num_messages);
  out += std::string(out.size() > 1 ? "," : "") + "\"vnum\":" + dump(x.vnum);
  out += std::string(out.size() > 1 ? "," : "") + "\"next\":" + dump(x.next);
  out += std::string(out.size() > 1 ? "," : "") + "\"messages\":" + dump(x.messages);
  out += std::string(out.size() > 1 ? "," : "") + "\"version\":" + dump(x.version);
  out += std::string(out.size() > 1 ? "," : "") + "\"memory\":" + dump(x.memory);
  return R"({"t":"struct","s":"board_info","v":)" + out + "}}";
}

std::string dump_struct(const aging_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"adult\":" + dump(x.adult);
  out += std::string(out.size() > 1 ? "," : "") + "\"classdice\":" + dump(x.classdice);
  out += std::string(out.size() > 1 ? "," : "") + "\"middle\":" + dump(x.middle);
  out += std::string(out.size() > 1 ? "," : "") + "\"old\":" + dump(x.old);
  out += std::string(out.size() > 1 ? "," : "") + "\"venerable\":" + dump(x.venerable);
  out += std::string(out.size() > 1 ? "," : "") + "\"maxdice\":" + dump(x.maxdice);
  return R"({"t":"struct","s":"aging_data","v":)" + out + "}}";
}

std::string dump_struct(const command_info &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"command\":" + dump(x.command);
  out += std::string(out.size() > 1 ? "," : "") + "\"sort_as\":" + dump(x.sort_as);
  out += std::string(out.size() > 1 ? "," : "") + "\"minimum_position\":" + dump(x.minimum_position);
  out += std::string(out.size() > 1 ? "," : "") + "\"command_pointer\":" + dump(x.command_pointer);
  out += std::string(out.size() > 1 ? "," : "") + "\"minimum_level\":" + dump(x.minimum_level);
  out += std::string(out.size() > 1 ? "," : "") + "\"minimum_admlevel\":" + dump(x.minimum_admlevel);
  out += std::string(out.size() > 1 ? "," : "") + "\"subcmd\":" + dump(x.subcmd);
  return R"({"t":"struct","s":"command_info","v":)" + out + "}}";
}

std::string dump_struct(const alias_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"alias\":" + dump(x.alias);
  out += std::string(out.size() > 1 ? "," : "") + "\"replacement\":" + dump(x.replacement);
  out += std::string(out.size() > 1 ? "," : "") + "\"type\":" + dump(x.type);
  return R"({"t":"struct","s":"alias_data","v":)" + out + "}}";
}

std::string dump_struct(const time_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"birth\":" + dump(x.birth);
  out += std::string(out.size() > 1 ? "," : "") + "\"created\":" + dump(x.created);
  out += std::string(out.size() > 1 ? "," : "") + "\"maxage\":" + dump(x.maxage);
  out += std::string(out.size() > 1 ? "," : "") + "\"logon\":" + dump(x.logon);
  out += std::string(out.size() > 1 ? "," : "") + "\"played\":" + dump(x.played);
  return R"({"t":"struct","s":"time_data","v":)" + out + "}}";
}

std::string dump_struct(const pclean_criteria_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"level\":" + dump(x.level);
  out += std::string(out.size() > 1 ? "," : "") + "\"days\":" + dump(x.days);
  return R"({"t":"struct","s":"pclean_criteria_data","v":)" + out + "}}";
}

std::string dump_struct(const abil_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"str\":" + dump(x.str);
  out += std::string(out.size() > 1 ? "," : "") + "\"intel\":" + dump(x.intel);
  out += std::string(out.size() > 1 ? "," : "") + "\"wis\":" + dump(x.wis);
  out += std::string(out.size() > 1 ? "," : "") + "\"dex\":" + dump(x.dex);
  out += std::string(out.size() > 1 ? "," : "") + "\"con\":" + dump(x.con);
  out += std::string(out.size() > 1 ? "," : "") + "\"cha\":" + dump(x.cha);
  return R"({"t":"struct","s":"abil_data","v":)" + out + "}}";
}

std::string dump_struct(const skill_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"base\":" + dump(x.base);
  out += std::string(out.size() > 1 ? "," : "") + "\"mod\":" + dump(x.mod);
  out += std::string(out.size() > 1 ? "," : "") + "\"perf\":" + dump(x.perf);
  return R"({"t":"struct","s":"skill_data","v":)" + out + "}}";
}

std::string dump_struct(const player_special_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"poofin\":" + dump(x.poofin);
  out += std::string(out.size() > 1 ? "," : "") + "\"poofout\":" + dump(x.poofout);
  out += std::string(out.size() > 1 ? "," : "") + "\"aliases\":" + dump(x.aliases);
  out += std::string(out.size() > 1 ? "," : "") + "\"last_tell\":" + dump(x.last_tell);
  out += std::string(out.size() > 1 ? "," : "") + "\"last_olc_targ\":" + dump(x.last_olc_targ);
  out += std::string(out.size() > 1 ? "," : "") + "\"last_olc_mode\":" + dump(x.last_olc_mode);
  out += std::string(out.size() > 1 ? "," : "") + "\"host\":" + dump(x.host);
  out += std::string(out.size() > 1 ? "," : "") + "\"wimp_level\":" + dump(x.wimp_level);
  out += std::string(out.size() > 1 ? "," : "") + "\"freeze_level\":" + dump(x.freeze_level);
  out += std::string(out.size() > 1 ? "," : "") + "\"invis_level\":" + dump(x.invis_level);
  out += std::string(out.size() > 1 ? "," : "") + "\"load_room\":" + dump(x.load_room);
  out += std::string(out.size() > 1 ? "," : "") + "\"skills\":" + dump(x.skills);
  out += std::string(out.size() > 1 ? "," : "") + "\"pref\":" + dump(x.pref);
  out += std::string(out.size() > 1 ? "," : "") + "\"player_flags\":" + dump(x.player_flags);
  out += std::string(out.size() > 1 ? "," : "") + "\"bad_pws\":" + dump(x.bad_pws);
  out += std::string(out.size() > 1 ? "," : "") + "\"conditions\":" + dump(x.conditions);
  out += std::string(out.size() > 1 ? "," : "") + "\"practice_points\":" + dump(x.practice_points);
  out += std::string(out.size() > 1 ? "," : "") + "\"comm_hist\":" + dump(x.comm_hist);
  out += std::string(out.size() > 1 ? "," : "") + "\"olc_zone\":" + dump(x.olc_zone);
  out += std::string(out.size() > 1 ? "," : "") + "\"speaking\":" + dump(x.speaking);
  out += std::string(out.size() > 1 ? "," : "") + "\"color_choices\":" + dump(x.color_choices);
  out += std::string(out.size() > 1 ? "," : "") + "\"murder\":" + dump(x.murder);
  out += std::string(out.size() > 1 ? "," : "") + "\"trainstr\":" + dump(x.trainstr);
  out += std::string(out.size() > 1 ? "," : "") + "\"trainint\":" + dump(x.trainint);
  out += std::string(out.size() > 1 ? "," : "") + "\"traincon\":" + dump(x.traincon);
  out += std::string(out.size() > 1 ? "," : "") + "\"trainwis\":" + dump(x.trainwis);
  out += std::string(out.size() > 1 ? "," : "") + "\"trainagl\":" + dump(x.trainagl);
  out += std::string(out.size() > 1 ? "," : "") + "\"trainspd\":" + dump(x.trainspd);
  out += std::string(out.size() > 1 ? "," : "") + "\"carrying_uid\":" + dump(x.carrying_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"carried_by_uid\":" + dump(x.carried_by_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"racial_pref\":" + dump(x.racial_pref);
  out += std::string(out.size() > 1 ? "," : "") + "\"gauntlet\":" + dump(x.gauntlet);
  out += std::string(out.size() > 1 ? "," : "") + "\"tlevel\":" + dump(x.tlevel);
  out += std::string(out.size() > 1 ? "," : "") + "\"ability_trains\":" + dump(x.ability_trains);
  out += std::string(out.size() > 1 ? "," : "") + "\"feat_points\":" + dump(x.feat_points);
  return R"({"t":"struct","s":"player_special_data","v":)" + out + "}}";
}

std::string dump_struct(const mob_special_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"memory\":" + dump(x.memory);
  out += std::string(out.size() > 1 ? "," : "") + "\"newitem\":" + dump(x.newitem);
  out += std::string(out.size() > 1 ? "," : "") + "\"attack_type\":" + dump(x.attack_type);
  out += std::string(out.size() > 1 ? "," : "") + "\"default_pos\":" + dump(x.default_pos);
  out += std::string(out.size() > 1 ? "," : "") + "\"damnodice\":" + dump(x.damnodice);
  out += std::string(out.size() > 1 ? "," : "") + "\"damsizedice\":" + dump(x.damsizedice);
  return R"({"t":"struct","s":"mob_special_data","v":)" + out + "}}";
}

std::string dump_struct(const char_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"id\":" + dump(x.id);
  out += std::string(out.size() > 1 ? "," : "") + "\"idnum\":" + dump(x.idnum);
  out += std::string(out.size() > 1 ? "," : "") + "\"pfilepos\":" + dump(x.pfilepos);
  out += std::string(out.size() > 1 ? "," : "") + "\"nr\":" + dump(x.nr);
  out += std::string(out.size() > 1 ? "," : "") + "\"in_room\":" + dump(x.in_room);
  out += std::string(out.size() > 1 ? "," : "") + "\"was_in_room\":" + dump(x.was_in_room);
  out += std::string(out.size() > 1 ? "," : "") + "\"wait\":" + dump(x.wait);
  out += std::string(out.size() > 1 ? "," : "") + "\"name\":" + dump(x.name);
  out += std::string(out.size() > 1 ? "," : "") + "\"short_descr\":" + dump(x.short_descr);
  out += std::string(out.size() > 1 ? "," : "") + "\"long_descr\":" + dump(x.long_descr);
  out += std::string(out.size() > 1 ? "," : "") + "\"description\":" + dump(x.description);
  out += std::string(out.size() > 1 ? "," : "") + "\"title\":" + dump(x.title);
  out += std::string(out.size() > 1 ? "," : "") + "\"size\":" + dump(x.size);
  out += std::string(out.size() > 1 ? "," : "") + "\"sex\":" + dump(x.sex);
  out += std::string(out.size() > 1 ? "," : "") + "\"race\":" + dump(x.race);
  out += std::string(out.size() > 1 ? "," : "") + "\"chclass\":" + dump(x.chclass);
  out += std::string(out.size() > 1 ? "," : "") + "\"admlevel\":" + dump(x.admlevel);
  out += std::string(out.size() > 1 ? "," : "") + "\"admflags\":" + dump(x.admflags);
  out += std::string(out.size() > 1 ? "," : "") + "\"hometown\":" + dump(x.hometown);
  out += std::string(out.size() > 1 ? "," : "") + "\"time\":" + dump(x.time);
  out += std::string(out.size() > 1 ? "," : "") + "\"weight\":" + dump(x.weight);
  out += std::string(out.size() > 1 ? "," : "") + "\"height\":" + dump(x.height);
  out += std::string(out.size() > 1 ? "," : "") + "\"alignment\":" + dump(x.alignment);
  out += std::string(out.size() > 1 ? "," : "") + "\"hairl\":" + dump(x.hairl);
  out += std::string(out.size() > 1 ? "," : "") + "\"hairs\":" + dump(x.hairs);
  out += std::string(out.size() > 1 ? "," : "") + "\"hairc\":" + dump(x.hairc);
  out += std::string(out.size() > 1 ? "," : "") + "\"skin\":" + dump(x.skin);
  out += std::string(out.size() > 1 ? "," : "") + "\"eye\":" + dump(x.eye);
  out += std::string(out.size() > 1 ? "," : "") + "\"distfea\":" + dump(x.distfea);
  out += std::string(out.size() > 1 ? "," : "") + "\"aura\":" + dump(x.aura);
  out += std::string(out.size() > 1 ? "," : "") + "\"feature\":" + dump(x.feature);
  out += std::string(out.size() > 1 ? "," : "") + "\"rdisplay\":" + dump(x.rdisplay);
  out += std::string(out.size() > 1 ? "," : "") + "\"voice\":" + dump(x.voice);
  out += std::string(out.size() > 1 ? "," : "") + "\"real_abils\":" + dump(x.real_abils);
  out += std::string(out.size() > 1 ? "," : "") + "\"aff_abils\":" + dump(x.aff_abils);
  out += std::string(out.size() > 1 ? "," : "") + "\"player_specials\":" + dump(x.player_specials);
  out += std::string(out.size() > 1 ? "," : "") + "\"mob_specials\":" + dump(x.mob_specials);
  out += std::string(out.size() > 1 ? "," : "") + "\"affected\":" + dump(x.affected);
  out += std::string(out.size() > 1 ? "," : "") + "\"equipment\":" + dump(x.equipment);
  out += std::string(out.size() > 1 ? "," : "") + "\"carrying\":" + dump(x.carrying);
  out += std::string(out.size() > 1 ? "," : "") + "\"carry_weight\":" + dump(x.carry_weight);
  out += std::string(out.size() > 1 ? "," : "") + "\"carry_items\":" + dump(x.carry_items);
  out += std::string(out.size() > 1 ? "," : "") + "\"desc\":" + dump(x.desc);
  out += std::string(out.size() > 1 ? "," : "") + "\"loguser\":" + dump(x.loguser);
  out += std::string(out.size() > 1 ? "," : "") + "\"proto_script\":" + dump(x.proto_script);
  out += std::string(out.size() > 1 ? "," : "") + "\"script\":" + dump(x.script);
  out += std::string(out.size() > 1 ? "," : "") + "\"memory\":" + dump(x.memory);
  out += std::string(out.size() > 1 ? "," : "") + "\"followers\":" + dump(x.followers);
  out += std::string(out.size() > 1 ? "," : "") + "\"master_uid\":" + dump(x.master_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"master_id\":" + dump(x.master_id);
  out += std::string(out.size() > 1 ? "," : "") + "\"fighting_uid\":" + dump(x.fighting_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"position\":" + dump(x.position);
  out += std::string(out.size() > 1 ? "," : "") + "\"timer\":" + dump(x.timer);
  out += std::string(out.size() > 1 ? "," : "") + "\"sits_uid\":" + dump(x.sits_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"blocks_uid\":" + dump(x.blocks_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"blocked_uid\":" + dump(x.blocked_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"absorbing_uid\":" + dump(x.absorbing_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"absorbby_uid\":" + dump(x.absorbby_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"defender_uid\":" + dump(x.defender_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"defending_uid\":" + dump(x.defending_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"poisonby_uid\":" + dump(x.poisonby_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"grap\":" + dump(x.grap);
  out += std::string(out.size() > 1 ? "," : "") + "\"grappling_uid\":" + dump(x.grappling_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"grappled_uid\":" + dump(x.grappled_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"skill_slots\":" + dump(x.skill_slots);
  out += std::string(out.size() > 1 ? "," : "") + "\"forgeting\":" + dump(x.forgeting);
  out += std::string(out.size() > 1 ? "," : "") + "\"forgetcount\":" + dump(x.forgetcount);
  out += std::string(out.size() > 1 ? "," : "") + "\"mob_flags\":" + dump(x.mob_flags);
  out += std::string(out.size() > 1 ? "," : "") + "\"affected_by\":" + dump(x.affected_by);
  out += std::string(out.size() > 1 ? "," : "") + "\"song\":" + dump(x.song);
  out += std::string(out.size() > 1 ? "," : "") + "\"powerattack\":" + dump(x.powerattack);
  out += std::string(out.size() > 1 ? "," : "") + "\"combatexpertise\":" + dump(x.combatexpertise);
  out += std::string(out.size() > 1 ? "," : "") + "\"gold\":" + dump(x.gold);
  out += std::string(out.size() > 1 ? "," : "") + "\"bank_gold\":" + dump(x.bank_gold);
  out += std::string(out.size() > 1 ? "," : "") + "\"lastint\":" + dump(x.lastint);
  out += std::string(out.size() > 1 ? "," : "") + "\"level\":" + dump(x.level);
  out += std::string(out.size() > 1 ? "," : "") + "\"exp\":" + dump(x.exp);
  out += std::string(out.size() > 1 ? "," : "") + "\"upgrade\":" + dump(x.upgrade);
  out += std::string(out.size() > 1 ? "," : "") + "\"race_level\":" + dump(x.race_level);
  out += std::string(out.size() > 1 ? "," : "") + "\"level_adj\":" + dump(x.level_adj);
  out += std::string(out.size() > 1 ? "," : "") + "\"basepl\":" + dump(x.basepl);
  out += std::string(out.size() > 1 ? "," : "") + "\"baseki\":" + dump(x.baseki);
  out += std::string(out.size() > 1 ? "," : "") + "\"basest\":" + dump(x.basest);
  out += std::string(out.size() > 1 ? "," : "") + "\"max_mana\":" + dump(x.max_mana);
  out += std::string(out.size() > 1 ? "," : "") + "\"max_hit\":" + dump(x.max_hit);
  out += std::string(out.size() > 1 ? "," : "") + "\"max_move\":" + dump(x.max_move);
  out += std::string(out.size() > 1 ? "," : "") + "\"max_ki\":" + dump(x.max_ki);
  out += std::string(out.size() > 1 ? "," : "") + "\"health\":" + dump(x.health);
  out += std::string(out.size() > 1 ? "," : "") + "\"energy\":" + dump(x.energy);
  out += std::string(out.size() > 1 ? "," : "") + "\"stamina\":" + dump(x.stamina);
  out += std::string(out.size() > 1 ? "," : "") + "\"life\":" + dump(x.life);
  out += std::string(out.size() > 1 ? "," : "") + "\"suppression\":" + dump(x.suppression);
  out += std::string(out.size() > 1 ? "," : "") + "\"charge\":" + dump(x.charge);
  out += std::string(out.size() > 1 ? "," : "") + "\"chargeto\":" + dump(x.chargeto);
  out += std::string(out.size() > 1 ? "," : "") + "\"barrier\":" + dump(x.barrier);
  out += std::string(out.size() > 1 ? "," : "") + "\"boosts\":" + dump(x.boosts);
  out += std::string(out.size() > 1 ? "," : "") + "\"altitude\":" + dump(x.altitude);
  out += std::string(out.size() > 1 ? "," : "") + "\"spam\":" + dump(x.spam);
  out += std::string(out.size() > 1 ? "," : "") + "\"lastpl\":" + dump(x.lastpl);
  out += std::string(out.size() > 1 ? "," : "") + "\"lboard\":" + dump(x.lboard);
  out += std::string(out.size() > 1 ? "," : "") + "\"absorbs\":" + dump(x.absorbs);
  out += std::string(out.size() > 1 ? "," : "") + "\"ingestLearned\":" + dump(x.ingestLearned);
  out += std::string(out.size() > 1 ? "," : "") + "\"sleeptime\":" + dump(x.sleeptime);
  out += std::string(out.size() > 1 ? "," : "") + "\"foodr\":" + dump(x.foodr);
  out += std::string(out.size() > 1 ? "," : "") + "\"overf\":" + dump(x.overf);
  out += std::string(out.size() > 1 ? "," : "") + "\"tail_growth\":" + dump(x.tail_growth);
  out += std::string(out.size() > 1 ? "," : "") + "\"rage_meter\":" + dump(x.rage_meter);
  out += std::string(out.size() > 1 ? "," : "") + "\"fury\":" + dump(x.fury);
  out += std::string(out.size() > 1 ? "," : "") + "\"listenroom\":" + dump(x.listenroom);
  out += std::string(out.size() > 1 ? "," : "") + "\"eavesdir\":" + dump(x.eavesdir);
  out += std::string(out.size() > 1 ? "," : "") + "\"arenawatch\":" + dump(x.arenawatch);
  out += std::string(out.size() > 1 ? "," : "") + "\"drag_uid\":" + dump(x.drag_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"dragged_uid\":" + dump(x.dragged_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"mindlink_uid\":" + dump(x.mindlink_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"lasthit\":" + dump(x.lasthit);
  out += std::string(out.size() > 1 ? "," : "") + "\"limbs\":" + dump(x.limbs);
  out += std::string(out.size() > 1 ? "," : "") + "\"limb_condition\":" + dump(x.limb_condition);
  out += std::string(out.size() > 1 ? "," : "") + "\"bodyparts\":" + dump(x.bodyparts);
  out += std::string(out.size() > 1 ? "," : "") + "\"rewtime\":" + dump(x.rewtime);
  out += std::string(out.size() > 1 ? "," : "") + "\"genome\":" + dump(x.genome);
  out += std::string(out.size() > 1 ? "," : "") + "\"rp\":" + dump(x.rp);
  out += std::string(out.size() > 1 ? "," : "") + "\"trp\":" + dump(x.trp);
  out += std::string(out.size() > 1 ? "," : "") + "\"rbank\":" + dump(x.rbank);
  out += std::string(out.size() > 1 ? "," : "") + "\"combo\":" + dump(x.combo);
  out += std::string(out.size() > 1 ? "," : "") + "\"lastattack\":" + dump(x.lastattack);
  out += std::string(out.size() > 1 ? "," : "") + "\"combhits\":" + dump(x.combhits);
  out += std::string(out.size() > 1 ? "," : "") + "\"ping\":" + dump(x.ping);
  out += std::string(out.size() > 1 ? "," : "") + "\"radar1\":" + dump(x.radar1);
  out += std::string(out.size() > 1 ? "," : "") + "\"radar2\":" + dump(x.radar2);
  out += std::string(out.size() > 1 ? "," : "") + "\"radar3\":" + dump(x.radar3);
  out += std::string(out.size() > 1 ? "," : "") + "\"starphase\":" + dump(x.starphase);
  out += std::string(out.size() > 1 ? "," : "") + "\"mimic\":" + dump(x.mimic);
  out += std::string(out.size() > 1 ? "," : "") + "\"ccpoints\":" + dump(x.ccpoints);
  out += std::string(out.size() > 1 ? "," : "") + "\"negcount\":" + dump(x.negcount);
  out += std::string(out.size() > 1 ? "," : "") + "\"bonuses\":" + dump(x.bonuses);
  out += std::string(out.size() > 1 ? "," : "") + "\"choice\":" + dump(x.choice);
  out += std::string(out.size() > 1 ? "," : "") + "\"cooldown\":" + dump(x.cooldown);
  out += std::string(out.size() > 1 ? "," : "") + "\"backstabcool\":" + dump(x.backstabcool);
  out += std::string(out.size() > 1 ? "," : "") + "\"con_cooldown\":" + dump(x.con_cooldown);
  out += std::string(out.size() > 1 ? "," : "") + "\"con_sdcooldown\":" + dump(x.con_sdcooldown);
  out += std::string(out.size() > 1 ? "," : "") + "\"gooptime\":" + dump(x.gooptime);
  out += std::string(out.size() > 1 ? "," : "") + "\"death_type\":" + dump(x.death_type);
  out += std::string(out.size() > 1 ? "," : "") + "\"dcount\":" + dump(x.dcount);
  out += std::string(out.size() > 1 ? "," : "") + "\"droom\":" + dump(x.droom);
  out += std::string(out.size() > 1 ? "," : "") + "\"deathtime\":" + dump(x.deathtime);
  out += std::string(out.size() > 1 ? "," : "") + "\"moltexp\":" + dump(x.moltexp);
  out += std::string(out.size() > 1 ? "," : "") + "\"moltlevel\":" + dump(x.moltlevel);
  out += std::string(out.size() > 1 ? "," : "") + "\"majinizer\":" + dump(x.majinizer);
  out += std::string(out.size() > 1 ? "," : "") + "\"majinize\":" + dump(x.majinize);
  out += std::string(out.size() > 1 ? "," : "") + "\"speedboost\":" + dump(x.speedboost);
  out += std::string(out.size() > 1 ? "," : "") + "\"armor_last\":" + dump(x.armor_last);
  out += std::string(out.size() > 1 ? "," : "") + "\"accuracy\":" + dump(x.accuracy);
  out += std::string(out.size() > 1 ? "," : "") + "\"armor\":" + dump(x.armor);
  out += std::string(out.size() > 1 ? "," : "") + "\"transclass\":" + dump(x.transclass);
  out += std::string(out.size() > 1 ? "," : "") + "\"transcost\":" + dump(x.transcost);
  out += std::string(out.size() > 1 ? "," : "") + "\"kaioken\":" + dump(x.kaioken);
  out += std::string(out.size() > 1 ? "," : "") + "\"accuracy_mod\":" + dump(x.accuracy_mod);
  out += std::string(out.size() > 1 ? "," : "") + "\"fishstate\":" + dump(x.fishstate);
  out += std::string(out.size() > 1 ? "," : "") + "\"temp_prompt\":" + dump(x.temp_prompt);
  out += std::string(out.size() > 1 ? "," : "") + "\"personality\":" + dump(x.personality);
  out += std::string(out.size() > 1 ? "," : "") + "\"combine\":" + dump(x.combine);
  out += std::string(out.size() > 1 ? "," : "") + "\"linker\":" + dump(x.linker);
  out += std::string(out.size() > 1 ? "," : "") + "\"throws\":" + dump(x.throws);
  out += std::string(out.size() > 1 ? "," : "") + "\"lifeperc\":" + dump(x.lifeperc);
  out += std::string(out.size() > 1 ? "," : "") + "\"mobcharge\":" + dump(x.mobcharge);
  out += std::string(out.size() > 1 ? "," : "") + "\"preference\":" + dump(x.preference);
  out += std::string(out.size() > 1 ? "," : "") + "\"aggtimer\":" + dump(x.aggtimer);
  out += std::string(out.size() > 1 ? "," : "") + "\"blesslvl\":" + dump(x.blesslvl);
  out += std::string(out.size() > 1 ? "," : "") + "\"lifebonus\":" + dump(x.lifebonus);
  out += std::string(out.size() > 1 ? "," : "") + "\"asb\":" + dump(x.asb);
  out += std::string(out.size() > 1 ? "," : "") + "\"regen\":" + dump(x.regen);
  out += std::string(out.size() > 1 ? "," : "") + "\"original_uid\":" + dump(x.original_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"clones\":" + dump(x.clones);
  out += std::string(out.size() > 1 ? "," : "") + "\"relax_count\":" + dump(x.relax_count);
  return R"({"t":"struct","s":"char_data","v":)" + out + "}}";
}

std::string dump_struct(const transform_bonus &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"bonus\":" + dump(x.bonus);
  out += std::string(out.size() > 1 ? "," : "") + "\"mult\":" + dump(x.mult);
  out += std::string(out.size() > 1 ? "," : "") + "\"drain\":" + dump(x.drain);
  out += std::string(out.size() > 1 ? "," : "") + "\"flag\":" + dump(x.flag);
  out += std::string(out.size() > 1 ? "," : "") + "\"rpp_cost\":" + dump(x.rpp_cost);
  out += std::string(out.size() > 1 ? "," : "") + "\"requires_pl\":" + dump(x.requires_pl);
  out += std::string(out.size() > 1 ? "," : "") + "\"name\":" + dump(x.name);
  out += std::string(out.size() > 1 ? "," : "") + "\"msg_transform_self\":" + dump(x.msg_transform_self);
  out += std::string(out.size() > 1 ? "," : "") + "\"msg_transform_others\":" + dump(x.msg_transform_others);
  return R"({"t":"struct","s":"transform_bonus","v":)" + out + "}}";
}

std::string dump_struct(const transforms_available &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"number\":" + dump(x.number);
  out += std::string(out.size() > 1 ? "," : "") + "\"bonuses\":" + dump(x.bonuses);
  return R"({"t":"struct","s":"transforms_available","v":)" + out + "}}";
}

std::string dump_struct(const weather_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"pressure\":" + dump(x.pressure);
  out += std::string(out.size() > 1 ? "," : "") + "\"change\":" + dump(x.change);
  out += std::string(out.size() > 1 ? "," : "") + "\"sky\":" + dump(x.sky);
  out += std::string(out.size() > 1 ? "," : "") + "\"sunlight\":" + dump(x.sunlight);
  return R"({"t":"struct","s":"weather_data","v":)" + out + "}}";
}

std::string dump_struct(const time_info_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"hours\":" + dump(x.hours);
  out += std::string(out.size() > 1 ? "," : "") + "\"day\":" + dump(x.day);
  out += std::string(out.size() > 1 ? "," : "") + "\"month\":" + dump(x.month);
  out += std::string(out.size() > 1 ? "," : "") + "\"year\":" + dump(x.year);
  return R"({"t":"struct","s":"time_info_data","v":)" + out + "}}";
}

std::string dump_struct(const chargen_draft &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"size\":" + dump(x.size);
  out += std::string(out.size() > 1 ? "," : "") + "\"answers\":" + dump(x.answers);
  out += std::string(out.size() > 1 ? "," : "") + "\"age\":" + dump(x.age);
  out += std::string(out.size() > 1 ? "," : "") + "\"alignment\":" + dump(x.alignment);
  out += std::string(out.size() > 1 ? "," : "") + "\"forget\":" + dump(x.forget);
  return R"({"t":"struct","s":"chargen_draft","v":)" + out + "}}";
}

std::string dump_struct(const pobj_order &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"what\":" + dump(x.what);
  out += std::string(out.size() > 1 ? "," : "") + "\"asking\":" + dump(x.asking);
  out += std::string(out.size() > 1 ? "," : "") + "\"name\":" + dump(x.name);
  out += std::string(out.size() > 1 ? "," : "") + "\"short_desc\":" + dump(x.short_desc);
  out += std::string(out.size() > 1 ? "," : "") + "\"long_desc\":" + dump(x.long_desc);
  out += std::string(out.size() > 1 ? "," : "") + "\"was\":" + dump(x.was);
  out += std::string(out.size() > 1 ? "," : "") + "\"type\":" + dump(x.type);
  out += std::string(out.size() > 1 ? "," : "") + "\"weapon\":" + dump(x.weapon);
  out += std::string(out.size() > 1 ? "," : "") + "\"restrung_id\":" + dump(x.restrung_id);
  return R"({"t":"struct","s":"pobj_order","v":)" + out + "}}";
}

std::string dump_struct(const txt_line &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"text\":" + dump(x.text);
  out += std::string(out.size() > 1 ? "," : "") + "\"aliased\":" + dump(x.aliased);
  return R"({"t":"struct","s":"txt_line","v":)" + out + "}}";
}

std::string dump_struct(const txt_q &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"lines\":" + dump(x.lines);
  out += std::string(out.size() > 1 ? "," : "") + "\"typed\":" + dump(x.typed);
  return R"({"t":"struct","s":"txt_q","v":)" + out + "}}";
}

std::string dump_struct(const output_buffer &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"text\":" + dump(x.text);
  out += std::string(out.size() > 1 ? "," : "") + "\"large\":" + dump(x.large);
  return R"({"t":"struct","s":"output_buffer","v":)" + out + "}}";
}

std::string dump_struct(const descriptor_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"sock\":" + std::string(R"({"t":"opaque"})");
  out += std::string(out.size() > 1 ? "," : "") + "\"host\":" + dump(x.host);
  out += std::string(out.size() > 1 ? "," : "") + "\"bad_pws\":" + dump(x.bad_pws);
  out += std::string(out.size() > 1 ? "," : "") + "\"idle_tics\":" + dump(x.idle_tics);
  out += std::string(out.size() > 1 ? "," : "") + "\"connected\":" + dump(x.connected);
  out += std::string(out.size() > 1 ? "," : "") + "\"desc_num\":" + dump(x.desc_num);
  out += std::string(out.size() > 1 ? "," : "") + "\"login_time\":" + dump(x.login_time);
  out += std::string(out.size() > 1 ? "," : "") + "\"str\":" + dump(x.str);
  out += std::string(out.size() > 1 ? "," : "") + "\"edit_text\":" + dump(x.edit_text);
  out += std::string(out.size() > 1 ? "," : "") + "\"draft\":" + dump(x.draft);
  out += std::string(out.size() > 1 ? "," : "") + "\"backstr\":" + dump(x.backstr);
  out += std::string(out.size() > 1 ? "," : "") + "\"max_str\":" + dump(x.max_str);
  out += std::string(out.size() > 1 ? "," : "") + "\"mail_to\":" + dump(x.mail_to);
  out += std::string(out.size() > 1 ? "," : "") + "\"has_prompt\":" + dump(x.has_prompt);
  out += std::string(out.size() > 1 ? "," : "") + "\"ready\":" + std::string(R"({"t":"opaque"})");
  out += std::string(out.size() > 1 ? "," : "") + "\"raw_input\":" + dump(x.raw_input);
  out += std::string(out.size() > 1 ? "," : "") + "\"last_input\":" + dump(x.last_input);
  out += std::string(out.size() > 1 ? "," : "") + "\"out\":" + dump(x.out);
  out += std::string(out.size() > 1 ? "," : "") + "\"history\":" + dump(x.history);
  out += std::string(out.size() > 1 ? "," : "") + "\"history_pos\":" + dump(x.history_pos);
  out += std::string(out.size() > 1 ? "," : "") + "\"input\":" + dump(x.input);
  out += std::string(out.size() > 1 ? "," : "") + "\"character\":" + dump(x.character);
  out += std::string(out.size() > 1 ? "," : "") + "\"original\":" + dump(x.original);
  out += std::string(out.size() > 1 ? "," : "") + "\"snooping\":" + dump(x.snooping);
  out += std::string(out.size() > 1 ? "," : "") + "\"snoop_by\":" + dump(x.snoop_by);
  out += std::string(out.size() > 1 ? "," : "") + "\"olc\":" + std::string(R"({"t":"opaque"})");
  out += std::string(out.size() > 1 ? "," : "") + "\"acct\":" + dump(x.acct);
  out += std::string(out.size() > 1 ? "," : "") + "\"loadplay\":" + dump(x.loadplay);
  out += std::string(out.size() > 1 ? "," : "") + "\"writenew\":" + dump(x.writenew);
  out += std::string(out.size() > 1 ? "," : "") + "\"chargen\":" + dump(x.chargen);
  out += std::string(out.size() > 1 ? "," : "") + "\"newsbuf\":" + dump(x.newsbuf);
  out += std::string(out.size() > 1 ? "," : "") + "\"pobj\":" + dump(x.pobj);
  out += std::string(out.size() > 1 ? "," : "") + "\"shipmenu\":" + dump(x.shipmenu);
  out += std::string(out.size() > 1 ? "," : "") + "\"shipsize\":" + dump(x.shipsize);
  out += std::string(out.size() > 1 ? "," : "") + "\"shipextra\":" + dump(x.shipextra);
  out += std::string(out.size() > 1 ? "," : "") + "\"shields\":" + dump(x.shields);
  out += std::string(out.size() > 1 ? "," : "") + "\"armor\":" + dump(x.armor);
  out += std::string(out.size() > 1 ? "," : "") + "\"drive\":" + dump(x.drive);
  out += std::string(out.size() > 1 ? "," : "") + "\"shipweap\":" + dump(x.shipweap);
  out += std::string(out.size() > 1 ? "," : "") + "\"title\":" + dump(x.title);
  return R"({"t":"struct","s":"descriptor_data","v":)" + out + "}}";
}

std::string dump_struct(const act_msgs &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"to_char\":" + dump(x.to_char);
  out += std::string(out.size() > 1 ? "," : "") + "\"to_vict\":" + dump(x.to_vict);
  out += std::string(out.size() > 1 ? "," : "") + "\"to_room\":" + dump(x.to_room);
  out += std::string(out.size() > 1 ? "," : "") + "\"hide\":" + dump(x.hide);
  return R"({"t":"struct","s":"act_msgs","v":)" + out + "}}";
}

std::string dump_struct(const con_state &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"state\":" + dump(x.state);
  out += std::string(out.size() > 1 ? "," : "") + "\"parse\":" + dump(x.parse);
  out += std::string(out.size() > 1 ? "," : "") + "\"prompt\":" + dump(x.prompt);
  out += std::string(out.size() > 1 ? "," : "") + "\"olc\":" + dump(x.olc);
  return R"({"t":"struct","s":"con_state","v":)" + out + "}}";
}

std::string dump_struct(const game_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"pk_allowed\":" + dump(x.pk_allowed);
  out += std::string(out.size() > 1 ? "," : "") + "\"pt_allowed\":" + dump(x.pt_allowed);
  out += std::string(out.size() > 1 ? "," : "") + "\"level_can_shout\":" + dump(x.level_can_shout);
  out += std::string(out.size() > 1 ? "," : "") + "\"holler_move_cost\":" + dump(x.holler_move_cost);
  out += std::string(out.size() > 1 ? "," : "") + "\"tunnel_size\":" + dump(x.tunnel_size);
  out += std::string(out.size() > 1 ? "," : "") + "\"max_exp_gain\":" + dump(x.max_exp_gain);
  out += std::string(out.size() > 1 ? "," : "") + "\"max_exp_loss\":" + dump(x.max_exp_loss);
  out += std::string(out.size() > 1 ? "," : "") + "\"max_npc_corpse_time\":" + dump(x.max_npc_corpse_time);
  out += std::string(out.size() > 1 ? "," : "") + "\"max_pc_corpse_time\":" + dump(x.max_pc_corpse_time);
  out += std::string(out.size() > 1 ? "," : "") + "\"idle_void\":" + dump(x.idle_void);
  out += std::string(out.size() > 1 ? "," : "") + "\"idle_rent_time\":" + dump(x.idle_rent_time);
  out += std::string(out.size() > 1 ? "," : "") + "\"idle_max_level\":" + dump(x.idle_max_level);
  out += std::string(out.size() > 1 ? "," : "") + "\"dts_are_dumps\":" + dump(x.dts_are_dumps);
  out += std::string(out.size() > 1 ? "," : "") + "\"load_into_inventory\":" + dump(x.load_into_inventory);
  out += std::string(out.size() > 1 ? "," : "") + "\"track_through_doors\":" + dump(x.track_through_doors);
  out += std::string(out.size() > 1 ? "," : "") + "\"level_cap\":" + dump(x.level_cap);
  out += std::string(out.size() > 1 ? "," : "") + "\"stack_mobs\":" + dump(x.stack_mobs);
  out += std::string(out.size() > 1 ? "," : "") + "\"stack_objs\":" + dump(x.stack_objs);
  out += std::string(out.size() > 1 ? "," : "") + "\"mob_fighting\":" + dump(x.mob_fighting);
  out += std::string(out.size() > 1 ? "," : "") + "\"OK\":" + dump(x.OK);
  out += std::string(out.size() > 1 ? "," : "") + "\"NOPERSON\":" + dump(x.NOPERSON);
  out += std::string(out.size() > 1 ? "," : "") + "\"NOEFFECT\":" + dump(x.NOEFFECT);
  out += std::string(out.size() > 1 ? "," : "") + "\"disp_closed_doors\":" + dump(x.disp_closed_doors);
  out += std::string(out.size() > 1 ? "," : "") + "\"reroll_player\":" + dump(x.reroll_player);
  out += std::string(out.size() > 1 ? "," : "") + "\"initial_points\":" + dump(x.initial_points);
  out += std::string(out.size() > 1 ? "," : "") + "\"enable_compression\":" + dump(x.enable_compression);
  out += std::string(out.size() > 1 ? "," : "") + "\"enable_languages\":" + dump(x.enable_languages);
  out += std::string(out.size() > 1 ? "," : "") + "\"all_items_unique\":" + dump(x.all_items_unique);
  out += std::string(out.size() > 1 ? "," : "") + "\"exp_multiplier\":" + dump(x.exp_multiplier);
  return R"({"t":"struct","s":"game_data","v":)" + out + "}}";
}

std::string dump_struct(const crash_save_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"free_rent\":" + dump(x.free_rent);
  out += std::string(out.size() > 1 ? "," : "") + "\"max_obj_save\":" + dump(x.max_obj_save);
  out += std::string(out.size() > 1 ? "," : "") + "\"min_rent_cost\":" + dump(x.min_rent_cost);
  out += std::string(out.size() > 1 ? "," : "") + "\"auto_save\":" + dump(x.auto_save);
  out += std::string(out.size() > 1 ? "," : "") + "\"autosave_time\":" + dump(x.autosave_time);
  out += std::string(out.size() > 1 ? "," : "") + "\"crash_file_timeout\":" + dump(x.crash_file_timeout);
  out += std::string(out.size() > 1 ? "," : "") + "\"rent_file_timeout\":" + dump(x.rent_file_timeout);
  return R"({"t":"struct","s":"crash_save_data","v":)" + out + "}}";
}

std::string dump_struct(const room_numbers &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"mortal_start_room\":" + dump(x.mortal_start_room);
  out += std::string(out.size() > 1 ? "," : "") + "\"immort_start_room\":" + dump(x.immort_start_room);
  out += std::string(out.size() > 1 ? "," : "") + "\"frozen_start_room\":" + dump(x.frozen_start_room);
  out += std::string(out.size() > 1 ? "," : "") + "\"donation_room_1\":" + dump(x.donation_room_1);
  out += std::string(out.size() > 1 ? "," : "") + "\"donation_room_2\":" + dump(x.donation_room_2);
  out += std::string(out.size() > 1 ? "," : "") + "\"donation_room_3\":" + dump(x.donation_room_3);
  return R"({"t":"struct","s":"room_numbers","v":)" + out + "}}";
}

std::string dump_struct(const game_operation &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"DFLT_PORT\":" + dump(x.DFLT_PORT);
  out += std::string(out.size() > 1 ? "," : "") + "\"DFLT_IP\":" + dump(x.DFLT_IP);
  out += std::string(out.size() > 1 ? "," : "") + "\"DFLT_DIR\":" + dump(x.DFLT_DIR);
  out += std::string(out.size() > 1 ? "," : "") + "\"LOGNAME\":" + dump(x.LOGNAME);
  out += std::string(out.size() > 1 ? "," : "") + "\"max_playing\":" + dump(x.max_playing);
  out += std::string(out.size() > 1 ? "," : "") + "\"max_filesize\":" + dump(x.max_filesize);
  out += std::string(out.size() > 1 ? "," : "") + "\"max_bad_pws\":" + dump(x.max_bad_pws);
  out += std::string(out.size() > 1 ? "," : "") + "\"siteok_everyone\":" + dump(x.siteok_everyone);
  out += std::string(out.size() > 1 ? "," : "") + "\"nameserver_is_slow\":" + dump(x.nameserver_is_slow);
  out += std::string(out.size() > 1 ? "," : "") + "\"use_new_socials\":" + dump(x.use_new_socials);
  out += std::string(out.size() > 1 ? "," : "") + "\"auto_save_olc\":" + dump(x.auto_save_olc);
  out += std::string(out.size() > 1 ? "," : "") + "\"MENU\":" + dump(x.MENU);
  out += std::string(out.size() > 1 ? "," : "") + "\"WELC_MESSG\":" + dump(x.WELC_MESSG);
  out += std::string(out.size() > 1 ? "," : "") + "\"START_MESSG\":" + dump(x.START_MESSG);
  out += std::string(out.size() > 1 ? "," : "") + "\"imc_enabled\":" + dump(x.imc_enabled);
  return R"({"t":"struct","s":"game_operation","v":)" + out + "}}";
}

std::string dump_struct(const autowiz_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"use_autowiz\":" + dump(x.use_autowiz);
  out += std::string(out.size() > 1 ? "," : "") + "\"min_wizlist_lev\":" + dump(x.min_wizlist_lev);
  return R"({"t":"struct","s":"autowiz_data","v":)" + out + "}}";
}

std::string dump_struct(const tick_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"pulse_violence\":" + dump(x.pulse_violence);
  out += std::string(out.size() > 1 ? "," : "") + "\"pulse_mobile\":" + dump(x.pulse_mobile);
  out += std::string(out.size() > 1 ? "," : "") + "\"pulse_zone\":" + dump(x.pulse_zone);
  out += std::string(out.size() > 1 ? "," : "") + "\"pulse_autosave\":" + dump(x.pulse_autosave);
  out += std::string(out.size() > 1 ? "," : "") + "\"pulse_idlepwd\":" + dump(x.pulse_idlepwd);
  out += std::string(out.size() > 1 ? "," : "") + "\"pulse_sanity\":" + dump(x.pulse_sanity);
  out += std::string(out.size() > 1 ? "," : "") + "\"pulse_usage\":" + dump(x.pulse_usage);
  out += std::string(out.size() > 1 ? "," : "") + "\"pulse_timesave\":" + dump(x.pulse_timesave);
  out += std::string(out.size() > 1 ? "," : "") + "\"pulse_current\":" + dump(x.pulse_current);
  return R"({"t":"struct","s":"tick_data","v":)" + out + "}}";
}

std::string dump_struct(const advance_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"allow_multiclass\":" + dump(x.allow_multiclass);
  out += std::string(out.size() > 1 ? "," : "") + "\"allow_prestige\":" + dump(x.allow_prestige);
  return R"({"t":"struct","s":"advance_data","v":)" + out + "}}";
}

std::string dump_struct(const creation_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"method\":" + dump(x.method);
  return R"({"t":"struct","s":"creation_data","v":)" + out + "}}";
}

std::string dump_struct(const config_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"CONFFILE\":" + dump(x.CONFFILE);
  out += std::string(out.size() > 1 ? "," : "") + "\"play\":" + dump(x.play);
  out += std::string(out.size() > 1 ? "," : "") + "\"csd\":" + dump(x.csd);
  out += std::string(out.size() > 1 ? "," : "") + "\"room_nums\":" + dump(x.room_nums);
  out += std::string(out.size() > 1 ? "," : "") + "\"operation\":" + dump(x.operation);
  out += std::string(out.size() > 1 ? "," : "") + "\"autowiz\":" + dump(x.autowiz);
  out += std::string(out.size() > 1 ? "," : "") + "\"advance\":" + dump(x.advance);
  out += std::string(out.size() > 1 ? "," : "") + "\"ticks\":" + dump(x.ticks);
  out += std::string(out.size() > 1 ? "," : "") + "\"creation\":" + dump(x.creation);
  return R"({"t":"struct","s":"config_data","v":)" + out + "}}";
}

std::string dump_struct(const event &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"func\":" + dump(x.func);
  out += std::string(out.size() > 1 ? "," : "") + "\"event_obj\":" + dump(x.event_obj);
  out += std::string(out.size() > 1 ? "," : "") + "\"free_obj\":" + dump(x.free_obj);
  out += std::string(out.size() > 1 ? "," : "") + "\"q_el\":" + dump(x.q_el);
  return R"({"t":"struct","s":"event","v":)" + out + "}}";
}

std::string dump_struct(const queue &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"head\":" + dump(x.head);
  out += std::string(out.size() > 1 ? "," : "") + "\"tail\":" + dump(x.tail);
  return R"({"t":"struct","s":"queue","v":)" + out + "}}";
}

std::string dump_struct(const q_element &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"data\":" + dump(x.data);
  out += std::string(out.size() > 1 ? "," : "") + "\"key\":" + dump(x.key);
  out += std::string(out.size() > 1 ? "," : "") + "\"prev\":" + dump(x.prev);
  out += std::string(out.size() > 1 ? "," : "") + "\"next\":" + dump(x.next);
  return R"({"t":"struct","s":"q_element","v":)" + out + "}}";
}

std::string dump_struct(const script_owner &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"kind\":" + dump(x.kind);
  out += std::string(out.size() > 1 ? "," : "") + "\"id\":" + dump(x.id);
  return R"({"t":"struct","s":"script_owner","v":)" + out + "}}";
}

std::string dump_struct(const reset_com &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"command\":" + dump(x.command);
  out += std::string(out.size() > 1 ? "," : "") + "\"if_flag\":" + dump(x.if_flag);
  out += std::string(out.size() > 1 ? "," : "") + "\"arg1\":" + dump(x.arg1);
  out += std::string(out.size() > 1 ? "," : "") + "\"arg2\":" + dump(x.arg2);
  out += std::string(out.size() > 1 ? "," : "") + "\"arg3\":" + dump(x.arg3);
  out += std::string(out.size() > 1 ? "," : "") + "\"arg4\":" + dump(x.arg4);
  out += std::string(out.size() > 1 ? "," : "") + "\"arg5\":" + dump(x.arg5);
  out += std::string(out.size() > 1 ? "," : "") + "\"line\":" + dump(x.line);
  out += std::string(out.size() > 1 ? "," : "") + "\"sarg1\":" + dump(x.sarg1);
  out += std::string(out.size() > 1 ? "," : "") + "\"sarg2\":" + dump(x.sarg2);
  return R"({"t":"struct","s":"reset_com","v":)" + out + "}}";
}

std::string dump_struct(const zone_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"number\":" + dump(x.number);
  out += std::string(out.size() > 1 ? "," : "") + "\"name\":" + dump(x.name);
  out += std::string(out.size() > 1 ? "," : "") + "\"builders\":" + dump(x.builders);
  out += std::string(out.size() > 1 ? "," : "") + "\"lifespan\":" + dump(x.lifespan);
  out += std::string(out.size() > 1 ? "," : "") + "\"age\":" + dump(x.age);
  out += std::string(out.size() > 1 ? "," : "") + "\"bot\":" + dump(x.bot);
  out += std::string(out.size() > 1 ? "," : "") + "\"top\":" + dump(x.top);
  out += std::string(out.size() > 1 ? "," : "") + "\"reset_mode\":" + dump(x.reset_mode);
  out += std::string(out.size() > 1 ? "," : "") + "\"min_level\":" + dump(x.min_level);
  out += std::string(out.size() > 1 ? "," : "") + "\"max_level\":" + dump(x.max_level);
  out += std::string(out.size() > 1 ? "," : "") + "\"zone_flags\":" + dump(x.zone_flags);
  out += std::string(out.size() > 1 ? "," : "") + "\"cmd\":" + dump(x.cmd);
  return R"({"t":"struct","s":"zone_data","v":)" + out + "}}";
}

std::string dump_struct(const trig_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"index\":" + dump(x.index);
  out += std::string(out.size() > 1 ? "," : "") + "\"attach_type\":" + dump(x.attach_type);
  out += std::string(out.size() > 1 ? "," : "") + "\"data_type\":" + dump(x.data_type);
  out += std::string(out.size() > 1 ? "," : "") + "\"name\":" + dump(x.name);
  out += std::string(out.size() > 1 ? "," : "") + "\"trigger_type\":" + dump(x.trigger_type);
  out += std::string(out.size() > 1 ? "," : "") + "\"program\":" + dump(x.program);
  out += std::string(out.size() > 1 ? "," : "") + "\"run\":" + std::string(R"({"t":"opaque"})");
  out += std::string(out.size() > 1 ? "," : "") + "\"refusal_logged\":" + dump(x.refusal_logged);
  out += std::string(out.size() > 1 ? "," : "") + "\"narg\":" + dump(x.narg);
  out += std::string(out.size() > 1 ? "," : "") + "\"arglist\":" + dump(x.arglist);
  out += std::string(out.size() > 1 ? "," : "") + "\"wait_event\":" + dump(x.wait_event);
  out += std::string(out.size() > 1 ? "," : "") + "\"purged\":" + dump(x.purged);
  out += std::string(out.size() > 1 ? "," : "") + "\"var_list\":" + std::string(R"({"t":"opaque"})");
  out += std::string(out.size() > 1 ? "," : "") + "\"next\":" + dump(x.next);
  out += std::string(out.size() > 1 ? "," : "") + "\"id\":" + dump(x.id);
  out += std::string(out.size() > 1 ? "," : "") + "\"extracted\":" + dump(x.extracted);
  out += std::string(out.size() > 1 ? "," : "") + "\"owner_gone\":" + dump(x.owner_gone);
  return R"({"t":"struct","s":"trig_data","v":)" + out + "}}";
}

std::string dump_struct(const script_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"types\":" + dump(x.types);
  out += std::string(out.size() > 1 ? "," : "") + "\"trig_list\":" + dump(x.trig_list);
  out += std::string(out.size() > 1 ? "," : "") + "\"global_vars\":" + std::string(R"({"t":"opaque"})");
  out += std::string(out.size() > 1 ? "," : "") + "\"purged\":" + dump(x.purged);
  out += std::string(out.size() > 1 ? "," : "") + "\"context\":" + dump(x.context);
  out += std::string(out.size() > 1 ? "," : "") + "\"next\":" + dump(x.next);
  return R"({"t":"struct","s":"script_data","v":)" + out + "}}";
}

std::string dump_struct(const wait_event_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"trigger_id\":" + dump(x.trigger_id);
  out += std::string(out.size() > 1 ? "," : "") + "\"owner\":" + dump(x.owner);
  return R"({"t":"struct","s":"wait_event_data","v":)" + out + "}}";
}

std::string dump_struct(const script_memory &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"id\":" + dump(x.id);
  out += std::string(out.size() > 1 ? "," : "") + "\"cmd\":" + dump(x.cmd);
  out += std::string(out.size() > 1 ? "," : "") + "\"next\":" + dump(x.next);
  return R"({"t":"struct","s":"script_memory","v":)" + out + "}}";
}

std::string dump_struct(const run_result &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"value\":" + dump(x.value);
  out += std::string(out.size() > 1 ? "," : "") + "\"owner_gone\":" + dump(x.owner_gone);
  return R"({"t":"struct","s":"run_result","v":)" + out + "}}";
}

std::string dump_struct(const dg_run_ctx &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"active\":" + dump(x.active);
  out += std::string(out.size() > 1 ? "," : "") + "\"trig_vnum\":" + dump(x.trig_vnum);
  out += std::string(out.size() > 1 ? "," : "") + "\"trig_name\":" + dump(x.trig_name);
  out += std::string(out.size() > 1 ? "," : "") + "\"owner_type\":" + dump(x.owner_type);
  out += std::string(out.size() > 1 ? "," : "") + "\"owner_name\":" + dump(x.owner_name);
  out += std::string(out.size() > 1 ? "," : "") + "\"owner_vnum\":" + dump(x.owner_vnum);
  out += std::string(out.size() > 1 ? "," : "") + "\"owner_uid\":" + dump(x.owner_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"room_vnum\":" + dump(x.room_vnum);
  out += std::string(out.size() > 1 ? "," : "") + "\"instance_id\":" + dump(x.instance_id);
  out += std::string(out.size() > 1 ? "," : "") + "\"line_number\":" + dump(x.line_number);
  out += std::string(out.size() > 1 ? "," : "") + "\"line\":" + dump(x.line);
  out += std::string(out.size() > 1 ? "," : "") + "\"actor\":" + dump(x.actor);
  out += std::string(out.size() > 1 ? "," : "") + "\"actor_uid\":" + dump(x.actor_uid);
  return R"({"t":"struct","s":"dg_run_ctx","v":)" + out + "}}";
}

std::string dump_struct(const disabled_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"next\":" + dump(x.next);
  out += std::string(out.size() > 1 ? "," : "") + "\"command\":" + dump(x.command);
  out += std::string(out.size() > 1 ? "," : "") + "\"disabled_by\":" + dump(x.disabled_by);
  out += std::string(out.size() > 1 ? "," : "") + "\"level\":" + dump(x.level);
  out += std::string(out.size() > 1 ? "," : "") + "\"subcmd\":" + dump(x.subcmd);
  return R"({"t":"struct","s":"disabled_data","v":)" + out + "}}";
}

std::string dump_struct(const feat_info &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"name\":" + dump(x.name);
  out += std::string(out.size() > 1 ? "," : "") + "\"in_game\":" + dump(x.in_game);
  out += std::string(out.size() > 1 ? "," : "") + "\"can_learn\":" + dump(x.can_learn);
  out += std::string(out.size() > 1 ? "," : "") + "\"can_stack\":" + dump(x.can_stack);
  return R"({"t":"struct","s":"feat_info","v":)" + out + "}}";
}

std::string dump_struct(const spell_info_type &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"min_position\":" + dump(x.min_position);
  out += std::string(out.size() > 1 ? "," : "") + "\"mana_min\":" + dump(x.mana_min);
  out += std::string(out.size() > 1 ? "," : "") + "\"mana_max\":" + dump(x.mana_max);
  out += std::string(out.size() > 1 ? "," : "") + "\"mana_change\":" + dump(x.mana_change);
  out += std::string(out.size() > 1 ? "," : "") + "\"ki_min\":" + dump(x.ki_min);
  out += std::string(out.size() > 1 ? "," : "") + "\"ki_max\":" + dump(x.ki_max);
  out += std::string(out.size() > 1 ? "," : "") + "\"ki_change\":" + dump(x.ki_change);
  out += std::string(out.size() > 1 ? "," : "") + "\"min_level\":" + dump(x.min_level);
  out += std::string(out.size() > 1 ? "," : "") + "\"routines\":" + dump(x.routines);
  out += std::string(out.size() > 1 ? "," : "") + "\"violent\":" + dump(x.violent);
  out += std::string(out.size() > 1 ? "," : "") + "\"targets\":" + dump(x.targets);
  out += std::string(out.size() > 1 ? "," : "") + "\"name\":" + dump(x.name);
  out += std::string(out.size() > 1 ? "," : "") + "\"wear_off_msg\":" + dump(x.wear_off_msg);
  out += std::string(out.size() > 1 ? "," : "") + "\"race_can_learn\":" + dump(x.race_can_learn);
  out += std::string(out.size() > 1 ? "," : "") + "\"skilltype\":" + dump(x.skilltype);
  out += std::string(out.size() > 1 ? "," : "") + "\"flags\":" + dump(x.flags);
  out += std::string(out.size() > 1 ? "," : "") + "\"save_flags\":" + dump(x.save_flags);
  out += std::string(out.size() > 1 ? "," : "") + "\"comp_flags\":" + dump(x.comp_flags);
  out += std::string(out.size() > 1 ? "," : "") + "\"can_learn_skill\":" + dump(x.can_learn_skill);
  out += std::string(out.size() > 1 ? "," : "") + "\"spell_level\":" + dump(x.spell_level);
  out += std::string(out.size() > 1 ? "," : "") + "\"school\":" + dump(x.school);
  out += std::string(out.size() > 1 ? "," : "") + "\"domain\":" + dump(x.domain);
  return R"({"t":"struct","s":"spell_info_type","v":)" + out + "}}";
}

std::string dump_struct(const attack_hit_type &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"singular\":" + dump(x.singular);
  out += std::string(out.size() > 1 ? "," : "") + "\"plural\":" + dump(x.plural);
  return R"({"t":"struct","s":"attack_hit_type","v":)" + out + "}}";
}

std::string dump_struct(const help_index_element &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"keywords\":" + dump(x.keywords);
  out += std::string(out.size() > 1 ? "," : "") + "\"entry\":" + dump(x.entry);
  out += std::string(out.size() > 1 ? "," : "") + "\"duplicate\":" + dump(x.duplicate);
  out += std::string(out.size() > 1 ? "," : "") + "\"min_level\":" + dump(x.min_level);
  return R"({"t":"struct","s":"help_index_element","v":)" + out + "}}";
}

std::string dump_struct(const room_direction_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"general_description\":" + dump(x.general_description);
  out += std::string(out.size() > 1 ? "," : "") + "\"keyword\":" + dump(x.keyword);
  out += std::string(out.size() > 1 ? "," : "") + "\"exit_info\":" + dump(x.exit_info);
  out += std::string(out.size() > 1 ? "," : "") + "\"key\":" + dump(x.key);
  out += std::string(out.size() > 1 ? "," : "") + "\"to_room\":" + dump(x.to_room);
  out += std::string(out.size() > 1 ? "," : "") + "\"dclock\":" + dump(x.dclock);
  out += std::string(out.size() > 1 ? "," : "") + "\"dchide\":" + dump(x.dchide);
  out += std::string(out.size() > 1 ? "," : "") + "\"dcskill\":" + dump(x.dcskill);
  out += std::string(out.size() > 1 ? "," : "") + "\"dcmove\":" + dump(x.dcmove);
  out += std::string(out.size() > 1 ? "," : "") + "\"failsavetype\":" + dump(x.failsavetype);
  out += std::string(out.size() > 1 ? "," : "") + "\"dcfailsave\":" + dump(x.dcfailsave);
  out += std::string(out.size() > 1 ? "," : "") + "\"failroom\":" + dump(x.failroom);
  out += std::string(out.size() > 1 ? "," : "") + "\"totalfailroom\":" + dump(x.totalfailroom);
  return R"({"t":"struct","s":"room_direction_data","v":)" + out + "}}";
}

std::string dump_struct(const room_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"number\":" + dump(x.number);
  out += std::string(out.size() > 1 ? "," : "") + "\"zone\":" + dump(x.zone);
  out += std::string(out.size() > 1 ? "," : "") + "\"sector_type\":" + dump(x.sector_type);
  out += std::string(out.size() > 1 ? "," : "") + "\"name\":" + dump(x.name);
  out += std::string(out.size() > 1 ? "," : "") + "\"description\":" + dump(x.description);
  out += std::string(out.size() > 1 ? "," : "") + "\"ex_description\":" + dump(x.ex_description);
  out += std::string(out.size() > 1 ? "," : "") + "\"dir_option\":" + dump(x.dir_option);
  out += std::string(out.size() > 1 ? "," : "") + "\"room_flags\":" + dump(x.room_flags);
  out += std::string(out.size() > 1 ? "," : "") + "\"proto_script\":" + dump(x.proto_script);
  out += std::string(out.size() > 1 ? "," : "") + "\"script\":" + dump(x.script);
  out += std::string(out.size() > 1 ? "," : "") + "\"light\":" + dump(x.light);
  out += std::string(out.size() > 1 ? "," : "") + "\"func\":" + dump(x.func);
  out += std::string(out.size() > 1 ? "," : "") + "\"contents\":" + dump(x.contents);
  out += std::string(out.size() > 1 ? "," : "") + "\"people\":" + dump(x.people);
  out += std::string(out.size() > 1 ? "," : "") + "\"timed\":" + dump(x.timed);
  out += std::string(out.size() > 1 ? "," : "") + "\"dmg\":" + dump(x.dmg);
  out += std::string(out.size() > 1 ? "," : "") + "\"gravity\":" + dump(x.gravity);
  out += std::string(out.size() > 1 ? "," : "") + "\"geffect\":" + dump(x.geffect);
  return R"({"t":"struct","s":"room_data","v":)" + out + "}}";
}

std::string dump_struct(const guild_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"vnum\":" + dump(x.vnum);
  out += std::string(out.size() > 1 ? "," : "") + "\"skills\":" + dump(x.skills);
  out += std::string(out.size() > 1 ? "," : "") + "\"charge\":" + dump(x.charge);
  out += std::string(out.size() > 1 ? "," : "") + "\"no_such_skill\":" + dump(x.no_such_skill);
  out += std::string(out.size() > 1 ? "," : "") + "\"not_enough_gold\":" + dump(x.not_enough_gold);
  out += std::string(out.size() > 1 ? "," : "") + "\"minlvl\":" + dump(x.minlvl);
  out += std::string(out.size() > 1 ? "," : "") + "\"gm\":" + dump(x.gm);
  out += std::string(out.size() > 1 ? "," : "") + "\"with_who\":" + dump(x.with_who);
  out += std::string(out.size() > 1 ? "," : "") + "\"open\":" + dump(x.open);
  out += std::string(out.size() > 1 ? "," : "") + "\"close\":" + dump(x.close);
  out += std::string(out.size() > 1 ? "," : "") + "\"func\":" + dump(x.func);
  out += std::string(out.size() > 1 ? "," : "") + "\"feats\":" + dump(x.feats);
  return R"({"t":"struct","s":"guild_data","v":)" + out + "}}";
}

std::string dump_struct(const obj_spellbook_spell &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"spellname\":" + dump(x.spellname);
  out += std::string(out.size() > 1 ? "," : "") + "\"pages\":" + dump(x.pages);
  return R"({"t":"struct","s":"obj_spellbook_spell","v":)" + out + "}}";
}

std::string dump_struct(const obj_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"item_number\":" + dump(x.item_number);
  out += std::string(out.size() > 1 ? "," : "") + "\"in_room\":" + dump(x.in_room);
  out += std::string(out.size() > 1 ? "," : "") + "\"room_loaded\":" + dump(x.room_loaded);
  out += std::string(out.size() > 1 ? "," : "") + "\"value\":" + dump(x.value);
  out += std::string(out.size() > 1 ? "," : "") + "\"type_flag\":" + dump(x.type_flag);
  out += std::string(out.size() > 1 ? "," : "") + "\"level\":" + dump(x.level);
  out += std::string(out.size() > 1 ? "," : "") + "\"wear_flags\":" + dump(x.wear_flags);
  out += std::string(out.size() > 1 ? "," : "") + "\"extra_flags\":" + dump(x.extra_flags);
  out += std::string(out.size() > 1 ? "," : "") + "\"weight\":" + dump(x.weight);
  out += std::string(out.size() > 1 ? "," : "") + "\"cost\":" + dump(x.cost);
  out += std::string(out.size() > 1 ? "," : "") + "\"timer\":" + dump(x.timer);
  out += std::string(out.size() > 1 ? "," : "") + "\"bitvector\":" + dump(x.bitvector);
  out += std::string(out.size() > 1 ? "," : "") + "\"size\":" + dump(x.size);
  out += std::string(out.size() > 1 ? "," : "") + "\"affected\":" + dump(x.affected);
  out += std::string(out.size() > 1 ? "," : "") + "\"name\":" + dump(x.name);
  out += std::string(out.size() > 1 ? "," : "") + "\"description\":" + dump(x.description);
  out += std::string(out.size() > 1 ? "," : "") + "\"short_description\":" + dump(x.short_description);
  out += std::string(out.size() > 1 ? "," : "") + "\"action_description\":" + dump(x.action_description);
  out += std::string(out.size() > 1 ? "," : "") + "\"ex_description\":" + dump(x.ex_description);
  out += std::string(out.size() > 1 ? "," : "") + "\"carried_by\":" + dump(x.carried_by);
  out += std::string(out.size() > 1 ? "," : "") + "\"worn_by\":" + dump(x.worn_by);
  out += std::string(out.size() > 1 ? "," : "") + "\"worn_on\":" + dump(x.worn_on);
  out += std::string(out.size() > 1 ? "," : "") + "\"in_obj\":" + dump(x.in_obj);
  out += std::string(out.size() > 1 ? "," : "") + "\"contains\":" + dump(x.contains);
  out += std::string(out.size() > 1 ? "," : "") + "\"id\":" + dump(x.id);
  out += std::string(out.size() > 1 ? "," : "") + "\"generation\":" + dump(x.generation);
  out += std::string(out.size() > 1 ? "," : "") + "\"unique_id\":" + dump(x.unique_id);
  out += std::string(out.size() > 1 ? "," : "") + "\"proto_script\":" + dump(x.proto_script);
  out += std::string(out.size() > 1 ? "," : "") + "\"script\":" + dump(x.script);
  out += std::string(out.size() > 1 ? "," : "") + "\"sitting_uid\":" + dump(x.sitting_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"scoutfreq\":" + dump(x.scoutfreq);
  out += std::string(out.size() > 1 ? "," : "") + "\"lload\":" + dump(x.lload);
  out += std::string(out.size() > 1 ? "," : "") + "\"healcharge\":" + dump(x.healcharge);
  out += std::string(out.size() > 1 ? "," : "") + "\"kicharge\":" + dump(x.kicharge);
  out += std::string(out.size() > 1 ? "," : "") + "\"kitype\":" + dump(x.kitype);
  out += std::string(out.size() > 1 ? "," : "") + "\"user_uid\":" + dump(x.user_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"target_uid\":" + dump(x.target_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"distance\":" + dump(x.distance);
  out += std::string(out.size() > 1 ? "," : "") + "\"foob\":" + dump(x.foob);
  out += std::string(out.size() > 1 ? "," : "") + "\"aucter\":" + dump(x.aucter);
  out += std::string(out.size() > 1 ? "," : "") + "\"curBidder\":" + dump(x.curBidder);
  out += std::string(out.size() > 1 ? "," : "") + "\"aucTime\":" + dump(x.aucTime);
  out += std::string(out.size() > 1 ? "," : "") + "\"bid\":" + dump(x.bid);
  out += std::string(out.size() > 1 ? "," : "") + "\"startbid\":" + dump(x.startbid);
  out += std::string(out.size() > 1 ? "," : "") + "\"auctname\":" + dump(x.auctname);
  out += std::string(out.size() > 1 ? "," : "") + "\"posttype\":" + dump(x.posttype);
  out += std::string(out.size() > 1 ? "," : "") + "\"posted_to_uid\":" + dump(x.posted_to_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"fellow_wall_uid\":" + dump(x.fellow_wall_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"cost_per_day\":" + dump(x.cost_per_day);
  out += std::string(out.size() > 1 ? "," : "") + "\"sbinfo\":" + dump(x.sbinfo);
  return R"({"t":"struct","s":"obj_data","v":)" + out + "}}";
}

std::string dump_struct(const shop_buy_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"type\":" + dump(x.type);
  out += std::string(out.size() > 1 ? "," : "") + "\"keywords\":" + dump(x.keywords);
  return R"({"t":"struct","s":"shop_buy_data","v":)" + out + "}}";
}

std::string dump_struct(const shop_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"vnum\":" + dump(x.vnum);
  out += std::string(out.size() > 1 ? "," : "") + "\"producing\":" + dump(x.producing);
  out += std::string(out.size() > 1 ? "," : "") + "\"profit_buy\":" + dump(x.profit_buy);
  out += std::string(out.size() > 1 ? "," : "") + "\"profit_sell\":" + dump(x.profit_sell);
  out += std::string(out.size() > 1 ? "," : "") + "\"type\":" + dump(x.type);
  out += std::string(out.size() > 1 ? "," : "") + "\"no_such_item1\":" + dump(x.no_such_item1);
  out += std::string(out.size() > 1 ? "," : "") + "\"no_such_item2\":" + dump(x.no_such_item2);
  out += std::string(out.size() > 1 ? "," : "") + "\"missing_cash1\":" + dump(x.missing_cash1);
  out += std::string(out.size() > 1 ? "," : "") + "\"missing_cash2\":" + dump(x.missing_cash2);
  out += std::string(out.size() > 1 ? "," : "") + "\"do_not_buy\":" + dump(x.do_not_buy);
  out += std::string(out.size() > 1 ? "," : "") + "\"message_buy\":" + dump(x.message_buy);
  out += std::string(out.size() > 1 ? "," : "") + "\"message_sell\":" + dump(x.message_sell);
  out += std::string(out.size() > 1 ? "," : "") + "\"temper1\":" + dump(x.temper1);
  out += std::string(out.size() > 1 ? "," : "") + "\"bitvector\":" + dump(x.bitvector);
  out += std::string(out.size() > 1 ? "," : "") + "\"keeper\":" + dump(x.keeper);
  out += std::string(out.size() > 1 ? "," : "") + "\"with_who\":" + dump(x.with_who);
  out += std::string(out.size() > 1 ? "," : "") + "\"in_room\":" + dump(x.in_room);
  out += std::string(out.size() > 1 ? "," : "") + "\"open1\":" + dump(x.open1);
  out += std::string(out.size() > 1 ? "," : "") + "\"open2\":" + dump(x.open2);
  out += std::string(out.size() > 1 ? "," : "") + "\"close1\":" + dump(x.close1);
  out += std::string(out.size() > 1 ? "," : "") + "\"close2\":" + dump(x.close2);
  out += std::string(out.size() > 1 ? "," : "") + "\"bankAccount\":" + dump(x.bankAccount);
  out += std::string(out.size() > 1 ? "," : "") + "\"lastsort\":" + dump(x.lastsort);
  out += std::string(out.size() > 1 ? "," : "") + "\"func\":" + dump(x.func);
  return R"({"t":"struct","s":"shop_data","v":)" + out + "}}";
}

std::string dump_struct(const stack_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"data\":" + dump(x.data);
  out += std::string(out.size() > 1 ? "," : "") + "\"len\":" + dump(x.len);
  return R"({"t":"struct","s":"stack_data","v":)" + out + "}}";
}

std::string dump_struct(const house_control_rec &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"vnum\":" + dump(x.vnum);
  out += std::string(out.size() > 1 ? "," : "") + "\"atrium\":" + dump(x.atrium);
  out += std::string(out.size() > 1 ? "," : "") + "\"exit_num\":" + dump(x.exit_num);
  out += std::string(out.size() > 1 ? "," : "") + "\"built_on\":" + dump(x.built_on);
  out += std::string(out.size() > 1 ? "," : "") + "\"mode\":" + dump(x.mode);
  out += std::string(out.size() > 1 ? "," : "") + "\"owner\":" + dump(x.owner);
  out += std::string(out.size() > 1 ? "," : "") + "\"num_of_guests\":" + dump(x.num_of_guests);
  out += std::string(out.size() > 1 ? "," : "") + "\"guests\":" + dump(x.guests);
  out += std::string(out.size() > 1 ? "," : "") + "\"last_payment\":" + dump(x.last_payment);
  out += std::string(out.size() > 1 ? "," : "") + "\"bitvector\":" + dump(x.bitvector);
  out += std::string(out.size() > 1 ? "," : "") + "\"builtby\":" + dump(x.builtby);
  out += std::string(out.size() > 1 ? "," : "") + "\"spare2\":" + dump(x.spare2);
  out += std::string(out.size() > 1 ? "," : "") + "\"spare3\":" + dump(x.spare3);
  out += std::string(out.size() > 1 ? "," : "") + "\"spare4\":" + dump(x.spare4);
  out += std::string(out.size() > 1 ? "," : "") + "\"spare5\":" + dump(x.spare5);
  out += std::string(out.size() > 1 ? "," : "") + "\"spare6\":" + dump(x.spare6);
  out += std::string(out.size() > 1 ? "," : "") + "\"spare7\":" + dump(x.spare7);
  return R"({"t":"struct","s":"house_control_rec","v":)" + out + "}}";
}

std::string dump_struct(const house_control_file &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"houses\":" + dump(x.houses);
  out += std::string(out.size() > 1 ? "," : "") + "\"missing\":" + dump(x.missing);
  out += std::string(out.size() > 1 ? "," : "") + "\"converted\":" + dump(x.converted);
  return R"({"t":"struct","s":"house_control_file","v":)" + out + "}}";
}

std::string dump_struct(const mail_letter &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"to\":" + dump(x.to);
  out += std::string(out.size() > 1 ? "," : "") + "\"from\":" + dump(x.from);
  out += std::string(out.size() > 1 ? "," : "") + "\"time\":" + dump(x.time);
  out += std::string(out.size() > 1 ? "," : "") + "\"text\":" + dump(x.text);
  return R"({"t":"struct","s":"mail_letter","v":)" + out + "}}";
}

std::string dump_struct(const mapstruct &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"x\":" + dump(x.x);
  out += std::string(out.size() > 1 ? "," : "") + "\"y\":" + dump(x.y);
  return R"({"t":"struct","s":"mapstruct","v":)" + out + "}}";
}

std::string dump_struct(const save_list_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"zone\":" + dump(x.zone);
  out += std::string(out.size() > 1 ? "," : "") + "\"type\":" + dump(x.type);
  return R"({"t":"struct","s":"save_list_data","v":)" + out + "}}";
}

std::string dump_struct(const GameWorld &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"rooms\":" + dump(x.rooms);
  out += std::string(out.size() > 1 ? "," : "") + "\"characters\":" + dump(x.characters);
  out += std::string(out.size() > 1 ? "," : "") + "\"objects\":" + dump(x.objects);
  out += std::string(out.size() > 1 ? "," : "") + "\"extracted_objects\":" + dump(x.extracted_objects);
  out += std::string(out.size() > 1 ? "," : "") + "\"affect_list\":" + dump(x.affect_list);
  out += std::string(out.size() > 1 ? "," : "") + "\"combat_list\":" + dump(x.combat_list);
  out += std::string(out.size() > 1 ? "," : "") + "\"mob_index\":" + dump(x.mob_index);
  out += std::string(out.size() > 1 ? "," : "") + "\"mob_proto\":" + dump(x.mob_proto);
  out += std::string(out.size() > 1 ? "," : "") + "\"max_mob_id\":" + dump(x.max_mob_id);
  out += std::string(out.size() > 1 ? "," : "") + "\"obj_index\":" + dump(x.obj_index);
  out += std::string(out.size() > 1 ? "," : "") + "\"obj_proto\":" + dump(x.obj_proto);
  out += std::string(out.size() > 1 ? "," : "") + "\"max_obj_id\":" + dump(x.max_obj_id);
  out += std::string(out.size() > 1 ? "," : "") + "\"obj_unique_hash_pools\":" + dump(x.obj_unique_hash_pools);
  out += std::string(out.size() > 1 ? "," : "") + "\"mob_specials_used\":" + dump(x.mob_specials_used);
  out += std::string(out.size() > 1 ? "," : "") + "\"number_of_assassins\":" + dump(x.number_of_assassins);
  out += std::string(out.size() > 1 ? "," : "") + "\"xap_objs\":" + dump(x.xap_objs);
  out += std::string(out.size() > 1 ? "," : "") + "\"zones\":" + dump(x.zones);
  out += std::string(out.size() > 1 ? "," : "") + "\"reset_q\":" + dump(x.reset_q);
  out += std::string(out.size() > 1 ? "," : "") + "\"shops\":" + dump(x.shops);
  out += std::string(out.size() > 1 ? "," : "") + "\"guilds\":" + dump(x.guilds);
  out += std::string(out.size() > 1 ? "," : "") + "\"cmd_say\":" + dump(x.cmd_say);
  out += std::string(out.size() > 1 ? "," : "") + "\"cmd_tell\":" + dump(x.cmd_tell);
  out += std::string(out.size() > 1 ? "," : "") + "\"cmd_emote\":" + dump(x.cmd_emote);
  out += std::string(out.size() > 1 ? "," : "") + "\"cmd_slap\":" + dump(x.cmd_slap);
  out += std::string(out.size() > 1 ? "," : "") + "\"cmd_puke\":" + dump(x.cmd_puke);
  out += std::string(out.size() > 1 ? "," : "") + "\"trig_index\":" + dump(x.trig_index);
  out += std::string(out.size() > 1 ? "," : "") + "\"triggers\":" + dump(x.triggers);
  out += std::string(out.size() > 1 ? "," : "") + "\"max_trig_id\":" + dump(x.max_trig_id);
  out += std::string(out.size() > 1 ? "," : "") + "\"extracted_triggers\":" + dump(x.extracted_triggers);
  out += std::string(out.size() > 1 ? "," : "") + "\"dg_ctx\":" + dump(x.dg_ctx);
  out += std::string(out.size() > 1 ? "," : "") + "\"dg_owner_purged\":" + dump(x.dg_owner_purged);
  out += std::string(out.size() > 1 ? "," : "") + "\"dg_eval_depth\":" + dump(x.dg_eval_depth);
  out += std::string(out.size() > 1 ? "," : "") + "\"dg_act_check\":" + dump(x.dg_act_check);
  out += std::string(out.size() > 1 ? "," : "") + "\"script_depth\":" + dump(x.script_depth);
  out += std::string(out.size() > 1 ? "," : "") + "\"warned_mob_lookup\":" + dump(x.warned_mob_lookup);
  out += std::string(out.size() > 1 ? "," : "") + "\"warned_obj_lookup\":" + dump(x.warned_obj_lookup);
  out += std::string(out.size() > 1 ? "," : "") + "\"event_q\":" + dump(x.event_q);
  out += std::string(out.size() > 1 ? "," : "") + "\"player_table\":" + dump(x.player_table);
  out += std::string(out.size() > 1 ? "," : "") + "\"top_of_p_table\":" + dump(x.top_of_p_table);
  out += std::string(out.size() > 1 ? "," : "") + "\"top_of_p_file\":" + dump(x.top_of_p_file);
  out += std::string(out.size() > 1 ? "," : "") + "\"top_idnum\":" + dump(x.top_idnum);
  out += std::string(out.size() > 1 ? "," : "") + "\"descriptors\":" + dump(x.descriptors);
  out += std::string(out.size() > 1 ? "," : "") + "\"buf_large_in_use\":" + dump(x.buf_large_in_use);
  out += std::string(out.size() > 1 ? "," : "") + "\"buf_largecount\":" + dump(x.buf_largecount);
  out += std::string(out.size() > 1 ? "," : "") + "\"buf_overflows\":" + dump(x.buf_overflows);
  out += std::string(out.size() > 1 ? "," : "") + "\"buf_switches\":" + dump(x.buf_switches);
  out += std::string(out.size() > 1 ? "," : "") + "\"max_players\":" + dump(x.max_players);
  out += std::string(out.size() > 1 ? "," : "") + "\"listener\":" + std::string(R"({"t":"opaque"})");
  out += std::string(out.size() > 1 ? "," : "") + "\"port\":" + dump(x.port);
  out += std::string(out.size() > 1 ? "," : "") + "\"fCopyOver\":" + dump(x.fCopyOver);
  out += std::string(out.size() > 1 ? "," : "") + "\"launch_args\":" + dump(x.launch_args);
  out += std::string(out.size() > 1 ? "," : "") + "\"launch_dir\":" + dump(x.launch_dir);
  out += std::string(out.size() > 1 ? "," : "") + "\"last_desc\":" + dump(x.last_desc);
  out += std::string(out.size() > 1 ? "," : "") + "\"circle_shutdown\":" + dump(x.circle_shutdown);
  out += std::string(out.size() > 1 ? "," : "") + "\"circle_reboot\":" + dump(x.circle_reboot);
  out += std::string(out.size() > 1 ? "," : "") + "\"circle_restrict\":" + dump(x.circle_restrict);
  out += std::string(out.size() > 1 ? "," : "") + "\"copyover_timer\":" + dump(x.copyover_timer);
  out += std::string(out.size() > 1 ? "," : "") + "\"boot_time\":" + dump(x.boot_time);
  out += std::string(out.size() > 1 ? "," : "") + "\"pulse\":" + dump(x.pulse);
  out += std::string(out.size() > 1 ? "," : "") + "\"mins_since_crashsave\":" + dump(x.mins_since_crashsave);
  out += std::string(out.size() > 1 ? "," : "") + "\"last_act_message\":" + dump(x.last_act_message);
  out += std::string(out.size() > 1 ? "," : "") + "\"mini_mud\":" + dump(x.mini_mud);
  out += std::string(out.size() > 1 ? "," : "") + "\"no_mail\":" + dump(x.no_mail);
  out += std::string(out.size() > 1 ? "," : "") + "\"no_rent_check\":" + dump(x.no_rent_check);
  out += std::string(out.size() > 1 ? "," : "") + "\"no_specials\":" + dump(x.no_specials);
  out += std::string(out.size() > 1 ? "," : "") + "\"scheck\":" + dump(x.scheck);
  out += std::string(out.size() > 1 ? "," : "") + "\"time_info\":" + dump(x.time_info);
  out += std::string(out.size() > 1 ? "," : "") + "\"weather_info\":" + dump(x.weather_info);
  out += std::string(out.size() > 1 ? "," : "") + "\"rng_seed\":" + dump(x.rng_seed);
  out += std::string(out.size() > 1 ? "," : "") + "\"pinned_time\":" + dump(x.pinned_time);
  out += std::string(out.size() > 1 ? "," : "") + "\"config_info\":" + dump(x.config_info);
  out += std::string(out.size() > 1 ? "," : "") + "\"exp_multiplier\":" + dump(x.exp_multiplier);
  out += std::string(out.size() > 1 ? "," : "") + "\"r_mortal_start_room\":" + dump(x.r_mortal_start_room);
  out += std::string(out.size() > 1 ? "," : "") + "\"r_immort_start_room\":" + dump(x.r_immort_start_room);
  out += std::string(out.size() > 1 ? "," : "") + "\"r_frozen_start_room\":" + dump(x.r_frozen_start_room);
  out += std::string(out.size() > 1 ? "," : "") + "\"level_version\":" + dump(x.level_version);
  out += std::string(out.size() > 1 ? "," : "") + "\"level_vernum\":" + dump(x.level_vernum);
  out += std::string(out.size() > 1 ? "," : "") + "\"save_classes\":" + dump(x.save_classes);
  out += std::string(out.size() > 1 ? "," : "") + "\"basehit_classes\":" + dump(x.basehit_classes);
  out += std::string(out.size() > 1 ? "," : "") + "\"complete_cmd_info\":" + dump(x.complete_cmd_info);
  out += std::string(out.size() > 1 ? "," : "") + "\"cmd_sort_info\":" + dump(x.cmd_sort_info);
  out += std::string(out.size() > 1 ? "," : "") + "\"spell_info\":" + dump(x.spell_info);
  out += std::string(out.size() > 1 ? "," : "") + "\"spell_sort_info\":" + dump(x.spell_sort_info);
  out += std::string(out.size() > 1 ? "," : "") + "\"feat_list\":" + dump(x.feat_list);
  out += std::string(out.size() > 1 ? "," : "") + "\"feat_sort_info\":" + dump(x.feat_sort_info);
  out += std::string(out.size() > 1 ? "," : "") + "\"disabled_first\":" + dump(x.disabled_first);
  out += std::string(out.size() > 1 ? "," : "") + "\"soc_mess_list\":" + dump(x.soc_mess_list);
  out += std::string(out.size() > 1 ? "," : "") + "\"top_of_socialt\":" + dump(x.top_of_socialt);
  out += std::string(out.size() > 1 ? "," : "") + "\"background\":" + dump(x.background);
  out += std::string(out.size() > 1 ? "," : "") + "\"credits\":" + dump(x.credits);
  out += std::string(out.size() > 1 ? "," : "") + "\"handbook\":" + dump(x.handbook);
  out += std::string(out.size() > 1 ? "," : "") + "\"help\":" + dump(x.help);
  out += std::string(out.size() > 1 ? "," : "") + "\"ihelp\":" + dump(x.ihelp);
  out += std::string(out.size() > 1 ? "," : "") + "\"immlist\":" + dump(x.immlist);
  out += std::string(out.size() > 1 ? "," : "") + "\"imotd\":" + dump(x.imotd);
  out += std::string(out.size() > 1 ? "," : "") + "\"info\":" + dump(x.info);
  out += std::string(out.size() > 1 ? "," : "") + "\"motd\":" + dump(x.motd);
  out += std::string(out.size() > 1 ? "," : "") + "\"news\":" + dump(x.news);
  out += std::string(out.size() > 1 ? "," : "") + "\"policies\":" + dump(x.policies);
  out += std::string(out.size() > 1 ? "," : "") + "\"wizlist\":" + dump(x.wizlist);
  out += std::string(out.size() > 1 ? "," : "") + "\"GREETANSI\":" + dump(x.GREETANSI);
  out += std::string(out.size() > 1 ? "," : "") + "\"GREETINGS\":" + dump(x.GREETINGS);
  out += std::string(out.size() > 1 ? "," : "") + "\"help_table\":" + dump(x.help_table);
  out += std::string(out.size() > 1 ? "," : "") + "\"context_help_list\":" + dump(x.context_help_list);
  out += std::string(out.size() > 1 ? "," : "") + "\"bboards\":" + dump(x.bboards);
  out += std::string(out.size() > 1 ? "," : "") + "\"BOARDNEWBUI\":" + dump(x.BOARDNEWBUI);
  out += std::string(out.size() > 1 ? "," : "") + "\"BOARDNEWCOD\":" + dump(x.BOARDNEWCOD);
  out += std::string(out.size() > 1 ? "," : "") + "\"BOARDNEWDUO\":" + dump(x.BOARDNEWDUO);
  out += std::string(out.size() > 1 ? "," : "") + "\"BOARDNEWIMM\":" + dump(x.BOARDNEWIMM);
  out += std::string(out.size() > 1 ? "," : "") + "\"BOARDNEWMORT\":" + dump(x.BOARDNEWMORT);
  out += std::string(out.size() > 1 ? "," : "") + "\"mail\":" + dump(x.mail);
  out += std::string(out.size() > 1 ? "," : "") + "\"house_control\":" + dump(x.house_control);
  out += std::string(out.size() > 1 ? "," : "") + "\"num_of_houses\":" + dump(x.num_of_houses);
  out += std::string(out.size() > 1 ? "," : "") + "\"ban_list\":" + dump(x.ban_list);
  out += std::string(out.size() > 1 ? "," : "") + "\"invalid_list\":" + dump(x.invalid_list);
  out += std::string(out.size() > 1 ? "," : "") + "\"g_pAssemblyTable\":" + dump(x.g_pAssemblyTable);
  out += std::string(out.size() > 1 ? "," : "") + "\"g_lNumAssemblies\":" + dump(x.g_lNumAssemblies);
  out += std::string(out.size() > 1 ? "," : "") + "\"SHENRON\":" + dump(x.SHENRON);
  out += std::string(out.size() > 1 ? "," : "") + "\"DRAGONC\":" + dump(x.DRAGONC);
  out += std::string(out.size() > 1 ? "," : "") + "\"dballtime\":" + dump(x.dballtime);
  out += std::string(out.size() > 1 ? "," : "") + "\"WISHTIME\":" + dump(x.WISHTIME);
  out += std::string(out.size() > 1 ? "," : "") + "\"DRAGONR\":" + dump(x.DRAGONR);
  out += std::string(out.size() > 1 ? "," : "") + "\"DRAGONZ\":" + dump(x.DRAGONZ);
  out += std::string(out.size() > 1 ? "," : "") + "\"WISH\":" + dump(x.WISH);
  out += std::string(out.size() > 1 ? "," : "") + "\"EDRAGON_uid\":" + dump(x.EDRAGON_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"SHADOW_DRAGON1\":" + dump(x.SHADOW_DRAGON1);
  out += std::string(out.size() > 1 ? "," : "") + "\"SHADOW_DRAGON2\":" + dump(x.SHADOW_DRAGON2);
  out += std::string(out.size() > 1 ? "," : "") + "\"SHADOW_DRAGON3\":" + dump(x.SHADOW_DRAGON3);
  out += std::string(out.size() > 1 ? "," : "") + "\"SHADOW_DRAGON4\":" + dump(x.SHADOW_DRAGON4);
  out += std::string(out.size() > 1 ? "," : "") + "\"SHADOW_DRAGON5\":" + dump(x.SHADOW_DRAGON5);
  out += std::string(out.size() > 1 ? "," : "") + "\"SHADOW_DRAGON6\":" + dump(x.SHADOW_DRAGON6);
  out += std::string(out.size() > 1 ? "," : "") + "\"SHADOW_DRAGON7\":" + dump(x.SHADOW_DRAGON7);
  out += std::string(out.size() > 1 ? "," : "") + "\"ERAPLAYERS\":" + dump(x.ERAPLAYERS);
  out += std::string(out.size() > 1 ? "," : "") + "\"HEDITS\":" + dump(x.HEDITS);
  out += std::string(out.size() > 1 ? "," : "") + "\"HIGHPCOUNT\":" + dump(x.HIGHPCOUNT);
  out += std::string(out.size() > 1 ? "," : "") + "\"LASTNEWS\":" + dump(x.LASTNEWS);
  out += std::string(out.size() > 1 ? "," : "") + "\"LASTPAYTYPE\":" + dump(x.LASTPAYTYPE);
  out += std::string(out.size() > 1 ? "," : "") + "\"MAJIN_ALLOWED\":" + dump(x.MAJIN_ALLOWED);
  out += std::string(out.size() > 1 ? "," : "") + "\"MOON_UP\":" + dump(x.MOON_UP);
  out += std::string(out.size() > 1 ? "," : "") + "\"PCOUNT\":" + dump(x.PCOUNT);
  out += std::string(out.size() > 1 ? "," : "") + "\"SAIYAN_ALLOWED\":" + dump(x.SAIYAN_ALLOWED);
  out += std::string(out.size() > 1 ? "," : "") + "\"SELFISHMETER\":" + dump(x.SELFISHMETER);
  out += std::string(out.size() > 1 ? "," : "") + "\"TOPCOUNTDOWN\":" + dump(x.TOPCOUNTDOWN);
  out += std::string(out.size() > 1 ? "," : "") + "\"TOPLOADED\":" + dump(x.TOPLOADED);
  out += std::string(out.size() > 1 ? "," : "") + "\"TOP_OF_NEWS\":" + dump(x.TOP_OF_NEWS);
  out += std::string(out.size() > 1 ? "," : "") + "\"INTERESTTIME\":" + dump(x.INTERESTTIME);
  out += std::string(out.size() > 1 ? "," : "") + "\"LASTINTEREST\":" + dump(x.LASTINTEREST);
  out += std::string(out.size() > 1 ? "," : "") + "\"LASTPAYOUT\":" + dump(x.LASTPAYOUT);
  out += std::string(out.size() > 1 ? "," : "") + "\"NEWSUPDATE\":" + dump(x.NEWSUPDATE);
  out += std::string(out.size() > 1 ? "," : "") + "\"PCOUNTDATE\":" + dump(x.PCOUNTDATE);
  out += std::string(out.size() > 1 ? "," : "") + "\"PCOUNTDAY\":" + dump(x.PCOUNTDAY);
  out += std::string(out.size() > 1 ? "," : "") + "\"topname\":" + dump(x.topname);
  out += std::string(out.size() > 1 ? "," : "") + "\"toppoint\":" + dump(x.toppoint);
  out += std::string(out.size() > 1 ? "," : "") + "\"ch_selling_uid\":" + dump(x.ch_selling_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"ch_buying_uid\":" + dump(x.ch_buying_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"obj_selling_uid\":" + dump(x.obj_selling_uid);
  out += std::string(out.size() > 1 ? "," : "") + "\"aucstat\":" + dump(x.aucstat);
  out += std::string(out.size() > 1 ? "," : "") + "\"curbid\":" + dump(x.curbid);
  out += std::string(out.size() > 1 ? "," : "") + "\"bfs_queue_head\":" + dump(x.bfs_queue_head);
  out += std::string(out.size() > 1 ? "," : "") + "\"bfs_queue_tail\":" + dump(x.bfs_queue_tail);
  out += std::string(out.size() > 1 ? "," : "") + "\"mapnums\":" + dump(x.mapnums);
  out += std::string(out.size() > 1 ? "," : "") + "\"save_list\":" + dump(x.save_list);
  out += std::string(out.size() > 1 ? "," : "") + "\"extractions_pending\":" + dump(x.extractions_pending);
  out += std::string(out.size() > 1 ? "," : "") + "\"zone_update_timer\":" + dump(x.zone_update_timer);
  return R"({"t":"struct","s":"GameWorld","v":)" + out + "}}";
}

std::string dump_struct(const player_index_element &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"name\":" + dump(x.name);
  out += std::string(out.size() > 1 ? "," : "") + "\"id\":" + dump(x.id);
  out += std::string(out.size() > 1 ? "," : "") + "\"level\":" + dump(x.level);
  out += std::string(out.size() > 1 ? "," : "") + "\"admlevel\":" + dump(x.admlevel);
  out += std::string(out.size() > 1 ? "," : "") + "\"flags\":" + dump(x.flags);
  out += std::string(out.size() > 1 ? "," : "") + "\"last\":" + dump(x.last);
  out += std::string(out.size() > 1 ? "," : "") + "\"ship\":" + dump(x.ship);
  out += std::string(out.size() > 1 ? "," : "") + "\"shiproom\":" + dump(x.shiproom);
  out += std::string(out.size() > 1 ? "," : "") + "\"played\":" + dump(x.played);
  return R"({"t":"struct","s":"player_index_element","v":)" + out + "}}";
}

std::string dump_struct(const gauntlet_mob &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"vroom\":" + dump(x.vroom);
  out += std::string(out.size() > 1 ? "," : "") + "\"vmob\":" + dump(x.vmob);
  return R"({"t":"struct","s":"gauntlet_mob","v":)" + out + "}}";
}

std::string dump_struct(const social_messg &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"act_nr\":" + dump(x.act_nr);
  out += std::string(out.size() > 1 ? "," : "") + "\"command\":" + dump(x.command);
  out += std::string(out.size() > 1 ? "," : "") + "\"sort_as\":" + dump(x.sort_as);
  out += std::string(out.size() > 1 ? "," : "") + "\"hide\":" + dump(x.hide);
  out += std::string(out.size() > 1 ? "," : "") + "\"min_victim_position\":" + dump(x.min_victim_position);
  out += std::string(out.size() > 1 ? "," : "") + "\"min_char_position\":" + dump(x.min_char_position);
  out += std::string(out.size() > 1 ? "," : "") + "\"min_level_char\":" + dump(x.min_level_char);
  out += std::string(out.size() > 1 ? "," : "") + "\"char_no_arg\":" + dump(x.char_no_arg);
  out += std::string(out.size() > 1 ? "," : "") + "\"others_no_arg\":" + dump(x.others_no_arg);
  out += std::string(out.size() > 1 ? "," : "") + "\"char_found\":" + dump(x.char_found);
  out += std::string(out.size() > 1 ? "," : "") + "\"others_found\":" + dump(x.others_found);
  out += std::string(out.size() > 1 ? "," : "") + "\"vict_found\":" + dump(x.vict_found);
  out += std::string(out.size() > 1 ? "," : "") + "\"char_body_found\":" + dump(x.char_body_found);
  out += std::string(out.size() > 1 ? "," : "") + "\"others_body_found\":" + dump(x.others_body_found);
  out += std::string(out.size() > 1 ? "," : "") + "\"vict_body_found\":" + dump(x.vict_body_found);
  out += std::string(out.size() > 1 ? "," : "") + "\"not_found\":" + dump(x.not_found);
  out += std::string(out.size() > 1 ? "," : "") + "\"char_auto\":" + dump(x.char_auto);
  out += std::string(out.size() > 1 ? "," : "") + "\"others_auto\":" + dump(x.others_auto);
  out += std::string(out.size() > 1 ? "," : "") + "\"char_obj_found\":" + dump(x.char_obj_found);
  out += std::string(out.size() > 1 ? "," : "") + "\"others_obj_found\":" + dump(x.others_obj_found);
  return R"({"t":"struct","s":"social_messg","v":)" + out + "}}";
}

std::string dump_struct(const obj_index_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"vnum\":" + dump(x.vnum);
  out += std::string(out.size() > 1 ? "," : "") + "\"number\":" + dump(x.number);
  out += std::string(out.size() > 1 ? "," : "") + "\"func\":" + dump(x.func);
  out += std::string(out.size() > 1 ? "," : "") + "\"proto\":" + dump(x.proto);
  return R"({"t":"struct","s":"obj_index_data","v":)" + out + "}}";
}

std::string dump_struct(const mob_index_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"vnum\":" + dump(x.vnum);
  out += std::string(out.size() > 1 ? "," : "") + "\"number\":" + dump(x.number);
  out += std::string(out.size() > 1 ? "," : "") + "\"func\":" + dump(x.func);
  out += std::string(out.size() > 1 ? "," : "") + "\"proto\":" + dump(x.proto);
  return R"({"t":"struct","s":"mob_index_data","v":)" + out + "}}";
}

std::string dump_struct(const trig_index_data &x)
{
  (void)x;
  std::string out = "{";
  out += std::string(out.size() > 1 ? "," : "") + "\"vnum\":" + dump(x.vnum);
  out += std::string(out.size() > 1 ? "," : "") + "\"number\":" + dump(x.number);
  out += std::string(out.size() > 1 ? "," : "") + "\"func\":" + dump(x.func);
  out += std::string(out.size() > 1 ? "," : "") + "\"proto\":" + dump(x.proto);
  return R"({"t":"struct","s":"trig_index_data","v":)" + out + "}}";
}


} // namespace

int main()
{
  std::printf("%s\n", (dump(*new account()).substr(0, dump(*new account()).size() - 1) + ",\"size\":" + std::to_string(sizeof(account)) + "}").c_str());
  std::printf("%s\n", (dump(*new extra_descr_data()).substr(0, dump(*new extra_descr_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(extra_descr_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new obj_affected_type()).substr(0, dump(*new obj_affected_type()).size() - 1) + ",\"size\":" + std::to_string(sizeof(obj_affected_type)) + "}").c_str());
  std::printf("%s\n", (dump(*new affected_type()).substr(0, dump(*new affected_type()).size() - 1) + ",\"size\":" + std::to_string(sizeof(affected_type)) + "}").c_str());
  std::printf("%s\n", (dump(*new assembly_data()).substr(0, dump(*new assembly_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(assembly_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new component_data()).substr(0, dump(*new component_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(component_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new ban_list_element()).substr(0, dump(*new ban_list_element()).size() - 1) + ",\"size\":" + std::to_string(sizeof(ban_list_element)) + "}").c_str());
  std::printf("%s\n", (dump(*new board_msg()).substr(0, dump(*new board_msg()).size() - 1) + ",\"size\":" + std::to_string(sizeof(board_msg)) + "}").c_str());
  std::printf("%s\n", (dump(*new board_memory()).substr(0, dump(*new board_memory()).size() - 1) + ",\"size\":" + std::to_string(sizeof(board_memory)) + "}").c_str());
  std::printf("%s\n", (dump(*new board_info()).substr(0, dump(*new board_info()).size() - 1) + ",\"size\":" + std::to_string(sizeof(board_info)) + "}").c_str());
  std::printf("%s\n", (dump(*new aging_data()).substr(0, dump(*new aging_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(aging_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new command_info()).substr(0, dump(*new command_info()).size() - 1) + ",\"size\":" + std::to_string(sizeof(command_info)) + "}").c_str());
  std::printf("%s\n", (dump(*new alias_data()).substr(0, dump(*new alias_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(alias_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new time_data()).substr(0, dump(*new time_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(time_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new pclean_criteria_data()).substr(0, dump(*new pclean_criteria_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(pclean_criteria_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new abil_data()).substr(0, dump(*new abil_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(abil_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new skill_data()).substr(0, dump(*new skill_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(skill_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new player_special_data()).substr(0, dump(*new player_special_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(player_special_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new mob_special_data()).substr(0, dump(*new mob_special_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(mob_special_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new char_data()).substr(0, dump(*new char_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(char_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new transform_bonus()).substr(0, dump(*new transform_bonus()).size() - 1) + ",\"size\":" + std::to_string(sizeof(transform_bonus)) + "}").c_str());
  std::printf("%s\n", (dump(*new transforms_available()).substr(0, dump(*new transforms_available()).size() - 1) + ",\"size\":" + std::to_string(sizeof(transforms_available)) + "}").c_str());
  std::printf("%s\n", (dump(*new weather_data()).substr(0, dump(*new weather_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(weather_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new time_info_data()).substr(0, dump(*new time_info_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(time_info_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new chargen_draft()).substr(0, dump(*new chargen_draft()).size() - 1) + ",\"size\":" + std::to_string(sizeof(chargen_draft)) + "}").c_str());
  std::printf("%s\n", (dump(*new pobj_order()).substr(0, dump(*new pobj_order()).size() - 1) + ",\"size\":" + std::to_string(sizeof(pobj_order)) + "}").c_str());
  std::printf("%s\n", (dump(*new txt_line()).substr(0, dump(*new txt_line()).size() - 1) + ",\"size\":" + std::to_string(sizeof(txt_line)) + "}").c_str());
  std::printf("%s\n", (dump(*new txt_q()).substr(0, dump(*new txt_q()).size() - 1) + ",\"size\":" + std::to_string(sizeof(txt_q)) + "}").c_str());
  std::printf("%s\n", (dump(*new output_buffer()).substr(0, dump(*new output_buffer()).size() - 1) + ",\"size\":" + std::to_string(sizeof(output_buffer)) + "}").c_str());
  std::printf("%s\n", (dump(*new descriptor_data()).substr(0, dump(*new descriptor_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(descriptor_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new act_msgs()).substr(0, dump(*new act_msgs()).size() - 1) + ",\"size\":" + std::to_string(sizeof(act_msgs)) + "}").c_str());
  std::printf("%s\n", (dump(*new con_state()).substr(0, dump(*new con_state()).size() - 1) + ",\"size\":" + std::to_string(sizeof(con_state)) + "}").c_str());
  std::printf("%s\n", (dump(*new game_data()).substr(0, dump(*new game_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(game_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new crash_save_data()).substr(0, dump(*new crash_save_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(crash_save_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new room_numbers()).substr(0, dump(*new room_numbers()).size() - 1) + ",\"size\":" + std::to_string(sizeof(room_numbers)) + "}").c_str());
  std::printf("%s\n", (dump(*new game_operation()).substr(0, dump(*new game_operation()).size() - 1) + ",\"size\":" + std::to_string(sizeof(game_operation)) + "}").c_str());
  std::printf("%s\n", (dump(*new autowiz_data()).substr(0, dump(*new autowiz_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(autowiz_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new tick_data()).substr(0, dump(*new tick_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(tick_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new advance_data()).substr(0, dump(*new advance_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(advance_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new creation_data()).substr(0, dump(*new creation_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(creation_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new config_data()).substr(0, dump(*new config_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(config_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new event()).substr(0, dump(*new event()).size() - 1) + ",\"size\":" + std::to_string(sizeof(event)) + "}").c_str());
  std::printf("%s\n", (dump(*new queue()).substr(0, dump(*new queue()).size() - 1) + ",\"size\":" + std::to_string(sizeof(queue)) + "}").c_str());
  std::printf("%s\n", (dump(*new q_element()).substr(0, dump(*new q_element()).size() - 1) + ",\"size\":" + std::to_string(sizeof(q_element)) + "}").c_str());
  std::printf("%s\n", (dump(*new script_owner()).substr(0, dump(*new script_owner()).size() - 1) + ",\"size\":" + std::to_string(sizeof(script_owner)) + "}").c_str());
  std::printf("%s\n", (dump(*new reset_com()).substr(0, dump(*new reset_com()).size() - 1) + ",\"size\":" + std::to_string(sizeof(reset_com)) + "}").c_str());
  std::printf("%s\n", (dump(*new zone_data()).substr(0, dump(*new zone_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(zone_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new trig_data()).substr(0, dump(*new trig_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(trig_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new script_data()).substr(0, dump(*new script_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(script_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new wait_event_data()).substr(0, dump(*new wait_event_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(wait_event_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new script_memory()).substr(0, dump(*new script_memory()).size() - 1) + ",\"size\":" + std::to_string(sizeof(script_memory)) + "}").c_str());
  std::printf("%s\n", (dump(*new run_result()).substr(0, dump(*new run_result()).size() - 1) + ",\"size\":" + std::to_string(sizeof(run_result)) + "}").c_str());
  std::printf("%s\n", (dump(*new dg_run_ctx()).substr(0, dump(*new dg_run_ctx()).size() - 1) + ",\"size\":" + std::to_string(sizeof(dg_run_ctx)) + "}").c_str());
  std::printf("%s\n", (dump(*new disabled_data()).substr(0, dump(*new disabled_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(disabled_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new feat_info()).substr(0, dump(*new feat_info()).size() - 1) + ",\"size\":" + std::to_string(sizeof(feat_info)) + "}").c_str());
  std::printf("%s\n", (dump(*new spell_info_type()).substr(0, dump(*new spell_info_type()).size() - 1) + ",\"size\":" + std::to_string(sizeof(spell_info_type)) + "}").c_str());
  std::printf("%s\n", (dump(*new attack_hit_type()).substr(0, dump(*new attack_hit_type()).size() - 1) + ",\"size\":" + std::to_string(sizeof(attack_hit_type)) + "}").c_str());
  std::printf("%s\n", (dump(*new help_index_element()).substr(0, dump(*new help_index_element()).size() - 1) + ",\"size\":" + std::to_string(sizeof(help_index_element)) + "}").c_str());
  std::printf("%s\n", (dump(*new room_direction_data()).substr(0, dump(*new room_direction_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(room_direction_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new room_data()).substr(0, dump(*new room_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(room_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new guild_data()).substr(0, dump(*new guild_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(guild_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new obj_spellbook_spell()).substr(0, dump(*new obj_spellbook_spell()).size() - 1) + ",\"size\":" + std::to_string(sizeof(obj_spellbook_spell)) + "}").c_str());
  std::printf("%s\n", (dump(*new obj_data()).substr(0, dump(*new obj_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(obj_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new shop_buy_data()).substr(0, dump(*new shop_buy_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(shop_buy_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new shop_data()).substr(0, dump(*new shop_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(shop_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new stack_data()).substr(0, dump(*new stack_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(stack_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new house_control_rec()).substr(0, dump(*new house_control_rec()).size() - 1) + ",\"size\":" + std::to_string(sizeof(house_control_rec)) + "}").c_str());
  std::printf("%s\n", (dump(*new house_control_file()).substr(0, dump(*new house_control_file()).size() - 1) + ",\"size\":" + std::to_string(sizeof(house_control_file)) + "}").c_str());
  std::printf("%s\n", (dump(*new mail_letter()).substr(0, dump(*new mail_letter()).size() - 1) + ",\"size\":" + std::to_string(sizeof(mail_letter)) + "}").c_str());
  std::printf("%s\n", (dump(*new mapstruct()).substr(0, dump(*new mapstruct()).size() - 1) + ",\"size\":" + std::to_string(sizeof(mapstruct)) + "}").c_str());
  std::printf("%s\n", (dump(*new save_list_data()).substr(0, dump(*new save_list_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(save_list_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new GameWorld()).substr(0, dump(*new GameWorld()).size() - 1) + ",\"size\":" + std::to_string(sizeof(GameWorld)) + "}").c_str());
  std::printf("%s\n", (dump(*new player_index_element()).substr(0, dump(*new player_index_element()).size() - 1) + ",\"size\":" + std::to_string(sizeof(player_index_element)) + "}").c_str());
  std::printf("%s\n", (dump(*new gauntlet_mob()).substr(0, dump(*new gauntlet_mob()).size() - 1) + ",\"size\":" + std::to_string(sizeof(gauntlet_mob)) + "}").c_str());
  std::printf("%s\n", (dump(*new social_messg()).substr(0, dump(*new social_messg()).size() - 1) + ",\"size\":" + std::to_string(sizeof(social_messg)) + "}").c_str());
  std::printf("%s\n", (dump(*new obj_index_data()).substr(0, dump(*new obj_index_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(obj_index_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new mob_index_data()).substr(0, dump(*new mob_index_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(mob_index_data)) + "}").c_str());
  std::printf("%s\n", (dump(*new trig_index_data()).substr(0, dump(*new trig_index_data()).size() - 1) + ",\"size\":" + std::to_string(sizeof(trig_index_data)) + "}").c_str());
  return 0;
}
