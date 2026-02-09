"""In-app keyboard shortcuts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QWidget


@dataclass(slots=True)
class HotkeyActions:
    """Callbacks used by shortcut bindings."""

    send: Callable[[], None]
    stop_audio: Callable[[], None]
    toggle_mic: Callable[[], None]
    toggle_tts: Callable[[], None]
    set_realtime: Callable[[], None]
    set_quality: Callable[[], None]


def _build_shortcut(
    parent: QWidget,
    sequence: str,
    callback: Callable[[], None],
) -> QShortcut:
    shortcut = QShortcut(QKeySequence(sequence), parent)
    shortcut.setContext(Qt.WidgetWithChildrenShortcut)
    shortcut.activated.connect(callback)
    return shortcut


def install_hotkeys(parent: QWidget, actions: HotkeyActions) -> list[QShortcut]:
    """Install all app-local shortcuts and return them to keep references."""
    shortcuts = [
        _build_shortcut(parent, "Ctrl+Return", actions.send),
        _build_shortcut(parent, "Esc", actions.stop_audio),
        _build_shortcut(parent, "Ctrl+M", actions.toggle_mic),
        _build_shortcut(parent, "Ctrl+T", actions.toggle_tts),
        _build_shortcut(parent, "Ctrl+1", actions.set_realtime),
        _build_shortcut(parent, "Ctrl+2", actions.set_quality),
    ]
    return shortcuts
