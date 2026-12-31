"""The places the C++ sent someone to by a room's number, written in its code: the import makes each a named place
(storage/named_places.py), which the game asks for by its name (g.named_place()). Each way there has its own names:
the same planet is a different room for each."""

from __future__ import annotations

__all__ = ["NAMED_PLACES"]

NAMED_PLACES: dict[str, int] = {
    # the Teleportation Melody's songs (systems/songs.py)
    "song-teleport-earth": 300,
    "song-teleport-frigid": 4047,
    "song-teleport-vegeta": 2234,
    "song-teleport-namek": 10182,
    "song-teleport-arlia": 16087,
    "song-teleport-kanassa": 14910,
    "song-teleport-konack": 8003,
    "song-teleport-aether": 12025,
    # instant transmission's planet-<planet> (commands/other/abilities.py)
    "transmission-earth": 300,
    "transmission-namek": 10222,
    "transmission-frigid": 4017,
    "transmission-vegeta": 2200,
    "transmission-konack": 8006,
    "transmission-aether": 12024,
    # shimmer's planet-<planet> and afterlife (commands/misc/techniques.py)
    "shimmer-earth": 300,
    "shimmer-namek": 10222,
    "shimmer-frigid": 4017,
    "shimmer-vegeta": 2200,
    "shimmer-konack": 8006,
    "shimmer-aether": 12024,
    "shimmer-afterlife": 6000,
    # warp pool's seas (commands/misc/techniques.py)
    "warp-pool-earth": 850,
    "warp-pool-frigid": 4609,
    "warp-pool-kanassa": 15100,
    "warp-pool-namek": 10904,
    "warp-pool-aether": 12252,
}
