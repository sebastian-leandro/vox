"""macOS implementations of the platform capabilities.

- :mod:`volume`     — osascript (set volume output volume X)
- :mod:`brightness` — `brightness` binary (brew install brightness)
- :mod:`screenshot` — screencapture (-R x,y,w,h, -i interactive, -W window)
"""

from backend.platform.capabilities.macos.brightness import MacOSBrightness
from backend.platform.capabilities.macos.screenshot import MacOSScreenshot
from backend.platform.capabilities.macos.volume import MacOSVolume

__all__ = ["MacOSVolume", "MacOSBrightness", "MacOSScreenshot"]
