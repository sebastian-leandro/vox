"""Voice-layer platform data. Type (``OSNames``) lives in
:mod:`backend.consts.schemas.platform`; this module only holds literals."""

from __future__ import annotations

MLX_REPOS: dict[str, str] = {
    "tiny":     "mlx-community/whisper-tiny-mlx",
    "base":     "mlx-community/whisper-base-mlx",
    "small":    "mlx-community/whisper-small-mlx",
    "medium":   "mlx-community/whisper-medium-mlx",
    "large-v2": "mlx-community/whisper-large-v2-mlx",
    "large-v3": "mlx-community/whisper-large-v3-mlx",
}
