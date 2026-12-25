import QtQuick
import QtQuick.Controls as QQC

QQC.Button {
    id: control
    hoverEnabled: true
    readonly property bool reduceMotion: typeof bridge !== "undefined" && bridge ? bridge.reducedMotion : false
    property real surfaceScale: reduceMotion ? 1 : down ? .94 : hovered && enabled ? 1.013 : 1
    property real labelScale: reduceMotion ? 1 : down ? .94 : 1
    Behavior on surfaceScale {
        NumberAnimation {
            duration: control.reduceMotion ? 0 : control.down ? 90 : 175
            easing.type: control.down ? Easing.OutCubic : Easing.OutBack
        }
    }
    Behavior on labelScale {
        NumberAnimation {
            duration: control.reduceMotion ? 0 : control.down ? 90 : 175
            easing.type: control.down ? Easing.OutCubic : Easing.OutBack
        }
    }
    Binding { target: control.background; property: "scale"; value: control.surfaceScale; when: control.background !== null }
    Binding { target: control.contentItem; property: "scale"; value: control.labelScale; when: control.contentItem !== null }
}
