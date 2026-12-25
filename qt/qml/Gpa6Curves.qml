import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: box
    objectName: sticks ? "gpa6StickMode" : "gpa6TriggerMode"
    property bool advanced: false
    readonly property bool rawMode: !sticks || advanced
    required property var theme
    required property var rows
    required property var titles
    required property bool sticks
    required property var translator
    readonly property string section: sticks ? "sticks" : "triggers"
    readonly property var state: bridge.gpa6AxisState
    readonly property bool editable: state.writable && (!state.section || state.section === section) && !bridge.busy
    Layout.fillWidth: true
    spacing: 10

    Dialog {
        id: confirmApply
        title: box.translator("Применить кривые активного профиля?")
        modal: true
        anchors.centerIn: Overlay.overlay
        width: 490
        height: 245
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Label {
            text: box.translator("Будут изменены только выбранные кривые с резервной копией и проверкой. НЕ переключайте профиль во время записи: прошивка допускает смену между последней проверкой и A4. При ошибке не повторяйте запись вслепую. A7 запрашивает сохранение всех ожидающих изменений; Flash отдельно не проверена.")
            wrapMode: Text.WordWrap
            color: box.theme.textMain
        }
        onAccepted: bridge.applyGpa6Axes(box.section)
    }
    Label {
        Layout.fillWidth: true
        visible: !box.rows || box.rows.length !== 2
        text: box.translator("Считайте активный профиль")
        color: box.theme.textDim
        wrapMode: Text.WordWrap
    }
    RowLayout {
        Layout.fillWidth: true
        visible: box.sticks && box.rows && box.rows.length === 2
        ButtonGroup { id: modeGroup }
        ActionButton { text: box.translator("Основные"); checkable: true; checked: !box.advanced; ButtonGroup.group: modeGroup; onClicked: box.advanced = false
            background: Rectangle { radius: 7; color: parent.checked ? "#25456d" : "#1c2433"; border.color: parent.checked ? box.theme.accent : box.theme.border } }
        ActionButton { text: box.translator("Расширенные (0–255)"); checkable: true; checked: box.advanced; ButtonGroup.group: modeGroup; onClicked: box.advanced = true
            background: Rectangle { radius: 7; color: parent.checked ? "#25456d" : "#1c2433"; border.color: parent.checked ? box.theme.accent : box.theme.border } }
        Item { Layout.fillWidth: true }
    }
    Label {
        Layout.fillWidth: true
        visible: box.rows && box.rows.length === 2
        text: !box.rawMode ? box.translator("Проценты изменяют только выбранный параметр. Пресет заменяет кривую, сохраняя мёртвую зону и форму стика.") : box.translator("Нативные значения 0–255. X — вход, Y — выход; две крайние и до двух промежуточных точек. График показывает узлы, а не измеренный отклик геймпада.")
        color: box.theme.textDim
        wrapMode: Text.WordWrap
    }
    Label {
        Layout.fillWidth: true
        visible: !!box.state.section && box.state.section !== box.section
        text: box.translator("Завершите или сбросьте черновик другого раздела.")
        color: box.theme.warnColor
        wrapMode: Text.WordWrap
    }
    GridLayout {
        Layout.fillWidth: true
        columns: box.width >= 660 ? 2 : 1
        columnSpacing: 10
        rowSpacing: 10
        Repeater {
            model: box.rows || []
            delegate: Rectangle {
                id: card
                required property var modelData
                required property int index
                readonly property var row: modelData
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                Layout.alignment: Qt.AlignTop
                implicitHeight: body.implicitHeight + 28
                radius: 13
                color: box.theme.surface
                border.color: box.theme.border
                ColumnLayout {
                    id: body
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.margins: 14
                    y: 14
                    spacing: 7
                    RowLayout {
                        Layout.fillWidth:true
                        Label{text:box.titles[card.index];color:box.theme.textMain;font.pixelSize:17;font.bold:true;Layout.fillWidth:true}
                        Rectangle{
                            implicitWidth:sideTag.implicitWidth+18;implicitHeight:25;radius:7;color:box.theme.accentSoft;border.color:box.theme.border
                            Label{id:sideTag;anchors.centerIn:parent;text:box.sticks?(card.index===0?"LS":"RS"):(card.index===0?"LT":"RT");color:box.theme.accent;font.pixelSize:12;font.bold:true}
                        }
                    }
                    Label {
                        visible: !card.row.available
                        text: box.translator("Запись отсутствует или пуста; редактирование отключено.")
                        Layout.fillWidth: true
                        wrapMode: Text.WordWrap
                        color: box.theme.textDim
                    }
                    GridLayout {
                        id:curveLayout
                        Layout.fillWidth:true
                        columns:width>=490?2:1
                        columnSpacing:12;rowSpacing:10
                        Rectangle{
                            Layout.fillWidth:curveLayout.columns===1
                            Layout.preferredWidth:curveLayout.columns===1?260:184
                            Layout.minimumWidth:curveLayout.columns===1?0:165
                            Layout.preferredHeight:curveLayout.columns===1?155:190
                            Layout.alignment:Qt.AlignTop
                            visible:card.row.available
                            radius:9;color:box.theme.bg;border.color:box.theme.border
                    Canvas {
                        id: graph
                        visible: card.row.available
                        anchors.fill:parent
                        anchors.margins:7
                        property bool showRaw: box.rawMode
                        onShowRawChanged: requestPaint()
                        property var nodes: card.row.nodes
                        onNodesChanged: requestPaint()
                        onWidthChanged: requestPaint()
                        onHeightChanged: requestPaint()
                        onPaint: {
                            let ctx = getContext("2d")
                            ctx.clearRect(0,0,width,height)
                            let l=26, r=width-10, t=10, b=height-20
                            let px = x => l+(r-l)*x/255
                            let py = y => b-(b-t)*y/255
                            ctx.strokeStyle = "#334155"; ctx.lineWidth=1
                            for (let i=0;i<5;i++) {
                                ctx.beginPath(); ctx.moveTo(l,t+(b-t)*i/4); ctx.lineTo(r,t+(b-t)*i/4); ctx.stroke()
                                ctx.beginPath(); ctx.moveTo(l+(r-l)*i/4,t); ctx.lineTo(l+(r-l)*i/4,b); ctx.stroke()
                            }
                            ctx.fillStyle = "#a5b3c9"; ctx.font="10px sans-serif"
                            let maxLabel = showRaw ? "255" : "100%"
                            ctx.fillText(maxLabel,0,t+4); ctx.fillText("0",12,b+3); ctx.fillText("0",l,b+13); ctx.fillText(maxLabel,r-23,b+13)
                            if (!nodes || nodes.length < 2) return
                            ctx.beginPath(); ctx.strokeStyle="#65a4ff"; ctx.lineWidth=2.5
                            ctx.moveTo(px(nodes[0].x),py(nodes[0].y))
                            for (let n=1;n<nodes.length;n++) ctx.lineTo(px(nodes[n].x),py(nodes[n].y))
                            ctx.stroke(); ctx.fillStyle="#e4f0ff"
                            for (let node of nodes) { ctx.beginPath(); ctx.arc(px(node.x),py(node.y),3.7,0,Math.PI*2); ctx.fill() }
                        }
                    }
                        }
                        ColumnLayout {
                            Layout.fillWidth:true
                            Layout.preferredWidth:290
                            Layout.alignment:Qt.AlignTop
                            spacing:6
                    Repeater {
                        model: box.rawMode ? (card.row.nodes || []) : []
                        delegate: RowLayout {
                            id: point
                            required property var modelData
                            required property int index
                            Layout.fillWidth: true
                            Label { text: (point.index === 0 ? "S" : point.index === card.row.nodes.length-1 ? "E" : "P"+point.index); color: box.theme.textDim; Layout.preferredWidth: 22 }
                            Label { text: "X"; color: box.theme.textDim }
                            SpinBox {
                                Layout.fillWidth:true; Layout.minimumWidth:75; Layout.preferredWidth:1; Layout.preferredHeight:32
                                from: point.index === 0 ? 0 : point.index === card.row.nodes.length-1 ? Math.max(card.row.nodes[point.index-1].x, card.row.nodes[0].x+1) : card.row.nodes[point.index-1].x
                                to: point.index === card.row.nodes.length-1 ? 255 : point.index === 0 ? Math.min(card.row.nodes[1].x, card.row.nodes[card.row.nodes.length-1].x-1) : card.row.nodes[point.index+1].x
                                value: point.modelData.x; editable: true
                                enabled: box.editable
                                onValueModified: bridge.setGpa6AxisPoint(card.row.tag,point.index,"x",value)
                            }
                            Label { text: "Y"; color: box.theme.textDim }
                            SpinBox {
                                Layout.fillWidth:true; Layout.minimumWidth:75; Layout.preferredWidth:1; Layout.preferredHeight:32
                                from: 0; to: 255; value: point.modelData.y; editable: true
                                enabled: box.editable
                                onValueModified: bridge.setGpa6AxisPoint(card.row.tag,point.index,"y",value)
                            }
                            ToolButton {
                                text: "−"
                                Layout.preferredWidth: 30
                                Layout.preferredHeight: 30
                                enabled: box.editable && point.index > 0 && point.index < card.row.nodes.length-1
                                onClicked: bridge.removeGpa6AxisPoint(card.row.tag,point.index)
                                ToolTip.visible: hovered && enabled
                                ToolTip.text: box.translator("Удалить точку")
                            }
                        }
                    }
                    ActionButton {
                        visible: box.rawMode && card.row.available
                        text: box.translator("Добавить точку")
                        enabled: box.editable && card.row.nodes.length < 4
                        onClicked: bridge.addGpa6AxisPoint(card.row.tag)
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        visible: box.sticks && !box.rawMode && card.row.available
                        spacing: 5
                        Repeater {
                            model: box.sticks && !box.rawMode && card.row.available ? [
                                {key: "deadzone", title: box.translator("Мёртвая зона центра")},
                                {key: "compensation", title: box.translator("Компенсация")},
                                {key: "maxStart", title: box.translator("Начало максимума")},
                                {key: "maxOutput", title: box.translator("Максимум выхода")}] : []
                            delegate: RowLayout {
                                required property var modelData
                                readonly property var field: card.row.basic.fields[modelData.key]
                                Layout.fillWidth: true
                                Label { text: modelData.title; color: box.theme.textDim; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                                ControlSlider {
                                    id:percentSlider
                                    Layout.preferredWidth:76;Layout.minimumWidth:45;Layout.fillWidth:true
                                    from:field.min;to:field.max;stepSize:1;snapMode:Slider.SnapAlways
                                    enabled:box.editable
                                    onMoved:if(Math.round(value)!==field.value)bridge.setGpa6StickPercent(card.row.tag,modelData.key,Math.round(value))
                                }
                                Binding{target:percentSlider;property:"value";value:field.value;restoreMode:Binding.RestoreNone}
                                SpinBox {
                                    Layout.minimumWidth:116; Layout.preferredWidth:116; Layout.preferredHeight:31
                                    from: field.min; to: field.max; value: field.value; editable: true
                                    enabled: box.editable
                                    onValueModified: bridge.setGpa6StickPercent(card.row.tag, modelData.key, value)
                                }
                                Label { text: "%"; color: box.theme.textDim }
                            }
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            Label { text: box.translator("Чувствительность"); color: box.theme.textDim; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                            ComboBox {
                                id: preset
                                Layout.preferredWidth: 168
                                Layout.preferredHeight: 32
                                enabled: box.editable
                                property var keys: ["", "standard", "smooth", "fast", "dynamic", "gentle"]
                                model: [box.translator("Пользовательская"), box.translator("Стандартная"), box.translator("Плавная"), box.translator("Быстрая"), box.translator("Динамическая"), box.translator("Мягкая")]
                                currentIndex: card.row.available && card.row.basic ? Math.max(0, keys.indexOf(card.row.basic.preset)) : 0
                                delegate: ItemDelegate {
                                    required property int index
                                    required property string modelData
                                    width: preset.width
                                    text: modelData
                                    enabled: index > 0 && !!card.row.basic && card.row.basic.allowedPresets.indexOf(preset.keys[index]) >= 0
                                    highlighted: preset.highlightedIndex === index
                                }
                                onActivated: if (currentIndex > 0) bridge.selectGpa6StickPreset(card.row.tag, keys[currentIndex])
                            }
                        }
                        Label {
                            Layout.fillWidth: true
                            visible: card.row.available && !!card.row.basic && card.row.basic.allowedPresets.length < 5
                            text: box.translator("Некоторые пресеты требуют меньшей мёртвой зоны.")
                            color: box.theme.warnColor
                            font.pixelSize: 10
                            wrapMode: Text.WordWrap
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        visible: box.sticks && card.row.available
                        Label { text: box.translator("Форма стика"); color: box.theme.textDim; Layout.fillWidth: true }
                        ButtonGroup { id: shapeGroup }
                        ActionButton { text: box.translator("Круг"); checkable: true; checked: !!card.row.clamp; enabled: box.editable; ButtonGroup.group: shapeGroup; onClicked: bridge.setGpa6AxisFlag(card.row.tag, "clamp", true)
                            background: Rectangle { radius: 7; color: parent.checked ? "#25456d" : "#1c2433"; border.color: parent.checked ? box.theme.accent : box.theme.border } }
                        ActionButton { text: box.translator("Квадрат"); checkable: true; checked: !card.row.clamp; enabled: box.editable; ButtonGroup.group: shapeGroup; onClicked: bridge.setGpa6AxisFlag(card.row.tag, "clamp", false)
                            background: Rectangle { radius: 7; color: parent.checked ? "#25456d" : "#1c2433"; border.color: parent.checked ? box.theme.accent : box.theme.border } }
                    }
                    Flow {
                        Layout.fillWidth: true
                        Layout.preferredHeight: childrenRect.height
                        spacing: 3
                        visible: box.sticks && card.row.available
                        Repeater {
                            model: ["invertX", "invertY"]
                            delegate: CheckBox {
                                required property string modelData
                                text: modelData === "invertX" ? "Invert X" : "Invert Y"
                                enabled: box.editable
                                checked: !!card.row[modelData]
                                onClicked: bridge.setGpa6AxisFlag(card.row.tag, modelData, checked)
                            }
                        }
                    }
                        }
                    }
                }
            }
        }
    }
    CheckBox {
        visible: box.rows && box.rows.length === 2
        enabled: box.editable
        text: box.translator("Разрешить экспериментальную запись (не переключать профиль)")
        checked: box.state.armed === box.section
        onClicked: bridge.armGpa6Axes(box.section, checked)
    }
    RowLayout {
        Layout.fillWidth: true
        visible: box.rows && box.rows.length === 2
        ActionButton { text: box.translator("Сбросить черновик"); enabled: box.state.section === box.section && !bridge.busy; onClicked: bridge.resetGpa6Axes(box.section) }
        Item { Layout.fillWidth: true }
        ActionButton { text: box.translator("Применить и запросить сохранение"); enabled: box.editable && box.state.section === box.section && box.state.armed === box.section; onClicked: confirmApply.open() }
    }
}
