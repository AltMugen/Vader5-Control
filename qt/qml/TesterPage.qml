import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: page
    function tr(text) {
        if (typeof i18n !== "undefined" && i18n)
            return i18n.tr(text, (typeof bridge !== "undefined" && bridge && bridge.language) ? bridge.language : "ru")
        return text
    }
    required property var theme
    clip: true
    contentWidth: availableWidth
    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
    readonly property bool compact: availableWidth < 950
    property bool showRawButtons: false
    readonly property real stickSize: compact ? 120 : 132
    readonly property real stickPanelWidth: 2 * stickSize + 54
    readonly property bool stackDiagram: availableWidth < 970

    readonly property var rawButtons: [
        "a", "b", "x", "y", "select", "home", "start", "ls", "rs",
        "lb", "rb", "m1", "m2", "m3", "m4", "c", "z", "lm", "rm",
        "fn", "turbo", "up", "right", "down", "left", "lt", "rt"
    ]

    // Cross the QML/Python boundary once per changed group, not for each
    // delegate expression (each getter builds a QVariantList copy).
    readonly property var pressedButtons: Array.from(bridge.testerButtons)
    readonly property var sampleAxes: Array.from(bridge.testerAxes)
    readonly property var sampleTriggers: Array.from(bridge.testerTriggers)
    function isPressed(name) {
        return page.pressedButtons.indexOf(name) >= 0
    }

    function axisValue(index) {
        var values = page.sampleAxes
        return values.length > index ? values[index] : 0
    }

    function triggerValue(index) {
        var values = page.sampleTriggers
        return values.length > index ? values[index] : 0
    }

    function motionText(values) {
        if (!values || values.length !== 3) return "—"
        return "X " + Number(values[0]).toFixed(2)
            + "   Y " + Number(values[1]).toFixed(2)
            + "   Z " + Number(values[2]).toFixed(2)
    }

    function stickOffsetX(x, y, radius) {
        var length = Math.sqrt(x * x + y * y)
        if (length < 0.000001) return 0
        return x * (length > 1 ? radius / length : radius)
    }

    function stickOffsetY(x, y, radius) {
        var length = Math.sqrt(x * x + y * y)
        if (length < 0.000001) return 0
        return y * (length > 1 ? radius / length : radius)
    }

    ColumnLayout {
        objectName: "TesterPageContent"
        width: Math.max(0, Math.min(1150,page.availableWidth - 48))
        x: Math.max(24,(page.availableWidth-width)/2)
        y: page.compact ? 12 : 18
        spacing: 12

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: testerHeader.implicitHeight + (page.compact ? 24 : 32)
            radius: 14
            color: page.theme.surface
            border.color: bridge.testerRunning ? page.theme.cyan : page.theme.border

            ColumnLayout {
                id: testerHeader
                x: 18
                y: page.compact ? 11 : 15
                width: parent.width - 36
                spacing: page.compact ? 6 : 10

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    Label {
                        text: tr("Тестер SDL")
                        color: page.theme.textMain
                        font.pixelSize: 19
                        font.bold: true
                    }
                    Rectangle {
                        radius: 7
                        color: bridge.testerRunning ? "#18323a" : "#1c2130"
                        border.color: bridge.testerRunning ? page.theme.cyan : page.theme.border
                        implicitWidth: testerBadge.implicitWidth + 16
                        implicitHeight: 25
                        Label {
                            id: testerBadge
                            anchors.centerIn: parent
                            text: bridge.testerConnecting ? tr("Подключение…")
                                  : bridge.testerRunning ? tr("Тестер запущен") : tr("Тестер остановлен")
                            color: bridge.testerRunning ? page.theme.cyan : page.theme.textDim
                            font.pixelSize: 11
                            font.bold: true
                        }
                    }
                    Item { Layout.fillWidth: true }
                    ActionButton {
                        text: bridge.testerRunning ? tr("Остановить тестер") : tr("Запустить тестер")
                        enabled: !bridge.busy
                        highlighted: true
                        onClicked: bridge.toggleTester()
                        background: Rectangle {
                            radius: 9
                            color: bridge.testerRunning ? "#3a2630"
                                    : (parent.enabled ? page.theme.accent : "#1f2e44")
                            border.color: bridge.testerRunning ? page.theme.badColor : "transparent"
                        }
                        contentItem: Label {
                            text: parent.text
                            color: bridge.testerRunning ? "#ffd7dc"
                                   : (parent.enabled ? "#0b1624" : "#7f93ad")
                            font.bold: true
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                            leftPadding: 16
                            rightPadding: 16
                        }
                    }
                    ActionButton {
                        text: tr("Переподключить")
                        enabled: !bridge.busy
                        onClicked: bridge.reconnectTester()
                        background: Rectangle {
                            radius: 9
                            color: parent.hovered ? "#242c3e" : "#1b2130"
                            border.color: page.theme.border
                        }
                        contentItem: Label {
                            text: parent.text
                            color: parent.enabled ? page.theme.textMain : page.theme.textDim
                            font.pixelSize: 12
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                            leftPadding: 12
                            rightPadding: 12
                        }
                    }
                }

                Label {
                    Layout.fillWidth: true
                    text: tr("Нажатия кнопок, стики, триггеры и доступные датчики обновляются в реальном времени. SDL открывается только явной командой и останавливается при уходе с вкладки и перед настройкой геймпада.")
                    color: page.theme.textDim
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 18
                    Label {
                        text: bridge.testerLast
                        color: page.theme.textMain
                        font.pixelSize: 13
                        font.bold: true
                    }
                    Item { Layout.fillWidth: true }
                    Label {
                        text: tr("Батарея: ") + (bridge.testerBattery.length > 0 ? bridge.testerBattery : "—")
                        color: page.theme.textDim
                        font.pixelSize: 12
                    }
                    Label {
                        text: tr("Прошивка: ") + (bridge.testerFirmware.length > 0 ? bridge.testerFirmware : "—")
                        color: page.theme.textDim
                        font.pixelSize: 12
                    }
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            visible: bridge.testerError.length > 0
            implicitHeight: testerError.implicitHeight + 22
            radius: 10
            color: "#351c24"
            border.color: page.theme.badColor
            Label {
                id: testerError
                x: 14
                y: 11
                width: parent.width - 28
                text: bridge.testerError
                color: "#ffd3d8"
                font.pixelSize: 12
                wrapMode: Text.WordWrap
            }
        }

        GridLayout {
            Layout.fillWidth:true
            columns:page.stackDiagram?1:2
            columnSpacing:14;rowSpacing:14
        Rectangle {
                objectName:"testerDiagramPanel"
                Layout.fillWidth:true
                Layout.preferredWidth:620
                Layout.minimumWidth:0
                Layout.maximumWidth:760
                Layout.alignment:Qt.AlignTop
                implicitHeight:diagramColumn.implicitHeight+26
                radius:13;color:page.theme.surface;border.color:page.theme.border
                ColumnLayout {
                    id:diagramColumn
                    x:14;y:13;width:parent.width-28;spacing:7
                    RowLayout {
                        Layout.fillWidth:true
                        Label {text:"Vader 5 Pro";color:page.theme.textMain;font.pixelSize:16;font.bold:true}
                        Item{Layout.fillWidth:true}
                        Label{text:tr("Нажато: ")+page.pressedButtons.length;color:page.theme.textDim;font.pixelSize:11}
                        ToolButton {
                            objectName:"testerRawButtonsToggle"
                            text:tr("Кнопки")+(page.showRawButtons?" ▴":" ▾")
                            checkable:true;checked:page.showRawButtons
                            onClicked:page.showRawButtons=checked
                            font.pixelSize:11
                            background:Rectangle{radius:6;color:parent.hovered||parent.checked?"#27394f":page.theme.surfaceRaised;border.color:page.theme.border}
                        }
                    }
                    ControllerDiagram {
                        objectName:"testerControllerDiagram"
                        Layout.minimumWidth:0
                        theme:page.theme
                        pressedButtons:page.pressedButtons
                        axes:page.sampleAxes
                        triggers:page.sampleTriggers
                        stacked:width < 485
                        maxSideWidth:300
                        Layout.fillWidth:true
                    }
                    Flow {
                        objectName:"testerRawButtons"
                        visible:page.showRawButtons
                        Layout.fillWidth:true
                        spacing:6
                        Repeater {
                            model:page.rawButtons
                            delegate:Rectangle {
                                required property string modelData
                                radius:7
                                implicitWidth:keyLabel.implicitWidth+16
                                implicitHeight:page.compact?25:29
                                color:page.isPressed(modelData)?"#2f6fb5":"#171d2a"
                                border.color:page.isPressed(modelData)?"#9cc9ff":page.theme.border
                                border.width:page.isPressed(modelData)?1.5:1
                                Label {
                                    id:keyLabel
                                    anchors.centerIn:parent
                                    text:modelData.toUpperCase()
                                    color:page.isPressed(modelData)?"#ffffff":page.theme.textDim
                                    font.pixelSize:11;font.bold:page.isPressed(modelData)
                                }
                            }
                        }
                    }
                }
            }
            GridLayout {
                Layout.fillWidth:page.stackDiagram
                Layout.preferredWidth:page.stackDiagram?620:page.stickPanelWidth+16
                Layout.minimumWidth:page.stickPanelWidth
                Layout.maximumWidth:page.stackDiagram?760:page.stickPanelWidth+30
                Layout.alignment:Qt.AlignTop
                columns:page.stackDiagram&&width>=page.stickPanelWidth+235?2:1
                columnSpacing:12;rowSpacing:12
                Rectangle {
                    Layout.fillWidth: true
                    objectName: "testerStickPanel"
                    Layout.minimumWidth:page.stickPanelWidth
                    Layout.preferredWidth:page.stickPanelWidth
                    Layout.alignment: Qt.AlignTop
                    implicitHeight: sticksColumn.implicitHeight + 24
                    radius: 13
                    color: page.theme.surface
                    border.color: page.theme.border

                    ColumnLayout {
                        id: sticksColumn
                        x: 16
                        y: 11
                        width: parent.width - 32
                        spacing: 6
                        Label {
                            text: tr("Стики и триггеры")
                            color: page.theme.textMain
                            font.pixelSize: 16
                            font.bold: true
                        }
                        RowLayout {
                            Layout.alignment: Qt.AlignHCenter
                            spacing: 14
                            Repeater {
                                model: [
                                    {"label": "LS", "x": 0, "y": 1},
                                    {"label": "RS", "x": 2, "y": 3}
                                ]
                                delegate: ColumnLayout {
                                    required property var modelData
                                    Layout.preferredWidth: page.stickSize
                                    Layout.minimumWidth: page.stickSize
                                    Layout.maximumWidth: page.stickSize
                                    Layout.alignment: Qt.AlignHCenter
                                    spacing: 6
                                    RowLayout {
                                        Layout.fillWidth: true
                                        Label {
                                            text: modelData.label
                                            color: page.theme.cyan
                                            font.pixelSize: 12
                                            font.bold: true
                                        }
                                        Item { Layout.fillWidth: true }
                                        Label {
                                            text: Number(page.axisValue(modelData.x)).toFixed(2)
                                                  + " / " + Number(page.axisValue(modelData.y)).toFixed(2)
                                            color: page.theme.textDim
                                            font.pixelSize: 11
                                        }
                                    }
                                    Item {
                                        id: stickField
                                        readonly property real ax: page.axisValue(modelData.x)
                                        readonly property real ay: page.axisValue(modelData.y)
                                        readonly property real gateSize: page.stickSize - 30
                                        readonly property real travelRadius: gateSize / 2 - 9
                                        Layout.preferredWidth: page.stickSize
                                        Layout.minimumWidth: page.stickSize
                                        Layout.maximumWidth: page.stickSize
                                        Layout.preferredHeight: page.stickSize
                                        Layout.minimumHeight: page.stickSize
                                        Layout.maximumHeight: page.stickSize
                                        Layout.alignment: Qt.AlignHCenter

                                        Rectangle {
                                            anchors.fill: parent
                                            radius: 12
                                            color: "#0f1420"
                                            border.width: 1
                                            border.color: page.theme.border
                                        }
                                        Rectangle {
                                            id: gate
                                            anchors.centerIn: parent
                                            width: stickField.gateSize
                                            height: width
                                            radius: width / 2
                                            gradient: Gradient {
                                                GradientStop { position: 0.0; color: "#1b2940" }
                                                GradientStop { position: 1.0; color: "#101724" }
                                            }
                                            border.width: 1.5
                                            border.color: "#3a4b68"
                                            Rectangle {
                                                anchors.horizontalCenter: parent.horizontalCenter
                                                width: 1
                                                height: parent.height
                                                color: "#26344d"
                                            }
                                            Rectangle {
                                                anchors.verticalCenter: parent.verticalCenter
                                                width: parent.width
                                                height: 1
                                                color: "#26344d"
                                            }
                                            Rectangle {
                                                anchors.centerIn: parent
                                                width: parent.width * 0.5
                                                height: width
                                                radius: width / 2
                                                color: "transparent"
                                                border.width: 1
                                                border.color: "#223047"
                                            }
                                        }
                                        Rectangle {
                                            id: stickLine
                                            readonly property real dx: page.stickOffsetX(stickField.ax, stickField.ay, stickField.travelRadius)
                                            readonly property real dy: page.stickOffsetY(stickField.ax, stickField.ay, stickField.travelRadius)
                                            visible: Math.sqrt(dx * dx + dy * dy) > 1
                                            x: stickField.width / 2
                                            y: stickField.height / 2 - height / 2
                                            width: Math.sqrt(dx * dx + dy * dy)
                                            height: 2
                                            radius: 1
                                            color: page.theme.cyan
                                            opacity: 0.55
                                            transformOrigin: Item.Left
                                            rotation: Math.atan2(dy, dx) * 180 / Math.PI
                                        }
                                        Rectangle {
                                            width: 18
                                            height: 18
                                            radius: 9
                                            color: page.theme.accent
                                            border.width: 2
                                            border.color: "#d6e8ff"
                                            x: stickField.width / 2 - width / 2
                                               + page.stickOffsetX(stickField.ax, stickField.ay, stickField.travelRadius)
                                            y: stickField.height / 2 - height / 2
                                               + page.stickOffsetY(stickField.ax, stickField.ay, stickField.travelRadius)
                                            Rectangle {
                                                anchors.centerIn: parent
                                                width: 6
                                                height: 6
                                                radius: 3
                                                color: "#ffffff"
                                                opacity: 0.75
                                            }
                                        }
                                    }
                                }
                            }
                        }
                        RowLayout {
                            Layout.alignment: Qt.AlignHCenter
                            spacing: 14
                            Repeater {
                                model: [
                                    {"label": "LT", "index": 0},
                                    {"label": "RT", "index": 1}
                                ]
                                delegate: ColumnLayout {
                                    required property var modelData
                                    Layout.preferredWidth: page.stickSize
                                    Layout.minimumWidth: page.stickSize
                                    Layout.maximumWidth: page.stickSize
                                    Layout.alignment: Qt.AlignHCenter
                                    spacing: 4
                                    RowLayout {
                                        Layout.fillWidth: true
                                        Label {
                                            text: tr("Триггер ") + modelData.label
                                            color: page.theme.textMain
                                            font.pixelSize: 12
                                        }
                                        Item { Layout.fillWidth: true }
                                        Label {
                                            text: Math.round(page.triggerValue(modelData.index)) + "%"
                                            color: page.theme.cyan
                                            font.pixelSize: 11
                                            font.bold: true
                                        }
                                    }
                                    Rectangle {
                                        Layout.preferredWidth: page.stickSize
                                        Layout.minimumWidth: page.stickSize
                                        Layout.maximumWidth: page.stickSize
                                        Layout.preferredHeight: 7
                                        height: 7
                                        radius: 6
                                        color: "#171d2a"
                                        border.color: page.theme.border
                                        Rectangle {
                                            height: parent.height
                                            radius: 6
                                            width: parent.width * Math.max(0, Math.min(1, page.triggerValue(modelData.index) / 100))
                                            color: page.theme.accent
                                        }
                                    }
                                }
                            }
                        }
                        Label {
                            Layout.fillWidth: true
                            text: bridge.testerAxisSummary
                            color: page.theme.textDim
                            font.pixelSize: 11
                        }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    objectName: "testerMotionPanel"
                    Layout.minimumWidth:220
                    Layout.preferredWidth:300
                    Layout.alignment: Qt.AlignTop
                    implicitHeight: sensorColumn.implicitHeight + 24
                    radius: 13
                    color: page.theme.surface
                    border.color: page.theme.border

                    ColumnLayout {
                        id: sensorColumn
                        x: 16
                        y: 11
                        width: parent.width - 32
                        spacing: 6
                        Label {
                            text: tr("Датчики движения")
                            color: page.theme.textMain
                            font.pixelSize: 16
                            font.bold: true
                        }
                        Label {
                            text: tr("Гироскоп · рад/с")
                            color: page.theme.textDim
                            font.pixelSize: 11
                        }
                        Label {
                            Layout.fillWidth: true
                            text: bridge.testerHasGyro ? page.motionText(bridge.testerGyro)
                                  : tr("Этот режим не предоставляет датчик через SDL.")
                            color: bridge.testerHasGyro ? page.theme.textMain : page.theme.textDim
                            font.pixelSize: 13
                            wrapMode: Text.WordWrap
                        }
                        Label {
                            text: tr("Акселерометр · м/с²")
                            color: page.theme.textDim
                            font.pixelSize: 11
                            Layout.topMargin: 4
                        }
                        Label {
                            Layout.fillWidth: true
                            text: bridge.testerHasAccel ? page.motionText(bridge.testerAccel)
                                  : tr("Этот режим не предоставляет датчик через SDL.")
                            color: bridge.testerHasAccel ? page.theme.textMain : page.theme.textDim
                            font.pixelSize: 13
                            wrapMode: Text.WordWrap
                        }
                    }
                }
            }
        }

        Item { Layout.preferredHeight: 16 }
    }
}
