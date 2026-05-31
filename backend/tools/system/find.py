"""FindTool — read-only file/dir search under $HOME, by name and type.

Safety boundary: the same path allowlist as ``GrepTool`` (only under ``$HOME``).
The ``name`` argument is passed positionally to ``find -name``, after the path,
so it cannot be interpreted as a top-level flag.
"""

from __future__ import annotations

import subprocess

from backend.consts.command.tools import SYSTEM_TOOLS_BY_KEY
from backend.consts.schemas import ToolsEnum
from backend.consts.schemas import ActionResult, ToolDefinition
from backend.platform import Platform
from backend.tools.base import Tool
from backend.tools.system.safe_path import resolve_safe_path

_OUTPUT_LIMIT = 4000


class FindTool(Tool):
    name = ToolsEnum.FIND
    _spec = SYSTEM_TOOLS_BY_KEY["find"]

    def __init__(self, platform: Platform):
        self._platform = platform

    def run(self, args: dict[str, str]) -> ActionResult:
        name_pattern = args.get("name", "")
        path_str = args.get("path", "")
        type_ = args.get("type", "file").strip().lower()

        if not name_pattern or not path_str:
            return ActionResult(ok=False, message="find requiere `name` y `path`")

        path = resolve_safe_path(path_str)
        if path is None:
            return ActionResult(ok=False, message=f"Path no permitido (fuera de $HOME): {path_str}")
        if not path.exists():
            return ActionResult(ok=False, message=f"Path no existe: {path}")

        argv = [self._spec.binary, str(path), "-name", name_pattern]
        if type_ == "file":
            argv += ["-type", "f"]
        elif type_ in ("dir", "directory"):
            argv += ["-type", "d"]
        # type=="both" (or unknown) → no -type filter

        try:
            result = subprocess.run(argv, capture_output=True, text=True,
                                    timeout=self._spec.timeout_seconds)
        except subprocess.TimeoutExpired:
            return ActionResult(ok=False, message=f"find timed out ({self._spec.timeout_seconds}s)")
        except FileNotFoundError:
            return ActionResult(ok=False, message="find no está instalado")

        # Count BEFORE truncating so the model sees the real total, not what fit.
        total_matches = sum(1 for ln in result.stdout.splitlines() if ln.strip())
        truncated = len(result.stdout) > _OUTPUT_LIMIT
        out_text = result.stdout[:_OUTPUT_LIMIT]
        if truncated:
            shown = sum(1 for ln in out_text.splitlines() if ln.strip())
            out_text += f"\n... (mostrando {shown} de {total_matches} — output truncado)"
        err_text = (result.stderr or "").strip()
        perm_denied = err_text.count("Permission denied")

        def _wrap(body: str) -> str:
            if total_matches == 0 and not body.strip():
                head = "(sin resultados)"
            else:
                head = f"{total_matches} resultado(s) encontrado(s):\n{body}"
            if perm_denied:
                head += f"\n\n({perm_denied} carpetas omitidas por permisos)"
            return head

        if result.returncode == 0:
            return ActionResult(ok=True, message=_wrap(out_text))

        # `find` returns non-zero when ANY path errored — usually permission
        # denied on subdirs under HOME (~/.cache, ~/.local/share/waydroid, ...).
        # If we still got matches in stdout, it's a partial success.
        if out_text or total_matches > 0:
            return ActionResult(ok=True, message=_wrap(out_text))

        return ActionResult(ok=False, message=err_text[:500] or "find falló")

    def describe(self) -> ToolDefinition:
        return ToolDefinition(
            name=self.name.value,
            description=self._spec.description,
            parameters={
                "type": "object",
                "properties": {
                    "name": {"type": "string",
                             "description": "Patrón de nombre (acepta glob, p.ej. '*.py')."},
                    "path": {"type": "string",
                             "description": "Directorio bajo $HOME. Aceptado: '~', '~/Documents', '$HOME/foo', '.', o paths relativos (se anclan a $HOME)."},
                    "type": {"type": "string",
                             "enum": ["file", "dir", "both"],
                             "description": "Filtrar por tipo (file / dir / both).",
                             "default": "file"},
                },
                "required": ["name", "path"],
            },
        )
