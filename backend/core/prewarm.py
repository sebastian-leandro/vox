"""Pre-warm the three model paths in parallel.

A cold first-command turn pays the load cost for three models in series:
the small classifier (~1.6s), the agent LLM (~2-3s), and the Piper voice
(~1.4s) — up to ~5s before the first useful output. Pre-warming in parallel
at boot collapses that to whichever is slowest (~3s) and happens off the
critical path, so by the time the user says the command wake word the models are hot.

Each warm-up makes the smallest call that actually loads the model:
- classifier: ``call(messages, tools, tool_choice)`` with a dummy prompt.
- agent: ``chat(messages, [], \"none\")`` — \"none\" lets the model reply
  with the shortest possible content without picking a tool.
- TTS: ``synthesise(\"·\")`` — one-character synth that triggers the ONNX
  warm-up path.

Everything is best-effort: a warm-up failure logs and is swallowed — the
first real call will retry naturally and surface its own error.
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from backend.ai.base import LLMService
from backend.ai.classifier import IntentClassifier
from backend.consts.command.intents import INTENT_DESCRIPTIONS
from backend.prompts.classify import ClassifyPrompt
from backend.tts.base import TTSService


def prewarm_all(classifier: IntentClassifier, ai_service: LLMService, tts: TTSService) -> None:
    """Run the three warm-ups in parallel; log per-model timings."""
    print("[*] Pre-warming models in background (classifier + agent + tts)...")
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=3, thread_name_prefix="vox-prewarm") as ex:
        futures: dict[Any, str] = {
            ex.submit(_warm_classifier, classifier): "classifier",
            ex.submit(_warm_agent, ai_service): "agent",
            ex.submit(_warm_tts, tts): "tts",
        }
        for future in as_completed(futures):
            name = futures[future]
            try:
                elapsed_ms = future.result()
            except Exception as e:                       # noqa: BLE001
                print(f"[!] Pre-warm {name} failed: {e}")
                continue
            if elapsed_ms is not None:
                print(f"[*] Pre-warm {name} ready in {elapsed_ms:.0f} ms")
    total = (time.perf_counter() - started) * 1000
    print(f"[*] Pre-warm done — total {total:.0f} ms wall-clock")


# ----------------------------------------------------------------- per-model
def _warm_classifier(classifier: IntentClassifier) -> float | None:
    """Dummy classify call: enough to load the model into VRAM + warm the
    cuBLAS kernels. We discard the result."""
    prompt = ClassifyPrompt(prompt="ping", intent_descriptions=INTENT_DESCRIPTIONS)
    t = time.perf_counter()
    classifier.call(prompt.messages(), prompt.tool_schema(), prompt.tool_choice())
    return (time.perf_counter() - t) * 1000


def _warm_agent(ai_service: LLMService) -> float | None:
    """Minimal chat call to the agent model. ``tool_choice=\"none\"`` forbids
    tool emission so the response is short — we only care about loading."""
    messages = [{"role": "user", "content": "ping"}]
    t = time.perf_counter()
    ai_service.chat(messages, [], tool_choice="none")
    return (time.perf_counter() - t) * 1000


def _warm_tts(tts: TTSService) -> float | None:
    """One-character synthesis — triggers ONNX initialisation in PiperTTS,
    no-op in NullTTS (returns empty PCM, still cheap)."""
    t = time.perf_counter()
    tts.synthesise("·")
    return (time.perf_counter() - t) * 1000
