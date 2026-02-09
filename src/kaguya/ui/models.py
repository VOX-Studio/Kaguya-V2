"""UI data models."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(slots=True)
class ChatMessage:
    """Single chat message displayed in the UI."""

    role: str
    text: str
    ts: datetime = field(default_factory=datetime.now)
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class AppState:
    """Mutable UI state."""

    status: str = "listening"
    runtime_state: str = "idle"
    mode: str = "realtime"
    input_mode: str = "vad_auto"
    input_device_index: int | None = None
    muted_mic: bool = False
    muted_tts: bool = False
    mic_level: float = 0.0
    running: bool = False
    voice_style: str = "neutral"
    voice_intensity: float = 0.7
