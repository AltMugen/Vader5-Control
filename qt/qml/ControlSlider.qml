import QtQuick
import QtQuick.Controls

Slider {
    id: control
    implicitHeight: 30
    leftPadding: 8
    rightPadding: 8
    background: Rectangle {
        x: control.leftPadding
        y: (control.height - height) / 2
        width: control.availableWidth
        height: 5
        radius: 3
        color: "#364157"
        Rectangle {
            x: control.mirrored ? parent.width - width : 0
            width: parent.width * control.position
            height: parent.height
            radius: parent.radius
            color: control.enabled ? "#6caaff" : "#516681"
        }
    }
    handle: Rectangle {
        x: control.leftPadding + control.visualPosition * (control.availableWidth - width)
        y: (control.height - height) / 2
        implicitWidth: 17
        implicitHeight: 17
        radius: 9
        color: !control.enabled ? "#728098" : control.pressed ? "#9ccaff" : "#eef4ff"
        border.width: control.visualFocus ? 3 : 1
        border.color: "#589efe"
    }
}
