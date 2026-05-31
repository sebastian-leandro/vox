import QtQuick

// A compact row: label (+ ⓘ help) on the left, the small custom Toggle on the right.
Item {
    id: root
    property string label: ""
    property string help: ""
    property bool checked: false
    signal toggled(bool v)

    width: parent ? parent.width : 0
    implicitHeight: 30

    Row {
        anchors.left: parent.left
        anchors.right: tg.left
        anchors.rightMargin: 12
        anchors.verticalCenter: parent.verticalCenter
        spacing: 5
        Text {
            text: root.label
            color: "#c8c8ce"
            font.pixelSize: 12
            font.weight: Font.Medium
            anchors.verticalCenter: parent.verticalCenter
        }
        InfoDot { help: root.help; visible: root.help.length > 0; anchors.verticalCenter: parent.verticalCenter }
    }
    Toggle {
        id: tg
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        checked: root.checked
        onToggled: (v) => root.toggled(v)
    }
}
