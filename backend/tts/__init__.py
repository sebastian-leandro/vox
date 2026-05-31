"""Text-to-Speech layer — converts agent output into voice.

Public surface:
- :class:`TTSService` (ABC) and its impls (PiperTTS, NullTTS).
- :class:`SpeechQueue` orchestrates sentence-streaming playback.
- :func:`get_tts_service` is the factory (selects from Settings).

The agent calls :class:`SpeakTool` (in ``app/tools/speak.py``) when it decides
to say something. There are no hardcoded pre/post phrases anymore — the LLM
owns the narrative.
"""

from backend.tts.base import SpeechQueue, TTSService
from backend.tts.factory import get_tts_service

__all__ = ["TTSService", "SpeechQueue", "get_tts_service"]
