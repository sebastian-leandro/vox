import QtQuick
import QtQuick.Window
import QtQuick.Effects

// The single morphing surface design (Dynamic Island style), platform-agnostic.
//
// Hosted by a window wrapper (LayerShellWindow / ClassicWindow) that handles
// anchoring + always-on-top. This file is JUST the look: a content-hugging dark
// pill at rest that morphs into the dictation card. Bound to SurfaceViewModel as
// `vm` (a context property on the engine). The morph is validated visually.
//
// Design rules (per product feedback):
//  - the pill background is a CONSTANT dark — it never flashes to a state color;
//    only the small status dot inside changes color.
//  - at rest the pill hugs its content (no wasted width) and shows a live state
//    label; the gear reveals on hover so settings is always reachable.
//  - a soft drop shadow (MultiEffect) sits behind the island and follows the morph.
Item {
    id: root

    readonly property bool expanded: vm.mode === "dictation"
    readonly property bool loading: vm.mode === "loading"
    // Easing as INT literals (QEasingCurve.Type values), not `Easing.OutCubic`:
    // the layer-shell plugin pulls the system Qt's QtQuick into a pip-Qt engine and
    // the `Easing` namespace then fails to resolve ("Easing is not defined") — while
    // Font/Text/Animation/Qt still do. Ints sidestep the namespace lookup entirely.
    readonly property int easeStd: 6    // Easing.OutCubic
    readonly property int easeSine: 19  // Easing.InOutSine
    // Gap from the top edge: ~1.5% of the screen height (min 12px). The window
    // wrapper is flush at the top; this offset is where the island actually sits,
    // leaving room above for the shadow.
    readonly property int topGap: Math.max(12, Math.round(Screen.height * 0.015))

    // Collapsed width hugs the dot + state label; grows on hover to reveal the gear.
    readonly property real collapsedWidth: dotText.implicitWidth + 14 + (hover.hovered ? 34 : 14)

    // ---- soft drop shadow (visual only; never interactive) ----
    // The shadow is cast from a TRIVIAL geometry mirror (no children), not the
    // island itself: MultiEffect rasterizes its source every frame, so feeding it
    // the whole animated card (Repeater/Flickable/bindings) would be wasteful — and
    // capturing that complex subtree as a nested component breaks enum resolution
    // in the island's own animations. The mirror is hidden + layered so MultiEffect
    // samples it while the real island draws normally on top, the shadow bleeding out.
    Rectangle {
        id: shadowSrc
        visible: false
        layer.enabled: true
        x: island.x
        y: island.y
        width: island.width
        height: island.height
        radius: island.radius
        color: "#000000"
    }
    MultiEffect {
        source: shadowSrc
        x: island.x
        y: island.y
        width: island.width
        height: island.height
        z: 0
        opacity: island.opacity
        autoPaddingEnabled: true
        blurEnabled: false
        shadowEnabled: true
        // Soft + diffuse so it reads as a shadow, not a hard black outline around
        // the (tall) expanded card. blurMax widens the spread; low opacity keeps it subtle.
        blurMax: 48
        shadowColor: "#000000"
        shadowBlur: 1.0
        shadowVerticalOffset: 4
        shadowOpacity: 0.38
    }

    // ---- the morphing island ----
    Rectangle {
        id: island
        objectName: "island"
        z: 1
        anchors.horizontalCenter: parent.horizontalCenter
        y: root.topGap
        clip: true
        color: "#f21c1c1e"               // consistent dark — never morphs
        border.color: "#26ffffff"
        border.width: 1
        radius: root.expanded ? 16 : height / 2
        width:  root.expanded ? 300 : root.collapsedWidth
        height: root.expanded ? card.implicitHeight : 36
        opacity: vm.surfaceVisible ? 1 : 0

        Behavior on width   { NumberAnimation { duration: 300; easing.type: root.easeStd } }
        Behavior on height  { NumberAnimation { duration: 300; easing.type: root.easeStd } }
        Behavior on radius  { NumberAnimation { duration: 300; easing.type: root.easeStd } }
        Behavior on opacity { NumberAnimation { duration: 180 } }

        HoverHandler { id: hover }

        // ============================================================
        // COLLAPSED — resting / loading pill (live state + hover gear)
        // ============================================================
        Row {
            id: dotText
            anchors.left: parent.left
            anchors.leftMargin: 14
            anchors.verticalCenter: parent.verticalCenter
            spacing: 8
            opacity: root.expanded ? 0 : 1
            visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: 130 } }

            Rectangle {
                width: 9; height: 9; radius: 4.5
                anchors.verticalCenter: parent.verticalCenter
                color: vm.dotColor
                // breathe while loading or actively listening
                SequentialAnimation on opacity {
                    running: root.loading || vm.recording
                    loops: Animation.Infinite
                    NumberAnimation { from: 1.0; to: 0.3; duration: 560; easing.type: root.easeSine }
                    NumberAnimation { from: 0.3; to: 1.0; duration: 560; easing.type: root.easeSine }
                }
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                verticalAlignment: Text.AlignVCenter
                text: vm.pillStateText
                color: "#e9e9ee"
                font.pixelSize: 12
                font.weight: Font.Medium
            }
        }

        Text {
            id: collapsedGear
            text: "⚙"                // ⚙
            anchors.right: parent.right
            anchors.rightMargin: 12
            anchors.verticalCenter: parent.verticalCenter
            anchors.verticalCenterOffset: -1   // ⚙ glyph renders low in its box
            verticalAlignment: Text.AlignVCenter
            color: collapsedGearMa.containsMouse ? "#ffffff" : "#9b9ba1"
            font.pixelSize: 14
            opacity: (!root.expanded && hover.hovered) ? 1 : 0
            visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: 150 } }
            MouseArea {
                id: collapsedGearMa
                anchors.fill: parent
                anchors.margins: -7
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: vm.requestOpenSettings()
            }
        }

        // ============================================================
        // EXPANDED — dictation card (status + bars + transcript)
        // ============================================================
        Item {
            id: card
            width: 300
            implicitHeight: topArea.height + tx.height
            opacity: root.expanded ? 1 : 0
            visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: 200 } }

            // ---- top area: status + bars ----
            Item {
                id: topArea
                width: parent.width
                height: 68

                Rectangle {
                    id: statusDot
                    x: 16; y: 17; width: 10; height: 10; radius: 5
                    color: vm.recording ? "#ff453a" : (vm.ready ? "#c8007aff" : "#968e8e93")
                    SequentialAnimation on opacity {
                        running: vm.recording
                        loops: Animation.Infinite
                        NumberAnimation { from: 1.0; to: 0.25; duration: 530 }
                        NumberAnimation { from: 0.25; to: 1.0; duration: 530 }
                    }
                }

                Text {
                    x: 35; y: 14
                    text: vm.statusText
                    color: "#ffffff"
                    font.pointSize: 12
                    font.weight: Font.DemiBold
                }

                Text {
                    anchors.right: parent.right
                    anchors.rightMargin: 13
                    y: 16
                    text: vm.recording ? vm.timerText : vm.configText
                    color: "#8e8e93"
                    font.pointSize: vm.recording ? 10 : 9
                }

                Text {
                    id: cardGear
                    text: "⚙"
                    color: cardGearMa.containsMouse ? "#ffffff" : "#b4b4b9"
                    font.pixelSize: 15
                    visible: vm.gearVisible
                    anchors.right: parent.right
                    anchors.rightMargin: 11
                    anchors.top: parent.top
                    anchors.topMargin: 7
                    MouseArea {
                        id: cardGearMa
                        anchors.fill: parent
                        anchors.margins: -6
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: vm.requestOpenSettings()
                    }
                }

                Row {
                    y: 34; height: 28
                    spacing: 7
                    anchors.horizontalCenter: parent.horizontalCenter
                    Repeater {
                        model: 5
                        Rectangle {
                            width: 5
                            radius: 2.5
                            height: Math.max(6, vm.levels[index] * 28)
                            anchors.verticalCenter: parent.verticalCenter
                            color: Qt.rgba(215 / 255, 215 / 255, 220 / 255,
                                           (160 + vm.levels[index] * 95) / 255)
                        }
                    }
                }

                Rectangle {
                    x: 14; y: 67; width: parent.width - 28; height: 1
                    color: "#643a3a3c"
                }
            }

            // ---- transcript area ----
            Column {
                id: tx
                anchors.top: topArea.bottom
                x: 14
                width: parent.width - 28
                topPadding: 6
                bottomPadding: 10
                spacing: 4

                Item {
                    width: parent.width
                    height: 22
                    Text {
                        anchors.left: parent.left
                        anchors.verticalCenter: parent.verticalCenter
                        text: vm.headerLabel
                        color: "#8e8e93"
                        font.pixelSize: 9
                        font.weight: Font.DemiBold
                    }
                }

                Flickable {
                    id: txFlick
                    width: parent.width
                    height: Math.min(180, Math.max(20, txText.implicitHeight))
                    contentWidth: width
                    contentHeight: txText.implicitHeight
                    clip: true
                    onContentHeightChanged: contentY = Math.max(0, contentHeight - height)
                    Text {
                        id: txText
                        width: txFlick.width
                        text: vm.shownText.length > 0 ? vm.shownText : vm.placeholder
                        color: vm.shownText.length > 0 ? "#e6e6eb" : "#6e6e73"
                        font.pixelSize: 13
                        wrapMode: Text.WordWrap
                    }
                }
            }
        }
    }
}
