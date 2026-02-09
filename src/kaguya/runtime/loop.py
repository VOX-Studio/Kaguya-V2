"""Realtime microphone loop with VAD/PTT, partial STT and barge-in."""

from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
import logging
import threading
import time
from typing import Callable

import numpy as np

from kaguya.audio.recorder_stream import AudioInputDevice, RecorderStream, list_input_devices
from kaguya.audio.stt_engine import STTEngine
from kaguya.audio.vad import EnergyVAD, frame_rms
from kaguya.runtime.state_machine import RuntimeEvent, RuntimeStateMachine

LOGGER = logging.getLogger(__name__)

InputMode = str
INPUT_MODE_VAD_AUTO: InputMode = "vad_auto"
INPUT_MODE_PTT: InputMode = "ptt"
_VALID_INPUT_MODES = {INPUT_MODE_VAD_AUTO, INPUT_MODE_PTT}


@dataclass(slots=True)
class RuntimeCallbacks:
    """Callbacks emitted by runtime loop."""

    on_partial: Callable[[str], None] | None = None
    on_final: Callable[[str], None] | None = None
    on_level: Callable[[float], None] | None = None
    on_state: Callable[[str], None] | None = None
    on_error: Callable[[str], None] | None = None
    on_barge_in: Callable[[], None] | None = None
    is_speaking: Callable[[], bool] | None = None


