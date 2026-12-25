import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: card
    objectName: "globalOptionsCard"
    required property var theme
    required property var translator
    readonly property var options: bridge.globalOptions
    readonly property var values: options.values || ({})
    visible: options.visible
    Layout.fillWidth: true
    implicitHeight: body.implicitHeight + 28
    radius: 12
    color: theme.surface
    border.color: theme.border
    function tr(text) { return translator(text) }
    function field(key) { return values[key] || ({supported:false, value:0, raw:0}) }
    function canEdit(key) { return options.writable && field(key).supported && !bridge.busy }
    function sleepLabel(minutes) {
        if (minutes === 0) return tr("По умолчанию (15 мин)")
        if (minutes === 255) return tr("Без тайм-аута при связи")
        return minutes + " " + tr("мин")
    }

    Dialog {
        id: confirm
        title: card.tr("Применить общие настройки?")
        modal: true
        anchors.centerIn: Overlay.overlay
        width: 490
        height: 245
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Label {
            color: card.theme.textMain
            wrapMode: Text.WordWrap
            text: card.tr("Изменения действуют на все профили. Разрешение стиков меняет выходные отчёты, автокалибровка меняет отслеживание центра. Оставьте стики в покое и не переключайте профиль. Опции записываются по одной с резервной копией и проверкой RAM; сохраняются прошивкой позже. При ошибке перечитайте устройство, не повторяйте запись вслепую.")
        }
        onAccepted: bridge.applyGlobalOptions()
    }
    ColumnLayout {
        id: body
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: 16
        y: 14
        spacing: 8
        RowLayout {
            Layout.fillWidth: true
            Label { text: card.tr("Общие настройки"); color: card.theme.textMain; font.bold: true; font.pixelSize: 17 }
            Item { Layout.fillWidth: true }
            Label { text: "GPA6"; color: card.theme.accent; font.pixelSize: 11 }
        }
        Label {
            Layout.fillWidth: true
            color: card.options.claimed || !card.options.fresh ? card.theme.warnColor : card.theme.textDim
            wrapMode: Text.WordWrap
            font.pixelSize: 11
            text: !card.options.fresh ? card.tr("Сначала считайте актуальное состояние устройства.")
                : card.options.claimed ? card.tr("Управление занято внешней программой. Закройте её и обновите снимок.")
                : card.tr("Настройки общие для всех профилей. Изменения вступают в силу только после применения.")
        }
        GridLayout {
            Layout.fillWidth: true
            columns: card.width >= 650 ? 2 : 1
            rowSpacing: 7
            columnSpacing: 16
            Repeater {
                model: [
                    {key:"quickSwitch", title:card.tr("Быстрая смена профилей (Fn + ABXY)")},
                    {key:"localMapping", title:card.tr("Turbo / локальные переназначения")},
                    {key:"autoCenter", title:card.tr("Автокалибровка центра стиков")},
                    {key:"xinputHome", title:card.tr("Логотип как кнопка Xbox")},
                    {key:"thirdParty", title:"Allow third party"}
                ]
                delegate: CheckBox {
                    required property var modelData
                    readonly property var option: card.field(modelData.key)
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    enabled: card.canEdit(modelData.key)
                    checked: option.supported && option.value === true
                    text: modelData.title + (!option.supported ? " · " + card.tr("Не поддерживается") : "")
                    onClicked: bridge.setGlobalBool(modelData.key,checked)
                    contentItem: Label {
                        text: parent.text
                        color: card.theme.textMain
                        font.pixelSize: 12
                        leftPadding: parent.indicator.width + 6
                        verticalAlignment: Text.AlignVCenter
                        wrapMode: Text.WordWrap
                    }
                }
            }
        }
        GridLayout {
            Layout.fillWidth: true
            columns: card.width >= 650 ? 2 : 1
            rowSpacing: 7
            columnSpacing: 16
            RowLayout {
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                Label { text: card.tr("Разрешение стиков") + (!card.field("stickBits").supported ? " · " + card.tr("Не поддерживается") : ""); Layout.fillWidth: true; color: card.theme.textMain; wrapMode: Text.WordWrap }
                ComboBox {
                    id: bits
                    objectName: "globalStickBits"
                    Layout.preferredWidth: 104
                    model: ["8 bit", "9 bit", "10 bit", "11 bit", "12 bit"]
                    currentIndex: card.field("stickBits").supported ? card.field("stickBits").value - 8 : -1
                    displayText: currentIndex < 0 ? "— (" + card.field("stickBits").raw + ")" : currentText
                    enabled: card.canEdit("stickBits")
                    onActivated: bridge.setGlobalValue("stickBits",currentIndex+8)
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                Label { text: card.tr("Переход в сон"); Layout.fillWidth: true; color: card.theme.textMain; wrapMode: Text.WordWrap }
                ComboBox {
                    id: sleep
                    objectName: "globalSleepMinutes"
                    Layout.preferredWidth: 196
                    readonly property var choices: [0,1,5,15,60,180,255]
                    readonly property int currentRaw: card.field("sleepMinutes").raw
                    readonly property var allValues: choices.indexOf(currentRaw) < 0 ? choices.concat([currentRaw]) : choices
                    model: allValues.map(v=>card.sleepLabel(v))
                    currentIndex: allValues.indexOf(card.field("sleepMinutes").value)
                    enabled: card.canEdit("sleepMinutes")
                    delegate: ItemDelegate {
                        required property int index
                        required property string modelData
                        width: sleep.width
                        text: modelData
                        enabled: sleep.choices.indexOf(sleep.allValues[index]) >= 0
                        highlighted: sleep.highlightedIndex === index
                    }
                    onActivated: if (choices.indexOf(allValues[currentIndex]) >= 0) bridge.setGlobalValue("sleepMinutes",allValues[currentIndex])
                }
            }
        }
        Label {
            Layout.fillWidth: true
            color: card.theme.textDim
            font.pixelSize: 11
            wrapMode: Text.WordWrap
            text: card.tr("Сон: при потере связи — через 60 сек. Нулевое значение означает 15 мин по умолчанию. Отключение тайм-аута действует только при связи. При отключении стороннего доступа внешнее управление отзывается.")
        }
        Label {
            Layout.fillWidth: true
            color: card.theme.textDim
            font.pixelSize: 11
            wrapMode: Text.WordWrap
            text: card.tr("Разрешение меняет выходные отчёты; автокалибровка влияет на отслеживание центра. Дайте стикам покой при изменении этих параметров. Постоянное сохранение во Flash не подтверждается этим редактором.")
        }
        RowLayout {
            Layout.fillWidth: true
            ActionButton { text: card.tr("Сбросить черновик"); enabled: card.options.pending && !bridge.busy; onClicked: bridge.resetGlobalOptions() }
            Item { Layout.fillWidth: true }
            ActionButton {
                objectName: "applyGlobalOptionsButton"
                text: card.tr("Применить")
                enabled: card.options.pending && card.options.writable && !bridge.busy
                onClicked: confirm.open()
            }
        }
    }
}
