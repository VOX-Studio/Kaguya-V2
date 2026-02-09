"""Microphone recording stream utilities."""

from __future__ import annotations

from dataclasses import dataclass
import logging
import queue
import threading
from typing import Any

import numpy as np

try:
    import sounddevice as sd
except Exception:  # pragma: no cover - host dependent import
    sd = None

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class AudioInputDevice:
    """Metadata for an audio input device."""

    index: int
    name: str
    max_input_channels: int
    default_samplerate: int
    is_default: bool


def list_input_devices() -> list[AudioInputDevice]:
    """Return available input devices from sounddevice."""
    if sd is None:
        return []

    try:
        default_input = int(sd.default.device[0]) if sd.default.device else -1
    except Exception:  # pragma: no cover - backend dependent
        default_input = -1

    devices: list[AudioInputDevice] = []
    try:
        raw_devices = sd.query_devices()
    except Exception as exc:  # pragma: no cover - backend dependent
        LOGGER.warning("Unable to query audio devices: %s", exc)
        return devices

    for idx, dev in enumerate(raw_devices):
        max_in = int(dev.get("max_input_channels", 0))
        if max_in <= 0:
            continue
        devices.append(
            AudioInputDevice(
                index=idx,
                name=str(dev.get("name", f"Input {idx}")),
                max_input_channels=max_in,
                default_samplerate=int(float(dev.get("default_samplerate", 16000.0))),
                is_default=idx == default_input,
            )
        )
    return devices


class RecorderStream:
    """Thread-safe input stream with frame queue."""

    def __init__(
        self,
        *,
        sample_rate: int = 16000,
        block_duration_s: float = 0.03,
        device: int | None = None,
        queue_size: int = 256,
    ) -> None:
        if sample_rate <= 0:
            raise ValueError("sample_rate must be > 0")
        if block_duration_s <= 0:
            raise ValueError("block_duration_s must be > 0")

        self.sample_rate = int(sample_rate)
        self.block_duration_s = float(block_duration_s)
        self.block_size = max(1, int(self.sample_rate * self.block_duration_s))
        self.device = device

        self._queue: queue.Queue[np.ndarray] = queue.Queue(maxsize=queue_size)
        self._lock = threading.RLock()
        self._stream: Any | None = None
        self._running = False
        self._last_rms = 0.0

    @property
    def last_rms(self) -> float:
        with self._lock:
            return self._last_rms

    def set_device(self, device: int | None) -> None:
        """Set input device; restarts stream if already running."""
        with self._lock:
            needs_restart = self._running
        if needs_restart:
            self.stop()
        self.device = device
        if needs_restart:
            self.start()

    def is_running(self) -> bool:
        with self._lock:
            return self._running

    def start(self) -> None:
        if sd is None:
            raise RuntimeError("sounddevice is not available")

        with self._lock:
            if self._running:
                return

        self._drain_queue()

        def _callback(indata: np.ndarray, _frames: int, _time_info: Any, status: Any) -> None:
            if status:
                LOGGER.debug("Recorder callback status: %s", status)

            mono = indata[:, 0] if indata.ndim == 2 else indata
            frame = np.asarray(mono, dtype=np.float32).copy()
            rms = float(np.sqrt(np.mean(np.square(frame))) if frame.size else 0.0)
            with self._lock:
                self._last_rms = rms

            try:
                self._queue.put_nowait(frame)
            except queue.Full:
                try:
                    self._queue.get_nowait()
                except queue.Empty:
                    pass
                try:
                    self._queue.put_nowait(frame)
                except queue.Full:
                    pass

        stream = sd.InputStream(  # type: ignore[union-attr]
            samplerate=self.sample_rate,
            channels=1,
            dtype="float32",
            blocksize=self.block_size,
            callback=_callback,
            device=self.device,
        )
        stream.start()

        with self._lock:
            self._stream = stream
            self._running = True
        LOGGER.info(
            "Recorder started (sr=%s block=%s device=%s)",
            self.sample_rate,
            self.block_size,
            self.device,
        )

    def stop(self) -> None:
        with self._lock:
            stream = self._stream
            self._stream = None
            self._running = False

        if stream is not None:
            try:
                stream.abort()
            except Exception:
                pass
            try:
                stream.close()
            except Exception:
                pass
        self._drain_queue()
        LOGGER.info("Recorder stopped")

    def read(self, timeout_s: float = 0.1) -> np.ndarray | None:
        """Read one frame from queue."""
        try:
            return self._queue.get(timeout=timeout_s)
        except queue.Empty:
            return None

    def _drain_queue(self) -> None:
        while True:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break
