import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: tileRoot
    function tr(text) {
        if (typeof i18n !== "undefined" && i18n)
            return i18n.tr(text, (typeof bridge !== "undefined" && bridge && bridge.language) ? bridge.language : "ru")
        return text
    }
    property var theme
    property var tile
    signal chosen(string modeId)
    implicitWidth: 220
    implicitHeight: 170

    Rectangle {
        id: card
        scale: theme.reducedMotion ? 1 : hover.hovered ? 1.012 : 1
        Behavior on scale { NumberAnimation { duration: theme.reducedMotion ? 0 : 105; easing.type: Easing.OutQuad } }
        Behavior on color { ColorAnimation { duration: theme.reducedMotion ? 0 : 125 } }
        Behavior on border.color { ColorAnimation { duration: theme.reducedMotion ? 0 : 100 } }
        anchors.fill: parent
        radius: 12
        color: tile && tile.selected ? theme.accentSoft : theme.surface
        border.width: tile && tile.selected ? 2 : 1
        border.color: tile && tile.selected ? theme.accent
                      : hover.hovered ? "#5a6380" : theme.border

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 12
            spacing: 7

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 54
                radius: 8
                color: "#111620"
                border.color: "#2d3547"
                clip: true

                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 3
                    spacing: 2

                    Repeater {
                        model: tile && tile.swatch ? tile.swatch : []
                        delegate: Rectangle {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            radius: 2
                            color: modelData
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 6
                Label {
                    Layout.fillWidth: true
                    text: tile ? tile.title : ""
                    color: theme.textMain
                    font.pixelSize: 14
                    font.bold: true
                    elide: Text.ElideRight
                }
                Rectangle {
                    visible: tile && tile.group
                    radius: 5
                    color: "#242b3c"
                    border.color: "#37405a"
                    implicitWidth: groupLabel.implicitWidth + 10
                    implicitHeight: 20
                    Label {
                        id: groupLabel
                        anchors.centerIn: parent
                        text: tile ? (tile.group || "") : ""
                        color: "#b9c4da"
                        font.pixelSize: 10
                    }
                }
            }

            Label {
                Layout.fillWidth: true
                Layout.fillHeight: true
                text: tile ? tile.subtitle : ""
                color: theme.textDim
                font.pixelSize: 11
                wrapMode: Text.WordWrap
                maximumLineCount: 2
                elide: Text.ElideRight
                verticalAlignment: Text.AlignTop
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 5
                Label {
                    text: tile && tile.badge !== tile.group ? (tile.badge || "") : ""
                    color: tile && tile.category === "ours" ? "#cfe5ff" : theme.textDim
                    font.pixelSize: 10
                }
                Item { Layout.fillWidth: true }
                Label {
                    text: tile && tile.selected ? tr("Выбран") : tr("Открыть")
                    color: tile && tile.selected ? theme.accent : theme.textDim
                    font.pixelSize: 10
                }
            }
        }

        MouseArea {
            id: hover
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: tileRoot.chosen(tileRoot.tile ? tileRoot.tile.mode_id : "")
        }
    }
}
