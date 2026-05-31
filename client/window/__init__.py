"""Overlay-window backends — load the platform-appropriate Surface window.

The Surface design lives ONCE in ``client/qml/SurfaceContent.qml``. The *window*
that hosts it varies by platform, so each variant is a thin QML wrapper:

- ``LayerShellWindow.qml`` — Wayland + wlr-layer-shell (KWin, sway, Hyprland):
  anchors to the top edge in the OVERLAY layer → real top-anchor + always-on-top
  (even over fullscreen). The ONLY robust way to do this on Wayland.
- ``ClassicWindow.qml`` — X11, macOS, and Wayland-without-layer-shell (GNOME):
  a frameless tool window with ``WindowStaysOnTopHint`` positioned at top-center.

Detection is by *capability*, not OS name (the QML ``import org.kde.layershell``
can't be conditional, so we try the layer-shell wrapper and fall back to classic
if it fails to load). ``VOX_OVERLAY_BACKEND=classic|layershell`` forces one.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QGuiApplication

_QML_DIR = Path(__file__).parent.parent / "qml"
_LAYERSHELL = _QML_DIR / "LayerShellWindow.qml"
_CLASSIC = _QML_DIR / "ClassicWindow.qml"

# System QML import paths where the KDE LayerShellQt plugin ships, per distro.
# pip-PyQt6 bundles its own Qt with its own QML dir, so the system one must be
# added explicitly. Honor QML_IMPORT_PATH first so unlisted distros still work.
_SYSTEM_QML_PATHS: tuple[str, ...] = (
    "/usr/lib/qt6/qml",                 # Arch
    "/usr/lib/x86_64-linux-gnu/qt6/qml",  # Debian / Ubuntu
    "/usr/lib64/qt6/qml",               # Fedora / openSUSE
    "/usr/lib/qt/qml",                  # misc
)


def _is_wayland() -> bool:
    """True only when the *active* Qt platform plugin is native Wayland.
    layer-shell needs the wayland plugin — under XWayland (xcb) it'd no-op."""
    return QGuiApplication.platformName().startswith("wayland")


def _add_system_qml_paths(engine) -> None:
    env = os.environ.get("QML_IMPORT_PATH") or os.environ.get("QML2_IMPORT_PATH")
    candidates = (env.split(os.pathsep) if env else ()) + _SYSTEM_QML_PATHS
    for path in candidates:
        if path and Path(path).is_dir():
            engine.addImportPath(path)


def _try_load(engine, qml: Path):
    """Load one wrapper into the engine. Returns the new root object, or None if
    the QML failed to instantiate (e.g. layer-shell import unavailable)."""
    before = len(engine.rootObjects())
    engine.load(QUrl.fromLocalFile(str(qml)))
    roots = engine.rootObjects()
    return roots[-1] if len(roots) > before else None


def _candidates() -> list[tuple[str, Path]]:
    """Ordered (name, qml) attempts for this runtime. First that loads wins."""
    forced = os.environ.get("VOX_OVERLAY_BACKEND", "").strip().lower()
    if forced == "classic":
        return [("classic", _CLASSIC)]
    if forced == "layershell":
        return [("layershell", _LAYERSHELL)]
    # macOS / X11: classic positions itself (the compositor honors x/y).
    if sys.platform == "darwin" or not _is_wayland():
        return [("classic", _CLASSIC)]
    # Wayland: prefer layer-shell, fall back to classic (GNOME/Mutter, etc.).
    return [("layershell", _LAYERSHELL), ("classic", _CLASSIC)]


def load_surface_window(engine) -> tuple[object, str]:
    """Load the best available Surface window into ``engine``. The engine must
    already have the ``vm`` context property set. Returns (window, backend_name).
    Raises RuntimeError if no backend could be instantiated."""
    _add_system_qml_paths(engine)
    for name, qml in _candidates():
        window = _try_load(engine, qml)
        if window is not None:
            return window, name
    raise RuntimeError("No Surface overlay backend could load (QML errors above).")
