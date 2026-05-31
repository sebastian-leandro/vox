# Architecture

## Visión general

Vox es una app single-process, single-user. Un solo pipeline de audio alimenta dos flujos: **dictado** (texto → portapapeles) y **comandos** (texto → herramienta que hace algo).

El código vive en **tres paquetes** con una frontera neutral entre ellos:

| Paquete | Qué es | Qt |
|---------|--------|----|
| `backend/` | El cerebro: audio, AI, graph, tools, TTS, platform, prompts. | **NO** — cero Qt, cero imports de `client`. |
| `contracts/` | Vocabulario de la frontera: `events.py` (dataclasses frozen) + `enums.py` (`SystemState`). | NO — cero Qt, cero numpy. |
| `client/` | **TODA** la UI: QML, viewmodels, adapter Qt, i18n. | Sí — único lugar con PyQt6/QML. |

**Frontera (one-way):** `backend` publica eventos tipados (`contracts.events`) a un `EventBus`. `client` se suscribe y los adapta a Qt. `client → backend` puede importar; **`backend` nunca importa `client`**. Esto permite cambiar la UI (Qt hoy, web/Rust mañana sobre IPC) sin tocar el cerebro.

```
main.py
  ├── QApplication        Qt event loop (main thread)
  ├── SettingsManager     JSON persistido en ~/.local/share/vox/
  ├── EventBus            backend/bus.py — costura neutral (sin Qt)
  ├── QtBridge            client/qt_adapter.py — re-emite eventos del bus como signals Qt
  ├── Platform            abstracción de OS (clipboard, notify, transcribe, spawn, capabilities)
  ├── Listener            audio + keyword detection (daemon thread) + worker thread interno
  ├── IntentGraph         cerebro del comando — router → classify → facts → agent loop
  └── QmlSurface          la única ventana morphing (Dynamic Island) — QML
```

`main.main()` cablea: `bus = EventBus()` → `bridge = QtBridge()` → `bus.subscribe(bridge.on_event)` → `Listener(bus, settings, platform)` → `QmlSurface(settings, bridge)`.

## La frontera backend ↔ UI

```
backend (audio/worker threads)            client (GUI thread)
─────────────────────────────             ──────────────────────────
Listener / IntentGraph / TTS              SurfaceViewModel / SettingsViewModel
   │ emit_*()                                 ▲ slots conectados a signals Qt
   ▼                                           │
EventBus.publish(event)  ──subscribe──▶  QtBridge.on_event(event)
  (contracts.events, sin Qt)               match event → self.<signal>.emit(...)
```

- **`EventBus`** ([`backend/bus.py`](../backend/bus.py)): `subscribe(handler)` + `publish(event)`. Llama a cada handler **sincrónicamente, en el thread que publica** (audio/worker). Expone `emit_*` tipados (espejan los viejos nombres de `Bridge`): `emit_start_recording`, `emit_wake_up`, `emit_command_listening`, `emit_command_result`, `emit_state_changed`, etc.
- **`contracts.events`** ([`contracts/events.py`](../contracts/events.py)): dataclasses `frozen=True, slots=True`, todas backend→UI: `StartRecording`, `StopRecording`, `WakeUp`, `CommandListening`, `ModelLoading`, `ModelReady`, `AudioChunk(data)`, `TextChunk(text)`, `FinalDone(text)`, `CommandResult(raw_text, ok, message)`, `StateChanged(state, details)`.
- **`QtBridge`** ([`client/qt_adapter.py`](../client/qt_adapter.py)): único punto donde los eventos tocan Qt. `on_event(event)` hace `match` y re-emite cada uno como un `pyqtSignal` del mismo nombre/forma. Emitir una signal desde otro thread es seguro: Qt la encola al thread del receptor (widgets viven en el GUI thread).

**Dos señales NO vienen del bus** (las define `QtBridge` directo):
- `settings_changed` — **UI→backend**: la emite el diálogo de settings al GUARDAR; `main.py` la cablea a `listener.on_settings_changed`.
- `preview_changed` — **UI→UI only**: el diálogo de settings la emite mientras editás para que la surface live-aplique prefs visuales baratas (visibilidad de la píldora, idioma); el backend NO la escucha (sin reload de grammar/modelo).

