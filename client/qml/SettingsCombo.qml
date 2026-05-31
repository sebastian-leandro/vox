import QtQuick
import QtQuick.Controls

// Compact labelled combo (Basic style + dark palette). Bound to a [{value,label}]
// list; emits chosen(value). allowCustom makes it editable (type a custom value).
Column {
    id: root
    property string label: ""
    property string help: ""
    property var options: []
    property string value: ""
    property bool allowCustom: false
    signal chosen(string v)

    width: parent ? parent.width : 0
    spacing: 5

    Row {
        spacing: 5
        Text { text: root.label; color: "#c8c8ce"; font.pixelSize: 12; font.weight: Font.Medium }
        InfoDot { help: root.help; visible: root.help.length > 0; anchors.verticalCenter: parent.verticalCenter }
    }
    ComboBox {
        id: combo
        width: parent.width
        height: 34
        model: root.options
        textRole: "label"
        valueRole: "value"
        editable: root.allowCustom
        font.pixelSize: 13
        onActivated: root.chosen(currentValue)
        // Typed/entered text: if it matches a known label use that option's value
        // (not the label-with-VRAM-hint); otherwise it's a genuine custom value.
        onAccepted: if (root.allowCustom) {
            var i = find(editText)
            root.chosen(i >= 0 ? valueAt(i) : editText)
        }
        // Set the current selection imperatively AFTER the model is populated — a
        // `currentIndex: indexOfValue(value)` binding evaluates before the model is
        // ready (→ -1) and never re-runs, leaving the combo blank.
        Component.onCompleted: {
            currentIndex = indexOfValue(root.value)
            if (root.allowCustom && currentIndex < 0) editText = root.value
        }

        background: Rectangle {
            radius: 7
            color: "#2c2c2e"
            border.color: combo.activeFocus ? "#0a84ff" : "#3a3a3c"
            border.width: 1
        }
        indicator: Text {
            x: combo.width - 22
            y: (combo.height - height) / 2
            text: "▾"
            color: "#8e8e93"
            font.pixelSize: 12
        }
        delegate: ItemDelegate {
            width: combo.width
            height: 30
            highlighted: combo.highlightedIndex === index
            contentItem: Text {
                text: (typeof modelData === "object" && modelData.label !== undefined) ? modelData.label : modelData
                color: "#e9e9ee"
                font.pixelSize: 13
                verticalAlignment: Text.AlignVCenter
                elide: Text.ElideRight
            }
            background: Rectangle {
                radius: 5
                color: highlighted ? "#0a84ff" : "transparent"
            }
        }
        popup: Popup {
            y: combo.height + 4
            width: combo.width
            padding: 4
            implicitHeight: Math.min(list.contentHeight + 8, 240)
            background: Rectangle { radius: 8; color: "#2c2c2e"; border.color: "#48484a"; border.width: 1 }
            contentItem: ListView {
                id: list
                clip: true
                implicitHeight: contentHeight
                model: combo.popup.visible ? combo.delegateModel : null
                currentIndex: combo.highlightedIndex
                ScrollIndicator.vertical: ScrollIndicator {}
            }
        }
    }
}
