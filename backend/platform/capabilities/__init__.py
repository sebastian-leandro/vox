"""Platform capabilities — typed sub-interfaces of Platform.

Each capability is one cohesive group of OS-specific functions (volume, brightness,
screenshot, ...). The Platform ABC declares them as properties; LinuxPlatform /
MacOSPlatform compose with the concrete implementation under linux/ or macos/.

Tools call these via the Platform: ``self._platform.volume.set_delta(+10)``.
"""

from backend.platform.capabilities.base import (
    BrightnessCapability,
    ScreenshotCapability,
    VolumeCapability,
)
from backend.platform.capabilities.common import (
    SCREENSHOT_MODES,
    ScreenshotAnchor,
    ScreenshotMode,
    ScreenshotRegion,
)

__all__ = [
    "VolumeCapability",
    "BrightnessCapability",
    "ScreenshotCapability",
    "ScreenshotMode",
    "ScreenshotAnchor",
    "ScreenshotRegion",
    "SCREENSHOT_MODES",
]
