#pragma once
/*
 * Scenes as data (PYTHON_PORT.md §8.1): the scene files in tests/scenes/ are read by this, and by the Python port's
 * harness, so both run the same cases.
 *
 * A scene file is lines. Blank lines and lines starting with '#' are ignored. A scene starts with a header:
 *
 *   scene "name" "what the attacker types" [fighting] [by_mob] [seeds=N]
 *
 * and its setup follows, one statement to an indented line:
 *
 *   char_set_position(victim, POS_SLEEPING)        a call (the GameWorld is passed for you, never written)
 *   let box = holding(att, "case")                 a local, for the rest of the setup
 *   nod().min_victim_position = POS_STANDING       a field of what a call gave
 *
 * Expressions are integers, decimals, "strings" (with C escapes), true and false, names, calls, + - * / % (C's
 * integer semantics), unary minus and parentheses. A name is a local, a role (att, victim, helper, android, chest), or
 * a constant, enum names spelled as in C++ (aff_flag::zanzoken). Every name, function and field is checked when the
 * file is read, so a mistake fails at once rather than in some case.
 */
#include <cstdint>
#include <functional>
#include <map>
#include <memory>
#include <optional>
#include <span>
#include <string>
#include <string_view>
#include <type_traits>
#include <typeindex>
#include <utility>
#include <variant>
#include <vector>

#include "dbat/consts/types.hpp"
#include "dbat/vnum.hpp"

struct GameWorld;
struct char_data;
struct obj_data;
struct scene;

namespace scene_lang {

/* A pointer to something of the game, with its type, so a field or a parameter can check it */
struct ref {
  std::type_index type = typeid(void);
  void *ptr            = nullptr;
};

/* A value of an enum class, with its type */
struct enum_value {
  std::type_index type = typeid(void);
  long long value      = 0;
};

using value = std::variant<std::monostate, long long, double, bool, std::string, ref, enum_value>;

std::string describe(const value &v);
[[noreturn]] void fail(const std::string &what);

/* ---- converting values to and from C++ ---- */

template <class T> struct is_vnum : std::false_type {};
template <class Tag> struct is_vnum<vnum<Tag>> : std::true_type {};
template <class T> struct is_optional : std::false_type {};
template <class T> struct is_optional<std::optional<T>> : std::true_type {};

template <class T> T from_value(const value &v);

template <class T> long long as_integer(const value &v)
{
  if (auto *i = std::get_if<long long>(&v))
    return *i;
  if (auto *d = std::get_if<double>(&v))
    return static_cast<long long>(*d);
  if (auto *b = std::get_if<bool>(&v))
    return *b;
  fail("an integer was wanted, not " + describe(v));
}

template <class T> T from_value(const value &v)
{
  using U = std::remove_cvref_t<T>;
  if constexpr (std::is_same_v<U, bool>) {
    if (auto *b = std::get_if<bool>(&v))
      return *b;
    return as_integer<long long>(v) != 0;
  } else if constexpr (std::is_enum_v<U> && !std::is_convertible_v<U, int>) { /* enum class */
    auto *e = std::get_if<enum_value>(&v);
    if (!e || e->type != typeid(U))
      fail(std::string("a ") + typeid(U).name() + " was wanted, not " + describe(v));
    return static_cast<U>(e->value);
  } else if constexpr (std::is_enum_v<U>) {
    return static_cast<U>(as_integer<long long>(v));
  } else if constexpr (std::is_integral_v<U>) {
    return static_cast<U>(as_integer<long long>(v));
  } else if constexpr (std::is_floating_point_v<U>) {
    if (auto *d = std::get_if<double>(&v))
      return static_cast<U>(*d);
    return static_cast<U>(as_integer<long long>(v));
  } else if constexpr (std::is_same_v<U, std::string>) {
    auto *s = std::get_if<std::string>(&v);
    if (!s)
      fail("a string was wanted, not " + describe(v));
    return *s;
  } else if constexpr (is_vnum<U>::value) {
    return U{static_cast<int>(as_integer<long long>(v))};
  } else if constexpr (is_optional<U>::value) {
    if (std::holds_alternative<std::monostate>(v))
      return std::nullopt;
    return from_value<typename U::value_type>(v);
  } else if constexpr (std::is_pointer_v<U>) {
    using P = std::remove_cv_t<std::remove_pointer_t<U>>;
    if (std::holds_alternative<std::monostate>(v))
      return nullptr;
    auto *r = std::get_if<ref>(&v);
    if (!r || r->type != typeid(P))
      fail(std::string("a ") + typeid(P).name() + " was wanted, not " + describe(v));
    return static_cast<U>(r->ptr);
  } else {
    static_assert(sizeof(U) == 0, "scene_lang: no conversion to this parameter type");
  }
}

template <class T> value to_value(T &&v)
{
  using U = std::remove_cvref_t<T>;
  if constexpr (std::is_same_v<U, bool>)
    return v;
  else if constexpr (std::is_enum_v<U> && !std::is_convertible_v<U, int>)
    return enum_value{typeid(U), static_cast<long long>(v)};
  else if constexpr (std::is_integral_v<U> || std::is_enum_v<U>)
    return static_cast<long long>(v);
  else if constexpr (std::is_floating_point_v<U>)
    return static_cast<double>(v);
  else if constexpr (std::is_same_v<U, std::string> || std::is_same_v<U, std::string_view>)
    return std::string(v);
  else if constexpr (std::is_same_v<U, const char *> || std::is_same_v<U, char *>)
    return v ? value(std::string(v)) : value(std::monostate{});
  else if constexpr (is_vnum<U>::value)
    return static_cast<long long>(vnum_raw(v));
  else if constexpr (is_optional<U>::value)
    return v ? to_value(*v) : value(std::monostate{});
  else if constexpr (std::is_pointer_v<U>)
    return v ? value(ref{typeid(std::remove_cv_t<std::remove_pointer_t<U>>), const_cast<void *>(static_cast<const void *>(v))})
             : value(std::monostate{});
  else
    static_assert(sizeof(U) == 0, "scene_lang: no conversion from this result type");
}

/* A parameter as the function wants it. Strings are kept alive for the call: a const char * or string_view points
   into the value. */
template <class P> decltype(auto) argument(const value &v)
{
  using U = std::remove_cvref_t<P>;
  if constexpr (std::is_same_v<U, const char *> || std::is_same_v<U, char *>) {
    auto *s = std::get_if<std::string>(&v);
    if (!s)
      fail("a string was wanted, not " + describe(v));
    return s->c_str();
  } else if constexpr (std::is_same_v<U, std::string_view>) {
    auto *s = std::get_if<std::string>(&v);
    if (!s)
      fail("a string was wanted, not " + describe(v));
    return std::string_view(*s);
  } else {
    return from_value<U>(v);
  }
}

/* ---- the functions, constants and fields scenes may use ---- */

struct function {
  size_t min_args = 0, max_args = 0;
  std::function<value(GameWorld *, std::span<const value>)> call;
};

struct field {
  std::function<void(void *, const value &)> set;
};

class registry {
public:
  /* f, as name. If its first parameter is a GameWorld *, the game is passed there and the scene doesn't write it.
     The last parameters may be left out, if their defaults are given here: bind<f>("name", default...). */
  template <auto F, class... Defaults> void bind(const std::string &name, Defaults... defaults)
  {
    add(name, F, std::make_tuple(value(to_value(defaults))...));
  }
  /* the same for a lambda or function object, with its parameters spelled out */
  template <class R, class... Args, class... Defaults>
  void bind_fn(const std::string &name, std::function<R(Args...)> fn, Defaults... defaults)
  {
    add_fn<R, Args...>(name, std::move(fn), std::vector<value>{value(to_value(defaults))...});
  }
  void constant(const std::string &name, value v) { constants_[name] = std::move(v); }
  template <class E> void enum_constant(const std::string &name, E e) { constants_[name] = to_value(e); }
  template <class S, class M> void field(const std::string &name, M S::*member)
  {
    fields_[{std::type_index(typeid(S)), name}] = scene_lang::field{[member](void *obj, const value &v) {
      static_cast<S *>(obj)->*member = from_value<M>(v);
    }};
  }