## Threading model

```
Main thread (Qt)        Audio thread             Worker thread
─────────────────       ────────────────────     ───────────────────────────────
event loop + UI         sounddevice callback     consumidor de la cola
deliver de signals      Vosk keyword detection   Whisper transcribe (final/comando)
                        VAD + buffers            IntentGraph.run() (LLM, tools)
                        publica eventos al bus    reload de modelo Whisper

                        TTS thread (vox-tts)     Prewarm thread (vox-prewarm, daemon)
                        ───────────────          ──────────────────────────────
                        sd.play() bloqueante     pre-calienta classifier + agent + TTS
                        on_speak_start/done      al arrancar (1 ejecución)
```

El audio thread no bloquea: trabajo pesado (Whisper, LLM, reload) se encola al worker (`Listener._work_q`). Todo lo que llega a la UI pasa por el bus → `QtBridge` → signals (Qt entrega en el GUI thread). Tocar widgets fuera del main thread crashea, por eso TTS y audio nunca tocan QML directo.

## Los dos flujos

```
"transcription"  ──wake word (dictado)───▶  DICTADO: start/stop recording → Whisper → portapapeles
"friday"         ──wake word (comando)────▶  COMANDO: capturar una frase (VAD) → Whisper → IntentGraph
                   (command_wake_word configurable, default 'friday')
```

Mientras se captura un comando, Vosk pausa la detección de wake words (el micrófono está "prestado": `_cmd_active` toma el callback). La captura termina con ~0.8 s de silencio (`COMMAND_SILENCE_DURATION` en [`backend/consts/voice/audio.py`](../backend/consts/voice/audio.py)). No hay branding 'Jarvis' — el modo comando referencia siempre el `command_wake_word` configurado.

## Estados del sistema

Máquina de estados explícita (`SystemState` en [`contracts/enums.py`](../contracts/enums.py)):

```
IDLE → WAKE_READY → RECORDING → TRANSCRIBING → IDLE                 (dictado)
IDLE → COMMAND_LISTENING → COMMAND_PROCESSING → [SPEAKING] → IDLE   (comando)
       MODEL_LOADING                                                  (recarga)
```

- El backend publica cada transición vía `bus.emit_state_changed(state, details)` → evento `StateChanged` → `QtBridge.state_changed` (`pyqtSignal(object, object)` = `(SystemState, dict | None)`). La surface consume esta señal para colorear el dot y el label de la píldora.
- **Enum plano (sin jerarquía):** gana el último estado emitido. `SPEAKING` se monta "encima" del estado en curso (el TTS corre en su propio thread y puede arrancar mientras el graph sigue). `Listener._on_tts_start` emite `SPEAKING` **sin** mutar `self._state`; `_on_tts_done` re-emite `self._state` para que la UI vuelva a `COMMAND_PROCESSING` (graph activo) o `IDLE` (graph terminado).

## Pipeline de un comando

```
🎤 wake word de comando  →  captura VAD  →  Whisper  →  anti-alucinación  →  IntentGraph  →  ActionResult
   (audio thread, Vosk)     (audio thread)  (worker)     (worker)            (worker)
```

`IntentGraph` ([`backend/graph/graph.py`](../backend/graph/graph.py)) construye un `GraphContext` y recorre nodos con nombre. Cada nodo muta el contexto y devuelve el `GraphNode` siguiente (o `None` para terminar). `_do_command` ([`backend/core/listener.py`](../backend/core/listener.py)) descarta alucinaciones (`is_hallucination`) **antes** del graph, corre `graph.run(text)`, notifica el `ActionResult.message` y publica `CommandResult`.

```
ROUTER ──▶ DECIDE ──(intent confiable)──▶ EXECUTE          [ruta determinística — DESHABILITADA]
              │
              └──(no intent / baja conf.)──▶ CLASSIFY ──▶ FACTS ──▶ LLM (AgentLoop)
                                                                       │
                                                                       ├──▶ EXECUTE (tool call resuelta)
                                                                       └──▶ FALLBACK ("no entendí")
```

