"""Base abstractions for voice synthesis engines."""

from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np


class VoiceEngine(ABC):
    """Common interface for pluggable voice synthesis engines."""

    supports_streaming: bool = False

    @abstractmethod
    def load(self) -> None:
        """Load heavy model resources."""

    @abstractmethod
    def synthesize(self, text: str, style: str, intensity: float) -> tuple[np.ndarray, int]:
        """Generate mono float32 PCM and return `(audio, sample_rate)`."""
