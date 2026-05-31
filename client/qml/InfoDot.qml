import QtQuick
import QtQuick.Controls

// Small ⓘ that shows a help tooltip on hover. Keeps help available without
// adding vertical height to each field (compact forms).
Item {
    id: root
    property string help: ""
    implicitWidth: 14
    implicitHeight: 14

    Text {
        anchors.centerIn: parent
        text: "ⓘ"
        color: ma.containsMouse ? "#b0b0b8" : "#5e5e66"
        font.pixelSize: 12
    }
    MouseArea { id: ma; anchors.fill: parent; anchors.margins: -4; hoverEnabled: true }
    ToolTip {
        visible: ma.containsMouse && root.help.length > 0
        text: root.help
        delay: 250
    }
}
