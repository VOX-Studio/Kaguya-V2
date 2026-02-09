"""Audio utilities for Kaguya."""

from __future__ import annotations

from kaguya.audio.player import AudioPlayer
from kaguya.audio.recorder_stream import AudioInputDevice, RecorderStream, list_input_devices
from kaguya.audio.stt_engine import STTConfig, STTEngine
from kaguya.audio.synth import sine_wave
from kaguya.audio.vad import EnergyVAD, VADDecision, frame_rms

__all__ = [
    "AudioInputDevice",
    "AudioPlayer",
    "EnergyVAD",
    "RecorderStream",
    "STTConfig",
    "STTEngine",
    "VADDecision",
    "frame_rms",
    "list_input_devices",
    "sine_wave",
]
