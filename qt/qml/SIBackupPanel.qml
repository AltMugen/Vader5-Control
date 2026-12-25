import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

Rectangle {
    id: panel
    required property var firmware
    property var theme
    property var translator
    readonly property var backupState: firmware.siBackup || ({})
    function tr(s) { return translator ? translator(s) : s }
    implicitHeight: body.implicitHeight + 32
    radius: 12
    color: theme ? theme.surface : "#1b1e26"
    border.color: theme ? theme.border : "#303749"
    component BackupButton: ActionButton {
        id: action
        property bool primary:false
        implicitHeight:36
        leftPadding:12;rightPadding:12
        background:Rectangle { radius:8;color:!action.enabled?panel.theme.surfaceRaised:action.primary?panel.theme.accent:action.hovered?"#243d5b":panel.theme.surfaceRaised;border.color:action.primary&&action.enabled?panel.theme.accent:panel.theme.border }
        contentItem:Label { color:!action.enabled?panel.theme.textDim:action.primary?"#ffffff":panel.theme.textMain;text:action.text;horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter }
    }
    FileDialog {
        id: loaderDialog
        title: panel.tr("Выбрать служебный компонент SI")
        nameFilters: ["BR23 loader (*.bin)", "*"]
        onAccepted: firmware.importBackupLoader(selectedFile.toString())
    }
    Dialog {
        id: confirm
        modal: true
        anchors.centerIn: Overlay.overlay
        title: panel.tr("Подтвердить только чтение SI")
        standardButtons: Dialog.Ok | Dialog.Cancel
        width: Math.min(540, panel.width-32)
        contentItem: ColumnLayout { Label { Layout.fillWidth:true; wrapMode:Text.WordWrap; text:panel.tr("Геймпад временно перейдёт в BR23. Будут считаны две полные копии SI, без стирания и записи. После успешной сверки прошивальщик проверит возвращение исходного устройства. Не отключайте USB и питание.") } }
        onAccepted: { firmware.startSIBackup(filename.text,currentOpt.checked); currentOpt.checked=false }
    }
    ColumnLayout {
        id: body
        x:16; y:16; width:parent.width-32; spacing:12
        Label { text:panel.tr("Резервная копия SI"); font.bold:true;font.pixelSize:21; color:panel.theme.textMain }
        Label { Layout.fillWidth:true; wrapMode:Text.WordWrap; text:panel.tr("Только чтение · 512 КиБ · не прошивка. Поддерживается проводной F5 с RF 1.0.4.8, Main 7.1.5.4 и SI 3.5.1.8/3.6.0.5. Кастомный Main 7.2.2.8 + SI 3.6.0.5 — экспериментальный режим. На одном таком геймпаде под Windows подтверждены два полных чтения и возврат в обычный режим; восстановление штатной SI 3.6.0.5 из совместимой палитровой модификации проверено на одном Windows-контроллере; откат 3.6.0.5 → 3.5.1.8 подтверждён отдельной сверкой; обратный переход пока не проверен."); color:panel.theme.textDim }
        Label { Layout.fillWidth:true;wrapMode:Text.WordWrap; color:panel.theme.warnColor;text:panel.tr("Отключите приёмник, закройте Steam и игры. На Linux требуется sudo и изолированная USB-шина.") }
        RowLayout {
            visible:!!panel.backupState.adminNeeded;Layout.fillWidth:true;spacing:10
            Label {Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textDim;text:panel.tr("Для SI нужны права администратора.")}
            BackupButton {objectName:"siBackupAdminRestartButton";visible:!!panel.backupState.adminRestartAvailable;primary:true;text:panel.tr("Перезапустить от имени администратора");enabled:!panel.backupState.busy&&!(typeof firmwareCatalogController!=="undefined"&&firmwareCatalogController&&firmwareCatalogController.busy);onClicked:firmware.restartAsAdministrator("backup")}
        }
        Label {visible:!!panel.backupState.adminNeeded&&!panel.backupState.adminRestartAvailable;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textDim;text:panel.tr("Откройте Vader5-Control.exe от имени администратора в папке программы.")}
        Label {visible:!!panel.backupState.adminNeeded&&!!panel.backupState.adminRestartStatus;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textDim;text:panel.tr(panel.backupState.adminRestartStatus||"")}
        RowLayout {
            Layout.fillWidth:true
            BackupButton { objectName:"siBackupInspect";text:panel.tr("Считать версии");enabled:!!panel.backupState.canInspect;onClicked:firmware.inspectFirmwarePlan() }
            Label { Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.backupState.supported?panel.theme.okColor:panel.theme.warnColor;text:panel.backupState.device || panel.tr("Сначала считайте устройство.") }
        }
        Label { visible:!!panel.backupState.device&&!panel.backupState.supported;Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.warnColor;text:panel.tr("Несовместимое сочетание версий. Чтение заблокировано.") }
        RowLayout {
            Layout.fillWidth:true
            BackupButton { objectName:"siBackupLoaderLocal";text:panel.tr("Выбрать служебный компонент SI");enabled:!panel.backupState.busy;onClicked:loaderDialog.open() }
            BackupButton { objectName:"siBackupLoaderDownload";text:panel.tr("Скачать или проверить загрузчик");enabled:!panel.backupState.busy;onClicked:firmware.prepareBackupLoader() }
            BackupButton { objectName:"siBackupLoaderCancel";text:panel.tr("Отменить загрузку");visible:!!panel.backupState.loading;enabled:!panel.backupState.loaderCancelling;onClicked:firmware.cancelSILoader() }
        }
        Label { visible:!!panel.backupState.loading&&(panel.backupState.loaderRetryAttempt>0||panel.backupState.loaderCancelling);Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.warnColor;text:panel.backupState.loaderCancelling?panel.tr("Отмена сетевой операции…"):panel.tr("Временный сбой сети. Повтор запроса")+" "+panel.backupState.loaderRetryAttempt+" / "+panel.backupState.loaderRetryTotal }
        Label { Layout.fillWidth:true;wrapMode:Text.WrapAnywhere;color:panel.backupState.loader?panel.theme.okColor:panel.theme.textDim;text:panel.backupState.loader || panel.tr("Нужен проверенный BR23 loader.") }
        Label { text:panel.tr("Новое имя резервной копии");color:panel.theme.textMain;font.bold:true }
        TextField { id:filename;objectName:"siBackupFilename";Layout.fillWidth:true;text:panel.backupState.name||"";enabled:!panel.backupState.busy;selectByMouse:true }
        Label { Layout.fillWidth:true;wrapMode:Text.WrapAnywhere;color:panel.theme.textDim;text:(panel.backupState.directory||"")+" / "+filename.text }
        CheckBox { id:currentOpt;objectName:"siBackupCurrentOptIn";visible:!!panel.backupState.current;enabled:!panel.backupState.busy;text:panel.tr("Подтверждаю известный кастомный Main 7.2.2.8 (экспериментально)");onVisibleChanged:if(!visible)checked=false }
        BackupButton { objectName:"siBackupStart"; primary:true; text:panel.tr("Создать резервную копию SI");enabled:!!panel.backupState.ready&&!panel.backupState.adminNeeded&&(!panel.backupState.current||currentOpt.checked)&&filename.text.length>0;onClicked:confirm.open() }
        Label { objectName:"siBackupStatus";visible:!!panel.backupState.status&&!(panel.backupState.adminNeeded&&panel.backupState.status==="SI требует прав администратора. Устройство не переключено в BR23.");Layout.fillWidth:true;wrapMode:Text.WordWrap;color:panel.theme.textMain;text:panel.tr(panel.backupState.status||"") }
        Label { visible:!!panel.backupState.output;Layout.fillWidth:true;wrapMode:Text.WrapAnywhere;color:panel.theme.textDim;text:panel.backupState.output||"" }
        Label { visible:!firmware.externalPending && !!panel.backupState.output && !!panel.backupState.log;Layout.fillWidth:true;wrapMode:Text.WrapAnywhere;color:panel.theme.textDim;text:panel.backupState.log||"";font.family:"monospace";font.pixelSize:11 }
    }
}
