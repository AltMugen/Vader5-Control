import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id:panel
    required property var theme
    required property var host
    property int selectedSection:0
    readonly property bool stick:selectedSection>=2
    readonly property int side:selectedSection%2
    readonly property var section:(stick?host.currentLayer.sticks:host.currentLayer.triggers)[side]||({enabled:false,mode:0,zones:[]})
    readonly property var masks:host.document.layerMasks||[]
    readonly property var mask:masks.find(m=>m.layer===host.layerIndex)||({known:0,suppressed:0})
    readonly property var mouse:host.document.mouse
    Layout.fillWidth:true;spacing:9
    function rawZones(){return section.zones.map(z=>stick?{low:z.low,high:z.high,sector:z.sector,action:z.action}:{low:z.low,high:z.high,action:z.action})}
    function setZones(zones,mode){let op={op:stick?"set_stick":"set_trigger",layer:host.layerIndex,side:side,enabled:zones.length>0,zones:zones};if(stick)op.mode=mode===undefined?section.mode:mode;host.op(op)}
    function updateZone(index,field,value){let z=rawZones();z[index][field]=value;setZones(z)}
    function addZone(){let z=rawZones();let fresh={low:128,high:255,action:{type:0,code:0,value:0,extra:0}};if(stick)fresh.sector=0;z.push(fresh);setZones(z)}
    function target(index){let old=section.zones[index];let zones=rawZones();let l=host.layerIndex,s=side,st=stick,m=section.mode;host.editAction("zone",old.action,0,0,0,0,65535,false,(action)=>{zones[index].action=action;let op={op:st?"set_stick":"set_trigger",layer:l,side:s,enabled:true,zones:zones};if(st)op.mode=m;host.op(op)})}
    function maskSet(bit,value){let known=mask.known,suppressed=mask.suppressed;if(value===0){known&=~bit;suppressed&=~bit}else{known|=bit;if(value===2)suppressed|=bit;else suppressed&=~bit}host.op({op:"set_layer_mask",layer:host.layerIndex,known:known,suppressed:suppressed})}
    function mouseSet(key,value){let item=mouse?{stick:mouse.stick,exclusive:mouse.exclusive,curve:mouse.curve.slice()}:{stick:0,exclusive:false,curve:[0,0,255,255,0,0,0,0,0]};item[key]=value;host.op({op:"set_mouse",mouse:item})}
    Rectangle {
        Layout.fillWidth:true;implicitHeight:zoneBody.implicitHeight+24;radius:13;color:panel.theme.surface;border.color:panel.theme.border
        ColumnLayout {
            id:zoneBody;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:12;y:12;spacing:7
            RowLayout {
                Layout.fillWidth:true
                Label{text:host.tr("Аналоговые зоны");font.bold:true;color:panel.theme.textMain;Layout.fillWidth:true}
                Repeater {
                    model:["LT","RT","LS","RS"]
                    delegate:ActionButton {required property string modelData;required property int index;text:modelData;checkable:true;checked:panel.selectedSection===index;onClicked:panel.selectedSection=index;background:Rectangle{radius:7;color:parent.checked?"#25456d":panel.theme.surfaceRaised;border.color:parent.checked?panel.theme.accent:panel.theme.border}}
                }
            }
            RowLayout {
                Layout.fillWidth:true
                Label{text:panel.section.zones.length+" / "+(panel.stick?8:4);color:panel.theme.textDim}
                ComboBox{visible:panel.stick;model:host.catalog.zoneModes||[];textRole:"label";valueRole:"id";currentIndex:panel.section.mode||0;enabled:host.writable&&panel.section.enabled;onActivated:panel.setZones(panel.rawZones(),currentValue)}
                Item{Layout.fillWidth:true}
                ActionButton {text:host.tr("Добавить зону");enabled:host.writable&&panel.section.zones.length<(panel.stick?8:4);onClicked:panel.addZone()}
            }
            Label{visible:!panel.section.enabled;text:host.tr("Зоны не заданы — родной вывод сохраняется, если не подавлен маской.");color:panel.theme.textDim;Layout.fillWidth:true;wrapMode:Text.WordWrap}
            Repeater {
                model:panel.section.zones
                delegate:ColumnLayout {
                    id:zone;required property var modelData;required property int index;Layout.fillWidth:true
                    RowLayout {
                        Layout.fillWidth:true
                        Label{text:"#"+(zone.index+1)+" · "+zone.modelData.label;color:panel.theme.textMain;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                        ActionButton {text:host.tr("Цель");enabled:host.writable;onClicked:panel.target(zone.index)}
                        ToolButton{text:"×";enabled:host.writable;onClicked:{let z=panel.rawZones();z.splice(zone.index,1);panel.setZones(z)}}
                    }
                    RowLayout {
                        Layout.fillWidth:true
                        Label{text:host.tr("От");color:panel.theme.textDim}
                        SpinBox{from:0;to:zone.modelData.high-1;value:zone.modelData.low;editable:true;enabled:host.writable;onValueModified:panel.updateZone(zone.index,"low",value)}
                        Label{text:host.tr("До");color:panel.theme.textDim}
                        SpinBox{from:zone.modelData.low+1;to:255;value:zone.modelData.high;editable:true;enabled:host.writable;onValueModified:panel.updateZone(zone.index,"high",value)}
                        ComboBox{visible:panel.stick;model:(host.catalog.sectors||[]).filter(s=>s.id<(panel.section.mode===1?8:4));textRole:"label";valueRole:"id";currentIndex:zone.modelData.sector||0;displayText:panel.stick&&currentIndex<0?"ID "+zone.modelData.sector:currentText;enabled:host.writable;onActivated:panel.updateZone(zone.index,"sector",currentValue)}
                    }
                }
            }
            Label{Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textDim;font.pixelSize:11;text:host.tr("Границы 0–255. Зона активирует цель, пока ось находится в её диапазоне. Смена слоёв из зоны не поддерживается.")}
        }
    }
    Rectangle {
        objectName:"mappingMaskCard"
        Layout.fillWidth:true;implicitHeight:maskBody.implicitHeight+24;radius:13;color:panel.theme.surface;border.color:panel.theme.border
        ColumnLayout {
            id:maskBody;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:12;y:12;spacing:7
            Label{text:host.tr("Родной вывод осей");font.bold:true;color:panel.theme.textMain}
            GridLayout {
                Layout.fillWidth:true;columns:2
                Repeater {
                    model:[{title:"LT",bit:1},{title:"RT",bit:2},{title:"LS",bit:4},{title:"RS",bit:8}]
                    delegate:RowLayout {
                        required property var modelData;Layout.fillWidth:true;Layout.preferredWidth:1
                        Label{text:modelData.title;color:panel.theme.textDim;Layout.fillWidth:true}
                        ComboBox{model:[host.tr("По умолчанию"),host.tr("Разрешить"),host.tr("Подавить")];currentIndex:!(panel.mask.known&modelData.bit)?0:(panel.mask.suppressed&modelData.bit)?2:1;enabled:host.writable;onActivated:panel.maskSet(modelData.bit,currentIndex)}
                    }
                }
            }
            Label{Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textDim;font.pixelSize:11;text:host.tr("Маска относится только к четырём аналоговым осям в выбранном слое.")}
        }
    }
    Rectangle {
        Layout.fillWidth:true;implicitHeight:mouseBody.implicitHeight+24;radius:13;color:panel.theme.surface;border.color:panel.theme.border
        ColumnLayout {
            id:mouseBody;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:12;y:12;spacing:7
            RowLayout {
                Layout.fillWidth:true
                Label{text:host.tr("Стик как мышь");font.bold:true;color:panel.theme.textMain;Layout.fillWidth:true}
                ComboBox{model:[host.tr("Выключено"),"LS","RS"];currentIndex:panel.mouse?panel.mouse.stick+1:0;enabled:host.writable;onActivated:currentIndex===0?host.op({op:"set_mouse",mouse:null}):panel.mouseSet("stick",currentIndex-1)}
                CheckBox{text:host.tr("Подавить родной стик");visible:!!panel.mouse;checked:!!panel.mouse&&panel.mouse.exclusive;enabled:host.writable;onClicked:panel.mouseSet("exclusive",checked)}
            }
            Label{visible:!!panel.mouse;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textDim;text:host.tr("Нативная кривая скорости, 9 байт:")+" "+(panel.mouse?panel.mouse.curve.join(", "):"")}
            GridLayout {
                visible:!!panel.mouse;columns:3;Layout.fillWidth:true
                Repeater {
                    model:panel.mouse?panel.mouse.curve:[]
                    delegate:RowLayout {
                        required property int modelData;required property int index;Layout.fillWidth:true
                        Label{text:["X0","Y0","X1","Y1","N","PX1","PY1","PX2","PY2"][index];color:panel.theme.textDim}
                        SpinBox{from:0;to:index===4?2:255;value:modelData;editable:true;enabled:host.writable;onValueModified:{let c=panel.mouse.curve.slice();c[index]=value;panel.mouseSet("curve",c)}}
                    }
                }
            }
            Label{Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textDim;font.pixelSize:11;text:host.tr("Настройка мыши общая для маппинга профиля. Остальные непроверенные записи XMUL сохраняются без изменений.")}
        }
    }
}
