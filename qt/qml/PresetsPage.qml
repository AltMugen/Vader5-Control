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
    property int selectedChannel: 0
    property bool libraryExpanded: false
    readonly property bool wideStudio: width >= 940
    readonly property bool channelEditable: (bridge.draft.selectedKind === "ltc" ||
        bridge.draft.selectedKind === "animation" ||
        (bridge.draft.selectedKind === "standard" && (bridge.draft.effect === "per_led" || bridge.draft.effect === "frames")))
    readonly property string channelColor: {
        let n=selectedChannel
        if(bridge.draft.selectedKind==="ltc")return bridge.ltcDraft.background[n]||"#000000"
        if(bridge.draft.selectedKind==="animation")return (bridge.animationDraft.frames[bridge.animationDraft.frameIndex]||[])[n]||"#000000"
        if(channelEditable)return (bridge.draft.frames[bridge.draft.frameIndex]||[])[n]||"#000000"
        return bridge.previewColors[n]||"#000000"
    }
    function editChannel(color) {
        if (!channelEditable || bridge.busy) return
        if(bridge.draft.selectedKind==="ltc")bridge.setLtcBackground(selectedChannel,color)
        else if(bridge.draft.selectedKind==="animation")bridge.setAnimationColor(bridge.animationDraft.frameIndex,selectedChannel,color)
        else bridge.setFrameColor(bridge.draft.frameIndex,selectedChannel,color)
    }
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
            width: Math.max(0, Math.min(1400,scroll.availableWidth - 48))
            x: Math.max(24,(scroll.availableWidth-width)/2)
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
                border.color: theme.border
                border.width: 1

                GridLayout {
                    id: heroRow
                    columns:pageRoot.wideStudio?3:2
                    columnSpacing:14
                    rowSpacing:14
                    x: 18
                    y: 16
                    width: parent.width - 36
                    Rectangle {
                        visible:pageRoot.wideStudio
                        Layout.preferredWidth:205
                        Layout.minimumWidth:180
                        Layout.maximumWidth:220
                        Layout.fillHeight:true
                        implicitHeight:440
                        radius:11;color:"#121722";border.color:theme.border
                        ColumnLayout {
                            anchors.fill:parent;anchors.margins:12;spacing:9
                            Label{text:tr("Эффекты");font.pixelSize:15;font.bold:true;color:theme.textMain}
                            ComboBox{
                                id:railCategory
                                Layout.fillWidth:true
                                model:[tr("Все"),tr("Штатные"),tr("Локальные"),tr("Расширенные")]
                                currentIndex:Math.max(0,["all","stock","local","ours"].indexOf(pageRoot.tileFilter))
                                onActivated:{
                                    pageRoot.tileFilter=["all","stock","local","ours"][currentIndex]
                                    if(pageRoot.tileFilter==="local")pageRoot.libraryExpanded=true
                                }
                            }
                            ListView {
                                id:effectRail
                                objectName:"lightingEffectRail"
                                Layout.fillWidth:true;Layout.fillHeight:true
                                clip:true;spacing:4
                                model:pageRoot.displayedTiles
                                ScrollBar.vertical:ScrollBar{policy:ScrollBar.AsNeeded}
                                delegate:ActionButton {
                                    id:effect
                                    required property var modelData
                                    width:effectRail.width-6;implicitHeight:36
                                    enabled:!bridge.busy
                                    text:modelData.title
                                    onClicked:bridge.selectMode(modelData.mode_id)
                                    background:Rectangle{
                                        radius:7
                                        color:effect.modelData.selected?theme.accentSoft:effect.hovered?theme.surfaceRaised:"transparent"
                                        border.color:effect.modelData.selected?theme.accent:"transparent"
                                    }
                                    contentItem:RowLayout{
                                        spacing:8
                                        Rectangle{Layout.preferredWidth:9;Layout.preferredHeight:9;radius:5;color:effect.modelData.swatch[0]||theme.accent}
                                        Label{text:effect.text;Layout.fillWidth:true;elide:Text.ElideRight;font.pixelSize:12;color:effect.modelData.selected?theme.accent:theme.textDim}
                                    }
                                    ToolTip.visible:hovered
                                    ToolTip.text:modelData.subtitle
                                }
                            }
                            Label{Layout.fillWidth:true;text:tr("Библиотека пресетов");font.pixelSize:11;color:theme.textDim;wrapMode:Text.WordWrap}
                        }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.preferredWidth: 520
                        Layout.minimumWidth: 230
                        Layout.alignment:Qt.AlignTop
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

                        Rectangle {
                            Layout.fillWidth:true
                            Layout.preferredHeight:Math.max(160,Math.min(280,width*0.68))
                            color:"#151d28";radius:10;border.color:theme.border
                            gradient:Gradient{GradientStop{position:0;color:"#202d43"}GradientStop{position:1;color:"#151b26"}}
                            ControllerDiagramSide {
                                theme:pageRoot.theme;section:"front"
                                width:Math.min(parent.width-24,(parent.height-24)*640/420,400)
                                anchors.centerIn:parent
                            }
                        }
                        RowLayout{
                            Layout.fillWidth:true
                            Label{text:tr("Каналы RGB");font.pixelSize:11;color:theme.textDim;font.bold:true}
                            Item{Layout.fillWidth:true}
                            Label{text:tr("Канал ")+(pageRoot.selectedChannel+1);font.pixelSize:11;color:theme.accent}
                        }
                        PreviewBar {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 46
                            theme: pageRoot.theme
                            colors: bridge.previewColors
                            selectedIndex:pageRoot.selectedChannel
                            selectable:true
                            onChannelSelected:(index)=>pageRoot.selectedChannel=index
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
                        Layout.preferredWidth: 310
                        Layout.minimumWidth:270
                        Layout.maximumWidth:360
                        Layout.alignment:Qt.AlignTop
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

                            Rectangle{
                                Layout.fillWidth:true
                                implicitHeight:channelInspector.implicitHeight+18
                                radius:8;color:theme.surface;border.color:theme.border
                                ColumnLayout{
                                    id:channelInspector;x:9;y:9;width:parent.width-18;spacing:6
                                    RowLayout{
                                        Layout.fillWidth:true
                                        Label{text:tr("Канал ")+(pageRoot.selectedChannel+1);font.pixelSize:12;font.bold:true;color:theme.textMain;Layout.fillWidth:true}
                                        Label{text:pageRoot.channelEditable?tr("Черновик"):tr("Предпросмотр");font.pixelSize:10;color:theme.textDim}
                                    }
                                    Rectangle{
                                        Layout.fillWidth:true;Layout.preferredHeight:52;radius:6;color:pageRoot.channelColor;border.color:theme.border
                                    }
                                    HexColorField{
                                        objectName:"lightingChannelColor"
                                        visible:pageRoot.channelEditable
                                        Layout.fillWidth:true;theme:pageRoot.theme
                                        enabled:!bridge.busy;value:pageRoot.channelColor
                                        onEdited:(color)=>pageRoot.editChannel(color)
                                    }
                                    Label{
                                        Layout.fillWidth:true;wrapMode:Text.WordWrap;font.pixelSize:10;color:theme.textDim
                                        text:pageRoot.channelEditable?(bridge.draft.selectedKind==="ltc"?tr("Цвет фона выбранного канала."):tr("Цвет канала текущего кадра.")):tr("Каналы этого эффекта связаны. Цвет меняется параметрами эффекта.")
                                    }
                                }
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
                                Item { width: 2; height: 24 }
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
                ActionButton{
                    visible:pageRoot.wideStudio
                    text:pageRoot.libraryExpanded?tr("Свернуть"):tr("Развернуть")
                    onClicked:pageRoot.libraryExpanded=!pageRoot.libraryExpanded
                }
            }

            Flow {
                visible:!pageRoot.wideStudio||pageRoot.libraryExpanded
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
                visible: pageRoot.tileFilter === "local" && (!pageRoot.wideStudio||pageRoot.libraryExpanded)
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
                visible:!pageRoot.wideStudio||pageRoot.libraryExpanded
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
                visible: pageRoot.displayedTiles.length === 0 && (!pageRoot.wideStudio||pageRoot.libraryExpanded)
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
