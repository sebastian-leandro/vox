"""Discover which models are installed in the local Ollama runtime.

The settings panel uses this to populate the agent/classifier combo boxes
with the user's actual model library. If Ollama isn't running, we fall
back to a curated list so the UI still works and the user can type a
custom name.

We use ``urllib`` (stdlib) so no extra dep — the query is one GET with
a 1 s timeout.
"""

from __future__ import annotations

import json
from urllib.error import URLError
from urllib.request import urlopen

from backend.consts.command.ai import OLLAMA_BASE_URL


# Curated fallback list — what most Vox users will reasonably install.
# Ordered roughly by size (smallest first) so the UI shows usable options
# even when Ollama is unreachable. Kept in sync with vram._MODEL_VRAM_GB.
DEFAULT_OLLAMA_MODELS: tuple[str, ...] = (
    "qwen3:0.6b",
    "qwen3:1.7b",
    "qwen3:4b",
    "qwen3:8b",
    "qwen3:14b",
    "llama3.2:1b",
    "llama3.2:3b",
    "llama3.1:8b",
    "mistral:7b",
)


def list_ollama_models(timeout: float = 1.0) -> tuple[str, ...]:
    """Return tags (e.g. ``"qwen3:4b"``) for every model installed locally.

    Hits ``GET /api/tags`` on the Ollama daemon. On any failure (daemon
    down, network error, malformed JSON), returns :data:`DEFAULT_OLLAMA_MODELS`
    so the UI still has something to show."""
    # OLLAMA_BASE_URL points at the OpenAI-compatible endpoint; the tags API
    # lives one level up. Strip the trailing path so we don't hardcode it twice.
    base = OLLAMA_BASE_URL.replace("/v1", "")
    url = f"{base}/api/tags"
    try:
        with urlopen(url, timeout=timeout) as resp:
            data = json.loads(resp.read())
    except (URLError, json.JSONDecodeError, OSError, TimeoutError):
        return DEFAULT_OLLAMA_MODELS
    models = data.get("models") or []
    tags = tuple(sorted({m.get("name", "") for m in models if m.get("name")}))
    return tags or DEFAULT_OLLAMA_MODELS
