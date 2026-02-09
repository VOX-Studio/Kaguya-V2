"""Chat view widget with bubbles and auto-scroll."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from kaguya.ui.models import ChatMessage


class MessageBubble(QFrame):
    """Visual representation of one chat message."""

    def __init__(
        self,
        message: ChatMessage,
        parent: QWidget | None = None,
        *,
        object_name: str | None = None,
    ) -> None:
        super().__init__(parent)
        role = message.role.strip().lower()
        bubble_name = object_name or ("userBubble" if role == "user" else "assistantBubble")
        self.setObjectName(bubble_name)
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        self.setMaximumWidth(640)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 8)
        layout.setSpacing(6)

        self.text_label = QLabel(message.text)
        self.text_label.setObjectName("messageText")
        self.text_label.setWordWrap(True)
        self.text_label.setTextInteractionFlags(
            Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard
        )

        stamp = message.ts if isinstance(message.ts, datetime) else datetime.now()
        self.timestamp = QLabel(stamp.strftime("%H:%M:%S"))
        self.timestamp.setObjectName("timestampLabel")
        self.timestamp.setAlignment(Qt.AlignRight)

        layout.addWidget(self.text_label)
        layout.addWidget(self.timestamp)

    def update_text(self, text: str) -> None:
        """Update bubble content and timestamp."""
        self.text_label.setText(text)
        self.timestamp.setText(datetime.now().strftime("%H:%M:%S"))


class ChatView(QWidget):
    """Scrollable chat timeline."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._draft_row: QWidget | None = None
        self._draft_bubble: MessageBubble | None = None

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        container_frame = QFrame()
        container_frame.setObjectName("chatContainer")
        frame_layout = QVBoxLayout(container_frame)
        frame_layout.setContentsMargins(8, 8, 8, 8)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.NoFrame)

        self._content = QWidget()
        self._messages_layout = QVBoxLayout(self._content)
        self._messages_layout.setContentsMargins(6, 6, 6, 6)
        self._messages_layout.setSpacing(10)
        self._messages_layout.addStretch(1)

        self._scroll.setWidget(self._content)
        frame_layout.addWidget(self._scroll)
        outer_layout.addWidget(container_frame)

    def add_message(self, message: ChatMessage) -> None:
        bubble = MessageBubble(message)
        row = self._build_row(message.role, bubble)

        insert_index = max(0, self._messages_layout.count() - 1)
        self._messages_layout.insertWidget(insert_index, row)
        QTimer.singleShot(0, self.scroll_to_bottom)

    def set_draft_text(self, text: str) -> None:
        """Render or update temporary draft transcript line."""
        clean = text.strip()
        if not clean:
            self.clear_draft()
            return

        if self._draft_row is None or self._draft_bubble is None:
            bubble = MessageBubble(
                ChatMessage(role="assistant", text=clean),
                object_name="draftBubble",
            )
            row = self._build_row("assistant", bubble)
            insert_index = max(0, self._messages_layout.count() - 1)
            self._messages_layout.insertWidget(insert_index, row)
            self._draft_row = row
            self._draft_bubble = bubble
        else:
            self._draft_bubble.update_text(clean)
        QTimer.singleShot(0, self.scroll_to_bottom)

    def scroll_to_bottom(self) -> None:
        bar = self._scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    def clear_draft(self) -> None:
        if self._draft_row is None:
            return
        self._draft_row.setParent(None)
        self._draft_row.deleteLater()
        self._draft_row = None
        self._draft_bubble = None

    def clear(self) -> None:
        self.clear_draft()
        while self._messages_layout.count() > 1:
            item = self._messages_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _build_row(self, role: str, bubble: MessageBubble) -> QWidget:
        row = QWidget()
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(4, 0, 4, 0)

        if role.strip().lower() == "user":
            row_layout.addStretch(1)
            row_layout.addWidget(bubble, alignment=Qt.AlignRight)
        else:
            row_layout.addWidget(bubble, alignment=Qt.AlignLeft)
            row_layout.addStretch(1)
        return row
