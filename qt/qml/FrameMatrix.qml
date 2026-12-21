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
    property var frames: []
    property int selectedFrame: 0
    property int selectedLed: 0
    property bool brushEnabled: false
    signal cellClicked(int frame, int led)
    implicitWidth: matrix.implicitWidth
    implicitHeight: matrix.implicitHeight

    function brushCellAt(px, py) {
        var led = Math.floor((px - 52) / 34)
        var frame = Math.floor((py - 22) / 30)
        if (led < 0 || led > 9 || frame < 0 || frame >= root.frames.length)
            return null
        var localX = px - 52 - led * 34
        var localY = py - 22 - frame * 30
        if (localX < 0 || localX > 30 || localY < 0 || localY > 26)
            return null
        return {"frame": frame, "led": led}
    }

    ColumnLayout {
        id: matrix
        anchors.fill: parent
        spacing: 4

        RowLayout {
            spacing: 4
            Label {
                Layout.preferredWidth: 48
                text: tr("Кадр")
                color: root.theme.textDim
                font.pixelSize: 10
            }
            Repeater {
                model: 10
                delegate: Label {
                    Layout.preferredWidth: 30
                    Layout.preferredHeight: 18
                    text: String(index + 1)
                    color: root.theme.textDim
                    font.pixelSize: 10
                    horizontalAlignment: Text.AlignHCenter
                }
            }
        }

        Repeater {
            model: 10
            delegate: RowLayout {
                id: matrixRow
                property int frameIndex: index
                property bool activeFrame: frameIndex < root.frames.length
                spacing: 4

                Label {
                    Layout.preferredWidth: 48
                    text: String(frameIndex + 1)
                    color: matrixRow.activeFrame ? root.theme.textMain : "#59637a"
                    font.pixelSize: 11
                    font.bold: matrixRow.activeFrame
                }

                Repeater {
                    model: 10
                    delegate: Rectangle {
                        id: cell
                        readonly property bool activeCell: matrixRow.frameIndex < root.frames.length
                        Layout.preferredWidth: 30
                        Layout.preferredHeight: 26
                        radius: 4
                        color: activeCell ? root.frames[matrixRow.frameIndex][index] : "#151a24"
                        border.width: activeCell && matrixRow.frameIndex === root.selectedFrame
                                      && index === root.selectedLed ? 2 : 1
                        border.color: activeCell && matrixRow.frameIndex === root.selectedFrame
                                      && index === root.selectedLed ? root.theme.accent : "#303749"

                        MouseArea {
                            anchors.fill: parent
                            enabled: cell.activeCell && !root.brushEnabled
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.cellClicked(matrixRow.frameIndex, index)
                        }
                    }
                }
            }
        }
    }

    MouseArea {
        id: brushOverlay
        anchors.fill: parent
        visible: root.brushEnabled
        enabled: root.brushEnabled
        hoverEnabled: true
        preventStealing: true
        cursorShape: Qt.CrossCursor
        property int lastFrame: -1
        property int lastLed: -1

        function paintAt(x, y) {
            var cell = root.brushCellAt(x, y)
            if (!cell) return
            if (cell.frame === lastFrame && cell.led === lastLed) return
            lastFrame = cell.frame
            lastLed = cell.led
            root.cellClicked(cell.frame, cell.led)
        }

        onPressed: (mouse) => {
            lastFrame = -1
            lastLed = -1
            paintAt(mouse.x, mouse.y)
        }
        onPositionChanged: (mouse) => {
            if (pressed) paintAt(mouse.x, mouse.y)
        }
        onReleased: {
            lastFrame = -1
            lastLed = -1
        }
        onCanceled: {
            lastFrame = -1
            lastLed = -1
        }
    }
}