class RuntimeLoop:
    """Background audio loop for live microphone input."""

    def __init__(
        self,
        *,
        recorder: RecorderStream | None = None,
        vad: EnergyVAD | None = None,
        stt: STTEngine | None = None,
        callbacks: RuntimeCallbacks | None = None,
    ) -> None:
        self.recorder = recorder or RecorderStream(sample_rate=16000, block_duration_s=0.03)
        self.vad = vad or EnergyVAD(
            sample_rate=self.recorder.sample_rate,
            frame_duration_s=self.recorder.block_duration_s,
        )
        self.stt = stt or STTEngine()
        self.callbacks = callbacks or RuntimeCallbacks()
        self.state_machine = RuntimeStateMachine()

        self._mode: InputMode = INPUT_MODE_VAD_AUTO
        self._running = False
        self._thread: threading.Thread | None = None
        self._lock = threading.RLock()

        self._ptt_pressed = False
        self._capturing = False
        self._frames: list[np.ndarray] = []
        self._last_partial_ts = 0.0
        self._partial_interval_s = 0.6
        self._min_final_samples = int(self.recorder.sample_rate * 0.2)

        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="stt-runtime")
        self._partial_future: Future[str] | None = None

    @property
    def mode(self) -> InputMode:
        with self._lock:
            return self._mode

    def set_mode(self, mode: InputMode) -> None:
        normalized = mode.strip().lower()
        if normalized not in _VALID_INPUT_MODES:
            raise ValueError(f"Invalid input mode: {mode}")
        with self._lock:
            self._mode = normalized
        self._end_capture_if_needed(finalize=False)

    def list_input_devices(self) -> list[AudioInputDevice]:
        return list_input_devices()

    def set_input_device(self, device_index: int | None) -> None:
        self.recorder.set_device(device_index)

    def calibrate_vad(self, duration_s: float = 1.0) -> None:
        if duration_s <= 0:
            raise ValueError("duration_s must be > 0")

        was_running = self.is_running()
        if not was_running:
            self.recorder.start()

        frames: list[np.ndarray] = []
        deadline = time.monotonic() + duration_s
        while time.monotonic() < deadline:
            frame = self.recorder.read(timeout_s=0.05)
            if frame is not None:
                frames.append(frame)

        self.vad.calibrate(frames)

        if not was_running:
            self.recorder.stop()

    def start(self) -> None:
        with self._lock:
            if self._running:
                return
            self._running = True

        self.vad.reset()
        self._frames.clear()
        self._capturing = False
        self._last_partial_ts = 0.0

        self.recorder.start()
        self._transition(RuntimeEvent.START)

        worker = threading.Thread(target=self._run, daemon=True, name="runtime-loop")
        self._thread = worker
        worker.start()

    def stop(self) -> None:
        with self._lock:
            self._running = False
            self._ptt_pressed = False

        thread = self._thread
        if thread is not None:
            thread.join(timeout=1.0)
            self._thread = None

        self._end_capture_if_needed(finalize=False)
        self.recorder.stop()
        self._transition(RuntimeEvent.STOP)

    def shutdown(self) -> None:
        self.stop()
        self._executor.shutdown(wait=False, cancel_futures=True)

    def is_running(self) -> bool:
        with self._lock:
            return self._running

    def ptt_press(self) -> None:
        with self._lock:
            self._ptt_pressed = True
        if self.mode == INPUT_MODE_PTT and not self._capturing:
            self._start_capture(ptt=True)

    def ptt_release(self) -> None:
        with self._lock:
            self._ptt_pressed = False
        if self.mode == INPUT_MODE_PTT:
            self._end_capture_if_needed(finalize=True)

    def notify_speaking_started(self) -> None:
        self._transition(RuntimeEvent.SPEAK_BEGIN)

    def notify_speaking_stopped(self) -> None:
        self._transition(RuntimeEvent.SPEAK_END)

    def _run(self) -> None:
        while self.is_running():
            frame = self.recorder.read(timeout_s=0.1)
            if frame is None:
                continue

            energy = frame_rms(frame)
            self._emit_level(min(1.0, energy / max(0.0001, self.vad.start_threshold * 2.0)))

            mode = self.mode
            if mode == INPUT_MODE_VAD_AUTO:
                self._handle_vad_frame(frame)
            else:
                self._handle_ptt_frame(frame)

    def _handle_vad_frame(self, frame: np.ndarray) -> None:
        decision = self.vad.process(frame)

        if decision.speech_started:
            if self._is_speaking():
                self._transition(RuntimeEvent.BARGE_IN)
                self._emit_barge_in()
            self._start_capture(ptt=False)
            for history_frame in self.vad.get_pre_roll():
                self._frames.append(history_frame)

        if self._capturing:
            self._frames.append(frame.copy())
            self._maybe_emit_partial()

        if decision.speech_ended:
            self._end_capture_if_needed(finalize=True)

    def _handle_ptt_frame(self, frame: np.ndarray) -> None:
        pressed = False
        with self._lock:
            pressed = self._ptt_pressed

        if pressed and not self._capturing:
            if self._is_speaking():
                self._transition(RuntimeEvent.BARGE_IN)
                self._emit_barge_in()
            self._start_capture(ptt=True)

        if self._capturing and pressed:
            self._frames.append(frame.copy())
            self._maybe_emit_partial()

    def _start_capture(self, *, ptt: bool) -> None:
        self._frames = []
        self._capturing = True
        self._last_partial_ts = 0.0
        self._emit_partial("")
        self._transition(RuntimeEvent.PTT_PRESS if ptt else RuntimeEvent.VAD_SPEECH_START)

    def _end_capture_if_needed(self, *, finalize: bool) -> None:
        if not self._capturing:
            self._emit_partial("")
            return

        captured = np.concatenate(self._frames, axis=0) if self._frames else np.zeros(0, dtype=np.float32)
        self._frames = []
        self._capturing = False
        self._emit_partial("")

        if finalize and captured.size >= self._min_final_samples:
            self._transition(RuntimeEvent.PTT_RELEASE if self.mode == INPUT_MODE_PTT else RuntimeEvent.VAD_SPEECH_END)
            self._submit_final(captured)
        else:
            if self.mode == INPUT_MODE_PTT:
                self._transition(RuntimeEvent.PTT_RELEASE)
            else:
                self._transition(RuntimeEvent.VAD_SPEECH_END)
            self._transition(RuntimeEvent.STT_DONE)

    def _maybe_emit_partial(self) -> None:
        now = time.monotonic()
        if (now - self._last_partial_ts) < self._partial_interval_s:
            return
        if not self._frames:
            return
        if self._partial_future and not self._partial_future.done():
            return

        audio = np.concatenate(self._frames, axis=0)
        if audio.size < int(self.recorder.sample_rate * 0.35):
            return

        self._last_partial_ts = now
        self._partial_future = self._executor.submit(
            self.stt.transcribe_partial,
            audio,
            self.recorder.sample_rate,
        )
        self._partial_future.add_done_callback(self._on_partial_done)

    def _on_partial_done(self, future: Future[str]) -> None:
        try:
            text = future.result().strip()
        except Exception as exc:
            self._emit_error(f"Partial STT failed: {exc}")
            return
        if text:
            self._emit_partial(text)

    def _submit_final(self, audio: np.ndarray) -> None:
        self._transition(RuntimeEvent.STT_BEGIN)
        final_future = self._executor.submit(self.stt.transcribe, audio, self.recorder.sample_rate)
        final_future.add_done_callback(self._on_final_done)

    def _on_final_done(self, future: Future[str]) -> None:
        try:
            text = future.result().strip()
        except Exception as exc:
            self._emit_error(f"Final STT failed: {exc}")
            self._transition(RuntimeEvent.STT_DONE)
            return

        if text:
            self._emit_final(text)
        self._transition(RuntimeEvent.STT_DONE)

    def _is_speaking(self) -> bool:
        callback = self.callbacks.is_speaking
        if callback is None:
            return False
        try:
            return bool(callback())
        except Exception:
            return False

    def _transition(self, event: RuntimeEvent) -> None:
        state = self.state_machine.apply(event)
        callback = self.callbacks.on_state
        if callback:
            callback(state.value)

    def _emit_partial(self, text: str) -> None:
        callback = self.callbacks.on_partial
        if callback:
            callback(text)

    def _emit_final(self, text: str) -> None:
        callback = self.callbacks.on_final
        if callback:
            callback(text)

    def _emit_level(self, level: float) -> None:
        callback = self.callbacks.on_level
        if callback:
            callback(max(0.0, min(1.0, level)))

    def _emit_error(self, error: str) -> None:
        callback = self.callbacks.on_error
        if callback:
            callback(error)

    def _emit_barge_in(self) -> None:
        callback = self.callbacks.on_barge_in
        if callback:
            callback()
