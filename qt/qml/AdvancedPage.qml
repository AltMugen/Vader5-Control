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
    objectName: "lightingAdvancedPage"
    readonly property int reactionSlot: bridge.reactionPreviewSlot
    function resetScroll() {
        Qt.callLater(function() { scroll.contentItem.contentY = 0 })
    }
    readonly property var currentReaction: bridge.ltrxDraft.slots[reactionSlot]
    readonly property bool batterySlot: currentReaction && currentReaction.usesLtc === true
    readonly property bool standardFrameEditor: bridge.draft.selectedKind === "standard" && (bridge.draft.effect === "per_led" || bridge.draft.effect === "frames")
    property bool keyboardBits: false
    property bool ltcMaskExpanded: false
    property bool animationMaskExpanded: false
    property bool brushEnabled: false
    property string brushColor: "#00d9ff"
    readonly property var quickPalette: [
        "#ff4f7b", "#ff9d5c", "#ffe76a", "#58d8a8",
        "#54d6e8", "#6c7bff", "#b46cff", "#ffffff",
        "#000000", "#4a9eff"
    ]

    function cellIndexAt(repeater, overlay, px, py) {
        if (!repeater) return -1
        for (var i = 0; i < repeater.count; ++i) {
            var item = repeater.itemAt(i)
            if (!item) continue
            var point = item.mapFromItem(overlay, px, py)
            if (point.x >= 0 && point.y >= 0
                    && point.x < item.width && point.y < item.height)
                return i
        }
        return -1
    }

    function previewLabel() {
        var kind = bridge.previewKind
        if (kind === "ltc") return tr("Фон и яркость")
        if (kind === "ltrx") return tr("Реакции на кнопки")
        if (kind === "animation") return tr("Кадры анимации")
        return tr("Эффект")
    }

    function stepKind(step) {
        if (step >= 1 && step <= 3) return "ltc"
        if (step === 4) return "ltrx"
        if (step === 5) return "animation"
        return ""
    }

    function slotButtons() {
        if (!bridge.ltrxDraft.slots || !bridge.ltrxDraft.slots[pageRoot.reactionSlot])
            return bridge.reactionButtons
        var kind = bridge.ltrxDraft.slots[pageRoot.reactionSlot].kind
        if (kind !== 5 && kind !== 6)
            return bridge.reactionButtons.filter(function(btn) {
                return btn.bit < 28 || pageRoot.keyboardBits ||
                    (Math.floor(currentReaction.buttonMask / Math.pow(2, btn.bit)) % 2) === 1
            })
        var out = []
        for (var i = 0; i < bridge.reactionButtons.length; ++i)
            if (bridge.reactionButtons[i].bit === 12 || bridge.reactionButtons[i].bit === 13)
                out.push(bridge.reactionButtons[i])
        return out
    }

    FileDialog {
        id: advOpenDialog
        title: tr("Открыть локальный расширенный черновик")
        nameFilters: [tr("JSON файлы (*.json)"), tr("Все файлы (*)")]
        onAccepted: {
            advPathField.text = bridge.localPath(selectedFile.toString())
            bridge.loadAdvancedFile(advPathField.text)
        }
    }

    FileDialog {
        id: advSaveDialog
        title: tr("Сохранить расширенный черновик локально")
        fileMode: FileDialog.SaveFile
        nameFilters: [tr("JSON файлы (*.json)"), tr("Все файлы (*)")]
        onAccepted: {
            advPathField.text = bridge.localPath(selectedFile.toString())
            bridge.saveAdvancedFile(advPathField.text)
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
            spacing: 14

            // ------------------------------------------------------------
            // Step pills + compact live preview
            // ------------------------------------------------------------
            Rectangle {
                Layout.fillWidth: true
                implicitHeight: headerColumn.implicitHeight + 28
                radius: 13
                color: theme.surface
                border.color: theme.border

                ColumnLayout {
                    id: headerColumn
                    x: 16
                    y: 12
                    width: parent.width - 32
                    spacing: 10

                    RowLayout {
                        Layout.fillWidth: true
                        Label {
                            Layout.fillWidth: true
                            text: pageRoot.tr("Настройки подсветки")
                            color: theme.textMain
                            font.pixelSize: 17
                            font.bold: true
                        }
                        ActionButton {
                            text: pageRoot.tr("Файлы и восстановление") + " ⋯"
                            onClicked: { bridge.setAdvancedStep(0); pageRoot.resetScroll() }
                        }
                    }
                    Flow {
                        Layout.fillWidth: true
                        spacing: 6

                        Repeater {
                            model: bridge.steps.filter(step => step.key !== 6 || pageRoot.standardFrameEditor)
                            delegate: ActionButton {
                                text: modelData.label
                                implicitHeight: 30
                                onClicked: { bridge.setAdvancedStep(modelData.key); pageRoot.resetScroll() }
                                background: Rectangle {
                                    radius: 8
                                    color: bridge.advancedStep === modelData.key
                                           ? theme.accentSoft
                                           : (stepHover.hovered ? "#1c2231" : "#131823")
                                    border.color: bridge.advancedStep === modelData.key
                                                  ? theme.accent : theme.border
                                }
                                contentItem: Label {
                                    text: parent.text
                                    color: bridge.advancedStep === modelData.key
                                           ? "#d6e8ff" : theme.textDim
                                    font.pixelSize: 11
                                    font.bold: bridge.advancedStep === modelData.key
                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter
                                    leftPadding: 10
                                    rightPadding: 10
                                }
                                MouseArea {
                                    id: stepHover
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    acceptedButtons: Qt.NoButton
                                }
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 12

                        PreviewBar {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 38
                            theme: pageRoot.theme
                            colors: bridge.previewColors
                        }

                        Rectangle {
                            radius: 6
                            color: "#111620"
                            border.color: "#2b3346"
                            implicitWidth: previewTag.implicitWidth + 14
                            implicitHeight: 26
                            Label {
                                id: previewTag
                                anchors.centerIn: parent
                                text: (bridge.previewPlaying ? tr("Демо:") : tr("Покой:")) + " " + pageRoot.previewLabel()
                                color: theme.cyan
                                font.pixelSize: 10
                            }
                        }

                        ActionButton {
                            text: bridge.previewPlaying ? "Ⅱ" : "▶"
                            onClicked: bridge.togglePreview()
                            implicitWidth: 34
                            implicitHeight: 28
                            background: Rectangle {
                                radius: 7
                                color: bridge.previewPlaying ? theme.accentSoft : "#232b3d"
                                border.color: bridge.previewPlaying ? theme.accent : theme.border
                            }
                            contentItem: Label {
                                text: parent.text
                                color: bridge.previewPlaying ? "#d6e8ff" : theme.textMain
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                            }
                        }
                    }

                    RowLayout {
                        visible: bridge.advancedStep === 3 || (bridge.advancedStep === 4 && pageRoot.batterySlot)
                        Layout.fillWidth: true
                        Label {
                            text: (bridge.batteryEstimated ? tr("Оценка по снимку") : tr("Тестовый заряд")) + "  " + bridge.batteryPreview + "%"
                            color: theme.textMain
                            font.pixelSize: 12
                        }
                        ControlSlider {
                            Layout.fillWidth: true
                            from: 0
                            to: 100
                            stepSize: 1
                            value: bridge.batteryPreview
                            onMoved: bridge.setBatteryPreview(Math.round(value))
                        }
                        ActionButton { text: tr("Сбросить тест"); onClicked: bridge.setBatteryPreview(-1) }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        visible: bridge.advancedStep === 1 || bridge.advancedStep === 3
                                 || bridge.advancedStep === 5
                        implicitHeight: brushBarColumn.implicitHeight + 18
                        radius: 10
                        color: "#121722"
                        border.color: pageRoot.brushEnabled ? theme.accent : theme.border

                        ColumnLayout {
                            id: brushBarColumn
                            x: 10
                            y: 8
                            width: parent.width - 20
                            spacing: 7

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8

                                ActionButton {
                                    text: pageRoot.brushEnabled ? tr("Кисть включена") : tr("Кисть")
                                    onClicked: pageRoot.brushEnabled = !pageRoot.brushEnabled
                                    background: Rectangle {
                                        radius: 8
                                        color: pageRoot.brushEnabled ? theme.accentSoft : "#1d2537"
                                        border.color: pageRoot.brushEnabled ? theme.accent : theme.border
                                    }
                                    contentItem: Label {
                                        text: parent.text
                                        color: pageRoot.brushEnabled ? "#d6e8ff" : theme.textMain
                                        font.pixelSize: 11
                                        font.bold: pageRoot.brushEnabled
                                        horizontalAlignment: Text.AlignHCenter
                                        verticalAlignment: Text.AlignVCenter
                                        leftPadding: 12
                                        rightPadding: 12
                                    }
                                }
                                Label {
                                    text: tr("Цвет кисти")
                                    color: theme.textDim
                                    font.pixelSize: 10
                                }
                                Rectangle {
                                    width: 26
                                    height: 26
                                    radius: 7
                                    color: pageRoot.brushColor
                                    border.width: 1
                                    border.color: "#dfe6f5"
                                }
                                HexColorField {
                                    Layout.preferredWidth: 160
                                    theme: pageRoot.theme
                                    value: pageRoot.brushColor
                                    onEdited: (color) => pageRoot.brushColor = color
                                }
                                Label {
                                    Layout.fillWidth: true
                                    text: pageRoot.brushEnabled
                                          ? tr("Кликните или проведите с зажатой кнопкой по каналам/ячейкам, чтобы закрасить их цветом кисти.")
                                          : tr("Включите кисть и выберите цвет, чтобы быстро закрашивать каналы и ячейки.")
                                    color: theme.textDim
                                    font.pixelSize: 10
                                    wrapMode: Text.WordWrap
                                }
                            }

                            Flow {
                                Layout.fillWidth: true
                                spacing: 6
                                Repeater {
                                    model: pageRoot.quickPalette
                                    delegate: Rectangle {
                                        width: 26
                                        height: 26
                                        radius: 7
                                        color: modelData
                                        border.width: pageRoot.brushColor.toLowerCase() === modelData ? 2 : 1
                                        border.color: pageRoot.brushColor.toLowerCase() === modelData
                                                      ? theme.textMain : "#465069"
                                        MouseArea {
                                            anchors.fill: parent
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: pageRoot.brushColor = modelData
                                        }
                                    }
                                }
                            }
                        }
                    }

                    Label {
                        Layout.fillWidth: true
                        text: tr("Настройки вступают в силу после нажатия «Применить».")
                        color: theme.textDim
                        font.pixelSize: 10
                        wrapMode: Text.WordWrap
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                visible: bridge.error.length > 0
                implicitHeight: advError.implicitHeight + 22
                radius: 10
                color: "#351c24"
                border.color: theme.badColor
                Label {
                    id: advError
                    x: 14
                    y: 11
                    width: parent.width - 28
                    text: bridge.error
                    color: "#ffd3d8"
                    font.pixelSize: 12
                    wrapMode: Text.WordWrap
                }
            }

            StandardLightingDetails {
                visible: bridge.advancedStep === 6 && pageRoot.standardFrameEditor
                Layout.fillWidth: true
                theme: pageRoot.theme
            }

            // ============================================================
            // STEP 0: Read + drafts + local advanced save
            // ============================================================
            Rectangle {
                Layout.fillWidth: true
                visible: bridge.advancedStep === 0
                implicitHeight: step0.implicitHeight + 34
                radius: 13
                color: theme.surface
                border.color: theme.border

                ColumnLayout {
                    id: step0
                    x: 18
                    y: 15
                    width: parent.width - 36
                    spacing: 12

                    Label {
                        text: tr("Файлы и восстановление")
                        color: theme.textMain
                        font.pixelSize: 17
                        font.bold: true
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: snapNote.implicitHeight + 22
                        radius: 10
                        color: "#121722"
                        border.color: "#2a3347"
                        ColumnLayout {
                            id: snapNote
                            x: 14
                            y: 11
                            width: parent.width - 28
                            spacing: 7
                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 10
                                Label {
                                    text: bridge.snapshot.hasSnapshot
                                          ? (tr("Профиль ") + bridge.snapshot.profile + " · "
                                             + bridge.snapshot.dialect + " · LGHT: "
                                             + bridge.snapshot.effectLabel)
                                          : tr("Снимок ещё не получен")
                                    color: theme.textMain
                                    font.pixelSize: 12
                                    font.bold: true
                                }
                                Item { Layout.fillWidth: true }
                                Label {
                                    text: tr("Владелец (LSTA): ") + bridge.snapshot.lightingOwner
                                    color: theme.cyan
                                    font.pixelSize: 11
                                }
                                Rectangle {
                                    visible: bridge.snapshot.originalPreset1Saved
                                    radius: 5
                                    color: "#17302a"
                                    border.color: theme.okColor
                                    implicitWidth: presetChip.implicitWidth + 12
                                    implicitHeight: 21
                                    Label {
                                        id: presetChip
                                        anchors.centerIn: parent
                                        text: tr("пресет 1 сохранён")
                                        color: theme.okColor
                                        font.pixelSize: 10
                                    }
                                }
                            }
                            Label {
                                Layout.fillWidth: true
                                text: bridge.snapshot.lstaNote
                                color: theme.textDim
                                font.pixelSize: 11
                                wrapMode: Text.WordWrap
                            }
                            Label {
                                Layout.fillWidth: true
                                visible: bridge.snapshot.hasSnapshot && !bridge.extensionsSupported
                                text: tr("Применение LTCF/LTRX/LANT и новых режимов отключено: прошивка не подтвердила LSTA flags & 2.")
                                color: theme.warnColor
                                font.pixelSize: 10
                                wrapMode: Text.WordWrap
                            }
                            Label {
                                Layout.fillWidth: true
                                text: tr("Повторное чтение обновляет настройки без изменений. Несохранённые правки остаются в черновике.")
                                color: theme.textDim
                                font.pixelSize: 10
                                wrapMode: Text.WordWrap
                            }
                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 10
                                ActionButton {
                                    text: bridge.reading ? tr("Чтение…") : tr("Считать с устройства")
                                    enabled: !bridge.busy
                                    onClicked: bridge.readDevice()
                                    background: Rectangle { radius: 8; color: parent.enabled ? theme.accent : "#22344f" }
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
                                CheckBox {
                                    id: advProbe
                                    text: tr("Опрос kind 8/9/10/11")
                                    checked: bridge.probeCustom
                                    enabled: !bridge.busy
                                    onToggled: bridge.setProbeCustom(checked)
                                    contentItem: Label {
                                        text: advProbe.text
                                        color: theme.textDim
                                        font.pixelSize: 11
                                        leftPadding: advProbe.indicator.width + 6
                                    }
                                }
                                Item { Layout.fillWidth: true }
                                ActionButton {
                                    text: tr("Вернуть пресет 1 в черновик")
                                    enabled: !bridge.busy && bridge.snapshot.originalPreset1Saved
                                    onClicked: bridge.restoreOriginalPreset1()
                                    background: Rectangle {
                                        radius: 8
                                        color: parent.enabled ? "#26314a" : "#1b2130"
                                        border.color: theme.border
                                    }
                                    contentItem: Label {
                                        text: parent.text
                                        color: parent.enabled ? theme.textMain : theme.textDim
                                        font.pixelSize: 11
                                        horizontalAlignment: Text.AlignHCenter
                                        verticalAlignment: Text.AlignVCenter
                                        leftPadding: 10
                                        rightPadding: 10
                                    }
                                }
                            }
                        }
                    }

                    Label {
                        text: tr("Черновики по группам")
                        color: theme.textMain
                        font.pixelSize: 13
                        font.bold: true
                    }

                    GridLayout {
                        Layout.fillWidth: true
                        columns: 2
                        columnSpacing: 10
                        rowSpacing: 10

                        Repeater {
                            model: [
                                {"kind": "standard", "title": tr("Штатный LGHT v2"),
                                 "source": bridge.snapshot.standardSource,
                                 "dirty": bridge.snapshot.standardDirty,
                                 "button": tr("Из снимка")},
                                {"kind": "ltc", "title": "LTCF · kind 8",
                                 "source": bridge.snapshot.ltcSource,
                                 "dirty": bridge.snapshot.ltcDirty,
                                 "button": tr("Из снимка LTCF")},
                                {"kind": "ltrx", "title": "LTRX · kind 9",
                                 "source": bridge.snapshot.ltrxSource,
                                 "dirty": bridge.snapshot.ltrxDirty,
                                 "button": tr("Из снимка LTRX")},
                                {"kind": "animation", "title": "LANT · kind 10",
                                 "source": bridge.snapshot.animationSource,
                                 "dirty": bridge.snapshot.animationDirty,
                                 "button": tr("Из снимка LANT")}
                            ]
                            delegate: Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: draftCardColumn.implicitHeight + 22
                                radius: 9
                                color: "#121722"
                                border.color: modelData.dirty ? theme.warnColor : "#2a3347"
                                ColumnLayout {
                                    id: draftCardColumn
                                    x: 12
                                    y: 10
                                    width: parent.width - 24
                                    spacing: 6
                                    RowLayout {
                                        Layout.fillWidth: true
                                        Label {
                                            text: modelData.title
                                            color: theme.textMain
                                            font.pixelSize: 12
                                            font.bold: true
                                        }
                                        Item { Layout.fillWidth: true }
                                        Label {
                                            text: modelData.dirty ? tr("изменён") : tr("чистый")
                                            color: modelData.dirty ? theme.warnColor : theme.okColor
                                            font.pixelSize: 10
                                        }
                                    }
                                    Label {
                                        Layout.fillWidth: true
                                        text: modelData.source
                                        color: theme.textDim
                                        font.pixelSize: 10
                                        elide: Text.ElideRight
                                    }
                                    RowLayout {
                                        Layout.fillWidth: true
                                        ActionButton {
                                            text: modelData.button
                                            enabled: !bridge.busy
                                            onClicked: {
                                                if (modelData.kind === "standard")
                                                    bridge.takeSnapshotIntoDraft()
                                                else
                                                    bridge.takeSnapshotIntoAdvanced(modelData.kind)
                                            }
                                            background: Rectangle { radius: 6; color: "#222b3e"; border.color: theme.border }
                                            contentItem: Label {
                                                text: parent.text
                                                color: theme.textMain
                                                font.pixelSize: 10
                                                horizontalAlignment: Text.AlignHCenter
                                                verticalAlignment: Text.AlignVCenter
                                                leftPadding: 8
                                                rightPadding: 8
                                            }
                                        }
                                        Item { Layout.fillWidth: true }
                                    }
                                }
                            }
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: localAdvColumn.implicitHeight + 22
                        radius: 10
                        color: "#121722"
                        border.color: "#2a3347"

                        ColumnLayout {
                            id: localAdvColumn
                            x: 14
                            y: 11
                            width: parent.width - 28
                            spacing: 8
                            RowLayout {
                                Layout.fillWidth: true
                                Label {
                                    text: tr("Локальное сохранение расширенного черновика")
                                    color: theme.textMain
                                    font.pixelSize: 13
                                    font.bold: true
                                }
                                Item { Layout.fillWidth: true }
                                Label {
                                    text: tr("JSON · raw hex через реальные кодеки")
                                    color: theme.textDim
                                    font.pixelSize: 10
                                }
                            }
                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8
                                TextField {
                                    id: advPathField
                                    Layout.fillWidth: true
                                    text: bridge.advancedFilePath
                                    placeholderText: tr("Путь к локальному JSON расширенного черновика")
                                    color: theme.textMain
                                    placeholderTextColor: "#6e7a90"
                                    selectByMouse: true
                                    background: Rectangle {
                                        radius: 7
                                        color: "#0d121b"
                                        border.color: theme.border
                                    }
                                }
                                ActionButton {
                                    text: tr("Открыть…")
                                    enabled: !bridge.busy
                                    onClicked: advOpenDialog.open()
                                    background: Rectangle { radius: 7; color: "#242d40"; border.color: theme.border }
                                    contentItem: Label {
                                        text: parent.text; color: theme.textMain; font.pixelSize: 11
                                        horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                        leftPadding: 9; rightPadding: 9
                                    }
                                }
                                ActionButton {
                                    text: tr("Загрузить")
                                    enabled: !bridge.busy && advPathField.text.length > 0
                                    onClicked: bridge.loadAdvancedFile(advPathField.text)
                                    background: Rectangle { radius: 7; color: parent.enabled ? "#26314a" : "#1b2130"; border.color: theme.border }
                                    contentItem: Label {
                                        text: parent.text; color: parent.enabled ? theme.textMain : theme.textDim; font.pixelSize: 11
                                        horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                        leftPadding: 9; rightPadding: 9
                                    }
                                }
                                ActionButton {
                                    text: tr("Сохранить")
                                    enabled: !bridge.busy && advPathField.text.length > 0
                                    onClicked: bridge.saveAdvancedFile(advPathField.text)
                                    background: Rectangle { radius: 7; color: parent.enabled ? "#2d3a55" : "#1b2130"; border.color: theme.border }
                                    contentItem: Label {
                                        text: parent.text; color: parent.enabled ? theme.textMain : theme.textDim; font.pixelSize: 11
                                        horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                        leftPadding: 9; rightPadding: 9
                                    }
                                }
                            }
                            Label {
                                Layout.fillWidth: true
                                text: tr("Сохранение и загрузка локального файла не трогают снимок устройства; загрузка меняет только черновики.")
                                color: theme.textDim
                                font.pixelSize: 10
                                wrapMode: Text.WordWrap
                            }
                        }
                    }
                }
            }

            // ============================================================
            // STEP 1: LTCF base/background
            // ============================================================
            Rectangle {
                Layout.fillWidth: true
                visible: bridge.advancedStep === 1
                implicitHeight: step1.implicitHeight + 34
                radius: 13
                color: theme.surface
                border.color: theme.border

                ColumnLayout {
                    id: step1
                    x: 18
                    y: 15
                    width: parent.width - 36
                    spacing: 12

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        Label {
                            text: tr("Фон и яркость")
                            color: theme.textMain
                            font.pixelSize: 17
                            font.bold: true
                        }
                        Label {
                            text: bridge.ltcDraft.dirty ? tr("Не применено") : ""
                            color: theme.warnColor
                            font.pixelSize: 11
                            Layout.fillWidth: true
                            elide: Text.ElideRight
                        }
                        ActionButton {
                            text: tr("Применить")
                            enabled: bridge.canApplyLtc
                            onClicked: bridge.applyKind("ltc")
                            background: Rectangle { radius: 8; color: parent.enabled ? theme.accent : "#22344f" }
                            contentItem: Label {
                                text: parent.text; color: parent.enabled ? "#0b1624" : "#7f93ad"; font.bold: true
                                horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                leftPadding: 12; rightPadding: 12
                            }
                        }
                    }

                    Label {
                        Layout.fillWidth: true
                        visible: !bridge.kind8Available
                        text: tr("Фоновая подсветка не подтверждена текущей прошивкой. Применение недоступно.")
                        color: theme.warnColor
                        font.pixelSize: 11
                        wrapMode: Text.WordWrap
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Label {
                            text: tr("Мини-пресет:")
                            color: theme.textDim
                            font.pixelSize: 10
                        }
                        ActionButton {
                            text: tr("Фон 00ffff · точка 0000ff")
                            enabled: !bridge.busy
                            onClicked: bridge.applyLtcMiniPreset("cyan_blue")
                            background: Rectangle { radius: 7; color: "#26314a"; border.color: theme.border }
                            contentItem: Label {
                                text: parent.text; color: theme.textMain; font.pixelSize: 10
                                horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                leftPadding: 9; rightPadding: 9
                            }
                        }
                        Item { Layout.fillWidth: true }
                    }

                    Label {
                        text: tr("Фон: 10 независимых каналов RGB")
                        color: theme.textDim
                        font.pixelSize: 12
                    }
                    Item {
                        Layout.fillWidth: true
                        implicitHeight: ltcBgGrid.implicitHeight
                        GridLayout {
                            id: ltcBgGrid
                            width: parent.width
                            columns: 5
                            columnSpacing: 10
                            rowSpacing: 8
                            Repeater {
                                id: ltcBgRepeater
                                model: bridge.ltcDraft.background
                                delegate: ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 3
                                    Label {
                                        text: tr("Канал ") + (index + 1)
                                        color: theme.textDim
                                        font.pixelSize: 10
                                    }
                                    HexColorField {
                                        Layout.fillWidth: true
                                        theme: pageRoot.theme
                                        value: modelData
                                        onEdited: (color) => bridge.setLtcBackground(index, color)
                                    }
                                }
                            }
                        }
                        MouseArea {
                            id: ltcBgBrush
                            anchors.fill: ltcBgGrid
                            visible: pageRoot.brushEnabled
                            enabled: pageRoot.brushEnabled && !bridge.busy
                            hoverEnabled: true
                            preventStealing: true
                            cursorShape: Qt.CrossCursor
                            property int lastPainted: -1
                            function paintAt(x, y) {
                                var idx = pageRoot.cellIndexAt(ltcBgRepeater, ltcBgBrush, x, y)
                                if (idx >= 0 && idx !== lastPainted) {
                                    lastPainted = idx
                                    bridge.setLtcBackground(idx, pageRoot.brushColor)
                                }
                            }
                            onPressed: (mouse) => {
                                lastPainted = -1
                                paintAt(mouse.x, mouse.y)
                            }
                            onPositionChanged: (mouse) => {
                                if (pressed) paintAt(mouse.x, mouse.y)
                            }
                            onReleased: lastPainted = -1
                            onCanceled: lastPainted = -1
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        Label {
                            text: tr("Яркость")
                            color: theme.textDim
                            font.pixelSize: 11
                            Layout.preferredWidth: 150
                        }
                        ControlSlider {
                            id: ltcAllBrightness
                            Layout.fillWidth: true
                            from: 0
                            to: 100
                            stepSize: 1
                            snapMode: Slider.SnapAlways
                            enabled: !bridge.busy
                            onMoved: {
                                if (Math.round(value) !== bridge.ltcDraft.maskPercent)
                                    bridge.setLtcBrightnessAll(Math.round(value))
                            }
                        }
                        Label {
                            Layout.preferredWidth: 42
                            horizontalAlignment: Text.AlignRight
                            text: bridge.ltcDraft.maskPercent + "%"
                            color: theme.textMain
                            font.pixelSize: 11
                        }
                    }
                    Binding {
                        target: ltcAllBrightness
                        property: "value"
                        value: bridge.ltcDraft.maskPercent
                        restoreMode: Binding.RestoreNone
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 16
                        ColumnLayout {
                            spacing: 3
                            Label { text: tr("Цвет точки"); color: theme.textDim; font.pixelSize: 10 }
                            HexColorField {
                                Layout.preferredWidth: 170
                                theme: pageRoot.theme
                                value: bridge.ltcDraft.dotColor
                                onEdited: (color) => bridge.setLtcDotColor(color)
                            }
                        }
                        ColumnLayout {
                            spacing: 3
                            Label { text: tr("Яркость точки, %"); color: theme.textDim; font.pixelSize: 10 }
                            NumField {
                                theme: pageRoot.theme
                                value: bridge.ltcDraft.dotBrightness
                                minimum: 0
                                maximum: 100
                                onEdited: bridge.setLtcDotBrightness(value)
                            }
                        }
                        Item { Layout.fillWidth: true }
                        ActionButton {
                            text: tr("Только поканальная статика")
                            enabled: !bridge.busy
                            onClicked: bridge.ltcStaticOnly()
                            background: Rectangle { radius: 8; color: "#26314a"; border.color: theme.border }
                            contentItem: Label {
                                text: parent.text; color: theme.textMain; font.pixelSize: 11
                                horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                leftPadding: 10; rightPadding: 10
                            }
                        }
                        ActionButton {
                            text: tr("Сброс LTCF")
                            enabled: !bridge.busy
                            onClicked: bridge.resetLtc()
                            background: Rectangle { radius: 8; color: "#1c2230"; border.color: theme.border }
                            contentItem: Label {
                                text: parent.text; color: theme.textDim; font.pixelSize: 11
                                horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                leftPadding: 10; rightPadding: 10
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        ActionButton {
                            text: pageRoot.ltcMaskExpanded
                                  ? tr("Свернуть маску каналов")
                                  : tr("Маска каналов 0–255")
                            enabled: !bridge.busy
                            onClicked: pageRoot.ltcMaskExpanded = !pageRoot.ltcMaskExpanded
                            background: Rectangle {
                                radius: 7
                                color: pageRoot.ltcMaskExpanded ? theme.accentSoft : "#1c2230"
                                border.color: pageRoot.ltcMaskExpanded ? theme.accent : theme.border
                            }
                            contentItem: Label {
                                text: parent.text
                                color: pageRoot.ltcMaskExpanded ? "#d6e8ff" : theme.textDim
                                font.pixelSize: 11
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                                leftPadding: 10
                                rightPadding: 10
                            }
                        }
                        Label {
                            Layout.fillWidth: true
                            text: tr("Ползунок выше задаёт яркость всех каналов сразу. Здесь можно задать точные значения по каналам.")
                            color: theme.textDim
                            font.pixelSize: 10
                            wrapMode: Text.WordWrap
                        }
                    }
                    GridLayout {
                        Layout.fillWidth: true
                        visible: pageRoot.ltcMaskExpanded
                        columns: 5
                        columnSpacing: 10
                        rowSpacing: 6
                        Repeater {
                            model: bridge.ltcDraft.mask
                            delegate: RowLayout {
                                spacing: 4
                                Label {
                                    text: "LED " + (index + 1)
                                    color: theme.textDim
                                    font.pixelSize: 10
                                    Layout.preferredWidth: 42
                                }
                                NumField {
                                    Layout.fillWidth: true
                                    theme: pageRoot.theme
                                    value: modelData
                                    minimum: 0
                                    maximum: 255
                                    onEdited: bridge.setLtcMask(index, value)
                                }
                            }
                        }
                    }
                }
            }

            // ============================================================
            // STEP 2: LTCF tilt
            // ============================================================
            Rectangle {
                Layout.fillWidth: true
                visible: bridge.advancedStep === 2
                implicitHeight: step2.implicitHeight + 34
                radius: 13
                color: theme.surface
                border.color: theme.border

                ColumnLayout {
                    id: step2
                    x: 18
                    y: 15
                    width: parent.width - 36
                    spacing: 12

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        Label {
                            text: tr("Наклон")
                            color: theme.textMain
                            font.pixelSize: 17
                            font.bold: true
                        }
                        Label {
                            text: bridge.ltcDraft.dirty ? tr("Не применено") : ""
                            color: theme.warnColor
                            font.pixelSize: 11
                            Layout.fillWidth: true
                            elide: Text.ElideRight
                        }
                        ActionButton {
                            text: tr("Применить")
                            enabled: bridge.canApplyLtc
                            onClicked: bridge.applyKind("ltc")
                            background: Rectangle { radius: 8; color: parent.enabled ? theme.accent : "#22344f" }
                            contentItem: Label {
                                text: parent.text; color: parent.enabled ? "#0b1624" : "#7f93ad"; font.bold: true
                                horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                leftPadding: 12; rightPadding: 12
                            }
                        }
                    }

                    GridLayout {
                        Layout.fillWidth: true
                        columns: 4
                        columnSpacing: 14
                        rowSpacing: 10

                        Label { text: tr("Ось наклона"); color: theme.textDim; font.pixelSize: 11 }
                        ComboBox {
                            Layout.preferredWidth: 180
                            model: bridge.ltcAxes
                            textRole: "label"
                            currentIndex: {
                                var v = bridge.ltcDraft.axis
                                for (var i = 0; i < bridge.ltcAxes.length; ++i)
                                    if (bridge.ltcAxes[i].key === v) return i
                                return 0
                            }
                            onActivated: bridge.setLtcScalar("axis", bridge.ltcAxes[currentIndex].key)
                        }
                        Label { text: tr("Направление"); color: theme.textDim; font.pixelSize: 11 }
                        ComboBox {
                            Layout.preferredWidth: 140
                            model: [{"key": -1, "label": "-1"}, {"key": 1, "label": "+1"}]
                            textRole: "label"
                            currentIndex: bridge.ltcDraft.direction < 0 ? 0 : 1
                            onActivated: bridge.setLtcScalar("direction", model[currentIndex].key)
                        }

                        Label { text: tr("Центр, отсчёты (4096 = 1g)"); color: theme.textDim; font.pixelSize: 11 }
                        NumField {
                            theme: pageRoot.theme
                            value: bridge.ltcDraft.centerCounts
                            minimum: -1000000
                            maximum: 1000000
                            onEdited: bridge.setLtcScalar("center_counts", value)
                        }
                        Label { text: tr("Диапазон, отсчёты"); color: theme.textDim; font.pixelSize: 11 }
                        NumField {
                            theme: pageRoot.theme
                            value: bridge.ltcDraft.rangeCounts
                            minimum: 1
                            maximum: 1000000
                            onEdited: bridge.setLtcScalar("range_counts", value)
                        }

                        Label { text: tr("Сглаживание, мс"); color: theme.textDim; font.pixelSize: 11 }
                        NumField {
                            theme: pageRoot.theme
                            value: bridge.ltcDraft.smoothingMs
                            minimum: 0
                            maximum: 100000
                            onEdited: bridge.setLtcScalar("smoothing_ms", value)
                        }
                        Label { text: tr("Интервал refresh, мс"); color: theme.textDim; font.pixelSize: 11 }
                        NumField {
                            theme: pageRoot.theme
                            value: bridge.ltcDraft.refreshMs
                            minimum: 1
                            maximum: 65535
                            onEdited: bridge.setLtcScalar("refresh_ms", value)
                        }

                        Label { text: tr("Ширина точки, Q8 (256 = 1 LED)"); color: theme.textDim; font.pixelSize: 11 }
                        NumField {
                            theme: pageRoot.theme
                            value: bridge.ltcDraft.widthQ8
                            minimum: 1
                            maximum: 65535
                            onEdited: bridge.setLtcScalar("width_q8", value)
                        }
                        Label { text: tr("Хвост, Q8"); color: theme.textDim; font.pixelSize: 11 }
                        NumField {
                            theme: pageRoot.theme
                            value: bridge.ltcDraft.tailQ8
                            minimum: 0
                            maximum: 65535
                            onEdited: bridge.setLtcScalar("tail_q8", value)
                        }
                    }

                    Label {
                        Layout.fillWidth: true
                        text: tr("Точка видна при яркости > 0 и маске канала > 0; в предпросмотре точка смешивается с фоном (alpha blend) и при 100% заменяет его, хвост симметричный. Режим заряда mode 4 рисует постоянный фон заряда под точкой.")
                        color: theme.textDim
                        font.pixelSize: 10
                        wrapMode: Text.WordWrap
                    }
                }
            }

            // ============================================================
            // STEP 3: LTCF charge
            // ============================================================
            Rectangle {
                Layout.fillWidth: true
                visible: bridge.advancedStep === 3
                implicitHeight: step3.implicitHeight + 34
                radius: 13
                color: theme.surface
                border.color: theme.border

                ColumnLayout {
                    id: step3
                    x: 18
                    y: 15
                    width: parent.width - 36
                    spacing: 12

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        Label {
                            text: tr("Заряд")
                            color: theme.textMain
                            font.pixelSize: 17
                            font.bold: true
                        }
                        Label {
                            text: bridge.ltcDraft.dirty ? tr("Не применено") : ""
                            color: theme.warnColor
                            font.pixelSize: 11
                            Layout.fillWidth: true
                            elide: Text.ElideRight
                        }
                        ActionButton {
                            text: tr("Применить")
                            enabled: bridge.canApplyLtc
                            onClicked: bridge.applyKind("ltc")
                            background: Rectangle { radius: 8; color: parent.enabled ? theme.accent : "#22344f" }
                            contentItem: Label {
                                text: parent.text; color: parent.enabled ? "#0b1624" : "#7f93ad"; font.bold: true
                                horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                leftPadding: 12; rightPadding: 12
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Label {
                            text: tr("Мини-пресет:")
                            color: theme.textDim
                            font.pixelSize: 10
                        }
                        ActionButton {
                            text: tr("Новый заряд · mode 4 / layout 2")
                            enabled: !bridge.busy
                            onClicked: bridge.applyLtcMiniPreset("new_charge")
                            background: Rectangle { radius: 7; color: "#26314a"; border.color: theme.border }
                            contentItem: Label {
                                text: parent.text; color: theme.textMain; font.pixelSize: 10
                                horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                leftPadding: 9; rightPadding: 9
                            }
                        }
                        ActionButton {
                            text: tr("края→центр (-1)")
                            enabled: !bridge.busy
                            onClicked: bridge.applyLtcMiniPreset("new_charge_reverse")
                            background: Rectangle { radius: 7; color: "#26314a"; border.color: theme.border }
                            contentItem: Label {
                                text: parent.text; color: theme.textMain; font.pixelSize: 10
                                horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                leftPadding: 9; rightPadding: 9
                            }
                        }
                        Item { Layout.fillWidth: true }
                    }
                    Label {
                        Layout.fillWidth: true
                        text: tr("Mode 4 — постоянный фон заряда даже на батарее под точкой (режимы 0–3 прежние). Layout 2 — от центра к краям попарно с половинным последним шагом; direction -1 заполняет от краёв к центру.")
                        color: theme.textDim
                        font.pixelSize: 10
                        wrapMode: Text.WordWrap
                    }

                    GridLayout {
                        Layout.fillWidth: true
                        columns: 4
                        columnSpacing: 14
                        rowSpacing: 10

                        Label { text: tr("Режим заряда"); color: theme.textDim; font.pixelSize: 11 }
                        ComboBox {
                            Layout.preferredWidth: 200
                            model: bridge.chargeModes
                            textRole: "label"
                            currentIndex: {
                                var v = bridge.ltcDraft.chargeMode
                                for (var i = 0; i < bridge.chargeModes.length; ++i)
                                    if (bridge.chargeModes[i].key === v) return i
                                return 0
                            }
                            onActivated: bridge.setLtcCharge("mode", bridge.chargeModes[currentIndex].key)
                        }
                        Label { text: tr("Вид заряда"); color: theme.textDim; font.pixelSize: 11 }
                        ComboBox {
                            Layout.preferredWidth: 200
                            model: bridge.chargeLayouts
                            textRole: "label"
                            currentIndex: {
                                var v = bridge.ltcDraft.chargeLayout
                                for (var i = 0; i < bridge.chargeLayouts.length; ++i)
                                    if (bridge.chargeLayouts[i].key === v) return i
                                return 0
                            }
                            onActivated: bridge.setLtcCharge("layout", bridge.chargeLayouts[currentIndex].key)
                        }

                        Label { text: tr("Длительность события, мс"); color: theme.textDim; font.pixelSize: 11 }
                        NumField {
                            theme: pageRoot.theme
                            value: bridge.ltcDraft.chargeEventDurationMs
                            minimum: 0
                            maximum: 600000
                            onEdited: bridge.setLtcCharge("event_duration_ms", value)
                        }
                        Label { text: tr("Яркость заряда, %"); color: theme.textDim; font.pixelSize: 11 }
                        NumField {
                            theme: pageRoot.theme
                            value: bridge.ltcDraft.chargeBrightness
                            minimum: 0
                            maximum: 100
                            onEdited: bridge.setLtcCharge("brightness", value)
                        }

                        Label { text: tr("Пустой заряд, мВ"); color: theme.textDim; font.pixelSize: 11 }
                        NumField {
                            theme: pageRoot.theme
                            value: bridge.ltcDraft.chargeEmptyMv
                            minimum: 0
                            maximum: 65535
                            onEdited: bridge.setLtcCharge("empty_mv", value)
                        }
                        Label { text: tr("Полный заряд, мВ"); color: theme.textDim; font.pixelSize: 11 }
                        NumField {
                            theme: pageRoot.theme
                            value: bridge.ltcDraft.chargeFullMv
                            minimum: 0
                            maximum: 65535
                            onEdited: bridge.setLtcCharge("full_mv", value)
                        }

                        Label { text: tr("Направление заполнения"); color: theme.textDim; font.pixelSize: 11 }
                        ComboBox {
                            Layout.preferredWidth: 140
                            model: [{"key": -1, "label": "-1"}, {"key": 1, "label": "+1"}]
                            textRole: "label"
                            currentIndex: bridge.ltcDraft.chargeDirection < 0 ? 0 : 1
                            onActivated: bridge.setLtcCharge("direction", model[currentIndex].key)
                        }
                        Label { text: tr("Число порогов (1–4)"); color: theme.textDim; font.pixelSize: 11 }
                        NumField {
                            theme: pageRoot.theme
                            value: bridge.ltcDraft.chargeBandCount
                            minimum: 1
                            maximum: 4
                            onEdited: bridge.setLtcCharge("band_count", value)
                        }
                    }

                    Label {
                        text: tr("Пороги и цвета заряда")
                        color: theme.textDim
                        font.pixelSize: 12
                    }
                    GridLayout {
                        Layout.fillWidth: true
                        columns: 2
                        columnSpacing: 14
                        rowSpacing: 8
                        Repeater {
                            model: bridge.ltcDraft.chargeBandCount
                            delegate: RowLayout {
                                spacing: 8
                                Label {
                                    text: tr("Порог ") + (index + 1)
                                    color: theme.textDim
                                    font.pixelSize: 10
                                    Layout.preferredWidth: 62
                                }
                                NumField {
                                    Layout.preferredWidth: 105
                                    theme: pageRoot.theme
                                    value: bridge.ltcDraft.chargeBandMv[index]
                                    minimum: 0
                                    maximum: 65535
                                    onEdited: bridge.setLtcBandMv(index, value)
                                }
                                HexColorField {
                                    Layout.fillWidth: true
                                    theme: pageRoot.theme
                                    value: bridge.ltcDraft.chargeBandColors[index]
                                    onEdited: (color) => bridge.setLtcBandColor(index, color)
                                }
                            }
                        }
                    }

                    CheckBox {
                        id: chargeBgCheck
                        text: tr("Свой фон незажжённых каналов")
                        checked: bridge.ltcDraft.chargeHasBackground
                        onToggled: bridge.setLtcChargeHasBackground(checked)
                        contentItem: Label {
                            text: chargeBgCheck.text
                            color: theme.textMain
                            font.pixelSize: 12
                            leftPadding: chargeBgCheck.indicator.width + 6
                        }
                    }

                    Label {
                        text: tr("Фон при заряде: 10 каналов")
                        color: theme.textDim
                        font.pixelSize: 12
                    }
                    Item {
                        Layout.fillWidth: true
                        implicitHeight: ltcChargeBgGrid.implicitHeight
                        GridLayout {
                            id: ltcChargeBgGrid
                            width: parent.width
                            columns: 5
                            columnSpacing: 10
                            rowSpacing: 8
                            Repeater {
                                id: ltcChargeBgRepeater
                                model: bridge.ltcDraft.chargeBackground
                                delegate: ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 3
                                    Label {
                                        text: tr("Канал ") + (index + 1)
                                        color: theme.textDim
                                        font.pixelSize: 10
                                    }
                                    HexColorField {
                                        Layout.fillWidth: true
                                        theme: pageRoot.theme
                                        value: modelData
                                        onEdited: (color) => bridge.setLtcChargeBackground(index, color)
                                    }
                                }
                            }
                        }
                        MouseArea {
                            id: ltcChargeBgBrush
                            anchors.fill: ltcChargeBgGrid
                            visible: pageRoot.brushEnabled
                            enabled: pageRoot.brushEnabled && !bridge.busy
                            hoverEnabled: true
                            preventStealing: true
                            cursorShape: Qt.CrossCursor
                            property int lastPainted: -1
                            function paintAt(x, y) {
                                var idx = pageRoot.cellIndexAt(
                                    ltcChargeBgRepeater, ltcChargeBgBrush, x, y)
                                if (idx >= 0 && idx !== lastPainted) {
                                    lastPainted = idx
                                    bridge.setLtcChargeBackground(idx, pageRoot.brushColor)
                                }
                            }
                            onPressed: (mouse) => {
                                lastPainted = -1
                                paintAt(mouse.x, mouse.y)
                            }
                            onPositionChanged: (mouse) => {
                                if (pressed) paintAt(mouse.x, mouse.y)
                            }
                            onReleased: lastPainted = -1
                            onCanceled: lastPainted = -1
                        }
                    }
                }
            }

            // ============================================================
            // STEP 4: LTRX reactions
            // ============================================================
            Rectangle {
                Layout.fillWidth: true
                visible: bridge.advancedStep === 4
                implicitHeight: step4.implicitHeight + 34
                radius: 13
                color: theme.surface
                border.color: theme.border

                ColumnLayout {
                    id: step4
                    x: 18
                    y: 15
                    width: parent.width - 36
                    spacing: 12

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        Label {
                            text: tr("Реакции на кнопки")
                            color: theme.textMain
                            font.pixelSize: 17
                            font.bold: true
                        }
                        Label {
                            text: bridge.ltrxDraft.dirty ? tr("Не применено") : ""
                            color: theme.warnColor
                            font.pixelSize: 11
                            Layout.fillWidth: true
                            elide: Text.ElideRight
                        }
                        ActionButton {
                            text: tr("Применить реакции")
                            enabled: bridge.canApplyLtrx
                            onClicked: bridge.applyKind("ltrx")
                            background: Rectangle { radius: 8; color: parent.enabled ? theme.accent : "#22344f" }
                            contentItem: Label {
                                text: parent.text; color: parent.enabled ? "#0b1624" : "#7f93ad"; font.bold: true
                                horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                leftPadding: 12; rightPadding: 12
                            }
                        }
                    }

                    Label {
                        Layout.fillWidth: true
                        visible: !bridge.kind9Available
                        text: tr("Считайте геймпад с поддержкой реакций, чтобы сохранить настройки.")
                        color: theme.warnColor
                        font.pixelSize: 11
                        wrapMode: Text.WordWrap
                    }
                    Label {
                        Layout.fillWidth: true
                        text: tr("Предпросмотр показывает выбранный слот. Для разных цветов LT и RT настройте два слота.")
                        color: theme.textDim
                        font.pixelSize: 12
                        wrapMode: Text.WordWrap
                    }

                    Flow {
                        Layout.fillWidth: true
                        spacing: 6
                        Repeater {
                            model: 8
                            delegate: ActionButton {
                                text: tr("Слот ") + (index + 1)
                                implicitHeight: 30
                                onClicked: bridge.previewReaction(index)
                                background: Rectangle {
                                    radius: 7
                                    color: pageRoot.reactionSlot === index ? theme.accentSoft : "#141a26"
                                    border.color: pageRoot.reactionSlot === index ? theme.accent
                                                  : (bridge.ltrxDraft.slots[index].active ? "#4f6089" : theme.border)
                                }
                                contentItem: Label {
                                    text: parent.text
                                    color: pageRoot.reactionSlot === index ? "#d6e8ff"
                                           : (bridge.ltrxDraft.slots[index].active ? theme.textMain : theme.textDim)
                                    font.pixelSize: 11
                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter
                                    leftPadding: 10
                                    rightPadding: 10
                                }
                            }
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: slotEditor.implicitHeight + 26
                        radius: 10
                        color: "#121722"
                        border.color: "#2a3347"

                        ColumnLayout {
                            id: slotEditor
                            x: 14
                            y: 12
                            width: parent.width - 28
                            spacing: 10

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 12
                                Label {
                                    text: tr("Слот ") + (pageRoot.reactionSlot + 1)
                                    color: theme.textMain
                                    font.pixelSize: 14
                                    font.bold: true
                                }
                                Label {
                                    text: bridge.ltrxDraft.slots[pageRoot.reactionSlot].active
                                          ? tr("активен") : tr("выключен")
                                    color: bridge.ltrxDraft.slots[pageRoot.reactionSlot].active
                                           ? theme.okColor : theme.textDim
                                    font.pixelSize: 10
                                }
                                Item { Layout.fillWidth: true }
                                ActionButton {
                                    text: tr("Пример A → вспышка")
                                    enabled: !bridge.busy
                                    onClicked: bridge.reactionExample(pageRoot.reactionSlot)
                                    background: Rectangle { radius: 7; color: "#26314a"; border.color: theme.border }
                                    contentItem: Label {
                                        text: parent.text; color: theme.textMain; font.pixelSize: 10
                                        horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                        leftPadding: 8; rightPadding: 8
                                    }
                                }
                                ActionButton {
                                    text: tr("Очистить слот")
                                    enabled: !bridge.busy
                                    onClicked: bridge.clearReactionSlot(pageRoot.reactionSlot)
                                    background: Rectangle { radius: 7; color: "#1c2230"; border.color: theme.border }
                                    contentItem: Label {
                                        text: parent.text; color: theme.textDim; font.pixelSize: 10
                                        horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                        leftPadding: 8; rightPadding: 8
                                    }
                                }
                            }

                            Label {
                                Layout.fillWidth: true
                                visible: {
                                    var k = bridge.ltrxDraft.slots[pageRoot.reactionSlot].kind
                                    return k === 5 || k === 6 || k === 7
                                }
                                text: {
                                    var slot = bridge.ltrxDraft.slots[pageRoot.reactionSlot]
                                    if (slot.kind === 5) return tr("Шкала заполняется от края к центру по мере нажатия.")
                                    if (slot.kind === 6) return tr("Сила нажатия определяет насыщенность цвета на своей половине.")
                                    if (slot.kind === 7) return tr("Заряд по кнопке использует общую палитру заряда. Цвета и назначение кнопки сохраняются отдельно.")
                                    return ""
                                }
                                color: theme.cyan
                                font.pixelSize: 10
                                wrapMode: Text.WordWrap
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 14
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 3
                                    Label { text: tr("Тип реакции"); color: theme.textDim; font.pixelSize: 10 }
                                    ComboBox {
                                        Layout.fillWidth: true
                                        model: bridge.reactionKinds
                                        textRole: "label"
                                        currentIndex: {
                                            var v = bridge.ltrxDraft.slots[pageRoot.reactionSlot].kind
                                            for (var i = 0; i < bridge.reactionKinds.length; ++i)
                                                if (bridge.reactionKinds[i].key === v) return i
                                            return 0
                                        }
                                        onActivated: bridge.setReactionKind(
                                            pageRoot.reactionSlot,
                                            bridge.reactionKinds[currentIndex].key)
                                    }
                                }
                                ColumnLayout {
                                    spacing: 3
                                    visible: !pageRoot.batterySlot && pageRoot.currentReaction.active
                                    Label { text: tr("Цвет"); color: theme.textDim; font.pixelSize: 11 }
                                    HexColorField {
                                        Layout.preferredWidth: 150
                                        theme: pageRoot.theme
                                        value: bridge.ltrxDraft.slots[pageRoot.reactionSlot].color
                                        onEdited: (color) => bridge.setReactionColor(pageRoot.reactionSlot, color)
                                    }
                                }
                                ColumnLayout {
                                    spacing: 3
                                    Label { text: tr("Яркость, %"); color: theme.textDim; font.pixelSize: 10 }
                                    NumField {
                                        theme: pageRoot.theme
                                        value: pageRoot.batterySlot ? bridge.ltcDraft.chargeBrightness : pageRoot.currentReaction.brightness
                                        minimum: 0
                                        maximum: 100
                                        onEdited: pageRoot.batterySlot ? bridge.setLtcCharge("brightness", value) : bridge.setReactionBrightness(pageRoot.reactionSlot, value)
                                    }
                                }
                                ColumnLayout {
                                    spacing: 3
                                    visible: !pageRoot.currentReaction.durationIgnored && pageRoot.currentReaction.active
                                    Label {
                                        text: bridge.ltrxDraft.slots[pageRoot.reactionSlot].durationIgnored
                                              ? tr("Длительность (игнор.)") : tr("Длительность, мс")
                                        color: theme.textDim
                                        font.pixelSize: 10
                                    }
                                    NumField {
                                        enabled: !bridge.ltrxDraft.slots[pageRoot.reactionSlot].durationIgnored
                                        theme: pageRoot.theme
                                        value: bridge.ltrxDraft.slots[pageRoot.reactionSlot].durationMs
                                        minimum: 0
                                        maximum: 65535
                                        onEdited: bridge.setReactionDuration(pageRoot.reactionSlot, value)
                                    }
                                }
                            }

                            ColumnLayout {
                                visible: pageRoot.batterySlot
                                Layout.fillWidth: true
                                spacing: 10
                                RowLayout {
                                    Layout.fillWidth: true
                                    Label { text: tr("Все уровни"); color: theme.textMain; font.pixelSize: 12 }
                                    HexColorField {
                                        theme: pageRoot.theme
                                        value: bridge.ltcDraft.chargeBandColors[bridge.ltcDraft.chargeBandCount - 1]
                                        onEdited: (color) => bridge.setBatteryColor(color)
                                    }
                                    ActionButton {
                                        text: tr("Красный → зелёный")
                                        enabled: !bridge.busy
                                        onClicked: bridge.resetBatteryPalette()
                                    }
                                    Item { Layout.fillWidth: true }
                                    ActionButton {
                                        text: tr("Сохранить LTCF")
                                        enabled: bridge.canApplyLtc
                                        onClicked: bridge.applyKind("ltc")
                                        implicitHeight: 34
                                        leftPadding: 12
                                        rightPadding: 12
                                        background: Rectangle { radius: 8; color: parent.enabled ? theme.accent : "#22344f" }
                                        contentItem: Label { text: parent.text; color: parent.enabled ? "#0b1624" : theme.textDim; font.bold: true; font.pixelSize: 12; verticalAlignment: Text.AlignVCenter }
                                    }
                                }
                                GridLayout {
                                    Layout.fillWidth: true
                                    columns: width < 820 ? 2 : bridge.ltcDraft.chargeBandCount
                                    columnSpacing: 14
                                    Repeater {
                                        model: bridge.ltcDraft.chargeBandCount
                                        delegate: ColumnLayout {
                                            Layout.fillWidth: true
                                            Label {
                                                text: index === 0 ? tr("Низкий заряд") : tr("От ") + bridge.ltcDraft.chargeBandMv[index] + tr(" мВ")
                                                color: theme.textDim
                                                font.pixelSize: 12
                                            }
                                            HexColorField {
                                                theme: pageRoot.theme
                                                Layout.fillWidth: true
                                                value: bridge.ltcDraft.chargeBandColors[index]
                                                onEdited: (color) => bridge.setLtcBandColor(index, color)
                                            }
                                        }
                                    }
                                }
                                Label {
                                    Layout.fillWidth: true
                                    wrapMode: Text.WordWrap
                                    text: tr("«Сохранить LTCF» запишет палитру и все изменения базовой подсветки. Пороги и направление меняются на вкладке «Заряд».")
                                    color: theme.textDim
                                    font.pixelSize: 11
                                }
                            }

                            Label {
                                text: tr("Кнопки для запуска эффекта")
                                color: theme.textDim
                                font.pixelSize: 11
                            }
                            GridLayout {
                                Layout.fillWidth: true
                                columns: pageRoot.currentReaction.analog ? 2 : width > 900 ? 7 : 4
                                columnSpacing: 6
                                rowSpacing: 6
                                Repeater {
                                    model: pageRoot.slotButtons()
                                    delegate: ActionButton {
                                        property bool activeBit: {
                                            var mask = bridge.ltrxDraft.slots[pageRoot.reactionSlot].buttonMask
                                            return (Math.floor(mask / Math.pow(2, modelData.bit)) % 2) === 1
                                        }
                                        Layout.fillWidth: true
                                        implicitHeight: 28
                                        text: modelData.bit >= 28 ? tr("Клавиша ") + modelData.name.slice(-1).toUpperCase()
                                              : modelData.bit === 25 ? "Mode / Turbo" : modelData.name.toUpperCase()
                                        onClicked: bridge.toggleReactionButton(pageRoot.reactionSlot, modelData.bit)
                                        background: Rectangle {
                                            radius: 6
                                            color: activeBit ? theme.accentSoft : "#182031"
                                            border.color: activeBit ? theme.accent : theme.border
                                        }
                                        contentItem: Label {
                                            text: parent.text
                                            color: activeBit ? "#d6e8ff" : theme.textDim
                                            font.pixelSize: 10
                                            horizontalAlignment: Text.AlignHCenter
                                            verticalAlignment: Text.AlignVCenter
                                        }
                                    }
                                }
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        Label {
                            visible: !pageRoot.currentReaction.analog
                            text: tr("W/A/S/D — дополнительные сигналы прошивки")
                            color: theme.textDim
                            font.pixelSize: 11
                        }
                        ActionButton {
                            visible: !pageRoot.currentReaction.analog
                            text: pageRoot.keyboardBits ? tr("Скрыть W/A/S/D") : tr("Показать W/A/S/D")
                            onClicked: pageRoot.keyboardBits = !pageRoot.keyboardBits
                        }
                        Item { Layout.fillWidth: true }
                        ActionButton {
                            text: tr("Сброс LTRX")
                            enabled: !bridge.busy
                            onClicked: bridge.resetLtrx()
                            background: Rectangle { radius: 7; color: "#1c2230"; border.color: theme.border }
                            contentItem: Label {
                                text: parent.text; color: theme.textDim; font.pixelSize: 10
                                horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                leftPadding: 9; rightPadding: 9
                            }
                        }
                    }
                }
            }

            // ============================================================
            // STEP 5: LANT 10x10 matrix
            // ============================================================
            Rectangle {
                Layout.fillWidth: true
                visible: bridge.advancedStep === 5
                implicitHeight: step5.implicitHeight + 34
                radius: 13
                color: theme.surface
                border.color: theme.border

                ColumnLayout {
                    id: step5
                    x: 18
                    y: 15
                    width: parent.width - 36
                    spacing: 12

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        Label {
                            text: tr("Кадры анимации")
                            color: theme.textMain
                            font.pixelSize: 17
                            font.bold: true
                        }
                        Label {
                            text: bridge.animationDraft.dirty ? tr("Не применено") : ""
                            color: theme.warnColor
                            font.pixelSize: 11
                            Layout.fillWidth: true
                            elide: Text.ElideRight
                        }
                        ActionButton {
                            text: tr("Применить")
                            enabled: bridge.canApplyAnimation
                            onClicked: bridge.applyKind("animation")
                            background: Rectangle { radius: 8; color: parent.enabled ? theme.accent : "#22344f" }
                            contentItem: Label {
                                text: parent.text; color: parent.enabled ? "#0b1624" : "#7f93ad"; font.bold: true
                                horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                leftPadding: 12; rightPadding: 12
                            }
                        }
                    }

                    Label {
                        Layout.fillWidth: true
                        visible: !bridge.kind10Available
                        text: tr("Текущая прошивка не подтвердила поддержку покадровой анимации. Кадры можно редактировать и сохранять локально.")
                        color: theme.warnColor
                        font.pixelSize: 11
                        wrapMode: Text.WordWrap
                    }
                    Label {
                        Layout.fillWidth: true
                        text: tr("Покадровая анимация — отдельный режим подсветки. Выберите кадр и канал в таблице; добавьте кадры для расширения анимации.")
                        color: theme.textDim
                        font.pixelSize: 10
                        wrapMode: Text.WordWrap
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 18
                        Layout.alignment: Qt.AlignLeft

                        FrameMatrix {
                            theme: pageRoot.theme
                            frames: bridge.animationDraft.frames
                            selectedFrame: bridge.animationDraft.frameIndex
                            selectedLed: bridge.animationDraft.ledIndex
                            brushEnabled: pageRoot.brushEnabled
                            onCellClicked: {
                                if (pageRoot.brushEnabled) {
                                    bridge.setAnimationColor(frame, led, pageRoot.brushColor)
                                } else {
                                    bridge.selectAnimationCell(frame, led)
                                }
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredWidth: 300
                            implicitHeight: cellEditor.implicitHeight + 24
                            radius: 10
                            color: "#121722"
                            border.color: "#2a3347"

                            ColumnLayout {
                                id: cellEditor
                                x: 14
                                y: 12
                                width: parent.width - 28
                                spacing: 9

                                Label {
                                    text: tr("Выбранная ячейка: кадр ")
                                          + (bridge.animationDraft.frameIndex + 1)
                                          + " · LED " + (bridge.animationDraft.ledIndex + 1)
                                    color: theme.textMain
                                    font.pixelSize: 12
                                    font.bold: true
                                }
                                HexColorField {
                                    Layout.fillWidth: true
                                    theme: pageRoot.theme
                                    value: bridge.animationDraft.selectedColor
                                    onEdited: (color) => bridge.setAnimationColor(
                                        bridge.animationDraft.frameIndex,
                                        bridge.animationDraft.ledIndex, color)
                                }
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 8
                                    ActionButton {
                                        text: tr("+ Кадр (копия)")
                                        enabled: !bridge.busy && bridge.animationDraft.frameCount < 10
                                        onClicked: bridge.addAnimationFrame()
                                        background: Rectangle { radius: 7; color: parent.enabled ? "#26314a" : "#1b2130"; border.color: theme.border }
                                        contentItem: Label {
                                            text: parent.text; color: parent.enabled ? theme.textMain : theme.textDim; font.pixelSize: 10
                                            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                            leftPadding: 8; rightPadding: 8
                                        }
                                    }
                                    ActionButton {
                                        text: tr("− Кадр")
                                        enabled: !bridge.busy && bridge.animationDraft.frameCount > 1
                                        onClicked: bridge.deleteAnimationFrame()
                                        background: Rectangle { radius: 7; color: parent.enabled ? "#26314a" : "#1b2130"; border.color: theme.border }
                                        contentItem: Label {
                                            text: parent.text; color: parent.enabled ? theme.textMain : theme.textDim; font.pixelSize: 10
                                            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                            leftPadding: 8; rightPadding: 8
                                        }
                                    }
                                }
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 8
                                    Label { text: tr("Интервал 1–255"); color: theme.textDim; font.pixelSize: 10 }
                                    NumField {
                                        Layout.preferredWidth: 88
                                        theme: pageRoot.theme
                                        value: bridge.animationDraft.interval
                                        minimum: 1
                                        maximum: 255
                                        onEdited: bridge.setAnimationInterval(value)
                                    }
                                }
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 8
                                    Label {
                                        Layout.fillWidth: true
                                        text: tr("Цвет заливки: ") + pageRoot.brushColor
                                        color: theme.textDim
                                        font.pixelSize: 10
                                        elide: Text.ElideRight
                                    }
                                    ActionButton {
                                        text: tr("Залить кадр")
                                        enabled: !bridge.busy
                                        onClicked: bridge.fillAnimationFrame(pageRoot.brushColor)
                                        background: Rectangle { radius: 7; color: "#26314a"; border.color: theme.border }
                                        contentItem: Label {
                                            text: parent.text; color: theme.textMain; font.pixelSize: 10
                                            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                            leftPadding: 8; rightPadding: 8
                                        }
                                    }
                                }
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        Label {
                            text: tr("Яркость")
                            color: theme.textDim
                            font.pixelSize: 11
                            Layout.preferredWidth: 150
                        }
                        ControlSlider {
                            id: animationAllBrightness
                            Layout.fillWidth: true
                            from: 0
                            to: 100
                            stepSize: 1
                            snapMode: Slider.SnapAlways
                            enabled: !bridge.busy
                            onMoved: {
                                if (Math.round(value) !== bridge.animationDraft.maskPercent)
                                    bridge.setAnimationBrightnessAll(Math.round(value))
                            }
                        }
                        Label {
                            Layout.preferredWidth: 42
                            horizontalAlignment: Text.AlignRight
                            text: bridge.animationDraft.maskPercent + "%"
                            color: theme.textMain
                            font.pixelSize: 11
                        }
                    }
                    Binding {
                        target: animationAllBrightness
                        property: "value"
                        value: bridge.animationDraft.maskPercent
                        restoreMode: Binding.RestoreNone
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        ActionButton {
                            text: pageRoot.animationMaskExpanded
                                  ? tr("Свернуть маску каналов LANT")
                                  : tr("Маска каналов LANT 0–255")
                            enabled: !bridge.busy
                            onClicked: pageRoot.animationMaskExpanded = !pageRoot.animationMaskExpanded
                            background: Rectangle {
                                radius: 7
                                color: pageRoot.animationMaskExpanded ? theme.accentSoft : "#1c2230"
                                border.color: pageRoot.animationMaskExpanded ? theme.accent : theme.border
                            }
                            contentItem: Label {
                                text: parent.text
                                color: pageRoot.animationMaskExpanded ? "#d6e8ff" : theme.textDim
                                font.pixelSize: 11
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                                leftPadding: 10
                                rightPadding: 10
                            }
                        }
                        Label {
                            Layout.fillWidth: true
                            text: tr("Ползунок выше задаёт яркость всех каналов сразу. Здесь можно задать точные значения по каналам.")
                            color: theme.textDim
                            font.pixelSize: 10
                            wrapMode: Text.WordWrap
                        }
                    }
                    GridLayout {
                        Layout.fillWidth: true
                        visible: pageRoot.animationMaskExpanded
                        columns: 5
                        columnSpacing: 10
                        rowSpacing: 6
                        Repeater {
                            model: bridge.animationDraft.mask
                            delegate: RowLayout {
                                spacing: 4
                                Label {
                                    text: "LED " + (index + 1)
                                    color: theme.textDim
                                    font.pixelSize: 10
                                    Layout.preferredWidth: 42
                                }
                                NumField {
                                    Layout.fillWidth: true
                                    theme: pageRoot.theme
                                    value: modelData
                                    minimum: 0
                                    maximum: 255
                                    onEdited: bridge.setAnimationMask(index, value)
                                }
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        Label {
                            text: tr("Кадров: ") + bridge.animationDraft.frameCount
                                  + tr(" / 10 · яркость и интервал кадров кодируются реальным AnimationConfig (329 байт)")
                            color: theme.textDim
                            font.pixelSize: 10
                        }
                        Item { Layout.fillWidth: true }
                        ActionButton {
                            text: tr("Сброс LANT")
                            enabled: !bridge.busy
                            onClicked: bridge.resetAnimation()
                            background: Rectangle { radius: 7; color: "#1c2230"; border.color: theme.border }
                            contentItem: Label {
                                text: parent.text; color: theme.textDim; font.pixelSize: 10
                                horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                leftPadding: 9; rightPadding: 9
                            }
                        }
                    }
                }
            }

            Item { Layout.preferredHeight: 16 }
        }
    }
}
