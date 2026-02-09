"""Experimental StyleTTS2 engine placeholder."""

from __future__ import annotations

import numpy as np

from kaguya.voice.engine_base import VoiceEngine


class StyleTTS2Engine(VoiceEngine):
    """Future integration point for StyleTTS2."""

    supports_streaming = False

    def load(self) -> None:
        raise RuntimeError(
            "StyleTTS2 is experimental and not wired in this build yet."
        )

    def synthesize(self, text: str, style: str, intensity: float) -> tuple[np.ndarray, int]:
        raise NotImplementedError(
            "StyleTTS2 synthesis is not implemented yet."
        )
