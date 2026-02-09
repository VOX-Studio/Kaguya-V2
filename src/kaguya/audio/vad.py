"""Energy-based VAD implementation for realtime microphone control."""

from __future__ import annotations

from dataclasses import dataclass
from collections import deque
import math

import numpy as np


@dataclass(slots=True)
class VADDecision:
    """Per-frame VAD decision."""

    energy: float
    is_speech: bool
    speech_started: bool
    speech_ended: bool


def frame_rms(frame: np.ndarray) -> float:
    """Compute RMS energy for a float32 mono frame."""
    if frame.size == 0:
        return 0.0
    data = np.asarray(frame, dtype=np.float32)
    return float(np.sqrt(np.mean(np.square(data))))


class EnergyVAD:
    """Simple but robust VAD based on RMS thresholds and hangover."""

    def __init__(
        self,
        *,
        sample_rate: int = 16000,
        frame_duration_s: float = 0.03,
        start_threshold: float = 0.03,
        end_threshold: float = 0.015,
        min_speech_ms: int = 120,
        min_silence_ms: int = 420,
        pre_roll_frames: int = 8,
    ) -> None:
        self.sample_rate = int(sample_rate)
        self.frame_duration_s = float(frame_duration_s)
        self.start_threshold = float(start_threshold)
        self.end_threshold = float(end_threshold)
        self.min_speech_frames = max(
            1, int(math.ceil((min_speech_ms / 1000.0) / self.frame_duration_s))
        )
        self.min_silence_frames = max(
            1, int(math.ceil((min_silence_ms / 1000.0) / self.frame_duration_s))
        )
        self.pre_roll_frames = max(0, int(pre_roll_frames))

        self._speech = False
        self._speech_count = 0
        self._silence_count = 0
        self._history: deque[np.ndarray] = deque(maxlen=self.pre_roll_frames)

    @property
    def in_speech(self) -> bool:
        return self._speech

    def reset(self) -> None:
        self._speech = False
        self._speech_count = 0
        self._silence_count = 0
        self._history.clear()

    def get_pre_roll(self) -> list[np.ndarray]:
        return [frame.copy() for frame in self._history]

    def calibrate(self, noise_frames: list[np.ndarray]) -> None:
        """Calibrate thresholds from ambient noise frames."""
        if not noise_frames:
            return
        energies = [frame_rms(frame) for frame in noise_frames if frame.size > 0]
        if not energies:
            return
        baseline = float(np.median(np.asarray(energies, dtype=np.float32)))
        self.end_threshold = max(0.003, baseline * 2.5)
        self.start_threshold = max(self.end_threshold * 1.5, baseline * 4.0)

    def process(self, frame: np.ndarray) -> VADDecision:
        energy = frame_rms(frame)
        self._history.append(np.asarray(frame, dtype=np.float32).copy())

        speech_started = False
        speech_ended = False

        if not self._speech:
            if energy >= self.start_threshold:
                self._speech_count += 1
                if self._speech_count >= self.min_speech_frames:
                    self._speech = True
                    speech_started = True
                    self._silence_count = 0
            else:
                self._speech_count = 0
        else:
            if energy <= self.end_threshold:
                self._silence_count += 1
                if self._silence_count >= self.min_silence_frames:
                    self._speech = False
                    speech_ended = True
                    self._speech_count = 0
                    self._silence_count = 0
            else:
                self._silence_count = 0

        return VADDecision(
            energy=energy,
            is_speech=self._speech,
            speech_started=speech_started,
            speech_ended=speech_ended,
        )
