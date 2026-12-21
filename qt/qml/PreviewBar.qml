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
    property var colors: []
    implicitHeight: 44

    RowLayout {
        anchors.fill: parent
        spacing: 4

        Repeater {
            model: root.colors
            delegate: Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumWidth: 18
                radius: 5
                color: modelData
                border.width: 1
                border.color: "#2b3244"

                Label {
                    anchors.centerIn: parent
                    text: index + 1
                    color: "#ffffff"
                    opacity: 0.88
                    font.pixelSize: 10
                    font.bold: true
                }
            }
        }
    }
}
