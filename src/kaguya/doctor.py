"""Environment diagnostics for Kaguya."""

from __future__ import annotations

import logging
import platform
import sys
from importlib import metadata
from typing import Any

import psutil
from rich.console import Console
from rich.table import Table

from kaguya.constants import TRACKED_PACKAGES
from kaguya.logging_setup import configure_logging

LOGGER = logging.getLogger(__name__)


def _bytes_to_gib(value: int) -> float:
    return round(value / (1024**3), 2)


def _safe_version(package_name: str) -> str:
    try:
        return metadata.version(package_name)
    except metadata.PackageNotFoundError:
        return "not installed"


def get_package_versions() -> dict[str, str]:
    """Return tracked package versions with graceful fallbacks."""
    return {package: _safe_version(package) for package in TRACKED_PACKAGES}


def _get_python_info() -> dict[str, str]:
    return {
        "version": platform.python_version(),
        "implementation": platform.python_implementation(),
        "architecture": platform.architecture()[0],
        "executable": sys.executable,
    }


def _get_os_info() -> dict[str, str]:
    return {
        "name": platform.system(),
        "release": platform.release(),
        "version": platform.version(),
        "platform": platform.platform(),
    }


def _get_cpu_info() -> dict[str, Any]:
    return {
        "name": platform.processor() or "unknown",
        "physical_cores": psutil.cpu_count(logical=False),
        "logical_cores": psutil.cpu_count(logical=True),
        "usage_percent": psutil.cpu_percent(interval=0.1),
    }


def _get_ram_info() -> dict[str, float]:
    memory = psutil.virtual_memory()
    return {
        "total_gb": _bytes_to_gib(memory.total),
        "available_gb": _bytes_to_gib(memory.available),
        "usage_percent": float(memory.percent),
    }


def _get_gpu_info() -> dict[str, Any]:
    info: dict[str, Any] = {
        "torch_version": _safe_version("torch"),
        "cuda_available": False,
        "devices": [],
    }

    try:
        import torch
    except Exception as exc:  # pragma: no cover - depends on host environment
        info["status"] = f"torch unavailable: {exc.__class__.__name__}"
        return info

    try:
        cuda_available = bool(torch.cuda.is_available())
        info["cuda_available"] = cuda_available
        if not cuda_available:
            info["status"] = "CUDA not available"
            return info

        for index in range(torch.cuda.device_count()):
            props = torch.cuda.get_device_properties(index)
            info["devices"].append(
                {
                    "index": index,
                    "name": torch.cuda.get_device_name(index),
                    "total_vram_gb": _bytes_to_gib(props.total_memory),
                }
            )
        info["status"] = "CUDA available"
    except Exception as exc:  # pragma: no cover - depends on host environment
        info["status"] = f"torch CUDA query failed: {exc.__class__.__name__}"

    return info


def _get_audio_info() -> dict[str, Any]:
    info: dict[str, Any] = {
        "backend": "sounddevice",
        "devices": [],
        "pyaudio_installed": _safe_version("pyaudio") != "not installed",
    }

    try:
        import sounddevice as sd

        devices = sd.query_devices()
        info["devices"] = [
            {
                "index": index,
                "name": str(device["name"]),
                "max_input_channels": int(device["max_input_channels"]),
                "max_output_channels": int(device["max_output_channels"]),
                "default_samplerate": float(device["default_samplerate"]),
            }
            for index, device in enumerate(devices)
        ]
    except Exception as exc:  # pragma: no cover - depends on host environment
        info["status"] = f"audio query failed: {exc.__class__.__name__}: {exc}"

    return info


def get_report() -> dict[str, Any]:
    """Collect environment diagnostics in a stable dictionary."""
    report = {
        "python": _get_python_info(),
        "os": _get_os_info(),
        "cpu": _get_cpu_info(),
        "ram": _get_ram_info(),
        "gpu": _get_gpu_info(),
        "audio": _get_audio_info(),
        "packages": get_package_versions(),
    }
    return report


def _mapping_table(title: str, data: dict[str, Any]) -> Table:
    table = Table(title=title, show_header=True, header_style="bold cyan")
    table.add_column("Field", style="bold")
    table.add_column("Value")
    for key, value in data.items():
        table.add_row(str(key), str(value))
    return table


def print_report(report: dict[str, Any], console: Console | None = None) -> None:
    """Render a human-readable report to the terminal."""
    out = console or Console()

    out.print(_mapping_table("Python", report["python"]))
    out.print(_mapping_table("OS", report["os"]))
    out.print(_mapping_table("CPU", report["cpu"]))
    out.print(_mapping_table("RAM", report["ram"]))

    gpu = report["gpu"]
    out.print(_mapping_table("GPU", {k: v for k, v in gpu.items() if k != "devices"}))
    gpu_devices: list[dict[str, Any]] = gpu.get("devices", [])
    if gpu_devices:
        gpu_table = Table(title="GPU Devices", header_style="bold cyan")
        gpu_table.add_column("Index")
        gpu_table.add_column("Name")
        gpu_table.add_column("VRAM (GiB)")
        for device in gpu_devices:
            gpu_table.add_row(
                str(device["index"]),
                str(device["name"]),
                str(device["total_vram_gb"]),
            )
        out.print(gpu_table)
    else:
        out.print("[yellow]No CUDA GPU detected.[/yellow]")

    audio = report["audio"]
    out.print(_mapping_table("Audio", {k: v for k, v in audio.items() if k != "devices"}))
    audio_devices: list[dict[str, Any]] = audio.get("devices", [])
    if audio_devices:
        audio_table = Table(title="Audio Devices", header_style="bold cyan")
        audio_table.add_column("Index")
        audio_table.add_column("Name")
        audio_table.add_column("In")
        audio_table.add_column("Out")
        audio_table.add_column("Default Hz")
        for device in audio_devices:
            audio_table.add_row(
                str(device["index"]),
                str(device["name"]),
                str(device["max_input_channels"]),
                str(device["max_output_channels"]),
                str(device["default_samplerate"]),
            )
        out.print(audio_table)
    else:
        out.print("[yellow]No audio devices found.[/yellow]")

    package_table = Table(title="Package Versions", header_style="bold cyan")
    package_table.add_column("Package", style="bold")
    package_table.add_column("Version")
    for package_name, package_version in report["packages"].items():
        package_table.add_row(package_name, package_version)
    out.print(package_table)


def main() -> int:
    """CLI entrypoint for `python -m kaguya.doctor`."""
    configure_logging()
    LOGGER.info("Running environment doctor")
    report = get_report()
    print_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