> **Router determinístico deshabilitado a propósito.** `router.resolve()` ([`backend/router/router.py`](../backend/router/router.py)) devuelve `None` — el matcher (alias + markers fuzzy + gate de verbos de búsqueda) queda preservado pero inalcanzable. Generaba falsos positivos. Hoy **todo comando pasa por el LLM**: `RouterNode` (intent=None) → `DecisionNode` (siempre CLASSIFY) → `ClassifyNode` → `FactsNode` → `AgentLoopNode`. `GraphNode.EXECUTE` / `ToolNode` son código muerto mientras el router esté off. La rama determinística es el diseño previsto/futuro. Tests de regresión en [`tests/test_router.py`](../tests/test_router.py) (hoy skipped).

| Nodo | Archivo | Rol |
|------|---------|-----|
| `RouterNode`   | [`graph/nodes/router.py`](../backend/graph/nodes/router.py)     | Match determinístico de apps por alias; **deshabilitado** — `resolve()` siempre `None` |
| `DecisionNode` | [`graph/nodes/decision.py`](../backend/graph/nodes/decision.py) | Gate: ¿el intent del router es confiable? Con router off, siempre cae a CLASSIFY |
| `ClassifyNode` | [`graph/nodes/classify.py`](../backend/graph/nodes/classify.py) | LLM chico (`qwen3:0.6b`): forced-tool-call para elegir qué categorías de tools son relevantes |
| `FactsNode`    | [`graph/nodes/facts.py`](../backend/graph/nodes/facts.py)       | Inyecta contexto runtime de las tools candidatas (`Tools.facts()`: perfiles del navegador, volumen actual…) |
| `AgentLoopNode`| [`graph/nodes/agent_loop.py`](../backend/graph/nodes/agent_loop.py) | Registrado bajo `GraphNode.LLM`. Loop ReAct: LLM emite tool_calls → ejecutan en paralelo → resultados vuelven → siguiente iteración o texto final |
| `ToolNode`     | [`graph/nodes/tool.py`](../backend/graph/nodes/tool.py)         | `GraphNode.EXECUTE`: ejecuta una `Intent` determinística (código muerto mientras el router esté off) |
| `FallbackNode` | [`graph/nodes/fallback.py`](../backend/graph/nodes/fallback.py) | Terminal: "no entendí" |

## ReAct loop del agente

`AgentLoopNode` corre hasta `AGENT_MAX_ITERATIONS` (default 20, en práctica 1–3):

1. El LLM ve el system prompt (`AgentPrompt` en [`backend/prompts/agent.py`](../backend/prompts/agent.py)), el comando, las tools candidatas (schemas + contexto runtime) y resultados previos.
2. Emite `tool_calls` (function-calling OpenAI). Corren en paralelo via `ThreadPoolExecutor`.
3. Los `ActionResult` vuelven como mensajes `tool` para la próxima iteración.
4. Texto sin tool_calls = respuesta final.

- **Early-exit:** si la primera iteración emite sólo tools "auto-explicativas" (`EARLY_EXIT_TOOLS`: `open_app`, `set_volume`, `set_brightness`, `screenshot`) y todas dan `ok=True`, el loop corta. Ahorra ~5-10 s/turno.
- **SpeakTool:** el LLM decide cuándo hablar; lo invoca como una tool más en el mismo `tool_calls`. Las HARD RULES del prompt obligan a emitir `speak` junto a cualquier acción. El `Listener` ya **no** auto-narra el resultado.

## Herramientas (`backend/tools/`)

Una capacidad es una `Tool` (ABC) con `run(args) → ActionResult` y `describe() → ToolDefinition` (schema que ve el LLM), más el hook opcional `facts() → str`. El `Tools` dispatcher es el **registry + allowlist**: arma `registered: list[Tool]` y agrega `SpeakTool(platform, speech)` sólo cuando `speech` no es `None` (runs headless/test lo omiten). Una tool no registrada se rechaza, nunca corre.

