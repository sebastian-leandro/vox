"""Linux implementations of the platform capabilities (KDE+Wayland tested).

Each capability is one file:
- :mod:`volume`     — wpctl (PipeWire)
- :mod:`brightness` — kscreen-doctor (DDC/CI) with brightnessctl fallback
- :mod:`screenshot` — spectacle, post-processed with `magick` for cropped regions
"""

from app.platform.capabilities.linux.brightness import LinuxBrightness
from app.platform.capabilities.linux.screenshot import LinuxScreenshot
from app.platform.capabilities.linux.volume import LinuxVolume

__all__ = ["LinuxVolume", "LinuxBrightness", "LinuxScreenshot"]
