import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    property var theme
    readonly property var cfg: bridge.draft
    readonly property bool frameEffect: cfg.effect === "per_led" || cfg.effect === "frames"
    function tr(text) { return i18n.tr(text, bridge.language) }
    function indexOfKey(items, key) {
        for (var i = 0; i < items.length; ++i)
            if (items[i].key === key) return i
        return -1
    }
    radius: 13
    color: theme.surface
    border.color: theme.border
    implicitHeight: body.implicitHeight + 34

    Dialog {
        id: convertDialog
        width: 400
        parent: Overlay.overlay
        anchors.centerIn: parent
        title: root.tr("Перенести в расширенную подсветку?")
        modal: true
        standardButtons: Dialog.Ok | Dialog.Cancel
        Label {
            width: 360
            wrapMode: Text.WordWrap
            text: root.tr("Это заменит настройки соответствующего расширенного эффекта. Исходный эффект останется без изменений.")
        }
        onAccepted: bridge.convertStandardDetails()
    }

    ColumnLayout {
        id: body
        width: parent.width - 36
        x: 18
        y: 15
        spacing: 12
        RowLayout {
            Layout.fillWidth: true
            Label {
                Layout.fillWidth: true
                text: root.tr("Каналы и кадры")
                color: theme.textMain
                font.pixelSize: 17
                font.bold: true
            }
            ActionButton {
                text: root.tr("Применить")
                enabled: root.cfg.selectedKind === "standard" ? bridge.canApplySelected : bridge.canApplyStandard
                onClicked: bridge.applyKind(root.cfg.selectedKind === "standard" ? "selected" : "standard")
                background: Rectangle { radius: 8; color: parent.enabled ? theme.accent : "#22344f" }
                contentItem: Label {
                    text: parent.text; color: parent.enabled ? "#0b1624" : "#7f93ad"; font.bold: true
                    horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                    leftPadding: 12; rightPadding: 12
                }
            }
        }
        Label { visible: root.frameEffect; text: root.tr("Цвета каналов"); color: theme.textMain; font.bold: true }
        Flow {
            visible: root.cfg.effect === "frames"
            Layout.fillWidth: true
            spacing: 6
            Repeater {
                model: root.cfg.frames.length
                ActionButton {
                    text: (index + 1).toString()
                    checkable: true
                    checked: root.cfg.frameIndex === index
                    enabled: !bridge.busy
                    onClicked: bridge.setFrameIndex(index)
                }
            }
            ActionButton { text: "+"; enabled: !bridge.busy && root.cfg.frames.length < 10; onClicked: bridge.addFrameCopy() }
            ActionButton { text: "−"; enabled: !bridge.busy && root.cfg.frames.length > 1; onClicked: bridge.deleteFrame() }
            ActionButton { text: "←"; enabled: !bridge.busy && root.cfg.frameIndex > 0; onClicked: bridge.moveFrame(-1) }
            ActionButton { text: "→"; enabled: !bridge.busy && root.cfg.frameIndex < root.cfg.frames.length - 1; onClicked: bridge.moveFrame(1) }
        }
        Flow {
            Layout.fillWidth: true
            visible: root.frameEffect
            spacing: 8
            Repeater {
                model: root.frameEffect && root.cfg.frames[root.cfg.frameIndex] ? root.cfg.frames[root.cfg.frameIndex] : []
                delegate: Column {
                    spacing: 3
                    Label { text: (index + 1).toString(); color: theme.textDim }
                    HexColorField {
                        theme: root.theme
                        width: 142
                        value: modelData
                        enabled: !bridge.busy
                        onEdited: function(color) { bridge.setFrameColor(root.cfg.frameIndex, index, color) }
                    }
                }
            }
        }
        ComboBox {
            Layout.fillWidth: true
            visible: root.cfg.effect === "frames"
            model: bridge.transitions
            textRole: "label"
            currentIndex: root.indexOfKey(bridge.transitions, root.cfg.transition)
            enabled: !bridge.busy
            onActivated: function(index) { bridge.setTransition(bridge.transitions[index].key) }
        }
        ActionButton {
            Layout.fillWidth: true
            visible: root.frameEffect && root.cfg.selectedKind === "standard"
            enabled: !bridge.busy
            text: root.tr("Перенести в расширенную подсветку…")
            onClicked: convertDialog.open()
        }
    }
}
