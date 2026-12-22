import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: box
    required property var theme
    required property var rows
    required property var titles
    required property bool sticks
    required property var translator
    Layout.fillWidth: true
    spacing: 10

    Label {
        Layout.fillWidth: true
        visible: !box.rows || box.rows.length !== 2
        text: box.translator("Считайте активный профиль")
        color: box.theme.textDim
        wrapMode: Text.WordWrap
    }
    Repeater {
        model: box.rows || []
        delegate: Rectangle {
            required property var modelData
            required property int index
            Layout.fillWidth: true
            implicitHeight: body.implicitHeight + 28
            radius: 13
            color: box.theme.surface
            border.color: box.theme.border
            ColumnLayout {
                id: body
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.margins: 14
                y: 14
                spacing: 6
                Label {
                    text: box.titles[index]
                    color: box.theme.textMain
                    font.bold: true
                }
                Label {
                    Layout.fillWidth: true
                    color: box.theme.textMain
                    wrapMode: Text.WordWrap
                    text: modelData.available
                        ? "X/Y (0–255): " + modelData.nodes.map(n => "(" + n.x + ", " + n.y + ")").join("  →  ")
                        : box.translator("Запись отсутствует или пуста.")
                }
                Label {
                    visible: box.sticks && modelData.available
                    Layout.fillWidth: true
                    color: box.theme.textDim
                    wrapMode: Text.WordWrap
                    text: "Invert X: " + Number(modelData.invertX)
                          + " · Invert Y: " + Number(modelData.invertY)
                          + " · Clamp: " + Number(modelData.clamp)
                          + " · Flags: 0x" + modelData.flags.toString(16)
                }
            }
        }
    }
}
