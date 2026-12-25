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
    function updateStatus() {
        if(!updater) return ""
        if(updater.status==="checking") return tr("Проверка обновлений…")
        if(updater.status==="current") return tr("Новых стабильных версий не найдено.")
        if(updater.status==="available") return tr("Доступна новая версия")+": "+updater.latestVersion
        if(updater.status==="error") return tr("Не удалось проверить обновления. Попробуйте позже.")
        if(updater.status==="unknown") return tr("Версия этой сборки неизвестна.")
        return tr("Обновления проверяются через GitHub Releases.")
    }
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
            }
        }

        Rectangle {
            visible:!!page.updater
            Layout.fillWidth:true
            implicitHeight:updateBody.implicitHeight+32
            radius:12;color:page.theme.surface;border.color:page.theme.border
            ColumnLayout{
                id:updateBody;x:16;y:16;width:parent.width-32;spacing:12
                RowLayout{
                    Layout.fillWidth:true
                    Label{text:tr("Обновления приложения");color:page.theme.textMain;font.pixelSize:18;font.bold:true;Layout.fillWidth:true}
                    BusyIndicator{running:!!page.updater&&page.updater.busy;visible:running;Layout.preferredWidth:24;Layout.preferredHeight:24}
                    ActionButton{
                        objectName:"applicationCheckUpdates"
                        text:tr("Проверить обновления")
                        enabled:!!page.updater&&!page.updater.busy
                        onClicked:page.updater.checkNow()
                        background:Rectangle{radius:8;color:parent.enabled?page.theme.accent:page.theme.surfaceRaised}
                        contentItem:Label{text:parent.text;color:parent.enabled?"#111b30":page.theme.textDim;horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter;font.bold:true;leftPadding:8;rightPadding:8}
                    }
                }
                Label{
                    objectName:"applicationUpdateStatus"
                    Layout.fillWidth:true;wrapMode:Text.WordWrap
                    text:page.updateStatus()
                    color:page.updater&&page.updater.hasUpdate?page.theme.accent:page.theme.textDim
                }
                RowLayout{
                    visible:!!page.updater&&page.updater.hasUpdate;Layout.fillWidth:true
                    ActionButton{objectName:"applicationAboutOpenRelease";text:tr("Открыть релиз");onClicked:page.updater.openRelease()}
                    ActionButton{objectName:"applicationAboutIgnore";text:tr("Пропустить эту версию");enabled:!page.updater||!page.updater.ignored;onClicked:page.updater.ignoreCurrent()}
                    Label{visible:!!page.updater&&page.updater.ignored;text:tr("Уведомление пропущено");color:page.theme.textDim;font.pixelSize:11;Layout.fillWidth:true}
                }
                Rectangle{Layout.fillWidth:true;Layout.preferredHeight:1;color:page.theme.border}
                RowLayout{
                    Layout.fillWidth:true
                    ColumnLayout{
                        Layout.fillWidth:true;spacing:4
                        Label{text:tr("Проверять обновления при запуске");color:page.theme.textMain;font.pixelSize:14;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                        Label{text:tr("Запрос к GitHub Releases в фоне. Файлы обновления не скачиваются и не устанавливаются автоматически.");color:page.theme.textDim;font.pixelSize:11;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                    }
                    Switch{
                        id:autoSwitch
                        objectName:"applicationAutoUpdateSwitch"
                        implicitWidth:52;implicitHeight:34
                        checked:!!page.updater&&page.updater.automatic
                        onToggled:if(page.updater)page.updater.setAutomatic(checked)
                        Accessible.name:tr("Проверять обновления при запуске")
                        indicator:Rectangle{
                            implicitWidth:44;implicitHeight:24;x:autoSwitch.leftPadding;y:(autoSwitch.height-height)/2;radius:12
                            color:autoSwitch.checked?page.theme.accent:page.theme.surfaceRaised;border.color:page.theme.border
                            Behavior on color{ColorAnimation{duration:page.theme.reducedMotion?0:150}}
                            Rectangle{width:18;height:18;radius:9;x:autoSwitch.checked?23:3;y:3;color:autoSwitch.checked?"#111b30":page.theme.textDim;Behavior on x{NumberAnimation{duration:page.theme.reducedMotion?0:170}}}
                        }
                        contentItem:Item{}
                    }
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
