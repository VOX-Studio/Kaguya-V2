"""Voice synthesis and text processing utilities."""

from __future__ import annotations

from kaguya.voice.engine_base import VoiceEngine
from kaguya.voice.styletts2_engine import StyleTTS2Engine
from kaguya.voice.text_normalizer_fr import normalize
from kaguya.voice.voice_manager import VoiceManager
from kaguya.voice.xtts_engine import XTTSEngine

__all__ = [
    "normalize",
    "StyleTTS2Engine",
    "VoiceEngine",
    "VoiceManager",
    "XTTSEngine",
]
