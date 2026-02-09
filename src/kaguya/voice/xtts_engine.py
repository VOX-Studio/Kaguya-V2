"""XTTS v2 voice engine implementation."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

import numpy as np

from kaguya.voice.engine_base import VoiceEngine

LOGGER = logging.getLogger(__name__)

DEFAULT_XTTS_MODEL = "tts_models/multilingual/multi-dataset/xtts_v2"
DEFAULT_STYLE_ORDER = ("neutral", "happy", "teasing", "serious", "annoyed")


class XTTSEngine(VoiceEngine):
    """Coqui XTTS v2 wrapper for French speech synthesis."""

    supports_streaming = False

    def __init__(
        self,
        *,
        language: str = "fr",
        model_name: str = DEFAULT_XTTS_MODEL,
        style_speaker_wavs: dict[str, str] | None = None,
        default_speaker_wav: str | None = None,
        device: str | None = None,
    ) -> None:
        self.language = language
        self.model_name = model_name
        self.device = device or os.environ.get("KAGUYA_XTTS_DEVICE", "").strip() or None

        resolved_styles = style_speaker_wavs or _discover_style_mapping()
        self._style_speaker_wavs = {
            key.strip().lower(): value for key, value in resolved_styles.items()
        }
        self._default_speaker_wav = default_speaker_wav or self._style_speaker_wavs.get(
            "neutral"
        )

        self._loaded = False
        self._tts_model: Any | None = None
        self._sample_rate = 24000

    def load(self) -> None:
        if self._loaded:
            return

        try:
            from TTS.api import TTS  # type: ignore[import-not-found]
        except Exception as exc:  # pragma: no cover - host dependency issue
            raise RuntimeError(
                "Coqui TTS is not installed. Run: pip install -e \".[voice]\""
            ) from exc

        LOGGER.info("Loading XTTS model: %s", self.model_name)
        model = TTS(model_name=self.model_name)
        if self.device:
            model = model.to(self.device)
            LOGGER.info("XTTS moved to device: %s", self.device)

        self._tts_model = model
        self._sample_rate = _resolve_model_sample_rate(model)
        self._loaded = True
        LOGGER.info("XTTS ready (sample_rate=%s)", self._sample_rate)

    def synthesize(self, text: str, style: str, intensity: float) -> tuple[np.ndarray, int]:
        self.load()
        assert self._tts_model is not None

        speaker_wav = self._resolve_speaker(style)
        if not speaker_wav:
            raise RuntimeError(
                "No speaker wav configured for XTTS. "
                "Set KAGUYA_XTTS_SPEAKER_DIR or pass style_speaker_wavs/default_speaker_wav."
            )

        LOGGER.info("XTTS synth: style=%s speaker=%s", style, speaker_wav)
        raw_audio = self._tts_model.tts(
            text=text,
            speaker_wav=speaker_wav,
            language=self.language,
        )

        audio = np.asarray(raw_audio, dtype=np.float32)
        if audio.ndim > 1:
            audio = audio.reshape(-1)
        gain = _intensity_to_gain(intensity)
        audio = np.clip(audio * gain, -1.0, 1.0).astype(np.float32, copy=False)
        return audio, int(self._sample_rate)

    def _resolve_speaker(self, style: str) -> str | None:
        style_key = style.strip().lower()
        candidate = self._style_speaker_wavs.get(style_key)
        if candidate and Path(candidate).exists():
            return candidate

        neutral = self._style_speaker_wavs.get("neutral")
        if neutral and Path(neutral).exists():
            return neutral

        if self._default_speaker_wav and Path(self._default_speaker_wav).exists():
            return self._default_speaker_wav

        for style_name in DEFAULT_STYLE_ORDER:
            fallback = self._style_speaker_wavs.get(style_name)
            if fallback and Path(fallback).exists():
                return fallback
        return None


def _intensity_to_gain(intensity: float) -> float:
    safe_intensity = max(0.0, min(1.0, float(intensity)))
    return 0.7 + (safe_intensity * 0.8)


def _resolve_model_sample_rate(model: Any) -> int:
    synthesizer = getattr(model, "synthesizer", None)
    if synthesizer is None:
        return 24000
    sr = getattr(synthesizer, "output_sample_rate", None)
    if isinstance(sr, int) and sr > 0:
        return sr
    return 24000


def _discover_style_mapping() -> dict[str, str]:
    base_dir = Path(os.environ.get("KAGUYA_XTTS_SPEAKER_DIR", "voices/xtts"))
    mapping: dict[str, str] = {}
    for style_name in DEFAULT_STYLE_ORDER:
        candidate = base_dir / f"{style_name}.wav"
        if candidate.exists():
            mapping[style_name] = str(candidate)
    return mapping
