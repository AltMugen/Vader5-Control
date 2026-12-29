import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: root
    function tr(text) {
        if (typeof i18n !== "undefined" && i18n)
            return i18n.tr(text, (typeof bridge !== "undefined" && bridge && bridge.language) ? bridge.language : "ru")
        return text
    }
    visible: true
    width: 1280
    height: 840
    minimumWidth: 1000
    minimumHeight: 660
    readonly property bool appImagePreview: typeof firmwareController !== "undefined" && firmwareController && firmwareController.appImagePreview === true
    title: "Vader5 Control" + (appImagePreview ? " — " + tr("Экспериментальный AppImage") : "")
    color: bg
    palette.window: surface
    palette.windowText: textMain
    palette.button: surfaceRaised
    palette.buttonText: textMain
    palette.base: "#101520"
    palette.text: textMain
    palette.highlight: accent
    palette.highlightedText: "#091627"
    palette.mid: "#556784"
    palette.light: "#313c51"
    palette.dark: "#161d2a"
    palette.placeholderText: textDim
    palette.disabled.text: "#96a1b8"
    palette.disabled.buttonText: "#96a1b8"
    onClosing: function(close) { close.accepted = bridge.requestClose(firmwareController.externalPending) }

    Connections {
        target: bridge
        function onMappingChanged() { if (stack.currentIndex === 8 && !bridge.mappingState.visible) root.navigate(0) }
        function onExperimentalChanged() { if (!bridge.experimental && stack.currentIndex >= 5 && stack.currentIndex <= 8) root.navigate(0) }
    }
    readonly property var news: typeof releaseNews !== "undefined" ? releaseNews : null
    readonly property var appUpdater: typeof applicationUpdater !== "undefined" ? applicationUpdater : null
    Connections {
        target:root.appUpdater
        ignoreUnknownSignals:true
        function onNotificationRequested(){
            if(!bridge.busy && !firmwareController.externalPending) updateNotice.open()
        }
    }
    Popup {
        id:updateNotice
        objectName:"applicationUpdateNotice"
        parent:Overlay.overlay
        x:Math.max(14,parent.width-width-18)
        y:74
        width:370
        padding:16
        modal:false
        focus:false
        closePolicy:Popup.CloseOnEscape|Popup.CloseOnPressOutside
        enter:Transition{NumberAnimation{property:"opacity";from:0;to:1;duration:root.reducedMotion?0:180}}
        exit:Transition{NumberAnimation{property:"opacity";from:1;to:0;duration:root.reducedMotion?0:130}}
        background:Rectangle{radius:12;color:root.surface;border.color:root.accent}
        contentItem:ColumnLayout{
            spacing:10
            RowLayout{
                Layout.fillWidth:true
                Rectangle{
                    Layout.preferredWidth:36;Layout.preferredHeight:36;radius:9;color:root.accentSoft
                    Label{anchors.centerIn:parent;text:"↑";font.pixelSize:21;font.bold:true;color:root.accent}
                }
                ColumnLayout{
                    Layout.fillWidth:true;spacing:3
                    Label{text:root.tr("Доступна новая версия");font.pixelSize:16;font.bold:true;color:root.textMain}
                    Label{objectName:"applicationUpdateVersion";text:"Vader5 Control "+(root.appUpdater?root.appUpdater.latestVersion:"");color:root.accent;font.pixelSize:12}
                }
                ToolButton{text:"×";Accessible.name:root.tr("Закрыть");onClicked:updateNotice.close()}
            }
            Label{Layout.fillWidth:true;wrapMode:Text.WordWrap;color:root.textDim;font.pixelSize:12;text:root.tr("Откройте релиз, чтобы посмотреть изменения и скачать обновление. Автоматической установки нет.")}
            RowLayout{
                Layout.fillWidth:true;spacing:7
                ActionButton{
                    text:root.tr("Открыть релиз")
                    objectName:"applicationUpdateOpen"
                    enabled:!!root.appUpdater&&root.appUpdater.hasUpdate
                    onClicked:if(root.appUpdater.openRelease())updateNotice.close()
                    background:Rectangle{radius:8;color:parent.enabled?root.accent:root.surfaceRaised}
                    contentItem:Label{text:parent.text;color:"#111b30";font.bold:true;horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter;leftPadding:7;rightPadding:7}
                }
                ActionButton{text:root.tr("Позже");objectName:"applicationUpdateLater";onClicked:updateNotice.close()}
                Item{Layout.fillWidth:true}
            }
            ActionButton {
                text:root.tr("Пропустить эту версию")
                objectName:"applicationUpdateIgnore"
                enabled:!!root.appUpdater&&root.appUpdater.hasUpdate
                onClicked:{root.appUpdater.ignoreCurrent();updateNotice.close()}
                background:Rectangle{radius:6;color:parent.hovered?root.surfaceRaised:"transparent"}
                contentItem:Label{text:parent.text;color:root.textDim;font.pixelSize:11;horizontalAlignment:Text.AlignLeft;verticalAlignment:Text.AlignVCenter}
            }
        }
    }
    ColorMenu { id: colorMenu; theme: root }
    function chooseColor(field) { colorMenu.showFor(field) }
    function navigate(page) {
        if (stack.currentIndex === page) return
        stack.currentIndex = page
        appear.restart()
    }
    readonly property bool reducedMotion: bridge.reducedMotion
    property real pageOffset: 0
    ParallelAnimation {
        id: appear
        NumberAnimation {
            target: stack; property: "opacity"; from: 0.30; to: 1
            duration: root.reducedMotion ? 0 : 240; easing.type: Easing.OutCubic
        }
        NumberAnimation {
            target: root; property: "pageOffset"; from: 12; to: 0
            duration: root.reducedMotion ? 0 : 240; easing.type: Easing.OutCubic
        }
    }

    function pageTitle(index) {
        return [
            tr("Обзор устройства"), tr("Подсветка"), tr("Прошивки"), tr("О программе"),
            tr("Тестер ввода"), root.width < 1100 ? tr("Стики и настройки") : tr("Стики и аппаратные настройки"),
            tr("Триггеры"), tr("Вибрация"), tr("Маппинги"), tr("Настройки приложения"), tr("Что нового")
        ][index] || ""
    }

    function pageBeta(index) {
        return [false, false, true, false, false, true, true, true, true][index] === true
    }

    property color bg: "#10131a"
    property color surface: "#191f29"
    property color surfaceRaised: "#232c3a"
    property color border: "#2e3948"
    property color textMain: "#f0f3f9"
    property color textDim: "#a0afc3"
    property color accent: "#7da7ff"
    property color accentSoft: "#223654"
    property color cyan: "#7da7ff"
    property color okColor: "#55d39d"
    property color warnColor: "#e8b964"
    property color badColor: "#f18b96"

    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#161b25" }
            GradientStop { position: 0.55; color: "#10131a" }
            GradientStop { position: 1.0; color: "#10131a" }
        }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        Rectangle {
            Layout.preferredWidth: 224
            Layout.fillHeight: true
            color: "#11151d"
            border.color: "#1e2330"
            border.width: 1

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 18
                spacing: root.height < 720 ? 4 : 6

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    Layout.bottomMargin: 6

                    Image {
                        source: "../assets/vader5-icon.png"
                        sourceSize.width: 40
                        sourceSize.height: 40
                        Layout.preferredWidth: 38
                        Layout.preferredHeight: 38
                        fillMode: Image.PreserveAspectFit
                        smooth: true
                    }
                    ColumnLayout {
                        spacing: 0
                        Label {
                            text: "VADER5"
                            color: root.textMain
                            font.pixelSize: 17
                            font.bold: true
                            font.letterSpacing: 1.2
                        }
                        Label {
                            text: "CONTROL"
                            color: "#7da7ff"
                            font.pixelSize: 10
                            font.bold: true
                            font.letterSpacing: 1.4
                        }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 1
                    color: "#232938"
                    Layout.bottomMargin: 8
                }

                Repeater {
                    model: [
                        {"section": tr("УСТРОЙСТВО"), "title": tr("Обзор"), "page": 0},
                        {"title": tr("Подсветка"), "page": 1},
                        {"title": tr("Тестер ввода"), "page": 4},
                        {"section": tr("НАСТРОЙКА"), "title": tr("Стики"), "page": 5},
                        {"title": tr("Триггеры"), "page": 6},
                        {"title": tr("Вибрация"), "page": 7},
                        {"title": tr("Маппинги"), "page": 8},
                        {"section": tr("СИСТЕМА"), "title": tr("Прошивки"), "page": 2},
                        {"title": tr("О программе"), "page": 3}
                    ]
                    delegate: ColumnLayout {
                        id: navGroup
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: 4
                        visible: (modelData.page < 5 || modelData.page > 8 || bridge.experimental)
                              && (modelData.page !== 8 || bridge.mappingState.visible)
                        Label {
                            visible: !!navGroup.modelData.section
                            text: navGroup.modelData.section || ""
                            color: "#75849b"
                            font.pixelSize: 10
                            font.letterSpacing: 1.4
                            Layout.topMargin: root.height < 720 ? 0 : 5
                            Layout.fillWidth: true
                        }
                        Button {
                            id: nav
                            readonly property bool active: stack.currentIndex === navGroup.modelData.page
                            objectName: navGroup.modelData.page === 8 ? "mappingNavButton" : "navButton" + navGroup.modelData.page
                            hoverEnabled: true
                            Layout.fillWidth: true
                            Layout.preferredHeight: root.height < 720 ? 31 : 40
                            Accessible.name: navGroup.modelData.title
                            onClicked: root.navigate(navGroup.modelData.page)
                            background: Rectangle {
                                radius: 8
                                color: nav.hovered && !nav.active ? root.surfaceRaised : "transparent"
                                border.color: nav.visualFocus ? root.accent : "transparent"
                                Behavior on color { ColorAnimation { duration: root.reducedMotion ? 0 : 150 } }
                                Rectangle {
                                    anchors.fill: parent; radius: 8
                                    opacity: nav.active ? 1 : 0
                                    gradient: Gradient { GradientStop { position: 0; color: "#263b5c" } GradientStop { position: 1; color: "#20314b" } }
                                    border.color: "#354e74"
                                    Behavior on opacity { NumberAnimation { duration: root.reducedMotion ? 0 : 225; easing.type: Easing.InOutCubic } }
                                    Rectangle { width: 3; height: parent.height*.56; radius: 2; anchors.verticalCenter: parent.verticalCenter; color: root.accent }
                                }
                            }
                            contentItem: RowLayout {
                                spacing: 8
                                Image { Layout.leftMargin: 5; source: "nav" + navGroup.modelData.page + ".svg"; Layout.preferredWidth: 18; Layout.preferredHeight: 18; opacity: nav.active ? 1 : 0.72 }
                                Label { Layout.fillWidth: true; text: navGroup.modelData.title; color: nav.active ? root.accent : root.textDim; font.pixelSize: navGroup.modelData.page === 8 ? 12 : 13; elide: Text.ElideRight }
                                Label { Layout.rightMargin: 5; visible: root.pageBeta(navGroup.modelData.page); text: "β"; color: root.textDim; font.pixelSize: 11 }
                            }
                        }
                    }
                }
                Item { Layout.fillHeight: true }
                Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: root.border }
                RowLayout {
                    objectName: "sidebarFooter"
                    Layout.fillWidth: true
                    spacing: 6
                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        spacing: 1
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 4
                            Rectangle { Layout.preferredWidth: 7; Layout.preferredHeight: 7; radius: 4; color: bridge.snapshotFresh ? root.okColor : root.textDim }
                            Label { text: "Vader 5 Pro"; font.pixelSize: 12; color: root.textMain; Layout.fillWidth: true; elide: Text.ElideRight }
                        }
                        Label {
                            text: bridge.hasSnapshot ? bridge.snapshot.connection : "—"
                            color: root.textDim; font.pixelSize: 10; elide: Text.ElideRight
                            Layout.fillWidth: true; Layout.leftMargin: 11
                        }
                    }
                    Repeater {
                        model: [
                            {"title": tr("Настройки"), "page": 9},
                            {"title": tr("Что нового"), "page": 10}
                        ]
                        delegate: Button {
                            id: footerNav
                            required property var modelData
                            readonly property bool active: stack.currentIndex === modelData.page
                            readonly property bool unread: modelData.page === 10 && !!root.news && root.news.unreadCount > 0
                            readonly property string accessibleLabel: modelData.title + (unread ? " · " + root.tr("Непрочитанные новости") : "")
                            objectName: "navButton" + modelData.page
                            visible: modelData.page !== 10 || !!root.news
                            hoverEnabled: true
                            activeFocusOnTab: true
                            Layout.preferredWidth: 34
                            Layout.preferredHeight: 34
                            Layout.alignment: Qt.AlignVCenter
                            padding: 0
                            Accessible.name: accessibleLabel
                            Accessible.description: modelData.title
                            ToolTip.text: accessibleLabel
                            ToolTip.visible: hovered || visualFocus
                            ToolTip.delay: 450
                            onClicked: root.navigate(modelData.page)
                            background: Rectangle {
                                radius: 8
                                color: footerNav.active ? root.accentSoft : footerNav.hovered ? root.surfaceRaised : "transparent"
                                border.color: footerNav.visualFocus ? root.accent : footerNav.active ? "#354e74" : "transparent"
                                Behavior on color { ColorAnimation { duration: root.reducedMotion ? 0 : 150 } }
                            }
                            contentItem: Item {
                                Image {
                                    anchors.centerIn: parent
                                    width: 20; height: 20
                                    source: "nav" + footerNav.modelData.page + ".svg"
                                    opacity: footerNav.active || footerNav.hovered ? 1 : 0.78
                                }
                                Rectangle {
                                    objectName: footerNav.modelData.page === 10 ? "newsUnreadDot" : ""
                                    anchors.top: parent.top; anchors.right: parent.right
                                    anchors.topMargin: 3; anchors.rightMargin: 3
                                    width: 8; height: 8; radius: 4; color: root.accent
                                    border.color: root.bg
                                    visible: footerNav.unread
                                }
                            }
                        }
                    }
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 64
                color: "#11151d"
                border.color: "#1e2330"
                border.width: 1

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 26
                    anchors.rightMargin: 26
                    spacing: 12

                    Row {
                        id: titleGroup
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        Layout.preferredWidth: 0
                        Layout.preferredHeight: 30
                        clip: true
                        spacing: 10
                        Label {
                            width: Math.min(implicitWidth, Math.max(0, titleGroup.width - (betaTag.visible ? betaTag.width + 10 : 0)))
                            anchors.verticalCenter: titleGroup.verticalCenter
                            elide: Text.ElideRight
                            text: root.pageTitle(stack.currentIndex)
                            color: root.textMain
                            font.pixelSize: 25
                            font.bold: true
                        }
                        Rectangle {
                            id: betaTag
                            visible: root.pageBeta(stack.currentIndex)
                            radius: 6
                            color: "#173456"
                            border.color: root.accent
                            width: betaHeaderLabel.implicitWidth + 14
                            height: 22
                            anchors.verticalCenter: titleGroup.verticalCenter
                            Label {
                                id: betaHeaderLabel
                                anchors.centerIn: parent
                                text: tr("Бета")
                                color: "#9fd2ff"
                                font.pixelSize: 10
                                font.bold: true
                            }
                        }
                    }

                    BusyIndicator {
                        running: bridge.busy
                        visible: bridge.busy
                        Layout.preferredWidth: 24
                        Layout.preferredHeight: 24
                    }
                    ColumnLayout {
                        Layout.maximumWidth: 265
                        spacing: 4
                        Rectangle {
                            Layout.alignment: Qt.AlignRight
                            color: bridge.busy ? root.accentSoft : bridge.snapshotFresh ? "#163228"
                                   : bridge.hasSnapshot ? "#352d1b" : "#1c2130"
                            border.color: bridge.busy ? root.accent : bridge.snapshotFresh ? root.okColor
                                          : bridge.hasSnapshot ? root.warnColor : root.border
                            radius: 8
                            implicitWidth: badge.implicitWidth + 18
                            implicitHeight: 25
                            Label {
                                id: badge
                                anchors.centerIn: parent
                                text: firmwareController.externalPending ? tr("Внешняя операция")
                                      : bridge.busy ? tr("Выполняется…")
                                      : bridge.snapshotFresh ? tr("Актуальный снимок")
                                      : bridge.hasSnapshot ? tr("Снимок устарел") : tr("Нет данных")
                                color: bridge.busy ? "#d6e8ff" : bridge.snapshotFresh ? root.okColor
                                       : bridge.hasSnapshot ? root.warnColor : root.textDim
                                font.pixelSize: 11
                                font.bold: true
                            }
                        }
                        Label {
                            Layout.alignment: Qt.AlignRight
                            Layout.maximumWidth: 265
                            visible: bridge.hasSnapshot
                            text: bridge.snapshot.connection + " · " + tr("Профиль ") + bridge.snapshot.profile
                                  + " · " + bridge.snapshot.readTime
                            elide: Text.ElideRight
                            color: bridge.snapshotFresh ? root.textMain : root.textDim
                            font.pixelSize: 11
                        }
                    }
                    ActionButton {
                        implicitWidth: 118
                        visible: stack.currentIndex !== 0 && stack.currentIndex !== 1 && stack.currentIndex !== 3 && stack.currentIndex !== 9 && stack.currentIndex !== 10
                        text: tr("Обновить")
                        enabled: !bridge.busy
                        onClicked: bridge.readDevice()
                        Accessible.name: tr("Считать с устройства")
                        background: Rectangle { radius: 8; color: parent.hovered ? root.accentSoft : root.surfaceRaised; border.color: root.border }
                    }
                }
            }

            Rectangle {
                visible: root.appImagePreview
                Layout.fillWidth: true
                implicitHeight: appImageWarning.implicitHeight + 20
                color: "#352d1b"
                border.color: root.warnColor
                radius: 8
                Label {
                    id: appImageWarning
                    anchors.left: parent.left; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                    anchors.margins: 10
                    text: tr("Экспериментальный AppImage") + " · " + tr("Прошивка через AppImage пока не проверялась на устройстве. Для прошивки используйте обычную установленную версию.")
                    color: root.warnColor
                    wrapMode: Text.WordWrap
                    font.bold: true
                    font.pixelSize: 12
                }
            }

            StackLayout {
                id: stack
                clip: true
                transform: Translate { x: root.pageOffset }
                Layout.fillWidth: true
                Layout.fillHeight: true
                currentIndex: (typeof startupFirmwareMode!=="undefined"&&startupFirmwareMode) ? 2 : 0
                onCurrentIndexChanged: bridge.setPage(currentIndex)

                OverviewPage { theme: root }
                LightingPage { theme: root; onOpenOverview: stack.currentIndex = 0 }
                FirmwarePage { firmware: firmwareController; theme: root }
                AboutPage { theme: root }
                TesterPage { theme: root }
                SticksPage { theme: root }
                TriggersPage { theme: root }
                VibrationPage { theme: root }
                MappingPage { theme: root }
                SettingsPage {
                    theme: root
                    onExperimentalToggled: bridge.setExperimental(checked)
                }
                NewsPage { theme: root; news: root.news }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 30
                color: "#0b0e15"
                border.color: "#1c2230"
                border.width: 1

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 18
                    anchors.rightMargin: 18
                    spacing: 8
                    Rectangle {
                        width: 7
                        height: 7
                        radius: 4
                        color: bridge.error.length > 0 ? root.badColor
                               : bridge.busy ? root.accent : bridge.snapshotFresh ? root.okColor : bridge.hasSnapshot ? root.warnColor : root.textDim
                    }
                    Label {
                        Layout.fillWidth: true
                        text: firmwareController.operation !== "" ? tr(firmwareController.status) : bridge.status
                        color: bridge.error.length > 0 ? root.badColor : root.textDim
                        font.pixelSize: 11
                        elide: Text.ElideRight
                        verticalAlignment: Text.AlignVCenter
                    }
                }
            }
        }
    }
}
