"""OS identifier enum used by the platform layer."""

from __future__ import annotations

from enum import StrEnum


class OSNames(StrEnum):
    DARWIN = "darwin"
    LINUX = "linux"
