"""Graph wiring constants — thresholds only. Type (``GraphNode``) lives in
:mod:`backend.consts.schemas.graph`."""

from __future__ import annotations

# Confidence at/above which the router's match is trusted enough to execute.
INTENT_CONFIDENCE_THRESHOLD: float = 0.7
