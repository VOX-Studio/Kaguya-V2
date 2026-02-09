"""Thread-safe audio player with instant stop support."""

from __future__ import annotations

import argparse
import logging
import threading
import time
from collections.abc import Sequence
from typing import Any

import numpy as np

from kaguya.audio.synth import sine_wave
from kaguya.logging_setup import configure_logging

try:
    import sounddevice as sd
except Exception:  # pragma: no cover - host-dependent backend import
    sd = None

LOGGER = logging.getLogger(__name__)


class AudioPlayer:
    """Play float32 waveforms and support immediate interrupt (`barge-in`)."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._stream: Any | None = None
        self._audio: np.ndarray | None = None
        self._cursor = 0
        self._playing = False
        self._done_event: threading.Event | None = None

    def play(self, audio: np.ndarray, sr: int, blocking: bool = False) -> None:
        """Play audio samples (`np.float32`) at `sr` Hz."""
        if sr <= 0:
            raise ValueError("sr must be > 0")
        if sd is None:
            raise RuntimeError("sounddevice is not available")

        data = self._normalize_audio(audio)
        channels = int(data.shape[1])
        previous_stream, previous_done = self._detach_stream_for_replace()
        self._close_stream(previous_stream, previous_done)

        done_event = threading.Event()
        stream = sd.OutputStream(  # type: ignore[union-attr]
            samplerate=sr,
            channels=channels,
            dtype="float32",
            callback=self._stream_callback,
            finished_callback=self._stream_finished_callback,
        )

        with self._lock:
            self._audio = data
            self._cursor = 0
            self._done_event = done_event
            self._stream = stream
            self._playing = True

        LOGGER.info("Starting audio playback: %s frames @ %s Hz", data.shape[0], sr)
        try:
            stream.start()
        except Exception as exc:  # pragma: no cover - host audio backend behavior
            LOGGER.exception("Failed to start stream: %s", exc)
            with self._lock:
                self._audio = None
                self._cursor = 0
                self._done_event = None
                self._stream = None
                self._playing = False
            raise

        if blocking:
            done_event.wait()

    def stop(self) -> None:
        """Stop playback immediately."""
        with self._lock:
            stream = self._stream
            done_event = self._done_event
            self._audio = None
            self._cursor = 0
            self._done_event = None
            self._stream = None
            self._playing = False

        self._close_stream(stream, done_event)
        LOGGER.info("Audio stop requested")

    def is_playing(self) -> bool:
        """Return True if a stream is currently active."""
        with self._lock:
            return self._playing

    def _normalize_audio(self, audio: np.ndarray) -> np.ndarray:
        if not isinstance(audio, np.ndarray):
            raise TypeError("audio must be a numpy.ndarray")
        if audio.size == 0:
            raise ValueError("audio cannot be empty")

        array = np.asarray(audio, dtype=np.float32)
        if array.ndim == 1:
            array = array[:, np.newaxis]
        elif array.ndim != 2:
            raise ValueError("audio must be 1D (mono) or 2D (frames, channels)")

        clipped = np.clip(array, -1.0, 1.0).astype(np.float32, copy=False)
        return np.ascontiguousarray(clipped)

    def _detach_stream_for_replace(self) -> tuple[Any | None, threading.Event | None]:
        with self._lock:
            stream = self._stream
            done_event = self._done_event
            self._audio = None
            self._cursor = 0
            self._done_event = None
            self._stream = None
            self._playing = False
            return stream, done_event

    def _close_stream(
        self,
        stream: Any | None,
        done_event: threading.Event | None,
    ) -> None:
        if stream is None:
            if done_event is not None:
                done_event.set()
            return

        try:
            stream.abort()
        except Exception as exc:  # pragma: no cover - backend dependent
            LOGGER.debug("Stream abort failed: %s", exc)
        try:
            stream.close()
        except Exception as exc:  # pragma: no cover - backend dependent
            LOGGER.debug("Stream close failed: %s", exc)

        if done_event is not None:
            done_event.set()

    def _stream_callback(
        self,
        outdata: np.ndarray,
        frames: int,
        _time_info: Any,
        status: Any,
    ) -> None:
        if status:
            LOGGER.warning("Audio callback status: %s", status)

        with self._lock:
            if self._audio is None:
                outdata.fill(0)
                raise sd.CallbackStop()  # type: ignore[union-attr]

            start = self._cursor
            end = start + frames
            chunk = self._audio[start:end]
            copied = int(chunk.shape[0])

            if copied > 0:
                outdata[:copied] = chunk
            if copied < frames:
                outdata[copied:].fill(0)

            self._cursor = start + copied
            should_stop = copied < frames

        if should_stop:
            raise sd.CallbackStop()  # type: ignore[union-attr]

    def _stream_finished_callback(self) -> None:
        done_event: threading.Event | None = None
        with self._lock:
            self._audio = None
            self._cursor = 0
            self._stream = None
            self._playing = False
            done_event = self._done_event
            self._done_event = None

        if done_event is not None:
            done_event.set()

        LOGGER.info("Audio playback finished")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m kaguya.audio.player",
        description="Manual audio player demo",
    )
    parser.add_argument("--freq", type=float, default=440.0)
    parser.add_argument("--duration", type=float, default=2.0)
    parser.add_argument("--sr", type=int, default=24000)
    return parser


def demo_main(argv: Sequence[str] | None = None) -> int:
    """Run a tiny demo tone through the player."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    configure_logging()
    player = AudioPlayer()
    tone = sine_wave(freq=args.freq, duration=args.duration, sr=args.sr)

    LOGGER.info("Playing test tone. Press Ctrl+C to stop.")
    try:
        player.play(tone, sr=args.sr, blocking=False)
    except Exception as exc:
        LOGGER.error("Unable to start playback: %s: %s", exc.__class__.__name__, exc)
        return 1

    try:
        while player.is_playing():
            time.sleep(0.05)
    except KeyboardInterrupt:
        LOGGER.info("Interrupted by user, stopping audio.")
        player.stop()

    return 0


if __name__ == "__main__":
    raise SystemExit(demo_main())
