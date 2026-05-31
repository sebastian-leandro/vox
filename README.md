# Vox

Asistente de voz de escritorio para Linux y macOS, **local-first**. Un micrófono, dos flujos:

- **Dictado** — wake word → hablás → se transcribe → se copia al portapapeles.
- **Comandos** — wake word de comando → una orden ("abrir firefox", "subí el volumen al 30%") → Vox la interpreta y la ejecuta. El agente te responde por voz si decide hacerlo.

Todo el cómputo corre local: transcripción (MLX Whisper en macOS, faster-whisper/CUDA o CPU en Linux), LLM del agente (Ollama, sin API key) y TTS (Piper). OpenAI es opcional.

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

Los scripts instalan deps del sistema, crean el venv, descargan los modelos (Vosk + Whisper) y configuran CUDA si hay GPU NVIDIA. Ollama + modelo del agente se instalan en el mismo paso cuando es posible.

> **CUDA + Python 3.14**: si usás el venv 3.14, exportá la lib de cuBLAS antes de correr/testear:
> ```bash
> LD_LIBRARY_PATH=$VENV/lib/python3.14/site-packages/nvidia/cublas/lib:$LD_LIBRARY_PATH \
> ./.venv/bin/python main.py
> ```

## Uso

### Dictado
| Decís | Acción |
|-------|--------|
| `transcription` | Beep; el surface se expande a "Listo" (dictado armado) |
| `start recording` | Comienza la grabación |
| `stop recording` | Para, transcribe, **copia al portapapeles** y colapsa al pill |

### Comandos
| Decís | Acción |
|-------|--------|
| `friday` | Beep agudo; captura **una** frase (VAD: corta por silencio o a los 8 s) |
| → `abrir firefox` | Abre Firefox |
| → `abrir vivaldi con perfil work` | Abre Vivaldi con ese perfil |
| → `subí el volumen al 60` | Pone el volumen en 60% |
| → `tomá una captura de toda la pantalla` | Screenshot al portapapeles |
| → `buscá archivos python en home` | Lista archivos `.py` en `~` |

- Las wake words son **configurables** (Settings). Defaults: `transcription` (dictado) y `friday` (comando). La UI las referencia dinámicamente — sin branding hardcodeado.
- Resolución del comando: **agente con LLM local** (`qwen3:4b` vía Ollama) con un **allowlist tipado** de herramientas (apps, volumen, brillo, captura, find/grep, voz). El LLM nunca emite shell crudo; emite tool calls. Herramienta o argumento fuera del allowlist → se rechaza.
- Si el agente no entiende, recibís un *"no entendí"* y nada se ejecuta. Silencio/alucinación de Whisper se ignora sin notificar.

> El **router determinístico** (match instantáneo de apps, sin LLM) está **deshabilitado**: generaba falsos positivos. El código y sus tests se conservan para reactivarlo con un matcher más robusto.

## Interfaz

UI = una **sola surface QML morphing** (estilo Dynamic Island). No hay ventanas separadas de píldora y dictado.

- **Idle** → pill compacto que abraza su contenido: texto de estado en vivo (Listo / Escuchando / Procesando / Hablando) + ⚙ al hover.
- **Activo** → se expande a la card de dictado (texto con efecto typewriter). Al terminar, **colapsa directo al pill**.
- **Hosting** (elegido en runtime por `client/window/`):
  - `LayerShellWindow.qml` — Wayland + wlr-layer-shell (anclado arriba, always-on-top).
  - `ClassicWindow.qml` — fallback X11 / macOS / GNOME-Wayland.
- **Settings** — diálogo QML (`SettingsWindow.qml`) con pestañas:
  - **Transcripción** — idioma de audio, modelo Whisper, wake word de dictado.
  - **Comandos** — modelo del agente, modelo del clasificador, backend de IA, voz TTS (con "test voice" inline), wake word de comando, VRAM en vivo.
  - **Interfaz** — idioma de la UI (ES / EN), surface, notificaciones del sistema.

Cada setting tiene un ⓘ con descripción al hover. Persistencia en `~/.local/share/vox/settings.json`.

## Arquitectura (breve)

Tres paquetes top-level con un borde tipado y **dependencia one-way** (`client → backend`, nunca al revés):

| Paquete | Qt? | Qué contiene |
|---|---|---|
| `backend/` | **No** | Core: `core/listener.py` (audio + dos flujos), `ai/` (LocalLLM/OpenAI + clasificador), `graph/` (IntentGraph + agent loop), `tools/` (allowlist tipado), `tts/` (Piper), `platform/` (Linux/macOS + capabilities), `prompts/`, `consts/`, `bus.py` (EventBus). |
| `contracts/` | No | Tipos neutrales del borde: `events.py` (StartRecording, AudioChunk, FinalDone, CommandListening, CommandResult, StateChanged…) + `enums.py` (`SystemState`). |
| `client/` | **Sí** | Todo Qt/QML: `qt_adapter.py` (QtBridge), `qml_surface.py`, `qml_settings.py`, `viewmodels/`, `qml/`, `window/`, `i18n/`. |

Flujo: `Listener` publica eventos tipados de `contracts.events` al `EventBus` (sin Qt) → `QtBridge` los re-emite como signals Qt → los viewmodels actualizan el surface.

**Decisiones clave**:
- **Determinístico primero**: lógica determinística antes del LLM. El no-determinismo vive en el agent loop del graph.
- **Allowlist tipado**: toda acción de voz pasa por un set cerrado. Nunca shell crudo ni texto de Whisper como argumento.
- **AI local-first**: default `LocalLLM` (Ollama). OpenAI solo con `OPENAI_API_KEY` presente — `RuntimeError` si se pide OpenAI sin key, jamás fallback silencioso.
- **Stack**: PyQt6 6.11 + QML/Qt Quick. layer-shell necesita el plugin QML del sistema (`client/window/` agrega paths cross-distro y respeta `QML_IMPORT_PATH`).

## Tests

```bash
QT_QPA_PLATFORM=offscreen ./.venv/bin/python -m pytest tests/        # suite completa
QT_QPA_PLATFORM=offscreen ./.venv/bin/python -m pytest tests/test_graph.py -v
```

Deterministicos, sin red ni Ollama. Qt offscreen. Mocks: `FakePlatform` / `FakeClassifier` (`tests/conftest.py`).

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

- Python 3.11+ (venv dual 3.11/3.14 soportado; ver caveat CUDA arriba)
- PortAudio (`brew install portaudio` macOS · `apt install libportaudio2` Debian/Ubuntu · `pacman -S portaudio` Arch)
- macOS: Homebrew · Linux: PipeWire / PulseAudio + `wl-clipboard` (`wl-copy`) para el portapapeles en Wayland
- **GPU NVIDIA** (opcional, Linux): CUDA en faster-whisper + acelera los LLMs locales
- **Ollama** + modelo (`ollama pull qwen3:4b`, clasificador `qwen3:0.6b`) — solo para modo comando. El dictado funciona sin esto.
- **OpenAI** (opcional): exportá `OPENAI_API_KEY` y cambiá el backend a `openai` en Settings.

**Defaults**: Whisper `medium` · idioma audio `es` · agente `qwen3:4b` · clasificador `qwen3:0.6b` · voz TTS `en_GB-cori-high` · UI `es`.

## Docs

- [`docs/architecture.md`](docs/architecture.md) — arquitectura técnica: threading, audio pipeline, IntentGraph + agent loop, capa cliente (QML), platform abstraction.
- [`docs/development.md`](docs/development.md) — cómo extender: una herramienta, un backend de IA, una voz, un idioma de UI, un componente QML.
