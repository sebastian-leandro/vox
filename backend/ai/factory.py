"""Backend selection. Default is local; the external one is only built when an
API key is present — we refuse rather than silently fall back, so the choice of
sending data off-machine is always explicit.

Two factories: :func:`get_ai_service` for the agent loop (big model) and
:func:`get_classifier` for the intent classifier (small model, on-demand)."""

from __future__ import annotations

import os

from backend.ai.base import LLMService
from backend.ai.classifier import IntentClassifier
from backend.ai.llm import LocalLLM, OpenAILLM
from backend.consts.command.ai import (
    AGENT_KEEP_ALIVE,
    CLASSIFIER_KEEP_ALIVE,
    DEFAULT_CLASSIFIER_MODEL,
    DEFAULT_LOCAL_MODEL,
    DEFAULT_OPENAI_MODEL,
    OLLAMA_BASE_URL,
    OPENAI_API_KEY_ENV,
)
from backend.consts.schemas import AIBackend


def get_ai_service(backend: AIBackend, model: str | None = None) -> LLMService:
    """Big model used by the agent loop (tool calling + final answer).

    ``model`` selects the local Ollama model (persisted in settings as
    ``agent_model``). It is ignored for the OpenAI backend, which always uses
    :data:`DEFAULT_OPENAI_MODEL` — the persisted model names are Ollama-only."""
    if backend == AIBackend.OPENAI:
        key = os.environ.get(OPENAI_API_KEY_ENV)
        if not key:
            raise RuntimeError(
                f"Backend 'openai' requiere {OPENAI_API_KEY_ENV} en el entorno."
            )
        return OpenAILLM(model=DEFAULT_OPENAI_MODEL, api_key=key)
    return LocalLLM(base_url=OLLAMA_BASE_URL, model=model or DEFAULT_LOCAL_MODEL,
                    keep_alive=AGENT_KEEP_ALIVE)


def get_classifier(backend: AIBackend = AIBackend.LOCAL,
                   model: str | None = None) -> IntentClassifier:
    """Small classifier model. Lives separate from the agent so its size and
    keep-alive policy can differ (qwen3:0.6b, released from VRAM after ~30s
    idle vs the agent's bigger model that stays warm).

    ``model`` selects the local Ollama model (persisted as ``classifier_model``);
    ignored for the OpenAI backend (always :data:`DEFAULT_OPENAI_MODEL`)."""
    from openai import OpenAI  # lazy: only when classifier is built
    if backend == AIBackend.OPENAI:
        key = os.environ.get(OPENAI_API_KEY_ENV)
        if not key:
            raise RuntimeError(
                f"Classifier 'openai' requiere {OPENAI_API_KEY_ENV} en el entorno."
            )
        client = OpenAI(api_key=key)
        return IntentClassifier(client=client, model=DEFAULT_OPENAI_MODEL, keep_alive=None)
    client = OpenAI(base_url=OLLAMA_BASE_URL, api_key="ollama")
    return IntentClassifier(
        client=client, model=model or DEFAULT_CLASSIFIER_MODEL, keep_alive=CLASSIFIER_KEEP_ALIVE,
    )
