"""Точка входа: python -m moon_delivery [--gui]."""

from __future__ import annotations

import sys


def main() -> None:
    if "--gui" in sys.argv:
        from .gui import run as run_gui

        run_gui()
    else:
        from .cli import run as run_cli

        run_cli()


if __name__ == "__main__":
    main()
