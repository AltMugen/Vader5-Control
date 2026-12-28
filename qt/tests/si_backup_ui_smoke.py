"""Real QML SI backup view with fixture identities; no processes or USB."""
import sys,tempfile,time
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import QMetaObject,Q_ARG,QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from vader5qt import native_flasher as native,firmware,i18n
from native_firmware_ui_smoke import Bridge,OfflineReader

def main(output):
    out=Path(output);out.mkdir(parents=True,exist_ok=True)
    app=QGuiApplication([])
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp);fw=firmware.FirmwareController(terminal_state_dir=d/'terminal');bridge=Bridge(prefs_path=d/'prefs.json',reader=OfflineReader());fw.bind_bridge(bridge)
        fw._binary={'name':'fake CLI','path':'mock','size':1,'sha256':'fake'}
        fw._backup_loader=native.FirmwareFile('loader','/private/verified/br23loader.bin','br23loader.bin','b'*64,11264,'BR23','','loader')
        with patch.object(native,'binary_pinned',return_value=True),patch.object(firmware,'_platform_name',return_value='linux'):
            eng=QQmlApplicationEngine()
            for k,v in [('bridge',bridge),('firmwareController',fw),('i18n',i18n.I18n(app)),('firmwareCatalogController',None)]:eng.rootContext().setContextProperty(k,v)
            eng.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1]/'qml'/'Main.qml')))
            win=eng.rootObjects()[0];win.resize(1280,920);win.show()
            def wait(seconds=.5):
                until=time.monotonic()+seconds
                while time.monotonic()<until:app.processEvents();time.sleep(.02)
            def find(name):return win.findChild(type(win.contentItem()),name)
            def click(name):
                item=find(name);assert item is not None and item.property('enabled'),name
                assert QMetaObject.invokeMethod(item,'clicked');wait()
            def identity(main,si):
                fw._native_identity=native.Identity('port','rf',main,si,'1.0.4.8','crc');fw._native_inspected_at=time.monotonic();fw.nativePlanChanged.emit();wait()
            QMetaObject.invokeMethod(win,'navigate',Q_ARG('QVariant',2));wait()
            click('siBackupAction');assert find('siBackupStart').isVisible();assert not find('nativeFirmwarePlan').isVisible();assert find('firmwareTabs').property('count')==3
            for lang in ('ru','en'):
                bridge.setLanguage(lang);identity('7.1.5.4','3.5.1.8');assert find('siBackupStart').property('enabled');assert find('siBackupLoaderDownload').property('text')==('Download or verify loader' if lang=='en' else 'Скачать или проверить загрузчик');assert win.grabWindow().save(str(out/f'legacy-{lang}.png'))
                identity('7.1.5.4','3.5.1.7');assert find('siBackupStart').property('enabled');assert win.grabWindow().save(str(out/f'3517-{lang}.png'))
                identity('7.2.2.8','3.5.1.7');assert not find('siBackupStart').property('enabled')
                identity('7.1.5.4','3.5.1.7');assert find('siBackupStart').property('enabled')
                for error,ru,en in (
                    ('backup destination already exists or could not be checked','новое имя','new name'),
                    ('backup directory must support exclusive atomic publication: not supported','жёстких ссылок','hard links'),
                    ('remove backup preflight link: Sharing violation','удалить тестовую ссылку','remove the test link')):
                    fw._set_backup_status(fw._si_backup_preflight_hint(error));wait(.1)
                    status=find('siBackupStatus')
                    assert status.isVisible() and (ru if lang=='ru' else en) in status.property('text')
                fw._set_backup_status('')
                identity('7.2.2.8','3.6.0.5');assert not find('siBackupStart').property('enabled');find('siBackupCurrentOptIn').setProperty('checked',True);wait();assert find('siBackupStart').property('enabled');assert win.grabWindow().save(str(out/f'current-{lang}.png'))
                identity('7.2.2.8','3.5.1.8');assert not find('siBackupStart').property('enabled');assert win.grabWindow().save(str(out/f'mismatch-{lang}.png'))
            with patch.object(firmware,'_platform_name',return_value='win32'),patch.object(fw,'_windows_si_admin',return_value=False):
                identity('7.1.5.4','3.5.1.8');assert not find('siBackupStart').property('enabled');assert win.grabWindow().save(str(out/'windows-nonadmin-en.png'))
            click('siBackupAction');assert find('nativeFirmwarePlan').isVisible();assert not find('siBackupStart').isVisible();win.close();bridge.shutdown();wait()
            import shiboken6;shiboken6.delete(eng)
    print('SI backup action, three install tabs, legacy/current opt-in/mismatch/admin, RU/EN, no USB or subprocess: PASS')
if __name__=='__main__':main(sys.argv[1])
