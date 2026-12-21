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
    width: 1240
    height: 840
    minimumWidth: 1000
    minimumHeight: 660
    title: "Vader5 Control"
    color: "#0d1018"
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
    onClosing: bridge.shutdown()

    ColorMenu { id: colorMenu; theme: root }
    function chooseColor(field) { colorMenu.showFor(field) }
    function navigate(page) {
        if (stack.currentIndex === page) return
        stack.currentIndex = page
        appear.restart()
    }
    NumberAnimation {
        id: appear
        target: stack
        property: "opacity"
        from: 0.78
        to: 1
        duration: 130
        easing.type: Easing.OutCubic
    }

    function pageTitle(index) {
        return [
            tr("Обзор устройства"), tr("Подсветка"), tr("Прошивки"), tr("О программе"),
            tr("Тестер ввода"), tr("Стики и аппаратные настройки"),
            tr("Триггеры"), tr("Вибрация")
        ][index] || ""
    }

    function pageBeta(index) {
        return [false, false, false, false, false, true, true, true][index] === true
    }

    property color bg: "#0d1018"
    property color surface: "#181e2b"
    property color surfaceRaised: "#202635"
    property color border: "#293348"
    property color textMain: "#eef2fb"
    property color textDim: "#a8b5cc"
    property color accent: "#6caaff"
    property color accentSoft: "#1a2c4a"
    property color cyan: "#54d6e8"
    property color okColor: "#55d39d"
    property color warnColor: "#e8b964"
    property color badColor: "#f18b96"

    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#111522" }
            GradientStop { position: 0.55; color: "#0d1018" }
            GradientStop { position: 1.0; color: "#0a0c13" }
        }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        Rectangle {
            Layout.preferredWidth: 224
            Layout.fillHeight: true
            color: "#111621"
            border.color: "#1e2330"
            border.width: 1

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 18
                spacing: 8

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
                            color: "#e2b54a"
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
                        {"title": tr("Обзор"), "page": 0},
                        {"title": tr("Подсветка"), "page": 1},
                        {"title": tr("Тестер"), "page": 4},
                        {"title": tr("Стики"), "page": 5},
                        {"title": tr("Триггеры"), "page": 6},
                        {"title": tr("Вибрация"), "page": 7},
                        {"title": tr("Прошивки"), "page": 2},
                        {"title": tr("О программе"), "page": 3}
                    ]
                    delegate: Button {
                        id: nav
                        property bool active: stack.currentIndex === modelData.page
                        visible: modelData.page < 5 || bridge.experimental
                        Layout.fillWidth: true
                        Layout.preferredHeight: 43
                        Layout.topMargin: modelData.page === 2 ? 14 : 0
                        Accessible.name: modelData.title
                        onClicked: root.navigate(modelData.page)
                        background: Rectangle {
                            radius: 10
                            color: nav.active ? "#213858" : nav.hovered ? root.surfaceRaised : "transparent"
                            border.color: nav.visualFocus ? root.accent : "transparent"
                            Behavior on color { ColorAnimation { duration: 120 } }
                        }
                        contentItem: RowLayout {
                            spacing: 10
                            Image { Layout.leftMargin: 6; source: "nav" + modelData.page + ".svg"; Layout.preferredWidth: 19; Layout.preferredHeight: 19; opacity: nav.active ? 1 : 0.8 }
                            Label { Layout.fillWidth: true; text: modelData.title; color: nav.active ? "#ffffff" : "#c0ccdf"; font.pixelSize: 14; font.bold: nav.active }
                            Label { Layout.rightMargin: 6; visible: root.pageBeta(modelData.page); text: "BETA"; color: "#90baf0"; font.pixelSize: 9; font.letterSpacing: 0.6 }
                        }
                    }
                }
                Item { Layout.fillHeight: true }
                RowLayout {
                    Layout.fillWidth: true
                    Label { text: tr("Язык"); color: root.textDim; font.pixelSize: 13; Layout.fillWidth: true }
                    Repeater {
                        model: ["ru", "en"]
                        delegate: Button {
                            Layout.preferredWidth: 40
                            Layout.preferredHeight: 30
                            onClicked: bridge.setLanguage(modelData)
                            background: Rectangle { radius: 7; color: bridge.language === modelData ? root.accentSoft : parent.hovered ? root.surfaceRaised : "transparent" }
                            contentItem: Label { text: modelData.toUpperCase(); color: bridge.language === modelData ? root.accent : root.textDim; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12 }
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
                color: "#111621"
                border.color: "#1e2330"
                border.width: 1

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 26
                    anchors.rightMargin: 26
                    spacing: 12

                    Label {
                        text: root.pageTitle(stack.currentIndex)
                        color: root.textMain
                        font.pixelSize: 21
                        font.bold: true
                    }

                    Rectangle {
                        visible: root.pageBeta(stack.currentIndex)
                        radius: 6
                        color: "#173456"
                        border.color: root.accent
                        implicitWidth: betaHeaderLabel.implicitWidth + 14
                        implicitHeight: 22
                        Label {
                            id: betaHeaderLabel
                            anchors.centerIn: parent
                            text: tr("Бета")
                            color: "#9fd2ff"
                            font.pixelSize: 10
                            font.bold: true
                        }
                    }

                    Item { Layout.fillWidth: true }

                    BusyIndicator {
                        running: bridge.busy
                        visible: bridge.busy
                        Layout.preferredWidth: 28
                        Layout.preferredHeight: 28
                    }

                    Rectangle {
                        radius: 10
                        implicitWidth: badge.implicitWidth + 20
                        implicitHeight: 28
                        color: bridge.busy ? root.accentSoft
                               : bridge.hasSnapshot ? "#163228" : "#1c2130"
                        border.color: bridge.busy ? root.accent
                                      : bridge.hasSnapshot ? root.okColor : root.border
                        Label {
                            id: badge
                            anchors.centerIn: parent
                            text: bridge.busy ? tr("Выполняется…")
                                  : bridge.hasSnapshot ? tr("Данные получены") : tr("Нет данных")
                            color: bridge.busy ? "#d6e8ff"
                                   : bridge.hasSnapshot ? root.okColor : root.textDim
                            font.pixelSize: 11
                            font.bold: true
                        }
                    }
                }
            }

            StackLayout {
                id: stack
                Layout.fillWidth: true
                Layout.fillHeight: true
                currentIndex: 0
                onCurrentIndexChanged: bridge.setPage(currentIndex)

                OverviewPage { theme: root }
                LightingPage { theme: root; onOpenOverview: stack.currentIndex = 0 }
                FirmwarePage { firmware: firmwareController; theme: root }
                AboutPage {
                    theme: root
                    onExperimentalToggled: {
                        bridge.setExperimental(checked)
                        if (!checked && stack.currentIndex >= 5 && stack.currentIndex <= 7)
                            stack.currentIndex = 0
                    }
                }
                TesterPage { theme: root }
                SticksPage { theme: root }
                TriggersPage { theme: root }
                VibrationPage { theme: root }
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
                               : bridge.busy ? root.accent : bridge.hasSnapshot ? root.okColor : root.textDim
                    }
                    Label {
                        Layout.fillWidth: true
                        text: bridge.status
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
