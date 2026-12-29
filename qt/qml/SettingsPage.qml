import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: page
    required property var theme
    signal experimentalToggled(bool checked)
    function tr(text) { return theme.tr(text) }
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

    component SettingSwitch: Switch {
        id:setting
        implicitWidth:52;implicitHeight:34
        hoverEnabled:true
        indicator:Rectangle {
            implicitWidth:44;implicitHeight:24
            x:setting.leftPadding; y:(setting.height-height)/2
            radius:12; color:setting.checked?page.theme.accent:page.theme.surfaceRaised
            border.color:setting.visualFocus?page.theme.accent:page.theme.border
            Behavior on color{ColorAnimation{duration:page.theme.reducedMotion?0:150}}
            Rectangle {
                width:18;height:18;radius:9
                x:setting.checked?23:3;y:3
                color:setting.checked?"#111b30":page.theme.textDim
                Behavior on x{NumberAnimation{duration:page.theme.reducedMotion?0:170;easing.type:Easing.OutCubic}}
            }
        }
        contentItem:Item{}
    }
    component LanguageButton: ActionButton {
        id:lang
        implicitWidth:100;implicitHeight:38
        background:Rectangle{
            radius:8;color:lang.highlighted?page.theme.accent:lang.hovered?page.theme.surfaceRaised:"transparent"
            border.color:lang.highlighted?"transparent":page.theme.border
            Behavior on color{ColorAnimation{duration:page.theme.reducedMotion?0:150}}
        }
        contentItem:Label{text:lang.text;color:lang.highlighted?"#111b30":page.theme.textMain;horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter;font.pixelSize:13}
    }

    ColumnLayout {
        width: Math.max(0,page.availableWidth-48); x:24; y:24; spacing:18
        Rectangle {
            Layout.fillWidth:true; implicitHeight: appearance.implicitHeight+42
            radius:14; color:page.theme.surface; border.color:page.theme.border
            ColumnLayout {
                id:appearance; x:21; y:21; width:parent.width-42; spacing:14
                Label { text:tr("Внешний вид"); color:page.theme.textMain; font.pixelSize:19; font.bold:true }
                Rectangle{Layout.fillWidth:true;Layout.preferredHeight:1;color:page.theme.border}
                RowLayout {
                    Layout.fillWidth:true
                    Label{text:tr("Язык интерфейса");color:page.theme.textMain;font.pixelSize:15;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                    LanguageButton{text:tr("Русский");highlighted:bridge.language==="ru";onClicked:bridge.setLanguage("ru")}
                    LanguageButton{text:"English";highlighted:bridge.language==="en";onClicked:bridge.setLanguage("en")}
                }
                Rectangle{Layout.fillWidth:true;Layout.preferredHeight:1;color:page.theme.border}
                RowLayout {
                    Layout.fillWidth:true
                    ColumnLayout{
                        Layout.fillWidth:true;spacing:5
                        Label{text:tr("Меньше анимаций");color:page.theme.textMain;font.pixelSize:15}
                        Label{Layout.fillWidth:true;wrapMode:Text.WordWrap;text:tr("Отключает переходы и декоративную анимацию, не влияет на ввод.");color:page.theme.textDim;font.pixelSize:12}
                    }
                    SettingSwitch { objectName:"reducedMotionSwitch"; checked:bridge.reducedMotion; onToggled:bridge.setReducedMotion(checked); Accessible.name:tr("Меньше анимаций") }
                }
            }
        }
        Rectangle {
            Layout.fillWidth:true;implicitHeight:advanced.implicitHeight+42
            radius:14;color:page.theme.surface;border.color:page.theme.border
            ColumnLayout {
                id:advanced;x:21;y:21;width:parent.width-42;spacing:14
                Label{text:tr("Дополнительные возможности");color:page.theme.textMain;font.pixelSize:19;font.bold:true}
                Rectangle{Layout.fillWidth:true;Layout.preferredHeight:1;color:page.theme.border}
                RowLayout {
                    Layout.fillWidth:true
                    ColumnLayout{
                        Layout.fillWidth:true;spacing:5
                        Label{text:tr("Экспериментальные настройки");color:page.theme.textMain;font.pixelSize:15;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                        Label{Layout.fillWidth:true;wrapMode:Text.WordWrap;text:tr("Стики, триггеры, вибрация, маппинги и макросы. Включайте только если понимаете, что меняете параметры в памяти геймпада.");color:page.theme.textDim;font.pixelSize:12}
                    }
                    SettingSwitch{objectName:"experimentalCheck";checked:bridge.experimental;onToggled:page.experimentalToggled(checked);Accessible.name:tr("Включить экспериментальные настройки")}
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
                        onClicked:{ page.updater.checkNow(); bridge.refreshSteamFix() }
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
                    ActionButton{objectName:"applicationSettingsOpenRelease";text:tr("Открыть релиз");onClicked:page.updater.openRelease()}
                    ActionButton{objectName:"applicationSettingsIgnore";text:tr("Пропустить эту версию");enabled:!page.updater||!page.updater.ignored;onClicked:page.updater.ignoreCurrent()}
                    Label{visible:!!page.updater&&page.updater.ignored;text:tr("Уведомление пропущено");color:page.theme.textDim;font.pixelSize:11;Layout.fillWidth:true}
                }
                Rectangle{Layout.fillWidth:true;Layout.preferredHeight:1;color:page.theme.border}
                RowLayout{
                    Layout.fillWidth:true
                    ColumnLayout{
                        Layout.fillWidth:true;spacing:4
                        Label{text:tr("Проверять обновления при запуске");color:page.theme.textMain;font.pixelSize:14;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                        Label{text:tr("Фоновая проверка релизов приложения, новостей прошивок и канала патчей Steam SDL. Файлы обновления не скачиваются и не устанавливаются автоматически.");color:page.theme.textDim;font.pixelSize:11;Layout.fillWidth:true;wrapMode:Text.WordWrap}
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
        Item { Layout.preferredHeight:16 }
    }
}