  const function *find_function(std::string_view name) const;
  const value *find_constant(std::string_view name) const;
  const scene_lang::field *find_field(std::type_index type, std::string_view name) const;
  bool has_field_named(std::string_view name) const;

private:
  template <class R, class... Args, class Tuple> void add(const std::string &name, R (*f)(Args...), Tuple defaults)
  {
    std::vector<value> d;
    std::apply([&](auto &&...v) { (d.push_back(v), ...); }, defaults);
    add_fn<R, Args...>(name, std::function<R(Args...)>(f), std::move(d));
  }

  template <class R, class... Args> void add_fn(const std::string &name, std::function<R(Args...)> fn, std::vector<value> defaults)
  {
    constexpr bool takes_game = sizeof...(Args) > 0 && std::is_same_v<std::tuple_element_t<0, std::tuple<Args..., void>>, GameWorld *>;
    constexpr size_t written  = sizeof...(Args) - (takes_game ? 1 : 0);
    function out;
    out.max_args = written;
    out.min_args = written - defaults.size();
    out.call     = [fn = std::move(fn), defaults = std::move(defaults)](GameWorld *g, std::span<const value> given) -> value {
      std::vector<value> args(given.begin(), given.end());
      for (size_t i = args.size(); i < written; i++)
        args.push_back(defaults[i - (written - defaults.size())]);
      return invoke<takes_game, R, Args...>(fn, g, args, std::make_index_sequence<written>{});
    };
    functions_[name] = std::move(out);
  }

  template <bool TakesGame, class R, class... Args, size_t... I>
  static value invoke(const std::function<R(Args...)> &fn, GameWorld *g, const std::vector<value> &args, std::index_sequence<I...>)
  {
    using params = std::tuple<Args...>;
    if constexpr (TakesGame) {
      if constexpr (std::is_void_v<R>) {
        fn(g, argument<std::tuple_element_t<I + 1, params>>(args[I])...);
        return std::monostate{};
      } else {
        return to_value(fn(g, argument<std::tuple_element_t<I + 1, params>>(args[I])...));
      }
    } else {
      if constexpr (std::is_void_v<R>) {
        fn(argument<std::tuple_element_t<I, params>>(args[I])...);
        return std::monostate{};
      } else {
        return to_value(fn(argument<std::tuple_element_t<I, params>>(args[I])...));
      }
    }
  }

  std::map<std::string, function, std::less<>> functions_;
  std::map<std::string, value, std::less<>> constants_;
  std::map<std::pair<std::type_index, std::string>, scene_lang::field> fields_;
};

/* The registry the scenes use: the game's functions, the scene kit's helpers, and the constants */
registry &scenes_registry();

/* Every constant in dbat/consts/ (scene_constants.cpp, written by tools/gen_scene_constants.py) */
void register_constants(registry &r);

/* Each converted scene file's own helpers, bound in that file (scenes_PART.cpp) */
void register_social(registry &r);

/* The scenes of one file, in order, checked against the registry */
std::vector<scene> load_scenes(const std::string &path);

} // namespace scene_lang
