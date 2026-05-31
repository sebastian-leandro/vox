import QtQuick

// Compact animated switch (pill track + sliding knob). Small by design — the
// Material Switch looked right but was too big; this matches the look at our size.
Item {
    id: root
    property bool checked: false
    signal toggled(bool v)

    implicitWidth: 38
    implicitHeight: 22

    Rectangle {
        anchors.fill: parent
        radius: height / 2
        color: root.checked ? "#0a84ff" : "#48484a"
        Behavior on color { ColorAnimation { duration: 150 } }
    }
    Rectangle {
        width: parent.height - 4
        height: width
        radius: width / 2
        y: 2
        x: root.checked ? parent.width - width - 2 : 2
        color: "#ffffff"
        Behavior on x { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
    }
    MouseArea {
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
        onClicked: { root.checked = !root.checked; root.toggled(root.checked) }
    }
}
