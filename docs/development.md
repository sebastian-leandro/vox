# Development Guide

Cómo extender Vox. Rutas reales, comandos reales. La arquitectura conceptual está en [`docs/architecture.md`](architecture.md).

## Estructura del proyecto

El antiguo paquete único `app/` está partido en tres top-level:

```
vox/
├── main.py            entry — arma EventBus, QtBridge (bus.subscribe(bridge.on_event)),
│                      Listener(bus, settings, platform), QmlSurface(settings, bridge)
├── backend/           CORE sin Qt. Nunca importa de client/.
│   ├── ai/            LocalLLM (Ollama) · OpenAI · IntentClassifier · factory
│   ├── graph/         IntentGraph + nodes/ (classify · facts · agent_loop · tool · fallback)
│   ├── router/        match determinístico texto→Intent (DESHABILITADO a propósito: falsos positivos)
│   ├── tools/         allowlist tipado: apps.py · speak.py · device/ · media/ · system/ · tools.py (dispatcher) · base.py
│   ├── tts/           Piper · SpeechQueue · preview.py
│   ├── platform/      base · linux · macos + capabilities/ {volume, brightness, screenshot}
│   ├── core/          listener.py (audio + worker thread) · settings_manager.py · prewarm.py
│   ├── prompts/       builders de system-prompt (NO el cliente de IA)
│   ├── consts/        voice/ · command/ (ai, intents, tools/) · schemas/
│   ├── bus.py         EventBus
│   └── utils.py       clean_transcription · is_hallucination
├── contracts/         tipos neutrales de frontera: events.py · enums.py (SystemState)
├── client/            TODO Qt/QML. Importa de backend/, nunca al revés.
│   ├── qt_adapter.py  QtBridge: se suscribe al EventBus, re-emite eventos como señales Qt
│   ├── qml_surface.py QmlSurface: dueño del engine + SurfaceViewModel
│   ├── qml_settings.py QmlSettings: dueño del engine del diálogo
│   ├── viewmodels/    surface_vm.py · settings_vm.py
│   ├── qml/           SurfaceContent.qml · {LayerShell,Classic}Window.qml · SettingsWindow.qml
│   │                  + SettingsCombo/Field/Toggle.qml · InfoDot.qml · Toggle.qml
│   ├── window/        __init__.py — load_surface_window() elige layer-shell vs classic en runtime
│   ├── i18n/          labels.py (LABELS + UI_LANGUAGES) · tr.py (tr() con fallback)
│   ├── consts/        dimensiones / estilo del frontend
│   └── utils/         vram · voices · models_catalog (helpers del SettingsWindow)
├── requirements/      requirements{,-macos,-linux-cuda,-dev}.txt
├── service/           vox.service · com.vox.plist (templates con PLACEHOLDER_*)
└── tests/             pytest deterministico, por dominio (~220 tests)
```

**Dependencia one-way:** `client/` importa de `backend/` y `contracts/`. El backend NUNCA importa de `client/`.
La frontera son los `contracts/events.py` que el backend publica al EventBus; `QtBridge` los re-emite como señales Qt.

## Correr y testear

```bash
./.venv/bin/python main.py                                 # correr
./.venv/bin/python -m pytest tests/                        # suite completa
./.venv/bin/python -m pytest tests/test_graph.py -v        # un archivo
QT_QPA_PLATFORM=offscreen ./.venv/bin/python -m pytest tests/   # tests que tocan PyQt
```

- **Venv 3.14:** deps con `./.venv/bin/python -m pip install -r requirements/requirements-dev.txt` (el shim `pip` apunta al 3.11).
- **CUDA + 3.14:** si Whisper se queja por libcublas, prependé al path:
  `LD_LIBRARY_PATH=$VENV/lib/python3.14/site-packages/nvidia/cublas/lib:$LD_LIBRARY_PATH`.

Tests:
- **Deterministicos** — sin red, sin Ollama. `FakePlatform` + `FakeClassifier` en [`tests/conftest.py`](../tests/conftest.py) cubren todo lo externo.
- `FakePlatform` trae capabilities fake in-memory (`.volume` / `.brightness` / `.screenshot`) que registran side-effects sin tocar el OS.
- `FakeClassifier.call(messages, tools, tool_choice)` devuelve `{"intents": [...]}` sin hablar con Ollama (acepta `intents` fijos o un `script` por turno).
- **Por dominio** — un archivo por área (`test_graph`, `test_classifier`, `test_apps_tool`, `test_device_tools`, `test_system_tools`, `test_settings_vm`, `test_surface_vm`, `test_i18n`, …).

## Agregar una herramienta (allowlist tipado)

