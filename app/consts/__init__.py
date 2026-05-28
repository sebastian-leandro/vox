"""Application constants — backend-only.

UI-specific dimensions/colors live in :mod:`app.client.consts` and
:mod:`app.client.styles`. The backend (listener, graph, tools, ai) MUST NOT
import from ``app.client`` — keep the dependency one-way: client → backend.

Flat import for cross-cutting backend values:
``from app.consts import SAMPLE_RATE, COMMAND_WAKE_WORD``.

Two layers:
  - ``app.consts.schemas``  — every class / enum / dataclass (single source of
    truth for types). Flat: ``from app.consts.schemas import IntentEnum, ...``.
  - ``app.consts.command.*`` / ``app.consts.voice.*`` / ``app.consts.general.py``
    — *data* (literals, dicts, tuples, frozensets). They import the types they
    need from :mod:`app.consts.schemas`.
"""

from app.consts.voice.audio import *  # noqa: F401,F403
from app.consts.voice.keywords import *  # noqa: F401,F403
from app.consts.voice.models import *  # noqa: F401,F403
from app.consts.voice.platform import *  # noqa: F401,F403
from app.consts.general import *  # noqa: F401,F403

# Re-export schemas at the package root too, so the most common type imports
# can be written as `from app.consts import IntentEnum, ToolsEnum, ...`.
from app.consts.schemas import (  # noqa: F401
    ActionResult,
    AIBackend,
    AppSpec,
    ChatResponse,
    ChatToolCall,
    GraphNode,
    Intent,
    IntentEnum,
    OSNames,
    SystemState,
    SystemToolSpec,
    ToolCall,
    ToolDefinition,
    ToolsDefinition,
    ToolsEnum,
)
