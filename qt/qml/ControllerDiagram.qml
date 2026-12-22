import QtQuick
import QtQuick.Controls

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
    property var translator: function(s){return s}
    signal sourceSelected(int source)

    readonly property real sideWidth: Math.max(0, Math.min(maxSideWidth, stacked ? width : (width-10)/2))
    readonly property real titleHeight: Math.max(frontTitle.implicitHeight,rearTitle.implicitHeight)+3
    readonly property real frontHeight: titleHeight+sideWidth*280/520
    readonly property real rearHeight: titleHeight+sideWidth*256/520
    implicitWidth: 520
    implicitHeight: stacked ? frontHeight+rearHeight+5 : Math.max(frontHeight,rearHeight)

    Label {
        id:frontTitle
        x:diagram.stacked?(diagram.width-diagram.sideWidth)/2:(diagram.width-diagram.sideWidth*2-10)/2
        y:0;width:diagram.sideWidth
        text:diagram.translator("Передняя сторона")
        color:diagram.theme.textDim;font.pixelSize:11
        horizontalAlignment:Text.AlignHCenter
    }
    ControllerDiagramSide {
        x:frontTitle.x;y:diagram.titleHeight
        width:diagram.sideWidth;height:implicitHeight
        theme:diagram.theme
        interactive:diagram.interactive
        selectedSource:diagram.selectedSource
        bindingCounts:diagram.bindingCounts
        pressedButtons:diagram.pressedButtons
        axes:diagram.axes
        triggers:diagram.triggers
        onSourceSelected:source=>diagram.sourceSelected(source)
    }
    Label {
        id:rearTitle
        x:diagram.stacked?frontTitle.x:frontTitle.x+diagram.sideWidth+10
        y:diagram.stacked?diagram.frontHeight+5:0
        width:diagram.sideWidth
        text:diagram.translator("Задние кнопки")
        color:diagram.theme.textDim;font.pixelSize:11
        horizontalAlignment:Text.AlignHCenter
    }
    ControllerDiagramSide {
        x:rearTitle.x;y:rearTitle.y+diagram.titleHeight
        width:diagram.sideWidth;height:implicitHeight
        theme:diagram.theme
        rear:true
        interactive:diagram.interactive
        selectedSource:diagram.selectedSource
        bindingCounts:diagram.bindingCounts
        pressedButtons:diagram.pressedButtons
        axes:diagram.axes
        triggers:diagram.triggers
        onSourceSelected:source=>diagram.sourceSelected(source)
    }
}
