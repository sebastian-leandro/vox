"""Application constants — backend-only.

UI-specific dimensions/colors live in :mod:`client.consts` and
:mod:`client.styles`. The backend (listener, graph, tools, ai) MUST NOT
import from ``client`` — keep the dependency one-way: client → backend.

Flat import for cross-cutting backend values:
``from backend.consts import SAMPLE_RATE, COMMAND_WAKE_WORD``.

Two layers:
  - ``backend.consts.schemas``  — every class / enum / dataclass (single source of
    truth for types). Flat: ``from backend.consts.schemas import IntentEnum, ...``.
  - ``backend.consts.command.*`` / ``backend.consts.voice.*`` / ``backend.consts.general.py``
    — *data* (literals, dicts, tuples, frozensets). They import the types they
    need from :mod:`backend.consts.schemas`.
"""

from backend.consts.voice.audio import *  # noqa: F401,F403
from backend.consts.voice.keywords import *  # noqa: F401,F403
from backend.consts.voice.models import *  # noqa: F401,F403
from backend.consts.voice.platform import *  # noqa: F401,F403
from backend.consts.general import *  # noqa: F401,F403

# Re-export schemas at the package root too, so the most common type imports
# can be written as `from backend.consts import IntentEnum, ToolsEnum, ...`.
from backend.consts.schemas import (  # noqa: F401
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
