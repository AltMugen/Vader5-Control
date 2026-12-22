import QtQuick
import QtQuick.Controls

// Native vector shell with accessible, independently selectable controls.
Item {
    id: view
    required property var theme
    property bool rear: false
    property bool interactive: false
    property int selectedSource: -1
    property var bindingCounts: ({})
    property var pressedButtons: []
    property var axes: []
    property var triggers: []
    signal sourceSelected(int source)

    readonly property real naturalHeight: rear ? 256 : 280
    implicitWidth: 520
    implicitHeight: width * naturalHeight / 520

    // IDs are the GPA6 input-source enum. Tester key names use SDL's
    // normalized bridge names (LM/RM are physically M5/M6).
    // Rear view mirrors the right/left physical hands.
    readonly property var frontControls: [
        {key:"lt", label:"LT", id:22, x:133,y:18,w:82,h:24, r:6, trigger:0},
        {key:"rt", label:"RT", id:23, x:387,y:18,w:82,h:24, r:6, trigger:1},
        {key:"lb", label:"LB", id:4, x:97,y:42,w:76,h:24,r:8},
        {key:"rb", label:"RB", id:5, x:423,y:42,w:76,h:24,r:8},
        {key:"lm", label:interactive?"M5":"LM", id:20, x:181,y:42,w:62,h:24,r:8},
        {key:"rm", label:interactive?"M6":"RM", id:21, x:339,y:42,w:62,h:24,r:8},
        {key:"ls", label:"LS", id:8, x:128,y:93,w:64,h:64,r:32,axis:0},
        {key:"rs", label:"RS", id:9, x:308,y:151,w:64,h:64,r:32,axis:2},
        {key:"select", label:"SELECT", id:6, x:213,y:85,w:66,h:28,r:14},
        {key:"home", label:"⌂", id:-1, x:260,y:64,w:36,h:36,r:18},
        {key:"start", label:"START", id:7, x:307,y:85,w:62,h:28,r:14},
        {key:"up", label:"↑", id:10, x:173,y:122,w:22,h:26,r:5},
        {key:"left", label:"←", id:12, x:146,y:149,w:26,h:22,r:5},
        {key:"right", label:"→", id:13, x:200,y:149,w:26,h:22,r:5},
        {key:"down", label:"↓", id:11, x:173,y:176,w:22,h:26,r:5},
        {key:"y", label:"Y", id:3, x:407,y:75,w:34,h:34,r:17},
        {key:"x", label:"X", id:2, x:374,y:108,w:34,h:34,r:17},
        {key:"b", label:"B", id:1, x:440,y:108,w:34,h:34,r:17},
        {key:"a", label:"A", id:0, x:407,y:141,w:34,h:34,r:17},
        {key:"c", label:"C", id:14, x:383,y:179,w:29,h:29,r:14.5},
        {key:"z", label:"Z", id:15, x:423,y:170,w:29,h:29,r:14.5},
        {key:"turbo", label:"TURBO", id:-1, x:222,y:200,w:69,h:24,r:8},
        {key:"fn", label:"FN", id:-1, x:298,y:200,w:48,h:24,r:8}
    ]
    readonly property var rearControls: [
        {key:"m1", label:"M1",id:16,x:137,y:88,w:72,h:36,r:14},
        {key:"m2", label:"M2",id:17,x:383,y:88,w:72,h:36,r:14},
        {key:"m3", label:"M3",id:18,x:147,y:132,w:88,h:35,r:15,rotation:-17},
        {key:"m4", label:"M4",id:19,x:373,y:132,w:88,h:35,r:15,rotation:17}
    ]
    function axis(index) { return Number(axes[index] || 0) }
    function trigger(index) { return Math.max(0, Math.min(1, Number(triggers[index] || 0) / 100)) }

    Item {
        width:520; height:view.naturalHeight
        transformOrigin:Item.TopLeft
        scale:view.width/520
        Image {
            anchors.fill:parent
            source:view.rear ? "controller-rear.svg" : "controller-front.svg"
            sourceSize.width: Math.max(520, Math.round(view.width * 2))
            fillMode:Image.PreserveAspectFit
            smooth:true
            mipmap:true
        }

        Label {
            visible:view.rear
            x:207;y:89;width:106
            text:"VADER 5 PRO"
            color:"#718096"
            font.pixelSize:11;font.letterSpacing:1.2;font.bold:true
            horizontalAlignment:Text.AlignHCenter
        }
        Repeater {
            model:view.rear ? view.rearControls : view.frontControls
            delegate: AbstractButton {
                id: keyButton
                required property var modelData
                objectName:"diagramKey_"+modelData.key
                x:modelData.x-width/2;y:modelData.y-height/2
                width:modelData.w;height:modelData.h
                rotation:modelData.rotation || 0
                text:modelData.label
                enabled:view.interactive && modelData.id>=0
                hoverEnabled:enabled
                focusPolicy:enabled?Qt.StrongFocus:Qt.NoFocus
                Accessible.name:modelData.key==="lm" ? "M5 / LM" : modelData.key==="rm" ? "M6 / RM" : text
                Accessible.description:modelData.id>=0?String(modelData.id):""
                readonly property bool downNow:view.pressedButtons.indexOf(modelData.key)>=0
                readonly property bool selected:view.interactive && modelData.id>=0 && view.selectedSource===modelData.id
                readonly property int count:Number(view.bindingCounts[modelData.id] || 0)
                readonly property bool assigned:view.interactive && count>0
                readonly property real travel:modelData.trigger===undefined?0:view.trigger(modelData.trigger)
                readonly property bool active:downNow||selected
                readonly property bool analogMoved:modelData.axis!==undefined && Math.hypot(view.axis(modelData.axis),view.axis(modelData.axis+1))>.02
                onClicked:view.sourceSelected(modelData.id)
                background:Rectangle {
                    radius:keyButton.modelData.r
                    color:keyButton.active?"#2d6dc1":keyButton.hovered?"#334c68":keyButton.assigned?"#183e4c":"#172030"
                    border.color:keyButton.active?"#c0dfff":keyButton.activeFocus?"#9cc9ff":keyButton.assigned||keyButton.analogMoved||keyButton.travel>.01?"#52c9dc":"#55647e"
                    border.width:keyButton.active || keyButton.activeFocus ? 2 : 1.3
                    Rectangle {
                        visible:keyButton.travel>.001
                        x:2;y:parent.height-5
                        height:3;radius:1.5
                        width:(parent.width-4)*keyButton.travel
                        color:"#73d7ee"
                    }
                    Rectangle {
                        // Only the analog stick thumb moves. Click state is
                        // independent and uses the same highlighted ring.
                        visible:keyButton.modelData.axis!==undefined
                        readonly property int ix: keyButton.modelData.axis===undefined?0:keyButton.modelData.axis
                        readonly property real ax:view.axis(ix)
                        readonly property real ay:view.axis(ix+1)
                        readonly property real factor:Math.max(1,Math.hypot(ax,ay))
                        x:parent.width/2-width/2 + 13*ax/factor
                        y:parent.height/2-height/2 + 13*ay/factor
                        width:parent.width-23;height:width;radius:width/2
                        color:keyButton.active?"#4288d5":"#27384d"
                        border.color:keyButton.active?"#99c6ff":"#65758c"
                        border.width:1.4
                    }
                    Rectangle {
                        visible:keyButton.assigned
                        width:9;height:9;radius:4.5
                        anchors.right:parent.right;anchors.top:parent.top;anchors.margins:2
                        color:"#63d3df";border.color:"#111925"
                    }
                }
                contentItem:Text {
                    text:keyButton.text
                    color:keyButton.active?"white":view.interactive&&keyButton.modelData.id<0?"#8794a9":"#dce6f4"
                    font.pixelSize:keyButton.modelData.label.length>3 ? 14 : 17
                    font.bold:true
                    horizontalAlignment:Text.AlignHCenter
                    verticalAlignment:Text.AlignVCenter
                }
            }
        }
    }
}
