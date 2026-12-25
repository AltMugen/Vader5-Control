"""Actual QML + real native plan, synthetic identity and no device/CLI."""
import sys,tempfile,time
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import QMetaObject,Q_ARG,QUrl,QObject
from PySide6.QtQuick import QQuickItem
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from vader5qt import native_flasher as native, firmware
from vader5qt.firmware_catalog_qt import CatalogController
from ux_smoke import Bridge,I18n,OfflineReader,OfflineFirmware
from test_native_flasher import artifact,wired,current_files

def main(output):
    out=Path(output);out.mkdir(parents=True,exist_ok=True)
    app=QGuiApplication([])
    with tempfile.TemporaryDirectory() as d,patch.object(firmware,'_platform_name',return_value='win32'),patch.object(native,'binary_pinned',return_value=True),patch.object(native,'platform_supported',return_value=True),patch.object(firmware.FirmwareController,'_windows_si_admin',return_value=True):
        root=Path(d);bridge=Bridge(prefs_path=root/'prefs.json',reader=OfflineReader())
        fw=OfflineFirmware(terminal_state_dir=root/'external');fw.bind_bridge(bridge)
        fw._binary={'path':'fixture','sha256':'a'*64,'size':1,'name':'fixture'}
        calls=[];fw._admin_restart_callback=lambda mode:calls.append(mode) or False
        ctl=CatalogController(app,read=lambda *_: (_ for _ in ()).throw(AssertionError('unexpected network')),cache=root)
        engine=QQmlApplicationEngine()
        for key,value in [('bridge',bridge),('firmwareController',fw),('i18n',I18n(app)),('firmwareCatalogController',ctl)]:engine.rootContext().setContextProperty(key,value)
        engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1]/'qml'/'Main.qml')))
        win=engine.rootObjects()[0];win.resize(1280,920);win.show()
        def pause(seconds=.4):
            end=time.monotonic()+seconds
            while time.monotonic()<end:app.processEvents();time.sleep(.02)
        def find(name):
            item=win.findChild(QQuickItem,name)
            if item is None:
                dialog=win.findChild(QObject,'nativeFlashDialog')
                if dialog:item=dialog.findChild(QQuickItem,name)
            assert item is not None,name
            return item
        def set_plan(files,identity=None,dry=False):
            fw._native_files=files;fw._native_identity=identity;fw._native_inspected_at=time.monotonic();fw._native_completed.clear();fw._native_dry=None
            if dry:
                stages,_,_=native.make_plan(files,identity)
                fw._native_dry=fw._native_key(identity,native.next_stage(stages))
            fw.nativePlanChanged.emit();pause()
        QMetaObject.invokeMethod(win,'navigate',Q_ARG('QVariant',2));pause()
        assert find('firmwareTabs').property('currentIndex')==0
        for tab in (0,1):
            find('firmwareTabs').setProperty('currentIndex',tab);pause()
            for lang in ('ru','en'):
                bridge.setLanguage(lang);pause()
                for state,files,identity,visible in (
                    ('empty',{},None,False),
                    ('main',{'main':artifact('main','7.2.2.8')},wired('7.2.2.8','3.6.0.5','1.0.4.8','24040e04'),False),
                    ('rf',current_files(),wired(),False),
                    ('si',current_files(),wired(rf='1.0.4.8',crc='24040e04'),True),
                ):
                    set_plan(files,identity,dry=state=='si')
                    label=find('siContextNotice');assert label.isVisible()==visible,(tab,lang,state,label.property('text'))
                    assert not find('firmwarePlatformBlocker').isVisible()
                    if visible:
                        assert 'Windows' in label.property('text') and ('не проверен' in label.property('text') if lang=='ru' else 'not been tested' in label.property('text'))
                    if tab==0 and state in ('empty','main','si'):
                        assert win.grabWindow().save(str(out/f'{state}-{lang}.png'))
                    if state=='si':
                        item=find('nativeFlashButton');assert item.property('enabled')
                        assert QMetaObject.invokeMethod(item,'clicked');pause()
                        notice=find('siConfirmationNotice');assert notice.isVisible()
                        assert 'Windows' in notice.property('text') and ('не проверен' in notice.property('text') if lang=='ru' else 'not been tested' in notice.property('text'))
                        assert not find('confirmNativeFlashButton').property('enabled')
                        dialog=win.findChild(QObject,'nativeFlashDialog');assert QMetaObject.invokeMethod(dialog,'close');pause()
        with patch.object(firmware.FirmwareController,'_windows_si_admin',return_value=False):
            for lang in ('ru','en'):
                bridge.setLanguage(lang);pause()
                find('firmwareTabs').setProperty('currentIndex',0);pause()
                set_plan(current_files(),wired(rf='1.0.4.8',crc='24040e04'),dry=True)
                restart=find('siAdminRestartButton');assert restart.isVisible() and restart.property('enabled')
                assert not find('nativeFlashButton').isVisible()
                assert QMetaObject.invokeMethod(restart,'clicked');pause()
                assert calls[-1]=='automatic' and fw._native_identity is not None
                assert not fw.nativePlan['canFlash'] and fw.nativePlan['adminRestartStatus']
                assert win.grabWindow().save(str(out/f'admin-cancel-{lang}.png'))
                assert QMetaObject.invokeMethod(find('siBackupAction'),'clicked');pause()
                restart=find('siBackupAdminRestartButton');assert restart.isVisible() and restart.property('enabled')
                assert QMetaObject.invokeMethod(restart,'clicked');pause()
                assert calls[-1]=='backup';assert win.grabWindow().save(str(out/f'backup-admin-{lang}.png'))
                assert QMetaObject.invokeMethod(find('siBackupAction'),'clicked');pause()
        # Exact pre-write storage refusal is persistent and not duplicated
        # as an unconfirmed write / red journal error in both languages.
        find('firmwareTabs').setProperty('currentIndex',0);pause()
        failure="pre-write SI storage not ready; public RAM loader not established; no flash erase/program, automatic reset not attempted: error31"
        message=fw._si_initial_prewrite_failure_hint(failure)
        fw._native_retry_identity=wired(rf='1.0.4.8',crc='24040e04');fw._native_identity=None;fw._native_dry=None
        isolation=fw._si_initial_prewrite_failure_hint('Verified original wired F5 and source versions. Switching to BR23 for backup and review; no flash write yet.\nSI entry requires an isolated USB bus: disconnect unrelated devices or use a separate hub/controller')
        fw._native_uncertain=True;fw._si_prewrite_result=isolation;fw._native_message=isolation;fw._set_status(isolation,isolation);fw.nativePlanChanged.emit();pause()
        for lang in ('ru','en'):
            bridge.setLanguage(lang);pause()
            label=find('siPrewriteResult');assert label.isVisible()
            assert ('другой USB-порт' in label.property('text') if lang=='ru' else 'another USB port' in label.property('text'))
            assert 'Start 8' not in label.property('text')
            assert find('catalogAutoCheck').property('text')==('Повторить шаг' if lang=='ru' else 'Retry step')
            assert not find('firmwareJournalError').isVisible()
            assert win.grabWindow().save(str(out/f'isolation-refusal-{lang}.png'))
        fw._native_uncertain=True;fw._si_prewrite_result=message;fw._native_message=message;fw._set_status(message,message);fw.nativePlanChanged.emit();pause()
        for lang in ('ru','en'):
            bridge.setLanguage(lang);pause()
            label=find('siPrewriteResult');assert label.isVisible()
            assert ('Запись не началась' in label.property('text') if lang=='ru' else 'Programming did not begin' in label.property('text'))
            assert 'BR23' in label.property('text') and not find('nativePlanStatus').isVisible()
            assert not find('firmwareJournalError').isVisible()
            retry=find('catalogAutoCheck');assert retry.isVisible() and retry.property('enabled')
            assert retry.property('text')==('Повторить шаг' if lang=='ru' else 'Retry step')
            assert find('nativeOutputHeadline').property('text')!=label.property('text')
            assert win.grabWindow().save(str(out/f'prewrite-refusal-{lang}.png'))
        with patch.object(fw,'_native_process') as process:
            assert QMetaObject.invokeMethod(find('catalogAutoCheck'),'clicked')
            process.assert_called_once_with('native-inspect',['inspect'])
        assert not fw.nativePlan['canFlash'] and fw._native_retry_check
        fw._native_retry_check=False;fw._native_retry_identity=None
        postwrite=fw._si_postwrite_failure_hint("program finished but postflight verification failed; keep power connected, do not retry writes or reset: error31")
        fw._si_prewrite_result='';fw._si_postwrite_result=postwrite;fw._native_message=postwrite;fw._set_status(postwrite,postwrite);fw.nativePlanChanged.emit();pause()
        for lang in ('ru','en'):
            bridge.setLanguage(lang);pause()
            label=find('siPrewriteResult');assert label.isVisible()
            assert ('Не отключайте' in label.property('text') if lang=='ru' else 'Keep power' in label.property('text'))
            assert find('catalogAutoCheck').property('text')==('Считать версии без записи' if lang=='ru' else 'Read versions without writing')
            assert 'Start 8' not in label.property('text') and not find('nativePlanStatus').isVisible()
            assert not find('firmwareJournalError').isVisible()
            assert win.grabWindow().save(str(out/f'postwrite-refusal-{lang}.png'))
        win.close();bridge.shutdown();pause()
        import shiboken6
        shiboken6.delete(engine)
    print('PASS: auto/manual, RU/EN, empty/Main/RF no platform banner, SI contextual notice and explicit confirmation modal, no hardware.')
if __name__=='__main__':main(sys.argv[1])
