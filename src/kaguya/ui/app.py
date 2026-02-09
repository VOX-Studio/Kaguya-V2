"""Qt application bootstrap."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from kaguya.ui.controller import UIController
from kaguya.ui.main_window import MainWindow
from kaguya.ui.theme import build_stylesheet


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m kaguya.ui", description="Kaguya UI")
    parser.add_argument(
        "--offscreen",
        action="store_true",
        help="Run with QT_QPA_PLATFORM=offscreen for headless environments.",
    )
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="Auto-exit shortly after startup. Useful for tests.",
    )
    return parser


def run_app(*, offscreen: bool = False, smoke_test: bool = False) -> int:
    """Start the UI event loop."""
    if offscreen:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    app = QApplication.instance()
    owns_app = app is None
    if app is None:
        app = QApplication(sys.argv[:1])

    app.setApplicationName("Kaguya")
    app.setStyleSheet(build_stylesheet())

    controller = UIController()
    window = MainWindow(controller=controller)
    window.show()

    if smoke_test:
        QTimer.singleShot(300, window.close)
        QTimer.singleShot(350, app.quit)

    if owns_app:
        return app.exec()
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    return run_app(offscreen=args.offscreen, smoke_test=args.smoke_test)


if __name__ == "__main__":
    raise SystemExit(main())
