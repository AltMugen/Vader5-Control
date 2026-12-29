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
    readonly property var updater: typeof applicationUpdater !== "undefined" ? applicationUpdater : null
    clip: true
    contentWidth: availableWidth
    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

    ColumnLayout {
        width: Math.max(0,Math.min(1040,page.availableWidth - 48))
        x: Math.max(24,(page.availableWidth-width)/2)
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
                    visible:!!page.updater&&!!page.updater.currentVersion
                    text:tr("Версия приложения")+": "+(page.updater?page.updater.currentVersion:"")
                    color:page.theme.accent;font.pixelSize:13
                }
                Label {
                    text: tr("AltMugen  ·  Linux и Windows")
                    color: page.theme.textDim
                }
                Label {
                    objectName: "appImageAboutNotice"
                    visible: page.theme.appImagePreview === true
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                    text: tr("Экспериментальный AppImage") + " · " + tr("Прошивка через AppImage пока не проверялась на устройстве.")
                    color: page.theme.textDim
                    font.pixelSize: 13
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
