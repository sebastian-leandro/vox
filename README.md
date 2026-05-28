# Vox

Asistente de voz de escritorio para Linux y macOS. Un solo micrófono, dos flujos:

- **Dictado** — decís la wake word, hablás, el texto se transcribe y se copia al portapapeles.
- **Comandos** — decís la wake word de comandos, das una orden ("abrir firefox", "subí el volumen al 30%"), Vox la interpreta y la ejecuta. El asistente te responde por voz mientras corre la acción.

Transcripción **local** (MLX Whisper en macOS, faster-whisper/CUDA en Linux). El LLM que interpreta los comandos es **local por default** (Ollama, sin API key); OpenAI es opcional. TTS local con Piper.

## Inicio rápido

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

Los scripts instalan dependencias del sistema, crean el venv, descargan los modelos (Vosk + Whisper) y, en una máquina con GPU NVIDIA, configuran CUDA. Ollama y el modelo del agente se instalan en el mismo paso si el script puede hacerlo automáticamente.

## Uso

### Dictado
| Decís | Acción |
|-------|--------|
| `transcription` | Aparece la ventana en estado "listo" |
| `start recording` | Comienza la grabación |
| `stop recording` | Para, transcribe, copia al portapapeles |

### Comandos
| Decís | Acción |
|-------|--------|
| `friday` | Beep agudo, arma la captura de comando (una sola frase) |
| → `abrir firefox` | Abre Firefox |
| → `abrir vivaldi con perfil work` | Abre Vivaldi con ese perfil |
| → `subí el volumen al 60` | Pone el volumen en 60% |
| → `tomá una captura de toda la pantalla` | Screenshot al portapapeles |
| → `buscá archivos python en home` | Lista archivos `.py` en `~` |

Vox decide cómo resolver el comando:
1. **Router determinístico** — match instantáneo de apps conocidas. No usa LLM ni red.
2. Si el router no entiende, **agente con LLM local** (`qwen3:4b` por defecto vía Ollama) con acceso a herramientas tipadas (apps, volumen, brillo, captura, find/grep, voz).
3. Si tampoco entiende, recibís un *"no entendí"* en pantalla — nada se ejecuta.

El LLM nunca emite comandos de shell; emite invocaciones a herramientas de un **allowlist tipado**. Cualquier herramienta o argumento fuera del allowlist se rechaza.

## Interfaz

- **Píldora flotante** — siempre visible (opcional). Muestra el estado del asistente (Listo / Escuchando / Procesando / Hablando) y un botón ⚙ para settings.
- **Ventana de dictado** — aparece al decir la wake word; muestra el texto que se va transcribiendo con efecto typewriter.
- **Settings** — modal con tres pestañas:
  - **Transcripción** — idioma del audio, modelo Whisper, wake word de dictado.
  - **Comandos** — modelo del agente, modelo del clasificador, backend de IA, voz del TTS, wake word de comando, panel de VRAM en vivo.
  - **Interfaz** — idioma de la UI (ES / EN), visibilidad de la píldora, notificaciones del sistema.

Cada setting tiene un ⓘ al lado con una descripción corta al pasar el mouse. Las settings se persisten en `~/.local/share/vox/settings.json`.

## Autostart

**macOS** — LaunchAgent:
```bash
launchctl load ~/Library/LaunchAgents/com.vox.plist
launchctl unload ~/Library/LaunchAgents/com.vox.plist
tail -f ~/Library/Logs/vox.log
```

**Linux** — systemd user service:
```bash
systemctl --user enable --now vox
systemctl --user restart vox
journalctl --user -u vox -f
```

## Requisitos

- Python 3.11+
- PortAudio (`brew install portaudio` en macOS, `apt install libportaudio2` en Debian/Ubuntu, `pacman -S portaudio` en Arch)
- macOS: Homebrew
- Linux: PipeWire / PulseAudio
- **GPU NVIDIA** (opcional, Linux): activa CUDA en faster-whisper y acelera los LLMs locales
- **Ollama** + un modelo (`ollama pull qwen3:4b`) — necesario sólo para el modo comando. El dictado funciona sin esto.
- **OpenAI** (opcional): exportá `OPENAI_API_KEY` y cambiá el backend de IA a `openai` en Settings.

## Docs

- [`docs/architecture.md`](docs/architecture.md) — arquitectura técnica: threading, audio pipeline, decision graph, ReAct loop del agente, capa cliente (UI), platform abstraction.
- [`docs/development.md`](docs/development.md) — cómo extender: agregar una herramienta, un backend de IA, una voz, un idioma de UI, un componente visual.
