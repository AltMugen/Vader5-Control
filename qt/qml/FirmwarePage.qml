import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

Item {
    id: firmwarePage
    function tr(text) {
        if (typeof i18n !== "undefined" && i18n)
            return i18n.tr(text, (typeof bridge !== "undefined" && bridge && bridge.language) ? bridge.language : "ru")
        return text
    }
    required property var firmware
    property var theme: null
    readonly property bool catalogAvailable: typeof firmwareCatalogController !== "undefined" && firmwareCatalogController !== null
    readonly property bool planLocked: firmware.busy || firmware.externalPending || !!(firmware.nativePlan || ({})).selectionLocked
    readonly property bool catalogBusy: catalogAvailable && firmwareCatalogController.busy
    // Legacy is always accessible, including packages omitting the optional catalog.
    property int firmwareTab: firmware.linksOnly ? 2 : (typeof startupFirmwareMode!=="undefined"&&startupFirmwareMode==="manual") ? 1 : catalogAvailable ? 0 : 1
    property bool backupView: typeof startupFirmwareMode!=="undefined"&&startupFirmwareMode==="backup"
    readonly property bool manualExpanded: firmwareTab === 2 && !backupView

    readonly property color cSurface: theme && theme.surface !== undefined ? theme.surface : "#1b1e26"
    readonly property color cSurfaceRaised: theme && theme.surfaceRaised !== undefined ? theme.surfaceRaised : "#222734"
    readonly property color cBorder: theme && theme.border !== undefined ? theme.border : "#303749"
    readonly property color cTextMain: theme && theme.textMain !== undefined ? theme.textMain : "#e8ecf5"
    readonly property color cTextDim: theme && theme.textDim !== undefined ? theme.textDim : "#9aa4b8"
    readonly property color cAccent: theme && theme.accent !== undefined ? theme.accent : "#4a9eff"
    readonly property color cAccentSoft: theme && theme.accentSoft !== undefined ? theme.accentSoft : "#1a2c4a"
    readonly property color cOk: theme && theme.okColor !== undefined ? theme.okColor : "#53c99a"
    readonly property color cWarn: theme && theme.warnColor !== undefined ? theme.warnColor : "#e0b25d"
    readonly property color cBad: theme && theme.badColor !== undefined ? theme.badColor : "#f08b8b"

    function kindColor(kind) {
        if (kind === "ok") return cOk
        if (kind === "error") return cBad
        if (kind === "warn") return cWarn
        if (kind === "flash") return cBad
        if (kind === "action") return cAccent
        return cTextDim
    }

    function targetHint(target) {
        if (target === "main") {
            return tr("main — MH2113 Main внутри геймпада. Подключите только геймпад кабелем, приёмник отключите. ") +
                   tr("Для перехода на 7.2 сначала проверьте совместимость SI и RF нативным планом. На Linux команда запускается через sudo в терминале.")
        }
        if (target === "rf") {
            return tr("rf — Telink B80 радио внутри геймпада. Подключите только геймпад кабелем, приёмник отключите.")
        }
        return tr("dongle — Telink B80 USB-приёмник. Оставьте только приёмник; геймпад должен быть включён и спарен по 2.4 GHz.")
    }

    function buttonBackground(enabled, highlighted) {
        if (!enabled) return "#2a2e3a"
        return highlighted ? cAccent : cSurfaceRaised
    }

    FileDialog {
        id: binaryDialog
        title: tr("Выбрать доверенный локальный бинарник flydigi-vader-5-pro-flasher")
        nameFilters: ["flydigi-vader-5-pro-flasher*", tr("Исполняемые файлы (*.exe)"), tr("Все файлы (*)")]
        onAccepted: firmware.setBinary(firmware.localPath(selectedFile.toString()))
    }

    FileDialog {
        id: imageDialog
        title: tr("Выбрать локальный образ прошивки .bin")
        nameFilters: [tr("Образы прошивки (*.bin)"), tr("Все файлы (*)")]
        onAccepted: firmware.setImage(firmware.localPath(selectedFile.toString()))
    }

    Dialog {
        id: flashDialog
        title: tr("Подтверждение запуска реальной прошивки")
        modal: true
        closePolicy: Popup.CloseOnEscape
        anchors.centerIn: Overlay.overlay
        width: Math.min(640, firmwarePage.width - 48)
        contentItem: ColumnLayout {
            spacing: 10
            Label {
                Layout.fillWidth: true
                text: tr("Откроется видимый терминал с командой flydigi-vader-5-pro-flasher flash.")
                color: firmwarePage.cTextMain
                font.pixelSize: 14
                font.bold: true
                wrapMode: Text.WordWrap
            }
            Label {
                Layout.fillWidth: true
                text: tr("Прошивка экспериментальная. Неудачная или прерванная запись может сделать устройство неработоспособным; восстановление после сбоя не поддерживается. Закройте Steam, игры, Flydigi Space Station и Padctl, не отключайте питание и USB.")
                color: firmwarePage.cBad
                font.pixelSize: 12
                wrapMode: Text.WordWrap
            }
            Label {
                Layout.fillWidth: true
                text: tr("Цель: ") + firmware.target +
                      tr("\nБинарник: ") + firmware.binaryPath +
                      tr("\nОбраз: ") + firmware.imagePath +
                      tr("\nSHA-256 образа: ") + firmware.imageSha256
                color: firmwarePage.cTextDim
                font.pixelSize: 12
                wrapMode: Text.WrapAnywhere
            }
            Label {
                Layout.fillWidth: true
                text: tr("Приложение не вводит подтверждение за вас и не пишет прошивку в фоне. В терминале CLI сам проверит устройство и попросит ввести родную фразу подтверждения. На Linux для main sudo запросит пароль в терминале. Не закрывайте терминал после подтверждения записи.")
                color: firmwarePage.cTextDim
                font.pixelSize: 12
                wrapMode: Text.WordWrap
            }
            CheckBox {
                id: flashAck
                text: tr("Я понимаю риск и хочу открыть терминал для подтверждения")
                contentItem: Label {
                    text: flashAck.text
                    color: firmwarePage.cTextMain
                    font.pixelSize: 12
                    wrapMode: Text.WordWrap
                    leftPadding: flashAck.indicator.width + 6
                    verticalAlignment: Text.AlignVCenter
                }
            }
        }
        footer: RowLayout {
            spacing: 10
            Item { Layout.fillWidth: true }
            ActionButton {
                text: tr("Отмена")
                onClicked: flashDialog.close()
                background: Rectangle {
                    radius: 8
                    color: firmwarePage.cSurfaceRaised
                    border.color: firmwarePage.cBorder
                }
                contentItem: Label {
                    text: parent.text
                    color: firmwarePage.cTextMain
                    font.pixelSize: 13
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    leftPadding: 14
                    rightPadding: 14
                }
            }
            ActionButton {
                text: tr("Открыть терминал")
                enabled: flashAck.checked && firmware.canFlash
                onClicked: {
                    flashDialog.close()
                    firmware.startFlash()
                }
                background: Rectangle {
                    radius: 8
                    color: parent.enabled ? firmwarePage.cBad : "#39303a"
                }
                contentItem: Label {
                    text: parent.text
                    color: parent.enabled ? "#1c1214" : "#8f878a"
                    font.bold: true
                    font.pixelSize: 13
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    leftPadding: 14
                    rightPadding: 14
                }
            }
        }
    }

    ScrollView {
        id: scroll
        objectName: "firmwareScroll"
        anchors.fill: parent
        clip: true
        contentWidth: availableWidth
        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

        ColumnLayout {
            width: Math.max(0, scroll.availableWidth - 48)
            x: 24
            y: 20
            spacing: 16

            Rectangle {
                Layout.fillWidth: true
                implicitHeight: setupHeader.implicitHeight + 20
                radius: 12; color: firmwarePage.cSurface; border.color: firmwarePage.cBorder
                ColumnLayout {
                    id: setupHeader; anchors.left:parent.left; anchors.right:parent.right; anchors.margins:10; y:10; spacing:8
                    Label { text:tr("Обновление прошивки");color:firmwarePage.cTextMain;font.bold:true;font.pixelSize:21 }
                    Label { Layout.fillWidth:true;wrapMode:Text.WordWrap;color:firmwarePage.cTextDim;text:tr("Выберите способ обновления. Перед каждой записью нужно отдельное подтверждение; не отключайте USB и питание.") }
                    TabBar {
                        enabled:!firmwarePage.backupView
                        id: firmwareTabs;objectName:"firmwareTabs";Layout.fillWidth:true;currentIndex:firmwarePage.firmwareTab
                        onCurrentIndexChanged: if (currentIndex>=0 && (!firmwarePage.planLocked && !firmwarePage.catalogBusy || currentIndex===firmwarePage.firmwareTab)) { firmwarePage.firmwareTab=currentIndex; scroll.contentItem.contentY=0 }
                        TabButton { objectName:"automaticFirmwareTab";text:tr("Автоматическая");enabled:firmwarePage.catalogAvailable&&!firmware.linksOnly&&!firmwarePage.planLocked&&!firmwarePage.catalogBusy; background:Rectangle{color:parent.checked?firmwarePage.cAccentSoft:firmwarePage.cSurfaceRaised;border.color:parent.checked?firmwarePage.cAccent:firmwarePage.cBorder;radius:7} contentItem:Label{text:parent.text;color:parent.enabled?firmwarePage.cTextMain:firmwarePage.cTextDim;horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter} }
                        TabButton { objectName:"manualFirmwareTab";text:tr("Ручная установка");enabled:!firmware.linksOnly&&!firmwarePage.planLocked&&!firmwarePage.catalogBusy;background:Rectangle{color:parent.checked?firmwarePage.cAccentSoft:firmwarePage.cSurfaceRaised;border.color:parent.checked?firmwarePage.cAccent:firmwarePage.cBorder;radius:7} contentItem:Label{text:parent.text;color:parent.enabled?firmwarePage.cTextMain:firmwarePage.cTextDim;horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter} }
                        TabButton { objectName:"legacyFirmwareTab";text:tr("Старый режим");enabled:!firmwarePage.planLocked&&!firmwarePage.catalogBusy;background:Rectangle{color:parent.checked?firmwarePage.cAccentSoft:firmwarePage.cSurfaceRaised;border.color:parent.checked?firmwarePage.cAccent:firmwarePage.cBorder;radius:7} contentItem:Label{text:parent.text;color:parent.enabled?firmwarePage.cTextMain:firmwarePage.cTextDim;horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter} }
                    }
                    RowLayout {
                        Layout.fillWidth:true
                        Item { Layout.fillWidth:true }
                        ActionButton {
                            objectName:"siBackupAction"
                            implicitHeight:34;leftPadding:12;rightPadding:12
                            background:Rectangle { radius:8;color:parent.hovered?firmwarePage.cAccentSoft:firmwarePage.cSurfaceRaised;border.color:firmwarePage.cBorder }
                            contentItem:Label { text:parent.text;color:parent.enabled?firmwarePage.cTextMain:firmwarePage.cTextDim;horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter }
                            text: firmwarePage.backupView ? tr("Вернуться к установке") : tr("Резервная копия SI")
                            enabled: !firmware.linksOnly && !firmwarePage.planLocked && !firmwarePage.catalogBusy
                            onClicked: { firmwarePage.backupView=!firmwarePage.backupView; scroll.contentItem.contentY=0 }
                        }
                    }
                }
            }
            Rectangle {
                visible: firmware.externalPending || (firmware.busy && String(firmware.operation).indexOf("native-")===0)
                Layout.fillWidth: true
                implicitHeight: terminalLockInfo.implicitHeight + 24
                radius: 10
                color: "#352d1b"
                border.color: firmwarePage.cWarn
                ColumnLayout {
                    id: terminalLockInfo
                    x: 12; y: 12; width: parent.width - 24
                    RowLayout {
                        Layout.fillWidth:true
                        BusyIndicator { running:parent.parent.visible; Layout.preferredWidth:24; Layout.preferredHeight:24 }
                        Label {
                            Layout.fillWidth:true; wrapMode:Text.WordWrap; font.bold:true
                            color:firmwarePage.cWarn
                            text: firmware.externalPending
                                ? tr("Выполняется операция")+ " "+firmware.progressComponent+" · "+firmware.externalSeconds+" "+tr("сек")
                                : tr("Подготовка и проверка")+ " "+firmware.progressComponent
                        }
                    }
                    Label {
                        Layout.fillWidth: true
                        wrapMode: Text.WordWrap
                        color: firmwarePage.cWarn
                        text: firmware.progressComponent==="SI backup" ? tr("Чтение SI без записи прошивки. Не отключайте USB и питание.") : !firmware.externalPending ? tr("Проводится проверка устройства; открытие терминала может занять время.") : firmware.progressComponent==="SI" ? tr("SI: переход в загрузчик, чтение памяти и резервная копия до подтверждения. Не отключайте USB и питание.") : tr("Операция запущена в видимом терминале. Подтвердите её там. Не отключайте USB и питание.")
                    }
                    Label {
                        visible: firmware.externalPending && firmware.terminalProgress.length>0
                        Layout.fillWidth:true;wrapMode:Text.WrapAnywhere;color:firmwarePage.cTextMain;font.pixelSize:11
                        text:firmware.terminalProgress
                    }
                    Label {
                        visible:firmware.externalPending
                        Layout.fillWidth:true;wrapMode:Text.WordWrap;font.pixelSize:11;color:firmwarePage.cWarn
                        text:tr("Если терминал пропал, не продолжайте запись: после подтверждённого перезапуска ПК можно снять блокировку и заново считать версии устройства.")
                    }
                    ActionButton {
                        visible: firmware.recoveryAvailable
                        text: tr("Снять блокировку после перезапуска")
                        onClicked: firmware.recoverAfterRestart()
                    }
                }
            }
            Loader {
                active: firmwarePage.catalogAvailable
                visible: active && status === Loader.Ready && firmwarePage.firmwareTab===0 && !firmwarePage.backupView
                Layout.fillWidth: true
                Component.onCompleted: if (active) setSource("FirmwareCatalogPanel.qml", {catalog: firmwareCatalogController, firmware: firmwarePage.firmware, theme: firmwarePage.theme, translator: firmwarePage.tr})
            }
            NativeFirmwarePlan {
                visible: !firmware.linksOnly && firmwarePage.firmwareTab<2 && !firmwarePage.backupView
                automatic: firmwarePage.firmwareTab===0
                firmware: firmwarePage.firmware
                theme: firmwarePage.theme
                translator: firmwarePage.tr
                onChooseBackend: binaryDialog.open()
            }

            SIBackupPanel {
                visible: !firmware.linksOnly && firmwarePage.backupView
                Layout.fillWidth:true
                firmware: firmwarePage.firmware
                theme: firmwarePage.theme
                translator: firmwarePage.tr
            }
            Rectangle {
                Layout.fillWidth: true
                visible: firmware.linksOnly || firmwarePage.manualExpanded
                implicitHeight: sources.implicitHeight + 28
                radius: 12
                color: firmwarePage.cSurface
                border.color: firmwarePage.cBorder
                ColumnLayout {
                    id: sources
                    x: 16
                    y: 14
                    width: parent.width - 32
                    spacing: 9
                    Label {
                        text: tr("Проекты savely-krasovsky") + "  ·  GitHub"
                        color: firmwarePage.cTextMain
                        font.bold: true
                        font.pixelSize: 15
                    }
                    Flow {
                        Layout.fillWidth: true
                        spacing: 8
                        Repeater {
                            model: [
                                [tr("Скачать прошивальщик"), firmware.releasesUrl],
                                [tr("Код прошивальщика"), firmware.projectUrl],
                                [tr("Репозиторий прошивки"), firmware.firmwareUrl],
                                [tr("Релизы прошивки"), firmware.firmwareUrl + "/releases"],
                                [tr("Сборка .bin"), firmware.firmwareUrl + "#build"]
                            ]
                            ActionButton {
                                text: modelData[0] + "  ↗"
                                ToolTip.visible: hovered
                                ToolTip.text: modelData[1]
                                onClicked: Qt.openUrlExternally(modelData[1])
                                leftPadding: 12
                                rightPadding: 12
                                implicitHeight: 34
                                background: Rectangle { radius: 8; color: parent.hovered ? "#2a4870" : "#1a2c4a" }
                                contentItem: Label { text: parent.text; color: "#b9d8ff"; font.pixelSize: 12; verticalAlignment: Text.AlignVCenter }
                            }
                        }
                    }
                    Label {
                        Layout.fillWidth: true
                        wrapMode: Text.WordWrap
                        text: tr("Распакуйте архив для своей ОС. Если релизов прошивки нет, соберите .bin по инструкции автора.")
                        color: firmwarePage.cTextDim
                        font.pixelSize: 12
                    }
                    Label {
                        Layout.fillWidth: true
                        wrapMode: Text.WordWrap
                        text: tr("Используйте актуальный совместимый инструмент обновления. Перед записью считайте версии, проверьте образ и план без записи.")
                        color: firmwarePage.cWarn
                        font.pixelSize: 12
                    }
                }
            }

            Label {
                visible: firmwarePage.manualExpanded && !firmware.linksOnly && !firmware.legacyToolsAvailable
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                color: firmwarePage.cWarn
                text: tr("Старые инструменты недоступны в AppImage. Используйте встроенную автоматическую или ручную установку.")
            }
            Label {
                visible: firmwarePage.manualExpanded && !firmware.linksOnly && firmware.legacyToolsAvailable && !(firmware.nativePlan || ({})).selectionLocked
                text: tr("Ручная операция")
                color: firmwarePage.cTextMain
                font.pixelSize: 20
                font.bold: true
            }
            Label {
                visible: firmwarePage.manualExpanded && !firmware.linksOnly && firmware.legacyToolsAvailable && !(firmware.nativePlan || ({})).selectionLocked
                Layout.fillWidth: true
                text: tr("Выберите локальный прошивальщик и образ .bin. Проверки не изменяют устройство. Для записи потребуется подтверждение в терминале. Восстановление после сбоя не поддерживается.")
                color: firmwarePage.cTextDim
                font.pixelSize: 12
                wrapMode: Text.WordWrap
            }

            // ------------------------------------------------------------
            ActionButton {
                visible: firmwarePage.manualExpanded && !firmware.linksOnly && firmware.legacyToolsAvailable && !(firmware.nativePlan || ({})).selectionLocked
                enabled: !firmware.busy
                text: tr("Старый заводской инструмент (Wine/DLL)")
                onClicked: firmware.factoryMenu()
                implicitHeight: 38
                leftPadding: 16
                rightPadding: 16
                background: Rectangle { radius: 9; color: parent.hovered ? "#2a4870" : "#1a2c4a"; border.color: "#4776a8" }
                contentItem: Label { text: parent.text; color: "#bcddff"; font.pixelSize: 13; font.bold: true; verticalAlignment: Text.AlignVCenter }
            }
            Label {
                visible: firmwarePage.manualExpanded && !firmware.linksOnly && firmware.legacyToolsAvailable && !(firmware.nativePlan || ({})).selectionLocked
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                color: firmwarePage.cTextDim
                text: tr("Резервный заводской инструмент использует Wine/DLL для SI на Linux. Предпочтителен нативный план выше; не смешивайте операции. Откат Main не меняет SI и RF.")
            }
            // Local binary selection
            // ------------------------------------------------------------
            Rectangle {
                Layout.fillWidth: true
                visible: firmwarePage.manualExpanded && !firmware.linksOnly && firmware.legacyToolsAvailable && !(firmware.nativePlan || ({})).selectionLocked
                implicitHeight: binaryColumn.implicitHeight + 32
                radius: 12
                color: firmwarePage.cSurface
                border.color: firmware.binaryReady ? firmwarePage.cOk : firmwarePage.cBorder

                ColumnLayout {
                    id: binaryColumn
                    objectName:"legacyBinarySection"
                    x: 16
                    y: 14
                    width: parent.width - 32
                    spacing: 8

                    Label {
                        text: tr("1 · Прошивальщик")
                        color: firmwarePage.cTextMain
                        font.pixelSize: 16
                        font.bold: true
                    }
                    Label {
                        Layout.fillWidth: true
                        text: tr("Укажите доверенный файл flydigi-vader-5-pro-flasher (.exe для Windows). Приложение не скачивает его автоматически.")
                        color: firmwarePage.cTextDim
                        font.pixelSize: 12
                        wrapMode: Text.WordWrap
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        TextField {
                            Layout.fillWidth: true
                            readOnly: true
                            text: firmware.binaryPath
                            placeholderText: tr("Путь к прошивальщику")
                            color: firmwarePage.cTextMain
                            placeholderTextColor: firmwarePage.cTextDim
                            selectByMouse: true
                            background: Rectangle {
                                radius: 8
                                color: "#151922"
                                border.color: firmwarePage.cBorder
                            }
                        }
                        ActionButton {
                            text: tr("Выбрать программу…")
                            enabled: !firmware.busy
                            highlighted: true
                            onClicked: binaryDialog.open()
                            background: Rectangle {
                                radius: 8
                                color: firmwarePage.buttonBackground(parent.enabled, true)
                            }
                            contentItem: Label {
                                text: parent.text
                                color: parent.enabled ? "#0b1624" : "#7f93ad"
                                font.bold: true
                                font.pixelSize: 12
                                leftPadding: 12
                                rightPadding: 12
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                            }
                        }
                        ActionButton {
                            text: tr("Сбросить")
                            enabled: !firmware.busy && firmware.binaryReady
                            onClicked: firmware.clearBinary()
                            background: Rectangle {
                                radius: 8
                                color: firmwarePage.cSurfaceRaised
                                border.color: firmwarePage.cBorder
                            }
                            contentItem: Label {
                                text: parent.text
                                color: parent.enabled ? firmwarePage.cTextMain : "#7f8798"
                                font.pixelSize: 12
                                leftPadding: 12
                                rightPadding: 12
                                verticalAlignment: Text.AlignVCenter
                            }
                        }
                    }
                    Label {
                        Layout.fillWidth: true
                        text: firmware.binaryReady
                              ? (tr("Выбран файл: ") + firmware.binaryName + "\nSHA-256: " + firmware.binarySha256)
                              : tr("Бинарник не выбран.")
                        color: firmware.binaryReady ? firmwarePage.cOk : firmwarePage.cTextDim
                        font.pixelSize: 12
                        wrapMode: Text.WrapAnywhere
                    }
                }
            }

            // ------------------------------------------------------------
            // Image and target selection
            // ------------------------------------------------------------
            Rectangle {
                Layout.fillWidth: true
                visible: firmwarePage.manualExpanded && !firmware.linksOnly && firmware.legacyToolsAvailable && !(firmware.nativePlan || ({})).selectionLocked
                implicitHeight: imageColumn.implicitHeight + 32
                radius: 12
                color: firmwarePage.cSurface
                border.color: firmware.imageReady ? firmwarePage.cOk : firmwarePage.cBorder

                ColumnLayout {
                    id: imageColumn
                    x: 16
                    y: 14
                    width: parent.width - 32
                    spacing: 8

                    Label {
                        text: tr("2 · Образ и компонент")
                        color: firmwarePage.cTextMain
                        font.pixelSize: 16
                        font.bold: true
                    }
                    Label {
                        Layout.fillWidth: true
                        text: tr("Образ должен соответствовать чипу: F5-Main.bin → Main, F5-RF.bin → RF, F5-Dongle.bin → приёмник. Telink-чипы не проверяют образ во время записи, поэтому обязательны проверка образа и плана без записи.")
                        color: firmwarePage.cTextDim
                        font.pixelSize: 12
                        wrapMode: Text.WordWrap
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        TextField {
                            Layout.fillWidth: true
                            readOnly: true
                            text: firmware.imagePath
                            placeholderText: tr("Локальный образ .bin не выбран")
                            color: firmwarePage.cTextMain
                            placeholderTextColor: firmwarePage.cTextDim
                            selectByMouse: true
                            background: Rectangle {
                                radius: 8
                                color: "#151922"
                                border.color: firmwarePage.cBorder
                            }
                        }
                        ActionButton {
                            text: tr("Выбрать образ…")
                            enabled: !firmware.busy
                            highlighted: true
                            onClicked: imageDialog.open()
                            background: Rectangle {
                                radius: 8
                                color: firmwarePage.buttonBackground(parent.enabled, true)
                            }
                            contentItem: Label {
                                text: parent.text
                                color: parent.enabled ? "#0b1624" : "#7f93ad"
                                font.bold: true
                                font.pixelSize: 12
                                leftPadding: 12
                                rightPadding: 12
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                            }
                        }
                        ActionButton {
                            text: tr("Сбросить")
                            enabled: !firmware.busy && firmware.imageReady
                            onClicked: firmware.clearImage()
                            background: Rectangle {
                                radius: 8
                                color: firmwarePage.cSurfaceRaised
                                border.color: firmwarePage.cBorder
                            }
                            contentItem: Label {
                                text: parent.text
                                color: parent.enabled ? firmwarePage.cTextMain : "#7f8798"
                                font.pixelSize: 12
                                leftPadding: 12
                                rightPadding: 12
                                verticalAlignment: Text.AlignVCenter
                            }
                        }
                    }
                    Label {
                        Layout.fillWidth: true
                        text: firmware.imageReady
                              ? (tr("Выбран образ: ") + firmware.imageName + " · " + firmware.imageSize + tr(" байт\nSHA-256: ") + firmware.imageSha256)
                              : tr("Образ не выбран.")
                        color: firmware.imageReady ? firmwarePage.cOk : firmwarePage.cTextDim
                        font.pixelSize: 12
                        wrapMode: Text.WrapAnywhere
                    }

                    Label {
                        text: tr("Цель прошивки")
                        color: firmwarePage.cTextDim
                        font.pixelSize: 12
                        Layout.topMargin: 4
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        ActionButton {
                            text: "main"
                            enabled: !firmware.busy
                            highlighted: firmware.target === "main"
                            onClicked: firmware.setTarget("main")
                            background: Rectangle {
                                radius: 8
                                color: firmware.target === "main" ? firmwarePage.cAccentSoft : firmwarePage.cSurfaceRaised
                                border.color: firmware.target === "main" ? firmwarePage.cAccent : firmwarePage.cBorder
                            }
                            contentItem: Label {
                                text: parent.text
                                color: firmware.target === "main" ? "#d6e8ff" : firmwarePage.cTextMain
                                font.pixelSize: 12
                                leftPadding: 14
                                rightPadding: 14
                                verticalAlignment: Text.AlignVCenter
                            }
                        }
                        ActionButton {
                            text: "rf"
                            enabled: !firmware.busy
                            highlighted: firmware.target === "rf"
                            onClicked: firmware.setTarget("rf")
                            background: Rectangle {
                                radius: 8
                                color: firmware.target === "rf" ? firmwarePage.cAccentSoft : firmwarePage.cSurfaceRaised
                                border.color: firmware.target === "rf" ? firmwarePage.cAccent : firmwarePage.cBorder
                            }
                            contentItem: Label {
                                text: parent.text
                                color: firmware.target === "rf" ? "#d6e8ff" : firmwarePage.cTextMain
                                font.pixelSize: 12
                                leftPadding: 14
                                rightPadding: 14
                                verticalAlignment: Text.AlignVCenter
                            }
                        }
                        ActionButton {
                            text: "dongle"
                            enabled: !firmware.busy
                            highlighted: firmware.target === "dongle"
                            onClicked: firmware.setTarget("dongle")
                            background: Rectangle {
                                radius: 8
                                color: firmware.target === "dongle" ? firmwarePage.cAccentSoft : firmwarePage.cSurfaceRaised
                                border.color: firmware.target === "dongle" ? firmwarePage.cAccent : firmwarePage.cBorder
                            }
                            contentItem: Label {
                                text: parent.text
                                color: firmware.target === "dongle" ? "#d6e8ff" : firmwarePage.cTextMain
                                font.pixelSize: 12
                                leftPadding: 14
                                rightPadding: 14
                                verticalAlignment: Text.AlignVCenter
                            }
                        }
                    }
                    Label {
                        Layout.fillWidth: true
                        text: firmwarePage.targetHint(firmware.target)
                        color: firmwarePage.cTextDim
                        font.pixelSize: 11
                        wrapMode: Text.WordWrap
                    }
                }
            }

            // ------------------------------------------------------------
            // Read-only async checks
            // ------------------------------------------------------------
            Rectangle {
                Layout.fillWidth: true
                visible: firmwarePage.manualExpanded && !firmware.linksOnly && firmware.legacyToolsAvailable && !(firmware.nativePlan || ({})).selectionLocked
                implicitHeight: checksColumn.implicitHeight + 32
                radius: 12
                color: firmwarePage.cSurface
                border.color: firmwarePage.cBorder

                ColumnLayout {
                    id: checksColumn
                    x: 16
                    y: 14
                    width: parent.width - 32
                    spacing: 10

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        Label {
                            text: tr("3 · Проверки без записи")
                            color: firmwarePage.cTextMain
                            font.pixelSize: 16
                            font.bold: true
                        }
                        Item { Layout.fillWidth: true }
                        BusyIndicator {
                            running: firmware.busy
                            visible: firmware.busy
                            Layout.preferredWidth: 24
                            Layout.preferredHeight: 24
                        }
                    }
                    Label {
                        Layout.fillWidth: true
                        text: tr("Считывание версий показывает подключённое устройство, проверка образа выполняется без связи с геймпадом, а проверка плана показывает готовность к обновлению без записи. Все действия запускаются вручную, без автоматического повтора.")
                        color: firmwarePage.cTextDim
                        font.pixelSize: 12
                        wrapMode: Text.WordWrap
                    }
                    Flow {
                        Layout.fillWidth: true
                        spacing: 10

                        ActionButton {
                            text: firmware.busy && firmware.operation === "inspect" ? tr("Считывание…") : tr("Считать версии")
                            enabled: firmware.canInspect && !firmware.busy
                            highlighted: true
                            onClicked: firmware.inspectDevice()
                            background: Rectangle {
                                radius: 8
                                color: firmwarePage.buttonBackground(parent.enabled, true)
                            }
                            contentItem: Label {
                                text: parent.text
                                color: parent.enabled ? "#0b1624" : "#7f93ad"
                                font.bold: true
                                font.pixelSize: 12
                                leftPadding: 14
                                rightPadding: 14
                                verticalAlignment: Text.AlignVCenter
                            }
                        }
                        ActionButton {
                            text: firmware.operation === "verify" && firmware.busy ? tr("Проверка…") : tr("Проверить образ")
                            enabled: firmware.canVerify && !firmware.busy
                            highlighted: true
                            onClicked: firmware.verifyImage()
                            background: Rectangle {
                                radius: 8
                                color: firmwarePage.buttonBackground(parent.enabled, true)
                            }
                            contentItem: Label {
                                text: parent.text
                                color: parent.enabled ? "#0b1624" : "#7f93ad"
                                font.bold: true
                                font.pixelSize: 12
                                leftPadding: 14
                                rightPadding: 14
                                verticalAlignment: Text.AlignVCenter
                            }
                        }
                        ActionButton {
                            text: firmware.operation === "dry-run" && firmware.busy ? tr("Проверка…") : tr("Проверить без записи")
                            enabled: firmware.canDryRun && !firmware.busy
                            highlighted: true
                            onClicked: firmware.dryRun()
                            background: Rectangle {
                                radius: 8
                                color: firmwarePage.buttonBackground(parent.enabled, true)
                            }
                            contentItem: Label {
                                text: parent.text
                                color: parent.enabled ? "#0b1624" : "#7f93ad"
                                font.bold: true
                                font.pixelSize: 12
                                leftPadding: 14
                                rightPadding: 14
                                verticalAlignment: Text.AlignVCenter
                            }
                        }
                        ActionButton {
                            text: tr("Отменить")
                            visible: firmware.busy && !firmware.externalPending && firmware.operation !== ""
                            enabled: visible
                            onClicked: firmware.cancelOperation()
                            background: Rectangle {
                                radius: 8
                                color: firmwarePage.cSurfaceRaised
                                border.color: firmwarePage.cWarn
                            }
                            contentItem: Label {
                                text: parent.text
                                color: firmwarePage.cWarn
                                font.pixelSize: 12
                                leftPadding: 12
                                rightPadding: 12
                                verticalAlignment: Text.AlignVCenter
                            }
                        }
                    }

                    Label {
                        Layout.fillWidth: true
                        text: firmware.lastAction.length > 0
                              ? (tr("Последняя операция: ") + firmware.lastAction + tr(" · код возврата: ") + firmware.lastExitCode)
                              : tr("Операции ещё не запускались.")
                        color: firmwarePage.cTextDim
                        font.pixelSize: 11
                    }

                    Label {
                        Layout.fillWidth: true
                        objectName: "firmwareJournalError"
                        visible: firmware.error.length > 0 && (firmwarePage.firmwareTab===2 || (firmware.error!==String((firmware.nativePlan||{}).message||"") && firmware.error!==String((firmware.siBackup||{}).status||"")))
                        text: tr(firmware.error)
                        color: firmwarePage.cBad
                        font.pixelSize: 12
                        wrapMode: Text.WordWrap
                    }

                    TextArea {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 150
                        readOnly: true
                        selectByMouse: true
                        text: firmware.liveOutput.length > 0 ? firmware.liveOutput : firmware.lastOutput
                        placeholderText: tr("Здесь появится результат проверок.")
                        color: firmwarePage.cTextMain
                        placeholderTextColor: firmwarePage.cTextDim
                        font.family: "monospace"
                        font.pixelSize: 11
                        wrapMode: TextEdit.WrapAnywhere
                        background: Rectangle {
                            radius: 8
                            color: "#151922"
                            border.color: firmwarePage.cBorder
                        }
                    }
                }
            }

            // ------------------------------------------------------------
            // Real flash (visible terminal + native CLI confirmation)
            // ------------------------------------------------------------
            Rectangle {
                Layout.fillWidth: true
                visible: firmwarePage.manualExpanded && !firmware.linksOnly && firmware.legacyToolsAvailable && !(firmware.nativePlan || ({})).selectionLocked
                implicitHeight: flashColumn.implicitHeight + 32
                radius: 12
                color: "#241a1d"
                border.color: firmware.canFlash ? firmwarePage.cBad : firmwarePage.cBorder

                ColumnLayout {
                    id: flashColumn
                    x: 16
                    y: 14
                    width: parent.width - 32
                    spacing: 10

                    Label {
                        text: tr("4 · Реальная прошивка")
                        color: firmwarePage.cTextMain
                        font.pixelSize: 16
                        font.bold: true
                    }
                    Label {
                        Layout.fillWidth: true
                        text: tr("Реальная запись запускается только этой отдельной командой после успешной проверки образа и плана без записи для текущих бинарника, образа и цели. Откроется видимый интерактивный терминал; CLI сам запросит родное подтверждение вводом точной фразы. Приложение не перехватывает подтверждение, не передаёт stdin и не пишет в фоне. Для Linux main используется sudo в терминале.")
                        color: "#e6c7c7"
                        font.pixelSize: 12
                        wrapMode: Text.WordWrap
                    }
                    Label {
                        Layout.fillWidth: true
                        text: firmware.canFlash
                              ? tr("Предварительные проверки пройдены. Можно открыть терминал для подтверждения.")
                              : (tr("Прошивка заблокирована: ") + firmware.flashBlockedReason)
                        color: firmware.canFlash ? firmwarePage.cWarn : firmwarePage.cTextDim
                        font.pixelSize: 12
                        wrapMode: Text.WordWrap
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 12
                        ActionButton {
                            text: tr("Открыть терминал для прошивки…")
                            enabled: firmware.canFlash
                            onClicked: {
                                flashAck.checked = false
                                flashDialog.open()
                            }
                            background: Rectangle {
                                radius: 8
                                color: parent.enabled ? firmwarePage.cBad : "#3a3032"
                            }
                            contentItem: Label {
                                text: parent.text
                                color: parent.enabled ? "#1c1214" : "#94878a"
                                font.bold: true
                                font.pixelSize: 13
                                leftPadding: 14
                                rightPadding: 14
                                verticalAlignment: Text.AlignVCenter
                            }
                        }
                        Label {
                            Layout.fillWidth: true
                            text: tr("Сначала проверьте образ, затем план без записи; после смены файла или цели проверки сбрасываются.")
                            color: firmwarePage.cTextDim
                            font.pixelSize: 11
                            wrapMode: Text.WordWrap
                        }
                    }
                }
            }

            // ------------------------------------------------------------
            // Journal
            // ------------------------------------------------------------
            Rectangle {
                Layout.fillWidth: true
                implicitHeight: journalColumn.implicitHeight + 32
                radius: 12
                color: firmwarePage.cSurface
                border.color: firmwarePage.cBorder

                ColumnLayout {
                    id: journalColumn
                    x: 16
                    y: 14
                    width: parent.width - 32
                    spacing: 10

                    RowLayout {
                        Layout.fillWidth: true
                        Label {
                            text: tr("Журнал")
                            color: firmwarePage.cTextMain
                            font.pixelSize: 16
                            font.bold: true
                        }
                        Item { Layout.fillWidth: true }
                        ActionButton {
                            text: tr("Очистить журнал")
                            enabled: firmware.journal.length > 0
                            onClicked: firmware.clearJournal()
                            background: Rectangle {
                                radius: 8
                                color: firmwarePage.cSurfaceRaised
                                border.color: firmwarePage.cBorder
                            }
                            contentItem: Label {
                                text: parent.text
                                color: parent.enabled ? firmwarePage.cTextMain : "#7f8798"
                                font.pixelSize: 11
                                leftPadding: 10
                                rightPadding: 10
                                verticalAlignment: Text.AlignVCenter
                            }
                        }
                    }
                    Label {
                        Layout.fillWidth: true
                        text: tr("Новые записи сверху. В журнал попадают выбор локальных файлов, результаты команд, коды возврата и факт открытия терминала для реальной прошивки.")
                        color: firmwarePage.cTextDim
                        font.pixelSize: 11
                        wrapMode: Text.WordWrap
                    }
                    Label {
                        Layout.fillWidth: true
                        visible: firmware.journal.length === 0
                        text: tr("Журнал пуст.")
                        color: firmwarePage.cTextDim
                        font.pixelSize: 12
                    }

                    Repeater {
                        model: firmware.journal
                        delegate: Rectangle {
                            Layout.fillWidth: true
                            implicitHeight: entryColumn.implicitHeight + 20
                            radius: 8
                            color: "#171c27"
                            border.color: firmwarePage.kindColor(modelData.kind)

                            ColumnLayout {
                                id: entryColumn
                                x: 12
                                y: 10
                                width: parent.width - 24
                                spacing: 5

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 10
                                    Label {
                                        text: modelData.time
                                        color: firmwarePage.cTextDim
                                        font.pixelSize: 11
                                    }
                                    Label {
                                        Layout.fillWidth: true
                                        text: modelData.title
                                        color: firmwarePage.kindColor(modelData.kind)
                                        font.pixelSize: 12
                                        font.bold: true
                                        wrapMode: Text.WordWrap
                                    }
                                    Label {
                                        text: tr("код: ") + modelData.exitCode
                                        color: firmwarePage.cTextDim
                                        font.pixelSize: 11
                                    }
                                }
                                Label {
                                    Layout.fillWidth: true
                                    visible: modelData.command.length > 0
                                    text: "$ " + modelData.command
                                    color: "#d6e8ff"
                                    font.family: "monospace"
                                    font.pixelSize: 11
                                    wrapMode: Text.WrapAnywhere
                                }
                                Label {
                                    Layout.fillWidth: true
                                    visible: modelData.text.length > 0
                                    text: modelData.text
                                    color: firmwarePage.cTextMain
                                    font.family: "monospace"
                                    font.pixelSize: 11
                                    wrapMode: Text.WrapAnywhere
                                }
                            }
                        }
                    }
                }
            }

            Item { Layout.preferredHeight: 16 }
        }
    }
}
