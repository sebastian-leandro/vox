"""GrepTool — read-only search for a pattern in files under $HOME.

Safety boundary:
- Path allowlist: only paths under the user's home are accepted (anything
  outside is rejected, never even attempted).
- ``--`` separator: ensures the pattern is never interpreted as a flag, no
  matter what the LLM emits (e.g. a pattern that starts with ``-i``).
- Hard timeout from the spec, so a runaway grep can't stall the voice loop.
- Output is clipped before being handed back to the LLM (so a giant match set
  doesn't blow the context).
"""

from __future__ import annotations

import subprocess

from backend.consts.command.tools import SYSTEM_TOOLS_BY_KEY
from backend.consts.schemas import ToolsEnum
from backend.consts.schemas import ActionResult, ToolDefinition
from backend.platform import Platform
from backend.tools.base import Tool
from backend.tools.system.safe_path import resolve_safe_path

_OUTPUT_LIMIT = 4000   # chars; clip grep's stdout before feeding it to the LLM


class GrepTool(Tool):
    name = ToolsEnum.GREP
    _spec = SYSTEM_TOOLS_BY_KEY["grep"]

    def __init__(self, platform: Platform):
        # platform kept for symmetry with the other Tools; grep is OS-agnostic.
        self._platform = platform

    def run(self, args: dict[str, str]) -> ActionResult:
        pattern = args.get("pattern", "")
        path_str = args.get("path", "")
        recursive = str(args.get("recursive", "true")).strip().lower() == "true"

        if not pattern or not path_str:
            return ActionResult(ok=False, message="grep requiere `pattern` y `path`")

        path = resolve_safe_path(path_str)
        if path is None:
            return ActionResult(ok=False, message=f"Path no permitido (fuera de $HOME): {path_str}")
        if not path.exists():
            return ActionResult(ok=False, message=f"Path no existe: {path}")

        argv = [self._spec.binary]
        if recursive:
            argv.append("-r")
        # `--` neutralises flag-injection: anything after is positional, even
        # if the pattern looks like "-i" or "--include=..."
        argv += ["--", pattern, str(path)]

        try:
            result = subprocess.run(
                argv, capture_output=True, text=True,
                timeout=self._spec.timeout_seconds,
            )
        except subprocess.TimeoutExpired:
            return ActionResult(ok=False, message=f"grep timed out ({self._spec.timeout_seconds}s)")
        except FileNotFoundError:
            return ActionResult(ok=False, message="grep no está instalado")

        # Count BEFORE truncating so the model sees the real total.
        total_matches = sum(1 for ln in result.stdout.splitlines() if ln.strip())
        truncated = len(result.stdout) > _OUTPUT_LIMIT
        out_text = result.stdout[:_OUTPUT_LIMIT]
        if truncated:
            shown = sum(1 for ln in out_text.splitlines() if ln.strip())
            out_text += f"\n... (mostrando {shown} de {total_matches} — output truncado)"
        err_text = (result.stderr or "").strip()
        perm_denied = err_text.count("Permission denied")

        def _wrap(body: str) -> str:
            if total_matches == 0:
                head = "(sin coincidencias)"
            else:
                head = f"{total_matches} coincidencia(s) encontrada(s):\n{body}"
            if perm_denied:
                head += f"\n\n({perm_denied} carpetas omitidas por permisos)"
            return head

        # grep exit codes: 0 = match, 1 = no match (not an error), 2+ = error.
        if result.returncode in (0, 1):
            return ActionResult(ok=True, message=_wrap(out_text))

        # returncode 2+: partial success if stdout has matches.
        if out_text or total_matches > 0:
            return ActionResult(ok=True, message=_wrap(out_text))

        return ActionResult(ok=False, message=err_text[:500] or "grep falló")

    def describe(self) -> ToolDefinition:
        return ToolDefinition(
            name=self.name.value,
            description=self._spec.description,
            parameters={
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "Patrón a buscar (texto o regex POSIX)."},
                    "path": {"type": "string",
                              "description": "Archivo o directorio bajo $HOME. Aceptado: '~', '~/Documents', '$HOME/foo', '.', o paths relativos (se anclan a $HOME)."},
                    "recursive": {"type": "boolean", "description": "Buscar recursivamente.", "default": True},
                },
                "required": ["pattern", "path"],
            },
        )
