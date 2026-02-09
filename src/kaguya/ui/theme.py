"""Dark theme definitions for Kaguya UI."""

from __future__ import annotations

STATUS_COLOR_MAP = {
    "listening": "#4CAF50",
    "thinking": "#FBC02D",
    "speaking": "#42A5F5",
    "listening_interrupt": "#FF8A65",
}


def status_color(status: str) -> str:
    """Return indicator color for a status value."""
    return STATUS_COLOR_MAP.get(status.lower(), "#9E9E9E")


def build_stylesheet() -> str:
    """Return application-wide QSS."""
    return """
QMainWindow, QWidget {
    background-color: #0f141b;
    color: #e8eef5;
    font-family: "Segoe UI", "Tahoma", sans-serif;
    font-size: 11pt;
}

QFrame#headerFrame {
    background-color: #182231;
    border: 1px solid #253449;
    border-radius: 12px;
}

QLabel#titleLabel {
    font-size: 20pt;
    font-weight: 700;
    color: #f2f5f8;
    letter-spacing: 0.8px;
}

QLabel#statusText {
    font-size: 10pt;
    font-weight: 600;
    color: #d2dbe6;
}

QLabel#clockLabel {
    color: #9bb0c6;
    font-size: 10pt;
    font-weight: 500;
}

QFrame#chatContainer {
    background-color: #141d28;
    border: 1px solid #253449;
    border-radius: 12px;
}

QFrame#assistantBubble {
    background-color: #233548;
    border: 1px solid #2e455c;
    border-radius: 12px;
}

QFrame#userBubble {
    background-color: #355373;
    border: 1px solid #3f6285;
    border-radius: 12px;
}

QFrame#draftBubble {
    background-color: #1f2e3f;
    border: 1px dashed #4f6784;
    border-radius: 12px;
}

QLabel#messageText {
    color: #edf2f8;
    font-size: 10.5pt;
}

QLabel#timestampLabel {
    color: #adc0d6;
    font-size: 9pt;
}

QLabel#subtleLabel {
    color: #8ea6bf;
    font-size: 9pt;
}

QTextEdit#composer {
    background-color: #101923;
    border: 1px solid #2f465f;
    border-radius: 10px;
    padding: 10px;
    selection-background-color: #45627f;
}

QPushButton {
    background-color: #2a3d52;
    border: 1px solid #3a5673;
    border-radius: 8px;
    padding: 8px 14px;
    color: #e8eef5;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #314a64;
}

QPushButton:pressed {
    background-color: #223446;
}

QPushButton:checked {
    background-color: #4c6481;
    border-color: #5f7da3;
}

QPushButton#sendButton {
    background-color: #3b6fa3;
    border-color: #4a82bb;
}

QPushButton#sendButton:hover {
    background-color: #4782bf;
}

QComboBox {
    background-color: #1a2634;
    border: 1px solid #36506a;
    border-radius: 8px;
    padding: 6px 10px;
    min-width: 120px;
}

QComboBox QAbstractItemView {
    background-color: #182536;
    border: 1px solid #36506a;
    selection-background-color: #355373;
}

QProgressBar#micLevelBar {
    border: 1px solid #36506a;
    border-radius: 6px;
    background-color: #17222f;
}

QProgressBar#micLevelBar::chunk {
    background-color: #4CAF50;
    border-radius: 5px;
}

QSlider::groove:horizontal {
    border: 1px solid #36506a;
    height: 6px;
    background: #1a2634;
    border-radius: 3px;
}

QSlider::handle:horizontal {
    background: #4f7eae;
    border: 1px solid #5f8fbe;
    width: 16px;
    margin: -6px 0;
    border-radius: 8px;
}

QGroupBox {
    border: 1px solid #2b3e54;
    border-radius: 10px;
    margin-top: 8px;
    padding-top: 10px;
    font-weight: 600;
    color: #c9d6e4;
}

QListWidget#logsList {
    background-color: #111821;
    border: none;
    color: #c3d1e0;
    font-size: 9.5pt;
}

QScrollBar:vertical {
    background: #121a25;
    width: 12px;
    margin: 2px;
    border-radius: 6px;
}

QScrollBar::handle:vertical {
    background: #324a63;
    min-height: 24px;
    border-radius: 6px;
}

QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical {
    height: 0px;
}
"""
