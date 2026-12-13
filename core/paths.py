"""Where the game finds its files, both from source and as a built exe.

A PyInstaller one-file build unpacks the bundled assets into a temporary
folder (``sys._MEIPASS``); the save file must not go there, so it is kept
next to the executable instead.
"""

import sys
from pathlib import Path

IS_FROZEN = getattr(sys, "frozen", False)
SOURCE_ROOT = Path(__file__).resolve().parent.parent

if IS_FROZEN:
    RESOURCE_ROOT = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    DATA_ROOT = Path(sys.executable).resolve().parent
else:
    RESOURCE_ROOT = SOURCE_ROOT
    DATA_ROOT = SOURCE_ROOT



def package_assets(package):
    """The ``assets`` folder of a game package (core, maps, enemies, player)."""
    return RESOURCE_ROOT / package / "assets"


# Each package keeps the files it uses in its own assets folder.
PLAYER_ASSETS = package_assets("player")
ENEMY_ASSETS = package_assets("enemies")
MAP_ASSETS = package_assets("maps")
CORE_ASSETS = package_assets("core")