| Tool | Archivo | Capacidad |
|------|---------|-----------|
| `AppsTool`       | [`tools/apps.py`](../backend/tools/apps.py)            | Abrir apps del allowlist con perfil detectado en runtime |
| `SpeakTool`      | [`tools/speak.py`](../backend/tools/speak.py)          | Encolar texto al TTS (`SpeechQueue`) |
| `VolumeTool`     | [`tools/device/volume.py`](../backend/tools/device/volume.py) | Subir/bajar/setear/mute volumen del sistema |
| `BrightnessTool` | [`tools/device/brightness.py`](../backend/tools/device/brightness.py) | Subir/bajar/setear brillo |
| `ScreenshotTool` | [`tools/media/screenshot.py`](../backend/tools/media/screenshot.py) | Capturar pantalla / ventana activa / región |
| `FindTool`       | [`tools/system/find.py`](../backend/tools/system/find.py)     | `find`-equivalente seguro (paths bajo `SAFE_PATHS`) |
| `GrepTool`       | [`tools/system/grep.py`](../backend/tools/system/grep.py)     | `grep`-equivalente seguro |
| `ListProcessesTool` | [`tools/system/list_processes.py`](../backend/tools/system/list_processes.py) | Listar procesos (read-only) |
| `WhichTool`      | [`tools/system/which.py`](../backend/tools/system/which.py)   | Resolver path absoluto de un comando |

**Dos invariantes de seguridad:**
1. El LLM/router nunca generan shell — devuelven `ToolCall` tipados validados contra `ToolsEnum` + allowlists por tool.
2. Texto crudo de Whisper jamás se pasa como argumento — se fuzzy-matchea contra conjuntos cerrados (apps/aliases, perfiles detectados en runtime, paths bajo `SAFE_PATHS`).

## Capa AI (`backend/ai/`)

Dos backends detrás de `LLMService` (ABC), elegidos por la setting `ai_backend`:

- **`LocalLLM`** (default) — modelo servido por Ollama (default `qwen3:4b`), sin API key.
- **`OpenAILLM`** — sólo se instancia si `OPENAI_API_KEY` está en el entorno.

`get_ai_service()` ([`backend/ai/factory.py`](../backend/ai/factory.py)) es **local-first**: rechaza el backend externo sin key con `RuntimeError`, nunca fallback silencioso. Para backend `local` lee `settings.agent_model` / `settings.classifier_model` (el picker de Settings es efectivo); `openai` ignora esos nombres y usa `DEFAULT_OPENAI_MODEL`. `listener.py` pasa esos settings a las factories.

`IntentClassifier` separado (`qwen3:0.6b`) corre el `ClassifyNode`, `keep_alive` corto (30 s). Ambos hablan OpenAI function-calling (Ollama expone endpoint compatible); la llamada compartida vive en [`backend/ai/_client.py`](../backend/ai/_client.py).

## Prompts (`backend/prompts/`)

Los system prompts **no se construyen en la capa AI**: viven en `backend/prompts/` como builders puros.

- `AgentPrompt` ([`prompts/agent.py`](../backend/prompts/agent.py)) — identidad, conversación, idioma, uso del canal `tools`, few-shots, datos disponibles, seguridad, info del sistema y al final las **HARD RULES**.
- `ClassifyPrompt` ([`prompts/classify.py`](../backend/prompts/classify.py)) — fuerza `tool_choice = {"type":"function","function":{"name":"classify_intents"}}`.

Cada prompt expone `messages()` y `tool_schema()` / `tool_choice()`. El agente nunca recibe los schemas como texto: viajan por el parámetro nativo `tools=` del API.

## Pre-warm

Al arrancar, `Listener` lanza un daemon thread (`vox-prewarm`) que corre `prewarm_all()` ([`backend/core/prewarm.py`](../backend/core/prewarm.py)): pasada vacía al classifier, al agent y al TTS en paralelo → modelos en VRAM antes del primer comando. `keep_alive` ([`backend/consts/command/ai.py`](../backend/consts/command/ai.py)) los mantiene hot: 10 min agente, 30 s classifier.

## Capa cliente (`client/`)

UI = **una sola surface morphing** (estilo Dynamic Island), NO ventanas separadas de píldora + dictado (eliminadas).

