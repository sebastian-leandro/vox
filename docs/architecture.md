# Architecture

## Visión general

Vox es una app PyQt6 single-process, single-user. Un solo pipeline de audio alimenta dos flujos: **dictado** (texto → portapapeles) y **comandos** (texto → herramienta que hace algo). El cliente (UI) y el backend (audio + lógica) viven en el mismo proceso pero están desacoplados: el backend nunca importa nada del cliente.

```
main.py
  ├── QApplication       Qt event loop (main thread)
  ├── SettingsManager    JSON persistido en ~/.local/share/vox/
  ├── Bridge             pyqtSignals — la frontera entre threads
  ├── Platform           abstracción de OS (clipboard, notify, transcribe, spawn, capabilities)
  ├── Listener           audio + keyword detection (daemon thread) + worker thread interno
  ├── IntentGraph        cerebro del comando — router → classify → facts → agent loop
  ├── MainWindow         ventana flotante de dictado (PyQt6, paint manual)
  └── Pill               píldora persistente de estado (PyQt6, opcional)
```

## Threading model

```
Main thread (Qt)        Audio thread             Worker thread
─────────────────       ────────────────────     ───────────────────────────────
event loop + UI         sounddevice callback     consumidor de la cola
repaints                Vosk keyword detection   Whisper transcribe (final/comando)
entrega de signals      VAD + buffers            IntentGraph.run() (LLM, tools)
                        emite signals al UI      reload de modelo Whisper

                        TTS thread               Prewarm thread (daemon, 1 ejecución)
                        ───────────────          ──────────────────────────────
                        sd.play() bloqueante     pre-calienta classifier + agent + TTS
                        on_speak_start/done      al arrancar la app
```

Toda comunicación cross-thread pasa por **`Bridge`** (`pyqtSignal`). Qt entrega las signals en el thread del receptor — tocar widgets fuera del main thread crashea, por eso el TTS y el audio nunca tocan widgets directo. El audio thread no bloquea: trabajo pesado (Whisper, LLM, reload) se encola al worker.

## Los dos flujos

```
                  wake word (dictado)
"transcription"  ───────────────────▶  DICTADO: start/stop recording → Whisper → portapapeles
"friday"         ───────────────────▶  COMANDO: capturar una frase (VAD) → Whisper → IntentGraph
                  wake word (comando, configurable)
```

Mientras se captura un comando, Vosk pausa la detección de wake words (el micrófono está "prestado"). La captura termina con ~0.8 s de silencio (`COMMAND_SILENCE_DURATION` en [`app/consts/voice/audio.py`](../app/consts/voice/audio.py)).

## Estados del sistema

El asistente expone su actividad como una máquina de estados explícita (`SystemState` en [`app/consts/schemas/state.py`](../app/consts/schemas/state.py)):

```
IDLE → WAKE_READY → RECORDING → TRANSCRIBING → IDLE                 (dictado)
IDLE → COMMAND_LISTENING → COMMAND_PROCESSING → [SPEAKING] → IDLE   (comando)
       MODEL_LOADING                                                  (recarga)
```

Cada transición se emite por `bridge.state_changed(SystemState, details: dict | None)`. La píldora consume esta única señal para reflejar qué está haciendo el asistente. `SPEAKING` se monta "encima" del estado en curso (no lo reemplaza): cuando el TTS termina, el listener re-emite el estado subyacente para que la UI vuelva al estado real.

> Aclaración sobre `SPEAKING`: vive en su propio canal porque el TTS corre en un thread separado y puede arrancar mientras el graph sigue procesando. Re-emitir el estado subyacente al terminar evita perder el contexto.

## Pipeline de un comando

```
🎤 wake word de comando  →  captura VAD  →  Whisper  →  anti-alucinación  →  IntentGraph  →  ActionResult
   (audio thread, Vosk)     (audio thread)  (worker)     (worker)            (worker)
```

`IntentGraph` ([`app/graph/graph.py`](../app/graph/graph.py)) construye un `GraphContext` y recorre nodos con nombre. Cada nodo muta el contexto y devuelve el `GraphNode` siguiente (o `None` para terminar).

```
ROUTER ──▶ DECIDE ──(intent confiable)──▶ EXECUTE
              │
              └──(no intent / baja conf.)──▶ CLASSIFY ──▶ FACTS ──▶ AGENT_LOOP
                                                                       │
                                                                       ├──▶ EXECUTE (tool call resuelta)
                                                                       └──▶ FALLBACK ("no entendí")
```