Toda acción de voz pasa por un set cerrado de Tools. Lo no registrado se rechaza, nunca se ejecuta. **Nunca** shell crudo ni texto de Whisper como argumento.

Tools ya implementadas (`ToolsEnum` en [`backend/consts/schemas/tools.py`](../backend/consts/schemas/tools.py)):
`open_app`, `grep`, `find`, `list_processes`, `which`, `set_volume`, `set_brightness`, `screenshot`, `speak`.

Ejemplo: una tool `lock_screen`.

**1. Registrar el `ToolsEnum`** en [`backend/consts/schemas/tools.py`](../backend/consts/schemas/tools.py):
```python
class ToolsEnum(StrEnum):
    OPEN_APP = "open_app"
    LOCK_SCREEN = "lock_screen"     # nuevo
```

**2. Implementar la `Tool`** en `backend/tools/system/lock_screen.py` (heredando [`backend/tools/base.py`](../backend/tools/base.py)):
```python
from backend.consts.schemas import ActionResult, ToolDefinition, ToolsEnum
from backend.platform import Platform
from backend.tools.base import Tool

class LockScreenTool(Tool):
    name = ToolsEnum.LOCK_SCREEN

    def __init__(self, platform: Platform):
        self._platform = platform

    def run(self, args: dict[str, str]) -> ActionResult:
        ...   # validá los args acá: lo desconocido se rechaza

    def describe(self) -> ToolDefinition:
        return ToolDefinition(
            name=self.name.value,
            description="Bloquea la pantalla.",
            parameters={"type": "object", "properties": {}, "required": []},
        )

    def facts(self) -> str:
        return ""   # opcional: datos runtime que el LLM debería ver al llamar la tool
```
Si necesita capacidades OS nuevas, sumá un método al ABC `Platform` ([`backend/platform/base.py`](../backend/platform/base.py)) o una capability en `backend/platform/capabilities/`. **Nunca** importes APIs de OS fuera de `backend/platform/`.

**3. Registrar en el dispatcher** ([`backend/tools/tools.py`](../backend/tools/tools.py)):
```python
registered: list[Tool] = [
    AppsTool(platform),
    LockScreenTool(platform),    # nuevo
    ...
]
if speech is not None:           # SpeakTool sólo cuando hay SpeechQueue (headless/tests la omiten)
    registered.append(SpeakTool(platform, speech))
self._tools = {t.name: t for t in registered}
```
Eso la suma al allowlist, a `definitions()` y a `facts()`.

**4. Frozensets de gating** ([`backend/consts/command/tools/registry.py`](../backend/consts/command/tools/registry.py)):
| Set | Cuándo sumar la tool |
|-----|----------------------|
| `ALWAYS_AVAILABLE_TOOLS` | sólo si es **read-only inspect** (viaja en todos los turnos sin importar el intent). Las tools con side-effect NO van acá. |
| `EARLY_EXIT_TOOLS` | si su `ActionResult.message` ya es la respuesta perfecta — el `AgentLoopNode` corta sin una segunda iteración del LLM (ahorra 5-10s). Los dumps crudos (grep/find/ps) NO van acá. |

**5. Gating por intent** ([`backend/consts/command/intents.py`](../backend/consts/command/intents.py)). El gating es por **intent**, no por keyword. `IntentEnum` tiene sólo 3 categorías gruesas (`SYSTEM_INTERVENTION`, `APPLICATION_INTERVENTION`, `UNKNOWN`) — no hay un intent por tool. Sumá la tool a la tupla del intent que corresponde:
```python
INTENT_TOOLS[IntentEnum.SYSTEM_INTERVENTION] = (
    ToolsEnum.SET_VOLUME, ..., ToolsEnum.LOCK_SCREEN,   # nueva
)
```
La clasificación es **LLM-based** (no keyword matching): `ClassifyNode` arma un `ClassifyPrompt` y corre `IntentClassifier` como forced-tool-call. El modelo elige intents leyendo `INTENT_DESCRIPTIONS` — si la tool cae en una categoría nueva, actualizá esa descripción. Si los intents devueltos no otorgan ninguna tool, el graph cae en "ofrecer todas las tools": funciona, pierde precisión.

**6. Tests** en `tests/test_system_tools.py` (patrón de [`test_apps_tool.py`](../tests/test_apps_tool.py)): instanciá con `fake_platform`, verificá el side-effect de `run()`, que el schema de `describe()` es válido, y que un input fuera del allowlist se rechaza.

## Agregar una setting

Una setting nueva toca 4 lugares: persistencia (backend), working copy (viewmodel), control (QML), labels (i18n).

