import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: root
    function tr(text) {
        if (typeof i18n !== "undefined" && i18n)
            return i18n.tr(text, (typeof bridge !== "undefined" && bridge && bridge.language) ? bridge.language : "ru")
        return text
    }
    property var theme
    property string value: "#000000"
    signal edited(string color)
    implicitWidth: 150
    implicitHeight: 32

    RowLayout {
        anchors.fill: parent
        spacing: 6

        Rectangle {
            Layout.preferredWidth: 30
            Layout.preferredHeight: 30
            radius: 5
            color: /^#[0-9a-fA-F]{6}$/.test(root.value) ? root.value : "#000000"
            border.color: mouse.containsMouse || activeFocus ? theme.accent : "#65748e"
            border.width: mouse.containsMouse || activeFocus ? 2 : 1
            activeFocusOnTab: true
            Accessible.role: Accessible.Button
            Accessible.name: root.tr("Выберите цвет") + " " + root.value
            function choose() {
                root.theme.chooseColor(root)
            }
            Keys.onSpacePressed: choose()
            Keys.onReturnPressed: choose()
            Accessible.onPressAction: choose()
            MouseArea {
                id: mouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: parent.choose()
            }
            ToolTip.visible: mouse.containsMouse
            ToolTip.text: root.tr("Выберите цвет")
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 30
            radius: 6
            color: "#141923"
            border.color: field.activeFocus ? theme.accent : theme.border

            TextField {
                id: field
                anchors.fill: parent
                leftPadding: 8
                color: theme.textMain
                selectByMouse: true
                background: null
                font.family: "monospace"
                onEditingFinished: {
                    var textValue = text.trim()
                    if (/^[0-9a-fA-F]{6}$/.test(textValue)) textValue = "#" + textValue
                    if (!/^#[0-9a-fA-F]{6}$/.test(textValue)) {
                        text = root.value
                    } else {
                        if (textValue.toLowerCase() !== root.value.toLowerCase())
                            root.edited(textValue.toLowerCase())
                        text = root.value
                    }
                }
            }
        }
    }

    Binding {
        target: field
        property: "text"
        value: root.value
        restoreMode: Binding.RestoreNone
    }
}
