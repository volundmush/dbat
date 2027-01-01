"""The zone studio served on the world of tests/zone_world.py, for test_zones_studio_browser.py:

python tests/studio_serving.py LAYOUT PORT KEY"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from zone_world import world

from dbat.migrate.zones_studio import Studio, studio_app

if __name__ == "__main__":
    import weft

    layout, port, key = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    sys.exit(weft.run(studio_app(Studio(world(), layout), key), host="127.0.0.1", port=port))  # pyright: ignore[reportUnknownMemberType]
