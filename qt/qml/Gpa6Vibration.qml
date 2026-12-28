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
        objectName: "gpa6MotorApplyDialog"
        anchors.centerIn: Overlay.overlay
        modal: true
        width: 440
        title: box.tr("Применить кривые вибрации?")
        standardButtons: Dialog.Ok | Dialog.Cancel
        onAccepted: bridge.applyGpa6Motors()
        contentItem: Label {
            width: confirmApply.availableWidth
            color: box.theme.textMain
            wrapMode: Text.WordWrap
            text: box.tr("Будут изменены только выбранные кривые с резервной копией и проверкой. НЕ переключайте профиль во время записи: прошивка допускает смену между последней проверкой и A4. При ошибке не повторяйте запись вслепую. A7 запрашивает сохранение всех ожидающих изменений; Flash отдельно не проверена.")
        }
    }

    Dialog {
        id: confirmSource
        objectName: "hcfgConfirmDialog"
        anchors.centerIn: Overlay.overlay
        modal: true
        width: 440
        title: box.tr("Сохранить источник триггерной вибрации?")
        standardButtons: Dialog.Ok | Dialog.Cancel
        onAccepted: bridge.applyGpa6Source()
        contentItem: Label {
            width: confirmSource.availableWidth
            color: box.theme.textMain
            wrapMode: Text.WordWrap
            text: box.tr("Изменится только источник триггерной вибрации активного профиля. Будут сделаны резервная копия и проверка обратным чтением. Не переключайте профиль до завершения. При ошибке перечитайте настройки, не повторяйте запись вслепую.")
        }
    }

    Dialog {
        id: confirmHaptic
        objectName: "hapticConfirmDialog"
        anchors.centerIn: Overlay.overlay
        modal: true
        width: 440
        title: box.tr("Изменить режим триггера?")
        standardButtons: Dialog.Ok | Dialog.Cancel
        onAccepted: bridge.applyGpa6HapticMode()
        onRejected: bridge.cancelGpa6HapticMode()
        contentItem: Label {
            width: confirmHaptic.availableWidth
            color: box.theme.textMain
            wrapMode: Text.WordWrap
            text: box.tr("Изменится режим только выбранного триггера. Не переключайте профиль и не отключайте геймпад в течение 30 секунд: прошивка сохраняет профиль с задержкой. Будут сделаны резервная копия и проверка RAM.")
        }
    }

    Rectangle {
        objectName: "hcfgSourceCard"
        visible: bridge.gpa6SourceAvailable
        Layout.fillWidth: true
        implicitHeight: sourceBody.implicitHeight + 26
        radius: 13
        color: box.theme.surface
        border.color: bridge.gpa6SourcePending ? box.theme.warnColor : box.theme.border
        ColumnLayout {
            id: sourceBody
            anchors.left: parent.left; anchors.right: parent.right; anchors.margins: 14
            y: 13; spacing: 8
            Label { text: box.tr("Источник триггерной вибрации"); color: box.theme.textMain; font.bold: true; font.pixelSize: 15 }
            Label {
                Layout.fillWidth: true
                color: box.theme.textDim
                wrapMode: Text.WordWrap
                font.pixelSize: 11
                text: box.tr("Доступно на совместимой кастомной прошивке с HCFG v1. На штатной прошивке настройка скрыта.")
            }
            ComboBox {
                id: hcfgSourceCombo
                objectName: "hcfgSourceSelector"
                Layout.fillWidth: true
                enabled: bridge.gpa6SourceWritable && !bridge.busy
                model: [box.tr("Авто"), box.tr("Только из игры"), box.tr("Связана с рукоятками"), box.tr("Выключена")]
                onActivated: bridge.setGpa6SourcePolicy(currentIndex)
                Binding { target: hcfgSourceCombo; property: "currentIndex"; value: bridge.gpa6SourcePolicy; restoreMode: Binding.RestoreNone }
            }
            Label {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                color: box.theme.textDim
                text: [box.tr("Авто: раздельная вибрация при 4-канальной команде, иначе зеркалирование рукояток."),
                       box.tr("Триггерные моторы реагируют только на отдельные каналы вибрации игры. При обычном XInput они не срабатывают."),
                       box.tr("Триггерные моторы повторяют вибрацию соответствующих рукояток при нажатии, игнорируя отдельные сигналы для триггеров."),
                       box.tr("Триггерные моторы выключены. Вибрация рукояток и работа самих триггеров сохраняются.")][bridge.gpa6SourcePolicy] || ""
            }
            Label {
                visible: bridge.gpa6MotorPending
                Layout.fillWidth: true; wrapMode: Text.WordWrap; color: box.theme.warnColor
                text: box.tr("Сначала примените или отмените несохранённые изменения силы вибрации.")
            }
            RowLayout {
                Layout.fillWidth: true
                ActionButton { text: box.tr("Отменить изменение"); enabled: bridge.gpa6SourcePending && !bridge.busy; onClicked: bridge.resetGpa6SourceDraft() }
                Item { Layout.fillWidth: true }
                ActionButton { objectName: "hcfgApplyButton"; text: box.tr("Сохранить источник"); enabled: bridge.gpa6SourceWritable && bridge.gpa6SourcePending && !bridge.busy; onClicked: confirmSource.open() }
            }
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
                color: box.theme.textDim
                wrapMode: Text.WordWrap
                text: box.tr("Полная сила при…: 100% — выбранная сила при максимальном сигнале игры, 50% — уже при половине сигнала. Максимальная мощность не повышается, но нагрузка может возрасти. Настройка не включает выключенные моторы и не меняет режимы HAPT.")
            }
            Label {
                Layout.fillWidth: true
                text: box.tr("Промежуточные точки кривой округляются; перед записью сохраняется точная резервная копия.")
                color: box.theme.textDim; wrapMode: Text.WordWrap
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
            id: motorCard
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
                        enabled: row && row.editable && !bridge.busy && !bridge.gpa6SourcePending && !bridge.gpa6HapticPending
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
                    Label { id: strengthLabel; text: box.tr("Сила"); color: box.theme.textDim; Layout.preferredWidth: Math.max(implicitWidth, saturationLabel.implicitWidth) }
                    ControlSlider {
                        id: strengthSlider
                        objectName: "gpa6MotorStrengthSlider" + index
                        Layout.fillWidth: true
                        from: 0; to: 100; stepSize: 1
                        enabled: row && row.editable && !bridge.busy && !bridge.gpa6SourcePending && !bridge.gpa6HapticPending
                        onMoved: bridge.setGpa6MotorStrength(row.tag, Math.round(value))
                    }
                    Binding { target: strengthSlider; property: "value"; value: row ? row.strength : 0; restoreMode: Binding.RestoreNone }
                    Label { text: (row ? row.strength : 0) + "%"; color: box.theme.textMain; Layout.preferredWidth: 42; horizontalAlignment: Text.AlignRight }
                }
                RowLayout {
                    visible: row && row.canSaturate
                    Layout.fillWidth: true
                    Label { id: saturationLabel; text: box.tr("Полная сила при…"); color: box.theme.textDim; Layout.preferredWidth: Math.max(implicitWidth, strengthLabel.implicitWidth) }
                    ControlSlider {
                        id: saturationSlider
                        objectName: "gpa6MotorSaturationSlider" + index
                        Layout.fillWidth: true
                        from: row ? row.saturationMin : 25
                        to: 100; stepSize: 1
                        enabled: row && row.editable && !bridge.busy && !bridge.gpa6SourcePending && !bridge.gpa6HapticPending
                        onMoved: bridge.setGpa6MotorSaturation(row.tag, Math.round(value))
                    }
                    Binding { target: saturationSlider; property: "value"; value: row ? row.saturation : 100; restoreMode: Binding.RestoreNone }
                    Label { text: (row ? row.saturation : 100) + "%"; color: box.theme.textMain; Layout.preferredWidth: 42; horizontalAlignment: Text.AlignRight }
                }
                Label {
                    visible: row && row.available && !row.canSaturate
                    Layout.fillWidth: true
                    text: box.tr("Полная сила при… недоступна для этой формы кривой.")
                    color: box.theme.textDim; font.pixelSize: 11; wrapMode: Text.WordWrap
                }
                Label {
                    objectName: "hapticModeLabel" + index
                    Layout.fillWidth: true
                    text: row && row.storedModeName
                          ? box.tr("Режим профиля:") + " " + row.storedModeName
                            + " · " + box.tr("Действующий режим:") + " " + row.effectiveModeName
                            + (row.preset > 0 ? " · " + box.tr("Пресет:") + " " + row.preset : "")
                            + (row.overrideMode > 0 ? " · " + box.tr("Override:") + " " + row.overrideMode : "")
                          : box.tr("Режим HAPT не считан.")
                    color: box.theme.textDim; font.pixelSize: 11; wrapMode: Text.WordWrap
                }
                Label { visible: index < 2 && row && row.hapticEditable; text: box.tr("Режим триггера"); color: box.theme.textMain; font.bold: true }
                ComboBox {
                    id: hapticCombo
                    objectName: "hapticModeSelector" + index
                    visible: index < 2 && row && row.hapticEditable
                    Layout.fillWidth: true
                    enabled: visible && !bridge.busy
                    model: ["Off", "Wave"]
                    onActivated: function(choice) {
                        const desired = choice === 1 ? 2 : 0
                        const stored = row.hapticMode === 2 ? 1 : 0
                        currentIndex = stored
                        if (bridge.selectGpa6HapticMode(motorCard.index, desired))
                            confirmHaptic.open()
                    }
                    Binding { target: hapticCombo; property: "currentIndex"; value: row && row.hapticMode === 2 ? 1 : 0; restoreMode: Binding.RestoreNone }
                }
                Label {
                    visible: index < 2 && row && row.storedModeName && !row.hapticEditable && !bridge.gpa6HapticPending
                    Layout.fillWidth: true
                    text: box.tr("Режим доступен только для чтения: требуется совместимая прошивка, свежий профиль без предустановки или override и доступ к устройству.")
                    color: box.theme.textDim; font.pixelSize: 11; wrapMode: Text.WordWrap
                }
            }
        }
        }
    }
    RowLayout {
        Layout.fillWidth: true
        visible: bridge.gpa6MotorRows.length === 4
        ActionButton { text: box.tr("Сбросить черновик"); enabled: bridge.gpa6MotorPending && !bridge.busy; onClicked: bridge.resetGpa6MotorDraft() }
        Item { Layout.fillWidth: true }
        ActionButton { objectName: "gpa6MotorApplyButton"; text: box.tr("Применить"); enabled: bridge.gpa6MotorPending && !bridge.busy && !bridge.gpa6SourcePending && !bridge.gpa6HapticPending; onClicked: confirmApply.open() }
    }
    Rectangle {
        Layout.fillWidth: true
        objectName: "gpa6PulseCard"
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
            Label { text: bridge.gpa6SourceAvailable ? box.tr("Короткий тест четырёх каналов") : box.tr("Короткий тест L/R"); color: box.theme.textMain; font.bold: true; font.pixelSize: 15 }
            Label {
                Layout.fillWidth: true
                text: bridge.gpa6SourceAvailable
                    ? box.tr("Запрос вибрации длительностью 250 мс. Отклик моторов зависит от выбранного источника, HAPT и кривых. Тест не измеряет движение моторов; после него отправляется нулевой сигнал.")
                    : box.tr("250 мс игрового отклика. Физические моторы зависят от активных режимов и кривых. Независимый тест четырёх моторов пока недоступен.")
                color: box.theme.textDim
                wrapMode: Text.WordWrap
            }
            Label {
                visible: bridge.gpa6SourceAvailable && (bridge.gpa6SourceStoredPolicy === 2 || bridge.gpa6SourceStoredPolicy === 3 || bridge.gpa6SourcePending)
                Layout.fillWidth: true; color: box.theme.warnColor; wrapMode: Text.WordWrap
                text: bridge.gpa6SourcePending ? box.tr("Сохраните или отмените изменение источника перед тестом.")
                    : bridge.gpa6SourceStoredPolicy === 2 ? box.tr("Активный источник: связь с рукоятками. Ползунки LT/RT не управляют триггерными моторами независимо.")
                    : box.tr("Активный источник: выключен. Триггерные моторы не сработают; вибрацию рукояток можно тестировать.")
            }
            Repeater {
                model: bridge.gpa6SourceAvailable
                     ? [box.tr("Левая рукоятка"), box.tr("Правая рукоятка"), box.tr("Левый триггер"), box.tr("Правый триггер")]
                     : [box.tr("Левый канал"), box.tr("Правый канал")]
                delegate: RowLayout {
                    required property string modelData
                    required property int index
                    Layout.fillWidth: true
                    Label { text: modelData; color: box.theme.textDim; Layout.preferredWidth: 130 }
                    ControlSlider {
                        id: pulseSlider
                        objectName: "gpa6PulseSlider" + index
                        Layout.fillWidth: true
                        from: 0; to: 100; stepSize: 1
                        enabled: bridge.gpa6TestAvailable && !bridge.busy && !bridge.gpa6SourcePending && !bridge.gpa6HapticPending
                        onMoved: bridge.setRumbleLevel(index, Math.round(value))
                    }
                    Binding { target: pulseSlider; property: "value"; value: bridge.rumbleLevels[index]; restoreMode: Binding.RestoreNone }
                    Label { text: bridge.rumbleLevels[index] + "%"; color: box.theme.textMain; Layout.preferredWidth: 42 }
                }
            }
            ActionButton {
                objectName: "gpa6PulseButton"
                text: bridge.gpa6SourceAvailable ? box.tr("Тест четырёх каналов") : box.tr("Тест игрового отклика L/R")
                enabled: bridge.gpa6TestAvailable && !bridge.busy && !bridge.gpa6SourcePending && !bridge.gpa6HapticPending
                onClicked: bridge.testGpa6Vibration()
            }
        }
    }
}
