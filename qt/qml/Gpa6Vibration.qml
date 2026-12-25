import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: box
    required property var theme
    required property var translator
    Layout.fillWidth: true
    spacing: 10
    function tr(text) { return translator(text) }
    function rowAt(index) { return bridge.gpa6MotorRows[index] || null }
    property var titles: [tr("Левый триггер (local)"), tr("Правый триггер (local)"),
                          tr("Левая рукоятка (grip)"), tr("Правая рукоятка (grip)")]

    Dialog {
        id: confirmApply
        anchors.centerIn: Overlay.overlay
        modal: true
        width: 440
        title: box.tr("Применить кривые вибрации?")
        standardButtons: Dialog.Ok | Dialog.Cancel
        onAccepted: bridge.applyGpa6Motors()
        contentItem: Label {
            color: box.theme.textMain
            wrapMode: Text.WordWrap
            text: box.tr("Будут изменены только выбранные кривые с резервной копией и проверкой. НЕ переключайте профиль во время записи: прошивка допускает смену между последней проверкой и A4. При ошибке не повторяйте запись вслепую. A7 запрашивает сохранение всех ожидающих изменений; Flash отдельно не проверена.")
        }
    }

    Rectangle {
        Layout.fillWidth: true
        implicitHeight: intro.implicitHeight + 26
        radius: 13
        color: box.theme.surface
        border.color: box.theme.border
        ColumnLayout {
            id: intro
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.margins: 14
            y: 13
            spacing: 6
            Label { text: box.tr("Кривые игрового отклика"); color: box.theme.textMain; font.bold: true; font.pixelSize: 15 }
            Label {
                Layout.fillWidth: true
                color: box.theme.textDim
                wrapMode: Text.WordWrap
                text: box.tr("Сила задаёт пик кривой отклика от игры. Форма кривой сохраняется; при увеличении из нуля создаётся линейный отклик. Режимы HAPT и предустановки триггеров не изменяются.")
            }
            Label {
                Layout.fillWidth: true
                visible: bridge.gpa6MotorRows.length !== 4
                color: box.theme.warnColor
                text: box.tr("Считайте активный профиль для просмотра кривых.")
                wrapMode: Text.WordWrap
            }
        }
    }

    GridLayout {
        Layout.fillWidth: true
        columns: box.width >= 660 ? 2 : 1
        columnSpacing: 10
        rowSpacing: 10
        Repeater {
        model: bridge.gpa6MotorRows.length === 4 ? 4 : 0
        delegate: Rectangle {
            required property int index
            readonly property var row: box.rowAt(index)
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            Layout.alignment: Qt.AlignTop
            implicitHeight: motorBody.implicitHeight + 24
            radius: 12
            color: box.theme.surface
            border.color: row && row.changed ? box.theme.warnColor : box.theme.border
            ColumnLayout {
                id: motorBody
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.margins: 14
                y: 12
                spacing: 6
                RowLayout {
                    Layout.fillWidth: true
                    Label { text: box.titles[index]; color: box.theme.textMain; font.bold: true; Layout.fillWidth: true }
                    CheckBox {
                        visible: row && row.canEnable
                        enabled: row && row.editable && !bridge.busy
                        checked: row && row.enabled
                        text: box.tr("Включено")
                        onClicked: bridge.setGpa6MotorEnabled(row.tag, checked)
                    }
                }
                Label {
                    visible: row && !row.available
                    text: box.tr("Запись отсутствует или пуста; редактирование отключено.")
                    color: box.theme.warnColor
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                }
                RowLayout {
                    visible: row && row.available
                    Layout.fillWidth: true
                    Label { text: box.tr("Сила"); color: box.theme.textDim }
                    ControlSlider {
                        id: strengthSlider
                        Layout.fillWidth: true
                        from: 0; to: 100; stepSize: 1
                        enabled: row && row.editable && !bridge.busy
                        onMoved: bridge.setGpa6MotorStrength(row.tag, Math.round(value))
                    }
                    Binding { target: strengthSlider; property: "value"; value: row ? row.strength : 0; restoreMode: Binding.RestoreNone }
                    Label { text: (row ? row.strength : 0) + "%"; color: box.theme.textMain; Layout.preferredWidth: 42; horizontalAlignment: Text.AlignRight }
                }
                Label {
                    Layout.fillWidth: true
                    text: row && row.hapticMode >= 0
                          ? box.tr("Режим HAPT:") + " " + row.hapticMode
                            + (row.preset >= 0 ? " · " + box.tr("Пресет:") + " " + row.preset : "")
                            + " · " + box.tr("Override:") + " " + row.overrideMode + " · " + box.tr("только чтение")
                          : box.tr("Режим HAPT не считан.")
                    color: box.theme.textDim
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                }
            }
        }
        }
    }
    CheckBox {
        visible: bridge.gpa6MotorRows.length === 4
        enabled: bridge.gpa6MotorWritable && !bridge.busy
        checked: bridge.gpa6MotorWriteEnabled
        text: box.tr("Разрешить экспериментальную запись (не переключать профиль)")
        onClicked: bridge.setGpa6MotorWriteEnabled(checked)
    }
    RowLayout {
        Layout.fillWidth: true
        visible: bridge.gpa6MotorRows.length === 4
        ActionButton { text: box.tr("Сбросить черновик"); enabled: bridge.gpa6MotorPending && !bridge.busy; onClicked: bridge.resetGpa6MotorDraft() }
        Item { Layout.fillWidth: true }
        ActionButton { text: box.tr("Применить и запросить сохранение"); enabled: bridge.gpa6MotorPending && bridge.gpa6MotorWriteEnabled && !bridge.busy; onClicked: confirmApply.open() }
    }
    Rectangle {
        Layout.fillWidth: true
        implicitHeight: pulseBody.implicitHeight + 26
        radius: 13
        color: box.theme.surface
        border.color: box.theme.border
        ColumnLayout {
            id: pulseBody
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.margins: 14
            y: 13
            spacing: 8
            Label { text: box.tr("Короткий тест L/R"); color: box.theme.textMain; font.bold: true; font.pixelSize: 15 }
            Label {
                Layout.fillWidth: true
                text: box.tr("250 мс игрового отклика. Физические моторы зависят от активных режимов и кривых. Независимый тест четырёх моторов пока недоступен.")
                color: box.theme.textDim
                wrapMode: Text.WordWrap
            }
            Repeater {
                model: [box.tr("Левый канал"), box.tr("Правый канал")]
                delegate: RowLayout {
                    required property string modelData
                    required property int index
                    Layout.fillWidth: true
                    Label { text: modelData; color: box.theme.textDim; Layout.preferredWidth: 130 }
                    ControlSlider {
                        id: pulseSlider
                        Layout.fillWidth: true
                        from: 0; to: 100; stepSize: 1
                        enabled: bridge.gpa6TestAvailable && !bridge.busy
                        onMoved: bridge.setRumbleLevel(index, Math.round(value))
                    }
                    Binding { target: pulseSlider; property: "value"; value: bridge.rumbleLevels[index]; restoreMode: Binding.RestoreNone }
                    Label { text: bridge.rumbleLevels[index] + "%"; color: box.theme.textMain; Layout.preferredWidth: 42 }
                }
            }
            ActionButton {
                text: box.tr("Тест игрового отклика L/R")
                enabled: bridge.gpa6TestAvailable && !bridge.busy
                onClicked: bridge.testGpa6Vibration()
            }
        }
    }
}