| Nodo | Archivo | Rol |
|------|---------|-----|
| `RouterNode`   | [`graph/nodes/router.py`](../app/graph/nodes/router.py)     | Match determinístico de apps por alias; devuelve `Intent | None` |
| `DecisionNode` | [`graph/nodes/decision.py`](../app/graph/nodes/decision.py) | Gate: ¿el intent del router es lo bastante confiable? |
| `ClassifyNode` | [`graph/nodes/classify.py`](../app/graph/nodes/classify.py) | LLM chico (`qwen3:0.6b`) pre-filtra qué categorías de herramientas son relevantes |
| `FactsNode`    | [`graph/nodes/facts.py`](../app/graph/nodes/facts.py)       | Inyecta contexto runtime de las tools candidatas (perfiles del navegador, volumen actual, etc.) |
| `AgentLoopNode`| [`graph/nodes/agent_loop.py`](../app/graph/nodes/agent_loop.py) | Loop ReAct: LLM emite tool_calls → se ejecutan en paralelo → resultados vuelven al LLM → siguiente iteración o respuesta de texto final |
| `ToolNode`     | [`graph/nodes/tool.py`](../app/graph/nodes/tool.py)         | Ejecuta una `Intent` deterministica via `Tools` dispatcher |
| `FallbackNode` | [`graph/nodes/fallback.py`](../app/graph/nodes/fallback.py) | Terminal: "no entendí" |

## ReAct loop del agente

`AgentLoopNode` corre hasta `AGENT_MAX_ITERATIONS` (default 20, en práctica resuelve en 1–3):

1. El LLM ve el system prompt (`AgentPrompt` en [`app/prompts/agent.py`](../app/prompts/agent.py)), el comando del usuario, las tools candidatas (con sus schemas y contexto runtime), y los resultados de iteraciones previas.
2. El LLM emite `tool_calls` (function-calling de OpenAI). En la misma iteración corren en paralelo via `ThreadPoolExecutor`.
3. Los `ActionResult` vuelven como mensajes `tool` para la próxima iteración.
4. Cuando el LLM emite texto sin tool_calls, ese texto es la respuesta final.

**Early-exit**: si la primera iteración emite sólo herramientas "auto-explicativas" (definidas en `EARLY_EXIT_TOOLS` — `open_app`, `set_volume`, `set_brightness`, `screenshot`) y todas devuelven `ok=True`, el loop corta sin pedir una segunda iteración. El `ActionResult.message` de la primera herramienta de acción es la respuesta. Ahorra ~5-10 s por turno.

**SpeakTool**: el LLM decide cuándo hablar; lo invoca como una herramienta más en el mismo `tool_calls` que la acción. Las HARD RULES del prompt obligan a emitir `speak` junto a cualquier acción.

## Herramientas (`app/tools/`)

Una capacidad es una `Tool` (ABC) con tres métodos: `run(args) → ActionResult`, `describe() → ToolDefinition` (schema que ve el LLM), `context() → str` (datos runtime que el LLM ve junto al schema). El `Tools` dispatcher es el **registry + allowlist**: una llamada a una tool que no está registrada se rechaza, nunca corre.

| Tool | Archivo | Capacidad |
|------|---------|-----------|
| `AppsTool`       | [`tools/apps.py`](../app/tools/apps.py)            | Abrir apps del allowlist con perfil detectado en runtime |
| `SpeakTool`      | [`tools/speak.py`](../app/tools/speak.py)          | Encolar texto al TTS (`SpeechQueue`) |
| `VolumeTool`     | [`tools/device/volume.py`](../app/tools/device/volume.py) | Subir/bajar/setear/mute volumen del sistema |
| `BrightnessTool` | [`tools/device/brightness.py`](../app/tools/device/brightness.py) | Subir/bajar/setear brillo |
| `ScreenshotTool` | [`tools/media/screenshot.py`](../app/tools/media/screenshot.py) | Capturar pantalla / ventana activa / región |
| `FindTool`       | [`tools/system/find.py`](../app/tools/system/find.py)     | `find`-equivalente seguro (paths bajo `SAFE_PATHS`) |
| `GrepTool`       | [`tools/system/grep.py`](../app/tools/system/grep.py)     | `grep`-equivalente seguro |
| `ListProcessesTool` | [`tools/system/list_processes.py`](../app/tools/system/list_processes.py) | Listar procesos en ejecución (read-only) |
| `WhichTool`      | [`tools/system/which.py`](../app/tools/system/which.py)   | Resolver path absoluto de un comando |

**Las dos invariantes de seguridad:**
1. El LLM/router nunca generan comandos de shell — devuelven `ToolCall` tipados que se validan contra `ToolsEnum` + allowlists específicos por tool.
2. Texto crudo de Whisper jamás se pasa como argumento — se fuzzy-matchea contra conjuntos cerrados (apps/aliases, perfiles detectados en runtime, paths bajo `SAFE_PATHS`).

