"""Lancement : ``python -m doombreaker.app``."""

from __future__ import annotations

import sys

from .desktop import run


if __name__ == "__main__":
    raise SystemExit(run(sys.argv[1:]))
