"""Neutral contracts — the vocabulary of the backend↔UI boundary.

Holds the events the backend publishes and the enums that cross the seam.
Depends on NOTHING in ``backend/`` or ``client/``: both sides depend on this,
never the reverse. This is what lets the UI be swapped (Qt today, web/Rust
tomorrow over IPC) without touching the backend.
"""

from contracts.enums import SystemState

__all__ = ["SystemState"]
