"""Deterministic intent router (layer 1).

Maps transcribed text to an Intent (which tool + args) by matching against the
app registry. Returns None when nothing matches — that None becomes the DECIDE
node's signal to fall back. No LLM, no network, fully testable.
"""

from __future__ import annotations

from difflib import SequenceMatcher

from backend.consts.command.tools import APPS
from backend.consts.schemas import ToolsEnum
from backend.consts.schemas import Intent
from backend.utils import normalise_text

# Verbs that signal "launch something" (normalised: lowercase, no accents).
_OPEN_VERBS = frozenset({
    "abrir", "abre", "abri", "abrime", "open", "lanza", "lanzar",
    "ejecuta", "ejecutar", "inicia", "iniciar", "arranca", "arrancar",
})

# Words that introduce a profile name. Matched *fuzzily* so Whisper typos
# ("perfil" -> "perpil") still trigger profile extraction.
_PROFILE_MARKERS = ("perfil", "profile")
_MARKER_THRESHOLD = 0.75

# Verbs that signal "search / query / list" — when present, the router defers
# to the LLM. A spurious alias match ("archivos" in "buscame archivos python")
# would otherwise mis-launch the file manager; the LLM picks the right tool.
_SEARCH_VERBS = frozenset({
    "buscar", "busca", "buscame", "buscarme",
    "encontrar", "encuentra", "encontrame",
    "mostrar", "mostrame", "muestra", "muestrame",
    "listar", "lista", "listame",
    "tenemos", "tengo",
})
_SEARCH_VERB_FUZZY_THRESHOLD = 0.85   # catches Whisper typos like "bucame"


def _looks_like_search(tokens: set[str]) -> bool:
    """True if any token (exact or fuzzy) reads as a search/query verb."""
    if tokens & _SEARCH_VERBS:
        return True
    for token in tokens:
        for verb in _SEARCH_VERBS:
            if SequenceMatcher(None, token, verb).ratio() >= _SEARCH_VERB_FUZZY_THRESHOLD:
                return True
    return False


def _looks_like_marker(word: str) -> bool:
    return any(
        SequenceMatcher(None, word, marker).ratio() >= _MARKER_THRESHOLD
        for marker in _PROFILE_MARKERS
    )


def _extract_profile(text: str) -> tuple[str, str | None]:
    """Split off a profile clause introduced by a (fuzzy) 'perfil'/'profile' word.

    Returns (body_without_profile, profile_or_None). The raw profile text is just
    a hint — AppsTool fuzzy-matches it against the profiles actually installed.
    """
    words = text.split()
    for i, word in enumerate(words):
        if _looks_like_marker(word):
            body = " ".join(words[:i])
            profile = " ".join(words[i + 1:]).strip()
            return body, (profile or None)
    return text, None


def resolve(raw_text: str) -> Intent | None:
    """Deterministic router — DISABLED for now: every command flows to the LLM.

    The matcher below (alias + fuzzy markers + search-verb gate) was generating
    too many false positives ("archivos" in "qué archivos hay" launching the
    file manager, "buscame" vs "bucame" requiring fuzzy, etc.). Patterns +
    regex before the LLM kept compounding edge cases. Re-enable only with a
    matcher we can prove robust (regression tests for every false positive
    seen in live logs).

    The logic below is preserved verbatim for that future reactivation."""
    return None

    # ------- Logic preserved for future reactivation (currently unreachable) ----
    if not raw_text or not raw_text.strip():
        return None

    text = normalise_text(raw_text)
    if not text:
        return None
    tokens = set(text.split())

    # Search/query verbs go straight to the LLM. Without this gate, a sentence
    # like "buscame archivos python" matches the `files` app alias "archivos"
    # and would deterministically launch the file manager.
    if _looks_like_search(tokens):
        return None

    has_verb = bool(tokens & _OPEN_VERBS)

    body, profile = _extract_profile(text)

    # Longest matching alias wins (most specific app).
    best = None
    best_len = 0
    for app in APPS:
        for alias in app.aliases:
            if alias in body and len(alias) > best_len:
                best, best_len = app, len(alias)

    if best is None:
        return None

    # In command mode everything spoken is a command, so a bare app name still
    # counts; an explicit verb just raises confidence.
    confidence = 0.95 if has_verb else 0.75
    args = {"app": best.key}
    if profile:
        args["profile"] = profile
    return Intent(tool=ToolsEnum.OPEN_APP, args=args, confidence=confidence,
                  source="router", raw_text=raw_text)
