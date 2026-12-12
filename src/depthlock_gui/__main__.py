"""Allow `python3 -m depthlock_gui`."""

from __future__ import annotations

import sys

from depthlock_gui.app import main

if __name__ == "__main__":
    sys.exit(main())
