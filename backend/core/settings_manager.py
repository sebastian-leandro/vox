"""Persistent settings manager — stores user preferences as JSON."""

import json

from backend.consts import (
    COMMAND_WAKE_WORD_DEFAULT, DATA_DIR, LANGUAGE, WAKE_WORD_DEFAULT,
    WHISPER_MODEL_SIZE,
)
from backend.consts.command.ai import DEFAULT_CLASSIFIER_MODEL, DEFAULT_LOCAL_MODEL
from backend.consts.schemas import AIBackend

SETTINGS_FILE = DATA_DIR / "settings.json"

DEFAULTS = {
    "whisper_model": WHISPER_MODEL_SIZE,
    "language": LANGUAGE,
    "wake_word": WAKE_WORD_DEFAULT,
    "command_wake_word": COMMAND_WAKE_WORD_DEFAULT,
    "ai_backend": AIBackend.LOCAL.value,
    "tts_enabled": True,
    "tts_voice": "en_GB-cori-high",
    "show_notifications": True,
    "pill_enabled": True,
    "pill_always_visible": True,
    "ui_language": "es",
    "agent_model": DEFAULT_LOCAL_MODEL,
    "classifier_model": DEFAULT_CLASSIFIER_MODEL,
}


# ISO-639-1 prefix lookup. Piper voice names follow ``<lang>_<region>-<voice>-<quality>``
# so the substring before the first underscore is the language code.
def _voice_language(voice: str) -> str:
    return voice.split("_", 1)[0].lower() if voice else "es"


class SettingsManager:
    def __init__(self):
        self._data = dict(DEFAULTS)
        self._load()

    def _load(self):
        if SETTINGS_FILE.exists():
            try:
                with open(SETTINGS_FILE) as f:
                    saved = json.load(f)
                self._data.update(saved)
            except (json.JSONDecodeError, IOError):
                pass

    def save(self):
        SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(SETTINGS_FILE, "w") as f:
            json.dump(self._data, f, indent=2, ensure_ascii=False)

    def get(self, key: str):
        return self._data.get(key, DEFAULTS.get(key))

    def set(self, key: str, value):
        self._data[key] = value

    @property
    def whisper_model(self) -> str:
        return self._data["whisper_model"]

    @property
    def language(self):
        return self._data["language"]

    @property
    def wake_word(self) -> str:
        return self._data["wake_word"]

    @property
    def command_wake_word(self) -> str:
        return str(self._data.get("command_wake_word", COMMAND_WAKE_WORD_DEFAULT)).lower()

    @property
    def ai_backend(self) -> AIBackend:
        return AIBackend(self._data["ai_backend"])

    @property
    def tts_enabled(self) -> bool:
        return bool(self._data.get("tts_enabled", True))

    @property
    def tts_voice(self) -> str:
        return self._data.get("tts_voice", "en_GB-cori-high")

    @property
    def tts_language(self) -> str:
        """ISO-639-1 derived from the voice prefix (``en_GB-cori-high`` → ``en``).
        The agent uses this to know which language to emit in ``speak()`` calls."""
        return _voice_language(self.tts_voice)

    @property
    def show_notifications(self) -> bool:
        return bool(self._data.get("show_notifications", True))

    @property
    def pill_enabled(self) -> bool:
        return bool(self._data.get("pill_enabled", True))

    @property
    def pill_always_visible(self) -> bool:
        return bool(self._data.get("pill_always_visible", True))

    @property
    def ui_language(self) -> str:
        return str(self._data.get("ui_language", "es")).lower()

    @property
    def agent_model(self) -> str:
        return str(self._data.get("agent_model", DEFAULT_LOCAL_MODEL))

    @property
    def classifier_model(self) -> str:
        return str(self._data.get("classifier_model", DEFAULT_CLASSIFIER_MODEL))
