"""Path allowlist shared by the read-only system tools.

Accepts what an LLM-from-voice tends to emit when it means "my home":

  - ``""``, ``"."``, ``"~"``, ``"$HOME"``, ``"${HOME}"`` → ``$HOME`` itself
  - ``"~/Documents"``                                   → expanded via expanduser
  - ``"$HOME/Documents"`` / ``"${HOME}/..."``           → expanded via expandvars
  - ``"Documents"`` (relative)                          → anchored to ``$HOME``
                                                          (NOT to the launcher's cwd)
  - absolute paths                                      → accepted only if under ``$HOME``

Returns ``None`` when the resolved path is outside ``$HOME`` (e.g. ``/etc``,
``../etc`` escaping home via ``..``, etc.) or unparseable. Callers treat
``None`` as 'rejected — never invoke the binary'.
"""

from __future__ import annotations

import os
from pathlib import Path

_HOME_ALIASES: frozenset[str] = frozenset({"", ".", "~", "$HOME", "${HOME}"})


def resolve_safe_path(path_str: str) -> Path | None:
    raw = (path_str or "").strip()
    home = Path.home().resolve()

    if raw in _HOME_ALIASES:
        return home

    # Expand env vars ($HOME, ${HOME}, ...) first, then ~ from expanduser.
    expanded = os.path.expanduser(os.path.expandvars(raw))
    try:
        candidate = Path(expanded)
        # Voice users mean "their home" when they say something relative.
        # Anchor to $HOME, not to the cwd of whoever launched the app.
        if not candidate.is_absolute():
            candidate = home / candidate
        candidate = candidate.resolve()
    except (ValueError, OSError):
        return None

    try:
        candidate.relative_to(home)
    except ValueError:
        return None
    return candidate
