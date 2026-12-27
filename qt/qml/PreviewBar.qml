import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: root
    function tr(text) {
        if (typeof i18n !== "undefined" && i18n)
            return i18n.tr(text, (typeof bridge !== "undefined" && bridge && bridge.language) ? bridge.language : "ru")
        return text
    }
    property var theme
    property var colors: []
    property bool selectable: false
    property int selectedIndex: -1
    signal channelSelected(int index)
    implicitHeight: 44

    RowLayout {
        anchors.fill: parent
        spacing: 4

        Repeater {
            model: root.colors.length
            delegate: Rectangle {
                id:channel
                objectName:"previewChannel"+index
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumWidth: 18
                radius: 5
                color: root.colors[index]
                border.width: root.selectable&&root.selectedIndex===index?2:1
                border.color: root.selectable&&root.selectedIndex===index?root.theme.accent:"#2b3244"
                activeFocusOnTab:root.selectable
                Accessible.role:Accessible.Button
                Accessible.name:root.tr("Канал ")+(index+1)
                Accessible.onPressAction:if(root.selectable)root.channelSelected(index)
                Keys.onSpacePressed:if(root.selectable)root.channelSelected(index)
                Keys.onReturnPressed:if(root.selectable)root.channelSelected(index)
                MouseArea{
                    anchors.fill:parent;enabled:root.selectable;cursorShape:Qt.PointingHandCursor
                    onClicked:root.channelSelected(index)
                }

                Label {
                    anchors.centerIn: parent
                    text: index + 1
                    color: "#ffffff"
                    opacity: 0.88
                    font.pixelSize: 10
                    font.bold: true
                }
            }
        }
    }
}
