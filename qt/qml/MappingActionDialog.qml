import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: editor
    objectName: "mappingActionDialog"
    required property var theme
    required property var translator
    required property var catalog
    property string context: "binding"
    property var layerList: []
    property int layerIndex: 0
    property var macroList: []
    property bool simple: false
    property int selectedType: 0
    property int rawCode: 0
    property int rawValue: 0
    property int rawExtra: 0
    property int selectedWhen: 0
    property int selectedEvent: 0
    property int selectedTime: 0
    property int minTime: 0
    property int maxTime: 65535
    property var callback: null
    readonly property bool signedPair: [40,42,43].indexOf(selectedType)>=0
    readonly property bool signedCode: signedPair || selectedType===41
    readonly property var typeChoices: (catalog.types||[]).filter(t=>{
        if ((context==="step" || context==="step_hold") && [10,20,21,30].indexOf(t.id)>=0) return false
        if (context==="step_hold" && [42,43].indexOf(t.id)>=0) return false
        if (context==="zone" && [20,21].indexOf(t.id)>=0) return false
        if ([20,21].indexOf(t.id)>=0 && (layerIndex!==0 || layerList.length<2 || selectedWhen!==0)) return false
        if (t.id===30 && !macroList.some(m=>context!=="binding" || [1,4,5].indexOf(selectedWhen)<0 || m.mode===0)) return false
        if (context==="binding" && t.id===10 && [1,4,5].indexOf(selectedWhen)>=0) return false
        return true
    })
    readonly property var codeChoices: {
        if (selectedType===0 || selectedType===10) return catalog.buttons||[]
        if (selectedType===1) return catalog.keys||[]
        if (selectedType===2) return catalog.mouse||[]
        if (selectedType===3) return catalog.media||[]
        if (selectedType===20 || selectedType===21) return layerList.slice(1).map(l=>({id:l.id,label:"Shift "+l.id}))
        if (selectedType===30) return macroList.filter(m=>context!=="binding" || [1,4,5].indexOf(selectedWhen)<0 || m.mode===0).map(m=>({id:m.id,label:editor.tr("Макрос")+" #"+m.id}))
        return []
    }
    function tr(text){return translator(text)}
    function signed(v){return v>127?v-256:v}
    function openFor(kind, action, when, event, time, min, max, layer, layers, macros, basic, cb){
        context=kind; layerIndex=layer; layerList=layers; macroList=macros; simple=basic
        selectedWhen=when; selectedEvent=kind==="step_hold"?0:event; selectedTime=time; minTime=min; maxTime=max
        selectedType=action.type; rawCode=action.code;rawValue=action.value;rawExtra=action.extra
        callback=cb; open()
    }
    function selectType(type){
        if (type===selectedType) return
        selectedType=type; rawValue=0; rawExtra=0
        rawCode=type===1?4:type===30?(codeChoices.length?codeChoices[0].id:0):[20,21].indexOf(type)>=0?1:0
        if (type===10) rawValue=10
    }
    function deliver(){
        if(callback) callback({type:selectedType,code:rawCode,value:rawValue,extra:rawExtra}, selectedWhen, selectedEvent, selectedTime)
    }
    modal: true
    width: 580
    height: Math.min(540,Overlay.overlay.height-70)
    anchors.centerIn: Overlay.overlay
    title: context==="step"||context==="step_hold"?tr("Действие макроса"):context==="zone"?tr("Действие зоны"):tr("Назначение кнопки")
    standardButtons: Dialog.Ok|Dialog.Cancel
    onAccepted: deliver()
    contentItem: ScrollView {
        clip:true
        contentWidth: availableWidth
        ColumnLayout {
            width: parent.width
            spacing: 10
            RowLayout {
                visible: editor.context==="binding" && !editor.simple
                Layout.fillWidth:true
                Label {text:editor.tr("Событие");color:editor.theme.textDim;Layout.fillWidth:true}
                ComboBox {model:editor.catalog.events||[];textRole:"label";valueRole:"id";Layout.preferredWidth:290;currentIndex:editor.selectedWhen;onActivated:editor.selectedWhen=currentValue}
            }
            RowLayout {
                visible:editor.context==="step"||editor.context==="step_hold"
                Layout.fillWidth:true
                Label{text:editor.tr("Край события");color:editor.theme.textDim;Layout.fillWidth:true}
                ComboBox {model:editor.context==="step_hold"?[editor.tr("Нажать")]:[editor.tr("Нажать"),editor.tr("Отпустить")];currentIndex:editor.selectedEvent;enabled:editor.context!=="step_hold";onActivated:editor.selectedEvent=currentIndex}
                Label{text:editor.tr("Время, мс");color:editor.theme.textDim}
                SpinBox{from:editor.minTime;to:editor.maxTime;value:editor.selectedTime;editable:true;onValueModified:editor.selectedTime=value}
            }
            RowLayout {
                Layout.fillWidth:true
                Label{text:editor.tr("Цель");color:editor.theme.textDim;Layout.fillWidth:true}
                ComboBox {
                    Layout.preferredWidth:290
                    model: editor.typeChoices
                    textRole:"label";valueRole:"id"
                    currentIndex: model.findIndex(t=>t.id===editor.selectedType)
                    displayText: currentIndex<0?editor.tr("Недоступная текущая цель"):currentText
                    onActivated:editor.selectType(currentValue)
                }
            }
            RowLayout {
                visible:editor.codeChoices.length>0
                Layout.fillWidth:true
                Label{text:editor.tr("Выбор цели");color:editor.theme.textDim;Layout.fillWidth:true}
                ComboBox {
                    Layout.preferredWidth:290
                    model:editor.codeChoices;textRole:"label";valueRole:"id"
                    currentIndex:model.findIndex(t=>t.id===editor.rawCode)
                    displayText:currentIndex<0?"ID "+editor.rawCode:currentText
                    onActivated:editor.rawCode=currentValue
                }
            }
            RowLayout {
                visible:editor.selectedType===1
                Layout.fillWidth:true
                Label{text:editor.tr("USB HID код клавиши");color:editor.theme.textDim;Layout.fillWidth:true}
                SpinBox{from:0;to:255;value:editor.rawCode;editable:true;onValueModified:editor.rawCode=value}
            }
            Flow {
                visible:editor.selectedType===1
                Layout.fillWidth:true
                Layout.preferredHeight:childrenRect.height
                spacing:5
                Repeater {
                    model:["LCtrl","LShift","LAlt","LGUI","RCtrl","RShift","RAlt","RGUI"]
                    delegate:CheckBox {
                        required property string modelData
                        required property int index
                        text:modelData;checked:!!(editor.rawValue&(1<<index))
                        onClicked:editor.rawValue=checked?(editor.rawValue|(1<<index)):(editor.rawValue&~(1<<index))
                    }
                }
            }
            RowLayout {
                visible:editor.selectedType===10
                Layout.fillWidth:true
                Label{text:editor.tr("Интервал Turbo (×10 мс)");color:editor.theme.textDim;Layout.fillWidth:true}
                SpinBox{from:1;to:6553;value:Math.max(1,editor.rawValue|(editor.rawExtra<<8));editable:true;onValueModified:{editor.rawValue=value&255;editor.rawExtra=value>>8}}
            }
            RowLayout {
                visible:editor.signedCode || [44,45,46].indexOf(editor.selectedType)>=0
                Layout.fillWidth:true
                Label{text:editor.selectedType===46?editor.tr("Левый канал"):editor.selectedType===41?editor.tr("Прокрутка"):editor.signedCode?"X":editor.tr("Сила, 0–255");color:editor.theme.textDim;Layout.fillWidth:true}
                SpinBox{from:editor.signedCode?-128:0;to:editor.signedCode?127:255;value:editor.signedCode?editor.signed(editor.rawCode):editor.rawCode;editable:true;onValueModified:editor.rawCode=value&255}
            }
            RowLayout {
                visible:editor.signedPair || editor.selectedType===46
                Layout.fillWidth:true
                Label{text:editor.selectedType===46?editor.tr("Правый канал"):"Y";color:editor.theme.textDim;Layout.fillWidth:true}
                SpinBox{from:editor.signedPair?-128:0;to:editor.signedPair?127:255;value:editor.signedPair?editor.signed(editor.rawValue):editor.rawValue;editable:true;onValueModified:editor.rawValue=value&255}
            }
            Label {
                Layout.fillWidth:true;wrapMode:Text.WordWrap;color:editor.theme.textDim;font.pixelSize:11
                text:editor.tr("Изменяется только черновик. Цели и события ограничены поддерживаемым форматом прошивки.")
            }
        }
    }
}
