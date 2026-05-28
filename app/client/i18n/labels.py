"""UI labels by language.

Keys are dot-separated, scoped by surface (``pill.*``, ``settings.*``,
``window.*``). Adding a new string means: pick a key, add it to BOTH ``es``
and ``en`` dicts. If a key is missing from a language, :func:`tr` falls back
to ``en``, then to the key itself.

Why a literal dict and not gettext/.po files: 2 languages, ~50 strings,
maintained alongside the code. Compiled translation files (QTranslator/.qm,
gettext/.mo) are overkill at this scale and add a build step.
"""

from __future__ import annotations


LABELS: dict[str, dict[str, str]] = {
    "es": {
        # Pill — status labels by SystemState
        "pill.idle": "Listo",
        "pill.wake_ready": "Escuchando dictado",
        "pill.recording": "Grabando",
        "pill.transcribing": "Transcribiendo",
        "pill.command_listening": "Escuchando comando",
        "pill.command_processing": "Procesando comando",
        "pill.speaking": "Hablando",
        "pill.model_loading": "Cargando modelo",

        # MainWindow — status text + placeholders + buttons
        "window.status.ready": "Listo",
        "window.status.recording": "Grabando...",
        "window.status.processing": "Procesando...",
        "window.status.done": "Listo — copiado",
        "window.status.no_speech": "Sin audio",
        "window.status.loading_model": "Cargando modelo...",
        "window.transcription_label": "TRANSCRIPCIÓN",
        "window.placeholder.listening": "Escuchando...",
        "window.placeholder.say_start": "Decí 'start recording' para empezar...",
        "window.placeholder.no_speech": "(no se detectó audio)",
        "window.copy.default": "Copiar",
        "window.copy.copied": "Copiado",

        # SettingsWindow — frame + tabs + actions
        "settings.title": "AJUSTES",
        "settings.tab.transcription": "Transcripción",
        "settings.tab.commands": "Comandos",
        "settings.tab.interface": "Interfaz",
        "settings.save": "Guardar",
        "settings.cancel": "Cancelar",

        # Settings fields (labels)
        "settings.language": "Idioma del audio",
        "settings.whisper_model": "Modelo de transcripción (Whisper)",
        "settings.wake_word": "Palabra para activar dictado",
        "settings.wake_word.placeholder": "ej. transcription",
        "settings.command_wake_word": "Palabra para activar comandos",
        "settings.command_wake_word.placeholder": "ej. friday, jarvis, computer",
        "settings.agent_model": "Modelo del agente",
        "settings.classifier_model": "Modelo clasificador",
        "settings.ai_backend": "Procesamiento de IA",
        "settings.tts_enabled": "Activar voz del asistente",
        "settings.tts_voice": "Voz del asistente",
        "settings.ui_language": "Idioma de la interfaz",
        "settings.pill_enabled": "Mostrar píldora de estado",
        "settings.pill_always_visible": "Siempre visible (si no, se oculta cuando está inactivo)",
        "settings.show_notifications": "Mostrar notificaciones del sistema",

        # Help tooltips — shown on hover over the ⓘ next to each label.
        # Keep them ONE short sentence; the goal is the user understands the
        # setting without reading docs.
        "settings.help.language": "Idioma en el que vas a hablar. \"Auto-detect\" deja que Whisper lo descubra.",
        "settings.help.whisper_model": "Modelo de transcripción. Más grande = más exacto pero usa más VRAM y es más lento.",
        "settings.help.wake_word": "Palabra que escuchás para que aparezca la ventana de dictado.",
        "settings.help.command_wake_word": "Palabra que despierta al asistente para ejecutar una acción (ej. \"abrir Firefox\").",
        "settings.help.agent_model": "Modelo que interpreta tu comando y decide qué herramienta usar.",
        "settings.help.classifier_model": "Modelo chico que pre-filtra qué herramientas son relevantes (acelera el agente).",
        "settings.help.ai_backend": "Dónde corren los modelos. Local = en tu PC (sin internet, sin costo). OpenAI = en la nube (requiere API key).",
        "settings.help.tts_enabled": "Si está activo, el asistente te habla en voz alta cuando ejecuta una acción.",
        "settings.help.tts_voice": "Voz Piper a usar para hablar. Si no la tenés, Piper la descarga la primera vez.",
        "settings.help.ui_language": "Idioma de las etiquetas de esta interfaz.",
        "settings.help.pill_enabled": "La píldora flotante que muestra qué está haciendo el asistente.",
        "settings.help.pill_always_visible": "Si la desactivás, la píldora se oculta cuando el asistente está inactivo.",
        "settings.help.show_notifications": "Notificación emergente del sistema cuando se ejecuta un comando.",

        # VRAM panel (commands tab)
        "settings.vram.title": "VRAM",
        "settings.vram.free_of_total": "{free} / {total} GB libre",
        "settings.vram.estimated_load": "Modelos cargados (estimado): {est} GB",
        "settings.vram.no_gpu": "Sin GPU NVIDIA detectada.",
    },
    "en": {
        # Pill
        "pill.idle": "Idle",
        "pill.wake_ready": "Listening for dictation",
        "pill.recording": "Recording",
        "pill.transcribing": "Transcribing",
        "pill.command_listening": "Listening for command",
        "pill.command_processing": "Processing command",
        "pill.speaking": "Speaking",
        "pill.model_loading": "Loading model",

        # MainWindow
        "window.status.ready": "Ready",
        "window.status.recording": "Recording...",
        "window.status.processing": "Processing...",
        "window.status.done": "Done — copied",
        "window.status.no_speech": "No speech",
        "window.status.loading_model": "Loading model...",
        "window.transcription_label": "TRANSCRIPTION",
        "window.placeholder.listening": "Listening...",
        "window.placeholder.say_start": "Say 'start recording' to begin...",
        "window.placeholder.no_speech": "(no speech detected)",
        "window.copy.default": "Copy",
        "window.copy.copied": "Copied",

        # SettingsWindow
        "settings.title": "SETTINGS",
        "settings.tab.transcription": "Transcription",
        "settings.tab.commands": "Commands",
        "settings.tab.interface": "Interface",
        "settings.save": "Save",
        "settings.cancel": "Cancel",

        # Settings fields
        "settings.language": "Audio language",
        "settings.whisper_model": "Transcription model (Whisper)",
        "settings.wake_word": "Dictation wake word",
        "settings.wake_word.placeholder": "e.g. transcription",
        "settings.command_wake_word": "Commands wake word",
        "settings.command_wake_word.placeholder": "e.g. friday, jarvis, computer",
        "settings.agent_model": "Agent model",
        "settings.classifier_model": "Classifier model",
        "settings.ai_backend": "AI processing",
        "settings.tts_enabled": "Enable assistant voice",
        "settings.tts_voice": "Assistant voice",
        "settings.ui_language": "Interface language",
        "settings.pill_enabled": "Show status pill",
        "settings.pill_always_visible": "Always visible (otherwise auto-hides when idle)",
        "settings.show_notifications": "Show system notifications",

        # Help tooltips
        "settings.help.language": "Language you'll speak in. \"Auto-detect\" lets Whisper figure it out.",
        "settings.help.whisper_model": "Transcription model. Bigger = more accurate but uses more VRAM and is slower.",
        "settings.help.wake_word": "Word you say to open the dictation window.",
        "settings.help.command_wake_word": "Word that wakes the assistant to run an action (e.g. \"open Firefox\").",
        "settings.help.agent_model": "Model that interprets your command and picks which tool to use.",
        "settings.help.classifier_model": "Small model that pre-filters which tools are relevant (speeds up the agent).",
        "settings.help.ai_backend": "Where models run. Local = on your machine (no internet, no cost). OpenAI = cloud (requires API key).",
        "settings.help.tts_enabled": "When on, the assistant speaks out loud while running an action.",
        "settings.help.tts_voice": "Piper voice for speech. If you don't have it, Piper downloads it on first use.",
        "settings.help.ui_language": "Language for the interface labels.",
        "settings.help.pill_enabled": "The floating pill that shows what the assistant is doing.",
        "settings.help.pill_always_visible": "If off, the pill hides while the assistant is idle.",
        "settings.help.show_notifications": "OS-level toast when a command finishes.",

        # VRAM panel
        "settings.vram.title": "VRAM",
        "settings.vram.free_of_total": "{free} / {total} GB free",
        "settings.vram.estimated_load": "Estimated models loaded: {est} GB",
        "settings.vram.no_gpu": "No NVIDIA GPU detected.",
    },
}

# Ordered tuple for combo boxes that let the user pick the UI language.
# Each entry is (code, display name). Display names stay in their own
# language (Spanish reads "Español", English reads "English"). This is the
# standard convention so users always recognise their language.
UI_LANGUAGES: tuple[tuple[str, str], ...] = (
    ("es", "Español"),
    ("en", "English"),
)
