import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: page
    objectName: "sticksScroll"
    function tr(text) {
        if (typeof i18n !== "undefined" && i18n)
            return i18n.tr(text, (typeof bridge !== "undefined" && bridge && bridge.language) ? bridge.language : "ru")
        return text
    }
    required property var theme
    clip: true
    contentWidth: availableWidth
    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

    property int centerLeft: 0
    property int fullLeft: 100
    property int centerRight: 0
    property int fullRight: 100

    function stick(side) {
        if (!bridge.sticksReady) return {"center": 0, "end": 0, "shape": 0,
                                         "edge": 0, "points": [], "type": 0}
        return side === 0 ? bridge.sticksDraft.left : bridge.sticksDraft.right
    }

    function builderCenter(side) { return side === 0 ? page.centerLeft : page.centerRight }
    function builderFull(side) { return side === 0 ? page.fullLeft : page.fullRight }
    function setBuilderCenter(side, value) {
        if (side === 0) page.centerLeft = value; else page.centerRight = value
    }
    function setBuilderFull(side, value) {
        if (side === 0) page.fullLeft = value; else page.fullRight = value
    }

    ColumnLayout {
        objectName: "SticksPageContent"
        width: Math.max(0, Math.min(1120,page.availableWidth - 48))
        x: Math.max(24,(page.availableWidth-width)/2)
        y: 20
        spacing: 12

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: sticksHead.implicitHeight + 30
            radius: 14
            color: page.theme.surface
            border.color: page.theme.border

            ColumnLayout {
                id: sticksHead
                x: 18
                y: 15
                width: parent.width - 36
                spacing: 9

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    Label {
                        text: tr("Стики")
                        color: page.theme.textMain
                        font.pixelSize: 19
                        font.bold: true
                    }
                    Rectangle {
                        radius: 7
                        color: "#1c2334"
                        border.color: page.theme.border
                        implicitWidth: expBadge.implicitWidth + 14
                        implicitHeight: 24
                        Label {
                            id: expBadge
                            anchors.centerIn: parent
                            text: tr("Экспериментальная настройка")
                            color: page.theme.warnColor
                            font.pixelSize: 10
                        }
                    }
                    Item { Layout.fillWidth: true }
                    ActionButton {
                        text: tr("Считать активный профиль")
                        enabled: bridge.inputReadAvailable && !bridge.busy
                        onClicked: bridge.readSticks()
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
                    text: bridge.gpa6Input ? bridge.gpa6InputReason : (bridge.betaReason || bridge.sticksStatus)
                    color: bridge.inputReadAvailable ? page.theme.textMain : page.theme.warnColor
                    font.pixelSize: 12
                    wrapMode: Text.WordWrap
                }
                Label {
                    visible: !bridge.gpa6Input
                    Layout.fillWidth: true
                    text: tr("Настройки записываются в память активного профиля; другие параметры профиля не меняются. Кривые встроенного профиля показаны для справки. В Linux редактирование отключено: Native SDL читает стики до применения этих кривых. Аппаратные настройки ниже доступны отдельно.")
                    color: page.theme.textDim
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                }
            }
        }

        Gpa6Curves {
            visible: bridge.gpa6Input
            theme: page.theme
            rows: bridge.gpa6InputData.sticks || []
            titles: [tr("Левый стик"), tr("Правый стик")]
            sticks: true
            translator: page.tr
        }

        Rectangle {
            objectName: "stickFiltersCard"
            visible: bridge.gpa6Debounce.available === true || bridge.gpa6Rebound.available === true
            Layout.fillWidth: true
            implicitHeight: filtersColumn.implicitHeight + 20
            radius: 13
            color: page.theme.surface
            border.color: page.theme.border
            ColumnLayout {
                id: filtersColumn
                x: 14; y: 10; width: parent.width - 28
                spacing: 4
                Label {
                    text: tr("Фильтры стиков")
                    color: page.theme.textMain; font.bold: true; font.pixelSize: 15
                }
                Label {
                    Layout.fillWidth: true
                    text: tr("Общие настройки для всех профилей.")
                    color: page.theme.textDim; wrapMode: Text.WordWrap
                }
                ColumnLayout {
                    objectName: "stickDebounceCard"
                    visible: bridge.gpa6Debounce.available === true
                    Layout.fillWidth: true
                    spacing: 2
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        CheckBox {
                            id: debounceCheck
                            objectName: "stickDebounceToggle"
                            Layout.fillWidth: true
                            implicitHeight: 34
                            text: tr("Фильтр дребезга")
                            Accessible.name: text
                            checked: bridge.gpa6Debounce.checked === true
                            enabled: bridge.gpa6Debounce.writable === true && !bridge.busy
                            onToggled: bridge.setGpa6Debounce(checked)
                            indicator: Rectangle {
                                implicitWidth: 22; implicitHeight: 22
                                x: debounceCheck.leftPadding; y: (debounceCheck.height-height)/2
                                radius: 5
                                color: debounceCheck.checked ? page.theme.accent : page.theme.surfaceRaised
                                border.color: debounceCheck.visualFocus ? page.theme.accent : page.theme.border
                                opacity: debounceCheck.enabled ? 1 : 0.6
                                Behavior on color { ColorAnimation { duration: page.theme.reducedMotion ? 0 : 150 } }
                                Label {
                                    anchors.centerIn: parent
                                    text: "✓"
                                    color: "#111b30"; font.pixelSize: 16; font.bold: true
                                    opacity: debounceCheck.checked ? 1 : 0
                                    Behavior on opacity { NumberAnimation { duration: page.theme.reducedMotion ? 0 : 100 } }
                                }
                            }
                            contentItem: Label {
                                text: debounceCheck.text
                                color: debounceCheck.enabled ? page.theme.textMain : page.theme.textDim
                                leftPadding: debounceCheck.indicator.width + debounceCheck.spacing
                                verticalAlignment: Text.AlignVCenter
                                wrapMode: Text.WordWrap
                            }
                        }
                    }
                    Label {
                        Layout.fillWidth: true
                        Layout.leftMargin: 30
                        text: tr("Сглаживает мелкое дрожание стика у центра.")
                        color: page.theme.textDim; wrapMode: Text.WordWrap
                    }
                    Label {
                        Layout.fillWidth: true
                        visible: bridge.gpa6Debounce.status !== 1 && bridge.gpa6Debounce.writable === false
                        text: tr("GPA6: для изменений разрешите сторонний доступ и освободите устройство.")
                        color: page.theme.warnColor; wrapMode: Text.WordWrap
                    }
                    Label {
                        Layout.fillWidth: true
                        objectName: "stickDebounceStatus"
                        visible: bridge.gpa6Debounce.status === 1 || bridge.gpa6Debounce.status === 2
                        text: bridge.gpa6Debounce.status === 1 ? tr("Сохранение ещё не завершено. Считайте устройство повторно.") : tr("Последнее сохранение не подтверждено.")
                        color: page.theme.warnColor; wrapMode: Text.WordWrap
                    }
                }
                ColumnLayout {
                    objectName: "stickReboundCard"
                    visible: bridge.gpa6Rebound.available === true
                    Layout.fillWidth: true
                    spacing: 2
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        CheckBox {
                            id: reboundCheck
                            objectName: "stickReboundToggle"
                            Layout.fillWidth: true
                            implicitHeight: 34
                            text: tr("Фильтр отскока")
                            Accessible.name: text
                            checked: bridge.gpa6Rebound.checked === true
                            enabled: bridge.gpa6Rebound.writable === true && !bridge.busy
                            onToggled: bridge.setGpa6Rebound(checked)
                            indicator: Rectangle {
                                implicitWidth: 22; implicitHeight: 22
                                x: reboundCheck.leftPadding; y: (reboundCheck.height-height)/2
                                radius: 5
                                color: reboundCheck.checked ? page.theme.accent : page.theme.surfaceRaised
                                border.color: reboundCheck.visualFocus ? page.theme.accent : page.theme.border
                                opacity: reboundCheck.enabled ? 1 : 0.6
                                Behavior on color { ColorAnimation { duration: page.theme.reducedMotion ? 0 : 150 } }
                                Label {
                                    anchors.centerIn: parent
                                    text: "✓"
                                    color: "#111b30"; font.pixelSize: 16; font.bold: true
                                    opacity: reboundCheck.checked ? 1 : 0
                                    Behavior on opacity { NumberAnimation { duration: page.theme.reducedMotion ? 0 : 100 } }
                                }
                            }
                            contentItem: Label {
                                text: reboundCheck.text
                                color: reboundCheck.enabled ? page.theme.textMain : page.theme.textDim
                                leftPadding: reboundCheck.indicator.width + reboundCheck.spacing
                                verticalAlignment: Text.AlignVCenter
                                wrapMode: Text.WordWrap
                            }
                        }
                    }
                    Label {
                        Layout.fillWidth: true
                        Layout.leftMargin: 30
                        text: tr("Уменьшает отскок при резком отпускании стика от края.")
                        color: page.theme.textDim; wrapMode: Text.WordWrap
                    }
                    Label {
                        Layout.fillWidth: true
                        visible: bridge.gpa6Rebound.status !== 1 && bridge.gpa6Rebound.writable === false
                        text: tr("GPA6: для изменений разрешите сторонний доступ и освободите устройство.")
                        color: page.theme.warnColor; wrapMode: Text.WordWrap
                    }
                    Label {
                        Layout.fillWidth: true
                        objectName: "stickReboundStatus"
                        visible: bridge.gpa6Rebound.status === 1 || bridge.gpa6Rebound.status === 2
                        text: bridge.gpa6Rebound.status === 1 ? tr("Сохранение ещё не завершено. Считайте устройство повторно.") : tr("Последнее сохранение не подтверждено.")
                        color: page.theme.warnColor; wrapMode: Text.WordWrap
                    }
                }
            }
        }

        GridLayout {
            visible: !bridge.gpa6Input
            Layout.fillWidth: true
            columns: page.availableWidth < 850 ? 1 : 2
            opacity: bridge.betaReadAvailable ? 1.0 : 0.62
            columnSpacing: 14
            rowSpacing: 14
            Repeater {
                model: [
                    {"side": 0, "title": tr("Левый стик")},
                    {"side": 1, "title": tr("Правый стик")}
                ]
                delegate: Rectangle {
                    required property var modelData
                    property int sideIndex: modelData.side
                    Layout.fillWidth: true
                    Layout.preferredWidth: 380
                    implicitHeight: stickColumn.implicitHeight + 30
                    radius: 13
                    color: page.theme.surface
                    border.color: page.theme.border

                    ColumnLayout {
                        id: stickColumn
                        x: 16
                        y: 14
                        width: parent.width - 32
                        spacing: 8

                        Label {
                            text: modelData.title
                            color: page.theme.textMain
                            font.pixelSize: 15
                            font.bold: true
                        }

                        GridLayout {
                            Layout.fillWidth: true
                            columns: 2
                            columnSpacing: 10
                            rowSpacing: 6
                            Label { text: tr("Центр из профиля (справочно)"); color: page.theme.textDim; font.pixelSize: 11 }
                            Label { text: page.stick(sideIndex).center; color: page.theme.textMain; font.pixelSize: 12 }
                            Label { text: tr("Конец хода из профиля (справочно)"); color: page.theme.textDim; font.pixelSize: 11 }
                            Label { text: page.stick(sideIndex).end; color: page.theme.textMain; font.pixelSize: 12 }
                            Label { text: tr("Форма края"); color: page.theme.textDim; font.pixelSize: 11 }
                            ComboBox {
                                id: shapeCombo
                                Layout.fillWidth: true
                                enabled: bridge.sticksReady && bridge.sticksEditable && !bridge.busy
                                model: [tr("Квадрат"), tr("Круг")]
                                onActivated: bridge.setStickField(sideIndex, "shape", index)
                            }
                            Binding {
                                target: shapeCombo
                                property: "currentIndex"
                                value: page.stick(sideIndex).shape
                                restoreMode: Binding.RestoreNone
                            }
                        }

                        Label {
                            Layout.fillWidth: true
                            text: tr("Радиальная кривая: 0 — центр, 100 — полный ход. Мёртвая зона и коррекция края применяются отдельно.")
                            color: page.theme.textDim
                            font.pixelSize: 10
                            wrapMode: Text.WordWrap
                        }

                        Canvas {
                            id: curveCanvas
                            property var curvePoints: page.stick(sideIndex).points
                            Layout.fillWidth: true
                            Layout.preferredHeight: 140
                            onCurvePointsChanged: requestPaint()
                            onWidthChanged: requestPaint()
                            onHeightChanged: requestPaint()
                            onPaint: {
                                var ctx = getContext("2d")
                                ctx.clearRect(0, 0, width, height)
                                var left = 28, top = 10
                                var w = Math.max(1, width - 38)
                                var h = Math.max(1, height - 28)
                                ctx.strokeStyle = "#2d3548"
                                ctx.lineWidth = 1
                                for (var g = 0; g <= 4; ++g) {
                                    ctx.beginPath()
                                    ctx.moveTo(left + w * g / 4, top)
                                    ctx.lineTo(left + w * g / 4, top + h)
                                    ctx.moveTo(left, top + h * g / 4)
                                    ctx.lineTo(left + w, top + h * g / 4)
                                    ctx.stroke()
                                }
                                var points = curvePoints
                                if (!points || points.length !== 9) return
                                ctx.strokeStyle = "#4a9eff"
                                ctx.lineWidth = 2
                                ctx.beginPath()
                                for (var i = 0; i < points.length; ++i) {
                                    var x = left + w * i / 8
                                    var y = top + h * (1 - (points[i] + 50) / 255)
                                    if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y)
                                }
                                ctx.stroke()
                            }
                        }

                        Label {
                            text: tr("Точки кривой (%)")
                            color: page.theme.textDim
                            font.pixelSize: 11
                        }
                        GridLayout {
                            Layout.fillWidth: true
                            columns: 3
                            columnSpacing: 6
                            rowSpacing: 5
                            Repeater {
                                model: 9
                                delegate: ColumnLayout {
                                    required property int index
                                    spacing: 2
                                    Label {
                                        text: (index * 12.5).toFixed(1) + "%"
                                        color: page.theme.textDim
                                        font.pixelSize: 10
                                    }
                                    SpinBox {
                                        id: pointSpin
                                        Layout.fillWidth: true
                                        from: -50
                                        to: 205
                                        editable: true
                                        enabled: bridge.sticksReady && bridge.sticksEditable && !bridge.busy
                                        onValueModified: bridge.setStickPoint(sideIndex, index, value)
                                    }
                                    Binding {
                                        target: pointSpin
                                        property: "value"
                                        value: {
                                            var points = page.stick(sideIndex).points
                                            return points && points.length > index ? points[index] : 0
                                        }
                                        restoreMode: Binding.RestoreNone
                                    }
                                }
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            Label { text: tr("Центр %"); color: page.theme.textDim; font.pixelSize: 11 }
                            SpinBox {
                                id: builderCenterSpin
                                Layout.fillWidth: true
                                from: 0
                                to: 99
                                editable: true
                                enabled: bridge.sticksReady && bridge.sticksEditable && !bridge.busy
                                onValueModified: page.setBuilderCenter(sideIndex, value)
                            }
                            Label { text: tr("Полный ход %"); color: page.theme.textDim; font.pixelSize: 11 }
                            SpinBox {
                                id: builderFullSpin
                                Layout.fillWidth: true
                                from: 1
                                to: 100
                                editable: true
                                enabled: bridge.sticksReady && bridge.sticksEditable && !bridge.busy
                                onValueModified: page.setBuilderFull(sideIndex, value)
                            }
                            Binding {
                                target: builderCenterSpin
                                property: "value"
                                value: page.builderCenter(sideIndex)
                                restoreMode: Binding.RestoreNone
                            }
                            Binding {
                                target: builderFullSpin
                                property: "value"
                                value: page.builderFull(sideIndex)
                                restoreMode: Binding.RestoreNone
                            }
                        }

                        Label {
                            Layout.fillWidth: true
                            text: tr("Задайте зону центра и полный ход, затем выберите шаблон. Он перестроит девять точек; границы получаются приблизительными.")
                            color: page.theme.textDim
                            font.pixelSize: 10
                            wrapMode: Text.WordWrap
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 6
                            ActionButton {
                                text: tr("Линейная")
                                enabled: bridge.sticksReady && bridge.sticksEditable && !bridge.busy
                                onClicked: bridge.setStickTemplate(sideIndex, page.builderCenter(sideIndex), page.builderFull(sideIndex), 1.0)
                            }
                            ActionButton {
                                text: tr("Точнее у центра")
                                enabled: bridge.sticksReady && bridge.sticksEditable && !bridge.busy
                                onClicked: bridge.setStickTemplate(sideIndex, page.builderCenter(sideIndex), page.builderFull(sideIndex), 2.0)
                            }
                            ActionButton {
                                text: tr("Быстрый отклик")
                                enabled: bridge.sticksReady && bridge.sticksEditable && !bridge.busy
                                onClicked: bridge.setStickTemplate(sideIndex, page.builderCenter(sideIndex), page.builderFull(sideIndex), 0.5)
                            }
                        }
                    }
                }
            }
        }

        RowLayout {
            visible: !bridge.gpa6Input
            Layout.fillWidth: true
            spacing: 10
            ActionButton {
                text: tr("Применить настройки")
                enabled: bridge.sticksReady && bridge.sticksEditable && !bridge.busy
                onClicked: bridge.applySticks()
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
            ActionButton {
                text: tr("Вернуть исходные")
                enabled: bridge.sticksReady && bridge.sticksEditable && !bridge.busy
                onClicked: bridge.restoreSticks()
            }
            Item { Layout.fillWidth: true }
            Label {
                visible: !bridge.sticksEditable
                text: tr("В Linux кривые стиков только для чтения")
                color: page.theme.warnColor
                font.pixelSize: 11
            }
        }

        Label {
            visible: bridge.gpa6Input && (bridge.globalOptions.visible || bridge.gpa6Debounce.available !== true)
            Layout.fillWidth: true
            color: page.theme.textDim
            text: bridge.globalOptions.visible ? tr("Общие аппаратные настройки доступны в разделе «Обзор».") : tr("Аппаратные настройки GPA6 пока не поддерживаются.")
            wrapMode: Text.WordWrap
        }

        Rectangle {
            objectName: "legacyHardwareControls"
            visible: !bridge.gpa6Input
            Layout.fillWidth: true
            implicitHeight: hardwareColumn.implicitHeight + 30
            radius: 14
            color: page.theme.surface
            border.color: page.theme.border

            ColumnLayout {
                id: hardwareColumn
                x: 18
                y: 15
                width: parent.width - 36
                spacing: 9

                RowLayout {
                    Layout.fillWidth: true
                    Label {
                        text: tr("Аппаратные настройки")
                        color: page.theme.textMain
                        font.pixelSize: 17
                        font.bold: true
                    }
                    Item { Layout.fillWidth: true }
                    ActionButton {
                        text: tr("Считать аппаратные настройки")
                        enabled: bridge.betaReadAvailable && !bridge.busy
                        onClicked: bridge.readHardware()
                    }
                }

                Label {
                    Layout.fillWidth: true
                    text: tr("Эти настройки общие для профилей. Прошивка сохраняет их отдельно. Открытие приложения ничего не переключает.")
                    color: page.theme.textDim
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                }
                Label {
                    Layout.fillWidth: true
                    text: bridge.hardwareStatus
                    color: page.theme.textMain
                    font.pixelSize: 12
                    wrapMode: Text.WordWrap
                }

                Repeater {
                    model: bridge.hardwareFlags
                    delegate: CheckBox {
                        required property var modelData
                        Layout.fillWidth: true
                        text: modelData.label + (bridge.hardwareAvailable && !modelData.supported ? " · " + tr("Не поддерживается") : "")
                        checked: modelData.checked
                        enabled: bridge.hardwareAvailable && modelData.supported && !bridge.busy
                        onToggled: bridge.setHardwareFlag(modelData.key, checked)
                    }
                }

                CheckBox {
                    text: tr("Изменить таймер сна")
                    enabled: bridge.hardwareAvailable && !bridge.busy
                    checked: bridge.hardwareSleepEdit
                    onToggled: bridge.setHardwareSleepEdit(checked)
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Label { text: tr("Сон при бездействии (минуты, 0 — отключить)"); color: page.theme.textDim; font.pixelSize: 11 }
                    Item { Layout.fillWidth: true }
                    SpinBox {
                        id: hardwareSleepSpin
                        from: 0
                        to: 254
                        editable: true
                        enabled: bridge.hardwareAvailable && bridge.hardwareSleepEdit && !bridge.busy
                        onValueModified: bridge.setHardwareSleep(value)
                    }
                    Binding {
                        target: hardwareSleepSpin
                        property: "value"
                        value: bridge.hardwareSleep
                        restoreMode: Binding.RestoreNone
                    }
                }
                Label {
                    Layout.fillWidth: true
                    text: bridge.hardwareSleepNote
                    color: page.theme.textDim
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                }
                ActionButton {
                    text: tr("Применить")
                    enabled: bridge.hardwareAvailable && !bridge.busy
                    onClicked: bridge.applyHardware()
                }
            }
        }

        Dialog {
            id: stickApplyConfirm
            objectName: "stickSettingsConfirm"
            anchors.centerIn: Overlay.overlay
            modal: true
            width: 440
            title: tr("Применить настройки стиков?")
            standardButtons: Dialog.Ok | Dialog.Cancel
            contentItem: Label {
                width: stickApplyConfirm.availableWidth
                text: tr("Кривые относятся к активному профилю, фильтры — ко всем профилям. Будут записаны только изменения, с резервными копиями и проверкой. Не переключайте профиль до завершения.")
                color: page.theme.textMain; wrapMode: Text.WordWrap
            }
            onAccepted: bridge.applyGpa6StickSettings()
        }
        Label {
            visible: bridge.gpa6Input && bridge.gpa6StickSettings.otherPending
            Layout.fillWidth: true
            text: tr("Сначала примените или сбросьте черновик маппингов или вибрации.")
            color: page.theme.warnColor; wrapMode: Text.WordWrap
        }
        Label {
            objectName: "stickSettingsFailure"
            visible: bridge.gpa6Input && !!bridge.gpa6StickSettings.failureMessage
            Layout.fillWidth: true
            text: bridge.gpa6StickSettings.failureMessage || ""
            color: page.theme.warnColor; wrapMode: Text.WordWrap
        }
        RowLayout {
            objectName: "stickSettingsActions"
            visible: bridge.gpa6Input && ((bridge.gpa6InputData.sticks || []).length === 2 || bridge.gpa6Debounce.available || bridge.gpa6Rebound.available)
            Layout.fillWidth: true
            ActionButton {
                text: tr("Сбросить черновик")
                enabled: bridge.gpa6StickSettings.changed && !bridge.busy
                onClicked: bridge.resetGpa6StickSettings()
            }
            Item { Layout.fillWidth: true }
            ActionButton {
                objectName: "stickSettingsApply"
                text: tr("Применить")
                enabled: bridge.gpa6StickSettings.writable && !bridge.busy
                onClicked: {
                    if (bridge.gpa6StickSettings.axesChanged)
                        stickApplyConfirm.open()
                    else
                        bridge.applyGpa6StickSettings()
                }
            }
        }

        Item { Layout.preferredHeight: 16 }
    }
}
