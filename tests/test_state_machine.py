"""Runtime state machine transition tests."""

from __future__ import annotations

from kaguya.runtime.state_machine import RuntimeEvent, RuntimeState, RuntimeStateMachine


def test_vad_transition_path() -> None:
    machine = RuntimeStateMachine()

    assert machine.apply(RuntimeEvent.START) == RuntimeState.LISTENING
    assert machine.apply(RuntimeEvent.VAD_SPEECH_START) == RuntimeState.RECORDING_VAD
    assert machine.apply(RuntimeEvent.VAD_SPEECH_END) == RuntimeState.THINKING
    assert machine.apply(RuntimeEvent.STT_DONE) == RuntimeState.LISTENING


def test_ptt_transition_path() -> None:
    machine = RuntimeStateMachine()

    assert machine.apply(RuntimeEvent.START) == RuntimeState.LISTENING
    assert machine.apply(RuntimeEvent.PTT_PRESS) == RuntimeState.RECORDING_PTT
    assert machine.apply(RuntimeEvent.PTT_RELEASE) == RuntimeState.THINKING
    assert machine.apply(RuntimeEvent.STT_DONE) == RuntimeState.LISTENING


def test_barge_in_from_speaking_recovers_to_recording() -> None:
    machine = RuntimeStateMachine()

    assert machine.apply(RuntimeEvent.START) == RuntimeState.LISTENING
    assert machine.apply(RuntimeEvent.SPEAK_BEGIN) == RuntimeState.SPEAKING
    assert machine.apply(RuntimeEvent.BARGE_IN) == RuntimeState.LISTENING_INTERRUPT
    assert machine.apply(RuntimeEvent.VAD_SPEECH_START) == RuntimeState.RECORDING_VAD


def test_stop_always_resets_to_idle() -> None:
    machine = RuntimeStateMachine(state=RuntimeState.RECORDING_PTT)
    assert machine.apply(RuntimeEvent.STOP) == RuntimeState.IDLE
