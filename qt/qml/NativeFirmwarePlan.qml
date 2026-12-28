import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

ColumnLayout {
    id: planView
    objectName: "nativeFirmwarePlan"
    required property var firmware
    required property var theme
    required property var translator
    signal chooseBackend()
    readonly property var plan: firmware.nativePlan || ({})
    readonly property var files: plan.files || []
    readonly property var stages: plan.stages || []
    readonly property var warnings: plan.warnings || []
    readonly property var missing: plan.missing || []
    readonly property bool locked: !!firmware.busy || !!plan.busy || !!firmware.externalPending
    readonly property bool selectionLocked: locked || !!plan.selectionLocked
    readonly property var device: plan.device || ({})
    property bool automatic: false
    property bool technicalExpanded: false
    property bool planExpanded: false
    readonly property var controllerStages: automatic ? stages : stages.filter(row => row.chip !== "dongle")
    readonly property var firstUnfinished: controllerStages.find(row => ["matched", "done"].indexOf(row.status) < 0) || ({})
    readonly property bool planComplete: !!plan.inspected && !plan.uncertain && !plan.selectionLocked && !missing.length && controllerStages.length > 0 && controllerStages.every(row => ["matched", "done"].indexOf(row.status) >= 0)
    readonly property var nextStage: stages.find(row => row.chip === plan.nextChip) || ({chip:"",current:"",target:"",path:"",reason:""})
    Layout.fillWidth: true
    spacing: 12

    component FirmwareActionButton: ActionButton {
        required property var paletteSource
        property bool primary: false
        property bool danger: false
        implicitHeight: 34
        leftPadding: 12
        rightPadding: 12
        background: Rectangle {
            radius: 8
            color: !parent.enabled ? parent.paletteSource.surfaceRaised : parent.danger ? "#a95160" : parent.primary ? parent.paletteSource.accent : parent.hovered ? "#243d5b" : parent.paletteSource.surfaceRaised
            border.color: parent.enabled && parent.danger ? parent.paletteSource.badColor : parent.enabled && !parent.primary ? "#456b9a" : parent.paletteSource.border
        }
        contentItem: Label {
            text: parent.text
            color: !parent.enabled ? parent.paletteSource.textDim : parent.primary && !parent.danger ? "#0b1624" : parent.paletteSource.textMain
            font.pixelSize: 12
            font.bold: parent.enabled
            verticalAlignment: Text.AlignVCenter
            horizontalAlignment: Text.AlignHCenter
        }
    }

    function tr(text) { return translator(text) }
    function planText(message) {
        let source=String(message||"")
        const simple={
            "Файлы распознаны по SHA-256. Выполните inspect.":"Файлы распознаны. Считайте версии устройства.",
            "Нужен встроенный закреплённый native Go CLI.":"Требуется проверенный встроенный инструмент обновления.",
            "Native Go CLI: выполняется проверка…":"Выполняется проверка…",
            "Native CLI проверка не пройдена.":"Проверка не пройдена.",
            "Состояние считано native CLI.":"Версии устройства считаны.",
            "Verify и dry run пройдены. Запись только через отдельный терминал.":"Проверки пройдены. Запись только после отдельного подтверждения в терминале.",
            "Ввод подтверждения только в native CLI. После его выхода обязательно inspect.":"Подтвердите обновление в терминале. После его завершения считайте версии снова.",
            "Требуется inspect после терминала; автоматического повтора нет.":"После завершения терминала считайте версии снова. Автоматического повтора нет.",
            "После терминала требуется повторный inspect до следующего этапа.":"После завершения терминала считайте версии снова.",
            "Повторно выполните inspect.":"Повторно считайте версии.",
            "Добавьте образы и выполните inspect.":"Добавьте образы и считайте версии.",
            "Предыдущая операция завершилась неоднозначно. Не повторяйте запись вслепую; inspect и новая осознанная группировка обязательны.":"Результат предыдущей записи неизвестен. Не повторяйте запись вслепую; считайте версии и заново выберите файлы.",
            "Устройство изменилось во время dry run; выполните inspect снова.":"Устройство изменилось во время проверки; считайте версии снова.",
            "План изменился после dry run.":"План изменился после проверки без записи.",
            "Устройство изменилось перед записью. Повторите inspect.":"Устройство изменилось перед записью. Считайте версии снова.",
            "Встроенный native Go CLI доступен только для Linux/Windows x86-64.":"Встроенный инструмент обновления доступен только для Linux/Windows x86-64."
        }
        if(simple[source])return tr(simple[source])
        if (typeof bridge === "undefined" || !bridge || bridge.language!=="ru") return tr(source)
        const ru={
            "Main 7.2.2.8 with legacy SI is incompatible; restore verified factory Main 7.1.5.4 before considering this legacy combination complete":"Main 7.2.2.8 и старая SI несовместимы. Сначала восстановите проверенную штатную Main 7.1.5.4.",
            "Inspect the connected device first":"Сначала считайте версии подключённого устройства.",
            "Main rollback does not roll back SI, RF, receiver or settings.":"Откат Main не откатывает SI, RF, приёмник или настройки.",
            "Rollback supports only exact Main 7.1.5.4 and SI 3.5.1.8; RF and receiver downgrade refused":"Откат поддерживает только точные Main 7.1.5.4 и SI 3.5.1.8. RF и приёмник не откатываются.",
            "RF and receiver stay unchanged during rollback. Profile settings are not automatically restored.":"При откате RF и приёмник не меняются. Настройки профиля автоматически не восстанавливаются.",
            "SI rollback requires exact source SI 3.6.0.5 and RF 1.0.4.8":"Для отката SI нужны исходная SI 3.6.0.5 и RF 1.0.4.8.",
            "Select factory Main 7.1.5.4 before rolling back SI":"Выберите заводскую Main 7.1.5.4 перед откатом SI.",
            "Complete Main 7.1.5.4 rollback before SI":"Сначала завершите откат Main 7.1.5.4.",
            "SI rollback requires full backup before write":"Перед откатом SI создаётся полная резервная копия.",
            "SI 3.6.0.5 to 3.5.1.8: keep power and USB stable.":"Во время отката SI не отключайте питание или USB.",
            "Connect controller by USB cable; unplug receiver first":"Подключите геймпад кабелем USB, сначала отключив приёмник.",
            "RF 1.0.4.8 is required before SI/Main":"Перед SI/Main требуется RF 1.0.4.8.",
            "Automatic RF downgrade refused":"Автоматический откат RF заблокирован.",
            "Fresh installed RF CRC matches selected image":"Считанный CRC установленной RF совпадает с выбранным образом.",
            "Update RF first; exact active CRC readback required":"Сначала обновите RF; потребуется точная сверка активного CRC.",
            "Native SI payload/backup verified by CLI; fresh reported version confirmed":"Программа проверила данные SI и резервную копию; свежая считанная версия подтверждена.",
            "Reported SI version meets requirement; not byte-verified":"Считанная версия SI соответствует требованию; побайтовое совпадение не проверено.",
            "Automatic SI downgrade refused":"Автоматический откат SI заблокирован.",
            "SI reported an invalid version; do not write until normal communication is restored":"SI отвечает неверной версией 0.0.0.1. Не прошивайте до восстановления связи и повторного чтения версий.",
            "Native SI only supports Main 7.1.5.4, SI 3.5.1.7/3.5.1.8, RF exactly 1.0.4.8":"Обновление SI поддерживает только Main 7.1.5.4, SI 3.5.1.7/3.5.1.8 и строго RF 1.0.4.8.",
            "Select target SI 3.6.0.5":"Выберите образ SI 3.6.0.5.",
            "Prepare the verified SI service loader":"Подготовьте служебный компонент SI.",
            "Complete exact RF 1.0.4.8 before SI":"Сначала завершите обновление до точной RF 1.0.4.8.",
            "Explicit factory SI restoration; exact source validation and full backup required":"Явное восстановление заводской SI; обязательна проверка исходника и полный бэкап.",
            "Native SI experimental; source backup and root/admin required":"Обновление SI экспериментальна; нужны резервная копия исходника и права root/администратора.",
            "SI 3.5.1.7: exact known physical source only; native upgrade tested offline. Unknown sources are backed up and refused before writing.":"SI 3.5.1.7: только точный известный исходный физический образ; нативный переход проверен без устройства. Неизвестный образ сохраняется в бэкап и отклоняется до записи.",
            "SI: isolated USB bus on Linux; Windows hardware not yet tested. No automatic retry.":"SI: изолированная USB-шина на Linux; физический Windows-тест пока не проводился. Автоматического повтора нет.",
            "Unsupported Main transition":"Переход Main не поддерживается.",
            "Finish RF and compatible SI first":"Сначала завершите обновление совместимых RF и SI.",
            "Native CLI verified spare slot and restart; Main has no active CRC readback":"Программа проверила запасной слот и перезапуск; Main не выдаёт CRC активного образа.",
            "Same Main version does not prove same binary; explicit flash required":"Совпадение версии Main не доказывает совпадение образа; нужна явная запись.",
            "After controller stages, unplug cable and inspect paired receiver":"После этапов геймпада отключите кабель и считайте версии спаренного приёмника.",
            "Current receiver requires paired compatible Main/SI":"Обновление приёмника требует спаренного геймпада с совместимыми Main/SI.",
            "Automatic receiver downgrade refused":"Автоматический откат приёмника заблокирован.",
            "Fresh installed receiver CRC matches selected image":"Считанный CRC приёмника совпадает с выбранным образом.",
            "Keep controller awake and paired; exact receiver CRC readback required":"Оставьте геймпад включённым и спаренным; потребуется точная сверка CRC приёмника.",
            "Previous wired inspect or native completion; SI match means reported version only":"Подтверждено предыдущим считыванием через кабель или нативным завершением; совпадение SI означает только считанную версию.",
            "Custom image version is locally declared, not authenticated by CLI; native Go must verify target and image before any dry run.":"Версия кастомного образа заявлена автором. Перед обновлением программа проверит цель и образ без записи.",
            "Custom image requires exact F5 model, supported version, target, SHA-256, size and source commit":"Для своего образа укажите точную модель F5, поддерживаемую версию, цель, SHA-256, размер и исходный commit.",
            "Unknown image hash; supply a bounded adjacent <image>.json metadata manifest or choose an approved kit":"Неизвестный SHA-256 образа: добавьте рядом metadata <образ>.json или выберите проверенный комплект.",
            "Mixed 7.1/7.2 firmware kits; only old SI source may accompany current kit":"Смешаны комплекты 7.1/7.2; со свежим комплектом допускается только старый исходный SI.",
            "Too many firmware files":"Слишком много файлов прошивки.",
            "Selected artifact changed; reselect files":"Выбранный файл изменился. Выберите файлы заново.",
            "Firmware file changed during classification":"Файл изменился в процессе классификации.",
            "Expected bounded regular local firmware file":"Нужен обычный локальный файл прошивки допустимого размера.",
            "Invalid local firmware path":"Недопустимый локальный путь к прошивке.",
            "Recognized artifact size mismatch":"Размер известного артефакта не совпадает.",
            "Custom Main image size outside F5 limits":"Размер кастомного Main вне пределов F5.",
            "Custom Telink image size outside F5 limits":"Размер кастомного Telink вне пределов F5.",
            "Custom Telink image CRC mismatch":"CRC кастомного Telink не совпадает.",
            "CLI did not return one verified F5 identity/version/CRC record":"Не удалось подтвердить модель, версии и контрольную сумму устройства.",
            "Offline CLI verification does not match chosen artifact":"Проверка образа не совпала с выбранным файлом.",
            "Native CLI SI version mismatch":"Проверка обнаружила несовпадение версии SI.",
            "Artifact changed while preparing terminal":"Артефакт изменился при подготовке терминала.",
            "New private SI backup destination required":"Требуется новый приватный путь для резервной копии SI.",
            "SI backup destination must not exist":"Файл резервной копии SI не должен существовать заранее."
        }
        if (ru[source]) return ru[source]
        if (source.indexOf("Duplicate firmware role: ")===0)return "Дублируется роль прошивки: "+roleLabel(source.slice("Duplicate firmware role: ".length))
        if (source.indexOf("Unknown/custom image metadata unavailable or malformed: ")===0)return "Не удалось прочитать metadata кастомного образа: "+source.slice("Unknown/custom image metadata unavailable or malformed: ".length)
        if (source.indexOf("Firmware file unavailable: ")===0)return "Файл прошивки недоступен: "+source.slice("Firmware file unavailable: ".length)
        return tr(source)
    }
    function roleLabel(role) {
        let key = String(role || "").toLowerCase().replace(/[- ]/g,"_")
        let labels = {main:"Main", rf:"RF", dongle:tr("Приёмник"), si:"SI", si_source:tr("SI · исходный образ"),
            source_si:tr("SI · исходный образ"), si_old:tr("SI · исходный образ"),
            si_target:tr("SI · целевая прошивка"), target_si:tr("SI · новый образ"), si_new:tr("SI · новый образ"),
            loader:tr("SI · загрузчик"), si_loader:tr("SI · загрузчик"), unknown:tr("Не определён")}
        return labels[key] || String(role || tr("Не определён"))
    }
    function chipLabel(chip) {
        return String(chip).toLowerCase() === "dongle" ? tr("USB-приёмник") : String(chip).toUpperCase()
    }
    function stageLabel(status) {
        let key=String(status||"").toLowerCase()
        let labels={missing:tr("Нет файла"),blocked:tr("Заблокирован"),required:tr("Нужен образ"),ready:tr("К проверке"),
            verified:tr("Проверки пройдены"),matched:tr("Уже совместим"),current:tr("Уже установлен"),skip:tr("Не требуется"),
            skipped:tr("Не требуется"),pending:tr("Ожидает"),unverified:tr("Не проверен"),unknown:tr("Не определён"),
            incompatible:tr("Несовместим"),reconnect:tr("Переподключите"),done:tr("Проверен"),dry_run:tr("Проверка без записи пройдена")}
        return labels[key] || tr(String(status || "—"))
    }
    function stageColor(status) {
        let key=String(status||"").toLowerCase()
        if (["matched","current","skip","skipped","done","verified","dry_run"].indexOf(key)>=0) return theme.okColor
        if (["missing","blocked","required","incompatible","error"].indexOf(key)>=0) return theme.badColor
        if (["ready","pending","unverified","unknown","reconnect"].indexOf(key)>=0) return theme.warnColor
        return theme.textDim
    }
    function addUrls(urls) {
        if (selectionLocked || !urls || !urls.length) return
        firmware.addFirmwareFiles(urls.map(url => url.toString()))
    }

    Dialog {
        id: customImageHelp
        title:planView.tr("Своя сборка прошивки")
        modal:true;anchors.centerIn:Overlay.overlay;width:Math.min(570,Overlay.overlay.width-48);height:Math.min(420,Overlay.overlay.height-64);standardButtons:Dialog.Close
        contentItem:ColumnLayout {
            spacing:8
            Label{Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.textMain;text:planView.tr("Для новой кастомной сборки положите рядом с образом файл <имя образа>.json. Укажите модель, компонент, заявленную версию, SHA-256, размер и исходный commit. Затем выберите только образ.")}
            TextArea{Layout.fillWidth:true;Layout.fillHeight:true;readOnly:true;selectByMouse:true;font.family:"monospace";font.pixelSize:11;wrapMode:TextEdit.WrapAnywhere;color:planView.theme.textMain;text:JSON.stringify({schema:"vader5-native-image-v1",model:"Flydigi Vader 5 Pro",target:"main",version:"7.2.2.8",sha256:"<64 hex>",size:123456,source_commit:"<40 hex>"},null,2);background:Rectangle{radius:8;color:"#111827";border.color:planView.theme.border}}
            Label{Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.warnColor;font.pixelSize:11;text:planView.tr("Версия из metadata заявлена автором, не удостоверена CLI. Перед обновлением обязательна проверка без записи. Поддерживаемые цели и версии: Main 7.2.2.8, RF 1.0.4.8, приёмник 0.4.8.5.")}
        }
    }
    Dialog {
        id: nativeFlashDialog
        objectName: "nativeFlashDialog"
        title: planView.tr("Подтверждение записи компонента")
        modal: true
        closePolicy: Popup.CloseOnEscape
        anchors.centerIn: Overlay.overlay
        width: Math.min(590, Overlay.overlay.width-48)
        height: Math.min(490, Overlay.overlay.height-64)
        property string requestedChip: ""
        property var requestedStage: ({})
        property var requestedFiles: []
        function ask(){
            requestedChip=planView.plan.nextChip||"";requestedStage=planView.nextStage
            requestedFiles=planView.files.filter(f=>String(requestedChip).toLowerCase()==="si" ? String(f.role)==="si-target" : String(f.path)===String(requestedStage.path)||String(f.role)===String(requestedChip))
            ack.checked=false;open()
        }
        contentItem: ColumnLayout {
            spacing: 8
            ScrollView {
                Layout.fillWidth:true;Layout.fillHeight:true;clip:true;contentWidth:availableWidth
                ColumnLayout {
                    width:parent.width;spacing:9
                    Label {Layout.fillWidth:true;text:planView.chipLabel(nativeFlashDialog.requestedChip)+"  ·  "+String(nativeFlashDialog.requestedStage.current||"—")+" → "+String(nativeFlashDialog.requestedStage.target||"—");font.bold:true;font.pixelSize:20;color:planView.theme.textMain;wrapMode:Text.WordWrap}
                    Label {Layout.fillWidth:true;text:planView.tr("Будет открыт терминал только для выбранного компонента. Перед записью инструмент повторно проверит устройство и запросит подтверждение. Приложение не вводит пароль или подтверждение и не пишет в фоне.");color:planView.theme.textMain;wrapMode:Text.WordWrap}
                    Label {Layout.fillWidth:true;text:planView.tr("Не отключайте USB и питание. Закройте Steam, Space Station и другие программы управления. После окончания нужно снова считать версии; следующий компонент не запускается автоматически.");color:planView.theme.warnColor;wrapMode:Text.WordWrap}
                    Repeater {
                        model:nativeFlashDialog.requestedFiles
                        delegate:Label {
                            required property var modelData
                            Layout.fillWidth:true
                            color:planView.theme.textDim;font.pixelSize:11;wrapMode:Text.WrapAnywhere
                            text:planView.roleLabel(modelData.role)+" · "+String(modelData.path||modelData.name||"")+"\nSHA-256: "+String(modelData.sha256||"—")
                        }
                    }
                    Label {Layout.fillWidth:true;visible:!nativeFlashDialog.requestedFiles.length&&!!nativeFlashDialog.requestedStage.path;text:String(nativeFlashDialog.requestedStage.path||"");color:planView.theme.textDim;wrapMode:Text.WrapAnywhere;font.pixelSize:11}
                    Label {visible:String(nativeFlashDialog.requestedChip).toLowerCase()==="si"&&!!planView.plan.compatibleEnabled;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.warnColor;text:planView.tr("Вы разрешили только проверяемые изменения палитры SI. Заводской эталон проверен; остальные байты должны совпасть. При несоответствии запись будет заблокирована.")}
                    Label {objectName:"siConfirmationNotice";Layout.fillWidth:true;visible:String(nativeFlashDialog.requestedChip).toLowerCase()==="si";text:planView.tr("Перед записью SI проверяется полная резервная копия.")+(planView.plan.siConfirmationNotice?" "+planView.tr(planView.plan.siConfirmationNotice):"");color:planView.theme.warnColor;wrapMode:Text.WordWrap;font.pixelSize:11}
                }
            }
            CheckBox {id:ack;objectName:"nativeFlashAcknowledgement";text:planView.tr("Я понимаю риск и хочу открыть терминал");Layout.fillWidth:true}
        }
        footer: RowLayout {
            spacing:10
            Item{Layout.fillWidth:true}
            Button{text:planView.tr("Отмена");onClicked:nativeFlashDialog.close()}
            ActionButton {
                objectName:"confirmNativeFlashButton"
                text:planView.tr("Открыть терминал")
                enabled:ack.checked && !planView.locked && !!planView.plan.canFlash && nativeFlashDialog.requestedChip===planView.plan.nextChip
                onClicked:{let chip=nativeFlashDialog.requestedChip;nativeFlashDialog.close();planView.firmware.flashFirmwareComponent(chip)}
                background:Rectangle{radius:8;color:parent.enabled?"#a95160":planView.theme.surfaceRaised;border.color:parent.enabled?planView.theme.badColor:planView.theme.border}
            }
        }
    }

    Rectangle {
        visible:!planView.automatic || (!!planView.device.kind || !planView.plan.binaryPinned || !planView.plan.platformSupported || !!planView.plan.platformWarning)
        Layout.fillWidth:true;implicitHeight:backendBody.implicitHeight+26;radius:13;color:planView.theme.surface;border.color:planView.theme.border
        ColumnLayout {
            id:backendBody;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:14;y:13;spacing:7
            RowLayout {
                Layout.fillWidth:true
                visible:!planView.automatic
                Label{text:planView.tr("Обновление прошивки");font.pixelSize:19;font.bold:true;color:planView.theme.textMain;Layout.fillWidth:true;wrapMode:Text.WordWrap}

            }
            Label{visible:!planView.automatic;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.textDim;font.pixelSize:12;text:planView.tr("Подключите геймпад кабелем, проверьте его и выберите нужные образы. Выбор файлов не запускает запись.")}
            Label {
                visible:!!planView.device.kind
                Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.okColor;font.pixelSize:12
                text:planView.tr("Текущие версии")+": Main "+String(planView.device.main||"—")+" · SI "+String(planView.device.si||"—")+" · "+planView.chipLabel(planView.device.kind||"")+" "+String(planView.device.version||"—")
            }
            RowLayout {
                Layout.fillWidth:true
                visible:!planView.automatic
                Label {
                    text:planView.tr("Спасибо")+" <a style='color:#8abfff; text-decoration:underline;' href='https://github.com/savely-krasovsky'>savely-krasovsky</a>"
                    textFormat:Text.RichText;linkColor:planView.theme.accent;color:planView.theme.textDim;font.pixelSize:11
                    Layout.fillWidth:true;wrapMode:Text.WordWrap
                    onLinkActivated:function(link){Qt.openUrlExternally(link)}
                }
                FirmwareActionButton{visible:!planView.automatic;paletteSource:planView.theme;objectName:"openDongleFirmwareButton";text:planView.tr("Обновление USB-приёмника…");enabled:!planView.locked||!!planView.plan.selectionLocked;onClicked:dongleDialog.open()}
            }
            RowLayout {
                visible:!planView.plan.binaryPinned
                Layout.fillWidth:true
                Label{text:planView.tr("Инструмент обновления недоступен. Восстановите встроенный инструмент.");color:planView.theme.warnColor;font.pixelSize:11;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                Button{text:planView.tr("Встроенный");enabled:!planView.selectionLocked;onClicked:planView.firmware.usePinnedNativeBinary()}
            }
            Label{objectName:"firmwarePlatformBlocker";visible:!!planView.plan.platformWarning||!planView.plan.platformSupported;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.warnColor;font.pixelSize:11;text:planView.planText(String(planView.plan.platformWarning||planView.tr("На этой платформе запись не подтверждена. Используйте ручной режим только при подтверждённой совместимости.")))}
        }
    }
    Rectangle {
        visible:planView.automatic && planView.files.length>0;Layout.fillWidth:true;implicitHeight:autoBody.implicitHeight+24;radius:12;color:planView.theme.surface;border.color:planView.theme.border
        ColumnLayout {
            id:autoBody;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:12;y:12;spacing:8
            Label {Layout.fillWidth:true; text:planView.planComplete?planView.tr("Все выбранные компоненты проверены"):planView.tr("Ход установки");font.bold:true;font.pixelSize:17;color:planView.theme.textMain}
            GridLayout {Layout.fillWidth:true;columns:width>620?4:2;columnSpacing:8;rowSpacing:8
                Repeater { model:planView.stages;delegate:Rectangle {
                    required property var modelData
                    Layout.fillWidth:true;Layout.preferredWidth:1;implicitHeight:stepBody.implicitHeight+12;radius:8;color:planView.theme.surfaceRaised;border.color:modelData.chip===planView.plan.nextChip?planView.theme.accent:planView.theme.border
                    ColumnLayout {id:stepBody;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:6;y:6;spacing:4
                        Label{Layout.fillWidth:true;text:planView.chipLabel(modelData.chip);font.bold:true;color:planView.theme.textMain;wrapMode:Text.WordWrap}
                        Label{Layout.fillWidth:true;text:planView.stageLabel(modelData.chip===planView.plan.nextChip&&planView.plan.dryRunReady?"verified":modelData.status);color:planView.stageColor(modelData.chip===planView.plan.nextChip&&planView.plan.dryRunReady?"verified":modelData.status);font.pixelSize:11;wrapMode:Text.WordWrap}
                    }
                }}
            }
            Label {visible:!planView.planComplete&&!planView.plan.siAdminNeeded;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.textDim;text:planView.plan.canFlash?planView.tr("Следующий компонент проверен."):planView.planText(String(planView.firstUnfinished.reason||""))}
        }
    }
    RowLayout {
        objectName:"compatibleSIRow"
        visible:!!planView.plan.compatibleEligible||!!planView.plan.compatibleEnabled||!!planView.plan.compatibleLoading
        Layout.fillWidth:true;spacing:8
        CheckBox {objectName:"compatibleSICheck";Layout.fillWidth:true;text:planView.tr("Разрешить восстановление SI, если изменена только палитра подсветки");checked:!!planView.plan.compatibleEnabled;enabled:!planView.selectionLocked&&(!!planView.plan.compatibleEligible||checked);onToggled:planView.firmware.setCompatibleSI(checked)}
        FirmwareActionButton {objectName:"compatibleSICancel";visible:!!planView.plan.compatibleLoading;paletteSource:planView.theme;text:planView.tr("Отменить загрузку");enabled:!planView.plan.loaderCancelling;onClicked:planView.firmware.cancelSILoader()}
    }
    Label {
        visible:!!planView.plan.compatibleEligible||!!planView.plan.compatibleEnabled||!!planView.plan.compatibleLoading;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.textDim;font.pixelSize:11
        text:planView.tr("Только заводской эталон SI 3.6.0.5 и известные изменения цветов. Другие модификации заблокированы.")+(planView.plan.compatibleStatus?" "+planView.tr(planView.plan.compatibleStatus):"")
    }
    RowLayout {
        objectName:"siAdminRestartRow"
        visible:!!planView.plan.siAdminNeeded
        Layout.fillWidth:true;spacing:10
        Label {Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.textDim;font.pixelSize:12;text:planView.tr("Для SI нужны права администратора.")}
        FirmwareActionButton {objectName:"siAdminRestartButton";paletteSource:planView.theme;primary:true;visible:!!planView.plan.adminRestartAvailable;text:planView.tr("Перезапустить от имени администратора");enabled:!planView.selectionLocked&&!(typeof firmwareCatalogController!=="undefined"&&firmwareCatalogController&&firmwareCatalogController.busy);onClicked:planView.firmware.restartAsAdministrator(planView.automatic?"automatic":"manual")}
    }
    Label {visible:!!planView.plan.siAdminNeeded&&!planView.plan.adminRestartAvailable;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.textDim;text:planView.tr("Откройте Vader5-Control.exe от имени администратора в папке программы.")}
    Label {visible:!!planView.plan.adminRestartStatus&&!!planView.plan.siAdminNeeded;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.textDim;text:planView.tr(String(planView.plan.adminRestartStatus||""))}
    Label {
        objectName:"siContextNotice"
        visible:!!planView.plan.siNotice
        Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.textDim;font.pixelSize:12
        text:planView.tr(String(planView.plan.siNotice||""))
    }
    Flow {
        Layout.fillWidth:true;spacing:8
        Label{visible:!planView.automatic;text:planView.tr("Проверка и запись");font.bold:true;color:planView.theme.textMain;topPadding:10;bottomPadding:10}
        FirmwareActionButton{visible:!planView.automatic;paletteSource:planView.theme;primary:true;objectName:"nativeInspectButton";text:planView.plan.retryStep?planView.tr("Повторить шаг"):planView.tr("Считать версии");enabled:!planView.locked&&!!planView.plan.canInspect;onClicked:{if(planView.plan.retryStep)planView.firmware.retryFirmwareStep();else planView.firmware.inspectFirmwarePlan()}}
        FirmwareActionButton{visible:!planView.automatic;paletteSource:planView.theme;primary:true;objectName:"nativeDryRunButton";text:planView.tr("Проверить без записи");enabled:!planView.locked&&!!planView.plan.canDryRun&&planView.plan.nextChip!=="dongle";onClicked:planView.firmware.dryRunFirmwarePlan()}
        FirmwareActionButton{
            paletteSource:planView.theme;danger:true
            objectName:"nativeFlashButton"
            width:planView.automatic?parent.width:implicitWidth
            implicitHeight:planView.automatic?42:34
            visible:!planView.automatic||!!planView.plan.canFlash
            text:planView.plan.nextChip&&(planView.automatic||planView.plan.nextChip!=="dongle")?planView.tr("Прошить")+" "+planView.chipLabel(planView.plan.nextChip)+"…":planView.tr("Прошить…")
            enabled:!planView.locked&&!!planView.plan.canFlash&&(planView.automatic||planView.plan.nextChip!=="dongle");onClicked:nativeFlashDialog.ask()
        }
    }
    RowLayout {
        Layout.fillWidth:true
        visible: !planView.automatic && (!!planView.plan.inspected || planView.controllerStages.length > 0)
        Label {
            Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.planComplete?planView.theme.okColor:planView.theme.textDim;font.pixelSize:11
            text:planView.planComplete ? planView.tr("Компоненты проверены") : planView.plan.nextChip && planView.plan.nextChip !== "dongle" ? planView.tr("Следующий компонент")+": "+planView.chipLabel(planView.plan.nextChip)+" — "+String(planView.nextStage.current||"—")+" → "+String(planView.nextStage.target||"—") : planView.planText(String(planView.firstUnfinished.reason||""))
            visible: !!text
        }
        ToolButton {
            objectName: "firmwarePlanDetailsButton"
            text: planView.tr("Подробности") + (planView.planExpanded ? "  ▴" : "  ▾")
            onClicked: planView.planExpanded = !planView.planExpanded
        }
    }
    Label {
        objectName:"siPrewriteResult"
        visible:!!planView.plan.siPrewriteResult||!!planView.plan.siPostwriteResult
        Layout.fillWidth:true;wrapMode:Text.WordWrap;font.pixelSize:12
        color:String(planView.plan.siPrewriteResult||"").indexOf("Геймпад вернулся")>=0?planView.theme.textDim:planView.theme.warnColor
        text:planView.tr(String(planView.plan.siPrewriteResult||planView.plan.siPostwriteResult||""))
    }
    Label {
        objectName:"nativePlanStatus"
        visible:!planView.plan.siAdminNeeded&&(!planView.plan.siPrewriteResult||planView.plan.message!==planView.plan.siPrewriteResult)&&(!planView.plan.siPostwriteResult||planView.plan.message!==planView.plan.siPostwriteResult)&&(!planView.automatic || (!!planView.plan.message&&!planView.plan.canFlash&&!planView.planComplete))
        Layout.fillWidth:true;color:planView.plan.canFlash?planView.theme.okColor:planView.theme.textDim;wrapMode:Text.WordWrap;font.pixelSize:12
        text:planView.plan.nextChip==="dongle" && !planView.automatic ? planView.tr("Для продолжения откройте окно обновления USB-приёмника.") : planView.planText(String(planView.plan.message||planView.tr("Считайте версии и добавьте нужные образы. Проверки не изменяют устройство.")))
    }
    Rectangle {
        visible:planView.missing.some(role=>role!=="loader") || planView.warnings.length>0
        Layout.fillWidth:true;implicitHeight:warningBody.implicitHeight+24;radius:10;color:"#30271d";border.color:planView.theme.warnColor
        ColumnLayout {
            id:warningBody;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:12;y:12;spacing:5
            Label{visible:planView.missing.some(role=>role!=="loader");Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.warnColor;font.bold:true;text:planView.tr("Не хватает файлов:")+" "+planView.missing.filter(role=>role!=="loader").map(role=>planView.roleLabel(role)).join(" · ")}
            Repeater{model:planView.warnings;delegate:Label{required property var modelData;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.warnColor;text:"• "+planView.planText(String(modelData))}}
        }
    }
    RowLayout {
        Layout.fillWidth:true;spacing:8
        Label{text:planView.automatic?planView.tr("Подготовленный комплект"):planView.tr("Файлы прошивки геймпада");font.bold:true;color:planView.theme.textMain;Layout.fillWidth:true;wrapMode:Text.WordWrap}
        ToolButton{visible:!planView.automatic;text:planView.tr("Своя сборка?");onClicked:customImageHelp.open();contentItem:Label{text:parent.text;color:planView.theme.accent;font.pixelSize:11;verticalAlignment:Text.AlignVCenter}}
        ToolButton{visible:planView.automatic;text:planView.tr("Подробности")+(planView.planExpanded?" ▴":" ▾");onClicked:planView.planExpanded=!planView.planExpanded}
        Button{visible:!planView.automatic;text:planView.tr("Очистить все");enabled:!planView.selectionLocked&&planView.files.length>0;onClicked:planView.firmware.clearFirmwareFiles()}
    }
    Label{visible:!planView.automatic;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.textDim;font.pixelSize:11;text:planView.tr("Выберите или перетащите файлы в соответствующий раздел. Программа определяет компоненты по содержимому, а не имени файла.")}
    GridLayout {
        visible:!planView.automatic;Layout.fillWidth:true;columns:planView.width>=650?2:1;columnSpacing:12;rowSpacing:10
        FirmwareFilesSection {
            objectName:"firmwareDropZone"
            buttonObjectName:"chooseFirmwareFilesButton"
            owner: planView
            roles:["main"]
            heading:planView.tr("Main · основная прошивка")
            description:planView.tr("Главный процессор геймпада")
        }
        FirmwareFilesSection {
            objectName:"rfFirmwareSection"
            owner:planView
            roles:["rf"]
            heading:planView.tr("RF · радиомодуль")
            description:planView.tr("Беспроводная связь геймпада")
        }
        FirmwareFilesSection {
            objectName:"siFirmwareSection"
            owner:planView
            roles:["si-target"]
            heading:planView.tr("SI · вспомогательный контроллер")
            description:planView.tr("Выберите целевой образ SI (3.5.1.8 или 3.6.0.5). Текущая версия проверяется, резервная копия создаётся автоматически.")
            Layout.columnSpan:parent.columns
        }
    }

    Repeater {
        model:planView.automatic ? planView.files : []
        delegate:RowLayout {
            required property var modelData
            Layout.fillWidth:true
            Label { text:planView.roleLabel(modelData.role);color:planView.theme.textDim;Layout.preferredWidth:140 }
            Label { text:String(modelData.name)+" · "+String(modelData.version||"—");color:planView.theme.textMain;Layout.fillWidth:true;wrapMode:Text.WrapAnywhere }
        }
    }

    FileDialog {
        id:localLoaderDialog
        title:planView.tr("Выбрать локальный служебный компонент SI")
        fileMode:FileDialog.OpenFile
        nameFilters:["Binary (*.bin)"]
        onAccepted:planView.addUrls(selectedFiles)
    }
    Rectangle {
        visible:!!planView.plan.loaderPreparing || planView.missing.indexOf("loader")>=0
        Layout.fillWidth:true;implicitHeight:loaderBody.implicitHeight+24;radius:10;color:planView.theme.surface;border.color:planView.theme.border
        ColumnLayout {
            id:loaderBody;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:12;y:12;spacing:7
            Label{Layout.fillWidth:true;text:planView.tr("Подготовка SI");font.bold:true;color:planView.theme.textMain}
            Label{Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.textDim;text:planView.tr("Для чтения резервной копии нужен служебный компонент. Его можно один раз загрузить с GitHub; программа проверит SHA-256 и сохранит локально.")}
            RowLayout {
                Layout.fillWidth:true
                FirmwareActionButton{objectName:"prepareSILoaderButton";paletteSource:planView.theme;primary:true;text:planView.plan.loaderPreparing?planView.tr("Подготовка…"):planView.tr("Подготовить SI");enabled:!planView.locked&&!planView.selectionLocked;onClicked:planView.firmware.prepareSILoader()}
                FirmwareActionButton{objectName:"cancelSILoaderButton";paletteSource:planView.theme;visible:!!planView.plan.loaderPreparing;enabled:!planView.plan.loaderCancelling;text:planView.tr("Отменить загрузку");onClicked:planView.firmware.cancelSILoader()}
                Button{visible:!planView.automatic;text:planView.tr("Выбрать локальный файл…");enabled:!planView.locked&&!planView.selectionLocked;onClicked:localLoaderDialog.open()}
                Item{Layout.fillWidth:true}
            }
            Label{visible:!!planView.plan.loaderPreparing&&(planView.plan.loaderRetryAttempt>0||planView.plan.loaderCancelling);Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.warnColor;text:planView.plan.loaderCancelling?planView.tr("Отмена сетевой операции…"):planView.tr("Временный сбой сети. Повтор запроса")+" "+planView.plan.loaderRetryAttempt+" / "+planView.plan.loaderRetryTotal}
        }
    }

    Dialog {
        id:dongleDialog
        objectName:"dongleFirmwareDialog"
        title:planView.tr("Обновление USB-приёмника")+" · "+planView.tr("Бета")
        modal:true;anchors.centerIn:Overlay.overlay;closePolicy:Popup.CloseOnEscape
        width:Math.min(650,Overlay.overlay.width-48);height:Math.min(540,Overlay.overlay.height-64)
        readonly property var dongleStage:planView.stages.find(row=>row.chip==="dongle")||({})
        readonly property string dongleStatus:planView.plan.nextChip==="dongle"&&planView.plan.dryRunReady?"verified":String(dongleStage.status||"")
        contentItem:ScrollView {
            clip:true;contentWidth:availableWidth;ScrollBar.horizontal.policy:ScrollBar.AlwaysOff
            ColumnLayout {
                width:parent.width;spacing:12
                Label{Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.textDim;text:planView.tr("Сначала завершите обновление геймпада. Затем отсоедините кабель, оставьте подключённым только USB-приёмник, включите геймпад в режиме 2.4 ГГц и убедитесь, что он спарен. Обновление выполняется отдельно.")}
                Label{Layout.fillWidth:true;visible:planView.files.some(f=>f.role!=="dongle");wrapMode:Text.WordWrap;font.pixelSize:11;color:planView.theme.textDim;text:planView.tr("Если образ приёмника добавлен после завершения обновления геймпада, уберите с главной страницы уже прошитые файлы геймпада. Перед продолжением считайте версии снова.")}
                FirmwareFilesSection {
                    objectName:"dongleFirmwareSection"
                    visible:!planView.automatic
                    owner: planView
                    roles:["dongle"]
                    heading:planView.tr("USB-приёмник")
                }
                Label{Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.textMain;font.bold:true;text:planView.tr("Текущая → новая версия")+": "+String(dongleDialog.dongleStage.current||"—")+" → "+String(dongleDialog.dongleStage.target||"—")}
                Label{Layout.fillWidth:true;visible:!!dongleDialog.dongleStatus;wrapMode:Text.WordWrap;color:planView.stageColor(dongleDialog.dongleStatus);text:planView.stageLabel(dongleDialog.dongleStatus)}
                Label{Layout.fillWidth:true;visible:!!dongleDialog.dongleStage.reason;wrapMode:Text.WordWrap;color:planView.theme.textDim;text:planView.planText(dongleDialog.dongleStage.reason)}
                Label{Layout.fillWidth:true;visible:!!planView.plan.inspected&&planView.device.kind!=="dongle";wrapMode:Text.WordWrap;color:planView.theme.warnColor;text:planView.tr("Сейчас считан геймпад, а не приёмник. Переподключите устройства и считайте версии снова.")}
                Label{Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.plan.canFlash&&planView.plan.nextChip==="dongle"?planView.theme.okColor:planView.theme.textDim;text:planView.planText(String(planView.plan.message||""))}
                Repeater{model:planView.warnings;delegate:Label{required property var modelData;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.warnColor;text:"• "+planView.planText(String(modelData))}}
                Label{visible:!!planView.firmware.error && planView.firmware.error!==planView.firmware.status && planView.firmware.error!==planView.plan.siPrewriteResult && planView.firmware.error!==planView.plan.siPostwriteResult;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.badColor;text:planView.planText(planView.firmware.error)}
                RowLayout {
                    Layout.fillWidth:true
                    BusyIndicator{running:planView.locked;visible:running;Layout.preferredWidth:24;Layout.preferredHeight:24}
                    FirmwareActionButton{paletteSource:planView.theme;primary:true;objectName:"dongleInspectButton";text:planView.tr("Считать версии");enabled:!planView.locked&&!!planView.plan.canInspect;onClicked:planView.firmware.inspectFirmwarePlan()}
                    FirmwareActionButton{paletteSource:planView.theme;primary:true;objectName:"dongleCheckButton";text:planView.tr("Проверить без записи");enabled:!planView.locked&&!!planView.plan.canDryRun&&planView.plan.nextChip==="dongle";onClicked:planView.firmware.dryRunFirmwarePlan()}
                    FirmwareActionButton{paletteSource:planView.theme;danger:true;objectName:"dongleFlashButton";text:planView.tr("Прошить…");enabled:!planView.locked&&!!planView.plan.canFlash&&planView.plan.nextChip==="dongle";onClicked:nativeFlashDialog.ask()}
                }
                Button{text:planView.tr("Отменить");visible:planView.firmware.busy&&!planView.firmware.externalPending&&!!planView.firmware.operation;enabled:visible;onClicked:planView.firmware.cancelOperation()}
            }
        }
        footer:RowLayout {
            Item{Layout.fillWidth:true}
            Button{text:planView.tr("Закрыть");onClicked:dongleDialog.close()}
        }
    }
    ColumnLayout {
        Layout.fillWidth:true;spacing:12
        Rectangle {
            visible: planView.planExpanded && (!!planView.plan.inspected || planView.controllerStages.length > 0)
            Layout.fillWidth:true;Layout.preferredWidth:1;Layout.alignment:Qt.AlignTop;implicitHeight:stageBody.implicitHeight+24;radius:12;color:planView.theme.surface;border.color:planView.theme.border
            ColumnLayout {
                id:stageBody;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:12;y:12;spacing:7
                RowLayout{
                    Layout.fillWidth:true
                    Label{text:planView.planComplete ? planView.tr("Компоненты проверены") : planView.tr("Состояние устройства");color:planView.theme.textMain;font.bold:true;Layout.fillWidth:true}

                }
                Label{objectName:"firmwareTechnicalDevice";visible:planView.planExpanded&&!!planView.device.location;Layout.fillWidth:true;wrapMode:Text.WrapAnywhere;color:planView.theme.textDim;font.pixelSize:11;text:String(planView.device.location||"")+" · CRC "+String(planView.device.crc||"—")}
                Label{visible:planView.planExpanded;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.textDim;font.pixelSize:11;text:planView.tr("Переход на 7.2: совместимые RF и SI до Main. Приёмник — отдельно. Каждый запуск подтверждается вручную, после записи нужно снова считать версии.")}
                Repeater {
                    model:planView.planExpanded ? planView.controllerStages : []
                    delegate:Rectangle {
                        id:stage;required property var modelData;readonly property string shownStatus: modelData.chip===planView.plan.nextChip && planView.plan.dryRunReady ? "verified" : String(modelData.status||"");Layout.fillWidth:true;implicitHeight:stageInfo.implicitHeight+14;radius:8;color:planView.theme.surfaceRaised;border.color:modelData.chip===planView.plan.nextChip?planView.theme.accent:planView.theme.border
                        ColumnLayout {
                            id:stageInfo;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:7;y:7;spacing:4
                            RowLayout {
                                Layout.fillWidth:true
                                Label{text:planView.chipLabel(stage.modelData.chip);font.bold:true;color:planView.theme.textMain;Layout.fillWidth:true;wrapMode:Text.WrapAnywhere}
                                Rectangle{
                                    implicitWidth:stageLabelText.implicitWidth+12;implicitHeight:22;radius:6;color:"#202635";border.color:planView.stageColor(stage.shownStatus)
                                    Label{id:stageLabelText;anchors.centerIn:parent;text:planView.stageLabel(stage.shownStatus);color:planView.stageColor(stage.shownStatus);font.pixelSize:10}
                                }
                            }
                            Label {Layout.fillWidth:true;text:String(stage.modelData.current||"—")+"  →  "+String(stage.modelData.target||"—");color:planView.theme.textMain;font.bold:true;wrapMode:Text.WrapAnywhere}
                            Label {Layout.fillWidth:true;visible:!!stage.modelData.reason;text:planView.planText(String(stage.modelData.reason||""));color:planView.theme.textDim;font.pixelSize:11;wrapMode:Text.WordWrap}
                        }
                    }
                }
                Label{visible:planView.planExpanded&&!planView.controllerStages.length;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.textDim;text:planView.tr("План появится после считывания устройства и сопоставления образов.")}
            }
        }
    }
    Rectangle {
        visible:planView.locked||!!planView.firmware.error||!!planView.firmware.liveOutput||!!planView.firmware.lastOutput
        Layout.fillWidth:true;implicitHeight:outBody.implicitHeight+24;radius:12;color:planView.theme.surface;border.color:planView.firmware.error?planView.theme.badColor:planView.theme.border
        ColumnLayout {
            id:outBody;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:12;y:12;spacing:7
            RowLayout{
                Layout.fillWidth:true
                BusyIndicator{running:planView.locked;visible:running;Layout.preferredWidth:22;Layout.preferredHeight:22}
                Label{objectName:"nativeOutputHeadline";text:planView.planText(String(planView.firmware.status===planView.plan.siPrewriteResult||planView.firmware.status===planView.plan.siPostwriteResult?planView.tr("Ход проверки"):planView.firmware.status||planView.tr("Ход проверки")));Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.firmware.error?planView.theme.badColor:planView.theme.textMain;font.bold:true}
                Button{text:planView.tr("Отменить");visible:planView.firmware.busy&&!planView.firmware.externalPending&&!!planView.firmware.operation;enabled:visible;onClicked:planView.firmware.cancelOperation()}
            }
            Label{visible:!!planView.firmware.error && planView.firmware.error!==planView.firmware.status && planView.firmware.error!==planView.plan.siPrewriteResult && planView.firmware.error!==planView.plan.siPostwriteResult;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.badColor;text:planView.planText(planView.firmware.error)}
            ToolButton{visible:!!planView.firmware.liveOutput||!!planView.firmware.lastOutput;text:planView.tr("Технические подробности")+(planView.technicalExpanded?"  ▴":"  ▾");onClicked:planView.technicalExpanded=!planView.technicalExpanded}
            TextArea{visible:planView.technicalExpanded&&!!text;Layout.fillWidth:true;Layout.preferredHeight:130;readOnly:true;selectByMouse:true;font.family:"monospace";font.pixelSize:11;wrapMode:TextEdit.WrapAnywhere;color:planView.theme.textMain;text:planView.firmware.liveOutput||planView.firmware.lastOutput||"";background:Rectangle{radius:7;color:"#101520";border.color:planView.theme.border}}
        }
    }
}
