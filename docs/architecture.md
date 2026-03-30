# Architecture

## Overview

Vox is a Python desktop app with three layers:

```
main.py
  ├── QApplication (Qt event loop, main thread)
  ├── MainWindow   (UI — PyQt6 widgets, paints on main thread)
  ├── Bridge       (PyQt signals — the thread boundary)
  ├── Listener     (audio + keyword detection thread)
  │     └── worker thread (model load / transcription jobs)
  └── Platform     (OS abstraction — clipboard, notify, transcription backend)
```

## Threading model

```
Main thread          Audio thread           Worker thread
──────────────       ──────────────         ──────────────
Qt event loop        sounddevice CB         queue consumer
UI repaints          Vosk recognition       Whisper transcription
signal delivery      buffer fill            model reload
```

All cross-thread communication goes through `Bridge` PyQt signals. This guarantees thread safety because Qt delivers signals on the receiver's thread.

## Platform abstraction (`app/platform/`)

The `Platform` ABC isolates everything that differs between macOS and Linux:

```
Platform (base.py)
  ├── copy_to_clipboard(text)   clipboard write
  ├── notify(msg)               desktop notification
  ├── load_model(model_size)    load/reload transcription model
  ├── transcribe(audio, lang)   run inference, return text
  └── play_beep(freq, dur)      audio feedback (concrete default, sounddevice)

LinuxPlatform (linux.py)
  ├── clipboard  → wl-copy
  ├── notify     → notify-send
  └── transcribe → faster-whisper (CTranslate2, CUDA→CPU fallback)

MacOSPlatform (macos.py)
  ├── clipboard  → pbcopy
  ├── notify     → osascript
  └── transcribe → mlx-whisper (Metal + Neural Engine via Apple MLX)
```

`get_platform()` in `app/platform/__init__.py` returns the right implementation based on `sys.platform`.

**Rule**: nothing outside `app/platform/` should import OS-specific tools. `app/utils.py`, `app/components/`, `app/logic/` are all platform-agnostic.

## Audio pipeline

```
Microphone
  │  sounddevice RawInputStream (int16, 16 kHz, mono)
  ▼
_audio_cb()  ← runs on sounddevice callback thread
  ├── Vosk.AcceptWaveform()    keyword detection (low latency)
  │     └── _on_kw()          emits bridge signals on keyword match
  └── if recording:
        ├── append to _full_audio   (full recording buffer)
        ├── append to _chunk_buf    (streaming chunk buffer)
        ├── emit bridge.audio_chunk (visualizer)
        └── if chunk >= 3 s → push ("chunk", audio) to _work_q
                                     │
                              Worker thread
                                     │
                              platform.transcribe()
                                     │
                              bridge.text_chunk.emit()  → typewriter UI
                                     │
                          on "stop recording":
                              platform.transcribe(full_audio)
                                     │
                              bridge.final_done.emit()  → UI + auto-hide
```

## Keyword detection

Vosk runs a small English model with a restricted grammar:
```python
["transcription", "start recording", "stop recording", "[unk]"]
```

This makes it both fast and resistant to false positives. The grammar is rebuilt whenever the wake word changes in settings.

A 2-second debounce (`_last_kw`) prevents double-triggering.

## Transcription backends

### Linux — faster-whisper

- Library: `faster-whisper` (CTranslate2 backend)
- Device selection at startup: CUDA float16 → CPU int8
- VAD filter enabled for clips > 5 s
- `condition_on_previous_text=False` avoids hallucination loops on silence

### macOS — mlx-whisper

- Library: `mlx-whisper` (Apple MLX backend)
- Models from `mlx-community/whisper-{size}-mlx` on HuggingFace
- Runs on the unified GPU / Neural Engine via Metal
- `load_model()` does a warm-up transcription to download weights and compile Metal kernels before the first real use
- Language passed as keyword arg only when not `None` (avoids passing `language=None` which may conflict with auto-detect in some versions)

## Settings

`SettingsManager` reads/writes `~/.local/share/vox/settings.json`.

When the user saves new settings via the dialog, `bridge.settings_changed` is emitted. `Listener.on_settings_changed()` checks which values changed and either reinitialises the Vosk recognizer (wake word change) or enqueues a `("reload_model", size)` job on the worker thread (model change). The UI shows "Loading model…" during the reload via `bridge.model_loading` / `bridge.model_ready`.

## UI

`MainWindow` is a frameless, always-on-top `QWidget` with `WA_TranslucentBackground`. Custom `paintEvent` draws the rounded card, status dot, and text. All layout is manual (no Qt layouts inside the card area) to keep pixel-precise control.

Window position is persisted in `QSettings("Vox", "Vox")`.

Drag behaviour:
- **Wayland**: delegates to `windowHandle().startSystemMove()` (compositor handles the move)
- **macOS / xcb**: manual — tracks `mousePressEvent` → `mouseMoveEvent` delta
