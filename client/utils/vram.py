"""VRAM probing — used by the SettingsWindow "Commands" tab.

We call ``nvidia-smi`` (subprocess) instead of pulling in pynvml: zero deps,
plus nvidia-smi is always available where the CUDA driver is. Querying takes
~30 ms which is fine for an on-demand UI refresh.

If there's no NVIDIA GPU (Mac, CPU-only Linux), :func:`read_vram` returns
``None`` and the UI hides the panel."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class VRAMSnapshot:
    total_gb: float
    used_gb: float
    free_gb: float


def _gib(mib: float) -> float:
    return round(mib / 1024.0, 1)


def read_vram() -> VRAMSnapshot | None:
    """Read total/used/free VRAM from ``nvidia-smi``. Returns ``None`` if no
    GPU is available, the binary is missing, or the call fails for any reason
    (the UI treats ``None`` as "hide the panel")."""
    if not shutil.which("nvidia-smi"):
        return None
    try:
        out = subprocess.run(
            ["nvidia-smi",
             "--query-gpu=memory.total,memory.used,memory.free",
             "--format=csv,noheader,nounits"],
            check=True, capture_output=True, text=True, timeout=2.0,
        )
    except (subprocess.SubprocessError, OSError):
        return None
    # First line = first GPU (we don't handle multi-GPU here; rare on dev boxes)
    line = (out.stdout.splitlines() or [""])[0].strip()
    parts = [p.strip() for p in line.split(",")]
    if len(parts) != 3:
        return None
    try:
        total, used, free = (float(p) for p in parts)
    except ValueError:
        return None
    return VRAMSnapshot(total_gb=_gib(total), used_gb=_gib(used), free_gb=_gib(free))


# Rough VRAM footprint estimates by model name. Values are empirical
# (loaded with Ollama on a 24 GB card, fp16 quant for the qwen3 family,
# int8 for whisper). Used to show "modelos cargados estimados: X GB" in
# the settings panel — not for any runtime decision.
#
# Whisper sizes follow faster-whisper int8/fp16 quants. Piper TTS is tiny.
_MODEL_VRAM_GB: dict[str, float] = {
    # qwen3 family (Ollama, fp16)
    "qwen3:0.6b":   0.6,
    "qwen3:1.7b":   1.4,
    "qwen3:4b":     4.2,
    "qwen3:8b":     7.5,
    "qwen3:14b":   12.5,
    # llama family
    "llama3.2:1b":  1.0,
    "llama3.2:3b":  2.5,
    "llama3.1:8b":  7.5,
    # mistral family
    "mistral:7b":   6.0,
    # whisper (faster-whisper, int8/fp16)
    "tiny":         0.1,
    "base":         0.2,
    "small":        0.6,
    "medium":       1.5,
    "large-v2":     3.0,
    "large-v3":     3.0,
    # piper TTS (very small)
    "_piper":       0.03,
}


def vram_gb_for_model(name: str) -> float | None:
    """Return the estimated VRAM footprint (GB) for a known model, or ``None``
    if the name isn't in the catalogue. Used by the SettingsWindow to render
    each combobox item as ``"qwen3:4b — ~4.2 GB"``."""
    return _MODEL_VRAM_GB.get(name)


def estimate_vram_load(
    agent_model: str,
    classifier_model: str,
    whisper_model: str,
    tts_enabled: bool,
) -> tuple[float, list[tuple[str, float]]]:
    """Sum estimated VRAM usage given the active settings.

    Returns ``(total_gb, breakdown)`` where ``breakdown`` is a list of
    ``(label, gb)`` entries the UI can render line by line.

    Unknown models fall back to ``0.0`` (visible as "?" in the panel),
    which is preferable to fake-estimating — better to be honest about
    what we don't know."""
    breakdown: list[tuple[str, float]] = []
    for label, key in [
        (f"agent · {agent_model}", agent_model),
        (f"classifier · {classifier_model}", classifier_model),
        (f"whisper · {whisper_model}", whisper_model),
    ]:
        gb = _MODEL_VRAM_GB.get(key, 0.0)
        breakdown.append((label, gb))
    if tts_enabled:
        breakdown.append(("piper TTS", _MODEL_VRAM_GB["_piper"]))
    total = sum(gb for _, gb in breakdown)
    return total, breakdown
