"""TTS contracts.

:class:`TTSService` is the ABC every backend (Piper, future cloud, etc.)
implements. ``synthesise`` is the one method that matters: take a sentence,
return its raw PCM (int16, mono).

:class:`SpeechQueue` is the playback orchestrator. It runs a worker thread that
pulls sentences from a queue, synthesises them, and plays each PCM buffer via
sounddevice. Sentences enqueued while one plays are streamed — by the time
sentence N finishes, sentence N+1 is already half-synthesised.

Streaming is "sentence-level": we split the agent text by ``.``/``,``/``?``/``!``
and enqueue each chunk. Doing it at this granularity hides the per-sentence
synth latency behind the previous sentence's playback time.
"""

from __future__ import annotations

import queue
import re
import threading
from abc import ABC, abstractmethod
from typing import Callable, Iterator

import numpy as np
import sounddevice as sd


# Splits at sentence-ish boundaries while preserving the punctuation so
# Piper's prosody stays right. Filters empty fragments + whitespace-only.
_SENTENCE_SPLIT = re.compile(r"(?<=[\.\!\?\;\:])\s+|(?<=,)\s+")


def iter_sentences(text: str) -> Iterator[str]:
    """Yield speakable chunks from ``text``. Punctuation stays attached so the
    TTS reads the intonation correctly. Empty / whitespace fragments are skipped.

    A chunk is a sentence or clause; long single sentences without punctuation
    come through as one chunk (no artificial splits)."""
    for chunk in _SENTENCE_SPLIT.split(text or ""):
        s = chunk.strip()
        if s:
            yield s


class TTSService(ABC):
    """Stateless TTS engine: one sentence in, one PCM buffer out."""

    sample_rate: int            # set by each impl (Piper config → 22050 typical)

    @abstractmethod
    def synthesise(self, text: str) -> np.ndarray:
        """Return int16 mono PCM at :attr:`sample_rate` Hz for ``text``."""


class SpeechQueue:
    """Thread-safe playback queue. ``say()`` enqueues; the worker plays one
    sentence at a time. ``cancel_all()`` flushes the queue and stops the active
    playback — used when a new wake word arrives mid-speech."""

    _SENTINEL = object()

    def __init__(
        self,
        tts: TTSService,
        on_speak_start: Callable[[str], None] | None = None,
        on_speak_done: Callable[[], None] | None = None,
    ):
        """``on_speak_start`` is called (in the TTS worker thread) just before a
        sentence is played; ``on_speak_done`` after the last sentence in the
        queue finishes. Use them to surface ``SystemState.SPEAKING`` to the UI
        without coupling TTS to Qt directly.

        Both callbacks must be thread-safe — they fire from ``vox-tts``, not the
        Qt main thread. Crossing to the UI is the caller's responsibility
        (typically ``bridge.state_changed.emit(...)`` which Qt routes safely)."""
        self._tts = tts
        self._on_speak_start = on_speak_start
        self._on_speak_done = on_speak_done
        self._q: queue.Queue = queue.Queue()
        self._stop = threading.Event()
        self._worker = threading.Thread(target=self._run, daemon=True, name="vox-tts")
        self._worker.start()

    # ------------------------------------------------------------------ public
    def say(self, text: str) -> None:
        """Split ``text`` into sentences and enqueue each one. Returns immediately."""
        for s in iter_sentences(text):
            self._q.put(s)

    def cancel_all(self) -> None:
        """Stop the current sentence (if any) and drop everything queued."""
        # Drain the queue
        while True:
            try:
                self._q.get_nowait()
                self._q.task_done()
            except queue.Empty:
                break
        # Stop active playback — sd.stop() is no-op if nothing is playing.
        try:
            sd.stop()
        except Exception:                     # noqa: BLE001 (best-effort)
            pass

    def shutdown(self) -> None:
        """Tear down the worker. Idempotent."""
        self.cancel_all()
        self._stop.set()
        self._q.put(self._SENTINEL)
        self._worker.join(timeout=2.0)

    # ------------------------------------------------------------------ worker
    def _run(self) -> None:
        while not self._stop.is_set():
            item = self._q.get()
            try:
                if item is self._SENTINEL:
                    return
                text = str(item)
                if self._on_speak_start is not None:
                    try:
                        self._on_speak_start(text)
                    except Exception as e:        # noqa: BLE001 (callback must not break worker)
                        print(f"[!] on_speak_start callback failed: {e}")
                self._speak_one(text)
            except Exception as e:            # noqa: BLE001 (best-effort)
                print(f"[!] TTS worker error on {item!r}: {e}")
            finally:
                self._q.task_done()
                # If the queue drained, this was the last sentence of the
                # batch — surface SPEAKING → previous-state to the UI.
                if self._q.empty() and self._on_speak_done is not None:
                    try:
                        self._on_speak_done()
                    except Exception as e:        # noqa: BLE001
                        print(f"[!] on_speak_done callback failed: {e}")

    def _speak_one(self, text: str) -> None:
        pcm = self._tts.synthesise(text)
        if pcm is None or pcm.size == 0:
            return
        sd.play(pcm, samplerate=self._tts.sample_rate, blocking=True)
