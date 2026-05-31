"""Closed set of intent categories the classifier maps an utterance onto.

The mapping intent → tools (and the human descriptions used in the classifier
prompt) live as *data* in :mod:`backend.consts.command.intents`, not here — this
file holds only the type."""

from __future__ import annotations

from enum import StrEnum


class IntentEnum(StrEnum):
    """High-level command categories. UNKNOWN is the explicit "no match" — the
    graph reads that as "let the LLM see the whole catalogue and decide"."""
    SYSTEM_INTERVENTION = "system_intervention"
    APPLICATION_INTERVENTION = "application_intervention"
    UNKNOWN = "unknown"
