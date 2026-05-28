"""Animated bar visualizer — GPT-style vertical audio level indicator."""

import numpy as np
from PyQt6.QtCore import Qt, QTimer, QRectF
from PyQt6.QtGui import QPainter, QColor
from PyQt6.QtWidgets import QWidget

from app.client.consts.ui import NUM_BARS, BAR_W, BAR_GAP, BAR_MAX_H, BAR_MIN_H


class BarVisualizer(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(NUM_BARS * (BAR_W + BAR_GAP) - BAR_GAP, BAR_MAX_H + 2)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._lvl = [0.0] * NUM_BARS
        self._tgt = [0.0] * NUM_BARS
        self._on = False
        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._step)
        self._tmr.setInterval(30)

    def set_active(self, on: bool) -> None:
        self._on = on
        if on:
            self._tmr.start()
        else:
            self._tgt = [0.0] * NUM_BARS
            self._tmr.start()
            QTimer.singleShot(600, lambda: not self._on and self._tmr.stop())

    def push_audio(self, data: np.ndarray) -> None:
        if not self._on:
            return
        fd = np.abs(data.astype(np.float32)) / 32768.0
        cs = max(1, len(fd) // NUM_BARS)
        for i in range(NUM_BARS):
            s = i * cs
            e = min(s + cs, len(fd))
            if s < len(fd):
                rms = np.sqrt(np.mean(fd[s:e] ** 2))
                self._tgt[i] = min(1.0, rms * 18.0) ** 0.45

    def _step(self):
        for i in range(NUM_BARS):
            d = self._tgt[i] - self._lvl[i]
            if abs(d) > 0.002:
                self._lvl[i] += d * (0.45 if d > 0 else 0.10)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        h = self.height()
        pitch = BAR_W + BAR_GAP
        xo = (self.width() - (NUM_BARS * pitch - BAR_GAP)) // 2
        for i in range(NUM_BARS):
            lv = self._lvl[i]
            bh = max(BAR_MIN_H, int(lv * BAR_MAX_H))
            x = xo + i * pitch
            y = (h - bh) // 2
            a = int(160 + lv * 95)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(215, 215, 220, a))
            p.drawRoundedRect(QRectF(x, y, BAR_W, bh), BAR_W / 2, BAR_W / 2)
        p.end()
