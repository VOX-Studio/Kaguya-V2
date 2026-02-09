"""Speech-to-text engine abstraction with optional Whisper backends."""

from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import Any

import numpy as np

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class STTConfig:
    """Configuration for STT inference."""

    language: str = "fr"
    model_name: str = "small"
    device: str = "auto"
    compute_type: str = "int8"


class STTEngine:
    """Best-effort STT wrapper used by realtime runtime loop."""

    def __init__(self, config: STTConfig | None = None) -> None:
        self.config = config or STTConfig()
        self._backend: str = "fallback"
        self._model: Any | None = None
        self._loaded = False

    @property
    def backend(self) -> str:
        return self._backend

    def load(self) -> None:
        if self._loaded:
            return

        # Preferred backend: faster-whisper
        try:
            from faster_whisper import WhisperModel  # type: ignore[import-not-found]

            self._model = WhisperModel(
                self.config.model_name,
                device=self.config.device,
                compute_type=self.config.compute_type,
            )
            self._backend = "faster_whisper"
            self._loaded = True
            LOGGER.info("STT backend loaded: faster_whisper (%s)", self.config.model_name)
            return
        except Exception:
            pass

        # Secondary backend: openai-whisper
        try:
            import whisper  # type: ignore[import-not-found]

            self._model = whisper.load_model(self.config.model_name)
            self._backend = "whisper"
            self._loaded = True
            LOGGER.info("STT backend loaded: whisper (%s)", self.config.model_name)
            return
        except Exception:
            pass

        self._backend = "fallback"
        self._model = None
        self._loaded = True
        LOGGER.warning("No STT backend available; using fallback transcript")

    def transcribe(self, audio: np.ndarray, sr: int) -> str:
        self.load()
        prepared = _prepare_audio(audio)
        if prepared.size == 0:
            return ""

        target_audio = _resample_linear(prepared, src_sr=sr, dst_sr=16000)

        if self._backend == "faster_whisper":
            assert self._model is not None
            segments, _info = self._model.transcribe(
                target_audio,
                language=self.config.language,
                beam_size=5,
            )
            text = " ".join(segment.text.strip() for segment in segments).strip()
            return text

        if self._backend == "whisper":
            assert self._model is not None
            result = self._model.transcribe(
                target_audio,
                language=self.config.language,
                task="transcribe",
            )
            return str(result.get("text", "")).strip()

        # Fallback used when no backend is installed.
        duration = float(len(target_audio) / 16000.0)
        if duration < 0.2:
            return ""
        return "(stt indisponible)"

    def transcribe_partial(self, audio: np.ndarray, sr: int) -> str:
        self.load()
        prepared = _prepare_audio(audio)
        if prepared.size == 0:
            return ""

        # Use only the most recent part for low-latency partials.
        tail = prepared[-min(len(prepared), int(sr * 2.0)) :]
        target_audio = _resample_linear(tail, src_sr=sr, dst_sr=16000)

        if self._backend == "faster_whisper":
            assert self._model is not None
            segments, _info = self._model.transcribe(
                target_audio,
                language=self.config.language,
                beam_size=1,
                condition_on_previous_text=False,
            )
            text = " ".join(segment.text.strip() for segment in segments).strip()
            return text

        if self._backend == "whisper":
            assert self._model is not None
            result = self._model.transcribe(
                target_audio,
                language=self.config.language,
                task="transcribe",
                fp16=False,
            )
            return str(result.get("text", "")).strip()

        duration = float(len(target_audio) / 16000.0)
        if duration < 0.4:
            return ""
        return "..."


def _prepare_audio(audio: np.ndarray) -> np.ndarray:
    array = np.asarray(audio, dtype=np.float32)
    if array.ndim == 2:
        array = array.mean(axis=1, dtype=np.float32)
    if array.ndim != 1:
        raise ValueError("Audio must be 1D or 2D")
    if array.size == 0:
        return np.zeros(0, dtype=np.float32)
    return np.ascontiguousarray(np.clip(array, -1.0, 1.0))


def _resample_linear(audio: np.ndarray, *, src_sr: int, dst_sr: int) -> np.ndarray:
    if src_sr <= 0 or dst_sr <= 0:
        raise ValueError("Invalid sample rate")
    if src_sr == dst_sr:
        return np.asarray(audio, dtype=np.float32)
    if audio.size == 0:
        return np.zeros(0, dtype=np.float32)

    duration = float(audio.size) / float(src_sr)
    dst_length = max(1, int(duration * dst_sr))
    src_x = np.linspace(0.0, duration, num=audio.size, endpoint=False, dtype=np.float32)
    dst_x = np.linspace(0.0, duration, num=dst_length, endpoint=False, dtype=np.float32)
    resampled = np.interp(dst_x, src_x, audio).astype(np.float32)
    return np.ascontiguousarray(resampled)
