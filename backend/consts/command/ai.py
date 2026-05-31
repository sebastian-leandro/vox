"""AI backend configuration — constants only. Type (``AIBackend``) lives in
:mod:`backend.consts.schemas.ai`.

Two separate concepts (no unified backend):
  - LOCAL  : runs on the user's machine via Ollama, no API key. The default.
  - OPENAI : external, requires an API key in the environment.
Both speak the OpenAI protocol, so a single client library serves both.
"""

from __future__ import annotations


# Local backend — Ollama's OpenAI-compatible endpoint.
OLLAMA_BASE_URL = "http://localhost:11434/v1"
DEFAULT_LOCAL_MODEL = "qwen3:4b"
# Keep the agent hot between turns. 10 minutes covers normal conversational
# pauses without burning VRAM forever; first command after idle reloads.
AGENT_KEEP_ALIVE = "10m"

# Classifier: smaller model loaded on-demand (Ollama keep_alive=30s keeps it
# warm across rapid commands but releases VRAM after a short idle window).
# 0.6B is enough for a 2-3 category function-call output.
DEFAULT_CLASSIFIER_MODEL = "qwen3:0.6b"
CLASSIFIER_KEEP_ALIVE = "30s"
CLASSIFIER_TIMEOUT_SECONDS = 15.0

# External backend — smallest OpenAI model; the task (classify + 1 tool call) is tiny.
DEFAULT_OPENAI_MODEL = "gpt-5.4-nano"
OPENAI_API_KEY_ENV = "OPENAI_API_KEY"

# Routing must be deterministic, not creative; and never stall the voice loop.
AI_TEMPERATURE = 0.0
AI_TIMEOUT_SECONDS = 60.0

# Agentic loop cap: max LLM calls per command turn. Each iteration is one
# chat() round (LLM emits tool_calls → we run them → results go back to LLM).
# 20 is generous; in practice most commands resolve in 1–3 iterations.
AGENT_MAX_ITERATIONS = 20
