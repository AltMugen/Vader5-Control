import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: page
    required property var theme
    signal experimentalToggled(bool checked)
    function tr(text) { return theme.tr(text) }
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
        Item { Layout.preferredHeight:16 }
    }
}
