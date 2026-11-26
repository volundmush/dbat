#pragma once
#include <expected>
#include <optional>
#include <string_view>
#include <type_traits>

#include "dbat/game_world.hpp"
#include "dbat/stringutils.hpp"
#include "dbat/vnum.hpp"

/*
 * What a vnum names, for every family at once. vnum_traits<Tag> says which entity a family's vnums name and which
 * table holds them; an object's or a mob's vnum names its prototype. Built on it:
 *
 *   find(g, v)                     the entity, or null (also for a std::optional vnum that is empty)
 *   require(g, v)                  the entity, or a lookup_error saying there is none
 *   parse_vnum<V>(text, rule)      the vnum text holds, or a lookup_error saying it isn't a number
 *   parse_existing<V>(g, text)     both: the entity the text names, or why not
 *
 *   auto room = parse_existing<room_vnum>(g, arg, vnum_parse::strict);
 *   if (!room)
 *     return send_to_char(g, ch, room.error().kind == lookup_failure::not_a_number ? "..." : "...");
 *
 * The caller words its own message from the error's kind, so what each command prints stays its own.
 */
template <typename Tag> struct vnum_traits;

template <> struct vnum_traits<room_tag> {
  using entity                               = room_data;
  static constexpr std::string_view noun     = "room";
  static auto &table(GameWorld *g) { return g->rooms; }
};
template <> struct vnum_traits<obj_tag> {
  using entity                               = obj_data;
  static constexpr std::string_view noun     = "object";
  static auto &table(GameWorld *g) { return g->obj_proto; }
};
template <> struct vnum_traits<mob_tag> {
  using entity                               = char_data;
  static constexpr std::string_view noun     = "mobile";
  static auto &table(GameWorld *g) { return g->mob_proto; }
};
template <> struct vnum_traits<zone_tag> {
  using entity                               = zone_data;
  static constexpr std::string_view noun     = "zone";
  static auto &table(GameWorld *g) { return g->zones; }
};
template <> struct vnum_traits<shop_tag> {
  using entity                               = shop_data;
  static constexpr std::string_view noun     = "shop";
  static auto &table(GameWorld *g) { return g->shops; }
};
template <> struct vnum_traits<guild_tag> {
  using entity                               = guild_data;
  static constexpr std::string_view noun     = "guild";
  static auto &table(GameWorld *g) { return g->guilds; }
};
template <> struct vnum_traits<trig_tag> {
  using entity                               = trig_index_data; /* holding the trigger as its proto */
  static constexpr std::string_view noun     = "trigger";
  static auto &table(GameWorld *g) { return g->trig_index; }
};

template <typename Tag> using vnum_entity = typename vnum_traits<Tag>::entity;

/* The family of a vnum type: vnum_tag_of<room_vnum> is room_tag */
template <typename V> struct vnum_tag_of_t;
template <typename Tag> struct vnum_tag_of_t<vnum<Tag>> {
  using type = Tag;
};
template <typename V> using vnum_tag_of = typename vnum_tag_of_t<V>::type;

/* How text is read as a vnum: lenient as atoi() reads it (leading blanks and a sign, the rest ignored, 0 for no
   number), or strict, only digits as is_number() allows them (so "" is 0, as before) */
enum class vnum_parse { lenient, strict };

enum class lookup_failure { not_a_number, none_such };

template <typename Tag> struct lookup_error {
  lookup_failure kind;
  vnum<Tag> number{}; /* the vnum that names nothing, for none_such */
};

/* The entity v names, or null */
template <typename Tag> vnum_entity<Tag> *find(GameWorld *g, vnum<Tag> v)
{
  auto &table = vnum_traits<Tag>::table(g);
  using key   = typename std::remove_cvref_t<decltype(table)>::key_type;
  if constexpr (std::is_same_v<key, int>) /* a family whose table is still keyed by int */
    return table.find(v.value);
  else
    return table.find(v);
}
template <typename Tag> vnum_entity<Tag> *find(GameWorld *g, std::optional<vnum<Tag>> v) { return v ? find(g, *v) : nullptr; }

/* The entity v names, or why not */
template <typename Tag> std::expected<vnum_entity<Tag> *, lookup_error<Tag>> require(GameWorld *g, vnum<Tag> v)
{
  if (vnum_entity<Tag> *e = find(g, v))
    return e;
  return std::unexpected(lookup_error<Tag>{lookup_failure::none_such, v});
}

/* The vnum text holds; lenient never fails */
template <typename V> std::expected<V, lookup_error<vnum_tag_of<V>>> parse_vnum(std::string_view text, vnum_parse rule = vnum_parse::lenient)
{
  if (rule == vnum_parse::strict && !is_number(text))
    return std::unexpected(lookup_error<vnum_tag_of<V>>{lookup_failure::not_a_number});
  return V{parse_int(text)};
}

/* The entity text names, or why not */
template <typename V>
std::expected<vnum_entity<vnum_tag_of<V>> *, lookup_error<vnum_tag_of<V>>> parse_existing(GameWorld *g, std::string_view text,
                                                                                           vnum_parse rule = vnum_parse::lenient)
{
  return parse_vnum<V>(text, rule).and_then([g](V v) { return require(g, v); });
}
