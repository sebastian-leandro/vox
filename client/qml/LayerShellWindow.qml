import QtQuick
import QtQuick.Window
import org.kde.layershell as LayerShell

// Wayland + wlr-layer-shell host (KWin, sway, Hyprland, wlroots).
//
// Anchored to the TOP edge in the OVERLAY layer → real top-anchor + always-on-top
// (stays above fullscreen windows; the compositor owns the position, so it is not
// draggable — consistent with the fixed Dynamic Island design). The top gap lives
// inside SurfaceContent (island.y), so this surface is flush at the top and
// reserves no exclusive zone. If the `org.kde.layershell` import is unavailable,
// this file fails to load and client/window falls back to ClassicWindow.qml.
Window {
    id: win
    objectName: "surfaceWindow"
    visible: true
    width: 360
    height: 360
    color: "transparent"

    LayerShell.Window.anchors: LayerShell.Window.AnchorTop
    LayerShell.Window.layer: LayerShell.Window.LayerOverlay
    LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityNone

    SurfaceContent { anchors.fill: parent }
}