## Capa AI (`app/ai/`)

Dos backends detrás de `LLMService` (ABC), elegidos por la setting `ai_backend`:

- **`LocalLLM`** (default) — modelo servido por Ollama (default `qwen3:4b`), sin API key, GPU o CPU.
- **`OpenAILLM`** — modelo nano de OpenAI; sólo se instancia si `OPENAI_API_KEY` está en el entorno.

`get_ai_service()` es **local-first**: rechaza el backend externo sin key con `RuntimeError` en vez de hacer fallback silencioso (enviar datos fuera de la máquina es decisión explícita).

Además del agente, hay un `IntentClassifier` separado (`qwen3:0.6b` por defecto) que corre el `ClassifyNode` con un modelo más chico, `keep_alive` corto (30 s) para liberar VRAM tras un idle.

Ambos hablan el protocolo OpenAI function-calling (Ollama expone un endpoint compatible). La llamada compartida vive en [`app/ai/_client.py`](../app/ai/_client.py).

## Prompts (`app/prompts/`)

Los prompts del sistema **no se construyen en la capa AI**: viven en `app/prompts/` como builders puros.

- `AgentPrompt` ([`prompts/agent.py`](../app/prompts/agent.py)) — system prompt del agente del comando. Componente por componente: identidad, conversación, idioma de respuesta, uso del canal `tools`, ejemplos de voz (con few-shots), datos disponibles, guías de seguridad, info del sistema, y al final las **HARD RULES** (que el modelo ve en los últimos tokens, donde mejor las respeta).
- `ClassifyPrompt` ([`prompts/classify.py`](../app/prompts/classify.py)) — system prompt del clasificador. Fuerza una sola función `classify_intents` con `tool_choice`.

Cada prompt expone `messages()` (lista lista para mandar al cliente OpenAI) y `tool_schema()` / `tool_choice()` cuando hace falta. El **agente nunca recibe los schemas de tools como texto**: viajan por el parámetro nativo `tools=` del API.

## Pre-warm

Al arrancar, `prewarm_all()` ([`core/prewarm.py`](../app/core/prewarm.py)) corre en un daemon thread y dispara una pasada vacía al classifier, al agent y al TTS en paralelo. Esto carga modelos en VRAM antes del primer comando, evitando el spike de latencia inicial. `keep_alive` ([`consts/command/ai.py`](../app/consts/command/ai.py)) mantiene los modelos "hot" entre turnos: 10 min para el agente, 30 s para el classifier.

## Capa cliente (`app/client/`)

```
app/client/
├── components/
│   ├── window.py            MainWindow — dictado (frameless, draggable, paint manual)
│   ├── pill.py              Pill — píldora persistente de estado
│   ├── settings_window.py   SettingsWindow — modal de 3 pestañas, draggable
│   └── visualizer.py        BarVisualizer — visualizador de niveles de audio
├── consts/ui.py             dimensiones (WIN_WIDTH, CARD_H, NUM_BARS, ...)
├── styles/styles.py         constantes QSS (paleta dark, botones, tabs, ...)
├── i18n/
│   ├── labels.py            diccionarios ES + EN (~70 keys/idioma)
│   └── tr.py                tr(key, **fmt) con fallback ES → EN → key
└── utils/
    ├── vram.py              read_vram() via nvidia-smi + estimate_vram_load()
    ├── voices.py            list_voices() — instaladas + curadas Piper
    └── models_catalog.py    list_ollama_models() via /api/tags
```

**Reglas de la capa cliente:**
- Cualquier ventana frameless (MainWindow / Pill / SettingsWindow) **requiere** `WA_TranslucentBackground=True` + dibujar el fondo redondeado en `paintEvent`. Con `False` la WM dibuja un rectángulo opaco detrás y las esquinas se ven "chipped".
- Cualquier ventana frameless **requiere** los tres handlers `mousePressEvent` / `mouseMoveEvent` / `mouseReleaseEvent` para ser arrastrable. Wayland delega a `startSystemMove()`; xcb/macOS tracking manual con offset del cursor. Posición persistida en `QSettings` con una key única por ventana.

## Settings (`app/core/settings_manager.py`)

JSON en `~/.local/share/vox/settings.json`. Las claves van con sus defaults:

