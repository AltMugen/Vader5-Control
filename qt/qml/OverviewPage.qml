import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: overview
    objectName: "overviewScroll"
    function tr(text) {
        if (typeof i18n !== "undefined" && i18n)
            return i18n.tr(text, (typeof bridge !== "undefined" && bridge && bridge.language) ? bridge.language : "ru")
        return text
    }
    property var theme
    clip: true
    contentWidth: availableWidth
    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

    function stateColor(state) {
        if (state === "available") return theme.okColor
        if (state === "absent" || state === "error" || state === "mismatch") return theme.badColor
        if (state === "disabled") return theme.warnColor
        return theme.textDim
    }

    function ownerColor(key) {
        if (key === "lght") return theme.cyan
        if (key === "ltcf") return theme.accent
        if (key === "lant") return theme.okColor
        return theme.warnColor
    }

    ColumnLayout {
        width: Math.max(0, overview.availableWidth - 48)
        x: 24
        y: 20
        spacing: 16

        Rectangle {
            Layout.fillWidth:true
            implicitHeight: hero.implicitHeight+40
            radius:16; color:theme.surface; border.color:theme.border
            GridLayout {
                id:hero
                x:20; y:20; width:parent.width-40
                columns:width>=610?2:1; columnSpacing:24; rowSpacing:16
                Rectangle {
                    Layout.fillWidth:true
                    Layout.preferredWidth:420
                    Layout.minimumWidth:240
                    Layout.preferredHeight:Math.max(240,Math.min(295,width*0.68))
                    radius:12; border.color:"#3a4b67"
                    gradient:Gradient { GradientStop{position:0;color:"#202d43"} GradientStop{position:1;color:"#151b26"} }
                    Column {
                        x:16; y:12; spacing:2
                        Label{text:"FLYDIGI";font.pixelSize:10;font.letterSpacing:2;color:theme.accent}
                        Label{text:"VADER 5 PRO";font.pixelSize:17;font.bold:true;color:theme.textMain}
                    }
                    ControllerDiagramSide {
                        theme:overview.theme; section:"front"
                        width:Math.min(parent.width-24,(parent.height-62)*640/420)
                        anchors.horizontalCenter:parent.horizontalCenter
                        anchors.bottom:parent.bottom; anchors.bottomMargin:12
                    }
                }
                ColumnLayout {
                    Layout.fillWidth:true;Layout.preferredWidth:320;Layout.minimumWidth:255
                    Layout.alignment:Qt.AlignTop; spacing:10
                    RowLayout {
                        Layout.fillWidth:true
                        Label{text:tr("Состояние устройства");font.pixelSize:19;font.bold:true;color:theme.textMain;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                        Label{text:"F5";color:theme.accent;font.pixelSize:12}
                    }
                    Rectangle{Layout.fillWidth:true;Layout.preferredHeight:1;color:theme.border}
                    Repeater {
                        model: [
                            [tr("Подключение"),bridge.snapshot.connection],
                            [tr("Заряд"),bridge.snapshot.battery],
                            [tr("Прошивка"),bridge.snapshot.firmware],
                            [tr("Приёмник"),bridge.snapshot.receiverFirmware]
                        ]
                        delegate:RowLayout{
                            Layout.fillWidth:true; spacing:10
                            Label{text:modelData[0];font.pixelSize:12;color:theme.textDim;Layout.fillWidth:true}
                            Label{text:bridge.hasSnapshot?modelData[1]||"—":"—";font.pixelSize:14;color:theme.textMain;Layout.maximumWidth:165;elide:Text.ElideRight}
                        }
                    }
                    Rectangle{Layout.fillWidth:true;Layout.preferredHeight:1;color:theme.border}
                    Label{
                        Layout.fillWidth:true;wrapMode:Text.WordWrap;color:theme.textDim;font.pixelSize:12
                        text:bridge.hasSnapshot ? tr("Профиль ") + bridge.snapshot.profile + " · " + (bridge.snapshotFresh ? tr("Обновлено в") : tr("Последний снимок")) + " " + bridge.snapshot.readTime : tr("Подключите геймпад и считайте настройки. Пресеты можно посмотреть без подключения.")
                    }
                    ActionButton{
                        objectName:"readDeviceButton";Layout.fillWidth:true;implicitHeight:40
                        text:bridge.reading?tr("Чтение…"):bridge.hasSnapshot?tr("Обновить данные"):tr("Считать с устройства")
                        enabled:!bridge.busy;onClicked:bridge.readDevice()
                        background:Rectangle{radius:9;color:!parent.enabled?"#7086a5":parent.hovered?"#a9c5ff":theme.accent;Behavior on color{ColorAnimation{duration:theme.reducedMotion?0:150}}}
                        contentItem:Label{text:parent.text;verticalAlignment:Text.AlignVCenter;horizontalAlignment:Text.AlignHCenter;color:"#111b30";font.pixelSize:14;font.bold:true}
                    }
                }
            }
        }
        Label { Layout.topMargin: 6; text: tr("Быстрый доступ"); font.pixelSize: 18; color: theme.textMain; font.bold: true }
        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            Repeater {
                model: [[1,tr("Подсветка"),tr("Цвета и анимация")],[4,tr("Тестер"),tr("Кнопки и датчики")],[2,tr("Прошивки"),tr("Проверка и обновление")]]
                ActionButton {
                    id: shortcut
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    implicitHeight: 108
                    padding: 16
                    Accessible.name: modelData[1]
                    onClicked: theme.navigate(modelData[0])
                    background: Rectangle {
                        radius: 13
                        color: shortcut.hovered ? theme.surfaceRaised : theme.surface
                        border.color: shortcut.hovered || shortcut.visualFocus ? theme.accent : theme.border
                    }
                    contentItem: Column {
                        spacing: 5
                        RowLayout {
                            width: parent.width
                            Image { source: "nav" + modelData[0] + ".svg"; Layout.preferredWidth: 22; Layout.preferredHeight: 22 }
                            Item { Layout.fillWidth: true }
                            Label { text: "→"; font.pixelSize: 18; color: theme.accent }
                        }
                        Label { text: modelData[1]; color: theme.textMain; font.pixelSize: 15; font.bold: true }
                        Label { text: modelData[2]; color: theme.textDim; font.pixelSize: 12 }
                    }
                }
            }
        }
        Label {
            objectName: "legacyMappingNotice"
            visible: !bridge.mappingState.visible
            Layout.fillWidth: true
            color: theme.textDim
            font.pixelSize: 12
            wrapMode: Text.WordWrap
            text: tr("Маппинги и макросы GPA6 недоступны на текущей прошивке.")
        }
        Gpa6Globals { theme: overview.theme; translator: overview.tr }
        Rectangle {
            visible: bridge.thirdParty.visible && !bridge.globalOptions.visible
            Layout.fillWidth: true
            implicitHeight: accessControl.implicitHeight + 24
            radius: 12
            color: theme.surface
            border.color: theme.border
            ColumnLayout {
                id: accessControl
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                anchors.margins: 16
                spacing: 5
                property bool requested: bridge.thirdParty.enabled
                Connections {
                    target: bridge
                    function onSnapshotChanged() {
                        accessControl.requested = bridge.thirdParty.enabled
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    CheckBox {
                        id: allowThirdParty
                        objectName: "allowThirdPartyCheckbox"
                        text: "Allow third party"
                        checked: accessControl.requested
                        enabled: bridge.thirdParty.writable && !bridge.busy
                        onToggled: accessControl.requested = checked
                        contentItem: Label {
                            text: allowThirdParty.text
                            color: theme.textMain
                            font.pixelSize: 13
                            leftPadding: allowThirdParty.indicator.width + 6
                            verticalAlignment: Text.AlignVCenter
                        }
                    }
                    Label {
                        text: bridge.thirdParty.supported
                              ? (bridge.thirdParty.enabled ? tr("Доступ разрешён") : tr("Доступ выключен"))
                              : "—"
                        color: theme.textDim
                        font.pixelSize: 11
                    }
                    Item { Layout.fillWidth: true }
                    ActionButton {
                        objectName: "applyThirdPartyButton"
                        text: tr("Применить")
                        enabled: bridge.thirdParty.writable && !bridge.busy
                                 && accessControl.requested !== bridge.thirdParty.enabled
                        onClicked: bridge.applyThirdParty(accessControl.requested)
                    }
                }
                Label {
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                    color: bridge.thirdParty.claimed ? theme.warnColor : theme.textDim
                    font.pixelSize: 11
                    text: !bridge.thirdParty.supported
                          ? tr("Сначала считайте актуальное состояние устройства.")
                          : bridge.thirdParty.claimed
                            ? tr("Управление занято внешней программой. Закройте её и обновите снимок.")
                            : bridge.thirdParty.legacy
                              ? tr("Настройка доступа сторонних программ. Изменение только по кнопке «Применить».")
                              : tr("Общая настройка всех профилей. Запрет отзывает управление внешних программ. Изменение только по кнопке «Применить».")
                }
            }
        }
        Rectangle {
            visible: Qt.platform.os === "linux"
            Layout.fillWidth: true
            implicitHeight: linuxRow.implicitHeight + 28
            radius: 12
            color: theme.surface
            border.color: theme.border
            RowLayout {
                id: linuxRow
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                anchors.margins: 16
                spacing: 10
                ColumnLayout {
                    Layout.fillWidth: true
                    Label {
                        text: tr("Режим Linux") + (bridge.linuxMode === "padctl" ? "  ·  Padctl"
                              : bridge.linuxMode === "native" ? "  ·  Steam Native"
                              : bridge.linuxMode === "off" ? tr("  ·  Службы выключены")
                              : bridge.linuxMode === "unknown" ? tr("  ·  Нет данных") : "")
                        font.pixelSize: 15
                        font.bold: true
                        color: theme.textMain
                    }
                    Label {
                        Layout.fillWidth: true
                        wrapMode: Text.WordWrap
                        font.pixelSize: 12
                        text: tr("Native для прямого доступа. Padctl для виртуального контроллера. Переключение откроет терминал.")
                        color: theme.textDim
                    }
                }
                Repeater {
                    model: [["", tr("Проверить")], ["native", "Steam Native"], ["padctl", "Padctl"]]
                    ActionButton {
                        enabled: !bridge.busy && (index === 0 || bridge.linuxMode !== modelData[0])
                        text: modelData[1]
                        implicitHeight: 34
                        leftPadding: 10
                        rightPadding: 10
                        background: Rectangle {
                            radius: 8
                            color: index && bridge.linuxMode === modelData[0] ? theme.accentSoft : theme.surfaceRaised
                            border.color: parent.hovered ? theme.accent : theme.border
                        }
                        contentItem: Label { text: parent.text; color: theme.textMain; font.pixelSize: 12; verticalAlignment: Text.AlignVCenter }
                        onClicked: index === 0 ? bridge.refreshLinuxMode() : bridge.launchLinuxMode(modelData[0])
                    }
                }
            }
        }
        Rectangle {
            objectName: "steamSdlFixCard"
            visible: (bridge.steamFix.linux || bridge.steamFix.windows) && bridge.steamFix.visible !== false
            Layout.fillWidth: true
            implicitHeight: steamFixRow.implicitHeight + 24
            radius: 12; color: theme.surface; border.color: theme.border
            ColumnLayout {
                id: steamFixRow
                anchors.left: parent.left; anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter; anchors.margins: 14
                spacing: 6
                Label { text: tr("Исправление Steam SDL"); font.pixelSize: 15; font.bold: true; color: theme.textMain }
                Label {
                    Layout.fillWidth: true; wrapMode: Text.WrapAnywhere
                    font.pixelSize: 11; color: theme.textDim
                    text: (bridge.steamFix.revision ? bridge.steamFix.revision + " · " : "")
                          + tr(bridge.steamFix.message || "Временное исправление для Steam Input.")
                          + (bridge.steamFix.activeRevision ? " · " + bridge.steamFix.activeRevision : "")
                          + (bridge.steamFix.channelVersion ? " · " + tr("Версия патча") + " " + bridge.steamFix.channelVersion : "")
                          + (bridge.steamFix.channelError ? " · " + tr("Не удалось проверить канал патчей.") : "")
                          + (bridge.steamFix.running ? " · " + tr("Закройте Steam для изменений.") : "")
                }
                Label {
                    visible: bridge.steamFix.windows && !!bridge.steamFix.detail
                    Layout.fillWidth: true; wrapMode: Text.WrapAnywhere
                    font.pixelSize: 10; color: theme.textDim
                    text: bridge.steamFix.detail || ""
                }
                RowLayout {
                    Layout.fillWidth: true; spacing: 8
                    ActionButton {
                        objectName: "steamSdlCheck"; text: tr("Проверить")
                        enabled: !bridge.busy && !bridge.steamFix.busy; onClicked: bridge.refreshSteamFix()
                        ToolTip.visible: hovered || visualFocus
                        ToolTip.text: tr(bridge.steamFix.windows ? "Временное исправление до обновления Steam от Valve. SDL заменяется с резервной копией." : "Временное исправление до обновления Steam от Valve. Системные файлы не изменяются.")
                    }
                    ActionButton {
                        objectName: "steamSdlInstall"; visible: bridge.steamFix.install === true
                        text: tr(bridge.steamFix.restore ? "Обновить фикс" : "Установить фикс")
                        enabled: !bridge.busy && !bridge.steamFix.busy && !bridge.steamFix.running; onClicked: bridge.applySteamFix("install")
                        ToolTip.visible: hovered || visualFocus
                        ToolTip.text: tr(bridge.steamFix.windows ? "Временное исправление до обновления Steam от Valve. SDL заменяется с резервной копией." : "Временное исправление до обновления Steam от Valve. Системные файлы не изменяются.")
                    }
                    ActionButton {
                        objectName: "steamSdlRestore"; visible: bridge.steamFix.restore === true
                        text: tr("Вернуть штатную SDL")
                        enabled: !bridge.busy && !bridge.steamFix.busy && !bridge.steamFix.running; onClicked: bridge.applySteamFix("restore")
                    }
                    Item { Layout.fillWidth: true }
                }
            }
        }
        ActionButton {
            id: details
            checkable: true
            Layout.fillWidth: true
            implicitHeight: 46
            leftPadding: 16
            rightPadding: 16
            text: tr("Диагностика устройства")
            background: Rectangle { color: details.hovered ? theme.surfaceRaised : theme.surface; radius: 10; border.color: theme.border }
            contentItem: RowLayout {
                Label { text: details.text; color: theme.textMain; font.pixelSize: 14; Layout.fillWidth: true }
                Label { text: details.checked ? "−" : "+"; font.pixelSize: 20; color: theme.accent }
            }
        }
        Rectangle {
            Layout.fillWidth: true
            visible: bridge.error.length > 0
            implicitHeight: overviewError.implicitHeight + 22
            radius: 10
            color: "#351c24"
            border.color: theme.badColor
            Label {
                id: overviewError
                x: 14
                y: 11
                width: parent.width - 28
                text: bridge.error
                color: "#ffd3d8"
                font.pixelSize: 12
                wrapMode: Text.WordWrap
            }
        }

        // Device snapshot + LSTA owner
        // ------------------------------------------------------------
        RowLayout {
            Layout.fillWidth: true
            visible: details.checked
            spacing: 14

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredWidth: 620
                implicitHeight: stateColumn.implicitHeight + 34
                radius: 14
                color: theme.surface
                border.color: theme.border

                ColumnLayout {
                    id: stateColumn
                    x: 18
                    y: 15
                    width: parent.width - 36
                    spacing: 10

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        Label {
                            text: tr("Снимок устройства")
                            color: theme.textMain
                            font.pixelSize: 18
                            font.bold: true
                        }
                        Label {
                            text: bridge.snapshot.hasSnapshot
                                  ? bridge.snapshot.dialect + tr(" · профиль ") + bridge.snapshot.profile
                                  : tr("ещё не читался")
                            color: theme.textDim
                            font.pixelSize: 12
                        }
                        Item { Layout.fillWidth: true }
                        Label {
                            text: bridge.snapshot.hasSnapshot
                                  ? tr("прочитано ") + bridge.snapshot.readTime : ""
                            color: theme.textDim
                            font.pixelSize: 11
                        }
                    }

                    GridLayout {
                        Layout.fillWidth: true
                        columns: 4
                        columnSpacing: 18
                        rowSpacing: 8

                        Label { text: tr("Подключение"); color: theme.textDim; font.pixelSize: 11 }
                        Label { text: bridge.snapshot.connection; color: theme.textMain; font.pixelSize: 13 }
                        Label { text: tr("Прошивка"); color: theme.textDim; font.pixelSize: 11 }
                        Label { text: bridge.snapshot.firmware; color: theme.textMain; font.pixelSize: 13 }

                        Label { text: tr("Приёмник"); color: theme.textDim; font.pixelSize: 11 }
                        Label { text: bridge.snapshot.receiverFirmware; color: theme.textMain; font.pixelSize: 13 }
                        Label { text: tr("Заряд"); color: theme.textDim; font.pixelSize: 11 }
                        Label { text: bridge.snapshot.battery; color: theme.textMain; font.pixelSize: 13 }

                        Label { text: "LGHT v2"; color: theme.textDim; font.pixelSize: 11 }
                        Label {
                            text: bridge.snapshot.hasConfig
                                  ? bridge.snapshot.effectLabel + " · " + bridge.snapshot.brightness
                                    + "% · " + bridge.snapshot.period
                                  : "—"
                            color: theme.textMain
                            font.pixelSize: 13
                        }
                        Label { text: tr("Доступ"); color: theme.textDim; font.pixelSize: 11 }
                        Label {
                            text: bridge.snapshot.access + " · " + bridge.snapshot.owner
                            color: theme.textMain
                            font.pixelSize: 13
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 14
                        Layout.topMargin: 2
                        CheckBox {
                            id: probeCheck
                            text: tr("Проверять расширенные эффекты при чтении")
                            checked: bridge.probeCustom
                            enabled: !bridge.busy
                            onToggled: bridge.setProbeCustom(checked)
                            contentItem: Label {
                                text: probeCheck.text
                                color: theme.textMain
                                font.pixelSize: 11
                                wrapMode: Text.WordWrap
                                leftPadding: probeCheck.indicator.width + 6
                                verticalAlignment: Text.AlignVCenter
                            }
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: ownerHint.implicitHeight + 16
                        radius: 8
                        color: "#141925"
                        border.color: "#293145"
                        Label {
                            id: ownerHint
                            x: 12
                            y: 9
                            width: parent.width - 24
                            text: bridge.snapshot.ownershipNote
                            color: "#d6e8ff"
                            font.pixelSize: 11
                            wrapMode: Text.WordWrap
                        }
                    }
                }
            }

            // LSTA owner card
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredWidth: 320
                implicitHeight: ownerColumn.implicitHeight + 34
                radius: 14
                color: theme.surface
                border.color: ownerColor(bridge.snapshot.lightingOwnerKey)
                border.width: 1.5

                ColumnLayout {
                    id: ownerColumn
                    x: 18
                    y: 15
                    width: parent.width - 36
                    spacing: 9

                    RowLayout {
                        Layout.fillWidth: true
                        Label {
                            text: tr("Владелец подсветки")
                            color: theme.textMain
                            font.pixelSize: 16
                            font.bold: true
                        }
                        Item { Layout.fillWidth: true }
                        Rectangle {
                            radius: 6
                            color: "#171c28"
                            border.color: ownerColor(bridge.snapshot.lightingOwnerKey)
                            implicitWidth: ownerKind.implicitWidth + 12
                            implicitHeight: 22
                            Label {
                                id: ownerKind
                                anchors.centerIn: parent
                                text: "LSTA · kind 11"
                                color: theme.textDim
                                font.pixelSize: 10
                            }
                        }
                    }

                    RowLayout {
                        spacing: 8
                        Rectangle {
                            width: 10; height: 10; radius: 5
                            color: ownerColor(bridge.snapshot.lightingOwnerKey)
                        }
                        Label {
                            text: bridge.snapshot.lightingOwner
                            color: ownerColor(bridge.snapshot.lightingOwnerKey)
                            font.pixelSize: 17
                            font.bold: true
                        }
                    }

                    RowLayout {
                        visible: bridge.snapshot.lstaAvailable
                        spacing: 6
                        Rectangle {
                            radius: 5
                            color: bridge.snapshot.lstaDirty ? "#3a2f18" : "#17302a"
                            border.color: bridge.snapshot.lstaDirty ? theme.warnColor : theme.okColor
                            implicitWidth: dirtyLabel.implicitWidth + 12
                            implicitHeight: 22
                            Label {
                                id: dirtyLabel
                                anchors.centerIn: parent
                                text: bridge.snapshot.lstaDirty ? "dirty: 1" : "dirty: 0"
                                color: bridge.snapshot.lstaDirty ? theme.warnColor : theme.okColor
                                font.pixelSize: 10
                                font.bold: true
                            }
                        }
                        Rectangle {
                            radius: 5
                            color: bridge.snapshot.lstaSaveError ? "#3a1e26" : "#1c2230"
                            border.color: bridge.snapshot.lstaSaveError ? theme.badColor : theme.border
                            implicitWidth: saveErrLabel.implicitWidth + 12
                            implicitHeight: 22
                            Label {
                                id: saveErrLabel
                                anchors.centerIn: parent
                                text: bridge.snapshot.lstaSaveError ? tr("ошибка сохранения") : (bridge.snapshot.lstaExtensions ? tr("Расширенные эффекты") : tr("Базовые эффекты"))
                                color: bridge.snapshot.lstaSaveError ? theme.badColor : theme.textDim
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
                        text: tr("kind 9 (LTRX) активирует LTCF. kind 10 (LANT) — отдельный режим.")
                        color: "#a9b7cf"
                        font.pixelSize: 11
                        wrapMode: Text.WordWrap
                    }
                }
            }
        }

        // ------------------------------------------------------------
        // A3 kinds
        // ------------------------------------------------------------
        RowLayout {
            Layout.fillWidth: true
            visible: details.checked
            Layout.topMargin: 2
            Label {
                text: tr("Возможности A3")
                color: theme.textMain
                font.pixelSize: 18
                font.bold: true
            }
            Label {
                text: "kind 4 / 5 / 8 / 9 / 10 / 11"
                color: theme.accent
                font.pixelSize: 12
                font.bold: true
            }
            Item { Layout.fillWidth: true }
            Label {
                text: tr("Только чтение; запись — по явной кнопке «Применить»")
                color: theme.textDim
                font.pixelSize: 11
            }
        }

        Repeater {
            model: details.checked ? bridge.capabilities : []
            delegate: Rectangle {
                Layout.fillWidth: true
                implicitHeight: capColumn.implicitHeight + 24
                radius: 11
                color: theme.surface
                border.color: overview.stateColor(modelData.state)
                border.width: 1

                ColumnLayout {
                    id: capColumn
                    x: 14
                    y: 11
                    width: parent.width - 28
                    spacing: 5

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 9
                        Rectangle {
                            radius: 6
                            color: "#242b3d"
                            implicitWidth: kindBadge.implicitWidth + 14
                            implicitHeight: 23
                            Label {
                                id: kindBadge
                                anchors.centerIn: parent
                                text: "kind " + modelData.kind
                                color: "#d6e8ff"
                                font.pixelSize: 11
                                font.bold: true
                            }
                        }
                        Label {
                            text: modelData.title
                            color: theme.textMain
                            font.pixelSize: 13
                            font.bold: true
                        }
                        Item { Layout.fillWidth: true }
                        Label {
                            text: tr("ожидается ") + modelData.expected
                            color: theme.textDim
                            font.pixelSize: 11
                        }
                        Rectangle {
                            radius: 6
                            color: "#171c28"
                            border.color: overview.stateColor(modelData.state)
                            implicitWidth: stateText.implicitWidth + 14
                            implicitHeight: 23
                            Label {
                                id: stateText
                                anchors.centerIn: parent
                                text: modelData.stateLabel
                                color: overview.stateColor(modelData.state)
                                font.pixelSize: 11
                                font.bold: true
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 20
                        Label { text: "status " + modelData.status; color: theme.textDim; font.pixelSize: 11 }
                        Label { text: "slot " + modelData.slot; color: theme.textDim; font.pixelSize: 11 }
                        Label { text: modelData.length + tr(" байт"); color: theme.textMain; font.pixelSize: 11 }
                        Label { text: "CRC32 " + modelData.crc; color: theme.textDim; font.pixelSize: 11 }
                    }

                    Label {
                        Layout.fillWidth: true
                        text: modelData.detail.length > 0 ? modelData.detail : modelData.note
                        color: modelData.detail.length > 0
                               ? overview.stateColor(modelData.state) : theme.textDim
                        font.pixelSize: 11
                        wrapMode: Text.WordWrap
                    }
                    Label {
                        Layout.fillWidth: true
                        visible: modelData.detail.length > 0
                        text: modelData.note
                        color: theme.textDim
                        font.pixelSize: 10
                        wrapMode: Text.WordWrap
                    }
                }
            }
        }

        Item { Layout.preferredHeight: 16 }
    }
}
