# Development Guide

## Estructura del proyecto

```
vox/
├── main.py                       entry point — cablea Qt, Bridge, Platform, Listener, MainWindow, Pill
├── app/
│   ├── ai/                       capa LLM (LocalLLM, OpenAILLM, IntentClassifier, factory)
│   ├── client/                   TODO el frontend (PyQt6)
│   │   ├── components/           window · pill · settings_window · visualizer
│   │   ├── consts/ui.py          dimensiones (WIN_WIDTH, CARD_H, NUM_BARS, ...)
│   │   ├── i18n/                 labels (ES + EN) + tr() con fallback
│   │   ├── styles/               constantes QSS
│   │   └── utils/                vram / voices / models_catalog (helpers para el SettingsWindow)
│   ├── consts/                   backend-only (sin imports de app.client)
│   │   ├── command/              ai (defaults LLM), intents, tools/ (registry, apps, gating)
│   │   ├── schemas/              tipos (Intent, ActionResult, ToolDefinition, GraphNode, SystemState, ...)
│   │   └── voice/                audio, keywords, models, platform
│   ├── core/                     runtime — listener (audio + worker thread), bridge (signals), settings_manager, prewarm
│   ├── graph/                    IntentGraph
│   │   └── nodes/                router, decision, classify, facts, agent_loop, tool, fallback
│   ├── platform/                 abstracción OS (base, linux, macos) + capabilities/
│   ├── prompts/                  AgentPrompt + ClassifyPrompt (builders puros)
│   ├── router/                   match determinístico texto → Intent
│   ├── tools/                    apps · profiles · speak · device/ · media/ · system/ · tools.py (dispatcher)
│   ├── tts/                      Piper TTS + SpeechQueue
│   └── utils.py                  clean_transcription · is_hallucination
├── requirements/                 requirements{,-macos,-linux-cuda,-dev}.txt
├── scripts/                      setup.sh · setup_mac.sh
├── service/                      vox.service · com.vox.plist (templates con PLACEHOLDER_*)
└── tests/                        pytest, por dominio (175+ tests deterministicos)
```

**Dependencia one-way:** `app.client.*` puede importar de `app.consts`, `app.core`, etc. — el backend nunca importa de `app.client`.

## Correr y testear

```bash
./.venv/bin/python main.py                       # correr
./.venv/bin/python -m pytest tests/ -q           # suite completa
./.venv/bin/python -m pytest tests/test_graph.py # un archivo
```

> Si tu venv es 3.14+, los deps dev se instalan con `./.venv/bin/python -m pip install -r requirements/requirements-dev.txt`. Si Whisper en CUDA se queja por libcublas, exportá `LD_LIBRARY_PATH=$VENV/lib/python3.X/site-packages/nvidia/cublas/lib:$LD_LIBRARY_PATH`.

Tests:
- **Deterministicos** — sin red, sin Ollama. `FakePlatform` + `FakeClassifier` en [`tests/conftest.py`](../tests/conftest.py) cubren todas las dependencias externas.
- **Por dominio** — un archivo por área (`test_graph`, `test_classifier`, `test_apps_tool`, `test_state`, `test_i18n`, `test_speak_tool`, ...).

## Agregar una herramienta nueva

Ejemplo: una tool `LOCK_SCREEN`. Cinco pasos.

**1. Registrar el `ToolsEnum`** en [`app/consts/command/tools/registry.py`](../app/consts/command/tools/registry.py):
```python
class ToolsEnum(StrEnum):
    OPEN_APP = "open_app"
    LOCK_SCREEN = "lock_screen"     # nuevo
```

Si la tool es "auto-explicativa" (el `ActionResult.message` ya es la respuesta perfecta y no necesita una segunda iteración del agente), sumala a `EARLY_EXIT_TOOLS` en el mismo archivo.

**2. Implementar la `Tool`** en `app/tools/system/lock_screen.py`:
```python
from app.consts.schemas import ActionResult, ToolDefinition, ToolsEnum
from app.platform import Platform
from app.tools.base import Tool

class LockScreenTool(Tool):
    name = ToolsEnum.LOCK_SCREEN

    def __init__(self, platform: Platform):
        self._platform = platform

    def run(self, args: dict[str, str]) -> ActionResult:
        # Validar argumentos acá; lo desconocido se rechaza.
        ...

    def describe(self) -> ToolDefinition:
        return ToolDefinition(
            name=self.name.value,
            description="Bloquea la pantalla.",
            parameters={"type": "object", "properties": {}, "required": []},
        )

    def context(self) -> str:
        return ""   # opcional: datos runtime que el LLM debería ver
```

