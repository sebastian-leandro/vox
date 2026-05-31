import QtQuick
import QtQuick.Window

// Classic host — X11, macOS, and Wayland-without-layer-shell (GNOME/Mutter).
//
// A frameless tool window kept on top via WindowStaysOnTopHint, positioned at
// top-center. X11 and macOS honor absolute x/y, so it lands where we ask; on
// GNOME-Wayland the compositor ignores positioning (degraded best-effort — the
// always-on-top hint still applies). The top gap matches SurfaceContent's island.y
// reading so the input mask (set in qml_surface.py) lines up across backends.
//
// macOS note: floating over native fullscreen Spaces needs an NSWindow.level /
// collectionBehavior tweak via PyObjC — a documented follow-up, not wired here.
Window {
    id: win
    objectName: "surfaceWindow"
    visible: true
    width: 360
    height: 360
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
    color: "transparent"
    x: Math.round((Screen.desktopAvailableWidth - width) / 2)
    y: 0

    SurfaceContent { anchors.fill: parent }
}
