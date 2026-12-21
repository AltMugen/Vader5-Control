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
    property int value: 0
    property int minimum: 0
    property int maximum: 65535
    signal edited(int value)
    implicitWidth: 110
    implicitHeight: 32

    Rectangle {
        anchors.fill: parent
        radius: 6
        color: "#141923"
        border.color: field.activeFocus ? theme.accent : theme.border

        TextField {
            id: field
            anchors.fill: parent
            horizontalAlignment: Text.AlignHCenter
            color: theme.textMain
            selectByMouse: true
            background: null
            onEditingFinished: {
                var parsed = parseInt(text, 10)
                if (isNaN(parsed) || parsed < root.minimum || parsed > root.maximum) {
                    text = String(root.value)
                } else {
                    root.edited(parsed)
                }
            }
        }
    }

    Binding {
        target: field
        property: "text"
        value: String(root.value)
        restoreMode: Binding.RestoreNone
    }
}
