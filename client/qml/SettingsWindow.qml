import QtQuick
import QtQuick.Window

// Preferences dialog — frameless dark rounded window, draggable header, TABS with
// a sliding underline for the active group, compact controls. No scroll: the
// window animates its height to fit the active tab (so adding options later just
// grows that tab, never an infinite scroll). Bound to SettingsViewModel as `vm`.
// Save persists + reloads the backend; Cancel reverts the live-applied prefs.
Window {
    id: win
    objectName: "settingsWindow"
    flags: Qt.Dialog | Qt.FramelessWindowHint
    modality: Qt.ApplicationModal
    color: "transparent"
    visible: true
    width: 500

    // Dark palette cascades to the Basic-styled controls inside the components.
    palette.window: "#1c1c1e"
    palette.windowText: "#e9e9ee"
    palette.base: "#2c2c2e"
    palette.text: "#e9e9ee"
    palette.button: "#2c2c2e"
    palette.buttonText: "#e9e9ee"
    palette.highlight: "#0a84ff"
    palette.highlightedText: "#ffffff"
    palette.placeholderText: "#6e6e76"
    palette.mid: "#3a3a3c"
    palette.dark: "#1c1c1e"

    // Height = chrome + the active tab's content. Animated so switching tabs
    // grows/shrinks the window instead of scrolling.
    readonly property real activeH: tabStrip.current === 0 ? tab0.implicitHeight
                                  : tabStrip.current === 1 ? tab1.implicitHeight
                                  : tab2.implicitHeight
    height: Math.min(Screen.height * 0.9, 182 + activeH)
    Behavior on height { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }

    x: Math.round((Screen.width - width) / 2)
    y: Math.round((Screen.height - height) / 2)

    function commit() { vm.save(); win.close() }
    function dismiss() { vm.cancel(); win.close() }

    Rectangle {
        anchors.fill: parent
        radius: 16
        color: "#1c1c1e"
        border.color: "#26ffffff"
        border.width: 1
    }

    // ---- header (drag to move) ----
    Item {
        id: header
        anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
        height: 52
        MouseArea { anchors.fill: parent; onPressed: win.startSystemMove() }
        Text {
            anchors.left: parent.left; anchors.leftMargin: 20
            anchors.verticalCenter: parent.verticalCenter
            text: vm.label("settings.title")
            color: "#ffffff"; font.pixelSize: 15; font.weight: Font.DemiBold; font.letterSpacing: 1
        }
        Text {
            anchors.right: parent.right; anchors.rightMargin: 18
            anchors.verticalCenter: parent.verticalCenter
            text: "✕"
            color: closeMa.containsMouse ? "#ffffff" : "#8e8e93"; font.pixelSize: 16
            MouseArea {
                id: closeMa; anchors.fill: parent; anchors.margins: -8
                hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: win.dismiss()
            }
        }
    }

    // ---- tab strip (sliding underline) ----
    Item {
        id: tabStrip
        anchors.top: header.bottom; anchors.left: parent.left; anchors.right: parent.right
        height: 40
        property int current: 0
        readonly property int count: 3
        readonly property real tabW: width / count

        Row {
            Repeater {
                model: [vm.label("settings.tab.transcription"),
                        vm.label("settings.tab.commands"),
                        vm.label("settings.tab.interface")]
                delegate: Item {
                    width: tabStrip.tabW
                    height: tabStrip.height
                    Text {
                        anchors.centerIn: parent
                        text: modelData
                        color: tabStrip.current === index ? "#ffffff" : "#8e8e93"
                        font.pixelSize: 13
                        font.weight: tabStrip.current === index ? Font.DemiBold : Font.Normal
                    }
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: tabStrip.current = index
                    }
                }
            }
        }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: "#22ffffff" }
        Rectangle {  // active-tab underline
            height: 2; radius: 1; color: "#0a84ff"
            anchors.bottom: parent.bottom
            width: tabStrip.tabW * 0.5
            x: tabStrip.tabW * tabStrip.current + (tabStrip.tabW - width) / 2
            Behavior on x { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
        }
    }

    // ---- tab content (only the active column is visible) ----
    Item {
        id: body
        anchors.top: tabStrip.bottom; anchors.bottom: footer.top
        anchors.left: parent.left; anchors.right: parent.right
        anchors.leftMargin: 20; anchors.rightMargin: 20

        Column {
            id: tab0
            y: 18; width: parent.width; spacing: 14
            visible: tabStrip.current === 0
            SettingsCombo {
                label: vm.label("settings.language"); help: vm.label("settings.help.language")
                options: vm.languages; value: vm.language; onChosen: (v) => vm.language = v
            }
            SettingsCombo {
                label: vm.label("settings.whisper_model"); help: vm.label("settings.help.whisper_model")
                options: vm.whisperModels; value: vm.whisperModel; onChosen: (v) => vm.whisperModel = v
            }
            SettingsField {
                label: vm.label("settings.wake_word"); help: vm.label("settings.help.wake_word")
                placeholder: vm.label("settings.wake_word.placeholder")
                value: vm.wakeWord; onEdited: (v) => vm.wakeWord = v
            }
        }

        Column {
            id: tab1
            y: 18; width: parent.width; spacing: 14
            visible: tabStrip.current === 1
            SettingsCombo {
                label: vm.label("settings.ai_backend"); help: vm.label("settings.help.ai_backend")
                options: vm.aiBackends; value: vm.aiBackend; onChosen: (v) => vm.aiBackend = v
            }
            SettingsCombo {
                label: vm.label("settings.agent_model"); help: vm.label("settings.help.agent_model")
                options: vm.ollamaModels; value: vm.agentModel; allowCustom: true; onChosen: (v) => vm.agentModel = v
            }
            SettingsCombo {
                label: vm.label("settings.classifier_model"); help: vm.label("settings.help.classifier_model")
                options: vm.ollamaModels; value: vm.classifierModel; allowCustom: true; onChosen: (v) => vm.classifierModel = v
            }
            SettingsField {
                label: vm.label("settings.command_wake_word"); help: vm.label("settings.help.command_wake_word")
                placeholder: vm.label("settings.command_wake_word.placeholder")
                value: vm.commandWakeWord; onEdited: (v) => vm.commandWakeWord = v
            }
            SettingsToggle {
                label: vm.label("settings.tts_enabled"); help: vm.label("settings.help.tts_enabled")
                checked: vm.ttsEnabled; onToggled: (v) => vm.ttsEnabled = v
            }
            SettingsCombo {
                label: vm.label("settings.tts_voice"); help: vm.label("settings.help.tts_voice")
                options: vm.voices; value: vm.ttsVoice; allowCustom: true; onChosen: (v) => vm.ttsVoice = v
            }
            Rectangle {
                width: 120; height: 30; radius: 7
                color: testMa.containsMouse ? "#34343a" : "#2c2c2e"
                border.color: "#3a3a3c"; border.width: 1
                Text { anchors.centerIn: parent; text: "▶  " + vm.label("settings.tts_test"); color: "#e9e9ee"; font.pixelSize: 12 }
                MouseArea { id: testMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: vm.testVoice() }
            }
            Column {  // live VRAM (hidden without GPU)
                width: parent.width; spacing: 6
                visible: vm.vramHasGpu
                Text { text: vm.label("settings.vram.title"); color: "#7f7f86"; font.pixelSize: 10; font.weight: Font.Bold; font.letterSpacing: 1 }
                Rectangle {
                    width: parent.width; height: 6; radius: 3; color: "#3a3a3c"
                    Rectangle { width: parent.width * (vm.vramPercent / 100); height: parent.height; radius: 3; color: "#0a84ff" }
                }
                Text { text: vm.vramFreeText; color: "#9b9ba1"; font.pixelSize: 11 }
                Text { text: vm.vramEstText; color: "#9b9ba1"; font.pixelSize: 11 }
            }
        }

        Column {
            id: tab2
            y: 18; width: parent.width; spacing: 16
            visible: tabStrip.current === 2
            SettingsCombo {
                label: vm.label("settings.ui_language"); help: vm.label("settings.help.ui_language")
                options: vm.uiLanguages; value: vm.uiLanguage; onChosen: (v) => vm.uiLanguage = v
            }
            SettingsToggle {
                label: vm.label("settings.pill_enabled"); help: vm.label("settings.help.pill_enabled")
                checked: vm.pillEnabled; onToggled: (v) => vm.pillEnabled = v
            }
            SettingsToggle {
                label: vm.label("settings.pill_always_visible"); help: vm.label("settings.help.pill_always_visible")
                checked: vm.pillAlwaysVisible; onToggled: (v) => vm.pillAlwaysVisible = v
            }
            SettingsToggle {
                label: vm.label("settings.show_notifications"); help: vm.label("settings.help.show_notifications")
                checked: vm.showNotifications; onToggled: (v) => vm.showNotifications = v
            }
        }
    }

    // ---- footer ----
    Item {
        id: footer
        anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right
        height: 56
        Rectangle { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: 1; color: "#22ffffff" }
        Row {
            anchors.right: parent.right; anchors.rightMargin: 20
            anchors.verticalCenter: parent.verticalCenter
            spacing: 10
            Rectangle {
                width: 92; height: 32; radius: 8; color: "transparent"
                Text { anchors.centerIn: parent; text: vm.label("settings.cancel"); color: cancelMa.containsMouse ? "#ffffff" : "#9b9ba1"; font.pixelSize: 13 }
                MouseArea { id: cancelMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: win.dismiss() }
            }
            Rectangle {
                width: 92; height: 32; radius: 8
                color: saveMa.containsMouse ? "#3a96ff" : "#0a84ff"
                Text { anchors.centerIn: parent; text: vm.label("settings.save"); color: "#ffffff"; font.pixelSize: 13; font.weight: Font.DemiBold }
                MouseArea { id: saveMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: win.commit() }
            }
        }
    }
}
