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
    readonly property var nextStage: stages.find(row => row.chip === plan.nextChip) || ({chip:"",current:"",target:"",path:"",reason:""})
    Layout.fillWidth: true
    spacing: 12

    function tr(text) { return translator(text) }
    function planText(message) {
        let source=String(message||"")
        if (typeof bridge === "undefined" || !bridge || bridge.language!=="ru") return tr(source)
        const ru={
            "Inspect the connected device first":"Сначала выполните inspect подключённого устройства.",
            "Main rollback does not roll back SI, RF, receiver or settings.":"Откат Main не откатывает SI, RF, приёмник или настройки.",
            "Automatic downgrade of RF/dongle/SI is not supported. Select only exact Main 7.1.5.4 for deliberate rollback.":"Автоматический откат RF/SI/приёмника не поддерживается. Для осознанного отката выберите только точный Main 7.1.5.4.",
            "Connect controller by USB cable; unplug receiver first":"Подключите геймпад кабелем USB, сначала отключив приёмник.",
            "RF 1.0.4.8 is required before SI/Main":"Перед SI/Main требуется RF 1.0.4.8.",
            "Automatic RF downgrade refused":"Автоматический откат RF заблокирован.",
            "Fresh installed RF CRC matches selected image":"Считанный CRC установленной RF совпадает с выбранным образом.",
            "Update RF first; exact active CRC readback required":"Сначала обновите RF; потребуется точная сверка активного CRC.",
            "Native SI payload/backup verified by CLI; fresh reported version confirmed":"CLI проверил данные SI и резервную копию; свежая считанная версия подтверждена.",
            "Reported SI version meets requirement; not byte-verified":"Считанная версия SI соответствует требованию; побайтовое совпадение не проверено.",
            "Automatic SI downgrade refused":"Автоматический откат SI заблокирован.",
            "Native SI only supports Main 7.1.5.4, SI 3.5.1.8, RF exactly 1.0.4.8":"Нативная SI поддерживает только Main 7.1.5.4, SI 3.5.1.8 и строго RF 1.0.4.8.",
            "Select exact source SI 3.5.1.8, target SI 3.6.0.5 and pinned BR23 loader":"Выберите точные SI 3.5.1.8 (исходник), SI 3.6.0.5 (новый образ) и закреплённый загрузчик BR23.",
            "Complete exact RF 1.0.4.8 before SI":"Сначала завершите обновление до точной RF 1.0.4.8.",
            "Native SI experimental; source backup and root/admin required":"Нативная SI экспериментальна; нужны резервная копия исходника и права root/администратора.",
            "SI: isolated USB bus on Linux; Windows hardware not yet tested. No automatic retry.":"SI: изолированная USB-шина на Linux; физический Windows-тест пока не проводился. Автоматического повтора нет.",
            "Unsupported Main transition":"Переход Main не поддерживается.",
            "Finish RF and compatible SI first":"Сначала завершите обновление совместимых RF и SI.",
            "Native CLI verified spare slot and restart; Main has no active CRC readback":"CLI проверил запасной слот и перезапуск; Main не выдаёт CRC активного образа.",
            "Same Main version does not prove same binary; explicit flash required":"Совпадение версии Main не доказывает совпадение образа; нужна явная запись.",
            "After controller stages, unplug cable and inspect paired receiver":"После этапов геймпада отключите кабель и выполните inspect спаренного приёмника.",
            "Current receiver requires paired compatible Main/SI":"Обновление приёмника требует спаренного геймпада с совместимыми Main/SI.",
            "Automatic receiver downgrade refused":"Автоматический откат приёмника заблокирован.",
            "Fresh installed receiver CRC matches selected image":"Считанный CRC приёмника совпадает с выбранным образом.",
            "Keep controller awake and paired; exact receiver CRC readback required":"Оставьте геймпад включённым и спаренным; потребуется точная сверка CRC приёмника.",
            "Previous wired inspect or native completion; SI match means reported version only":"Подтверждено прежним кабельным inspect или нативным завершением; совпадение SI означает только считанную версию.",
            "Custom image version is locally declared, not authenticated by CLI; native Go must verify target and image before any dry run.":"Версия кастомного образа заявлена локально, не удостоверена CLI; Go должен проверить цель и образ перед dry run.",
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
            "CLI did not return one verified F5 identity/version/CRC record":"CLI не вернул единственную проверенную запись F5 с идентичностью, версией и CRC.",
            "Offline CLI verification does not match chosen artifact":"Офлайн verify CLI не совпал с выбранным артефактом.",
            "Native CLI SI version mismatch":"Версия SI по нативному CLI не совпадает.",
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
            si_target:tr("SI · новый образ"), target_si:tr("SI · новый образ"), si_new:tr("SI · новый образ"),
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
            incompatible:tr("Несовместим"),reconnect:tr("Переподключите"),done:tr("Проверен"),dry_run:tr("Dry run пройден")}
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

    FileDialog {
        id: firmwareFilesDialog
        title: planView.tr("Выбрать образы прошивки")
        fileMode: FileDialog.OpenFiles
        nameFilters: [planView.tr("Образы и загрузчики (*.bin *.ufw)"),planView.tr("Все файлы (*)")]
        onAccepted: planView.addUrls(selectedFiles)
    }
    Dialog {
        id: customImageHelp
        title:planView.tr("Своя сборка прошивки")
        modal:true;anchors.centerIn:Overlay.overlay;width:Math.min(570,Overlay.overlay.width-48);height:Math.min(420,Overlay.overlay.height-64);standardButtons:Dialog.Close
        contentItem:ColumnLayout {
            spacing:8
            Label{Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.textMain;text:planView.tr("Для новой кастомной сборки положите рядом с образом файл <имя образа>.json. Укажите модель, компонент, заявленную версию, SHA-256, размер и исходный commit. Затем выберите только образ.")}
            TextArea{Layout.fillWidth:true;Layout.fillHeight:true;readOnly:true;selectByMouse:true;font.family:"monospace";font.pixelSize:11;wrapMode:TextEdit.WrapAnywhere;color:planView.theme.textMain;text:JSON.stringify({schema:"vader5-native-image-v1",model:"Flydigi Vader 5 Pro",target:"main",version:"7.2.2.8",sha256:"<64 hex>",size:123456,source_commit:"<40 hex>"},null,2);background:Rectangle{radius:8;color:"#111827";border.color:planView.theme.border}}
            Label{Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.warnColor;font.pixelSize:11;text:planView.tr("Версия из metadata заявлена автором, не удостоверена CLI. Перед записью обязательны verify и dry run. Поддерживаемые цели и версии: Main 7.2.2.8, RF 1.0.4.8, приёмник 0.4.8.5.")}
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
            requestedFiles=planView.files.filter(f=>String(requestedChip).toLowerCase()==="si" ? ["si-source","si-target","loader"].indexOf(String(f.role))>=0 : String(f.path)===String(requestedStage.path)||String(f.role)===String(requestedChip))
            ack.checked=false;open()
        }
        contentItem: ColumnLayout {
            spacing: 8
            ScrollView {
                Layout.fillWidth:true;Layout.fillHeight:true;clip:true;contentWidth:availableWidth
                ColumnLayout {
                    width:parent.width;spacing:9
                    Label {Layout.fillWidth:true;text:planView.chipLabel(nativeFlashDialog.requestedChip)+"  ·  "+String(nativeFlashDialog.requestedStage.current||"—")+" → "+String(nativeFlashDialog.requestedStage.target||"—");font.bold:true;font.pixelSize:20;color:planView.theme.textMain;wrapMode:Text.WordWrap}
                    Label {Layout.fillWidth:true;text:planView.tr("Будет открыт терминал только для выбранного компонента. CLI повторно проверит устройство и попросит родное подтверждение; приложение не вводит пароль или подтверждение и не пишет в фоне.");color:planView.theme.textMain;wrapMode:Text.WordWrap}
                    Label {Layout.fillWidth:true;text:planView.tr("Не отключайте USB и питание. Закройте Steam, Space Station и другие программы управления. После окончания требуется новое inspect; следующий компонент не запускается автоматически.");color:planView.theme.warnColor;wrapMode:Text.WordWrap}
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
                    Label {Layout.fillWidth:true;visible:String(nativeFlashDialog.requestedChip).toLowerCase()==="si";text:planView.tr("SI использует исходный образ, новый образ, загрузчик и резервную копию. Подтверждения и возможные права администратора — только в терминале.");color:planView.theme.warnColor;wrapMode:Text.WordWrap;font.pixelSize:11}
                }
            }
            CheckBox {id:ack;objectName:"nativeFlashAcknowledgement";text:planView.tr("Я понимаю риск и хочу открыть терминал");Layout.fillWidth:true}
        }
        footer: RowLayout {
            spacing:10
            Item{Layout.fillWidth:true}
            Button{text:planView.tr("Отмена");onClicked:nativeFlashDialog.close()}
            Button {
                objectName:"confirmNativeFlashButton"
                text:planView.tr("Открыть терминал")
                enabled:ack.checked && !planView.locked && !!planView.plan.canFlash && nativeFlashDialog.requestedChip===planView.plan.nextChip
                onClicked:{let chip=nativeFlashDialog.requestedChip;nativeFlashDialog.close();planView.firmware.flashFirmwareComponent(chip)}
                background:Rectangle{radius:8;color:parent.enabled?"#a95160":planView.theme.surfaceRaised;border.color:parent.enabled?planView.theme.badColor:planView.theme.border}
            }
        }
    }

    Rectangle {
        Layout.fillWidth:true;implicitHeight:backendBody.implicitHeight+26;radius:13;color:planView.theme.surface;border.color:planView.theme.border
        ColumnLayout {
            id:backendBody;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:14;y:13;spacing:5
            RowLayout {
                Layout.fillWidth:true
                Label{text:planView.tr("Нативный Go-прошивальщик");font.pixelSize:19;font.bold:true;color:planView.theme.textMain;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                Rectangle {
                    implicitWidth:backendBadge.implicitWidth+16;implicitHeight:26;radius:7;color:planView.plan.binaryPinned?"#17342e":"#362b1c";border.color:planView.plan.binaryPinned?planView.theme.okColor:planView.theme.warnColor
                    Label{id:backendBadge;anchors.centerIn:parent;text:planView.plan.binaryPinned?planView.tr("Проверенный backend"):planView.tr("Нужен проверенный Go");color:planView.plan.binaryPinned?planView.theme.okColor:planView.theme.warnColor;font.pixelSize:11}
                }
                Button{visible:!planView.plan.binaryPinned;text:planView.tr("Встроенный");enabled:!planView.selectionLocked;onClicked:planView.firmware.usePinnedNativeBinary()}
                Button{text:planView.tr("Выбрать…");enabled:!planView.selectionLocked;onClicked:planView.chooseBackend()}
            }
            Label {
                Layout.fillWidth:true;wrapMode:Text.WrapAnywhere;color:planView.theme.textDim;font.pixelSize:11
                text:planView.firmware.binaryReady?planView.firmware.binaryName+"  ·  SHA-256 "+planView.firmware.binarySha256.slice(0,12)+"…":planView.tr("Проверьте локальный бинарник PR. Автоматического скачивания и обращения к серверу прошивок нет.")
            }
            Label{visible:!!planView.plan.platformWarning||!planView.plan.platformSupported;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.warnColor;font.pixelSize:11;text:planView.planText(String(planView.plan.platformWarning||planView.tr("На этой платформе нативный план или запись не подтверждены. Используйте ручной режим только при подтверждённой совместимости.")))}
            Label{visible:Qt.platform.os==="windows"&&!planView.plan.platformWarning;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.warnColor;font.pixelSize:11;text:planView.tr("Windows: экспериментальная поддержка; права администратора и подтверждения вводятся вручную. Физическая проверка Windows не проводилась.")}
        }
    }

    Rectangle {
        id: dropCard
        objectName:"firmwareDropZone"
        Layout.fillWidth:true;implicitHeight:dropBody.implicitHeight+30;radius:14;color:drop.hasDrag?"#213b5d":"#17263a";border.color:drop.hasDrag?planView.theme.accent:"#456b9a";border.width:drop.hasDrag?2:1
        DropArea{id:drop;anchors.fill:parent;enabled:!planView.selectionLocked;onDropped:d=>{if(d.hasUrls){planView.addUrls(d.urls);d.acceptProposedAction()}}}
        RowLayout {
            id:dropBody;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:16;y:15;spacing:14
            Rectangle{Layout.preferredWidth:47;Layout.preferredHeight:47;radius:12;color:"#243d5b";Label{anchors.centerIn:parent;text:"↓";font.bold:true;font.pixelSize:28;color:planView.theme.accent}}
            ColumnLayout{
                Layout.fillWidth:true;spacing:4
                Label{text:planView.tr("Перетащите файлы прошивки сюда");color:planView.theme.textMain;font.pixelSize:18;font.bold:true;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                Label{text:planView.tr("Main / RF / SI / загрузчик / приёмник · несколько файлов .bin и .ufw. Выбор файлов не запускает запись.");color:planView.theme.textDim;font.pixelSize:12;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                ToolButton{text:planView.tr("Своя сборка?");implicitHeight:22;onClicked:customImageHelp.open();contentItem:Label{text:parent.text;color:planView.theme.accent;font.pixelSize:11;verticalAlignment:Text.AlignVCenter}}
            }
            Button {
                objectName:"chooseFirmwareFilesButton"
                text:planView.tr("Выбрать файлы…");enabled:!planView.selectionLocked;onClicked:firmwareFilesDialog.open()
                background:Rectangle{radius:9;color:parent.enabled?planView.theme.accent:planView.theme.surfaceRaised}
                contentItem:Label{text:parent.text;font.bold:true;color:parent.enabled?"#0b1624":planView.theme.textDim;horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter;leftPadding:12;rightPadding:12}
            }
        }
    }

    RowLayout {
        Layout.fillWidth:true;spacing:8
        Label{text:planView.tr("Проверка подключения и плана");font.bold:true;color:planView.theme.textMain;Layout.fillWidth:true;wrapMode:Text.WordWrap}
        Button{objectName:"nativeInspectButton";text:"inspect";enabled:!planView.locked&&!!planView.plan.canInspect;onClicked:planView.firmware.inspectFirmwarePlan()}
        Button{objectName:"nativeDryRunButton";text:planView.tr("verify + dry run");enabled:!planView.locked&&!!planView.plan.canDryRun;onClicked:planView.firmware.dryRunFirmwarePlan()}
        Button{
            objectName:"nativeFlashButton"
            text:planView.plan.nextChip?planView.tr("Прошить")+" "+planView.chipLabel(planView.plan.nextChip)+"…":planView.tr("Прошить…")
            enabled:!planView.locked&&!!planView.plan.canFlash;onClicked:nativeFlashDialog.ask()
            background:Rectangle{radius:8;color:parent.enabled?"#a95160":planView.theme.surfaceRaised;border.color:parent.enabled?planView.theme.badColor:planView.theme.border}
        }
    }
    Label {
        Layout.fillWidth:true;color:planView.plan.canFlash?planView.theme.okColor:planView.theme.textDim;wrapMode:Text.WordWrap;font.pixelSize:12
        text:planView.planText(String(planView.plan.message||planView.tr("Выполните inspect и добавьте нужные образы. Проверки не изменяют устройство.")))
    }
    Rectangle {
        visible:planView.missing.length>0 || planView.warnings.length>0
        Layout.fillWidth:true;implicitHeight:warningBody.implicitHeight+24;radius:10;color:"#30271d";border.color:planView.theme.warnColor
        ColumnLayout {
            id:warningBody;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:12;y:12;spacing:5
            Label{visible:planView.missing.length>0;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.warnColor;font.bold:true;text:planView.tr("Не хватает файлов:")+" "+planView.missing.map(role=>planView.roleLabel(role)).join(" · ")}
            Repeater{model:planView.warnings;delegate:Label{required property var modelData;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.warnColor;text:"• "+planView.planText(String(modelData))}}
        }
    }
    GridLayout {
        Layout.fillWidth:true;columns:planView.width>=710?2:1;columnSpacing:12;rowSpacing:12
        Rectangle {
            Layout.fillWidth:true;Layout.preferredWidth:1;Layout.alignment:Qt.AlignTop;implicitHeight:fileBody.implicitHeight+24;radius:12;color:planView.theme.surface;border.color:planView.theme.border
            ColumnLayout {
                id:fileBody;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:12;y:12;spacing:7
                RowLayout {
                    Layout.fillWidth:true
                    Label{text:planView.tr("Выбранные файлы")+" · "+planView.files.length;color:planView.theme.textMain;font.bold:true;Layout.fillWidth:true}
                    Button{text:planView.tr("Очистить");enabled:!planView.selectionLocked&&planView.files.length>0;onClicked:planView.firmware.clearFirmwareFiles()}
                }
                Label {visible:!planView.files.length;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.textDim;text:planView.tr("Добавьте хотя бы один локальный образ. Неподтверждённые или конфликтующие файлы не попадут в план записи.")}
                Repeater {
                    model:planView.files
                    delegate:Rectangle {
                        id:fileRow;required property var modelData;Layout.fillWidth:true;implicitHeight:fileInfo.implicitHeight+14;radius:8;color:planView.theme.surfaceRaised;border.color:modelData.error?planView.theme.badColor:planView.theme.border
                        RowLayout {
                            id:fileInfo;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:7;y:7;spacing:5
                            ColumnLayout {
                                Layout.fillWidth:true;Layout.minimumWidth:0;spacing:3
                                Label{text:planView.roleLabel(fileRow.modelData.role)+(fileRow.modelData.version?" · "+fileRow.modelData.version:"")+(!fileRow.modelData.verified&&!fileRow.modelData.error?" · "+planView.tr("Нужен verify"):"");color:fileRow.modelData.verified?planView.theme.okColor:fileRow.modelData.error?planView.theme.badColor:planView.theme.warnColor;font.bold:true;font.pixelSize:11;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                                Label{text:String(fileRow.modelData.name||fileRow.modelData.path||"—");color:planView.theme.textMain;font.pixelSize:12;Layout.fillWidth:true;wrapMode:Text.WrapAnywhere}
                                Label{visible:!!fileRow.modelData.sha256;text:String(fileRow.modelData.size||0)+" B · SHA-256 "+String(fileRow.modelData.sha256||"").slice(0,12)+"…";font.pixelSize:10;color:planView.theme.textDim;Layout.fillWidth:true;wrapMode:Text.WrapAnywhere}
                                Label{visible:!!fileRow.modelData.error;text:planView.planText(String(fileRow.modelData.error||""));color:planView.theme.badColor;font.pixelSize:11;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                            }
                            ToolButton{text:"×";enabled:!planView.selectionLocked;onClicked:planView.firmware.removeFirmwareFile(String(fileRow.modelData.path));ToolTip.visible:hovered;ToolTip.text:planView.tr("Убрать из плана")}
                        }
                    }
                }
            }
        }
        Rectangle {
            Layout.fillWidth:true;Layout.preferredWidth:1;Layout.alignment:Qt.AlignTop;implicitHeight:stageBody.implicitHeight+24;radius:12;color:planView.theme.surface;border.color:planView.theme.border
            ColumnLayout {
                id:stageBody;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:12;y:12;spacing:7
                RowLayout{
                    Layout.fillWidth:true
                    Label{text:planView.tr("План по компонентам");color:planView.theme.textMain;font.bold:true;Layout.fillWidth:true}
                    Label{text:planView.plan.inspected?planView.tr("Устройство считано"):planView.tr("Нужен inspect");color:planView.plan.inspected?planView.theme.okColor:planView.theme.warnColor;font.pixelSize:11}
                }
                Label{visible:!!planView.device.location;Layout.fillWidth:true;wrapMode:Text.WrapAnywhere;color:planView.theme.textMain;font.pixelSize:11;text:String(planView.device.location||"")+" · Main "+String(planView.device.main||"—")+" · SI "+String(planView.device.si||"—")+" · "+planView.chipLabel(planView.device.kind||"")+" "+String(planView.device.version||"—")+" · CRC "+String(planView.device.crc||"—")}
                Label{Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.textDim;font.pixelSize:11;text:planView.tr("Переход на 7.2: совместимые RF и SI до Main. Приёмник — отдельно. Каждый запуск подтверждается вручную, после записи нужен повторный inspect.")}
                Repeater {
                    model:planView.stages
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
                Label{visible:!planView.stages.length;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.textDim;text:planView.tr("План появится после считывания устройства и сопоставления образов.")}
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
                Label{text:planView.planText(String(planView.firmware.status||planView.tr("Ход проверки")));Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.firmware.error?planView.theme.badColor:planView.theme.textMain;font.bold:true}
                Button{text:planView.tr("Отменить");visible:planView.firmware.busy&&!planView.firmware.externalPending&&!!planView.firmware.operation;enabled:visible;onClicked:planView.firmware.cancelOperation()}
            }
            Label{visible:!!planView.firmware.error;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:planView.theme.badColor;text:planView.planText(planView.firmware.error)}
            TextArea{visible:!!text;Layout.fillWidth:true;Layout.preferredHeight:130;readOnly:true;selectByMouse:true;font.family:"monospace";font.pixelSize:11;wrapMode:TextEdit.WrapAnywhere;color:planView.theme.textMain;text:planView.firmware.liveOutput||planView.firmware.lastOutput||"";background:Rectangle{radius:7;color:"#101520";border.color:planView.theme.border}}
        }
    }
}
