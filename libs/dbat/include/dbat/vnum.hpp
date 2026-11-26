#pragma once
#include <compare>
#include <cstddef>
#include <format>
#include <functional>
#include <optional>

/*
 * A vnum of one family: a room's, an object's, a mob's, a zone's, a shop's, a trigger's or a guild's. Each family is
 * its own type, so a mob vnum can't be passed where a room vnum is wanted, and none of them is an int:
 *
 *   room_vnum to = room_vnum{3001};          an int becomes a vnum only where the code says so
 *   if (to == char_get_in_room(ch)) ...       compared with its own family only
 *   int raw = to.value;                       the number, for the files and for arithmetic
 *
 * "None" is std::optional<V>, never -1: the files' -1 is read with vnum_or_none() and written with raw_or_none().
 * Printed with std::format, a vnum is its number, with the int's own format spec ({}, {:d}, {:5d}).
 * Finding the entity a vnum names, and reading one from text, are in dbat/vnum_lookup.hpp.
 */
template <typename Tag> struct vnum {
  int value{};

  constexpr vnum() = default;
  constexpr explicit vnum(int v) : value(v) {}
  constexpr auto operator<=>(const vnum &) const = default; /* in the order of their numbers */
};

/* The families */
struct room_tag;
struct obj_tag;
struct mob_tag;
struct zone_tag;
struct shop_tag;
struct trig_tag;
struct guild_tag;

/* The numbers from bot to top, as a zone holds them: the same range for every family's vnums */
struct vnum_range {
  int bot{}, top{};

  template <typename Tag> constexpr bool holds(vnum<Tag> v) const { return v.value >= bot && v.value <= top; }
  constexpr bool holds(int n) const { return n >= bot && n <= top; }
};

/* A vnum's number, for code that takes either an int or a vnum while the families convert */
constexpr int vnum_raw(int v) { return v; }
template <typename Tag> constexpr int vnum_raw(vnum<Tag> v) { return v.value; }

/* The files say "none" with -1: only -1 is none, any other number is a vnum (that may name nothing) */
template <typename V> constexpr std::optional<V> vnum_or_none(int raw)
{
  if (raw == -1)
    return std::nullopt;
  return V{raw};
}
template <typename V> constexpr int raw_or_none(std::optional<V> v) { return v ? vnum_raw(*v) : -1; }

template <typename Tag> struct std::hash<vnum<Tag>> {
  std::size_t operator()(vnum<Tag> v) const noexcept { return std::hash<int>{}(v.value); }
};

/* A vnum prints as its number would, with the same spec */
template <typename Tag> struct std::formatter<vnum<Tag>, char> : std::formatter<int, char> {
  template <typename Context> auto format(vnum<Tag> v, Context &ctx) const
  {
    return std::formatter<int, char>::format(v.value, ctx);
  }
};
