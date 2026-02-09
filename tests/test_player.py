"""Unit tests for audio player behavior."""

from __future__ import annotations

import types

import numpy as np

import kaguya.audio.player as player_module


class _FakeStream:
    def __init__(self, callback, finished_callback=None, **_kwargs) -> None:
        self.callback = callback
        self.finished_callback = finished_callback
        self.started = False
        self.aborted = False
        self.closed = False

    def start(self) -> None:
        self.started = True

    def abort(self) -> None:
        self.aborted = True

    def close(self) -> None:
        self.closed = True


def _install_fake_sd(monkeypatch):
    streams: list[_FakeStream] = []

    def _factory(*_args, **kwargs):
        stream = _FakeStream(**kwargs)
        streams.append(stream)
        return stream

    fake_sd = types.SimpleNamespace(
        OutputStream=_factory,
        CallbackStop=RuntimeError,
    )
    monkeypatch.setattr(player_module, "sd", fake_sd)
    return streams


def test_stop_aborts_and_closes_stream(monkeypatch) -> None:
    streams = _install_fake_sd(monkeypatch)
    player = player_module.AudioPlayer()
    tone = np.zeros(24000, dtype=np.float32)

    player.play(tone, sr=24000, blocking=False)
    assert player.is_playing()
    assert streams

    player.stop()

    first = streams[0]
    assert first.started
    assert first.aborted
    assert first.closed
    assert not player.is_playing()


def test_play_replaces_previous_stream(monkeypatch) -> None:
    streams = _install_fake_sd(monkeypatch)
    player = player_module.AudioPlayer()
    tone = np.ones(1024, dtype=np.float32)

    player.play(tone, sr=24000, blocking=False)
    first = streams[0]
    assert first.started

    player.play(tone, sr=24000, blocking=False)

    assert first.aborted
    assert first.closed
    assert player.is_playing()