```
client/
├── qt_adapter.py          QtBridge — suscribe al EventBus, re-emite eventos como signals Qt
├── qml_surface.py         QmlSurface — dueño del engine + SurfaceViewModel + input MASK
├── qml_settings.py        QmlSettings — diálogo de settings (engine + SettingsViewModel)
├── viewmodels/
│   ├── surface_vm.py       SurfaceViewModel — lógica de la surface (testable; el .qml es presentación)
│   └── settings_vm.py      SettingsViewModel — save/cancel/preview + polling de VRAM
├── window/__init__.py     load_surface_window() — elige layer-shell vs classic en runtime
├── qml/
│   ├── SurfaceContent.qml  el diseño de la surface (vive UNA sola vez)
│   ├── LayerShellWindow.qml  wrapper Wayland + wlr-layer-shell
│   ├── ClassicWindow.qml     wrapper X11/macOS/GNOME (frameless + WindowStaysOnTopHint)
│   ├── SettingsWindow.qml    diálogo de settings (tabs, paleta dark)
│   └── SettingsCombo/Field/Toggle/InfoDot/Toggle.qml
├── consts/ui.py           NUM_BARS, dimensiones
├── i18n/                  labels.py (ES+EN) + tr.py
└── utils/                 vram.py, voices.py, models_catalog.py
```

### La surface morphing

- `SurfaceContent.qml` morfa entre una píldora idle content-hugging (texto de estado live + engranaje al hover) y una tarjeta de dictado. `SurfaceViewModel.mode` ∈ `{idle, dictation, loading}` es lo que QML anima.
- El dot colapsado refleja el `SystemState` live (color + label vía `dotColor` / `pillStateText`); el contenido de dictado viene de las signals granulares (`wake_up`, `start/stop_recording`, `text_chunk`, `final_done`).
- **Fin de dictado:** tras `FinalDone`, la surface **colapsa directo a la píldora idle** (`_set_final` pone `_expanded=False`). El backend ya copió el transcript al portapapeles en `listener._do_final`; no hay tarjeta "done + copy".
- **Input mask:** la ventana es un contenedor transparente de tamaño fijo más grande que el `island` visible (carga drop shadow en el margen). `QmlSurface._apply_mask` aplica un `QRegion` que sigue al `island` mientras anima/oculta → el margen queda click-through (sombra = visual only). Sentinela de 1px cuando `surfaceVisible` es False.

### Window backends (cross-platform)

`load_surface_window(engine)` ([`client/window/__init__.py`](../client/window/__init__.py)) elige por **capacidad, no por OS name**:

| Backend | QML | Cuándo |
|---------|-----|--------|
| `layershell` | `LayerShellWindow.qml` | Wayland nativo + wlr-layer-shell (KWin/sway/Hyprland). Top-anchor real + always-on-top sobre fullscreen. |
| `classic` | `ClassicWindow.qml` | X11, macOS, Wayland-sin-layer-shell (GNOME/Mutter). Frameless tool window al top-center. |

- En Wayland intenta layer-shell primero y cae a classic si el `import org.kde.layershell` falla (no se puede condicionar un import QML). En X11/macOS va directo a classic.
- `VOX_OVERLAY_BACKEND=classic|layershell` fuerza uno.
- pip-PyQt6 trae su propio Qt; `_add_system_qml_paths` agrega rutas candidatas del plugin LayerShellQt del sistema por distro (Arch/Debian/Fedora) + honra `QML_IMPORT_PATH`.

### Settings (diálogo QML)

`QmlSettings` ([`client/qml_settings.py`](../client/qml_settings.py)) se crea fresco al clickear el engranaje. `SettingsWindow.qml` usa el estilo **Basic Controls** (`QT_QUICK_CONTROLS_STYLE=Basic`) + paleta dark, tabs con underline deslizante, `Toggle` custom, VRAM live, "test voice" inline de TTS. El QML maneja save/cancel vía la VM (`vm.save()` persiste + recarga backend; `vm.cancel()` revierte prefs live-aplicadas) y se cierra solo — no hay `exec()` bloqueante. Mientras está abierto, `vm.start()/stop()` hace polling de nvidia-smi.

> El viejo `settings_window.py` de QtWidgets fue **eliminado**.

## Settings (`backend/core/settings_manager.py`)

