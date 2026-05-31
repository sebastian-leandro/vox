"""Per-tool data records for the OS-backed tools — data only.

The :class:`SystemToolSpec` dataclass lives in :mod:`backend.consts.schemas.tools`;
this module holds only the registry (``SYSTEM_TOOLS``) and its lookup table.

The read-only set (grep/find/ps/which) is always available to the LLM (see
ALWAYS_AVAILABLE_TOOLS in registry.py). The action set
(set_volume/set_brightness/screenshot) is gated by intent so it never fires as
a side-effect of an unrelated request.

The ``binary`` field is informational here — the device/media tools dispatch
through ``platform.<capability>`` rather than a single binary, but we still
record the canonical one for documentation/help purposes."""

from __future__ import annotations

from backend.consts.schemas import SystemToolSpec


# Generous timeouts while we benchmark: a "find in whole $HOME" can legitimately
# take 30-90s on a populated drive. Re-tighten once we know real latencies.
SYSTEM_TOOLS: tuple[SystemToolSpec, ...] = (
    # --- read-only inspect (always available) ---
    SystemToolSpec("grep",           "Grep",            "grep",          "Buscar un patrón en archivos del usuario.", 120.0),
    SystemToolSpec("find",           "Find",            "find",          "Buscar archivos por nombre o tipo.",         180.0),
    SystemToolSpec("list_processes", "Listar procesos", "ps",            "Listar procesos (opcional: filtrar).",        30.0),
    SystemToolSpec("which",          "Which",           "which",         "Encontrar el path de un binario.",            10.0),
    # --- device control (gated by intent) ---
    SystemToolSpec("set_volume",     "Volumen",         "wpctl",         "Cambiar el volumen del sistema (subir, bajar, fijar, mutear).",   5.0),
    SystemToolSpec("set_brightness", "Brillo",          "kscreen-doctor","Cambiar el brillo del monitor (subir, bajar, fijar).",            5.0),
    # --- media (gated by intent) ---
    SystemToolSpec("screenshot",     "Captura",         "spectacle",     "Capturar la pantalla (full / mitad / ventana activa / selección interactiva).", 180.0),
    # --- communication (always available; the agent decides when to speak) ---
    SystemToolSpec("speak",          "Hablar",          "piper",         "Decirle al usuario algo en voz alta (TTS). Usalo en paralelo con otras tools para mantenerlo informado.", 5.0),
)

SYSTEM_TOOLS_BY_KEY: dict[str, SystemToolSpec] = {t.key: t for t in SYSTEM_TOOLS}