Si la tool necesita capacidades OS nuevas, sumá un método al ABC `Platform` ([`app/platform/base.py`](../app/platform/base.py)) o una capability en `app/platform/capabilities/`. **Nunca** importes herramientas de OS fuera de `app/platform/`.

**3. Registrar en el dispatcher** ([`app/tools/tools.py`](../app/tools/tools.py)):
```python
self._tools = {t.name: t for t in (
    AppsTool(platform),
    SpeakTool(speech),
    LockScreenTool(platform),    # nuevo
    ...
)}
```

Eso la suma al allowlist (lo no registrado se rechaza), a `definitions()` y a `context()`.

**4. Gating** ([`app/consts/command/tools/gating.py`](../app/consts/command/tools/gating.py)) para que el `ClassifyNode` ofrezca la tool al LLM cuando detecta keywords relevantes:
```python
class IntentEnum(StrEnum):
    OPEN_APP = "open_app"
    LOCK_SCREEN = "lock_screen"     # nueva categoría
    ...

INTENT_KEYWORDS[IntentEnum.LOCK_SCREEN] = ("bloquear", "bloqueá", "lock", "lock screen")
INTENT_TOOLS[IntentEnum.LOCK_SCREEN]   = (ToolsEnum.LOCK_SCREEN,)
```

Si no agregás keywords, el classifier puede no detectar la categoría y caer en "ofrecer todas las tools" — funciona pero pierde precisión.

**5. Tests** en `tests/test_lock_screen.py` (mismo patrón que [`test_apps_tool.py`](../tests/test_apps_tool.py)): instanciá con `fake_platform`, verificá que `run()` ejecuta el side-effect esperado, que el schema de `describe()` es válido, y que un input fuera del allowlist se rechaza.

## Agregar un backend de IA

1. Sumá un valor a `AIBackend` ([`app/consts/schemas/ai.py`](../app/consts/schemas/ai.py)).
2. Hacé una clase que herede `LLMService` ([`app/ai/base.py`](../app/ai/base.py)) — si habla protocolo OpenAI, reusá `chat_via_openai` de [`app/ai/_client.py`](../app/ai/_client.py). Si no, implementá `chat(messages, tools, tool_choice)` devolviendo un `ChatResponse` con parseo defensivo (tool names fuera de `ToolsEnum` → ignorar, args no-parseables → `{}`).
3. Cableá en [`app/ai/factory.py`](../app/ai/factory.py). **Regla:** si requiere credencial y no está, `raise RuntimeError`. Nunca fallback silencioso.
4. Tests en [`tests/test_ai.py`](../tests/test_ai.py) con un cliente stand-in (sin red).

## Agregar un idioma de transcripción

Whisper es multilingüe; basta con exponerlo en la UI:

1. Sumá la tupla `(code, "Nombre")` a `LANGUAGES` en [`app/consts/voice/models.py`](../app/consts/voice/models.py).
2. Aparece automáticamente en el combo del SettingsWindow (tab Transcripción).

Vosk (keyword detection) usa un modelo en inglés porque las wake words son palabras inglesas; cambiar eso es otra discusión (modelo Vosk distinto + gramática distinta).

## Agregar un idioma de UI (i18n)

1. Sumá la entrada al diccionario `LABELS` en [`app/client/i18n/labels.py`](../app/client/i18n/labels.py) replicando TODAS las keys del español/inglés.
2. Sumá `(code, "Nombre")` a `UI_LANGUAGES` en el mismo archivo. El nombre debe estar en el idioma propio (`"Português"`, `"Français"`, etc.) — convención estándar.
3. Aparece automáticamente en el combo del SettingsWindow (tab Interfaz).

El test [`tests/test_i18n.py`](../tests/test_i18n.py) tiene una verificación de completitud (`test_es_en_have_same_keys`) que se rompe si te falta alguna key — copiá el mismo patrón para el idioma nuevo.

## Agregar un modelo Whisper