| Clave | Default | Dominio |
|-------|---------|---------|
| `language` | `"es"` | Idioma del audio (None = auto-detect) |
| `whisper_model` | `"medium"` | Tamaño del modelo Whisper |
| `wake_word` | `"transcription"` | Wake word para dictado |
| `command_wake_word` | `"friday"` | Wake word para comandos |
| `agent_model` | `"qwen3:4b"` | LLM que corre el agente |
| `classifier_model` | `"qwen3:0.6b"` | LLM chico que pre-filtra herramientas |
| `ai_backend` | `"local"` | `local` (Ollama) \| `openai` |
| `tts_enabled` | `true` | Activar voz Piper |
| `tts_voice` | `"en_GB-cori-high"` | Voz Piper a usar |
| `ui_language` | `"es"` | Idioma de la interfaz (ES / EN) |
| `pill_enabled` | `true` | Mostrar la píldora flotante |
| `pill_always_visible` | `true` | Auto-ocultar la píldora cuando inactivo |
| `show_notifications` | `true` | Notificaciones del sistema al ejecutar un comando |

Guardar settings emite `bridge.settings_changed`. El `Listener` reconstruye el reconocedor Vosk si cambia algún wake word, y encola un reload de modelo Whisper si cambia el `whisper_model`. La UI también consume esa señal: la `Pill` re-evalúa su visibilidad e idioma, el `MainWindow` re-traduce sus labels.

## Platform abstraction (`app/platform/`)

```
Platform (ABC)            os_name · copy_to_clipboard · notify · load_model · transcribe
                          play_beep · spawn · capabilities (volume, brightness, screenshot)
LinuxPlatform             wl-copy · notify-send · faster-whisper (CUDA → CPU fallback)
                          + capabilities Linux (wpctl, brightnessctl, grim/slurp)
MacOSPlatform             pbcopy · osascript · mlx-whisper (Metal + Neural Engine)
                          + capabilities macOS (osascript, screencapture)
```

`get_platform()` devuelve la instancia correcta según `sys.platform`. **Regla:** nada fuera de `app/platform/` importa herramientas específicas de OS. Lanzar apps es portable via `spawn(argv)`; el argv se construye desde `AppSpec.command(os_name, profile)`.

## Keyword detection

Vosk corre el modelo `vosk-model-small-en-us-0.15` con una **gramática restringida**:
```python
[wake_word, command_wake_word, "start recording", "stop recording", "[unk]"]
```
Sólo reconoce esas frases; el resto cae en `[unk]`. La gramática se reconstruye cuando cambia cualquier wake word (`Listener._init_recognizer`). Hay un debounce de 2 s (`_last_kw`) para evitar doble-disparo.

## Transcripción

- **Linux — faster-whisper** (CTranslate2): CUDA float16 → CPU int8 fallback. `vad_filter=True` y un `no_speech_threshold` más estricto cortan las alucinaciones de Whisper en la fuente.
- **macOS — mlx-whisper**: `mlx-community/whisper-{size}-mlx`, Metal + Neural Engine. `load_model()` hace un warm-up que descarga pesos y compila kernels Metal.

El `audio` que llega a `transcribe()` es siempre float32, mono, 16 kHz, normalizado a [-1, 1].

Hay un filtro anti-alucinación (`is_hallucination` en [`app/utils.py`](../app/utils.py)) que descarta frases típicas que Whisper inventa sobre silencio ("gracias por ver el video", "thanks for watching", etc.) **antes** de que entren al graph — el LLM nunca ve esos fantasmas.

## TTS (`app/tts/`)

Piper local. `SpeechQueue` ([`tts/base.py`](../app/tts/base.py)) corre un worker thread que recibe frases por queue, las sintetiza con `PiperTTS` y las reproduce con sounddevice. La frase se divide a nivel oración (regex sobre `.`, `,`, `?`, `!`, `;`) para que sentence N+1 ya esté medio sintetizada cuando termina la N — esconde la latencia de síntesis tras el playback.

Dos callbacks opcionales en el constructor de `SpeechQueue`: `on_speak_start(text)` y `on_speak_done()`. El `Listener` los engancha al `Bridge` para emitir `SystemState.SPEAKING` sin acoplar TTS a Qt directamente.

## i18n

`tr(key, **fmt)` resuelve el idioma activo (`SettingsManager.ui_language`) contra el diccionario en [`labels.py`](../app/client/i18n/labels.py). Fallback en cascada: idioma activo → inglés → la key misma. El idioma activo se setea con `set_active_language(lang)` al arrancar (en [`main.py`](../main.py)) y al guardar settings.

Las labels viven como keys jerárquicas (`pill.idle`, `settings.title`, `settings.help.agent_model`). Para sumar un idioma alcanza con replicar las keys en `LABELS["xx"]`.
