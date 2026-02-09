"""Unit tests for energy VAD behavior."""

from __future__ import annotations

import numpy as np

from kaguya.audio.vad import EnergyVAD, frame_rms


def _frame(level: float, size: int = 320) -> np.ndarray:
    return np.full((size,), level, dtype=np.float32)


def test_frame_rms_handles_empty_and_non_empty() -> None:
    assert frame_rms(np.zeros(0, dtype=np.float32)) == 0.0
    value = frame_rms(np.asarray([0.0, 0.5, -0.5, 0.0], dtype=np.float32))
    assert 0.35 <= value <= 0.36


def test_vad_detects_speech_start_and_end() -> None:
    vad = EnergyVAD(
        frame_duration_s=0.02,
        start_threshold=0.05,
        end_threshold=0.02,
        min_speech_ms=40,
        min_silence_ms=60,
        pre_roll_frames=4,
    )

    assert not vad.process(_frame(0.0)).speech_started
    assert not vad.process(_frame(0.10)).speech_started

    start_decision = vad.process(_frame(0.10))
    assert start_decision.speech_started
    assert start_decision.is_speech

    assert not vad.process(_frame(0.0)).speech_ended
    assert not vad.process(_frame(0.0)).speech_ended

    end_decision = vad.process(_frame(0.0))
    assert end_decision.speech_ended
    assert not end_decision.is_speech


def test_vad_calibration_updates_thresholds() -> None:
    vad = EnergyVAD(start_threshold=0.03, end_threshold=0.015)
    noise = [_frame(0.002), _frame(0.003), _frame(0.004), _frame(0.0025)]

    vad.calibrate(noise)

    assert vad.end_threshold >= 0.003
    assert vad.start_threshold > vad.end_threshold


def test_vad_pre_roll_keeps_recent_frames() -> None:
    vad = EnergyVAD(pre_roll_frames=3)
    vad.process(_frame(0.01))
    vad.process(_frame(0.02))
    vad.process(_frame(0.03))
    vad.process(_frame(0.04))

    history = vad.get_pre_roll()
    assert len(history) == 3
    means = [float(np.mean(frame)) for frame in history]
    assert np.allclose(means, [0.02, 0.03, 0.04], atol=1e-6)
