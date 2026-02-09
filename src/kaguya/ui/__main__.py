"""Entrypoint for `python -m kaguya.ui`."""

from __future__ import annotations

from kaguya.ui.app import main


if __name__ == "__main__":
    raise SystemExit(main())
