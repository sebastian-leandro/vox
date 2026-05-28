"""Translation function — single entry point for all UI text.

``tr(key)`` reads the current active language and returns the matching
string. Fallback chain: active language → English → the key itself.

The active language is a process-wide singleton (``_active``) so we don't
have to thread the language through every widget. It's set once at startup
from ``settings.ui_language`` and updated whenever the user changes it via
the settings window (call :func:`set_active_language` from the slot that
handles the change).

We deliberately do NOT depend on :class:`SettingsManager` here — translating
should work even before settings are loaded (e.g. early init logs), and the
lookup must stay cheap (called many times per paint).
"""

from __future__ import annotations

from app.client.i18n.labels import LABELS

_DEFAULT_LANG = "en"   # lingua franca for fallback
_active: str = _DEFAULT_LANG


def set_active_language(lang: str) -> None:
    """Set the process-wide active language. Unknown codes silently fall back
    to ``en`` on lookup — we don't raise here to keep startup robust against
    a corrupt settings file."""
    global _active
    _active = (lang or _DEFAULT_LANG).lower()


def get_active_language() -> str:
    return _active


def tr(key: str, **fmt) -> str:
    """Look up ``key`` in the active language. If missing, fall back to
    English; if still missing, return the key itself (so the missing string
    is visible in the UI and easy to spot).

    ``fmt`` lets you parameterise with ``.format`` placeholders, e.g.:
        tr("settings.vram.free_of_total", free="9.2", total="24.0")
    """
    lang = _active
    table = LABELS.get(lang) or {}
    text = table.get(key)
    if text is None and lang != _DEFAULT_LANG:
        text = LABELS.get(_DEFAULT_LANG, {}).get(key)
    if text is None:
        text = key  # last resort — show the key so we notice the gap
    if fmt:
        try:
            return text.format(**fmt)
        except (KeyError, IndexError):
            # Malformed format args — don't blow up the UI, just show raw text
            return text
    return text
