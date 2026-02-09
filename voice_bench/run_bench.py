"""Generate synthesis outputs and latency report for voice engines."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from time import perf_counter
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import numpy as np

from kaguya.voice.styletts2_engine import StyleTTS2Engine
from kaguya.voice.text_normalizer_fr import normalize
from kaguya.voice.xtts_engine import XTTSEngine


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run French voice bench.")
    parser.add_argument("--engine", choices=("xtts", "styletts2"), default="xtts")
    parser.add_argument(
        "--styles",
        default="neutral,happy,teasing,serious,annoyed",
        help="Comma-separated styles.",
    )
    parser.add_argument("--intensity", type=float, default=0.7)
    parser.add_argument("--language", default="fr")
    parser.add_argument(
        "--phrases",
        default=str(ROOT_DIR / "voice_bench" / "phrases_fr.txt"),
    )
    parser.add_argument(
        "--out-dir",
        default=str(ROOT_DIR / "voice_bench" / "out"),
    )
    parser.add_argument(
        "--speaker-dir",
        default=None,
        help="Directory containing style wav files (neutral.wav, happy.wav, ...).",
    )
    parser.add_argument("--speaker-neutral", default=None)
    parser.add_argument("--speaker-happy", default=None)
    parser.add_argument("--speaker-teasing", default=None)
    parser.add_argument("--speaker-serious", default=None)
    parser.add_argument("--speaker-annoyed", default=None)
    return parser


def _load_phrases(path: Path) -> list[str]:
    lines = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()]
    return [line for line in lines if line and not line.startswith("#")]


def _resolve_style_mapping(args: argparse.Namespace) -> dict[str, str]:
    mapping: dict[str, str] = {}

    explicit = {
        "neutral": args.speaker_neutral,
        "happy": args.speaker_happy,
        "teasing": args.speaker_teasing,
        "serious": args.speaker_serious,
        "annoyed": args.speaker_annoyed,
    }
    for style_name, path in explicit.items():
        if path:
            mapping[style_name] = str(Path(path))

    if args.speaker_dir:
        directory = Path(args.speaker_dir)
        for style_name in ("neutral", "happy", "teasing", "serious", "annoyed"):
            candidate = directory / f"{style_name}.wav"
            if candidate.exists() and style_name not in mapping:
                mapping[style_name] = str(candidate)
    return mapping


def _build_engine(args: argparse.Namespace):
    if args.engine == "xtts":
        style_mapping = _resolve_style_mapping(args)
        return XTTSEngine(
            language=args.language,
            style_speaker_wavs=style_mapping,
        )
    return StyleTTS2Engine()


def _write_wav(path: Path, audio: np.ndarray, sr: int) -> None:
    try:
        import soundfile as sf
    except Exception as exc:  # pragma: no cover - host dependency issue
        raise RuntimeError("soundfile is required for bench output.") from exc
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, audio, sr)


def main() -> int:
    parser = _build_parser()
    args = parser.parse_args()

    try:
        phrases_path = Path(args.phrases)
        out_root = Path(args.out_dir)
        styles = [value.strip().lower() for value in args.styles.split(",") if value.strip()]
        if not styles:
            raise ValueError("No styles provided.")

        phrases = _load_phrases(phrases_path)
        if not phrases:
            raise ValueError("No phrases found in phrases file.")

        engine = _build_engine(args)
        engine.load()

        report: dict[str, object] = {
            "engine": args.engine,
            "language": args.language,
            "intensity": float(args.intensity),
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "phrases_file": str(phrases_path),
            "entries": [],
        }
        entries: list[dict[str, object]] = []

        for style in styles:
            style_out = out_root / args.engine / style
            for index, phrase in enumerate(phrases, start=1):
                normalized = normalize(phrase, mode="readable")

                start = perf_counter()
                audio, sr = engine.synthesize(
                    normalized,
                    style=style,
                    intensity=float(args.intensity),
                )
                latency_ms = (perf_counter() - start) * 1000.0

                audio = np.asarray(audio, dtype=np.float32)
                if audio.ndim > 1:
                    audio = audio.reshape(-1)

                filename = f"{index:04d}.wav"
                output_path = style_out / filename
                _write_wav(output_path, audio, sr)

                duration_s = float(len(audio) / sr) if sr > 0 else 0.0
                entries.append(
                    {
                        "style": style,
                        "index": index,
                        "text": phrase,
                        "normalized_text": normalized,
                        "output_wav": str(output_path),
                        "sample_rate": int(sr),
                        "num_samples": int(len(audio)),
                        "duration_s": duration_s,
                        "latency_ms": latency_ms,
                    }
                )

        report["entries"] = entries
        report_path = out_root / args.engine / "report.json"
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"Bench completed. Report: {report_path}")
        return 0
    except Exception as exc:
        print(f"Bench failed: {exc.__class__.__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