JSON en `~/.local/share/vox/settings.json`. Claves con sus defaults:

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
| `tts_voice` | `"en_GB-cori-high"` | Voz Piper (prefijo = `tts_language`) |
| `ui_language` | `"es"` | Idioma de la interfaz (ES / EN) |
| `pill_enabled` | `true` | Mostrar la píldora idle |
| `pill_always_visible` | `true` | Mantener visible la píldora cuando inactivo |
| `show_notifications` | `true` | Notificaciones del sistema al ejecutar un comando |

Guardar emite `bridge.settings_changed` (UI→backend): el `Listener.on_settings_changed` reconstruye el reconocedor Vosk si cambia algún wake word y encola un reload de Whisper si cambia `whisper_model`. La surface re-renderiza vía `settings_changed` / `preview_changed` (idioma, visibilidad de la píldora) sin reload.

## Platform abstraction (`backend/platform/`)

```
Platform (ABC)            os_name · copy_to_clipboard · notify · load_model · transcribe
                          play_beep · spawn · capabilities (volume, brightness, screenshot)
LinuxPlatform             wl-copy · notify-send · faster-whisper (CUDA → CPU fallback)
                          + capabilities Linux (KDE/Wayland): volume wpctl (PipeWire),
                          brightness kscreen-doctor (DDC/CI) → fallback brightnessctl,
                          screenshot spectacle + magick (crop) + wl-copy
MacOSPlatform             pbcopy · osascript · mlx-whisper (Metal + Neural Engine)
                          + capabilities macOS (osascript, screencapture)
```

`get_platform()` devuelve la instancia según `sys.platform`. **Regla:** nada fuera de `backend/platform/` importa herramientas de OS. Lanzar apps es portable via `spawn(argv)`; el argv sale de `AppSpec.command(os_name, profile)`.

> **Limitación conocida (no implementado).** Las capabilities Linux asumen **KDE + Wayland** (`spectacle`, `kscreen-doctor`, `wl-copy`). En GNOME/XFCE/wlroots degrada a un `ActionResult` de error. A futuro: detectar entorno/binarios en runtime en vez de hardcodear KDE.

## Keyword detection

Vosk corre `vosk-model-small-en-us-0.15` con **gramática restringida** (`Listener._init_recognizer`):
```python
[wake_word, command_wake_word, *START_KEYWORDS, *STOP_KEYWORDS, "[unk]"]
```
Sólo reconoce esas frases; el resto cae en `[unk]`. La gramática se reconstruye cuando cambia cualquier wake word. Debounce de 2 s (`_last_kw`) contra doble-disparo.

## Transcripción

- **Linux — faster-whisper** (CTranslate2): CUDA float16 → CPU int8 fallback. `vad_filter=True` + `no_speech_threshold` estricto cortan alucinaciones en la fuente.
- **macOS — mlx-whisper**: `mlx-community/whisper-{size}-mlx`, Metal + Neural Engine. `load_model()` hace warm-up.

El audio que llega a `transcribe()` es float32, mono, 16 kHz, normalizado a [-1, 1]. Filtro anti-alucinación (`is_hallucination` en [`backend/utils.py`](../backend/utils.py)) descarta frases típicas que Whisper inventa sobre silencio **antes** del graph.

## TTS (`backend/tts/`)

Piper local. `SpeechQueue` ([`backend/tts/base.py`](../backend/tts/base.py)) corre un worker thread (`vox-tts`): recibe frases por queue, sintetiza con `PiperTTS`, reproduce con sounddevice. Corta a nivel oración (regex tras `.` `!` `?` `;` `:` `,`) para que la oración N+1 ya esté medio sintetizada cuando termina la N. Dos callbacks: `on_speak_start(text)` / `on_speak_done()` — el `Listener` los engancha para emitir `SystemState.SPEAKING` por el bus sin acoplar TTS a Qt.

## i18n

`tr(key, **fmt)` resuelve el idioma activo (`SettingsManager.ui_language`) contra [`client/i18n/labels.py`](../client/i18n/labels.py). Fallback en cascada: idioma activo → inglés → la key. Se setea con `set_active_language(lang)` al arrancar ([`main.py`](../main.py), antes del primer paint) y al guardar settings. Keys jerárquicas (`pill.idle`, `settings.title`). Sumar idioma = replicar keys en `LABELS["xx"]`.