1. Sumá el tamaño a `WHISPER_MODELS` en [`app/consts/voice/models.py`](../app/consts/voice/models.py) (aparece en la UI).
2. **macOS:** sumá el repo a `MLX_REPOS` en [`app/consts/voice/platform.py`](../app/consts/voice/platform.py) (`mlx-community/whisper-<size>-mlx`).
3. **Linux:** `faster-whisper` descarga por nombre automáticamente.
4. Cambiar el modelo en runtime dispara reload en el worker thread (`Listener.on_settings_changed` → job `reload_model`).

## Agregar una voz TTS (Piper)

1. Sumá el voice id (formato `<lang>_<region>-<voice>-<quality>`) al tuple `_SUGGESTED` en [`app/client/utils/voices.py`](../app/client/utils/voices.py).
2. Aparece en el combo del SettingsWindow con el label formateado por `display_label()` (`"es-MX · claude (high)"`).
3. Piper descarga la voz la primera vez que se invoca.

## Cambiar el backend de transcripción

Implementá el ABC `Platform` ([`app/platform/base.py`](../app/platform/base.py)) — `load_model`, `transcribe`, `copy_to_clipboard`, `notify`, `os_name` — y devolvelo desde `get_platform()`. El audio que llega a `transcribe()` es float32, mono, 16 kHz, [-1, 1]. Los chequeos de RMS/duración pasan en `Listener._transcribe()`.

## Agregar un componente UI

Convenciones obligatorias para cualquier ventana frameless nueva (replicá del MainWindow / Pill):

1. **Translucent background + paint manual.** `setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)` + dibujar el fondo redondeado en `paintEvent` con `QPainterPath.addRoundedRect`. Con `False` la WM dibuja un rectángulo opaco detrás y las esquinas se ven cortadas.

2. **Tres handlers de mouse para drag.** `mousePressEvent` / `mouseMoveEvent` / `mouseReleaseEvent`. Wayland delega a `windowHandle().startSystemMove()`; xcb/macOS tracking manual con offset del cursor.

3. **Persistir posición.** `QSettings(APP_NAME, APP_VERSION)` con una key única por ventana (`pos`, `pill_pos`, `settings_window_pos`).

4. **Consumir `bridge.settings_changed`** si el componente muestra labels traducibles, para re-aplicar `tr()` al cambiar idioma.

5. **Strings via `tr("key")`** — nunca hardcodear texto. Si la key no existe en `LABELS`, agregala en ES + EN.

## Tuning de calidad de transcripción

| Dónde | Knob | Efecto |
|-------|------|--------|
| `Listener._transcribe()` | `rms < 0.001` | descarta silencio |
| `app/platform/linux.py` | `vad_filter` / `no_speech_threshold` | filtra no-habla / alucinaciones |
| `app/consts/voice/audio.py` | `CHUNK_DURATION` | tamaño de chunk streaming (latencia vs requests) |
| `app/consts/voice/audio.py` | `COMMAND_SILENCE_DURATION` | cuándo termina la captura de comando |
| `app/utils.py` | `WHISPER_HALLUCINATIONS` | frases descartadas como ruido fantasma |

## Settings y persistencia

`SettingsManager` ([`app/core/settings_manager.py`](../app/core/settings_manager.py)) carga/guarda JSON en `~/.local/share/vox/settings.json`. Para sumar una setting nueva:

1. Sumá la key a `DEFAULTS` con su default.
2. Sumá la `@property` correspondiente.
3. (Opcional) exponé un control en el `SettingsWindow` con su entrada i18n y su `settings.help.<key>` tooltip.
4. (Opcional) si requiere hot-reload, conectate a `bridge.settings_changed` desde el componente que la consume.

## Files de servicio

`service/*.{service,plist}` son templates con strings `PLACEHOLDER_*` que los setup scripts reemplazan con `sed`. **Editá los templates, no las copias instaladas.**

## Debugging

```bash
journalctl --user -u vox -f     # Linux: logs del servicio    (macOS: tail ~/Library/Logs/vox.log)
./.venv/bin/python main.py      # stdout verbose
```

Líneas útiles para grep:
- `[*] Vosk grammar: [...]` — gramática activa de Vosk.
- `[*] Wake word detected: ...` / `[*] Jarvis listening for a command...` — disparos del wake word.
- `[*] Command heard: '...'` — qué transcribió Whisper.
- `[*] Command result: ok=... | ...` — resultado final.
- `[*] Pre-warm * ready in N ms` — modelos calientes.
- `[!]` — errores (worker, LLM, TTS, reload).
