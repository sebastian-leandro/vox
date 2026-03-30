# Development Guide

## Project structure

```
vox/
├── main.py                        entry point
├── app/
│   ├── config.py                  all constants (sample rate, model paths, UI sizes…)
│   ├── utils.py                   clean_transcription() only
│   ├── platform/
│   │   ├── __init__.py            get_platform() factory
│   │   ├── base.py                Platform ABC
│   │   ├── linux.py               LinuxPlatform
│   │   └── macos.py               MacOSPlatform
│   ├── logic/
│   │   ├── bridge.py              PyQt signal definitions
│   │   ├── listener.py            audio loop + keyword detection
│   │   └── settings_manager.py    JSON settings persistence
│   ├── components/
│   │   ├── window.py              floating window
│   │   ├── visualizer.py          audio level bars
│   │   └── settings_dialog.py     settings modal
│   └── styles/
│       └── styles.py              Qt stylesheet constants
├── requirements/
│   ├── requirements.txt           base deps
│   ├── requirements-macos.txt     base + mlx-whisper
│   └── requirements-linux-cuda.txt  base + nvidia CUDA packages
├── scripts/
│   ├── setup_mac.sh               macOS setup + LaunchAgent install
│   └── setup.sh                   Linux setup + systemd service install
└── service/
    ├── com.vox.plist   LaunchAgent template (macOS)
    └── vox.service     systemd template (Linux)
```

## Running locally

```bash
# activate venv
source .venv/bin/activate

# run
python main.py
```

## Adding a new language

In `app/config.py`, add a tuple to the `LANGUAGES` list:
```python
("fi", "Suomi"),
```

That's it. Whisper supports it automatically; the UI will pick it up.

## Adding a new Whisper model size

In `app/config.py`:
```python
WHISPER_MODELS = ["tiny", "base", "small", "medium", "large-v2", "large-v3", "large-v3-turbo"]
```

For macOS, also add the HuggingFace repo mapping in `app/platform/macos.py`:
```python
_MLX_REPOS: dict[str, str] = {
    ...
    "large-v3-turbo": "mlx-community/whisper-large-v3-turbo-mlx",
}
```

## Changing the transcription backend

Implement the `Platform` ABC in `app/platform/base.py`:

```python
class MyPlatform(Platform):
    def load_model(self, model_size: str) -> None:
        ...

    def transcribe(self, audio: np.ndarray, language: str | None) -> str:
        # audio is float32 normalised to [-1, 1] at 16 kHz, mono
        ...

    def copy_to_clipboard(self, text: str) -> None: ...
    def notify(self, msg: str) -> None: ...
```

Then return it from `get_platform()` in `app/platform/__init__.py`.

`audio` passed to `transcribe` is always `float32`, mono, 16 kHz, normalised to [-1, 1]. RMS and duration checks happen in `Listener._transcribe()` before calling the platform.

## Modifying the UI

`MainWindow` in `app/components/window.py` has three visual areas:

1. **Card** (`CARD_H` pixels tall) — painted manually in `paintEvent`. Contains the status dot, status text, timer/config info, gear button, and bar visualizer.
2. **Transcript box** — standard Qt layout with a `QTextEdit`.
3. No background widget — the window is fully transparent; everything is drawn on the Qt painter.

To resize the card, change `CARD_H` in `app/config.py`. To add elements inside the card, draw them in `paintEvent` using `QPainter` coordinates.

## Service files

Both service files (`service/vox.service` and `service/com.vox.plist`) are **templates**. They contain `PLACEHOLDER_*` strings that the setup scripts replace with actual paths via `sed`. Never edit the installed copies directly — edit the templates and re-run setup.

| Placeholder | Replaced with |
|-------------|---------------|
| `PLACEHOLDER_PROJECT_DIR` | Absolute path to project root |
| `PLACEHOLDER_PYTHON_VER` | e.g. `python3.12` |
| `PLACEHOLDER_VENV_PYTHON` | Absolute path to `.venv/bin/python` |
| `PLACEHOLDER_MAIN_PY` | Absolute path to `main.py` |
| `PLACEHOLDER_LOG` | Absolute path to log file |

## Tuning transcription quality

All parameters are in `Listener._transcribe()` (`app/logic/listener.py`):

| Parameter | Default | Effect |
|-----------|---------|--------|
| `rms < 0.001` | skip | avoids transcribing silence |
| `vad_filter` | True for > 5 s | removes non-speech segments (Linux only) |
| `no_speech_threshold` | 0.3 | lower = transcribe more, higher = skip more |
| `CHUNK_DURATION` | 3.0 s | streaming chunk size; shorter = lower latency, more requests |

## Debugging

```bash
# macOS
tail -f ~/Library/Logs/vox.log

# Linux
journalctl --user -u vox -f

# Run with verbose output (both platforms)
python main.py
```

Vosk keyword logs: `[*] Vosk grammar: [...]` and `[*] Wake word detected: ...`

Whisper transcription logs: `[*] Transcribing 3.0s audio (RMS: 0.0312)` and `[*] Result: 'some text'`
