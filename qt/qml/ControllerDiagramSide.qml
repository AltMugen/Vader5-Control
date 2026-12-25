import QtQuick
import QtQuick.Controls
import QtQuick.Shapes

// Controls use geometry of the original line-art, not arbitrary rectangular tags.
Item {
    id: view
    required property var theme
    property string section: "front"
    property bool interactive: false
    property int selectedSource: -1
    property var bindingCounts: ({})
    property var pressedButtons: []
    property var axes: []
    property var triggers: []
    signal sourceSelected(int source)

    readonly property real naturalHeight: section==="top"?115:420
    implicitWidth: 640
    implicitHeight: width * naturalHeight / 640
    readonly property var frontControls: [
        {key:"ls",label:"LS",id:8,x:162,y:138,w:68,h:68,r:34,axis:0},
        {key:"rs",label:"RS",id:9,x:396,y:231,w:68,h:68,r:34,axis:2},
        {key:"select",label:"▢",name:"Select",id:6,x:269,y:127,w:41,h:20,r:10,rotation:45},
        {key:"home",label:"",name:"Home",id:-1,x:320,y:82,w:54,h:48,r:12,onlyHighlight:true,path:"M294 61 L316 73 L320 86 L324 73 L346 61 L333 80 L324 92 L320 105 L315 92 L306 80 Z"},
        {key:"start",label:"≡",name:"Start",id:7,x:371,y:127,w:41,h:20,r:10,rotation:-45},
        {key:"up",label:"▲",id:10,x:238,y:200,w:32,h:48,r:5,onlyHighlight:true,
            path:"M224 184 Q238 176 252 184 L252 211 L224 211 Z"},
        {key:"left",label:"◀",id:12,x:205,y:226,w:38,h:29,r:5,onlyHighlight:true,
            path:"M190 211 L224 211 L224 241 L190 241 Q173 226 190 211 Z"},
        {key:"right",label:"▶",id:13,x:271,y:226,w:38,h:29,r:5,onlyHighlight:true,
            path:"M252 211 L286 211 Q303 226 286 241 L252 241 Z"},
        {key:"down",label:"▼",id:11,x:238,y:252,w:32,h:39,r:5,onlyHighlight:true,
            path:"M224 241 L252 241 L252 269 Q238 278 224 269 Z"},
        {key:"y",label:"Y",id:3,x:475,y:94,w:40,h:40,r:20},
        {key:"x",label:"X",id:2,x:434,y:135,w:40,h:40,r:20},
        {key:"b",label:"B",id:1,x:516,y:135,w:40,h:40,r:20},
        {key:"a",label:"A",id:0,x:475,y:176,w:40,h:40,r:20},
        {key:"c",label:"C",id:14,x:498,y:240,w:34,h:34,r:17},
        {key:"z",label:"Z",id:15,x:538,y:207,w:34,h:34,r:17}
    ]
    readonly property var rearControls: [
        {key:"m1",label:"M1",id:16,x:193,y:222,w:72,h:53,r:8,
            path:"M165 222 L183 202 Q187 198 193 201 L222 220 Q225 223 225 228 L225 239 Q225 242 219 243 L175 246 Q170 246 168 241 L162 233 Q159 228 165 222 Z"},
        {key:"m2",label:"M2",id:17,x:447,y:222,w:72,h:53,r:8,
            path:"M475 222 L457 202 Q453 198 447 201 L418 220 Q415 223 415 228 L415 239 Q415 242 421 243 L465 246 Q470 246 472 241 L478 233 Q481 228 475 222 Z"},
        {key:"m3",label:"M3",id:18,x:205,y:292,w:90,h:53,r:8,
            path:"M167 284 Q176 272 191 271 L244 271 L244 296 L205 301 Q189 303 178 316 Q174 321 168 318 Q160 315 160 307 Q160 296 167 284 Z"},
        {key:"m4",label:"M4",id:19,x:435,y:292,w:90,h:53,r:8,
            path:"M473 284 Q464 272 449 271 L396 271 L396 296 L435 301 Q451 303 462 316 Q466 321 472 318 Q480 315 480 307 Q480 296 473 284 Z"},
        {key:"fn",label:"FN",id:-1,x:280,y:312,w:52,h:19,r:9.5,font:13},
        {key:"turbo",label:"TURBO",id:-1,x:360,y:312,w:68,h:19,r:9.5,font:12}
    ]
    readonly property var topControls: [
        {key:"lt",label:"LT",id:22,x:96,y:31,w:98,h:54,r:6,trigger:0,
            path:"M41 49 Q40 23 61 12 Q74 5 94 6 L140 11 L140 49 Q116 60 49 58 Z"},
        {key:"rt",label:"RT",id:23,x:544,y:31,w:98,h:54,r:6,trigger:1,
            path:"M599 49 Q600 23 579 12 Q566 5 546 6 L500 11 L500 49 Q524 60 591 58 Z"},
        {key:"lb",label:"LB",id:4,x:96,y:77,w:94,h:29,r:8,
            path:"M48 64 Q106 64 140 54 L140 88 L100 91 Q66 88 48 64 Z"},
        {key:"rb",label:"RB",id:5,x:544,y:77,w:94,h:29,r:8,
            path:"M592 64 Q534 64 500 54 L500 88 L540 91 Q574 88 592 64 Z"},
        {key:"lm",label:interactive?"M5":"LM",id:20,x:172,y:68,w:48,h:35,r:9},
        {key:"rm",label:interactive?"M6":"RM",id:21,x:468,y:68,w:48,h:35,r:9}
    ]
    function axis(index) { return Number(axes[index] || 0) }
    function trigger(index) { return Math.max(0, Math.min(1, Number(triggers[index] || 0) / 100)) }

    Item {
        width:640; height:view.naturalHeight
        transformOrigin:Item.TopLeft
        scale:view.width/640
        Image {
            anchors.fill:parent
            source:"controller-"+view.section+".svg"
            sourceSize.width:Math.max(640,Math.round(view.width*2))
            fillMode:Image.PreserveAspectFit
            smooth:true
            mipmap:true
        }
        Repeater {
            model:view.section==="front"?view.frontControls:view.section==="rear"?view.rearControls:view.topControls
            delegate: AbstractButton {
                id:keyButton
                required property var modelData
                objectName:"diagramKey_"+modelData.key
                x:modelData.x-width/2;y:modelData.y-height/2
                width:modelData.w;height:modelData.h
                rotation:modelData.rotation||0
                text:modelData.label
                enabled:view.interactive&&modelData.id>=0
                hoverEnabled:enabled
                focusPolicy:enabled?Qt.StrongFocus:Qt.NoFocus
                Accessible.name:modelData.key==="lm"?"M5 / LM":modelData.key==="rm"?"M6 / RM":modelData.name||text
                Accessible.description:modelData.id>=0?String(modelData.id):""
                readonly property bool downNow:view.pressedButtons.indexOf(modelData.key)>=0
                readonly property bool selected:view.interactive&&modelData.id>=0&&view.selectedSource===modelData.id
                readonly property int count:Number(view.bindingCounts[modelData.id]||0)
                readonly property bool assigned:view.interactive&&count>0
                readonly property real travel:modelData.trigger===undefined?0:view.trigger(modelData.trigger)
                readonly property bool active:downNow||selected
                readonly property bool analogMoved:modelData.axis!==undefined&&Math.hypot(view.axis(modelData.axis),view.axis(modelData.axis+1))>.02
                readonly property bool emphasis:active||hovered||activeFocus||assigned||analogMoved||travel>.01
                readonly property color ink:active?"#c5e0ff":assigned||travel>.01||analogMoved?view.theme.cyan:hovered||activeFocus?view.theme.accent:"#c4cbd3"
                readonly property color wash:active?"#315a8a":hovered?"#233c55":assigned?"#1e3355":"transparent"
                onClicked:view.sourceSelected(modelData.id)
                background:Item {
                    Loader {
                        active:!!keyButton.modelData.path
                        sourceComponent:Component {
                            Shape {
                                x:-keyButton.x;y:-keyButton.y;width:640;height:view.naturalHeight
                                ShapePath {
                                    strokeWidth:keyButton.modelData.onlyHighlight&&!keyButton.emphasis?0:keyButton.emphasis?3.2:2.4
                                    strokeColor:keyButton.ink
                                    fillColor:keyButton.wash
                                    capStyle:ShapePath.RoundCap
                                    joinStyle:ShapePath.RoundJoin
                                    PathSvg {path:keyButton.modelData.path||""}
                                }
                            }
                        }
                    }
                    Rectangle {
                        visible:!keyButton.modelData.path&&(!keyButton.modelData.onlyHighlight||keyButton.emphasis)
                        readonly property int ix:keyButton.modelData.axis===undefined?0:keyButton.modelData.axis
                        readonly property bool stick:keyButton.modelData.axis!==undefined
                        readonly property real ax:view.axis(ix)
                        readonly property real ay:view.axis(ix+1)
                        readonly property real factor:Math.max(1,Math.hypot(ax,ay))
                        x:stick?9*ax/factor:0
                        y:stick?9*ay/factor:0
                        width:parent.width;height:parent.height
                        radius:keyButton.modelData.r
                        color:keyButton.wash
                        border.color:keyButton.ink
                        border.width:keyButton.emphasis?3.0:2.35
                    }
                    Rectangle {
                        visible:keyButton.travel>.001
                        x:10;y:parent.height-9
                        height:2;radius:1
                        width:(parent.width-20)*keyButton.travel
                        color:view.theme.cyan
                    }
                    Rectangle {
                        visible:keyButton.assigned
                        width:7;height:7;radius:3.5
                        anchors.right:parent.right;anchors.top:parent.top;anchors.margins:4
                        color:view.theme.cyan
                    }
                }
                contentItem:Text {
                    text:keyButton.text
                    color:keyButton.active?"#ffffff":keyButton.enabled||!view.interactive?"#e0e5eb":"#9eaab7"
                    font.pixelSize:keyButton.modelData.font|| (keyButton.modelData.label.length>3?17:21)
                    font.bold:false
                    horizontalAlignment:Text.AlignHCenter
                    verticalAlignment:Text.AlignVCenter
                }
            }
        }
    }
}
