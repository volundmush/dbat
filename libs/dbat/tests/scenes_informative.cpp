/* Scenes for test_techniques: see scene_kit.hpp */
#include <array>
#include <type_traits>
#include "scene_kit.hpp"
#include "scene_lang.hpp"

/* Empties a connection's host, whichever way it holds it (this file also builds against older trees; a template,
   so that only the one that applies is compiled) */
template <class Descriptor>
static void clear_host(Descriptor *d)
{
  if constexpr (std::is_array_v<decltype(d->host)>)
    d->host[0] = 0;
  else
    d->host.clear();
}

namespace {
} // namespace

/* The scenes themselves are in scenes/informative.scenes; these are the helpers they call. */
void scene_lang::register_informative(registry &r)
{
  r.bind<clear_host<descriptor_data>>("clear_host");
}
