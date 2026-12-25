import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: page
    objectName: "vibrationScroll"
    function tr(text) {
        if (typeof i18n !== "undefined" && i18n)
            return i18n.tr(text, (typeof bridge !== "undefined" && bridge && bridge.language) ? bridge.language : "ru")
        return text
    }
    required property var theme
    clip: true
    contentWidth: availableWidth
    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

    readonly property var gainLabels: [
        {"label": tr("Левая рукоятка")}, {"label": tr("Правая рукоятка")},
        {"label": tr("Левый триггер · LT")}, {"label": tr("Правый триггер · RT")}
    ]
    readonly property var triggerFields: [
        {"key": "min", "label": tr("Минимальный уровень (0–255)")},
        {"key": "max", "label": tr("Максимальный уровень (0–255)")},
        {"key": "filter", "label": tr("Порог входной вибрации (0–255)")},
        {"key": "press", "label": tr("Порог нажатия триггера (0–255)")}
    ]

    function gainValue(index) {
        var values = bridge.motorGains
        return values.length > index ? values[index] : 0
    }
    function enabledValue(index) {
        var values = bridge.motorEnabled
        return values.length > index ? values[index] : false
    }
    function triggerSource(index) {
        var values = bridge.motorTriggers
        return values.length > index ? values[index].source : -1
    }
    function triggerValue(index, key) {
        var values = bridge.motorTriggers
        if (values.length <= index) return 0
        var row = values[index]
        return row[key] !== undefined ? row[key] : 0
    }
    function rumbleValue(index) {
        var values = bridge.rumbleLevels
        return values.length > index ? values[index] : 0
    }

    ColumnLayout {
        objectName: "VibrationPageContent"
        width: Math.max(0, page.availableWidth - 48)
        x: 24
        y: 20
        spacing: 16

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: motorHead.implicitHeight + 30
            radius: 14
            color: page.theme.surface
            border.color: page.theme.border

            ColumnLayout {
                id: motorHead
                x: 18
                y: 15
                width: parent.width - 36
                spacing: 9

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    Label {
                        text: tr("Вибрация")
                        color: page.theme.textMain
                        font.pixelSize: 19
                        font.bold: true
                    }
                    Rectangle {
                        radius: 7
                        color: "#1c2334"
                        border.color: page.theme.border
                        implicitWidth: expBadge3.implicitWidth + 14
                        implicitHeight: 24
                        Label {
                            id: expBadge3
                            anchors.centerIn: parent
                            text: tr("Экспериментальная настройка")
                            color: page.theme.warnColor
                            font.pixelSize: 10
                        }
                    }
                    Item { Layout.fillWidth: true }
                    ActionButton {
                        text: tr("Считать параметры моторов")
                        enabled: (bridge.gpa6Input ? bridge.gpa6MotorReadAvailable : bridge.betaReadAvailable) && !bridge.busy
                        onClicked: bridge.readMotors()
                        background: Rectangle {
                            radius: 9
                            color: parent.enabled ? page.theme.accent : "#1f2e44"
                        }
                        contentItem: Label {
                            text: parent.text
                            color: parent.enabled ? "#0b1624" : "#7f93ad"
                            font.bold: true
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                            leftPadding: 14
                            rightPadding: 14
                        }
                    }
                }

                Label {
                    Layout.fillWidth: true
                    text: bridge.gpa6Input ? bridge.gpa6MotorReason : (bridge.betaReason || bridge.motorStatus)
                    color: (bridge.gpa6Input ? bridge.gpa6MotorReadAvailable : bridge.betaReadAvailable) ? page.theme.textMain : page.theme.warnColor
                    font.pixelSize: 12
                    wrapMode: Text.WordWrap
                }
                Label {
                    Layout.fillWidth: true
                    visible: !bridge.gpa6Input
                    text: tr("Параметры активного профиля: настройки игровых эффектов. Применение меняет память геймпада; сохранение после выключения пока не гарантируется. Микроход триггеров не изменяется.")
                    color: page.theme.textDim
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                }
            }
        }

        Gpa6Vibration {
            visible: bridge.gpa6Input
            theme: page.theme
            translator: page.tr
        }

        Rectangle {
            visible: !bridge.gpa6Input
            Layout.fillWidth: true
            implicitHeight: motorEditor.implicitHeight + 30
            opacity: bridge.betaReadAvailable ? 1.0 : 0.62
            radius: 14
            color: page.theme.surface
            border.color: page.theme.border

            ColumnLayout {
                id: motorEditor
                x: 18
                y: 15
                width: parent.width - 36
                spacing: 10

                Label {
                    text: tr("Параметры активного профиля")
                    color: page.theme.textMain
                    font.pixelSize: 16
                    font.bold: true
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 18
                    Repeater {
                        model: [tr("Основная вибрация"), tr("Вибрация триггеров")]
                        delegate: CheckBox {
                            required property string modelData
                            required property int index
                            Layout.fillWidth: true
                            text: modelData
                            enabled: bridge.motorReady && !bridge.busy
                            checked: page.enabledValue(index)
                            onToggled: bridge.setMotorEnabled(index, checked)
                        }
                    }
                }

                Repeater {
                    model: page.gainLabels
                    delegate: RowLayout {
                        required property var modelData
                        required property int index
                        Layout.fillWidth: true
                        spacing: 10
                        Label {
                            Layout.preferredWidth: 170
                            text: modelData.label
                            color: page.theme.textDim
                            font.pixelSize: 12
                        }
                        ControlSlider {
                            id: gainSlider
                            Layout.fillWidth: true
                            from: 0
                            to: 100
                            stepSize: 1
                            enabled: bridge.motorReady && !bridge.busy
                            onMoved: bridge.setMotorGain(index, Math.round(value))
                        }
                        Binding {
                            target: gainSlider
                            property: "value"
                            value: page.gainValue(index)
                            restoreMode: Binding.RestoreNone
                        }
                        Label {
                            Layout.preferredWidth: 38
                            text: Math.round(page.gainValue(index)) + "%"
                            color: page.theme.textMain
                            font.pixelSize: 12
                            horizontalAlignment: Text.AlignRight
                        }
                    }
                }

                Repeater {
                    model: [
                        {"side": 0, "title": tr("Левый триггер · LT")},
                        {"side": 1, "title": tr("Правый триггер · RT")}
                    ]
                    delegate: Rectangle {
                        required property var modelData
                        property int sideIndex: modelData.side
                        Layout.fillWidth: true
                        implicitHeight: triggerBox.implicitHeight + 24
                        radius: 10
                        color: "#121722"
                        border.color: page.theme.border

                        ColumnLayout {
                            id: triggerBox
                            x: 14
                            y: 12
                            width: parent.width - 28
                            spacing: 7

                            RowLayout {
                                Layout.fillWidth: true
                                Label {
                                    text: modelData.title
                                    color: page.theme.textMain
                                    font.pixelSize: 13
                                    font.bold: true
                                }
                                Item { Layout.fillWidth: true }
                                Label {
                                    text: tr("Источник эффекта")
                                    color: page.theme.textDim
                                    font.pixelSize: 11
                                }
                                ComboBox {
                                    id: sourceCombo
                                    Layout.preferredWidth: 240
                                    enabled: bridge.motorReady && !bridge.busy
                                    model: bridge.motorSources
                                    onActivated: bridge.setMotorTrigger(sideIndex, "source", index)
                                }
                                Binding {
                                    target: sourceCombo
                                    property: "currentIndex"
                                    value: page.triggerSource(sideIndex)
                                    restoreMode: Binding.RestoreNone
                                }
                            }

                            GridLayout {
                                Layout.fillWidth: true
                                columns: 2
                                columnSpacing: 12
                                rowSpacing: 5
                                Repeater {
                                    model: page.triggerFields
                                    delegate: RowLayout {
                                        required property var modelData
                                        Layout.fillWidth: true
                                        spacing: 8
                                        Label {
                                            Layout.fillWidth: true
                                            text: modelData.label
                                            color: page.theme.textDim
                                            font.pixelSize: 11
                                            wrapMode: Text.WordWrap
                                        }
                                        SpinBox {
                                            id: motorTriggerSpin
                                            from: 0
                                            to: 255
                                            editable: true
                                            enabled: bridge.motorReady && !bridge.busy
                                            onValueModified: bridge.setMotorTrigger(sideIndex, modelData.key, value)
                                        }
                                        Binding {
                                            target: motorTriggerSpin
                                            property: "value"
                                            value: page.triggerValue(sideIndex, modelData.key)
                                            restoreMode: Binding.RestoreNone
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    ActionButton {
                        text: tr("Триггеры при нажатии + основной вибрации")
                        enabled: bridge.motorReady && !bridge.busy
                        onClicked: bridge.linkTriggerEffects()
                    }
                    Item { Layout.fillWidth: true }
                    ActionButton {
                        text: tr("Применить игровые настройки")
                        enabled: bridge.motorReady && !bridge.busy
                        onClicked: bridge.applyMotors()
                        background: Rectangle {
                            radius: 9
                            color: parent.enabled ? page.theme.accent : "#1f2e44"
                        }
                        contentItem: Label {
                            text: parent.text
                            color: parent.enabled ? "#0b1624" : "#7f93ad"
                            font.bold: true
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                            leftPadding: 14
                            rightPadding: 14
                        }
                    }
                }
                Label {
                    Layout.fillWidth: true
                    text: tr("Для длинного хода: включает триггеры, выбирает основные моторы как источник и задаёт минимальные пороги. Силу настрой ползунками, затем нажми «Применить».")
                    color: page.theme.textDim
                    font.pixelSize: 10
                    wrapMode: Text.WordWrap
                }
            }
        }

        Rectangle {
            visible: !bridge.gpa6Input
            Layout.fillWidth: true
            implicitHeight: testColumn.implicitHeight + 30
            radius: 14
            color: page.theme.surface
            border.color: page.theme.border

            ColumnLayout {
                id: testColumn
                x: 18
                y: 15
                width: parent.width - 36
                spacing: 10

                Label {
                    text: tr("Короткий тест моторов")
                    color: page.theme.textMain
                    font.pixelSize: 16
                    font.bold: true
                }
                Label {
                    Layout.fillWidth: true
                    text: tr("Короткий импульс выбранных моторов. Ползунки задают силу проверки, а не настройки игровых эффектов.")
                    color: page.theme.textDim
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                }

                Repeater {
                    model: page.gainLabels
                    delegate: RowLayout {
                        required property var modelData
                        required property int index
                        Layout.fillWidth: true
                        spacing: 10
                        Label {
                            Layout.preferredWidth: 190
                            text: modelData.label
                            color: page.theme.textDim
                            font.pixelSize: 12
                        }
                        ControlSlider {
                            id: rumbleSlider
                            Layout.fillWidth: true
                            from: 0
                            to: 100
                            stepSize: 1
                            enabled: !bridge.busy
                            onMoved: bridge.setRumbleLevel(index, Math.round(value))
                        }
                        Binding {
                            target: rumbleSlider
                            property: "value"
                            value: page.rumbleValue(index)
                            restoreMode: Binding.RestoreNone
                        }
                        Label {
                            Layout.preferredWidth: 38
                            text: Math.round(page.rumbleValue(index)) + "%"
                            color: page.theme.textMain
                            font.pixelSize: 12
                            horizontalAlignment: Text.AlignRight
                        }
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    ActionButton {
                        text: tr("Проверить вибрацию")
                        enabled: !bridge.busy
                        onClicked: bridge.testGripMotors()
                    }
                    ActionButton {
                        text: tr("Проверить четыре мотора")
                        enabled: !bridge.busy
                        onClicked: bridge.testAllMotors()
                        background: Rectangle {
                            radius: 9
                            color: parent.enabled ? page.theme.accent : "#1f2e44"
                        }
                        contentItem: Label {
                            text: parent.text
                            color: parent.enabled ? "#0b1624" : "#7f93ad"
                            font.bold: true
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                            leftPadding: 14
                            rightPadding: 14
                        }
                    }
                }
                Label {
                    Layout.fillWidth: true
                    text: tr("Для отдельной проверки триггеров нужен донгл и закрытые Steam/Padctl. Вибрация длится 0,3 с.")
                    color: page.theme.textDim
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                }
            }
        }

        Item { Layout.preferredHeight: 16 }
    }
}
