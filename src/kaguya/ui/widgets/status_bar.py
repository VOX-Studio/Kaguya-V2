"""Header status widget with indicator and clock."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from kaguya.ui.theme import status_color


class StatusBarWidget(QWidget):
    """Displays status indicator and a live clock."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self._dot = QLabel()
        self._dot.setFixedSize(12, 12)
        self._dot.setAlignment(Qt.AlignCenter)

        self._status_label = QLabel("Listening")
        self._status_label.setObjectName("statusText")

        self._clock_label = QLabel("")
        self._clock_label.setObjectName("clockLabel")

        layout.addWidget(self._dot)
        layout.addWidget(self._status_label)
        layout.addSpacing(16)
        layout.addWidget(self._clock_label)

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._update_clock)
        self._timer.start()

        self.set_status("listening")
        self._update_clock()

    def _update_clock(self) -> None:
        self._clock_label.setText(datetime.now().strftime("%H:%M:%S"))

    def set_status(self, status: str) -> None:
        normalized = status.strip().lower()
        color = status_color(normalized)
        self._dot.setStyleSheet(f"background-color: {color}; border-radius: 6px;")
        display = normalized.replace("_", " ").title() if normalized else "Unknown"
        self._status_label.setText(display)
