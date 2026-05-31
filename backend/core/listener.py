"""Core audio listener — keyword detection (Vosk) + transcription via Platform.

Two voice flows share one audio pipeline:
  - Dictation:  wake word -> "start recording" -> chunks -> "stop recording" -> clipboard
  - Command:    <wake word> -> capture one utterance (VAD) -> Whisper -> IntentGraph
"""

import json
import queue
import threading
import time

import numpy as np
import sounddevice as sd
import vosk

from backend.consts import (
    SAMPLE_RATE, BLOCK_SIZE, VOSK_MODEL_PATH,
    START_KEYWORDS, STOP_KEYWORDS, CHUNK_DURATION,
    COMMAND_MAX_DURATION, COMMAND_INITIAL_TIMEOUT,
    COMMAND_SILENCE_DURATION, COMMAND_SILENCE_RMS,
    SystemState,
)
from backend.bus import EventBus
from backend.core.settings_manager import SettingsManager
from backend.ai.factory import get_ai_service, get_classifier
from backend.graph.graph import IntentGraph
from backend.platform import Platform
from backend.tools.tools import Tools
from backend.tts import SpeechQueue, get_tts_service
from backend.utils import is_hallucination


class Listener:
    _STOP = object()

    def __init__(self, bus: EventBus, settings: SettingsManager, platform: Platform):
        self._bus = bus
        self.settings = settings
        self._platform = platform

        if not VOSK_MODEL_PATH.exists():
            print(f"[!] Vosk model not found at {VOSK_MODEL_PATH}")
            raise SystemExit(1)

        vosk.SetLogLevel(-1)
        self._vosk_model = vosk.Model(str(VOSK_MODEL_PATH))
        self._init_recognizer()

        self._current_model = settings.whisper_model
        platform.load_model(self._current_model)

        # TTS — voice feedback layer. NullTTS if disabled or model missing.
        # The agent talks via the SpeakTool registered in the Tools dispatcher;
        # there is no automatic narration here — the LLM owns the narrative.
        self._tts = get_tts_service(enabled=settings.tts_enabled, voice=settings.tts_voice)
        # Underlying activity state (idle / wake_ready / recording / ...).
        # The TTS callbacks emit SPEAKING on top of this without overwriting it,
        # so when speech ends we re-emit ``self._state`` to restore the UI.
        self._state: SystemState = SystemState.IDLE
        self._speech = SpeechQueue(
            self._tts,
            on_speak_start=self._on_tts_start,
            on_speak_done=self._on_tts_done,
        )

        # Model handles kept as attributes so the background pre-warm can hit
        # them — the graph keeps them in its private dict, but we need explicit
        # references here for the warm-up thread.
        self._classifier = get_classifier(settings.ai_backend, settings.classifier_model)
        self._ai_service = get_ai_service(settings.ai_backend, settings.agent_model)

        self._graph = IntentGraph(
            Tools(platform, speech=self._speech),
            self._ai_service,
            self._classifier,
            voice_language=settings.tts_language,
        )

        # Pre-warm the three model paths in parallel so the first user command
        # hits hot models. Runs in a daemon thread — non-blocking, swallowed if
        # any model fails (the real call will retry naturally).
        threading.Thread(
            target=self._prewarm_models,
            daemon=True,
            name="vox-prewarm",
        ).start()

        self.recording = False
        self._lock = threading.Lock()
        self._chunk_buf: list[np.ndarray] = []
        self._chunk_samples = 0
        self._chunks_text: list[str] = []
        self._full_audio: list[np.ndarray] = []
        self._last_kw = 0.0

        # Command capture state — mutated on the audio thread under _lock.
        self._cmd_active = False
        self._cmd_buf: list[np.ndarray] = []
        self._cmd_voiced = False
        self._cmd_t0 = 0.0
        self._cmd_last_voice = 0.0

        self._work_q: queue.Queue = queue.Queue()
        self._worker = threading.Thread(target=self._worker_loop, daemon=True)
        self._worker.start()

    def _init_recognizer(self):
        """Initialize Vosk recognizer with current grammar including wake words.
        Both wake words (dictation + command) live in settings now, so a change
        in either re-builds the grammar."""
        wake = self.settings.wake_word
        cmd_wake = self.settings.command_wake_word
        keywords = [wake, cmd_wake] + START_KEYWORDS + STOP_KEYWORDS + ["[unk]"]
        grammar = json.dumps(keywords)
        self.rec = vosk.KaldiRecognizer(self._vosk_model, SAMPLE_RATE, grammar)
        self._current_wake = wake
        self._current_command_wake = cmd_wake
        print(f"[*] Vosk grammar: {keywords}")

    def shutdown(self):
        self._work_q.put(self._STOP)
        self._speech.shutdown()

    def _prewarm_models(self) -> None:
        """Background hook for :func:`backend.core.prewarm.prewarm_all`. Lazy
        import keeps the cold-import path light when prewarm isn't used (tests)."""
        from backend.core.prewarm import prewarm_all
        prewarm_all(self._classifier, self._ai_service, self._tts)

    def on_settings_changed(self):
        """Called from main thread when settings are updated."""
        # Either wake word changing rebuilds the Vosk grammar.
        if (self.settings.wake_word != self._current_wake
                or self.settings.command_wake_word != self._current_command_wake):
            self._init_recognizer()

        new_model = self.settings.whisper_model
        if new_model != self._current_model:
            self._work_q.put(("reload_model", new_model))

    # ------------------------------------------------------------------
    # State emission — single channel for "what is the assistant doing now"
    # ------------------------------------------------------------------
    def _set_state(self, state: SystemState, **details) -> None:
        """Update the underlying activity state and notify the UI.

        ``details`` is forwarded as the signal's second arg (``dict | None``);
        consumers (Pill, future widgets) MAY use it for extra context."""
        self._state = state
        self._bus.emit_state_changed(state, details or None)

    def _on_tts_start(self, text: str) -> None:
        """SpeechQueue callback (runs on ``vox-tts`` thread). Surface SPEAKING
        on top of the underlying state — we do NOT update ``self._state`` here
        so that when speech ends we can restore the prior activity."""
        self._bus.emit_state_changed(SystemState.SPEAKING, {"text": text})

    def _on_tts_done(self) -> None:
        """SpeechQueue callback (runs on ``vox-tts`` thread). Re-emit the
        underlying state so the UI returns to ``COMMAND_PROCESSING`` (graph
        still running) or ``IDLE`` (graph already done)."""
        self._bus.emit_state_changed(self._state, None)

    # ------------------------------------------------------------------
    # Worker
    # ------------------------------------------------------------------
    def _worker_loop(self):
        while True:
            job = self._work_q.get()
            if job is self._STOP:
                break
            kind = job[0]
            try:
                if kind == "reload_model":
                    self._handle_reload(job[1])
                elif kind == "final":
                    self._do_final(job[1])
                elif kind == "command":
                    self._do_command(job[1])
                else:
                    text = self._transcribe(job[1])
                    if text:
                        self._chunks_text.append(text)
                        self._bus.emit_text_chunk(text)
            except Exception as e:
                print(f"[!] Worker error ({kind}): {e}")
                if kind == "final":
                    self._bus.emit_final_done("")
                    self._set_state(SystemState.IDLE)
                elif kind == "command":
                    self._bus.emit_command_result("", False, f"Error: {e}")
                    self._set_state(SystemState.IDLE)

    def _handle_reload(self, model_size: str):
        """Reload model in worker thread."""
        self._bus.emit_model_loading()
        self._set_state(SystemState.MODEL_LOADING, model=model_size)
        try:
            self._platform.load_model(model_size)
            self._current_model = model_size
        except Exception as e:
            print(f"[!] Model reload failed: {e}")
        self._bus.emit_model_ready()
        self._set_state(SystemState.IDLE)

    # ------------------------------------------------------------------
    # Transcription
    # ------------------------------------------------------------------
    def _transcribe(self, audio_np: np.ndarray) -> str:
        audio = audio_np.astype(np.float32) / 32768.0
        duration = len(audio) / SAMPLE_RATE
        rms = float(np.sqrt(np.mean(audio ** 2)))
        print(f"[*] Transcribing {duration:.1f}s audio (RMS: {rms:.4f})")

        if rms < 0.001:
            print("[*] Audio too quiet, skipping")
            return ""

        result = self._platform.transcribe(audio, self.settings.language)
        print(f"[*] Result: {repr(result)}")
        return result

    def _do_final(self, full_audio: np.ndarray):
        """Transcribe the complete recording and publish the final result."""
        text = self._transcribe(full_audio)
        if text:
            text = text[0].upper() + text[1:]
            self._platform.copy_to_clipboard(text)
            self._platform.notify(f"Copied: {text[:80]}")
        self._bus.emit_final_done(text)
        print(f"[*] Final: {text}")
        self._set_state(SystemState.IDLE)

    def _do_command(self, audio: np.ndarray):
        """Transcribe a captured command and run it through the intent graph."""
        text = self._transcribe(audio)
        print(f"[*] Command heard: {text!r}")
        if is_hallucination(text):
            print("[*] Ignored — silence/hallucination, not a command")
            self._set_state(SystemState.IDLE)
            return  # don't notify: never react to phantom audio
        result = self._graph.run(text)
        if self.settings.show_notifications:
            self._platform.notify(result.message)
        self._bus.emit_command_result(text, result.ok, result.message)
        print(f"[*] Command result: ok={result.ok} | {result.message}")
        # Note: we do NOT auto-speak the result anymore — the agent chose
        # whether (and what) to say via the SpeakTool during the loop.
        self._set_state(SystemState.IDLE)

    # ------------------------------------------------------------------
    # Keyword detection
    # ------------------------------------------------------------------
    def _on_kw(self, text: str):
        text = text.strip().lower()
        if not text or text == "[unk]":
            return
        now = time.monotonic()
        if now - self._last_kw < 2.0:
            return

        wake = self._current_wake.lower()
        cmd_wake = self._current_command_wake.lower()

        # Command wake word: arm command capture — the next utterance is
        # interpreted as an action.
        if cmd_wake in text and not self.recording and not self._cmd_active:
            self._last_kw = now
            # If TTS is still speaking the previous result, cut it — the user
            # is starting a new turn, anything queued from before is stale.
            self._speech.cancel_all()
            self._start_command_capture(now)
            return

        if wake in text and not self.recording:
            self._last_kw = now
            self._platform.play_beep(660, 0.06)
            self._bus.emit_wake_up()
            self._set_state(SystemState.WAKE_READY)
            print(f"[*] Wake word detected: {text}")
            return

        if not self.recording and any(k in text for k in START_KEYWORDS):
            self._last_kw = now
            self.recording = True
            with self._lock:
                self._chunk_buf = []
                self._chunk_samples = 0
                self._chunks_text = []
                self._full_audio = []
            self._platform.play_beep(880, 0.08)
            self._bus.emit_start_recording()
            self._set_state(SystemState.RECORDING)
            print("[*] Recording started")

        elif self.recording and any(k in text for k in STOP_KEYWORDS):
            self._last_kw = now
            self.recording = False
            self._platform.play_beep(440, 0.08)
            self._bus.emit_stop_recording()
            self._set_state(SystemState.TRANSCRIBING)
            print("[*] Stopped — finalizing with full audio...")
            with self._lock:
                full = list(self._full_audio)
                self._full_audio = []
                self._chunk_buf = []
                self._chunk_samples = 0
            if full:
                self._work_q.put(("final", np.concatenate(full)))
            else:
                self._bus.emit_final_done("")
                self._set_state(SystemState.IDLE)

    # ------------------------------------------------------------------
    # Command capture — runs on the audio thread
    # ------------------------------------------------------------------
    def _start_command_capture(self, now: float):
        with self._lock:
            self._cmd_active = True
            self._cmd_buf = []
            self._cmd_voiced = False
            self._cmd_t0 = now
            self._cmd_last_voice = now
        self._platform.play_beep(990, 0.07)  # higher pitch — distinct from dictation
        self._bus.emit_command_listening()
        self._set_state(SystemState.COMMAND_LISTENING)
        print(f"[*] {self.settings.command_wake_word.title()} listening for a command...")

    def _capture_command_block(self, data: bytes):
        arr = np.frombuffer(data, dtype=np.int16).copy()
        block = arr.astype(np.float32) / 32768.0
        rms = float(np.sqrt(np.mean(block ** 2))) if block.size else 0.0
        now = time.monotonic()

        with self._lock:
            self._cmd_buf.append(arr)
            if rms >= COMMAND_SILENCE_RMS:
                self._cmd_voiced = True
                self._cmd_last_voice = now
            voiced = self._cmd_voiced
            t0 = self._cmd_t0
            last_voice = self._cmd_last_voice

        self._bus.emit_audio_chunk(arr)  # keep the visualizer alive
        elapsed = now - t0

        if not voiced and elapsed >= COMMAND_INITIAL_TIMEOUT:
            self._cancel_command_capture()
        elif elapsed >= COMMAND_MAX_DURATION or (
            voiced and now - last_voice >= COMMAND_SILENCE_DURATION
        ):
            self._finish_command_capture()

    def _finish_command_capture(self):
        with self._lock:
            self._cmd_active = False
            audio = np.concatenate(self._cmd_buf) if self._cmd_buf else None
            self._cmd_buf = []
        self.rec.Reset()  # drop partial Vosk state accumulated before capture
        if audio is not None and audio.size:
            self._set_state(SystemState.COMMAND_PROCESSING)
            self._work_q.put(("command", audio))
        else:
            self._bus.emit_command_result("", False, "No escuché nada")
            self._set_state(SystemState.IDLE)

    def _cancel_command_capture(self):
        with self._lock:
            self._cmd_active = False
            self._cmd_buf = []
        self.rec.Reset()
        self._bus.emit_command_result("", False, "No escuché ningún comando")
        self._set_state(SystemState.IDLE)
        print("[*] Command capture cancelled (no speech)")

    # ------------------------------------------------------------------
    # Audio streaming
    # ------------------------------------------------------------------
    def _flush_chunk(self):
        with self._lock:
            if not self._chunk_buf:
                return
            chunk = np.concatenate(self._chunk_buf)
            self._chunk_buf = []
            self._chunk_samples = 0
        self._work_q.put(("chunk", chunk))

    def _audio_cb(self, indata, frames, time_info, status):
        if status:
            print(f"[!] {status}")

        data = bytes(indata)

        # Command capture owns the mic while active; Vosk keyword detection pauses.
        if self._cmd_active:
            self._capture_command_block(data)
            return

        if self.recording:
            arr = np.frombuffer(data, dtype=np.int16).copy()
            with self._lock:
                self._chunk_buf.append(arr)
                self._chunk_samples += len(arr)
                self._full_audio.append(arr)
            self._bus.emit_audio_chunk(arr)

            if self._chunk_samples >= int(SAMPLE_RATE * CHUNK_DURATION):
                self._flush_chunk()

        if self.rec.AcceptWaveform(data):
            res = json.loads(self.rec.Result())
            if res.get("text"):
                self._on_kw(res["text"])

    def run(self):
        with sd.RawInputStream(
            samplerate=SAMPLE_RATE, blocksize=BLOCK_SIZE,
            dtype="int16", channels=1, callback=self._audio_cb,
        ):
            print("[*] Listening...")
            self._platform.notify("Vox active")
            while True:
                sd.sleep(500)
