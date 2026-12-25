import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: page
    objectName: "mappingPage"
    required property var theme
    property int layerIndex: 0
    property int sourceIndex: 16
    property int tabIndex: 0
    readonly property var mappingStatus: bridge.mappingState
    readonly property var document: bridge.mappingData
    readonly property var layers: document.layers || []
    readonly property var currentLayer: layers[layerIndex] || ({id:0,mode:0,activators:[],macros:[],triggers:[],sticks:[]})
    readonly property var catalog: bridge.mappingCatalog
    readonly property bool writable: mappingStatus.writable && !bridge.busy
    clip:true
    contentWidth:availableWidth
    ScrollBar.horizontal.policy:ScrollBar.AlwaysOff
    function tr(text){return i18n.tr(text,bridge.language)}
    function op(change){bridge.editMapping(change)}
    function editAction(kind,action,when,event,time,min,max,basic,callback){
        actionDialog.openFor(kind,action,when,event,time,min,max,layerIndex,layers,currentLayer.macros,basic,callback)
    }
    function nextId(){for(let i=0;i<256;i++)if(!currentLayer.macros.some(m=>m.id===i))return i;return -1}
    Connections {
        target:bridge
        function onMappingChanged(){if(page.layerIndex>=page.layers.length)page.layerIndex=Math.max(0,page.layers.length-1)}
        function onMappingSourceSelected(source){page.sourceIndex=source}
    }
    MappingActionDialog { id:actionDialog;theme:page.theme;translator:page.tr;catalog:page.catalog }
    Dialog {
        id: applyDialog
        title: page.tr("Применить маппинги и макросы?")
        width:500;height:260;modal:true;anchors.centerIn:Overlay.overlay;standardButtons:Dialog.Ok|Dialog.Cancel
        contentItem:Label { color:page.theme.textMain;wrapMode:Text.WordWrap;text:page.tr("Полный XMUL активного профиля будет проверен, сохранена резервная копия. НЕ переключайте профиль и не нажимайте кнопки смены профиля во время записи: в текущей прошивке возможна гонка A4. При ошибке перечитайте устройство, не повторяйте запись вслепую. A7 запрашивает сохранение; Flash не проверяется.") }
        onAccepted:bridge.applyMapping()
    }
    ColumnLayout {
        objectName:"MappingPageContent"
        x:Math.max(24,(page.availableWidth-width)/2);y:18;width:Math.max(0,Math.min(1260,page.availableWidth-48));spacing:12
        Rectangle {
            Layout.fillWidth:true;implicitHeight:head.implicitHeight+26;radius:13;color:page.theme.surface;border.color:page.theme.border
            ColumnLayout {
                id:head;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:14;y:13;spacing:7
                RowLayout {
                    Layout.fillWidth:true
                    Label{text:page.tr("Маппинги и макросы");font.bold:true;font.pixelSize:20;color:page.theme.textMain;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                    ActionButton {
                        objectName: "mappingReadButton"
                        text: page.mappingStatus.supported ? page.tr("Считать активный профиль") : page.tr("Считать с устройства")
                        enabled: !bridge.busy
                        onClicked: {
                            if (page.mappingStatus.supported) bridge.readMapping()
                            else bridge.readDevice()
                        }
                    }
                }
                Label {
                    Layout.fillWidth:true;wrapMode:Text.WordWrap;color:page.mappingStatus.ready?page.theme.textDim:page.theme.warnColor
                    objectName: "mappingAvailabilityLabel"
                    text: !page.mappingStatus.detected ? page.tr("Подключите геймпад и считайте настройки устройства, чтобы проверить поддержку маппингов и макросов.") : !page.mappingStatus.supported ? page.tr("Текущая прошивка не подтвердила поддержку маппингов и макросов GPA6."):!page.mappingStatus.ready?page.tr("Считайте маппинги активного профиля."):!page.mappingStatus.writable?page.tr("Только чтение: требуется подтверждённая прошивка, чистая LSTA и свободный сторонний доступ."):page.tr("Черновик XMUL v10 • активный профиль •")+" "+page.mappingStatus.length+" / 4096 B"
                }
                Label { visible:page.mappingStatus.ready;Layout.fillWidth:true;color:page.theme.warnColor;wrapMode:Text.WordWrap;font.pixelSize:11;text:page.tr("Экспериментально: текущая прошивка может неправильно обрабатывать пересекающиеся макросы. Предпросмотр не проверяет фактический отклик устройства.") }
            }
        }
        Label{visible:page.mappingStatus.ready&&page.document.metadataEditable===false;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:page.theme.warnColor;text:page.tr("Неизвестный формат имён сохранён без изменений; смена ID и удаление слоёв могут быть недоступны.")}
        RowLayout {
            visible:page.mappingStatus.ready&&page.document.metadataEditable===true;Layout.fillWidth:true
            Label{text:page.tr("Имя профиля");color:page.theme.textDim}
            TextField{Layout.fillWidth:true;placeholderText:page.tr("Имя профиля");text:page.document.profileName||"";enabled:page.writable;onEditingFinished:if(text!==(page.document.profileName||""))page.op({op:"set_profile_name",name:text})}
        }
        RowLayout {
            visible:page.mappingStatus.ready;Layout.fillWidth:true
            Label{text:page.tr("Слой");color:page.theme.textDim}
            Repeater {
                model:page.layers
                delegate:ActionButton {
                    required property var modelData;required property int index
                    text:index===0?page.tr("Основной"):"Shift "+modelData.id
                    checkable:true;checked:page.layerIndex===index
                    onClicked:page.layerIndex=index
                    background:Rectangle{radius:7;color:parent.checked?"#25456d":page.theme.surfaceRaised;border.color:parent.checked?page.theme.accent:page.theme.border}
                }
            }
            ToolButton{text:"+";enabled:page.writable&&page.layers.length<4;onClicked:{page.op({op:"add_layer",mode:1});page.layerIndex=page.layers.length-1}}
            ToolButton{text:"−";enabled:page.writable&&page.layerIndex>0&&page.layerIndex===page.layers.length-1;onClicked:page.op({op:"remove_layer",layer:page.layerIndex})}
            Item{Layout.fillWidth:true}
        }
        TabBar {
            visible:page.mappingStatus.ready;Layout.fillWidth:true
            currentIndex:page.tabIndex;onCurrentIndexChanged:page.tabIndex=currentIndex
            TabButton{text:page.tr("Основные");background:Rectangle{color:parent.checked?"#25456d":page.theme.surfaceRaised;border.color:parent.checked?page.theme.accent:page.theme.border;radius:7}}
            TabButton{text:page.tr("Расширенные");background:Rectangle{color:parent.checked?"#25456d":page.theme.surfaceRaised;border.color:parent.checked?page.theme.accent:page.theme.border;radius:7}}
            TabButton{text:page.tr("Макросы");background:Rectangle{color:parent.checked?"#25456d":page.theme.surfaceRaised;border.color:parent.checked?page.theme.accent:page.theme.border;radius:7}}
            TabButton{text:page.tr("Зоны и оси");background:Rectangle{color:parent.checked?"#25456d":page.theme.surfaceRaised;border.color:parent.checked?page.theme.accent:page.theme.border;radius:7}}
        }
        MappingBindings { visible:page.mappingStatus.ready&&page.tabIndex<2;theme:page.theme;host:page;basic:page.tabIndex===0 }
        MappingMacros { visible:page.mappingStatus.ready&&page.tabIndex===2;theme:page.theme;host:page }
        MappingZones { visible:page.mappingStatus.ready&&page.tabIndex===3;theme:page.theme;host:page }
        CheckBox {
            visible:page.mappingStatus.ready;enabled:page.writable;checked:page.mappingStatus.armed
            text:page.tr("Разрешить экспериментальную запись (не переключать профиль)")
            onClicked:bridge.armMapping(checked)
        }
        RowLayout {
            visible:page.mappingStatus.ready;Layout.fillWidth:true
            ActionButton {text:page.tr("Сбросить черновик");enabled:page.mappingStatus.pending&&!bridge.busy;onClicked:bridge.resetMappingDraft()}
            Item{Layout.fillWidth:true}
            ActionButton {objectName:"applyMappingButton";text:page.tr("Применить и запросить сохранение");enabled:page.writable&&page.mappingStatus.pending&&page.mappingStatus.armed;onClicked:applyDialog.open()}
        }
    }
}
