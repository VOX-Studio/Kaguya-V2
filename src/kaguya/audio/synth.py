"""Simple audio synthesis helpers."""

from __future__ import annotations

import numpy as np


def sine_wave(freq: float = 440.0, duration: float = 2.0, sr: int = 24000) -> np.ndarray:
    """Generate a mono sine wave in float32, normalized in [-1.0, 1.0]."""
    if sr <= 0:
        raise ValueError("sr must be > 0")
    if duration <= 0:
        raise ValueError("duration must be > 0")
    if freq <= 0:
        raise ValueError("freq must be > 0")

    frames = int(duration * sr)
    if frames <= 0:
        raise ValueError("duration and sr produce empty waveform")

    timeline = np.arange(frames, dtype=np.float32) / float(sr)
    waveform = np.sin(2.0 * np.pi * np.float32(freq) * timeline).astype(np.float32)
    return np.clip(waveform, -1.0, 1.0).astype(np.float32, copy=False)
