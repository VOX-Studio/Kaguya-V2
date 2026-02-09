"""Runtime state machine for microphone and speech orchestration."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class RuntimeState(str, Enum):
    IDLE = "idle"
    LISTENING = "listening"
    RECORDING_VAD = "recording_vad"
    RECORDING_PTT = "recording_ptt"
    THINKING = "thinking"
    SPEAKING = "speaking"
    LISTENING_INTERRUPT = "listening_interrupt"


class RuntimeEvent(str, Enum):
    START = "start"
    STOP = "stop"
    VAD_SPEECH_START = "vad_speech_start"
    VAD_SPEECH_END = "vad_speech_end"
    PTT_PRESS = "ptt_press"
    PTT_RELEASE = "ptt_release"
    STT_BEGIN = "stt_begin"
    STT_DONE = "stt_done"
    SPEAK_BEGIN = "speak_begin"
    SPEAK_END = "speak_end"
    BARGE_IN = "barge_in"


@dataclass(slots=True)
class RuntimeStateMachine:
    """Explicit transitions for runtime loop lifecycle."""

    state: RuntimeState = RuntimeState.IDLE

    def apply(self, event: RuntimeEvent) -> RuntimeState:
        """Apply event and return updated state."""
        current = self.state

        if event == RuntimeEvent.STOP:
            self.state = RuntimeState.IDLE
            return self.state

        if current == RuntimeState.IDLE:
            if event == RuntimeEvent.START:
                self.state = RuntimeState.LISTENING
            return self.state

        if current == RuntimeState.LISTENING:
            if event == RuntimeEvent.VAD_SPEECH_START:
                self.state = RuntimeState.RECORDING_VAD
            elif event == RuntimeEvent.PTT_PRESS:
                self.state = RuntimeState.RECORDING_PTT
            elif event == RuntimeEvent.SPEAK_BEGIN:
                self.state = RuntimeState.SPEAKING
            return self.state

        if current == RuntimeState.RECORDING_VAD:
            if event == RuntimeEvent.VAD_SPEECH_END:
                self.state = RuntimeState.THINKING
            elif event == RuntimeEvent.BARGE_IN:
                self.state = RuntimeState.LISTENING_INTERRUPT
            return self.state

        if current == RuntimeState.RECORDING_PTT:
            if event == RuntimeEvent.PTT_RELEASE:
                self.state = RuntimeState.THINKING
            elif event == RuntimeEvent.BARGE_IN:
                self.state = RuntimeState.LISTENING_INTERRUPT
            return self.state

        if current == RuntimeState.THINKING:
            if event == RuntimeEvent.STT_DONE:
                self.state = RuntimeState.LISTENING
            elif event == RuntimeEvent.SPEAK_BEGIN:
                self.state = RuntimeState.SPEAKING
            return self.state

        if current == RuntimeState.SPEAKING:
            if event == RuntimeEvent.SPEAK_END:
                self.state = RuntimeState.LISTENING
            elif event == RuntimeEvent.BARGE_IN:
                self.state = RuntimeState.LISTENING_INTERRUPT
            return self.state

        if current == RuntimeState.LISTENING_INTERRUPT:
            if event == RuntimeEvent.VAD_SPEECH_START:
                self.state = RuntimeState.RECORDING_VAD
            elif event == RuntimeEvent.PTT_PRESS:
                self.state = RuntimeState.RECORDING_PTT
            elif event in {RuntimeEvent.STT_DONE, RuntimeEvent.SPEAK_END}:
                self.state = RuntimeState.LISTENING
            return self.state

        return self.state