**1. Persistencia** — [`backend/core/settings_manager.py`](../backend/core/settings_manager.py):
```python
DEFAULTS = { ..., "lock_on_idle": False }   # 1a. key + default

@property                                    # 1b. accessor tipado
def lock_on_idle(self) -> bool:
    return bool(self._data.get("lock_on_idle", False))
```
Persiste como JSON en `~/.local/share/vox/settings.json`.

**2. ViewModel** — [`client/viewmodels/settings_vm.py`](../client/viewmodels/settings_vm.py):
```python
# en __init__: working copy
self._lock_on_idle = settings.lock_on_idle

# pyqtProperty con setter que emite changed
@pyqtProperty(bool, notify=changed)
def lockOnIdle(self) -> bool:
    return self._lock_on_idle
@lockOnIdle.setter
def lockOnIdle(self, v: bool) -> None:
    self._lock_on_idle = v
    self.changed.emit()

# en save(): commit a SettingsManager
s.set("lock_on_idle", self._lock_on_idle)
```
- `save()` persiste + emite `bridge.settings_changed` (reload de grammar/modelos en el worker thread).
- Settings **visuales** (`pill_enabled`, `pill_always_visible`) usan `_apply_live()`: escriben al SettingsManager + emiten `bridge.preview_changed` para que la surface re-renderice ANTES de guardar; `cancel()` revierte vía `_snapshot`.

**3. Control QML** — [`client/qml/SettingsWindow.qml`](../client/qml/SettingsWindow.qml). 3 tabs: `tab0` Transcripción, `tab1` Comandos, `tab2` Interfaz. Sumá el control a la `Column` que corresponde, con sus keys i18n:
```qml
SettingsToggle {
    label: vm.label("settings.lock_on_idle"); help: vm.label("settings.help.lock_on_idle")
    checked: vm.lockOnIdle; onToggled: (v) => vm.lockOnIdle = v
}
```
Controles disponibles: `SettingsCombo` (con `allowCustom` opcional), `SettingsField` (texto), `SettingsToggle`. La ventana anima su altura para ajustarse a la tab activa — sin scroll.

**4. i18n** — agregá las keys `settings.lock_on_idle` y `settings.help.lock_on_idle` en ES + EN (ver sección i18n). El tooltip va en la ⓘ; mantenelo en UNA oración.

**5. Hot-reload (opcional)** — si un componente la consume en vivo, conectalo a `bridge.settings_changed` (reload backend) o `bridge.preview_changed` (re-render surface).

## Agregar / modificar una vista QML

- Las QML viven en [`client/qml/`](../client/qml/). El engine se monta en `client/qml_surface.py` (surface) y `client/qml_settings.py` (settings): cada uno hace `engine.rootContext().setContextProperty("vm", vm)` y carga su `.qml` raíz.
- **Surface:** la UI es UNA "surface" mórfica (estilo Dynamic Island). El diseño vive UNA vez en `SurfaceContent.qml`; el *window* que la hostea varía por plataforma:
  - `LayerShellWindow.qml` — Wayland + wlr-layer-shell (KWin/sway/Hyprland): top-anchor real + always-on-top.
  - `ClassicWindow.qml` — X11 / macOS / Wayland-sin-layer-shell (GNOME): tool window frameless con `WindowStaysOnTopHint`.
  - La elección es por capability en [`client/window/__init__.py`](../client/window/__init__.py) (`load_surface_window`). Forzar con `VOX_OVERLAY_BACKEND=classic|layershell`. layer-shell necesita el QML plugin del sistema (el loader agrega rutas cross-distro + honra `QML_IMPORT_PATH`).
- **Datos:** una vista nunca toca el backend directo. Lee del viewmodel (`vm.*`) y, para acciones, llama `@pyqtSlot`s del VM (ej. `vm.testVoice()`). Lógica nueva va al ViewModel, no al `.qml`.
- **Texto:** nunca hardcodees strings; usá `vm.label("key")` (que llama `tr()`).
- **Settings dialog:** un componente nuevo va como `.qml` reutilizable en `client/qml/` (patrón `SettingsCombo/Field/Toggle.qml`) y se instancia desde la tab que corresponde en `SettingsWindow.qml`.

## i18n (tr + labels)

Strings visibles al usuario van por `tr("key")`. Keys jerárquicas (`pill.*`, `window.*`, `settings.*`) en [`client/i18n/labels.py`](../client/i18n/labels.py). Fallback: idioma activo → `en` → la key misma ([`client/i18n/tr.py`](../client/i18n/tr.py)).

Agregar un string:
1. Elegí una key y sumala a **ambos** dicts `es` y `en` en `LABELS`. Si falta en uno, `tr()` cae a `en`.
2. Placeholders: `tr("settings.vram.free_of_total", free="9.2", total="24.0")`.

