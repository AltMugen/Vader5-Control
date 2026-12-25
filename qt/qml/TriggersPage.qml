import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: page
    function tr(text) {
        if (typeof i18n !== "undefined" && i18n)
            return i18n.tr(text, (typeof bridge !== "undefined" && bridge && bridge.language) ? bridge.language : "ru")
        return text
    }
    required property var theme
    clip: true
    contentWidth: availableWidth
    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

    property int centerLeft: 0
    property int fullLeft: 100
    property int centerRight: 0
    property int fullRight: 100

    readonly property var fieldLabels: [
        tr("Zero (параметр прошивки)"), "P1 X", "P1 Y", "P2 X", "P2 Y",
        tr("End (параметр прошивки)")
    ]

    function fields(side) {
        if (!bridge.triggersReady) return []
        var row = side === 0 ? bridge.triggersDraft.left : bridge.triggersDraft.right
        return row.fields ? row.fields : []
    }

    function fieldValue(side, index) {
        var values = page.fields(side)
        return values.length > index ? values[index] : 0
    }

    function builderCenter(side) { return side === 0 ? page.centerLeft : page.centerRight }
    function builderFull(side) { return side === 0 ? page.fullLeft : page.fullRight }
    function setBuilderCenter(side, value) {
        if (side === 0) page.centerLeft = value; else page.centerRight = value
    }
    function setBuilderFull(side, value) {
        if (side === 0) page.fullLeft = value; else page.fullRight = value
    }

    ColumnLayout {
        objectName: "TriggersPageContent"
        width: Math.max(0, Math.min(1120,page.availableWidth - 48))
        x: Math.max(24,(page.availableWidth-width)/2)
        y: 20
        spacing: 12

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: triggerHead.implicitHeight + 30
            radius: 14
            color: page.theme.surface
            border.color: page.theme.border

            ColumnLayout {
                id: triggerHead
                x: 18
                y: 15
                width: parent.width - 36
                spacing: 9

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    Label {
                        text: tr("Триггеры")
                        color: page.theme.textMain
                        font.pixelSize: 19
                        font.bold: true
                    }
                    Rectangle {
                        radius: 7
                        color: "#1c2334"
                        border.color: page.theme.border
                        implicitWidth: expBadge2.implicitWidth + 14
                        implicitHeight: 24
                        Label {
                            id: expBadge2
                            anchors.centerIn: parent
                            text: tr("Экспериментальная настройка")
                            color: page.theme.warnColor
                            font.pixelSize: 10
                        }
                    }
                    Item { Layout.fillWidth: true }
                    ActionButton {
                        text: tr("Считать активный профиль")
                        enabled: bridge.inputReadAvailable && !bridge.busy
                        onClicked: bridge.readTriggers()
                        background: Rectangle {
                            radius: 9
                            color: parent.enabled ? page.theme.accent : "#1f2e44"
                        }
                        contentItem: Label {
                            text: parent.text
                            color: parent.enabled ? "#0b1624" : "#7f93ad"
                            font.bold: true
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                            leftPadding: 14
                            rightPadding: 14
                        }
                    }
                }

                Label {
                    Layout.fillWidth: true
                    text: bridge.gpa6Input ? bridge.gpa6InputReason : (bridge.betaReason || bridge.triggersStatus)
                    color: bridge.inputReadAvailable ? page.theme.textMain : page.theme.warnColor
                    font.pixelSize: 12
                    wrapMode: Text.WordWrap
                }
                Label {
                    visible: !bridge.gpa6Input
                    Layout.fillWidth: true
                    text: tr("Настройки записываются в память активного профиля; другие параметры профиля не меняются. Кривые триггеров попадают в общий обработанный буфер, включая расширенный ввод Native SDL.")
                    color: page.theme.textDim
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                }
            }
        }

        Gpa6Curves {
            visible: bridge.gpa6Input
            theme: page.theme
            rows: bridge.gpa6InputData.triggers || []
            titles: [tr("Левый триггер · LT"), tr("Правый триггер · RT")]
            sticks: false
            translator: page.tr
        }

        GridLayout {
            visible: !bridge.gpa6Input
            Layout.fillWidth: true
            columns: page.availableWidth < 850 ? 1 : 2
            opacity: bridge.betaReadAvailable ? 1.0 : 0.62
            columnSpacing: 14
            rowSpacing: 14
            Repeater {
                model: [
                    {"side": 0, "title": tr("Левый триггер · LT")},
                    {"side": 1, "title": tr("Правый триггер · RT")}
                ]
                delegate: Rectangle {
                    required property var modelData
                    property int sideIndex: modelData.side
                    Layout.fillWidth: true
                    Layout.preferredWidth: 380
                    implicitHeight: triggerColumn.implicitHeight + 30
                    radius: 13
                    color: page.theme.surface
                    border.color: page.theme.border

                    ColumnLayout {
                        id: triggerColumn
                        x: 16
                        y: 14
                        width: parent.width - 32
                        spacing: 8

                        Label {
                            text: modelData.title
                            color: page.theme.textMain
                            font.pixelSize: 15
                            font.bold: true
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            Label { text: tr("Центр шаблона %"); color: page.theme.textDim; font.pixelSize: 11 }
                            SpinBox {
                                id: triggerCenterSpin
                                Layout.fillWidth: true
                                from: 0
                                to: 99
                                editable: true
                                enabled: bridge.triggersReady && !bridge.busy
                                onValueModified: page.setBuilderCenter(sideIndex, value)
                            }
                            Label { text: tr("Полный ход %"); color: page.theme.textDim; font.pixelSize: 11 }
                            SpinBox {
                                id: triggerFullSpin
                                Layout.fillWidth: true
                                from: 1
                                to: 100
                                editable: true
                                enabled: bridge.triggersReady && !bridge.busy
                                onValueModified: page.setBuilderFull(sideIndex, value)
                            }
                            Binding {
                                target: triggerCenterSpin
                                property: "value"
                                value: page.builderCenter(sideIndex)
                                restoreMode: Binding.RestoreNone
                            }
                            Binding {
                                target: triggerFullSpin
                                property: "value"
                                value: page.builderFull(sideIndex)
                                restoreMode: Binding.RestoreNone
                            }
                        }

                        ActionButton {
                            text: tr("Линейная")
                            enabled: bridge.triggersReady && !bridge.busy
                            onClicked: bridge.setTriggerTemplate(sideIndex, page.builderCenter(sideIndex), page.builderFull(sideIndex))
                        }

                        Label {
                            Layout.fillWidth: true
                            text: tr("Шкала профиля 0–255. Начальный порог должен быть меньше конечного; точки X — внутри диапазона, X и Y — по возрастанию. Изменённая кривая становится пользовательской.")
                            color: page.theme.textDim
                            font.pixelSize: 10
                            wrapMode: Text.WordWrap
                        }

                        Repeater {
                            model: page.fieldLabels
                            delegate: RowLayout {
                                required property string modelData
                                required property int index
                                Layout.fillWidth: true
                                spacing: 8
                                Label {
                                    Layout.fillWidth: true
                                    text: modelData
                                    color: page.theme.textDim
                                    font.pixelSize: 11
                                    wrapMode: Text.WordWrap
                                }
                                SpinBox {
                                    id: triggerFieldSpin
                                    from: 0
                                    to: 255
                                    editable: true
                                    enabled: bridge.triggersReady && !bridge.busy
                                    onValueModified: bridge.setTriggerField(sideIndex, index, value)
                                }
                                Binding {
                                    target: triggerFieldSpin
                                    property: "value"
                                    value: page.fieldValue(sideIndex, index)
                                    restoreMode: Binding.RestoreNone
                                }
                            }
                        }

                        Label {
                            Layout.fillWidth: true
                            visible: page.fieldValue(sideIndex, 0) !== 0
                            text: tr("Ненулевой Zero может давать скачок выходного значения в этой прошивке. Для обычной мёртвой зоны используй шаблон выше.")
                            color: page.theme.warnColor
                            font.pixelSize: 10
                            wrapMode: Text.WordWrap
                        }
                    }
                }
            }
        }

        RowLayout {
            visible: !bridge.gpa6Input
            Layout.fillWidth: true
            spacing: 10
            ActionButton {
                text: tr("Применить настройки")
                enabled: bridge.triggersReady && !bridge.busy
                onClicked: bridge.applyTriggers()
                background: Rectangle {
                    radius: 9
                    color: parent.enabled ? page.theme.accent : "#1f2e44"
                }
                contentItem: Label {
                    text: parent.text
                    color: parent.enabled ? "#0b1624" : "#7f93ad"
                    font.bold: true
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    leftPadding: 14
                    rightPadding: 14
                }
            }
            ActionButton {
                text: tr("Вернуть исходные")
                enabled: bridge.triggersReady && !bridge.busy
                onClicked: bridge.restoreTriggers()
            }
            Item { Layout.fillWidth: true }
            Label {
                text: tr("Запись в память активного профиля · формат 7.1")
                color: page.theme.textDim
                font.pixelSize: 11
            }
        }

        Item { Layout.preferredHeight: 16 }
    }
}
