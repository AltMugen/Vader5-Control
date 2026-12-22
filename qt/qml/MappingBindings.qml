import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id:panel
    required property var theme
    required property var host
    required property bool basic
    Layout.fillWidth:true
    spacing:9
    readonly property var sourceRows: host.currentLayer.activators.map((a,i)=>({data:a,index:i})).filter(a=>a.data.source===host.sourceIndex)
    function sourceName(n){let s=host.catalog.sources||[];return s[n]?s[n].label:String(n)}
    function count(n){return host.currentLayer.activators.filter(a=>a.source===n).reduce((a,b)=>a+b.bindings.length,0)}
    function initialAction(){return {type:0,code:host.sourceIndex<14?host.sourceIndex:0,value:0,extra:0}}
    Rectangle {
        Layout.fillWidth:true;implicitHeight:layout.implicitHeight+24;radius:13;color:panel.theme.surface;border.color:panel.theme.border
        ColumnLayout {
            id:layout;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:12;y:12;spacing:7
            RowLayout {
                Layout.fillWidth:true
                Label{text:host.tr("Выберите кнопку контроллера");font.bold:true;color:panel.theme.textMain;Layout.fillWidth:true}
                Button {
                    objectName:"mappingListenButton"
                    text:host.mappingStatus.listening?host.tr("Остановить прослушивание"):host.tr("Прослушать кнопку")
                    enabled:host.mappingStatus.listening||host.writable&&host.mappingStatus.listenAvailable
                    onClicked:host.mappingStatus.listening?bridge.stopMappingListen():bridge.startMappingListen()
                }
            }
            Label{visible:host.mappingStatus.listening;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.warnColor;text:host.tr("Нажмите одну кнопку в течение 10 секунд. Закройте другие программы управления; назначение не изменяется.")}

            GridLayout {
                Layout.fillWidth:true;columns:parent.width>650?2:1;columnSpacing:14;rowSpacing:8
                Repeater {
                    model:[{title:host.tr("Передняя сторона"),cols:panel.width>850?6:4,ids:[22,4,6,7,5,23,8,10,12,13,11,9,14,2,3,0,1,15]}, {title:host.tr("Задние кнопки"),cols:3,ids:[16,17,18,19,20,21]}]
                    delegate:ColumnLayout {
                        id: sideGroup
                        required property var modelData
                        Layout.fillWidth:true;Layout.preferredWidth:1;Layout.alignment:Qt.AlignTop
                        Label{text:modelData.title;color:panel.theme.textDim;font.pixelSize:11}
                        Rectangle {
                            Layout.fillWidth:true;implicitHeight:grid.implicitHeight+16;radius:18;color:"#111827";border.color:panel.theme.border
                            GridLayout {
                                id:grid;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:8;y:8;columns:sideGroup.modelData.cols;rowSpacing:5;columnSpacing:5
                                Repeater {
                                    model:modelData.ids
                                    delegate:Button {
                                        required property int modelData
                                        text:panel.sourceName(modelData).replace("D-pad ","")+(panel.count(modelData)>0?" · "+panel.count(modelData):"")
                                        Accessible.name:panel.sourceName(modelData)
                                        Layout.fillWidth:true;Layout.preferredWidth:1;Layout.preferredHeight:30
                                        checkable:true;checked:host.sourceIndex===modelData
                                        onClicked:host.sourceIndex=modelData
                                        background:Rectangle{radius:6;color:parent.checked?"#25456d":panel.count(modelData)>0?"#1e3442":panel.theme.surfaceRaised;border.color:parent.checked?panel.theme.accent:panel.theme.border}
                                    }
                                }
                            }
                        }
                    }
                }
            }
            Label {Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textDim;font.pixelSize:11;text:host.tr("Лицевые кнопки, крестовина, LT/RT и C/Z/M1–M6 — источники. Снятие назначения возвращает родное поведение; дополнительные кнопки не являются выходными кнопками XInput. Отключение цифровой кнопки текущая прошивка не поддерживает.")}
        }
    }
    Rectangle {
        objectName:"mappingBindCard"
        Layout.fillWidth:true;implicitHeight:settings.implicitHeight+24;radius:13;color:panel.theme.surface;border.color:panel.theme.border
        ColumnLayout {
            id:settings;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:12;y:12;spacing:8
            RowLayout {
                Layout.fillWidth:true
                Label{text:panel.sourceName(host.sourceIndex);font.pixelSize:18;font.bold:true;color:panel.theme.textMain;Layout.fillWidth:true}
                Label{text:panel.count(host.sourceIndex)+" / 5";color:panel.theme.textDim}
                Button {
                    objectName:"addMappingBindingButton"
                    text:host.tr("Добавить назначение")
                    enabled:host.writable&&(panel.sourceRows.length===0?host.currentLayer.activators.length<32:panel.sourceRows[0].data.bindings.length<5)&&(!panel.basic||panel.count(host.sourceIndex)===0)
                    onClicked:{let a=panel.sourceRows.length?panel.sourceRows[0].index:-1;let layer=host.layerIndex;let source=host.sourceIndex
                        host.editAction("binding",panel.initialAction(),0,0,0,0,65535,panel.basic,(action,when)=>host.op(a<0?{op:"add_activator",layer:layer,source:source,when:when,action:action}:{op:"add_binding",layer:layer,activator:a,when:when,action:action}))}
                }
            }
            Label{visible:!panel.sourceRows.length;text:host.tr("Нет назначения — родной вывод сохраняется.");color:panel.theme.textDim;Layout.fillWidth:true;wrapMode:Text.WordWrap}
            Label{visible:panel.basic&&(panel.count(host.sourceIndex)>1||panel.sourceRows.some(a=>a.data.bindings.some(b=>b.when!==0)));text:host.tr("У кнопки расширенные события. Изменяйте их в режиме «Расширенные».");color:panel.theme.warnColor;Layout.fillWidth:true;wrapMode:Text.WordWrap}
            Repeater {
                model:panel.sourceRows
                delegate:ColumnLayout {
                    id:activator
                    required property var modelData
                    Layout.fillWidth:true
                    Repeater {
                        model:activator.modelData.data.bindings
                        delegate:RowLayout {
                            id:binding
                            required property var modelData;required property int index
                            Layout.fillWidth:true
                            Label{text:(host.catalog.events||[])[modelData.when]?.label||String(modelData.when);color:panel.theme.textDim;Layout.preferredWidth:155;wrapMode:Text.WordWrap}
                            Label{text:modelData.label;Layout.fillWidth:true;color:panel.theme.textMain;wrapMode:Text.WordWrap}
                            Button{text:host.tr("Изменить");enabled:host.writable&&(!panel.basic||panel.count(host.sourceIndex)===1&&binding.modelData.when===0);onClicked:{let a=activator.modelData.index,b=binding.index,l=host.layerIndex;host.editAction("binding",binding.modelData.action,binding.modelData.when,0,0,0,65535,panel.basic,(action,when)=>host.op({op:"set_binding",layer:l,activator:a,binding:b,when:when,action:action}))}}
                            ToolButton{text:"×";ToolTip.visible:hovered;ToolTip.text:host.tr("Восстановить штатное назначение / удалить событие");enabled:host.writable&&(!panel.basic||panel.count(host.sourceIndex)===1&&binding.modelData.when===0);onClicked:host.op(activator.modelData.data.bindings.length===1?{op:"remove_activator",layer:host.layerIndex,activator:activator.modelData.index}:{op:"remove_binding",layer:host.layerIndex,activator:activator.modelData.index,binding:binding.index})}
                        }
                    }
                }
            }
            Label{Layout.fillWidth:true;visible:!panel.basic;wrapMode:Text.WordWrap;color:panel.theme.textDim;font.pixelSize:11;text:host.tr("До 32 активаторов на слой, до 5 событий на активатор. Shift выбирается как цель основной кнопки. Долгое нажатие использует фиксированный порог прошивки. Повтор одного жеста или Toggle на кнопке не поддерживается.")}
            RowLayout {
                visible:!panel.basic;Layout.fillWidth:true
                Label{text:host.tr("Окно двойного нажатия, мс");color:panel.theme.textDim;Layout.fillWidth:true}
                SpinBox{from:0;to:65535;value:host.document.doubleMs||0;editable:true;enabled:host.writable;onValueModified:host.op({op:"set_timings",holdMs:host.document.holdMs,doubleMs:value})}
            }
        }
    }
}
