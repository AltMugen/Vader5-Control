import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

Rectangle {
    id: section
    required property var owner
    required property var roles
    required property string heading
    property string description: ""
    property string buttonObjectName: ""
    readonly property var selected: owner.files.filter(file => roles.indexOf(String(file.role)) >= 0)
    Layout.fillWidth: true
    Layout.preferredWidth: 1
    Layout.alignment: Qt.AlignTop
    implicitHeight: body.implicitHeight + 24
    radius: 12
    color: drop.hasDrag ? "#213b5d" : owner.theme.surface
    border.color: drop.hasDrag ? owner.theme.accent : owner.theme.border
    border.width: drop.hasDrag ? 2 : 1

    FileDialog {
        id: choose
        title: section.heading
        fileMode: section.roles.length > 1 ? FileDialog.OpenFiles : FileDialog.OpenFile
        nameFilters: [owner.tr("Образы и загрузчики (*.bin *.ufw)"), owner.tr("Все файлы (*)")]
        onAccepted: owner.addUrls(selectedFiles)
    }
    DropArea {
        id: drop
        anchors.fill: parent
        enabled: !owner.selectionLocked
        onDropped: function(event) {
            if (event.hasUrls) {
                owner.addUrls(event.urls)
                event.acceptProposedAction()
            }
        }
    }
    ColumnLayout {
        id: body
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: 12
        y: 12
        spacing: 8

        RowLayout {
            Layout.fillWidth: true
            Label {
                text: section.heading
                font.pixelSize: 15
                font.bold: true
                color: owner.theme.textMain
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
            }
            Label {
                text: section.selected.length + " / " + section.roles.length
                color: section.selected.length === section.roles.length ? owner.theme.okColor : owner.theme.textDim
                font.pixelSize: 11
            }
        }
        Label {
            visible: !!section.description
            text: section.description
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            color: owner.theme.textDim
            font.pixelSize: 11
        }
        Repeater {
            model: section.roles
            delegate: Rectangle {
                id: row
                required property string modelData
                readonly property var artifact: section.selected.find(f => f.role === modelData) || ({})
                Layout.fillWidth: true
                implicitHeight: rowBody.implicitHeight + 14
                radius: 7
                color: owner.theme.surfaceRaised
                border.color: artifact.error ? owner.theme.badColor : owner.theme.border
                RowLayout {
                    id: rowBody
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.margins: 7
                    y: 7
                    spacing: 4
                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        spacing: 3
                        Label {
                            text: owner.roleLabel(row.modelData) + (row.artifact.version ? " · " + row.artifact.version : "")
                            color: row.artifact.verified ? owner.theme.okColor : row.artifact.error ? owner.theme.badColor : owner.theme.textDim
                            font.bold: true
                            font.pixelSize: 11
                            Layout.fillWidth: true
                            wrapMode: Text.WordWrap
                        }
                        Label {
                            text: String(row.artifact.name || row.artifact.path || owner.tr("Файл не выбран"))
                            color: row.artifact.path ? owner.theme.textMain : owner.theme.textDim
                            font.pixelSize: 12
                            Layout.fillWidth: true
                            wrapMode: Text.WrapAnywhere
                        }
                        Label {
                            visible: !!row.artifact.path && !row.artifact.verified && !row.artifact.error
                            text: owner.tr("Ожидает проверки")
                            color: owner.theme.warnColor
                            font.pixelSize: 10
                        }
                        Label {
                            visible: !!row.artifact.error
                            text: owner.planText(String(row.artifact.error || ""))
                            color: owner.theme.badColor
                            Layout.fillWidth: true
                            wrapMode: Text.WordWrap
                            font.pixelSize: 11
                        }
                    }
                    ToolButton {
                        visible: !!row.artifact.path
                        text: "×"
                        enabled: !owner.selectionLocked
                        onClicked: owner.firmware.removeFirmwareFile(String(row.artifact.path))
                        ToolTip.visible: hovered
                        ToolTip.text: owner.tr("Убрать из плана")
                    }
                }
            }
        }
        ActionButton {
            objectName: section.buttonObjectName
            text: section.roles.length > 1 ? owner.tr("Выбрать файлы…") : owner.tr("Выбрать файл…")
            Layout.fillWidth: true
            enabled: !owner.selectionLocked
            onClicked: choose.open()
            background: Rectangle {
                radius: 8
                color: parent.enabled ? "#243d5b" : owner.theme.surfaceRaised
                border.color: parent.enabled ? "#456b9a" : owner.theme.border
            }
            contentItem: Label {
                text: parent.text
                color: parent.enabled ? owner.theme.accent : owner.theme.textDim
                font.bold: true
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
                leftPadding: 8
                rightPadding: 8
            }
        }
    }
}
