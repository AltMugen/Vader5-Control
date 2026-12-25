import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

Item {
    id: pageRoot
    function tr(text) {
        if (typeof i18n !== "undefined" && i18n)
            return i18n.tr(text, (typeof bridge !== "undefined" && bridge && bridge.language) ? bridge.language : "ru")
        return text
    }
    property var theme
    signal openAdvanced()

    readonly property var quickPalette: [
        "#ff4f7b", "#ff9d5c", "#ffe76a", "#58d8a8",
        "#54d6e8", "#6c7bff", "#b46cff", "#ffffff"
    ]
    property string tileFilter: "all"
    property var displayedTiles: {
        var list = bridge.presetTiles
        if (tileFilter === "all") return list
        var out = []
        for (var i = 0; i < list.length; ++i)
            if (list[i].category === tileFilter) out.push(list[i])
        return out
    }

    function tileCount(category) {
        if (category === "all") return bridge.presetTiles.length
        if (category === "stock") return bridge.stockTiles.length
        if (category === "local") return bridge.localTiles.length
        return bridge.oursTiles.length
    }

    function quickKindLabel() {
        var kind = bridge.draft.selectedKind
        if (kind === "ltc") return tr("10 каналов")
        if (kind === "ltrx") return tr("Реакции")
        if (kind === "animation") return tr("Анимация")
        return tr("Штатный режим")
    }

    function showPaletteEditor() {
        var effect = bridge.draft.effect
        return bridge.draft.selectedKind === "standard"
            && (effect === "breathing" || effect === "gradient" || effect === "solid")
    }

    function paletteColors() {
        var colors = bridge.draft.colors || []
        if (bridge.draft.effect === "solid") return colors.slice(0, 1)
        return colors
    }

    function paletteMinimum() {
        return bridge.draft.effect === "gradient" ? 2 : 1
    }

    FileDialog {
        id: localPresetDialog
        title: tr("Выбрать локальный JSON пресетов старого GTK")
        nameFilters: [tr("JSON файлы (*.json)"), tr("Все файлы (*)")]
        onAccepted: {
            localPathField.text = bridge.localPath(selectedFile.toString())
            bridge.loadPresetFile(localPathField.text)
        }
    }

    ScrollView {
        id: scroll
        anchors.fill: parent
        clip: true
        contentWidth: availableWidth
        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

        ColumnLayout {
            width: Math.max(0, scroll.availableWidth - 48)
            x: 24
            y: 18
            spacing: 18

            // ------------------------------------------------------------
            // Live preview + quick controls
            // ------------------------------------------------------------
            Rectangle {
                Layout.fillWidth: true
                implicitHeight: heroRow.implicitHeight + 34
                radius: 14
                color: theme.surface
                border.color: "#353d56"
                border.width: 1

                RowLayout {
                    id: heroRow
                    x: 18
                    y: 16
                    width: parent.width - 36
                    spacing: 18

                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.preferredWidth: 560
                        spacing: 10

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 10
                            Label {
                                text: tr("Предпросмотр")
                                color: theme.textMain
                                font.pixelSize: 17
                                font.bold: true
                            }
                            Rectangle {
                                radius: 5
                                color: "#1c2334"
                                border.color: "#33405c"
                                visible: heroRow.width >= 820
                                implicitWidth: kindLabel.implicitWidth + 12
                                implicitHeight: 21
                                Label {
                                    id: kindLabel
                                    anchors.centerIn: parent
                                    text: pageRoot.quickKindLabel()
                                    color: theme.cyan
                                    font.pixelSize: 10
                                }
                            }
                            Item { Layout.fillWidth: true }
                            ActionButton {
                                text: bridge.previewPlaying ? tr("Ⅱ Пауза") : tr("▶ Демонстрация")
                                onClicked: bridge.togglePreview()
                                implicitHeight: 30
                                background: Rectangle {
                                    radius: 8
                                    color: bridge.previewPlaying ? theme.accentSoft : "#242c3e"
                                    border.color: bridge.previewPlaying ? theme.accent : theme.border
                                }
                                contentItem: Label {
                                    text: parent.text
                                    color: bridge.previewPlaying ? "#d6e8ff" : theme.textMain
                                    font.pixelSize: 11
                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter
                                    leftPadding: 12
                                    rightPadding: 12
                                }
                            }
                        }

                        PreviewBar {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 58
                            theme: pageRoot.theme
                            colors: bridge.previewColors
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            Label {
                                text: bridge.draft.effectLabel
                                color: theme.textMain
                                font.pixelSize: 12
                                font.bold: true
                            }
                            Label {
                                text: "· " + bridge.draft.source
                                color: theme.textDim
                                font.pixelSize: 11
                                elide: Text.ElideRight
                                Layout.fillWidth: true
                            }
                            Label {
                                text: bridge.draft.dirty ? tr("есть изменения") : tr("без изменений")
                                color: bridge.draft.dirty ? theme.warnColor : theme.okColor
                                font.pixelSize: 11
                            }
                        }

                        Label {
                            Layout.fillWidth: true
                            text: bridge.previewPlaying ? tr("Демонстрация: условный наклон, заряд и реакции. Устройство не изменяется.")
                                  : tr("Покой: кнопки отпущены, наклон условный. Устройство не изменяется.")
                            color: theme.textDim
                            font.pixelSize: 10
                            wrapMode: Text.WordWrap
                        }
                    }

                    Rectangle {
                        Layout.preferredWidth: 342
                        implicitHeight: quickColumn.implicitHeight + 26
                        radius: 11
                        color: "#121722"
                        border.color: "#293146"

                        ColumnLayout {
                            id: quickColumn
                            x: 14
                            y: 12
                            width: parent.width - 28
                            spacing: 8

                            Label {
                                text: tr("Быстрая настройка")
                                color: theme.textMain
                                font.pixelSize: 14
                                font.bold: true
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8
                                Label {
                                    text: tr("Цвет")
                                    color: theme.textDim
                                    font.pixelSize: 11
                                    Layout.preferredWidth: 70
                                }
                                HexColorField {
                                    Layout.fillWidth: true
                                    theme: pageRoot.theme
                                    value: bridge.quick.color
                                    onEdited: (color) => bridge.setQuickColor(color)
                                }
                            }

                            Row {
                                Layout.fillWidth: true
                                spacing: 6
                                Item { width: 70; height: 24 }
                                Repeater {
                                    model: pageRoot.quickPalette
                                    delegate: Rectangle {
                                        width: 24
                                        height: 24
                                        radius: 6
                                        color: modelData
                                        border.color: "#465069"
                                        MouseArea {
                                            anchors.fill: parent
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: bridge.setQuickColor(modelData)
                                        }
                                    }
                                }
                            }

                            Rectangle {
                                Layout.fillWidth: true
                                visible: pageRoot.showPaletteEditor()
                                implicitHeight: paletteEditor.implicitHeight + 16
                                radius: 8
                                color: "#172033"
                                border.color: "#2b3b58"

                                ColumnLayout {
                                    id: paletteEditor
                                    x: 8
                                    y: 8
                                    width: parent.width - 16
                                    spacing: 6

                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: 6
                                        Label {
                                            text: tr("Палитра · ") + bridge.draft.effectLabel
                                            color: theme.textMain
                                            font.pixelSize: 11
                                            font.bold: true
                                            Layout.fillWidth: true
                                        }
                                        Label {
                                            text: pageRoot.paletteColors().length + " / 8"
                                            color: theme.textDim
                                            font.pixelSize: 10
                                        }
                                    }

                                    Flow {
                                        Layout.fillWidth: true
                                        spacing: 6
                                        Repeater {
                                            model: pageRoot.paletteColors()
                                            delegate: HexColorField {
                                                width: 104
                                                height: 30
                                                theme: pageRoot.theme
                                                value: modelData
                                                onEdited: (color) => bridge.setColor(index, color)
                                            }
                                        }
                                    }

                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: 6
                                        ActionButton {
                                            text: "+"
                                            enabled: !bridge.busy && bridge.draft.effect !== "solid"
                                                         && bridge.draft.colors.length < 8
                                            onClicked: bridge.addColor()
                                            background: Rectangle { radius: 7; color: "#26314a"; border.color: theme.border }
                                            contentItem: Label {
                                                text: parent.text; color: parent.enabled ? theme.textMain : theme.textDim
                                                font.pixelSize: 12; font.bold: true
                                                horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                                leftPadding: 10; rightPadding: 10
                                            }
                                        }
                                        ActionButton {
                                            text: "−"
                                            enabled: !bridge.busy && bridge.draft.effect !== "solid"
                                                         && bridge.draft.colors.length > pageRoot.paletteMinimum()
                                            onClicked: bridge.removeColor()
                                            background: Rectangle { radius: 7; color: "#26314a"; border.color: theme.border }
                                            contentItem: Label {
                                                text: parent.text; color: parent.enabled ? theme.textMain : theme.textDim
                                                font.pixelSize: 12; font.bold: true
                                                horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                                leftPadding: 10; rightPadding: 10
                                            }
                                        }
                                        ActionButton {
                                            text: "←"
                                            enabled: !bridge.busy && bridge.draft.effect !== "solid"
                                                         && bridge.draft.colors.length > 1
                                            onClicked: bridge.rotateColors(-1)
                                            background: Rectangle { radius: 7; color: "#26314a"; border.color: theme.border }
                                            contentItem: Label {
                                                text: parent.text; color: parent.enabled ? theme.textMain : theme.textDim
                                                font.pixelSize: 12; font.bold: true
                                                horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                                leftPadding: 10; rightPadding: 10
                                            }
                                        }
                                        ActionButton {
                                            text: "→"
                                            enabled: !bridge.busy && bridge.draft.effect !== "solid"
                                                         && bridge.draft.colors.length > 1
                                            onClicked: bridge.rotateColors(1)
                                            background: Rectangle { radius: 7; color: "#26314a"; border.color: theme.border }
                                            contentItem: Label {
                                                text: parent.text; color: parent.enabled ? theme.textMain : theme.textDim
                                                font.pixelSize: 12; font.bold: true
                                                horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                                leftPadding: 10; rightPadding: 10
                                            }
                                        }
                                        Item { Layout.fillWidth: true }
                                    }
                                    Label {
                                        Layout.fillWidth: true
                                        text: tr("Для дыхания и градиента можно задать до 8 цветов; для статики используется первый.")
                                        color: theme.textDim
                                        font.pixelSize: 9
                                        wrapMode: Text.WordWrap
                                    }
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8
                                Label {
                                    objectName: "quickBrightnessLabel"
                                    Layout.preferredWidth: implicitWidth
                                    Layout.minimumWidth: Math.min(implicitWidth, 120)
                                    wrapMode: Text.WordWrap
                                    text: tr("Яркость") + " " + bridge.quick.brightness + "%"
                                    color: theme.textDim
                                    font.pixelSize: 11
                                }
                                ControlSlider {
                                    id: quickBrightness
                                    objectName: "quickBrightnessSlider"
                                    Layout.fillWidth: true
                                    from: 0
                                    to: 100
                                    stepSize: 1
                                    snapMode: Slider.SnapAlways
                                    enabled: !bridge.busy
                                    onMoved: {
                                        if (Math.round(value) !== bridge.quick.brightness)
                                            bridge.setQuickBrightness(Math.round(value))
                                    }
                                }
                            }

                            Binding {
                                target: quickBrightness
                                property: "value"
                                value: bridge.quick.brightness
                                restoreMode: Binding.RestoreNone
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8
                                Label {
                                    Layout.preferredWidth: 70
                                    text: tr("Скорость ") + bridge.quick.speed
                                    color: theme.textDim
                                    font.pixelSize: 11
                                }
                                ControlSlider {
                                    id: quickSpeed
                                    Layout.fillWidth: true
                                    from: 0
                                    to: bridge.quick.speedMax
                                    stepSize: 1
                                    snapMode: Slider.SnapAlways
                                    enabled: !bridge.busy
                                    onMoved: {
                                        if (Math.round(value) !== bridge.quick.speed)
                                            bridge.setQuickSpeed(Math.round(value))
                                    }
                                }
                            }

                            Binding {
                                target: quickSpeed
                                property: "value"
                                value: bridge.quick.speed
                                restoreMode: Binding.RestoreNone
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8
                                Layout.topMargin: 2

                                ActionButton {
                                    Layout.fillWidth: true
                                    text: bridge.busy ? tr("Выполняется…") : tr("Применить пресет")
                                    enabled: bridge.canApplySelected
                                    onClicked: bridge.applyKind("selected")
                                    implicitHeight: 34
                                    background: Rectangle {
                                        radius: 9
                                        color: parent.enabled ? theme.accent : "#22344f"
                                    }
                                    contentItem: Label {
                                        text: parent.text
                                        color: parent.enabled ? "#0b1624" : "#7f93ad"
                                        font.pixelSize: 12
                                        font.bold: true
                                        horizontalAlignment: Text.AlignHCenter
                                        verticalAlignment: Text.AlignVCenter
                                    }
                                }
                                ActionButton {
                                    objectName: "lightingDetailsButton"
                                    text: tr("Подробнее")
                                    enabled: !bridge.busy
                                    onClicked: pageRoot.openAdvanced()
                                    implicitHeight: 34
                                    background: Rectangle {
                                        radius: 9
                                        color: parent.enabled ? "#26314a" : "#1c2230"
                                        border.color: "#3e4c6c"
                                    }
                                    contentItem: Label {
                                        text: parent.text
                                        color: parent.enabled ? theme.textMain : theme.textDim
                                        font.pixelSize: 12
                                        horizontalAlignment: Text.AlignHCenter
                                        verticalAlignment: Text.AlignVCenter
                                        leftPadding: 10
                                        rightPadding: 10
                                    }
                                }
                            }

                            Label {
                                Layout.fillWidth: true
                                text: bridge.hasSnapshot
                                      ? tr("После записи приложение проверит сохранённые настройки.")
                                      : tr("Чтобы применить пресет, сначала считайте настройки геймпада.")
                                color: theme.textDim
                                font.pixelSize: 10
                                wrapMode: Text.WordWrap
                            }
                        }
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                visible: bridge.error.length > 0
                implicitHeight: heroError.implicitHeight + 22
                radius: 10
                color: "#351c24"
                border.color: theme.badColor
                Label {
                    id: heroError
                    x: 14
                    y: 11
                    width: parent.width - 28
                    text: bridge.error
                    color: "#ffd3d8"
                    font.pixelSize: 12
                    wrapMode: Text.WordWrap
                }
            }

            // ------------------------------------------------------------
            // Unified visual preset grid: stock + local + our ready modes
            // ------------------------------------------------------------
            RowLayout {
                Layout.fillWidth: true
                spacing: 10
                Label {
                    text: tr("Библиотека пресетов")
                    color: theme.textMain
                    font.pixelSize: 17
                    font.bold: true
                }
                Item { Layout.fillWidth: true }
            }

            Flow {
                Layout.fillWidth: true
                spacing: 6

                Repeater {
                    model: [
                        {"key": "all", "label": tr("Все")},
                        {"key": "stock", "label": tr("Штатные")},
                        {"key": "local", "label": tr("Локальные")},
                        {"key": "ours", "label": tr("Расширенные")}
                    ]
                    delegate: ActionButton {
                        text: modelData.label + " · " + pageRoot.tileCount(modelData.key)
                        implicitHeight: 28
                        onClicked: pageRoot.tileFilter = modelData.key
                        background: Rectangle {
                            radius: 7
                            color: pageRoot.tileFilter === modelData.key ? theme.accentSoft : "#141a26"
                            border.color: pageRoot.tileFilter === modelData.key ? theme.accent : theme.border
                        }
                        contentItem: Label {
                            text: parent.text
                            color: pageRoot.tileFilter === modelData.key ? "#d6e8ff" : theme.textDim
                            font.pixelSize: 11
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                            leftPadding: 12
                            rightPadding: 12
                        }
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                visible: pageRoot.tileFilter === "local"
                implicitHeight: localLoadColumn.implicitHeight + 24
                radius: 12
                color: theme.surface
                border.color: theme.border

                ColumnLayout {
                    id: localLoadColumn
                    x: 14
                    y: 12
                    width: parent.width - 28
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Label {
                            text: tr("Импорт пресетов")
                            color: theme.textMain
                            font.pixelSize: 12
                            font.bold: true
                        }
                        Label {
                            text: tr("JSON")
                            color: theme.textDim
                            font.pixelSize: 10
                        }
                        Item { Layout.fillWidth: true }
                        Label {
                            text: bridge.presetFile.loaded
                                  ? (tr("загружено: ") + bridge.presetFile.names.length) : tr("файл не загружен")
                            color: theme.textDim
                            font.pixelSize: 10
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        TextField {
                            id: localPathField
                            Layout.fillWidth: true
                            placeholderText: tr("Файл пресетов (.json)")
                            color: theme.textMain
                            placeholderTextColor: "#6e7a90"
                            selectByMouse: true
                            background: Rectangle {
                                radius: 7
                                color: "#121722"
                                border.color: theme.border
                            }
                        }
                        ActionButton {
                            text: tr("Обзор…")
                            enabled: !bridge.busy
                            onClicked: localPresetDialog.open()
                            background: Rectangle { radius: 8; color: "#242d40"; border.color: theme.border }
                            contentItem: Label {
                                text: parent.text
                                color: theme.textMain
                                font.pixelSize: 11
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                                leftPadding: 10
                                rightPadding: 10
                            }
                        }
                        ActionButton {
                            text: tr("Загрузить")
                            enabled: !bridge.busy && localPathField.text.length > 0
                            onClicked: bridge.loadPresetFile(localPathField.text)
                            background: Rectangle {
                                radius: 8
                                color: parent.enabled ? "#2d3a55" : "#1c2230"
                                border.color: theme.border
                            }
                            contentItem: Label {
                                text: parent.text
                                color: parent.enabled ? theme.textMain : theme.textDim
                                font.pixelSize: 11
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                                leftPadding: 12
                                rightPadding: 12
                            }
                        }
                    }

                    Label {
                        Layout.fillWidth: true
                        visible: bridge.presetFile.warnings.length > 0
                        text: bridge.presetFile.warnings.length > 0
                              ? (tr("Пропущено: ") + bridge.presetFile.warnings.join("; ")) : ""
                        color: theme.warnColor
                        font.pixelSize: 10
                        wrapMode: Text.WordWrap
                    }
                }
            }

            Flow {
                Layout.fillWidth: true
                spacing: 12

                Repeater {
                    model: pageRoot.displayedTiles
                    delegate: PresetTile {
                        width: 226
                        height: 170
                        theme: pageRoot.theme
                        tile: modelData
                        onChosen: bridge.selectMode(modeId)
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                visible: pageRoot.displayedTiles.length === 0
                implicitHeight: localEmpty.implicitHeight + 20
                radius: 10
                color: "#131823"
                border.color: "#283044"
                border.width: 1
                Label {
                    id: localEmpty
                    x: 16
                    y: 10
                    width: parent.width - 32
                    text: tr("Здесь пока нет пресетов.")
                    color: theme.textDim
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                }
            }

            Item { Layout.preferredHeight: 16 }
        }
    }
}
