"""Runtime browser-profile detection + fuzzy matching.

The repo stores only *general* knowledge — the standard config locations where
each common browser keeps its profiles. The actual profile names are read from
the running machine at command time and never hard-coded, so this works for any
user. A spoken profile is matched against the detected set by fuzzy similarity;
a too-low score means "no confident match", and the caller opens the browser
without forcing a profile rather than passing a garbled argument through.
"""

from __future__ import annotations

import configparser
import json
import sys
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

from backend.consts import OSNames

PROFILE_MATCH_THRESHOLD: float = 0.5


@dataclass(frozen=True, slots=True)
class Profile:
    name: str          # human-readable — what the user says ("data4sales")
    launch_value: str  # what the launch flag needs (Chromium dir / Firefox -P name)


# Chromium-based browsers: app key -> (Linux ~/.config subdir, macOS App-Support subdir)
_CHROMIUM_CONFIG: dict[str, tuple[str, str]] = {
    "vivaldi": ("vivaldi", "Vivaldi"),
    "chrome": ("google-chrome", "Google/Chrome"),
    "brave": ("BraveSoftware/Brave-Browser", "BraveSoftware/Brave-Browser"),
    "chromium": ("chromium", "Chromium"),
}
_FIREFOX_KEYS = frozenset({"firefox"})


def _config_base() -> Path:
    if sys.platform == OSNames.DARWIN:
        return Path.home() / "Library" / "Application Support"
    return Path.home() / ".config"


def detect_profiles(app_key: str) -> list[Profile]:
    """Profiles installed for the given app on this machine. [] if none/unknown."""
    if app_key in _CHROMIUM_CONFIG:
        linux_dir, mac_dir = _CHROMIUM_CONFIG[app_key]
        sub = mac_dir if sys.platform == OSNames.DARWIN else linux_dir
        return _detect_chromium(_config_base() / sub / "Local State")
    if app_key in _FIREFOX_KEYS:
        if sys.platform == OSNames.DARWIN:
            base = _config_base() / "Firefox"
        else:
            base = Path.home() / ".mozilla" / "firefox"
        return _detect_firefox(base / "profiles.ini")
    return []


def _detect_chromium(local_state: Path) -> list[Profile]:
    """Read Chromium's Local State: profile.info_cache maps dir -> readable name."""
    try:
        cache = json.loads(local_state.read_text()).get("profile", {}).get("info_cache", {})
    except (OSError, json.JSONDecodeError):
        return []
    return [
        Profile(name=(info.get("name") or directory), launch_value=directory)
        for directory, info in cache.items()
    ]


def _detect_firefox(profiles_ini: Path) -> list[Profile]:
    """Read Firefox profiles.ini: each [ProfileN] has a Name, launched with -P Name."""
    if not profiles_ini.exists():
        return []
    parser = configparser.ConfigParser()
    try:
        parser.read(profiles_ini)
    except (OSError, configparser.Error):
        return []
    out: list[Profile] = []
    for section in parser.sections():
        name = parser.get(section, "Name", fallback="")
        if name:
            out.append(Profile(name=name, launch_value=name))
    return out


def _normalise(text: str) -> str:
    """Lowercase, strip accents, keep only alphanumerics — for fuzzy matching."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    return "".join(c for c in stripped if c.isalnum())


def _similarity(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    ratio = SequenceMatcher(None, a, b).ratio()
    if a in b or b in a:               # one fully contains the other → strong signal
        return max(0.9, ratio)
    return ratio


def match_profile(spoken: str, profiles: list[Profile]) -> tuple[Profile | None, float]:
    """Best fuzzy match of a spoken profile against detected ones.
    Returns (best_profile, score); (None, 0.0) when there are no candidates."""
    norm = _normalise(spoken)
    best: Profile | None = None
    best_score = 0.0
    for profile in profiles:
        score = _similarity(norm, _normalise(profile.name))
        if score > best_score:
            best, best_score = profile, score
    return best, best_score
