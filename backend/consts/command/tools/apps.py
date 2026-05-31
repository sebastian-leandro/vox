"""Allowlist of launchable applications (Fase 1) — data only.

The :class:`AppSpec` dataclass lives in :mod:`backend.consts.schemas.tools`; this
module holds the registry (``APPS``) and its lookup table (``APPS_BY_KEY``).
Adding an app = adding one entry here. Nothing executable is ever derived from
voice outside this set — that is the security boundary.

Profiles: ``profile_arg`` controls how a profile is appended.
  - ``-P``                    -> ``["-P", value]``                  (Firefox style)
  - ``--profile-directory=``  -> ``["--profile-directory=value"]``  (Chromium style)
``profiles`` maps a spoken alias (e.g. "data4sales") to the real profile id;
if a spoken profile is not mapped, the raw spoken value is used as a best effort."""

from __future__ import annotations

from pathlib import Path

from backend.consts.schemas import AppSpec

_HOME = str(Path.home())


APPS: tuple[AppSpec, ...] = (
    AppSpec("firefox", "Firefox", ("firefox", "fire fox"), ("firefox",), ("open", "-a", "Firefox"), profile_arg="-P"),
    AppSpec("vivaldi", "Vivaldi", ("vivaldi",), ("vivaldi",), ("open", "-a", "Vivaldi"), profile_arg="--profile-directory="),
    AppSpec("chrome", "Google Chrome", ("chrome", "google chrome", "crome"), ("google-chrome-stable",), ("open", "-a", "Google Chrome"), profile_arg="--profile-directory="),
    AppSpec("brave", "Brave", ("brave", "brave browser"), ("brave",), ("open", "-a", "Brave Browser"), profile_arg="--profile-directory="),
    AppSpec("code", "VS Code", ("code", "vs code", "vscode", "visual studio code", "codigo"), ("code",), ("open", "-a", "Visual Studio Code")),
    AppSpec("spotify", "Spotify", ("spotify",), ("spotify",), ("open", "-a", "Spotify")),
    AppSpec("telegram", "Telegram", ("telegram",), ("telegram-desktop",), ("open", "-a", "Telegram")),
    AppSpec("discord", "Discord", ("discord",), ("discord",), ("open", "-a", "Discord")),
    AppSpec("obsidian", "Obsidian", ("obsidian",), ("obsidian",), ("open", "-a", "Obsidian")),
    AppSpec("files", "Archivos", ("files", "archivos", "explorador", "nautilus"), ("xdg-open", _HOME), ("open", _HOME)),
)

APPS_BY_KEY: dict[str, AppSpec] = {a.key: a for a in APPS}
