"""System state — re-exported from the neutral contracts layer.

:class:`SystemState` lives in :mod:`contracts.enums` because it is the shared
vocabulary that crosses the backend→UI boundary (the backend publishes
``StateChanged`` events; the UI maps each state to a visual). It is re-exported
here so backend-internal code keeps importing it from ``backend.consts``.
"""

from __future__ import annotations

from contracts.enums import SystemState

__all__ = ["SystemState"]
