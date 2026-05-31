"""ScreenshotTool — capture the screen via the OS-specific capability.

The LLM picks a `mode` from a closed enum (full / monitor / active_window /
interactive / top_half / bottom_half / left_half / right_half / center_square
/ region). When `mode == region`, width/height (+ optional anchor) are
required; the capability resolves coordinates against the primary monitor.
"""

from __future__ import annotations

from backend.consts.command.tools import SYSTEM_TOOLS_BY_KEY
from backend.consts.schemas import ActionResult, ToolDefinition, ToolsEnum
from backend.platform import Platform
from backend.platform.capabilities import (
    SCREENSHOT_MODES,
    ScreenshotAnchor,
    ScreenshotMode,
    ScreenshotRegion,
)
from backend.tools.base import Tool

_ANCHORS = tuple(a.value for a in ScreenshotAnchor)


class ScreenshotTool(Tool):
    name = ToolsEnum.SCREENSHOT
    _spec = SYSTEM_TOOLS_BY_KEY["screenshot"]

    def __init__(self, platform: Platform):
        self._platform = platform

    def run(self, args: dict[str, str]) -> ActionResult:
        raw_mode = str(args.get("mode", "")).strip().lower()
        if raw_mode not in SCREENSHOT_MODES:
            return ActionResult(
                ok=False,
                message=f"mode inválido. Permitidos: {', '.join(SCREENSHOT_MODES)}",
            )
        mode = ScreenshotMode(raw_mode)

        region: ScreenshotRegion | None = None
        if mode is ScreenshotMode.REGION:
            try:
                width = int(str(args.get("width", "")).strip())
                height = int(str(args.get("height", "")).strip())
            except (TypeError, ValueError):
                return ActionResult(ok=False, message="mode=region requiere `width` y `height` enteros (px)")
            if width <= 0 or height <= 0:
                return ActionResult(ok=False, message="width y height deben ser > 0")
            raw_anchor = str(args.get("anchor", "center")).strip().lower()
            if raw_anchor not in _ANCHORS:
                return ActionResult(ok=False, message=f"anchor inválido. Permitidos: {', '.join(_ANCHORS)}")
            region = ScreenshotRegion(width=width, height=height,
                                      anchor=ScreenshotAnchor(raw_anchor))

        clipboard = self._parse_bool(args.get("clipboard", True), default=True)
        try:
            delay_ms = max(0, int(str(args.get("delay_ms", 0)).strip()))
        except ValueError:
            delay_ms = 0

        return self._platform.screenshot.take(
            mode=mode, region=region, clipboard=clipboard, delay_ms=delay_ms,
        )

    def describe(self) -> ToolDefinition:
        return ToolDefinition(
            name=self.name.value,
            description=self._spec.description,
            parameters={
                "type": "object",
                "properties": {
                    "mode": {
                        "type": "string",
                        "enum": list(SCREENSHOT_MODES),
                        "description": (
                            "Qué capturar. `full` = todo el escritorio; `monitor` = monitor activo; "
                            "`active_window` = ventana en foco; `interactive` = el usuario selecciona "
                            "el área con el mouse; `top_half/bottom_half/left_half/right_half` = mitad "
                            "del monitor activo; `center_square` = cuadrado centrado (60% del lado más corto); "
                            "`region` = rectángulo con `width`/`height`/`anchor` explícitos."
                        ),
                    },
                    "width": {"type": "integer", "description": "Solo con mode=region. Ancho en píxeles."},
                    "height": {"type": "integer", "description": "Solo con mode=region. Alto en píxeles."},
                    "anchor": {
                        "type": "string",
                        "enum": list(_ANCHORS),
                        "description": "Solo con mode=region. Dónde se ancla el rectángulo en el monitor.",
                    },
                    "clipboard": {
                        "type": "boolean",
                        "description": "Copiar también la imagen al portapapeles (default: true).",
                    },
                    "delay_ms": {
                        "type": "integer",
                        "description": "Esperar X ms antes de capturar (útil para que se cierren menús).",
                    },
                },
                "required": ["mode"],
            },
        )

    def facts(self) -> str:
        return self._platform.screenshot.facts()

    @staticmethod
    def _parse_bool(value, *, default: bool) -> bool:
        if isinstance(value, bool):
            return value
        if value is None:
            return default
        s = str(value).strip().lower()
        if s in ("true", "1", "yes", "si", "sí"):
            return True
        if s in ("false", "0", "no"):
            return False
        return default
