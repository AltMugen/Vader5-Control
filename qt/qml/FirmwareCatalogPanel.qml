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
    readonly property var selected: asset.currentIndex >= 0 && asset.currentIndex < asset.count ? asset.model[asset.currentIndex] : ({})
    readonly property int reviewedPreview: selected.reviewedPreview || 0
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
            ActionButton {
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
        // Descriptions are bound to an audited release tag and exact digest,
        // never the mutable fork default branch or current PR head.
        Rectangle {
            Layout.fillWidth: true
            visible: source.currentIndex === 2
            radius: 8
            color: panel.theme.surfaceRaised
            border.color: panel.theme.warnColor
            implicitHeight: forkInfo.implicitHeight + 20
            ColumnLayout {
                id: forkInfo
                anchors.left: parent.left; anchors.right: parent.right; anchors.margins: 10
                y: 10; spacing: 7
                Label {
                    Layout.fillWidth: true; wrapMode: Text.WordWrap
                    color: panel.theme.warnColor; font.bold: true
                    text: panel.tr("Экспериментальный форк, не основной релиз. Неудачная запись может вывести устройство из строя. Прошивка на ваш риск.")
                }
                Label {
                    Layout.fillWidth: true; wrapMode: Text.WordWrap; color: panel.theme.textDim
                    text: panel.reviewedPreview === -1
                        ? panel.tr("Выбранный SI 3.6.0.5 — неизменённый заводской образ, не кастом. SI research (PR #5) опубликован только как исходный код, не как готовая прошивка.")
                        : panel.reviewedPreview > 0
                          ? panel.tr("Проверенные отличия выбранного релиза от upstream master на 25.12.2026 (504e6c5). PR #3 тогда ещё не был влит. Версии компонентов не менялись.") + "\n" + panel.tr("Коммит релиза:") + " " + panel.selected.sourceCommit.substring(0,12)
                          : panel.tr("Для выбранного образа подробный перечень отличий не проверен. Не переносите возможности из другой версии или ветки; прочитайте описание этого релиза.")
                }
                CheckBox {
                    id: details
                    objectName: "catalogForkDetails"
                    visible: panel.reviewedPreview > 0
                    text: panel.tr("Подробнее: отличия Main, RF, приёмника и SI")
                }
                Label {
                    objectName: "catalogForkMatrix"
                    Layout.fillWidth: true; wrapMode: Text.WordWrap; color: panel.theme.textMain
                    visible: details.checked && panel.reviewedPreview > 0
                    text: (panel.tr("Main · Preview 1+: для проприетарного канала Flydigi применён принцип надёжной повторной отправки stop из штатного Xbox-канала: при занятой очереди повтор не расходуется и ждёт готовности UART, чтобы не потерять остановку вибрации; раздельная grip-linked вибрация LT/RT; исправление осей EF; автономные анимации, 10 RGB-каналов, реакции на кнопки, триггеры, наклон и заряд; два проверяемых банка настроек; меньше работы в RGB и быстрые подтверждаемые SPI-передачи; кэш заголовков профилей. Штатные режимы подсветки сохранены.")
                        + "\n\n" + panel.tr("RF / USB · Preview 1+: сохраняет команды остановки вибрации при заполнении очередей, исключает устаревшие эффекты после смены связи, повторяет остановки при занятом UART.")
                        + (panel.reviewedPreview >= 2 ? "\n\n" + panel.tr("Main · Preview 2+: ограниченное восстановление IMU при выбросах, изменение порядка чтения SPI без дополнительной задержки, повтор XInput-отчёта при занятом USB.") + "\n\n" + panel.tr("RF / USB · Preview 2+: полное сравнение пакетов, корректное сообщение переполнения и учёт повторов только после успешной постановки в очередь.") : "")
                        + (panel.reviewedPreview >= 3 ? "\n\n" + panel.tr("Main · Preview 3: восстановлены четыре независимых канала V2 (0x12) с исходным масштабированием и 30 мс стартовым усилением триггеров; отдельный HCFG на профиль: Auto / Game only / Grip-linked / Off. Обычная XInput/BA и штатные настройки остаются.") + "\n\n" + panel.tr("RF / USB · Preview 3: передаёт все четыре канала V2, повторяет только актуальное состояние, чередует вибрацию с управляющими пакетами. Неудерживаемый бесконечно эффект: защитный таймер 2250 мс.") : "")
                        + "\n\n" + panel.tr("SI · Во всех трёх preview: заводская 3.6.0.5 без изменений; исследовательские исходники SI не являются релизом для прошивки.")
                        + "\n\n" + panel.tr("Ограничения: тесты на одном физическом геймпаде под Linux; Windows-прошивка, длительные нагрузки, Steam в реальной игре, Bluetooth и Switch не проверены полностью. Для независимой V2-вибрации используйте согласованный комплект Preview 3."))
                }
                ActionButton {
                    text: panel.tr("Открыть описание выбранного релиза")
                    enabled: !!panel.selected.releaseUrl
                    onClicked: Qt.openUrlExternally(panel.selected.releaseUrl)
                }
            }
        }
        ActionButton {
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
        ActionButton {
            objectName: "catalogUse"
            visible: panel.catalog.status === "downloaded" && !!panel.catalog.result.ready
            enabled: visible && panel.catalog.result.asset.key === panel.selected.key && !panel.firmware.busy && !panel.firmware.linksOnly && !(panel.firmware.nativePlan || ({})).selectionLocked
            text: panel.tr("Добавить проверенный файл в план")
            onClicked: panel.firmware.addFirmwareFiles([panel.catalog.result.path])
        }
    }
}
