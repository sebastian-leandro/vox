"""System state — single source of truth for what the assistant is doing.

The Listener emits :class:`SystemState` transitions via ``Bridge.state_changed``;
the Pill (and any other UI consumer) maps each state to its visual.

Designed as a flat enum (no hierarchy): the Listener emits the latest activity
and the UI shows it. If TTS speaks *while* the agent keeps processing, the
last emitted state wins — when speaking ends, the listener re-emits
``COMMAND_PROCESSING`` so the UI returns to the prior activity.
"""

from __future__ import annotations

from enum import StrEnum


class SystemState(StrEnum):
    IDLE              = "idle"               # Vosk listening for wake words in background
    WAKE_READY        = "wake_ready"         # wake word captured, dictation armed
    RECORDING         = "recording"          # dictation in progress
    TRANSCRIBING      = "transcribing"       # Whisper processing the final audio
    COMMAND_LISTENING = "command_listening"  # "jarvis" heard, capturing one utterance
    COMMAND_PROCESSING= "command_processing" # IntentGraph running (classify + agent loop)
    SPEAKING          = "speaking"           # TTS reproducing audio
    MODEL_LOADING     = "model_loading"      # Whisper model being reloaded
