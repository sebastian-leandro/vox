"""Persistent settings manager — stores user preferences as JSON."""

import json

from app.config import DATA_DIR, WHISPER_MODEL_SIZE, LANGUAGE, WAKE_WORD_DEFAULT

SETTINGS_FILE = DATA_DIR / "settings.json"

DEFAULTS = {
    "whisper_model": WHISPER_MODEL_SIZE,
    "language": LANGUAGE,
    "wake_word": WAKE_WORD_DEFAULT,
}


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
