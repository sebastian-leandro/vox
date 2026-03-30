# Vox

Voice dictation for macOS and Linux. Say a wake word, speak — your words get transcribed and copied to your clipboard automatically.

- **macOS**: MLX Whisper on the GPU / Neural Engine via Apple's MLX framework
- **Linux**: faster-whisper with CUDA acceleration when an NVIDIA GPU is available

## Quick Start

### macOS

```bash
git clone https://github.com/sebastian-leandro/vox && cd vox
./scripts/setup_mac.sh
./.venv/bin/python main.py
```

### Linux

```bash
git clone https://github.com/sebastian-leandro/vox && cd vox
./scripts/setup.sh
./.venv/bin/python main.py
```

## Usage

| Say | Action |
|-----|--------|
| `"transcription"` | Wake up — window appears in ready state |
| `"start recording"` | Begin recording |
| `"stop recording"` | Stop, transcribe, copy result to clipboard |

The window auto-hides after 30 s (ready) or 12 s (done). Drag it anywhere — position is remembered.

## Autostart

**macOS** — LaunchAgent:
```bash
launchctl load ~/Library/LaunchAgents/com.vox.plist    # enable
launchctl unload ~/Library/LaunchAgents/com.vox.plist  # disable
tail -f ~/Library/Logs/vox.log                          # logs
```

**Linux** — systemd user service:
```bash
systemctl --user enable --now vox   # enable
systemctl --user disable --now vox  # disable
journalctl --user -u vox -f         # logs
```

## Settings

Click the ⚙ gear icon to change:
- **Language** — 17 languages + auto-detect
- **Whisper model** — tiny / base / small / medium / large-v2 / large-v3
- **Wake word** — default: `transcription`

Settings are saved to `~/.local/share/vox/settings.json`.

## Requirements

- Python 3.11+
- PortAudio (`brew install portaudio` / `apt install libportaudio2`)
- macOS: Homebrew
- Linux: ydotool, PipeWire

See [`docs/architecture.md`](docs/architecture.md) for technical details and [`docs/development.md`](docs/development.md) for how to extend or modify the codebase.
