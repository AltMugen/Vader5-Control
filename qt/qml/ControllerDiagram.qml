import QtQuick

// The same three monochrome views in both the tester and mapping editor.
Item {
    id: diagram
    required property var theme
    property bool interactive: false
    property int selectedSource: -1
    property var bindingCounts: ({})
    property var pressedButtons: []
    property var axes: []
    property var triggers: []
    property bool stacked: width < 600
    property real maxSideWidth: 520
    signal sourceSelected(int source)

    readonly property real sideWidth: Math.max(0, Math.min(maxSideWidth, stacked ? width : (width-12)/2))
    readonly property real viewHeight: sideWidth*420/640
    readonly property real topWidth: Math.min(width, stacked ? sideWidth : sideWidth*1.25)
    readonly property real topHeight: topWidth*115/640
    readonly property real frontX: stacked?(width-sideWidth)/2:(width-sideWidth*2-12)/2
    readonly property real rearX: stacked?frontX:frontX+sideWidth+12
    implicitWidth: 520
    implicitHeight: (stacked ? 2*viewHeight+6 : viewHeight)+topHeight+8

    Repeater {
        model:["front","rear","top"]
        delegate: ControllerDiagramSide {
            required property string modelData
            section:modelData
            x:section==="front"?diagram.frontX:section==="rear"?diagram.rearX:(diagram.width-diagram.topWidth)/2
            y:section==="front"?0:section==="rear"?(diagram.stacked?diagram.viewHeight+6:0):(diagram.stacked?2*diagram.viewHeight+6:diagram.viewHeight)+8
            width:section==="top"?diagram.topWidth:diagram.sideWidth
            height:implicitHeight
            theme:diagram.theme
            interactive:diagram.interactive
            selectedSource:diagram.selectedSource
            bindingCounts:diagram.bindingCounts
            pressedButtons:diagram.pressedButtons
            axes:diagram.axes
            triggers:diagram.triggers
            onSourceSelected:source=>diagram.sourceSelected(source)
        }
    }
}
