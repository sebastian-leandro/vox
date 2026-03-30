"""Core audio listener — keyword detection (Vosk) + transcription via Platform."""

import json
import queue
import threading
import time

import numpy as np
import sounddevice as sd
import vosk

from app.config import (
    SAMPLE_RATE, BLOCK_SIZE, VOSK_MODEL_PATH,
    START_KEYWORDS, STOP_KEYWORDS, CHUNK_DURATION,
)
from app.logic.bridge import Bridge
from app.logic.settings_manager import SettingsManager
from app.platform import Platform


class Listener:
    _STOP = object()

    def __init__(self, bridge: Bridge, settings: SettingsManager, platform: Platform):
        self.bridge = bridge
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

        self.recording = False
        self._lock = threading.Lock()
        self._chunk_buf: list[np.ndarray] = []
        self._chunk_samples = 0
        self._chunks_text: list[str] = []
        self._full_audio: list[np.ndarray] = []
        self._last_kw = 0.0

        self._work_q: queue.Queue = queue.Queue()
        self._worker = threading.Thread(target=self._worker_loop, daemon=True)
        self._worker.start()

    def _init_recognizer(self):
        """Initialize Vosk recognizer with current grammar including wake word."""
        wake = self.settings.wake_word
        keywords = [wake] + START_KEYWORDS + STOP_KEYWORDS + ["[unk]"]
        grammar = json.dumps(keywords)
        self.rec = vosk.KaldiRecognizer(self._vosk_model, SAMPLE_RATE, grammar)
        self._current_wake = wake
        print(f"[*] Vosk grammar: {keywords}")

    def shutdown(self):
        self._work_q.put(self._STOP)

    def on_settings_changed(self):
        """Called from main thread when settings are updated."""
        new_wake = self.settings.wake_word
        if new_wake != self._current_wake:
            self._init_recognizer()

        new_model = self.settings.whisper_model
        if new_model != self._current_model:
            self._work_q.put(("reload_model", new_model))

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
                else:
                    text = self._transcribe(job[1])
                    if text:
                        self._chunks_text.append(text)
                        self.bridge.text_chunk.emit(text)
            except Exception as e:
                print(f"[!] Worker error ({kind}): {e}")
                if kind == "final":
                    self.bridge.final_done.emit("")

    def _handle_reload(self, model_size: str):
        """Reload model in worker thread."""
        self.bridge.model_loading.emit()
        try:
            self._platform.load_model(model_size)
            self._current_model = model_size
        except Exception as e:
            print(f"[!] Model reload failed: {e}")
        self.bridge.model_ready.emit()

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
        self.bridge.final_done.emit(text)
        print(f"[*] Final: {text}")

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

        if wake in text and not self.recording:
            self._last_kw = now
            self._platform.play_beep(660, 0.06)
            self.bridge.wake_up.emit()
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
            self.bridge.start_recording.emit()
            print("[*] Recording started")

        elif self.recording and any(k in text for k in STOP_KEYWORDS):
            self._last_kw = now
            self.recording = False
            self._platform.play_beep(440, 0.08)
            self.bridge.stop_recording.emit()
            print("[*] Stopped — finalizing with full audio...")
            with self._lock:
                full = list(self._full_audio)
                self._full_audio = []
                self._chunk_buf = []
                self._chunk_samples = 0
            if full:
                self._work_q.put(("final", np.concatenate(full)))
            else:
                self.bridge.final_done.emit("")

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

        if self.recording:
            arr = np.frombuffer(data, dtype=np.int16).copy()
            with self._lock:
                self._chunk_buf.append(arr)
                self._chunk_samples += len(arr)
                self._full_audio.append(arr)
            self.bridge.audio_chunk.emit(arr)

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
