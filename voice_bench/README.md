# Voice Bench

This folder contains manual voice benchmarking for French synthesis.

## Files

- `phrases_fr.txt`: source phrases
- `run_bench.py`: generates wav outputs and latency report
- `out/`: generated artifacts

## Install

```powershell
pip install -e .
pip install -e ".[voice]"
```

## Speaker WAVs for XTTS

By default, XTTS looks for style files in `voices/xtts/`:

- `voices/xtts/neutral.wav`
- `voices/xtts/happy.wav`
- `voices/xtts/teasing.wav`
- `voices/xtts/serious.wav`
- `voices/xtts/annoyed.wav`

You can override with CLI flags:

```powershell
python .\voice_bench\run_bench.py --speaker-dir .\my_speakers
```

Or explicit paths:

```powershell
python .\voice_bench\run_bench.py --speaker-neutral .\voices\neutral.wav --speaker-happy .\voices\happy.wav
```

## Run bench

```powershell
python .\voice_bench\run_bench.py --engine xtts --styles neutral,happy
```

Outputs:

- WAV files: `voice_bench/out/<engine>/<style>/0001.wav`
- Report: `voice_bench/out/<engine>/report.json`

The report includes per phrase:

- latency in ms
- sample rate
- waveform length in samples and seconds

## Compatibility notes

- `numpy` is constrained to `>=1.22,<2` in project dependencies.
- Coqui `TTS==0.22.0` is installed via extra `.[voice]`.
- `transformers<5` is pinned in the same extra to reduce compatibility issues with TTS runtime.
