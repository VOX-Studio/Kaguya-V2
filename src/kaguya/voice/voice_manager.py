"""High-level orchestration around voice engines and playback."""

from __future__ import annotations

import logging
from threading import RLock

import numpy as np

from kaguya.audio.player import AudioPlayer
from kaguya.voice.engine_base import VoiceEngine
from kaguya.voice.text_normalizer_fr import normalize
from kaguya.voice.xtts_engine import XTTSEngine

LOGGER = logging.getLogger(__name__)

DEFAULT_STYLE = "neutral"
DEFAULT_INTENSITY = 0.7


class VoiceManager:
    """Stateful voice controller used by the UI layer."""

    def __init__(
        self,
        *,
        engine: VoiceEngine | None = None,
        player: AudioPlayer | None = None,
        normalizer_mode: str = "readable",
    ) -> None:
        self._engine = engine or XTTSEngine()
        self._player = player or AudioPlayer()
        self._normalizer_mode = normalizer_mode
        self._style = DEFAULT_STYLE
        self._intensity = DEFAULT_INTENSITY
        self._lock = RLock()
        self._synthesis_lock = RLock()
        self._loaded = False

    @property
    def style(self) -> str:
        with self._lock:
            return self._style

    @property
    def intensity(self) -> float:
        with self._lock:
            return self._intensity

    @property
    def engine_name(self) -> str:
        return self._engine.__class__.__name__

    def set_style(self, style: str) -> None:
        with self._lock:
            self._style = style.strip().lower() or DEFAULT_STYLE

    def set_intensity(self, intensity: float) -> None:
        safe = max(0.0, min(1.0, float(intensity)))
        with self._lock:
            self._intensity = safe

    def stop(self) -> None:
        self._player.stop()

    def speak(self, text: str, *, blocking: bool = False) -> tuple[np.ndarray, int]:
        with self._synthesis_lock:
            with self._lock:
                style = self._style
                intensity = self._intensity

            normalized_text = normalize(text, mode=self._normalizer_mode)
            if not normalized_text.strip():
                raise ValueError("Normalized text is empty, cannot synthesize.")

            if not self._loaded:
                self._engine.load()
                self._loaded = True

            audio, sr = self._engine.synthesize(
                normalized_text,
                style=style,
                intensity=intensity,
            )
            self._player.play(audio, sr=sr, blocking=blocking)
            LOGGER.info(
                "Voice played (%s): style=%s intensity=%.2f chars=%s",
                self.engine_name,
                style,
                intensity,
                len(normalized_text),
            )
            return audio, sr
