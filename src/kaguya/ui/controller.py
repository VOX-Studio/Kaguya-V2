"""UI-only controller orchestration."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import subprocess
import sys
import threading
import time

from PySide6.QtCore import QObject, QTimer, Signal

from kaguya.audio.player import AudioPlayer
from kaguya.audio.recorder_stream import AudioInputDevice
from kaguya.audio.synth import sine_wave
from kaguya.brain.quality_mode import QualityModeBrain
from kaguya.commands.command_parser import CommandKind, ParsedCommand, parse_command
from kaguya.memory.inventory import render_inventory, render_search_results
from kaguya.memory.store import MemoryStore
from kaguya.runtime.loop import (
    INPUT_MODE_PTT,
    INPUT_MODE_VAD_AUTO,
    RuntimeCallbacks,
    RuntimeLoop,
)
from kaguya.ui.models import AppState, ChatMessage
from kaguya.voice.voice_manager import VoiceManager

VALID_MODES = {"realtime", "quality"}
VALID_INPUT_MODES = {INPUT_MODE_VAD_AUTO, INPUT_MODE_PTT}
TEST_TONE_FREQ = 440.0
TEST_TONE_DURATION = 2.0
TEST_TONE_SR = 24000
VOICE_STYLES = ("neutral", "happy", "teasing", "serious", "annoyed")
VOICE_TEST_TEXT = (
    "Salut, je suis Kaguya. "
    "Ceci est un test de voix en francais, style anime."
)
REPO_ROOT = Path(__file__).resolve().parents[3]

RUNTIME_TO_STATUS = {
    "idle": "listening",
    "listening": "listening",
    "recording_vad": "listening",
    "recording_ptt": "listening",
    "thinking": "thinking",
    "speaking": "speaking",
    "listening_interrupt": "listening_interrupt",
}


class UIController(QObject):
    """Controller that owns UI state and emits events for the view layer."""

    message_added = Signal(object)  # ChatMessage
    state_changed = Signal(object)  # AppState
    log_added = Signal(str)
    draft_changed = Signal(str)
    mic_level_changed = Signal(float)
    input_devices_changed = Signal(object)  # tuple[AudioInputDevice, ...]

    _runtime_partial_signal = Signal(str)
    _runtime_final_signal = Signal(str)
    _runtime_level_signal = Signal(float)
    _runtime_state_signal = Signal(str)
    _runtime_error_signal = Signal(str)
    _runtime_barge_in_signal = Signal()
    _quality_result_signal = Signal(str)
    _quality_progress_signal = Signal(str)
    _quality_error_signal = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self._state = AppState()
        self._messages: list[ChatMessage] = []
        self._input_devices: tuple[AudioInputDevice, ...] = ()
        self._draft_text = ""
        self._suppress_next_listening_state = False

        self._audio_player = AudioPlayer()
        self._voice_manager = VoiceManager(player=self._audio_player)
        self._memory_store: MemoryStore | None = None
        self._memory_error: str | None = None
        self._quality_mode: QualityModeBrain | None = None
        self._runtime_loop = RuntimeLoop(
            callbacks=RuntimeCallbacks(
                on_partial=self._runtime_partial_signal.emit,
                on_final=self._runtime_final_signal.emit,
                on_level=self._runtime_level_signal.emit,
                on_state=self._runtime_state_signal.emit,
                on_error=self._runtime_error_signal.emit,
                on_barge_in=self._runtime_barge_in_signal.emit,
                is_speaking=self._audio_player.is_playing,
            )
        )
        self._state.voice_style = self._voice_manager.style
        self._state.voice_intensity = self._voice_manager.intensity
        self._state.input_mode = self._runtime_loop.mode

        self._voice_thread: threading.Thread | None = None
        self._bench_thread: threading.Thread | None = None
        self._calibration_thread: threading.Thread | None = None
        self._quality_thread: threading.Thread | None = None

        self._runtime_partial_signal.connect(self._handle_runtime_partial)
        self._runtime_final_signal.connect(self._handle_runtime_final)
        self._runtime_level_signal.connect(self._handle_runtime_level)
        self._runtime_state_signal.connect(self._handle_runtime_state)
        self._runtime_error_signal.connect(self._handle_runtime_error)
        self._runtime_barge_in_signal.connect(self._handle_runtime_barge_in)
        self._quality_result_signal.connect(self._handle_quality_result)
        self._quality_progress_signal.connect(self._handle_quality_progress)
        self._quality_error_signal.connect(self._handle_quality_error)

        self._setup_memory_store()
        self.refresh_input_devices(initial=True)

    @property
    def state(self) -> AppState:
        return self._state

    @property
    def messages(self) -> list[ChatMessage]:
        return list(self._messages)

    @property
    def voice_styles(self) -> tuple[str, ...]:
        return VOICE_STYLES

    @property
    def input_devices(self) -> tuple[AudioInputDevice, ...]:
        return self._input_devices

    def _publish_state(self) -> None:
        self.state_changed.emit(replace(self._state))

    def _append_message(self, message: ChatMessage) -> None:
        self._messages.append(message)
        self.message_added.emit(message)

    def _set_status(self, status: str) -> None:
        normalized = status.strip().lower()
        if normalized == self._state.status:
            return
        self._state.status = normalized
        self._publish_state()

    def _set_draft(self, text: str) -> None:
        if text == self._draft_text:
            return
        self._draft_text = text
        self.draft_changed.emit(text)

    def start(self) -> None:
        if self._state.running:
            return
        if self._memory_error:
            self.log_added.emit(f"Memory unavailable: {self._memory_error}")
        self._state.running = True
        self._publish_state()
        if not self._state.muted_mic:
            try:
                self._runtime_loop.start()
                self.log_added.emit("Microphone runtime started")
            except Exception as exc:
                self._state.running = False
                self._publish_state()
                self.log_added.emit(
                    f"Microphone runtime failed: {exc.__class__.__name__}: {exc}"
                )
                return
        self._set_status("listening")
        self.log_added.emit("Start pressed")

    def stop(self) -> None:
        if not self._state.running:
            self.stop_audio()
            self._set_draft("")
            self._set_status("listening")
            return

        self._state.running = False
        self._publish_state()
        try:
            self._runtime_loop.stop()
        except Exception as exc:
            self.log_added.emit(
                f"Microphone runtime stop failed: {exc.__class__.__name__}: {exc}"
            )
        self.stop_audio()
        self._set_draft("")
        self._set_status("listening")
        self.log_added.emit("Stop pressed")

    def shutdown(self) -> None:
        self.stop()
        try:
            self._runtime_loop.shutdown()
        except Exception as exc:
            self.log_added.emit(
                f"Runtime shutdown failed: {exc.__class__.__name__}: {exc}"
            )

    def set_mode(self, mode: str) -> None:
        normalized = mode.strip().lower()
        if normalized not in VALID_MODES:
            self.log_added.emit(f"Ignored unknown mode: {mode}")
            return
        self._state.mode = normalized
        self._publish_state()
        self.log_added.emit(f"Mode set to {normalized}")

    def set_input_mode(self, mode: str) -> None:
        normalized = mode.strip().lower()
        if normalized not in VALID_INPUT_MODES:
            self.log_added.emit(f"Ignored unknown input mode: {mode}")
            return

        self._runtime_loop.set_mode(normalized)
        self._state.input_mode = normalized
        self._publish_state()
        self.log_added.emit(f"Input mode set to {normalized}")

    def set_input_device(self, device_index: int | None) -> None:
        normalized = None if device_index is None or device_index < 0 else int(device_index)
        try:
            self._runtime_loop.set_input_device(normalized)
        except Exception as exc:
            self.log_added.emit(
                f"Unable to set input device: {exc.__class__.__name__}: {exc}"
            )
            return
        self._state.input_device_index = normalized
        self._publish_state()
        label = "default" if normalized is None else f"#{normalized}"
        self.log_added.emit(f"Input device set to {label}")

    def refresh_input_devices(self, *, initial: bool = False) -> None:
        devices = tuple(self._runtime_loop.list_input_devices())
        self._input_devices = devices
        self.input_devices_changed.emit(devices)

        selected = self._state.input_device_index
        indices = {device.index for device in devices}
        if selected not in indices:
            preferred = next((d.index for d in devices if d.is_default), None)
            if preferred is None and devices:
                preferred = devices[0].index
            selected = preferred
        self._state.input_device_index = selected
        self._publish_state()

        if selected is not None:
            self._runtime_loop.set_input_device(selected)
        if not initial:
            self.log_added.emit(f"Detected {len(devices)} input device(s)")

    def calibrate_vad(self) -> None:
        if self._calibration_thread and self._calibration_thread.is_alive():
            self.log_added.emit("VAD calibration already running")
            return

        worker = threading.Thread(
            target=self._calibrate_vad_worker,
            daemon=True,
            name="vad-calibration-worker",
        )
        self._calibration_thread = worker
        worker.start()

    def ptt_press(self) -> None:
        if self._state.input_mode != INPUT_MODE_PTT:
            return
        self._runtime_loop.ptt_press()

    def ptt_release(self) -> None:
        if self._state.input_mode != INPUT_MODE_PTT:
            return
        self._runtime_loop.ptt_release()

    def toggle_mic_mute(self) -> None:
        self._state.muted_mic = not self._state.muted_mic
        self._publish_state()
        value = "ON" if self._state.muted_mic else "OFF"
        self.log_added.emit(f"Mute mic: {value}")
        if self._state.muted_mic:
            self._runtime_loop.stop()
            self._set_draft("")
            return
        if self._state.running:
            try:
                self._runtime_loop.start()
            except Exception as exc:
                self.log_added.emit(
                    f"Unable to re-enable microphone runtime: {exc.__class__.__name__}: {exc}"
                )

    def toggle_tts_mute(self) -> None:
        self._state.muted_tts = not self._state.muted_tts
        self._publish_state()
        value = "ON" if self._state.muted_tts else "OFF"
        self.log_added.emit(f"Mute TTS: {value}")

    def set_voice_style(self, style: str) -> None:
        normalized = style.strip().lower()
        if normalized not in VOICE_STYLES:
            self.log_added.emit(f"Ignored unknown voice style: {style}")
            return
        self._voice_manager.set_style(normalized)
        self._state.voice_style = normalized
        self._publish_state()
        self.log_added.emit(f"Voice style: {normalized}")

    def set_voice_intensity(self, intensity: float) -> None:
        self._voice_manager.set_intensity(intensity)
        self._state.voice_intensity = self._voice_manager.intensity
        self._publish_state()

    def test_voice(self) -> None:
        if self._state.muted_tts:
            self.log_added.emit("TTS muted: voice test skipped")
            return
        self._speak_async(VOICE_TEST_TEXT, source="test")

    def run_voice_bench(self) -> None:
        if self._bench_thread and self._bench_thread.is_alive():
            self.log_added.emit("Voice bench already running")
            return

        selected_style = self._state.voice_style
        self.log_added.emit(f"Voice bench started (style={selected_style})")
        worker = threading.Thread(
            target=self._run_voice_bench_worker,
            args=(selected_style,),
            daemon=True,
            name="voice-bench-worker",
        )
        self._bench_thread = worker
        worker.start()

    def play_test_tone(self) -> None:
        """Play a deterministic 2-second tone for audio path validation."""
        tone = sine_wave(
            freq=TEST_TONE_FREQ,
            duration=TEST_TONE_DURATION,
            sr=TEST_TONE_SR,
        )
        try:
            self._audio_player.play(tone, sr=TEST_TONE_SR, blocking=False)
        except Exception as exc:
            self.log_added.emit(f"Audio play failed: {exc.__class__.__name__}: {exc}")
            self._set_status("listening")
            return

        self._runtime_loop.notify_speaking_started()
        self.log_added.emit("Playing test tone (2.0s @ 24kHz)")
        self._set_status("speaking")
        QTimer.singleShot(int(TEST_TONE_DURATION * 1000) + 100, self._sync_audio_status)

    def stop_audio(self) -> None:
        """Stop active playback quickly."""
        was_playing = self._audio_player.is_playing()
        self._voice_manager.stop()
        if was_playing:
            self._runtime_loop.notify_speaking_stopped()
            self.log_added.emit("Audio stopped")
        if self._state.status == "speaking":
            self._set_status("listening")

    def submit_user_text(self, text: str) -> None:
        """Ingest keyboard text and emit user + placeholder assistant messages."""
        clean_text = text.strip()
        if not clean_text:
            return

        self._append_message(ChatMessage(role="user", text=clean_text))
        self.log_added.emit(f"User sent {len(clean_text)} chars")
        self._set_status("thinking")

        command = parse_command(clean_text)
        if command is not None:
            self._execute_user_command(command)
            return

        if self._state.mode == "quality":
            self._run_quality_mode(clean_text)
            return

        QTimer.singleShot(200, lambda: self._send_placeholder_reply(clean_text))

    def _send_placeholder_reply(self, user_text: str) -> None:
        mode_label = self._state.mode
        reply = f"(placeholder) J'ai recu: {user_text} [{mode_label}]"
        self._append_message(ChatMessage(role="assistant", text=reply))
        self.log_added.emit("Assistant placeholder reply sent")
        if self._state.muted_tts:
            QTimer.singleShot(160, lambda: self._set_status("listening"))
            return
        self._speak_async(reply, source="assistant")

    def _sync_audio_status(self) -> None:
        if not self._audio_player.is_playing() and self._state.status == "speaking":
            self._runtime_loop.notify_speaking_stopped()
            self._set_status("listening")

    def _speak_async(self, text: str, source: str) -> None:
        if self._voice_thread and self._voice_thread.is_alive():
            self.log_added.emit("Voice worker busy, skipping new request")
            return

        self._set_status("thinking")
        worker = threading.Thread(
            target=self._speak_worker,
            args=(text, source),
            daemon=True,
            name="voice-worker",
        )
        self._voice_thread = worker
        worker.start()

    def _speak_worker(self, text: str, source: str) -> None:
        try:
            self._voice_manager.speak(text, blocking=False)
            self._runtime_loop.notify_speaking_started()
            self.log_added.emit(f"Voice synthesis started ({source})")
            self._set_status("speaking")
        except Exception as exc:
            self.log_added.emit(f"Voice synthesis failed: {exc.__class__.__name__}: {exc}")
            self._set_status("listening")
            return

        while self._audio_player.is_playing():
            time.sleep(0.05)
        self._runtime_loop.notify_speaking_stopped()
        if self._state.status in {"speaking", "thinking"}:
            self._set_status("listening")

    def _run_voice_bench_worker(self, style: str) -> None:
        bench_script = REPO_ROOT / "voice_bench" / "run_bench.py"
        command = [
            sys.executable,
            str(bench_script),
            "--engine",
            "xtts",
            "--styles",
            style,
        ]
        result = subprocess.run(
            command,
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            tail = (result.stderr or result.stdout).strip().splitlines()
            hint = tail[-1] if tail else "unknown error"
            self.log_added.emit(f"Voice bench failed: {hint}")
            return
        self.log_added.emit("Voice bench completed")

    def _calibrate_vad_worker(self) -> None:
        was_running = self._runtime_loop.is_running()
        try:
            self.log_added.emit("VAD calibration started (1.2s ambient capture)")
            if was_running:
                self._runtime_loop.stop()
            self._runtime_loop.calibrate_vad(duration_s=1.2)
            self.log_added.emit("VAD calibration completed")
        except Exception as exc:
            self.log_added.emit(f"VAD calibration failed: {exc.__class__.__name__}: {exc}")
        finally:
            if was_running and self._state.running and not self._state.muted_mic:
                try:
                    self._runtime_loop.start()
                except Exception as exc:
                    self.log_added.emit(
                        f"Runtime restart failed after calibration: {exc.__class__.__name__}: {exc}"
                    )

    def _handle_runtime_partial(self, text: str) -> None:
        if self._state.muted_mic:
            self._set_draft("")
            return
        clean = text.strip()
        if not clean:
            self._set_draft("")
            return
        self._set_draft(f"(draft) {clean}")

    def _handle_runtime_final(self, text: str) -> None:
        clean = text.strip()
        self._set_draft("")
        if not clean:
            return
        if self._state.muted_mic:
            return
        self.log_added.emit(f"Final transcript: {clean}")
        self._suppress_next_listening_state = True
        self.submit_user_text(clean)

    def _handle_runtime_level(self, level: float) -> None:
        clamped = max(0.0, min(1.0, float(level)))
        self._state.mic_level = clamped
        self.mic_level_changed.emit(clamped)

    def _handle_runtime_state(self, state: str) -> None:
        normalized = state.strip().lower()
        if not normalized:
            return

        self._state.runtime_state = normalized
        mapped_status = RUNTIME_TO_STATUS.get(normalized)

        if normalized == "listening" and self._suppress_next_listening_state:
            self._suppress_next_listening_state = False
            self._publish_state()
            return

        if mapped_status is not None:
            self._state.status = mapped_status
        self._publish_state()

    def _handle_runtime_error(self, error: str) -> None:
        self.log_added.emit(error)

    def _handle_runtime_barge_in(self) -> None:
        self._voice_manager.stop()
        self.log_added.emit("Barge-in detected: audio interrupted")
        self._set_status("listening_interrupt")

    def _setup_memory_store(self) -> None:
        try:
            store = MemoryStore()
            store.ensure_schema()
            self._memory_store = store
            self._quality_mode = QualityModeBrain(memory_store=store)
            self._memory_error = None
        except Exception as exc:
            self._memory_store = None
            self._quality_mode = None
            self._memory_error = f"{exc.__class__.__name__}: {exc}"

    def _run_quality_mode(self, user_text: str) -> None:
        if self._quality_mode is None:
            self._send_placeholder_reply(user_text)
            return

        if self._quality_thread and self._quality_thread.is_alive():
            self.log_added.emit("Quality worker busy, skipping new request")
            self._append_message(
                ChatMessage(
                    role="assistant",
                    text="Je traite deja une demande en mode quality, attends un instant.",
                )
            )
            if self._state.muted_tts:
                self._set_status("listening")
            return

        worker = threading.Thread(
            target=self._quality_worker,
            args=(user_text,),
            daemon=True,
            name="quality-worker",
        )
        self._quality_thread = worker
        worker.start()

    def _quality_worker(self, user_text: str) -> None:
        if self._quality_mode is None:
            self._quality_error_signal.emit("Mode quality indisponible.")
            return
        try:
            response = self._quality_mode.respond(
                user_text,
                progress=self._quality_progress_signal.emit,
            )
        except Exception as exc:  # pragma: no cover - defensive fallback
            self._quality_error_signal.emit(
                f"Mode quality failed: {exc.__class__.__name__}: {exc}"
            )
            return
        self._quality_result_signal.emit(response)

    def _handle_quality_progress(self, step: str) -> None:
        self._set_status("thinking")
        self.log_added.emit(f"Quality progress: {step}")
        self._append_message(ChatMessage(role="assistant", text=step))

    def _handle_quality_result(self, response: str) -> None:
        self._append_message(ChatMessage(role="assistant", text=response))
        self.log_added.emit("Quality response ready")
        if self._state.muted_tts:
            self._set_status("listening")
            return
        self._speak_async(response, source="quality")

    def _handle_quality_error(self, error: str) -> None:
        self.log_added.emit(error)
        self._append_message(ChatMessage(role="assistant", text=error))
        self._set_status("listening")

    def _execute_user_command(self, command: ParsedCommand) -> None:
        response = self._build_command_response(command)
        self._append_message(ChatMessage(role="assistant", text=response))
        self.log_added.emit(f"Command handled: {command.kind.value}")
        if self._state.muted_tts:
            self._set_status("listening")
            return
        self._speak_async(response, source=f"command:{command.kind.value}")

    def _build_command_response(self, command: ParsedCommand) -> str:
        if self._memory_store is None:
            if self._memory_error:
                return f"Memoire indisponible: {self._memory_error}"
            return "Memoire indisponible."

        if command.kind == CommandKind.INVENTORY:
            return render_inventory(self._memory_store, limit_per_table=6)

        if command.kind == CommandKind.SEARCH:
            return render_search_results(self._memory_store, command.argument, limit=10)

        return "Commande non reconnue."
