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
    readonly property var sources: ["stock", "fork", "upstream"]
    readonly property var selected: versions.currentIndex >=0 && versions.currentIndex < versions.count ? versions.model[versions.currentIndex] : ({})
    readonly property int reviewedPreview: selected.reviewedPreview || 0
    readonly property var plan: firmware.nativePlan || ({})
    readonly property bool operationBusy: !!firmware.busy || !!firmware.externalPending || !!plan.busy
    readonly property bool locked: operationBusy || !!plan.selectionLocked
    readonly property bool haveFiles: (plan.files || []).length > 0
    readonly property var stages: plan.stages || []
    readonly property bool receiverReconnect: stages.some(s=>s.chip==="dongle"&&s.status==="reconnect") && !stages.some(s=>s.chip!=="dongle"&&["matched","done"].indexOf(s.status)<0)
    readonly property bool allComplete: !!plan.inspected && !plan.uncertain && !plan.selectionLocked && !(plan.missing||[]).length && stages.length>0 && stages.every(s=>["matched","done"].indexOf(s.status)>=0)
    property var keys: []
    property bool pendingKit: false
    property string phase: ""
    property string workflowMessage: ""
    property string loadedRelease: ""
    property string loadedSource: ""
    property var loadedComponents: []
    // The catalog badge describes the chosen/downloaded kit, never the
    // installed firmware. If the user edits its images manually, do not
    // keep showing a misleading source from the previous kit.
    readonly property var firmwareImages: (plan.files || []).filter(f=>["main","rf","si-target","dongle"].indexOf(f.role)>=0)
    readonly property bool loadedProvenanceMatches: loadedComponents.length>0 && firmwareImages.length===loadedComponents.length && loadedComponents.every(a=>firmwareImages.some(f=>f.role===a.role && f.sha256===a.digest))
    readonly property string displayedSource: haveFiles ? (loadedProvenanceMatches ? loadedSource : "") : (catalog.source || "")
    function sourceOption(key) {
        if(key==="stock")return tr("Заводская Flydigi (сток)")
        if(key==="fork")return tr("AltMugen — кастом")
        if(key==="upstream")return tr("savely-krasovsky — кастом")
        return ""
    }
    function sourceTitle(key) {
        if(key==="stock")return tr("Заводская Flydigi")
        if(key==="fork")return tr("AltMugen · Кастомная прошивка")
        if(key==="upstream")return tr("savely-krasovsky · Кастомная прошивка")
        return tr("Комплект изменён вручную")
    }
    function sourceDescription(key) {
        if(key==="stock")return tr("Оригинальные образы без изменений. Зеркало AltMugen.")
        if(key==="fork")return tr("Неофициальная сборка: исправления, оптимизации и дополнительные функции (подсветка, вибрация и др.). SI — штатная.")
        if(key==="upstream")return tr("Неофициальная сборка savely-krasovsky: исправления и оптимизации с поведением, близким к заводскому. SI выбирается отдельно.")
        return tr("Источник текущего комплекта не подтверждён каталогом. Проверьте происхождение каждого файла.")
    }
    onHaveFilesChanged: if(!haveFiles) {loadedRelease="";loadedSource="";loadedComponents=[];loadedFactoryMirror=false}
    property bool loadedFactoryMirror: false
    property bool includeFactorySI: false
    readonly property var effectiveMissing: (selected.missing||[]).filter(r=>r!=="si-target"||!includeFactorySI)
    function selectDefault() { keys=(selected.components || []).map(x=>x.key);includeFactorySI=false }
    onSelectedChanged: if (!catalog.busy && !pendingKit && phase==="") selectDefault()
    onVisibleChanged: if (!visible && !pendingKit) phase=""
    function roleText(s) { return s==="main"?"Main":s==="rf"?"RF":s==="si-target"?"SI":s==="dongle"?tr("USB-приёмник"):s }
    function toggleKey(key,checked) {
        let copy=keys.slice(); const idx=copy.indexOf(key)
        if (checked && idx<0) copy.push(key)
        else if (!checked && idx>=0) copy.splice(idx,1)
        keys=copy
    }
    function prepareChecks() {
        if (!visible || operationBusy || !haveFiles || phase!=="") return
        if (!plan.binaryPinned) firmware.usePinnedNativeBinary()
        if (!firmware.nativePlan.canInspect) { workflowMessage=tr("Встроенный инструмент недоступен. Проверьте подключение и повторите подготовку здесь."); return }
        workflowMessage=tr("Считывание версий устройства…")
        phase="inspect"
        if (plan.retryStep) firmware.retryFirmwareStep(); else firmware.inspectFirmwarePlan()
    }
    function advance() {
        if (!phase || operationBusy) return
        if (firmware.error) {phase=""; workflowMessage=tr("Автоподготовка остановлена: проверьте сообщение ниже.");return}
        if (phase==="inspect" || phase==="loader") {
            if (!plan.inspected) { phase="";workflowMessage=tr("Не удалось подтвердить версии устройства. Проверьте подключение и повторите подготовку.");return }
            if (plan.uncertain) { phase="";workflowMessage="";return }
            if ((plan.missing || []).indexOf("loader")>=0 && phase!=="loader") {phase="loader";workflowMessage=tr("Подготовка служебного компонента SI…");firmware.prepareSILoader();return}
            if (plan.canDryRun) {phase="dry";workflowMessage=tr("Проверка следующего компонента без записи…");firmware.dryRunFirmwarePlan();return}
            phase=""
            if(allComplete)workflowMessage=tr("Все выбранные компоненты проверены. Дополнительная запись не требуется.")
            else if(receiverReconnect)workflowMessage=tr("Геймпад готов. Отключите кабель, подключите только USB-приёмник, включите и спарьте геймпад, затем нажмите кнопку проверки.")
            else workflowMessage=tr("Проверьте план ниже. Если комплект неполный, очистите его и выберите нужные файлы здесь.")
        } else if (phase==="dry") {phase="";workflowMessage=plan.siAdminNeeded?"":plan.canFlash?tr("Проверки пройдены. Запись запускается только отдельным подтверждением ниже."):tr("Автоподготовка остановлена: проверьте сообщение ниже.")}
    }
    Timer { running: panel.visible && panel.phase!==""; repeat:true; interval:150; onTriggered:panel.advance() }
    Connections {
        target:panel.firmware
        function onNativeTerminalFinished(chip,exitCode) {
            if(!panel.visible || !panel.haveFiles) return
            panel.phase=""
            if(exitCode!==0) {
                panel.workflowMessage=(panel.plan.siPrewriteResult||panel.plan.siPostwriteResult)?"":panel.tr("Запись не подтверждена. Автоматическое продолжение остановлено; проверьте журнал и состояние устройства.")
                return
            }
            // Verified exit 0 only; next check is read-only. The next write
            // remains disabled until its own verified dry-run and user dialog.
            panel.workflowMessage=panel.tr("Компонент завершён. Повторно считываем версии…")
            Qt.callLater(panel.prepareChecks)
        }
    }
    Connections {
        target:panel.catalog
        function onChanged() {
            if (!panel.pendingKit || panel.catalog.busy) return
            if (panel.catalog.status==="error" || panel.catalog.status==="cancelled") {panel.pendingKit=false; return}
            if (panel.catalog.status!=="kit-ready") return
            panel.pendingKit=false
            if (panel.haveFiles || panel.locked) {panel.workflowMessage=panel.tr("Комплект скачан. Очистите предыдущий план и повторите подготовку.");return}
            const result=panel.catalog.result
            panel.firmware.addFirmwareFiles(result.paths)
            if (!panel.haveFiles || panel.firmware.error) {panel.workflowMessage=panel.tr("Автоподготовка остановлена: проверьте сообщение ниже.");return}
            panel.loadedRelease=result.release
            panel.loadedSource=result.source
            panel.loadedComponents=result.components || []
            panel.loadedFactoryMirror=!!result.factoryMirror
            Qt.callLater(panel.prepareChecks)
        }
    }
    width: parent ? parent.width : 620
    implicitHeight: body.implicitHeight + 24
    radius: 12; color: theme.surface; border.color: theme.border
    ColumnLayout {
        id:body;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:12;y:12;spacing:10
        ColumnLayout {
        Layout.fillWidth:true;visible:!panel.haveFiles;spacing:10
        Label {text:panel.tr("1. Выберите комплект");color:panel.theme.textMain;font.bold:true;font.pixelSize:17}
        Label {Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textDim;text:panel.tr("Скачайте совместимые образы одного источника и версии. Программа проверит SHA-256, подготовит план и выполнит проверку без записи.")}
        RowLayout {
            Layout.fillWidth:true
            ComboBox {id:source;objectName:"catalogSource";Layout.fillWidth:true;enabled:!panel.catalog.busy&&!panel.locked&&!panel.haveFiles;
                model:panel.sources
                currentIndex:panel.sources.indexOf(panel.catalog.source)
                displayText:panel.sourceOption(panel.catalog.source)
                delegate:ItemDelegate {required property string modelData;required property int index;width:source.width;text:panel.sourceOption(modelData);highlighted:source.highlightedIndex===index}
                onActivated:{panel.catalog.selectSource(panel.sources[currentIndex]);if(panel.catalog.source!=="stock")panel.catalog.refresh()}}
            ActionButton {objectName:"catalogRefresh";text:panel.tr("Обновить список");enabled:panel.catalog.source!=="stock"&&!panel.catalog.busy&&!panel.locked&&!panel.haveFiles;onClicked:panel.catalog.refresh()}
            BusyIndicator{running:panel.catalog.busy;visible:running;Layout.preferredWidth:24;Layout.preferredHeight:24}
            ActionButton { objectName:"catalogCancel";text:panel.tr("Отменить загрузку");visible:panel.catalog.busy;enabled:panel.catalog.status!=="cancelling";onClicked:panel.catalog.cancel() }
        }
        Label {objectName:"catalogRetryStatus";visible:panel.catalog.busy&&(panel.catalog.retryAttempt>0||panel.catalog.status==="cancelling");Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.warnColor;text:panel.catalog.status==="cancelling"?panel.tr("Отмена сетевой операции…"):panel.tr("Временный сбой сети. Повтор запроса")+" "+panel.catalog.retryAttempt+" / "+panel.catalog.retryTotal}
        ComboBox {
            id:versions;objectName:"catalogKitVersion";Layout.fillWidth:true;model:panel.catalog.kits;textRole:"label";enabled:count>0&&!panel.catalog.busy&&!panel.locked&&!panel.haveFiles
            displayText:currentIndex<0?panel.tr("Выберите версию"):currentText
            onCountChanged: if(count>0 && currentIndex<0) currentIndex=0
            onCurrentIndexChanged: if(!panel.catalog.busy)panel.selectDefault()
        }
        }
        Rectangle {
            objectName:"catalogProvenanceBadge";Layout.fillWidth:true
            implicitHeight:provenanceBody.implicitHeight+20;radius:8
            color:panel.displayedSource==="stock" || !panel.displayedSource ? panel.theme.surfaceRaised : panel.theme.accentSoft
            border.color:panel.displayedSource==="stock" || !panel.displayedSource ? panel.theme.border : panel.theme.accent
            ColumnLayout {
                id:provenanceBody;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:10;y:10;spacing:4
                Label { objectName:"catalogProvenanceTitle";Layout.fillWidth:true;wrapMode:Text.WordWrap;font.bold:true;color:panel.theme.textMain;text:panel.sourceTitle(panel.displayedSource) }
                Label { objectName:"catalogProvenanceDescription";Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textDim;text:panel.sourceDescription(panel.displayedSource) }
            }
        }
        GridLayout {
            visible:!panel.haveFiles;Layout.fillWidth:true;columns:width>680?2:1;columnSpacing:8;rowSpacing:8
            Repeater {
            model:panel.selected.components || []
            delegate:Rectangle {
                required property var modelData
                Layout.fillWidth:true;Layout.preferredWidth:1;implicitHeight:componentRow.implicitHeight+10;radius:7;color:panel.theme.surfaceRaised;border.color:panel.theme.border
                RowLayout {id:componentRow;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:6;y:6
                    CheckBox {text:panel.roleText(modelData.role);checked:panel.keys.indexOf(modelData.key)>=0;enabled:!panel.catalog.busy&&!panel.locked&&!panel.haveFiles;onToggled:panel.toggleKey(modelData.key,checked)}
                    Label {Layout.fillWidth:true;text:(modelData.version||panel.tr("После проверки"))+(modelData.reviewedPreview===-1?" · "+panel.tr("Заводская"):"");ToolTip.visible:hover.hovered;ToolTip.text:modelData.name;color:panel.theme.textMain;wrapMode:Text.WrapAnywhere;HoverHandler{id:hover}}
                    Label {text:panel.tr("SHA-256");color:panel.theme.okColor;font.pixelSize:11}
                }
            }
        }
        }
        ColumnLayout {
        Layout.fillWidth:true;visible:!panel.haveFiles;spacing:10
        Label {
            objectName:"catalogRollbackWarning";visible:!!panel.selected.rollback;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.warnColor
            text:panel.tr("Откат 7.1.5.4: сначала Main, затем штатная SI 3.5.1.8. RF и USB-приёмник остаются без изменений; это не полный заводской откат. Исторические RF и приёмник доступны в зеркале только для справки, их автоматический откат не поддерживается.")
        }
        Repeater {
            model:panel.selected.referenceComponents || []
            delegate:Label {
                required property var modelData
                Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textDim
                text:panel.roleText(modelData.role)+" "+modelData.version+" · "+panel.tr("Только для справки; запись недоступна")
            }
        }
        CheckBox {
            objectName:"catalogFactorySIMirror";visible:!!panel.selected.factoryMirrorAvailable
            enabled:!panel.catalog.busy&&!panel.locked&&!panel.haveFiles
            checked:panel.includeFactorySI
            text:panel.tr("Добавить штатную SI 3.6.0.5 из проверенного зеркала AltMugen (не кастомная SI)")
            onToggled:panel.includeFactorySI=checked
        }
        Label { visible:!!panel.selected.factoryMirrorAvailable;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textDim; text:panel.tr("Для перехода с SI 3.5.1.7/3.5.1.8 нужен совместимый образ. При выборе пункта выше будет скачана только штатная SI 3.6.0.5 из отдельного зеркала заводских прошивок AltMugen (355104 байта, закреплённый SHA-256). Остальные компоненты остаются из выбранного комплекта.") }
        Label {visible:panel.effectiveMissing.length>0;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.warnColor;text:panel.tr("Неполный комплект:")+" "+panel.effectiveMissing.map(panel.roleText).join(", ")+". "+panel.tr("Недоступные компоненты не будут скачаны из другого источника. Если установленные версии несовместимы, запись будет заблокирована.")}
        Label {visible:!panel.selected.rollback;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textDim;text:panel.tr("Для Main 7.2.2.8 нужны совместимые SI 3.6.0.5 и RF 1.0.4.8; приёмник обновляется отдельно. Перед записью проверьте версии и сохраните резервную копию.")}
        Label {objectName:"upstreamFeatureNote";visible:panel.catalog.source==="upstream"&&!!panel.selected.key;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textDim;text:panel.selected.auditedUpstreamRelease&&panel.selected.key==="v0.2.0"?panel.tr("В upstream v0.2.0 от savely-krasovsky проверены Main, RF и приёмник. Версия Main 7.2.2.8 совпадает у разных сборок и не определяет установленный образ. SI в комплект не входит."):panel.selected.auditedUpstreamRelease&&panel.selected.key==="v0.1.0"?panel.tr("В проверенном upstream v0.1.0 нет расширенной подсветки AltMugen, отдельных режимов триггерной вибрации HCFG и исправлений очереди остановки вибрации из preview 3. Эти изменения пока не входят в данный релиз savely-krasovsky."):panel.tr("Набор функций и исправлений upstream может отличаться от форка AltMugen; для этого релиза сравнение не проверено.")}
        Label { visible:panel.catalog.source==="fork"&&!!panel.selected.key&&panel.reviewedPreview===0;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textDim;text:panel.tr("Для выбранного образа подробный перечень отличий не проверен. Не переносите возможности из другой версии или ветки; прочитайте описание этого релиза.") }
        RowLayout {
            Layout.fillWidth:true;visible:!!panel.selected.releaseUrl
            CheckBox {id:details;objectName:"catalogForkDetails";visible:panel.reviewedPreview>0;text:panel.tr("Подробнее: отличия Main, RF, приёмника и SI");Layout.fillWidth:true}
            ActionButton{text:panel.tr("Описание релиза");onClicked:Qt.openUrlExternally(panel.selected.releaseUrl)}
        }
        Label {visible:details.visible&&details.checked;Layout.fillWidth:true;wrapMode:Text.WrapAnywhere;color:panel.theme.textDim;text:panel.tr("Проверенные отличия выбранного релиза от upstream master на 25.12.2026 (504e6c5). PR #3 тогда ещё не был влит. Версии компонентов не менялись.")+"\n"+panel.tr("Коммит релиза:")+" "+String(panel.selected.sourceCommit||"").slice(0,12)}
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

        }
        RowLayout {
            visible:panel.haveFiles;Layout.fillWidth:true
            ColumnLayout { Layout.fillWidth:true
                Label {text:panel.tr("Комплект подготовлен");font.bold:true;font.pixelSize:17;color:panel.theme.textMain}
                Label {Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textDim;text:panel.loadedProvenanceMatches&&panel.loadedRelease?panel.loadedRelease+(panel.loadedFactoryMirror?" · "+panel.tr("штатная SI из закреплённого зеркала"):""):panel.tr("Файлы готовы к проверке.")}
            }
            ActionButton {objectName:"catalogResetKit";implicitHeight:34;leftPadding:12;rightPadding:12;background:Rectangle{radius:8;color:parent.hovered?panel.theme.accentSoft:panel.theme.surfaceRaised;border.color:panel.theme.border} text:panel.tr("Выбрать другой комплект");enabled:!panel.locked&&!panel.catalog.busy&&panel.phase==="";onClicked:{panel.firmware.clearFirmwareFiles();panel.loadedRelease="";panel.loadedSource="";panel.loadedComponents=[];panel.loadedFactoryMirror=false;panel.workflowMessage="";panel.selectDefault()} }
        }
        Label {visible:panel.haveFiles&&panel.loadedProvenanceMatches&&panel.loadedRelease==="7.1.5.4 kit";Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.warnColor;text:panel.tr("Выбран откат Main и SI. RF и USB-приёмник остаются без изменений.")}
        Label {visible:!panel.haveFiles;text:panel.tr("2. Подготовьте устройство");color:panel.theme.textMain;font.bold:true;font.pixelSize:17}
        Label {visible:!panel.haveFiles;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textDim;text:panel.tr("Подключите геймпад кабелем и отключите приёмник. Для обновления только приёмника оставьте приёмник и включите спаренный геймпад. Закройте Steam и игры.")}
        ActionButton {
            objectName:"catalogPrepareKit";visible:!panel.haveFiles;Layout.fillWidth:true;implicitHeight:40
            background:Rectangle {radius:8;color:parent.enabled?panel.theme.accentSoft:panel.theme.surfaceRaised;border.color:parent.enabled?panel.theme.accent:panel.theme.border}
            contentItem:Label{text:parent.text;color:parent.enabled?panel.theme.textMain:panel.theme.textDim;font.bold:true;horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter}
            text:panel.catalog.busy?panel.tr("Загрузка комплекта…"):panel.tr("Скачать и подготовить комплект")
            enabled:panel.keys.length>0&&!!panel.selected.key&&!panel.catalog.busy&&!panel.locked&&!panel.haveFiles&&panel.phase===""
            onClicked:{panel.pendingKit=true;panel.workflowMessage="";panel.loadedRelease="";panel.loadedSource="";panel.loadedComponents=[];panel.loadedFactoryMirror=false;if(panel.includeFactorySI)panel.catalog.prepareKitWithFactorySI(panel.selected.key,panel.keys);else panel.catalog.prepareKit(panel.selected.key,panel.keys)}
        }
        ActionButton {objectName:"catalogAutoCheck";background:Rectangle{radius:8;color:parent.enabled?panel.theme.accentSoft:panel.theme.surfaceRaised;border.color:parent.enabled?panel.theme.accent:panel.theme.border} contentItem:Label{text:parent.text;color:parent.enabled?panel.theme.textMain:panel.theme.textDim;font.bold:true;horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter} visible:panel.haveFiles&&!panel.allComplete&&!panel.plan.canFlash&&!panel.plan.siAdminNeeded;Layout.fillWidth:true;implicitHeight:40;text:panel.plan.retryStep?panel.tr("Повторить шаг"):panel.plan.uncertain?panel.tr("Считать версии без записи"):panel.receiverReconnect?panel.tr("Приёмник подключён — проверить"):panel.tr("Подготовить следующий этап");enabled:panel.haveFiles&&!panel.operationBusy&&!panel.catalog.busy&&panel.phase==="";onClicked:panel.prepareChecks()}
        Label {objectName:"catalogComplete";visible:panel.allComplete;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.okColor;font.bold:true;text:panel.tr("Все выбранные компоненты проверены. Дополнительная запись не требуется.")}
        Label {visible:panel.haveFiles&&panel.receiverReconnect;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.warnColor;text:panel.tr("Геймпад готов. Отключите кабель, подключите только USB-приёмник, включите и спарьте геймпад, затем нажмите кнопку проверки.")}
        Label {Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textDim;visible:panel.catalog.status==="cancelled";text:panel.tr("Загрузка отменена. Комплект не добавлен в план.")}
        Label {Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.warnColor;visible:panel.catalog.status==="error";text:panel.tr("Ошибка загрузки или списка:")+" "+panel.catalog.error}
        Label {Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textDim;visible:!!panel.workflowMessage;text:panel.workflowMessage}
        Label {text:panel.tr("Подтвердите следующий компонент ниже");color:panel.theme.textMain;font.bold:true;font.pixelSize:17;visible:panel.haveFiles&&!panel.allComplete&&!!panel.plan.canFlash}
    }
}
