import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: page
    function tr(text) {
        if (typeof i18n !== "undefined" && i18n)
            return i18n.tr(text, (typeof bridge !== "undefined" && bridge && bridge.language) ? bridge.language : "ru")
        return text
    }
    required property var theme
    signal experimentalToggled(bool checked)
    clip: true
    contentWidth: availableWidth
    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

    ColumnLayout {
        width: page.availableWidth - 48
        x: 24
        y: 24
        spacing: 16

        RowLayout {
            Layout.fillWidth: true
            spacing: 16
            Image {
                source: "../assets/vader5-icon.png"
                sourceSize.width: 64
                sourceSize.height: 64
                Layout.preferredWidth: 64
                Layout.preferredHeight: 64
                fillMode: Image.PreserveAspectFit
                smooth: true
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Label {
                    text: "Vader5 Control"
                    font.pixelSize: 28
                    font.bold: true
                    color: page.theme.textMain
                }
                Label {
                    text: tr("AltMugen  ·  Linux и Windows")
                    color: page.theme.textDim
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: experimentalBox.implicitHeight + 28
            radius: 12
            color: page.theme.surface
            border.color: bridge.experimental ? page.theme.accent : page.theme.border

            ColumnLayout {
                id: experimentalBox
                x: 16
                y: 14
                width: parent.width - 32
                spacing: 6

                Label {
                    text: tr("Экспериментальные настройки")
                    color: page.theme.textMain
                    font.pixelSize: 16
                    font.bold: true
                }
                CheckBox {
                    id: experimentalCheck
                    Layout.fillWidth: true
                    text: tr("Включить экспериментальные настройки")
                    checked: bridge.experimental
                    onToggled: page.experimentalToggled(checked)
                    contentItem: Label {
                        text: experimentalCheck.text
                        color: page.theme.textMain
                        font.pixelSize: 12
                        wrapMode: Text.WordWrap
                        leftPadding: experimentalCheck.indicator.width + 6
                        verticalAlignment: Text.AlignVCenter
                    }
                }
                Label {
                    Layout.fillWidth: true
                    text: tr("Стики, триггеры, вибрация, маппинги и макросы. Включайте только если понимаете, что меняете параметры в памяти геймпада.")
                    color: page.theme.textDim
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                }
            }
        }

        Label {
            text: tr("Благодарности")
            color: page.theme.textMain
            font.pixelSize: 20
            font.bold: true
            Layout.topMargin: 4
        }
        Label {
            Layout.fillWidth: true
            text: tr('Спасибо <a href="https://github.com/savely-krasovsky">savely-krasovsky</a> за восстановление прошивки Vader 5 Pro, описание протокола и открытый прошивальщик.')
            textFormat: Text.RichText
            linkColor: "#6fd3ff"
            onLinkActivated: (link) => Qt.openUrlExternally(link)
            wrapMode: Text.WordWrap
            color: page.theme.textMain
            font.pixelSize: 15
        }
        Repeater {
            model: [
                {title: tr("Прошивальщик"), repo: "savely-krasovsky/flydigi-vader-5-pro-flasher"},
                {title: tr("Прошивка"), repo: "savely-krasovsky/flydigi-vader-5-pro-fw"}
            ]
            delegate: ItemDelegate {
                required property var modelData
                Layout.fillWidth: true
                implicitHeight: 62
                background: Rectangle {
                    color: parent.hovered ? page.theme.surfaceRaised : page.theme.surface
                    radius: 10
                }
                contentItem: Column {
                    spacing: 4
                    Label { text: modelData.title + "  ↗"; font.bold: true; color: page.theme.textMain }
                    Label { text: "github.com/" + modelData.repo; color: page.theme.textDim }
                }
                onClicked: Qt.openUrlExternally("https://github.com/" + modelData.repo)
            }
        }
        Item { Layout.preferredHeight: 30 }
    }
}
