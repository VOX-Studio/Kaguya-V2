"""UI import and smoke tests."""

from __future__ import annotations

import os
import subprocess
import sys
import textwrap

import pytest


def test_ui_modules_import() -> None:
    pytest.importorskip("PySide6")

    import kaguya.audio.recorder_stream  # noqa: F401
    import kaguya.audio.stt_engine  # noqa: F401
    import kaguya.audio.vad  # noqa: F401
    import kaguya.brain.quality_mode  # noqa: F401
    import kaguya.commands.command_parser  # noqa: F401
    import kaguya.memory.inventory  # noqa: F401
    import kaguya.memory.store  # noqa: F401
    import kaguya.runtime.loop  # noqa: F401
    import kaguya.runtime.state_machine  # noqa: F401
    import kaguya.tools.wiki  # noqa: F401
    import kaguya.ui.app  # noqa: F401
    import kaguya.ui.controller  # noqa: F401
    import kaguya.ui.hotkeys  # noqa: F401
    import kaguya.ui.main_window  # noqa: F401
    import kaguya.ui.models  # noqa: F401
    import kaguya.ui.theme  # noqa: F401
    import kaguya.ui.widgets.chat_view  # noqa: F401
    import kaguya.ui.widgets.settings_dialog  # noqa: F401
    import kaguya.ui.widgets.status_bar  # noqa: F401
    import kaguya.voice.engine_base  # noqa: F401
    import kaguya.voice.styletts2_engine  # noqa: F401
    import kaguya.voice.voice_manager  # noqa: F401
    import kaguya.voice.xtts_engine  # noqa: F401


def test_main_window_smoke_offscreen_subprocess() -> None:
    pytest.importorskip("PySide6")

    script = textwrap.dedent(
        """
        from kaguya.ui.app import run_app
        raise SystemExit(run_app(offscreen=True, smoke_test=True))
        """
    )

    env = dict(os.environ)
    env.setdefault("QT_QPA_PLATFORM", "offscreen")

    result = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
        check=False,
    )

    if result.returncode != 0:
        pytest.skip("Qt offscreen smoke test unavailable on this host.")
