import QtQuick
import QtQuick.Controls

// Compact labelled text input. Shows the CURRENT value (text: value); user edits
// push out via edited() — onTextEdited fires only on user input, so there is no
// binding loop with the bound value.
Column {
    id: root
    property string label: ""
    property string help: ""
    property string placeholder: ""
    property string value: ""
    signal edited(string v)

    width: parent ? parent.width : 0
    spacing: 5

    Row {
        spacing: 5
        Text { text: root.label; color: "#c8c8ce"; font.pixelSize: 12; font.weight: Font.Medium }
        InfoDot { help: root.help; visible: root.help.length > 0; anchors.verticalCenter: parent.verticalCenter }
    }
    TextField {
        width: parent.width
        height: 34
        text: root.value
        placeholderText: root.placeholder
        onTextEdited: root.edited(text)
        color: "#e9e9ee"
        placeholderTextColor: "#6e6e76"
        font.pixelSize: 13
        leftPadding: 10
        rightPadding: 10
        topPadding: 0
        bottomPadding: 0
        verticalAlignment: TextInput.AlignVCenter
        selectByMouse: true
        background: Rectangle {
            radius: 7
            color: "#2c2c2e"
            border.color: parent.activeFocus ? "#0a84ff" : "#3a3a3c"
            border.width: 1
        }
    }
}