Agregar un idioma de UI:
1. Sumá un dict completo (TODAS las keys de ES/EN) a `LABELS`.
2. Sumá `(code, "Nombre")` a `UI_LANGUAGES` (mismo archivo). El nombre va en su propio idioma (`"Português"`, `"Français"`).
3. Aparece automáticamente en el combo de la tab Interfaz.

El test [`tests/test_i18n.py`](../tests/test_i18n.py) verifica completitud de keys (se rompe si falta alguna) — copiá ese patrón.

## Catálogos que la UI lee automáticamente

| Qué | Dónde | Notas |
|-----|-------|-------|
| Idioma de audio | `LANGUAGES` en [`backend/consts/voice/models.py`](../backend/consts/voice/models.py) | tupla `(code, "Nombre")` |
| Modelo Whisper | `WHISPER_MODELS` (mismo archivo) | macOS: además repo en `MLX_REPOS` de [`backend/consts/voice/platform.py`](../backend/consts/voice/platform.py); Linux faster-whisper baja por nombre. Cambio en runtime → job `reload_model` en el worker |
| Voz TTS (Piper) | `_SUGGESTED` en [`client/utils/voices.py`](../client/utils/voices.py) | label formateado por `display_label()`; Piper baja la voz al primer uso |
| Modelos Ollama | `DEFAULT_OLLAMA_MODELS` en [`client/utils/models_catalog.py`](../client/utils/models_catalog.py) | el combo mezcla los instalados (`list_ollama_models()`) + estos |
| Backend de IA | `AIBackend` en [`backend/consts/schemas/ai.py`](../backend/consts/schemas/ai.py) | LOCAL (Ollama, default) / OPENAI |

## Agregar un backend de IA

1. Sumá un valor a `AIBackend`.
2. Clase que herede `LLMService` ([`backend/ai/base.py`](../backend/ai/base.py)). Si habla protocolo OpenAI, reusá `chat_via_openai` de [`backend/ai/_client.py`](../backend/ai/_client.py). Si no, implementá `chat(messages, tools, tool_choice) -> ChatResponse` con parseo defensivo (tool names fuera de `ToolsEnum` → ignorar; args no parseables → `{}`).
3. Cableá en [`backend/ai/factory.py`](../backend/ai/factory.py). **Regla local-first:** si requiere credencial y no está, `raise RuntimeError`. Nunca fallback silencioso (OpenAI sólo con `OPENAI_API_KEY` presente).
4. Tests en [`tests/test_ai.py`](../tests/test_ai.py) con un cliente stand-in (sin red).

## Cambiar el backend de transcripción

Implementá el ABC `Platform` ([`backend/platform/base.py`](../backend/platform/base.py)) — `load_model`, `transcribe`, `copy_to_clipboard`, `notify`, `os_name` — y devolvelo desde `get_platform()`. El audio que llega a `transcribe()` es float32, mono, 16 kHz, [-1, 1]. Los chequeos de RMS/duración pasan en `Listener._transcribe()`.

## Tuning de calidad de transcripción

| Dónde | Knob | Efecto |
|-------|------|--------|
| `Listener._transcribe()` | `rms < ...` | descarta silencio |
| `backend/platform/linux.py` | `vad_filter` / `no_speech_threshold` | filtra no-habla / alucinaciones |
| `backend/consts/voice/audio.py` | `CHUNK_DURATION` | tamaño de chunk streaming (latencia vs requests) |
| `backend/consts/voice/audio.py` | `COMMAND_SILENCE_DURATION` | cuándo termina la captura de comando |
| `backend/utils.py` | `WHISPER_HALLUCINATIONS` | frases descartadas como ruido fantasma |

## Files de servicio

`service/*.{service,plist}` son templates con strings `PLACEHOLDER_*` que los setup scripts reemplazan con `sed`. **Editá los templates, no las copias instaladas.**

## Debugging

```bash
journalctl --user -u vox -f     # Linux: logs del servicio   (macOS: tail ~/Library/Logs/vox.log)
./.venv/bin/python main.py      # stdout verbose
```

Markers para grep (en [`backend/core/listener.py`](../backend/core/listener.py) y [`backend/core/prewarm.py`](../backend/core/prewarm.py)):
- `[*] Vosk grammar: [...]` — gramática activa de Vosk.
- `[*] Wake word detected: ...` — disparo del wake word de dictado.
- `[*] <Command-wake-word> listening for a command...` — el asistente despertó (usa el `command_wake_word` configurado, default `friday`).
- `[*] Command heard: '...'` — qué transcribió Whisper.
- `[*] Command result: ok=... | ...` — resultado final del comando.
- `[*] Pre-warm * ready in N ms` / `[*] Pre-warm done — total ...` — modelos calientes.
- `[!]` — errores (worker, reload de modelo, pre-warm).
