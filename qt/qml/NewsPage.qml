import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: page
    objectName: "releaseNewsPage"
    required property var theme
    property var news: null
    property string expandedId: ""
    readonly property bool english: bridge.language === "en"
    readonly property var sourceStates: news ? news.sourceStates : ({})
    readonly property var entries: news ? news.entries : []
    function tr(text) { return theme.tr(text) }
    function statusText(source) {
        var state=sourceStates[source] || ({status:"unavailable",checked:""})
        if(state.status==="checking") return tr("Загрузка новостей…")
        if(state.status==="fresh") return tr("Проверено") + ": " + state.checked
        if(state.status==="cached") return tr("Последняя информация из кэша") + (state.checked ? " · "+state.checked : "")
        return tr("Новости недоступны")
    }
    function languageLabel(code) { return code === "ru" ? "RU" : code === "en" ? "EN" : tr("Язык оригинала") }
    component NewsButton: ActionButton {
        id:control
        implicitHeight:32
        implicitWidth:Math.max(76,label.implicitWidth+20)
        background:Rectangle {
            radius:8
            color:control.highlighted&&control.enabled?page.theme.accent:
                  control.hovered&&control.enabled?page.theme.accentSoft:page.theme.surfaceRaised
            border.color:control.visualFocus?page.theme.accent:page.theme.border
            Behavior on color{ColorAnimation{duration:control.reduceMotion?0:150}}
        }
        contentItem:Label {
            id:label
            text:control.text
            color:control.highlighted&&control.enabled?"#101b2c":control.enabled?page.theme.textMain:page.theme.textDim
            font.pixelSize:12
            horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter
        }
    }
    clip: true
    contentWidth: availableWidth
    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
    ColumnLayout {
        width: Math.max(0,Math.min(1040,page.availableWidth-48))
        x: Math.max(24,(page.availableWidth-width)/2)
        y: 18
        spacing: 12
        Rectangle {
            Layout.fillWidth:true
            implicitHeight: header.implicitHeight+30
            radius:14;color:page.theme.surface;border.color:page.theme.border
            ColumnLayout {
                id:header;x:16;y:14;width:parent.width-32;spacing:9
                RowLayout {
                    Layout.fillWidth:true;spacing:8
                    Label{text:page.tr("Релизы приложения и прошивок");font.pixelSize:18;font.bold:true;color:page.theme.textMain;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                    BusyIndicator{running:!!page.news&&page.news.busy;visible:running;Layout.preferredWidth:24;Layout.preferredHeight:24}
                    NewsButton{
                        objectName:"newsRefreshButton"
                        text:page.tr("Обновить новости")
                        enabled:!!page.news&&!page.news.busy
                        highlighted:true
                        onClicked:page.news.refresh()
                    }
                }
                Label{Layout.fillWidth:true;wrapMode:Text.WordWrap;font.pixelSize:12;color:page.theme.textDim;text:page.tr("Новости и изменения из GitHub. Обновления не устанавливаются автоматически.")}
                Repeater {
                    model:[{key:"app",label:page.tr("Новости приложения")},{key:"firmware",label:page.tr("Новости прошивок")}]
                    delegate:RowLayout {
                        required property var modelData
                        Layout.fillWidth:true;spacing:7
                        Rectangle{width:7;height:7;radius:4;color:(page.sourceStates[modelData.key]||{}).status==="fresh"?page.theme.okColor:page.theme.textDim}
                        Label{text:modelData.label;color:page.theme.textMain;font.pixelSize:12;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                        Label{text:page.statusText(modelData.key);color:page.theme.textDim;font.pixelSize:11;Layout.maximumWidth:Math.min(400,header.width*.62);wrapMode:Text.WordWrap}
                    }
                }
                NewsButton {
                    objectName:"newsMarkAllButton"
                    Layout.alignment:Qt.AlignRight
                    text:page.tr("Отметить всё прочитанным")
                    enabled:!!page.news&&page.news.hasUnread
                    onClicked:page.news.markAllRead()
                }
            }
        }
        Rectangle {
            visible:page.entries.length===0
            Layout.fillWidth:true
            implicitHeight:emptyBody.implicitHeight+30
            radius:12;color:page.theme.surface;border.color:page.theme.border
            ColumnLayout {
                id:emptyBody;x:16;y:14;width:parent.width-32;spacing:6
                Label{text:page.tr("Пока нет новостей");color:page.theme.textMain;font.pixelSize:16;font.bold:true}
                Label{Layout.fillWidth:true;wrapMode:Text.WordWrap;color:page.theme.textDim;text:page.tr("Обновите новости вручную, если проверка при запуске отключена или нет сохранённых данных.")}
            }
        }
        Repeater {
            model:page.entries
            delegate:Rectangle {
                id:card
                required property var modelData
                objectName:"newsEntry_"+modelData.key
                readonly property bool expanded:page.expandedId===modelData.key
                readonly property var details:card.expanded&&page.news?page.news.details(modelData.key,page.english?"en":"ru"):({body:"",language:"original"})
                readonly property string bodyText:details.body
                readonly property string bodyLanguage:details.language
                Layout.fillWidth:true
                implicitHeight:body.implicitHeight+30
                radius:12;color:page.theme.surface;border.color:modelData.unread?page.theme.accent:page.theme.border
                ColumnLayout {
                    id:body;x:16;y:14;width:parent.width-32;spacing:9
                    RowLayout {
                        Layout.fillWidth:true;spacing:8
                        Rectangle {
                            visible:modelData.unread
                            width:8;height:8;radius:4;color:page.theme.accent
                        }
                        Rectangle {
                            implicitWidth:sourceLabel.implicitWidth+14;implicitHeight:22;radius:6
                            color:page.theme.accentSoft;border.color:page.theme.border
                            Label{id:sourceLabel;anchors.centerIn:parent;text:modelData.source==="app"?page.tr("Приложение"):page.tr("Прошивка AltMugen");color:page.theme.accent;font.pixelSize:11;font.bold:true}
                        }
                        Label{text:modelData.tag;textFormat:Text.PlainText;color:page.theme.textDim;font.pixelSize:11;Layout.fillWidth:true;elide:Text.ElideRight}
                        Label{text:modelData.date;color:page.theme.textDim;font.pixelSize:11}
                    }
                    Label{Layout.fillWidth:true;text:modelData.title;textFormat:Text.PlainText;wrapMode:Text.Wrap;color:page.theme.textMain;font.pixelSize:16;font.bold:true}
                    Label{visible:modelData.preview;text:page.tr("Предварительный релиз");font.pixelSize:11;color:page.theme.warnColor}
                    RowLayout {
                        Layout.fillWidth:true;spacing:8
                        Label{visible:card.expanded;text:page.languageLabel(card.bodyLanguage);color:page.theme.textDim;font.pixelSize:11}
                        Item{Layout.fillWidth:true}
                        NewsButton {
                            objectName:"newsRead_"+modelData.key
                            text:card.expanded?page.tr("Свернуть"):page.tr("Читать")
                            onClicked:{
                                if(card.expanded) page.expandedId=""
                                else { page.expandedId=modelData.key;page.news.markRead(modelData.key) }
                            }
                        }
                        NewsButton {
                            objectName:"newsOpen_"+modelData.key
                            text:page.tr("Открыть на GitHub")
                            onClicked:if(page.news.openRelease(modelData.key))page.news.markRead(modelData.key)
                        }
                    }
                    Loader {
                        Layout.fillWidth:true
                        active:card.expanded
                        visible:active
                        sourceComponent:ColumnLayout {
                            spacing:8
                            Rectangle{Layout.fillWidth:true;Layout.preferredHeight:1;color:page.theme.border}
                            Label{Layout.fillWidth:true;wrapMode:Text.Wrap;textFormat:Text.PlainText;color:page.theme.textMain;font.pixelSize:13;text:card.bodyText||page.tr("Текст релиза отсутствует.")}
                            Label{visible:modelData.truncated;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:page.theme.textDim;font.pixelSize:11;text:page.tr("Текст сокращён. Полная запись доступна на GitHub.")}
                        }
                    }
                }
            }
        }
    }
}
