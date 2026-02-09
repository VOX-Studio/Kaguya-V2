"""Tests for voice manager orchestration."""

from __future__ import annotations

import numpy as np

from kaguya.voice.voice_manager import VoiceManager
from kaguya.voice.engine_base import VoiceEngine


class _FakeEngine(VoiceEngine):
    supports_streaming = False

    def __init__(self) -> None:
        self.loaded = False
        self.calls: list[tuple[str, str, float]] = []

    def load(self) -> None:
        self.loaded = True

    def synthesize(self, text: str, style: str, intensity: float) -> tuple[np.ndarray, int]:
        self.calls.append((text, style, intensity))
        return np.ones(4800, dtype=np.float32), 24000


class _FakePlayer:
    def __init__(self) -> None:
        self.calls: list[tuple[np.ndarray, int, bool]] = []
        self.stopped = False

    def play(self, audio: np.ndarray, sr: int, blocking: bool = False) -> None:
        self.calls.append((audio, sr, blocking))

    def stop(self) -> None:
        self.stopped = True


def test_voice_manager_normalizes_and_plays() -> None:
    engine = _FakeEngine()
    player = _FakePlayer()
    manager = VoiceManager(engine=engine, player=player)  # type: ignore[arg-type]

    manager.set_style("happy")
    manager.set_intensity(0.85)
    audio, sr = manager.speak("Je paie 2 €.", blocking=False)

    assert engine.loaded
    assert sr == 24000
    assert audio.dtype == np.float32
    assert engine.calls
    normalized, style, intensity = engine.calls[-1]
    assert normalized == "je paie deux euros."
    assert style == "happy"
    assert intensity == 0.85
    assert len(player.calls) == 1


def test_voice_manager_clamps_intensity_and_stop() -> None:
    engine = _FakeEngine()
    player = _FakePlayer()
    manager = VoiceManager(engine=engine, player=player)  # type: ignore[arg-type]

    manager.set_intensity(9.0)
    assert manager.intensity == 1.0

    manager.stop()
    assert player.stopped
