import traceback

import core.paths as paths
from core.gameframework import run
from core.game import Game

CRASH_LOG = paths.DATA_ROOT / "crash.log"


def main():
    try:
        run(Game())
    except Exception:
        # A windowed exe has no console, so leave the error in a file.
        if paths.IS_FROZEN:
            CRASH_LOG.write_text(traceback.format_exc(), encoding="utf-8")
        raise


if __name__ == "__main__":
    main()
