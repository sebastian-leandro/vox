"""Platform factory — returns the right implementation for the current OS."""

import sys

from app.platform.base import Platform


def get_platform() -> Platform:
    if sys.platform == "darwin":
        from app.platform.macos import MacOSPlatform
        return MacOSPlatform()
    else:
        from app.platform.linux import LinuxPlatform
        return LinuxPlatform()


__all__ = ["Platform", "get_platform"]
