import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id:panel
    required property var theme
    required property var host
    property int macroIndex:0
    property int previewTime:0
    property bool playing:false
    readonly property var macros:host.currentLayer.macros||[]
    readonly property var macro:macros[Math.min(macroIndex,Math.max(0,macros.length-1))]||({id:0,mode:0,interval:0,flags:0,steps:[]})
    readonly property int duration:macro.steps.length?macro.steps[macro.steps.length-1].time:0
    Layout.fillWidth:true;spacing:9
    onVisibleChanged:if(!visible){playing=false;previewTime=0}
    onMacrosChanged:{macroIndex=Math.min(macroIndex,Math.max(0,macros.length-1));playing=false;previewTime=0}
    Connections{target:bridge;function onMappingChanged(){panel.macroIndex=Math.min(panel.macroIndex,Math.max(0,panel.macros.length-1));panel.playing=false;panel.previewTime=0}}
    Timer{interval:40;repeat:true;running:panel.playing;onTriggered:{panel.previewTime=Math.min(panel.duration,panel.previewTime+interval);if(panel.previewTime>=panel.duration)panel.playing=false}}
    function selectStep(index,insert){
        let old=insert?null:macro.steps[index]
        let min=index>0?macro.steps[index-1].time:0
        let max=insert?(index<macro.steps.length?macro.steps[index].time:65535):(index+1<macro.steps.length?macro.steps[index+1].time:65535)
        let time=old?old.time:Math.min(max,min+100)
        let l=host.layerIndex,m=macroIndex
        host.editAction(macro.mode===3?"step_hold":"step",old?old.action:{type:0,code:0,value:0,extra:0},0,old?old.event:0,time,min,max,false,(action,when,event,at)=>host.op({op:insert?"add_step":"set_step",layer:l,macro:m,step:index,event:event,time:at,action:action}))
    }
    Dialog {
        id: modeConfirm
        objectName:"macroModeConversionDialog"
        property int requestedMode:0
        property int requestedLayer:0
        property int requestedMacro:0
        property int spacingMs:50
        property var preview:({valid:false,before:[],after:[],error:"",token:""})
        width:570;height:Math.min(540,Overlay.overlay.height-70);modal:true;anchors.centerIn:Overlay.overlay;standardButtons:Dialog.Ok|Dialog.Cancel
        title:host.tr("Преобразовать последовательность?")
        function refresh(){preview=bridge.previewMacroMode(requestedLayer,requestedMacro,requestedMode,spacingMs);let button=standardButton(Dialog.Ok);if(button)button.enabled=preview.valid}
        function start(mode){requestedMode=mode;requestedLayer=host.layerIndex;requestedMacro=panel.macroIndex;spacingMs=50;refresh();open()}
        onOpened:refresh()
        onAccepted:if(preview.valid)bridge.applyMacroModeConversion(requestedLayer,requestedMacro,requestedMode,spacingMs,preview.token)
        contentItem:ColumnLayout {
            spacing:8
            Label{Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textMain;text:modeConfirm.requestedMode===3?host.tr("Удержание сохраняет только уникальные нажатия и убирает отпускания. Симуляция стиков недоступна."):host.tr("При выходе из удержания каждое нажатие станет парой нажатие/отпускание. Имена и ID сохраняются.")}
            RowLayout{Layout.fillWidth:true;Label{text:host.tr("Шаг преобразования, мс");Layout.fillWidth:true;color:panel.theme.textDim}SpinBox{from:1;to:65535;value:modeConfirm.spacingMs;editable:true;onValueModified:{modeConfirm.spacingMs=value;modeConfirm.refresh()}}}
            Label{visible:!modeConfirm.preview.valid;Layout.fillWidth:true;color:panel.theme.warnColor;wrapMode:Text.WordWrap;text:modeConfirm.preview.error||""}
            ScrollView{
                Layout.fillWidth:true;Layout.fillHeight:true;clip:true;contentWidth:availableWidth
                RowLayout{
                    width:parent.width
                    ColumnLayout{Layout.fillWidth:true;Layout.preferredWidth:1;Layout.alignment:Qt.AlignTop;Label{text:host.tr("До")+" · "+modeConfirm.preview.before.length; font.bold:true;color:panel.theme.textMain}Repeater{model:modeConfirm.preview.before;delegate:Label{required property var modelData;Layout.fillWidth:true;wrapMode:Text.WordWrap;text:modelData.time+" ms · "+(modelData.event===0?host.tr("Нажать"):host.tr("Отпустить"))+" · "+modelData.label;color:panel.theme.textDim}}}
                    ColumnLayout{Layout.fillWidth:true;Layout.preferredWidth:1;Layout.alignment:Qt.AlignTop;Label{text:host.tr("После")+" · "+modeConfirm.preview.after.length;font.bold:true;color:panel.theme.textMain}Repeater{model:modeConfirm.preview.after;delegate:Label{required property var modelData;Layout.fillWidth:true;wrapMode:Text.WordWrap;text:modelData.time+" ms · "+(modelData.event===0?host.tr("Нажать"):host.tr("Отпустить"))+" · "+modelData.label;color:panel.theme.okColor}}}
                }
            }
            Label{Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textDim;font.pixelSize:11;text:host.tr("Подтверждение меняет только черновик. До записи можно отменить изменения.")}
        }
    }
    Dialog {
        id:removeConfirm;title:host.tr("Удалить макрос?");width:410;height:170;modal:true;anchors.centerIn:Overlay.overlay;standardButtons:Dialog.Ok|Dialog.Cancel
        contentItem:Label{text:host.tr("Макрос с назначениями удалить нельзя. Сначала удалите ссылки на него.");wrapMode:Text.WordWrap;color:panel.theme.textMain}
        onAccepted:host.op({op:"remove_macro",layer:host.layerIndex,macro:panel.macroIndex})
    }
    Rectangle {
        Layout.fillWidth:true;implicitHeight:library.implicitHeight+24;radius:13;color:panel.theme.surface;border.color:panel.theme.border
        ColumnLayout {
            id:library;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:12;y:12;spacing:7
            RowLayout {
                Layout.fillWidth:true
                Label{text:host.tr("Макросы слоя")+" · "+panel.macros.length+"/16";font.bold:true;color:panel.theme.textMain;Layout.fillWidth:true}
                ActionButton {text:host.tr("Создать");enabled:host.writable&&panel.macros.length<16;onClicked:{let next=host.nextId();host.op({op:"add_macro",layer:host.layerIndex,id:next});panel.macroIndex=Math.max(0,panel.macros.length-1)}}
            }
            Label{visible:!panel.macros.length;text:host.tr("В этом слое пока нет макросов.");color:panel.theme.textDim;Layout.fillWidth:true;wrapMode:Text.WordWrap}
            Flow {
                Layout.fillWidth:true;Layout.preferredHeight:childrenRect.height;spacing:6
                Repeater {
                    model:panel.macros
                    delegate:ActionButton {
                        required property var modelData;required property int index
                        text:"#"+modelData.id+(modelData.name?" · "+modelData.name:"")+" · "+modelData.steps.length+" "+host.tr("шагов")
                        checkable:true;checked:panel.macroIndex===index
                        onClicked:{panel.macroIndex=index;panel.previewTime=0;panel.playing=false}
                        background:Rectangle{radius:7;color:parent.checked?"#25456d":panel.theme.surfaceRaised;border.color:parent.checked?panel.theme.accent:panel.theme.border}
                    }
                }
            }
        }
    }
    Rectangle {
        Layout.fillWidth:true;visible:panel.macros.length>0;implicitHeight:properties.implicitHeight+24;radius:13;color:panel.theme.surface;border.color:panel.theme.border
        ColumnLayout {
            id:properties;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:12;y:12;spacing:7
            RowLayout {
                Layout.fillWidth:true
                Label{text:host.tr("Макрос")+" #"+panel.macro.id+(panel.macro.name?" · "+panel.macro.name:"");font.bold:true;font.pixelSize:17;color:panel.theme.textMain;Layout.fillWidth:true}
                ActionButton {text:host.tr("Дублировать");enabled:host.writable&&panel.macros.length<16;onClicked:{bridge.duplicateMappingMacro(host.layerIndex,panel.macroIndex,host.layerIndex);panel.macroIndex=Math.max(0,panel.macros.length-1)}}
                ActionButton {text:host.tr("Удалить");enabled:host.writable;onClicked:removeConfirm.open()}
            }
            RowLayout {
                visible:host.document.metadataEditable===true;Layout.fillWidth:true
                Label{text:host.tr("Имя макроса");color:panel.theme.textDim}
                TextField{Layout.fillWidth:true;text:panel.macro.name||"";placeholderText:host.tr("Имя макроса");enabled:host.writable;onEditingFinished:if(text!==(panel.macro.name||""))host.op({op:"set_macro",layer:host.layerIndex,macro:panel.macroIndex,name:text})}
            }
            RowLayout {
                Layout.fillWidth:true
                Label{text:host.tr("Режим");color:panel.theme.textDim;Layout.fillWidth:true}
                ComboBox{id:modeSelector;objectName:"macroModeSelector";Layout.preferredWidth:260;model:host.catalog.modes||[];textRole:"label";valueRole:"id";currentIndex:panel.macro.mode;enabled:host.writable;onActivated:{let selected=currentValue;if((panel.macro.mode===3)!==(selected===3)){currentIndex=panel.macro.mode;modeConfirm.start(selected)}else host.op({op:"set_macro",layer:host.layerIndex,macro:panel.macroIndex,mode:selected})}}
            }
            RowLayout {
                Layout.fillWidth:true
                Label{text:host.tr("Интервал цикла, мс");color:panel.theme.textDim;Layout.fillWidth:true}
                SpinBox{from:0;to:65535;value:panel.macro.interval;editable:true;enabled:host.writable;onValueModified:host.op({op:"set_macro",layer:host.layerIndex,macro:panel.macroIndex,interval:value})}
                Label{text:"ID";color:panel.theme.textDim}
                SpinBox{from:0;to:255;value:panel.macro.id;editable:true;enabled:host.writable;onValueModified:host.op({op:"set_macro",layer:host.layerIndex,macro:panel.macroIndex,id:value})}
            }
            RowLayout {
                Layout.fillWidth:true
                visible:host.layers.length>1
                Label{text:host.tr("Копировать в слой");color:panel.theme.textDim;Layout.fillWidth:true}
                ComboBox{id:dest;model:host.layers.map(l=>l.id===0?host.tr("Основной"):"Shift "+l.id);currentIndex:host.layerIndex}
                ActionButton {text:host.tr("Копировать");enabled:host.writable&&!!host.layers[dest.currentIndex]&&host.layers[dest.currentIndex].macros.length<16;onClicked:bridge.duplicateMappingMacro(host.layerIndex,panel.macroIndex,dest.currentIndex)}
            }
            Label {Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textDim;font.pixelSize:11;text:host.tr("ID используется ссылками в текущем слое. Изменение ID обновляет ссылки, удаление связанного макроса блокируется.")}
        }
    }
    Rectangle {
        objectName:"mappingTimelineCard"
        Layout.fillWidth:true;visible:panel.macros.length>0;implicitHeight:timeline.implicitHeight+24;radius:13;color:panel.theme.surface;border.color:panel.theme.border
        ColumnLayout {
            id:timeline;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:12;y:12;spacing:7
            RowLayout {
                Layout.fillWidth:true
                Label{text:host.tr("Последовательность")+" · "+panel.macro.steps.length+"/32";font.bold:true;color:panel.theme.textMain;Layout.fillWidth:true}
                ActionButton {text:host.tr("Добавить шаг");enabled:host.writable&&panel.macro.steps.length<32;onClicked:panel.selectStep(panel.macro.steps.length,true)}
            }
            RowLayout {
                Layout.fillWidth:true
                ActionButton {text:host.mappingStatus.recording?host.tr("Остановить запись"):host.tr("Записать с геймпада");enabled:host.mappingStatus.recording||host.writable&&host.mappingStatus.recordAvailable&&panel.macro.steps.length<32;onClicked:host.mappingStatus.recording?bridge.stopMacroRecording():bridge.startMacroRecording(host.layerIndex,panel.macroIndex)}
                Label{Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textDim;font.pixelSize:11;text:host.tr("Запись до 20 секунд. В удержании сохраняются уникальные нажатия, в других режимах — полные пары. Закройте другие программы управления. Время приблизительное, возможны пропуски; LT/RT — полный ход, C/Z/M не являются выходами. Только черновик.")}
            }
            Label{visible:!!panel.macro.timelineWarning;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.warnColor;text:host.tr("В таймлайне есть непарные или повторные события нажатия. Проверьте отпускания перед записью.")}
            Label{visible:!panel.macro.steps.length;text:host.tr("Добавьте действия нажатия и отпускания.");color:panel.theme.textDim;Layout.fillWidth:true;wrapMode:Text.WordWrap}
            Repeater {
                model:panel.macro.steps
                delegate:Rectangle {
                    id:stepCard;required property var modelData;required property int index
                    Layout.fillWidth:true;implicitHeight:stepRow.implicitHeight+12;radius:7;color:panel.playing&&modelData.time<=panel.previewTime&&(index===panel.macro.steps.length-1||panel.macro.steps[index+1].time>panel.previewTime)?"#25456d":panel.theme.surfaceRaised
                    RowLayout {
                        id:stepRow;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:6;y:6;spacing:7
                        Label{text:(stepCard.index+1)+".";color:panel.theme.textDim;Layout.preferredWidth:25}
                        Label{text:stepCard.modelData.time+" ms";Layout.preferredWidth:75;color:panel.theme.textDim}
                        Label{text:stepCard.modelData.event===0?host.tr("Нажать"):host.tr("Отпустить");Layout.preferredWidth:85;color:stepCard.modelData.event===0?panel.theme.okColor:panel.theme.warnColor}
                        Label{text:stepCard.modelData.label;color:panel.theme.textMain;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                        ActionButton {text:host.tr("Изменить");enabled:host.writable;onClicked:panel.selectStep(stepCard.index,false)}
                        ToolButton{text:"+";ToolTip.visible:hovered;ToolTip.text:host.tr("Вставить перед");enabled:host.writable&&panel.macro.steps.length<32;onClicked:panel.selectStep(stepCard.index,true)}
                        ToolButton{text:"×";enabled:host.writable;onClicked:host.op({op:"remove_step",layer:host.layerIndex,macro:panel.macroIndex,step:stepCard.index})}
                    }
                }
            }
            RowLayout {
                Layout.fillWidth:true
                ActionButton {text:panel.playing?host.tr("Стоп"):host.tr("Предпросмотр");enabled:panel.macro.steps.length>0&&!bridge.busy;onClicked:{if(panel.playing){panel.playing=false}else{panel.previewTime=0;panel.playing=true}}}
                ProgressBar{Layout.fillWidth:true;from:0;to:Math.max(1,panel.duration);value:panel.previewTime}
                Label{text:panel.previewTime+" / "+panel.duration+" ms";color:panel.theme.textDim}
            }
            Label{Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textDim;font.pixelSize:11;text:host.tr("Предпросмотр воспроизводит только временную шкалу на экране. Ни кнопки, ни моторы, ни клавиатура устройства не активируются. Пересечение макросов в текущей прошивке экспериментально.")}
            Label{Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textDim;font.pixelSize:11;text:host.tr("Импорт и экспорт файлов макросов недоступны и в проверенном web-интерфейсе. Копирование между слоями доступно.")}
        }
    }
}
