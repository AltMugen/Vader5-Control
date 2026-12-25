import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: panel
    required property var catalog
    required property var firmware
    required property var theme
    property var translator: function(s) { return s }
    function tr(s) { return translator(s) }
    readonly property var sources: ["stock", "upstream", "fork"]
    width: parent ? parent.width : 620
    implicitHeight: body.implicitHeight + 24
    radius: 12
    color: theme.surface
    border.color: theme.border

    ColumnLayout {
        id: body
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: 12
        y: 12
        spacing: 10
        Label {
            text: panel.tr("Загрузка прошивок")
            color: panel.theme.textMain; font.bold: true; font.pixelSize: 16
        }
        Label {
            Layout.fillWidth: true; wrapMode: Text.WordWrap
            color: panel.theme.textDim
            text: panel.tr("Загрузки не прошивают устройство. Перед записью обязательны обычные проверки совместимости и отдельное подтверждение.")
        }
        RowLayout {
            Layout.fillWidth: true
            ComboBox {
                id: source
                objectName: "catalogSource"
                Layout.fillWidth: true
                enabled: !panel.catalog.busy
                model: [panel.tr("Официальные Flydigi"), panel.tr("Основной проект Савелия"), panel.tr("Форк AltMugen")]
                onActivated: { panel.catalog.selectSource(panel.sources[currentIndex]); asset.currentIndex=-1 }
            }
            Button {
                objectName: "catalogRefresh"
                text: panel.tr("Обновить список")
                enabled: source.currentIndex > 0 && !panel.catalog.busy
                onClicked: panel.catalog.refresh()
            }
            BusyIndicator { running: panel.catalog.busy; visible: running; Layout.preferredWidth: 24; Layout.preferredHeight: 24 }
        }
        Label {
            Layout.fillWidth: true; wrapMode: Text.WordWrap; color: panel.theme.textDim
            text: source.currentIndex === 0
                ? panel.tr("Проверенные прямые ссылки: комплект Main 7.2.2.8, RF 1.0.4.8, USB 0.4.8.5. Официальный прямой SI и старые версии недоступны; используйте локальные файлы. SI 3.6.0.5 имеется в релизе форка.")
                : panel.tr("Версии компонентов определяются по проверенному образу. Релизы могут быть экспериментальными. Без поддерживаемых метаданных файл доступен только для ручной проверки.")
        }
        Label {
            Layout.fillWidth: true; wrapMode: Text.WordWrap; color: panel.theme.warnColor
            text: panel.tr("Для Main 7.2.2.8 нужны совместимые SI 3.6.0.5 и RF 1.0.4.8; приёмник обновляется отдельно. Перед записью проверьте версии и сохраните резервную копию.")
        }
        ComboBox {
            id: asset
            objectName: "catalogAsset"
            Layout.fillWidth: true
            enabled: !panel.catalog.busy && count > 0
            model: panel.catalog.entries
            textRole: "name"
            displayText: currentIndex < 0 ? panel.tr("Выберите компонент") : entryText(model[currentIndex])
            function entryText(item) { return item.release + " · " + item.name + (item.version ? " · " + item.version : "") }
            delegate: ItemDelegate {
                required property var modelData
                required property int index
                width: asset.width
                text: asset.entryText(modelData)
                highlighted: asset.highlightedIndex === index
            }
            onModelChanged: currentIndex = count > 0 ? 0 : -1
        }
        Label {
            Layout.fillWidth: true; wrapMode: Text.WrapAnywhere; color: panel.theme.textDim
            visible: asset.currentIndex >= 0
            text: visible ? ((asset.model[asset.currentIndex].preview ? panel.tr("Предварительный релиз") + " · " : "") +
                  (asset.model[asset.currentIndex].expectedIntegrity ? panel.tr("SHA-256 указан источником") : panel.tr("Нет доверенного SHA-256")) + "\n" + asset.model[asset.currentIndex].releaseUrl) : ""
        }
        Button {
            objectName: "catalogDownload"
            text: panel.tr("Скачать выбранный файл")
            enabled: asset.currentIndex >= 0 && !panel.catalog.busy
            onClicked: panel.catalog.downloadFile(asset.model[asset.currentIndex].key)
        }
        Label {
            Layout.fillWidth: true; wrapMode: Text.WordWrap; color: panel.theme.warnColor
            visible: panel.catalog.status === "error"
            text: panel.tr("Ошибка загрузки или списка:") + " " + panel.catalog.error
        }
        Label {
            Layout.fillWidth: true; wrapMode: Text.WrapAnywhere; color: panel.theme.textMain
            visible: panel.catalog.status === "downloaded"
            text: visible ? (panel.catalog.result.ready ? panel.tr("SHA-256 и классификация подтверждены. Требуется обычная проверка устройства.") :
                panel.catalog.result.verified ? panel.tr("SHA-256 подтверждён, но совместимость не установлена. Нельзя добавить в план записи.") : panel.tr("Непроверенный файл. Нельзя добавить в план записи.")) + "\n" + panel.catalog.result.path : ""
        }
        Button {
            objectName: "catalogUse"
            visible: panel.catalog.status === "downloaded" && !!panel.catalog.result.ready
            enabled: visible && !panel.firmware.busy && !panel.firmware.linksOnly && !(panel.firmware.nativePlan || ({})).selectionLocked
            text: panel.tr("Добавить проверенный файл в план")
            onClicked: panel.firmware.addFirmwareFiles([panel.catalog.result.path])
        }
    }
}
