import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Popup {
    id: picker
    objectName: "colorMenu"
    required property var theme
    property var targetField: null
    property real hue: 0
    property real sat: 0
    property real level: 1
    property color original: "#000000"
    readonly property color sample: Qt.hsva(hue, sat, level, 1)
    readonly property string hex: sample.toString().toUpperCase()
    width: 362
    height: body.implicitHeight + 36
    padding: 18
    parent: Overlay.overlay
    modal: true
    dim: false
    focus: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    enter: Transition {
        NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 110 }
        NumberAnimation { property: "scale"; from: 0.96; to: 1; duration: 130; easing.type: Easing.OutCubic }
    }
    exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: 80 } }
    background: Rectangle { radius: 15; color: "#1a2131"; border.color: "#445575" }
    function loadColor(c) {
        const col = Qt.color(c)
        if (col.hsvHue >= 0) hue = col.hsvHue
        sat = col.hsvSaturation
        level = col.hsvValue
    }
    function showFor(field) {
        targetField = field
        original = field.value
        loadColor(original)
        const pos = field.mapToItem(parent, 0, 0)
        x = Math.max(10, Math.min(pos.x, parent.width - width - 10))
        y = Math.max(10, Math.min(pos.y + field.height + 5, parent.height - height - 10))
        open()
    }
    function acceptColor() {
        if (targetField && targetField.enabled) targetField.edited(hex.toLowerCase())
        close()
    }
    onClosed: targetField = null

    contentItem: ColumnLayout {
        id: body
        spacing: 12
        RowLayout {
            Layout.fillWidth: true
            Label { text: theme.tr("Выберите цвет"); font.bold: true; color: theme.textMain; font.pixelSize: 16; Layout.fillWidth: true }
            Rectangle {
                implicitWidth: 42; implicitHeight: 26; color: picker.original; radius: 6; border.color: "#566786"
                TapHandler { onTapped: picker.loadColor(picker.original) }
                ToolTip.visible: oldHover.hovered
                ToolTip.text: theme.tr("Исходный цвет")
                HoverHandler { id: oldHover; cursorShape: Qt.PointingHandCursor }
            }
            Label { text: "→"; color: theme.textDim }
            Rectangle { implicitWidth: 42; implicitHeight: 26; color: picker.sample; radius: 6; border.color: "#566786" }
        }
        Rectangle {
            id: square
            Layout.fillWidth: true
            implicitHeight: 156
            color: Qt.hsva(picker.hue, 1, 1, 1)
            Rectangle {
                anchors.fill: parent
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: "white" }
                    GradientStop { position: 1; color: "#00ffffff" }
                }
            }
            Rectangle {
                anchors.fill: parent
                gradient: Gradient {
                    GradientStop { position: 0; color: "#00000000" }
                    GradientStop { position: 1; color: "black" }
                }
            }
            Rectangle {
                width: 14; height: 14; radius: 7; color: "transparent"; border.color: "#111827"
                x: picker.sat * parent.width - 7
                y: (1 - picker.level) * parent.height - 7
                Rectangle { anchors.fill: parent; anchors.margins: 1; radius: 6; color: "transparent"; border.width: 2; border.color: "white" }
            }
            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.CrossCursor
                function pick(px, py) {
                    picker.sat = Math.max(0, Math.min(1, px / width))
                    picker.level = 1 - Math.max(0, Math.min(1, py / height))
                }
                onPressed: mouse => pick(mouse.x, mouse.y)
                onPositionChanged: mouse => { if (pressed) pick(mouse.x, mouse.y) }
            }
        }
        Slider {
            Layout.fillWidth: true
            implicitHeight: 22
            leftPadding: 6
            rightPadding: 6
            value: picker.hue
            onMoved: picker.hue = value
            background: Rectangle {
                y: 4; width: parent.width; height: 14; radius: 7
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: "red" }
                    GradientStop { position: 1/6; color: "yellow" }
                    GradientStop { position: 2/6; color: "lime" }
                    GradientStop { position: 0.5; color: "cyan" }
                    GradientStop { position: 4/6; color: "blue" }
                    GradientStop { position: 5/6; color: "magenta" }
                    GradientStop { position: 1; color: "red" }
                }
            }
            handle: Rectangle {
                x: parent.leftPadding + parent.visualPosition * (parent.availableWidth - width)
                width: 12; height: 22; radius: 6; border.width: 2; border.color: "white"; color: Qt.hsva(picker.hue, 1, 1, 1)
            }
        }
        RowLayout {
            spacing: 6
            Repeater {
                model: ["#ff0000","#ff8800","#ffdd00","#00ff00","#00ffff","#0088ff","#0000ff","#ac48ff","#ff0080","#ffffff","#000000"]
                delegate: Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: 24
                    radius: 6
                    color: modelData
                    border.color: shadeHover.hovered || picker.hex === modelData.toUpperCase() ? "#f5f8ff" : "#59637a"
                    border.width: shadeHover.hovered ? 2 : 1
                    scale: shadeHover.hovered ? 1.09 : 1
                    Behavior on scale { NumberAnimation { duration: 85 } }
                    HoverHandler { id: shadeHover; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: picker.loadColor(modelData) }
                }
            }
        }
        RowLayout {
            spacing: 8
            Repeater {
                model: ["HEX","R","G","B"]
                delegate: ColumnLayout {
                    Layout.fillWidth: true
                    Layout.preferredWidth: index === 0 ? 108 : 60
                    Label { text: modelData; color: theme.textDim; font.pixelSize: 11 }
                    TextField {
                        id: entry
                        readonly property string current: index === 0 ? picker.hex : String(Math.round([0,picker.sample.r,picker.sample.g,picker.sample.b][index] * 255))
                        Layout.fillWidth: true
                        implicitHeight: 33
                        color: theme.textMain
                        font.pixelSize: 13
                        horizontalAlignment: Text.AlignHCenter
                        background: Rectangle { radius: 6; color: "#111722"; border.color: entry.activeFocus ? theme.accent : theme.border }
                        Binding { target: entry; property: "text"; value: entry.current; when: !entry.activeFocus; restoreMode: Binding.RestoreNone }
                        onActiveFocusChanged: if (activeFocus) selectAll()
                        onTextEdited: {
                            if (index === 0) {
                                if (/^#?[0-9a-fA-F]{6}$/.test(text)) picker.loadColor("#" + text.slice(-6))
                            } else if (/^[0-9]{1,3}$/.test(text) && Number(text) <= 255) {
                                let rgb = [picker.sample.r, picker.sample.g, picker.sample.b]
                                rgb[index-1] = Number(text)/255
                                picker.loadColor(Qt.rgba(rgb[0],rgb[1],rgb[2],1))
                            }
                        }
                        onAccepted: picker.acceptColor()
                    }
                }
            }
        }
        RowLayout {
            Repeater {
                model: [theme.tr("Отмена"), "OK"]
                ActionButton {
                    Layout.fillWidth: true
                    implicitHeight: 36
                    text: modelData
                    onClicked: index === 0 ? picker.close() : picker.acceptColor()
                    background: Rectangle { radius: 8; color: index ? theme.accent : "#2b354b" }
                    contentItem: Label { text: parent.text; color: index ? "#091629" : theme.textMain; font.bold: true; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                }
            }
        }
    }
}
