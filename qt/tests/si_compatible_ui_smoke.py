"""Actual QML opt-in with exact audited stock files, no device or writes."""
from pathlib import Path
import tempfile,sys,time
from unittest.mock import patch
from PySide6.QtCore import QMetaObject,Q_ARG,QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem
from vader5qt import native_flasher as native,firmware_catalog as cat,firmware
from vader5qt.firmware_catalog_qt import CatalogController
from ux_smoke import Bridge,I18n,OfflineReader,OfflineFirmware
from test_native_flasher import artifact,wired
import shiboken6

def main(output,mirror):
    out=Path(output);out.mkdir(parents=True,exist_ok=True)
    mirror=Path(mirror);source=mirror/'7.2.2.8'/'SI-3.6.0.5.ufw'
    targets=[source,mirror/'7.1.5.4'/'SI-3.5.1.8.ufw']
    app=QGuiApplication([])
    with tempfile.TemporaryDirectory() as d,patch.object(native,'binary_pinned',return_value=True),patch.object(firmware.FirmwareController,'_windows_si_admin',return_value=True),patch.object(cat,'fetch',side_effect=lambda *a,**kw:source.read_bytes()) as fetch:
        root=Path(d);bridge=Bridge(prefs_path=root/'prefs.json',reader=OfflineReader())
        fw=OfflineFirmware(terminal_state_dir=root/'external');fw.bind_bridge(bridge);fw._binary={'path':'fixture','sha256':'pin','size':1,'name':'fixture'}
        ctl=CatalogController(app,read=lambda *_:(_ for _ in ()).throw(AssertionError('unexpected catalog refresh')),cache=root)
        engine=QQmlApplicationEngine()
        for k,v in [('bridge',bridge),('firmwareController',fw),('i18n',I18n(app)),('firmwareCatalogController',ctl)]:engine.rootContext().setContextProperty(k,v)
        engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1]/'qml'/'Main.qml')))
        win=engine.rootObjects()[0];win.resize(1280,920);win.show()
        def pause(seconds=.35):
            end=time.monotonic()+seconds
            while time.monotonic()<end:app.processEvents();time.sleep(.02)
        def find(name):
            item=win.findChild(QQuickItem,name);assert item is not None,name;return item
        QMetaObject.invokeMethod(win,'navigate',Q_ARG('QVariant',2));pause()
        for target in targets:
            f=native.classify_file(str(target));fw._native_reset(files=True)
            fw._native_files={'si-target':f,'loader':artifact('loader','BR23','loader')}
            fw._native_identity=wired('7.1.5.4','3.6.0.5','1.0.4.8','24040e04');fw._native_inspected_at=time.monotonic();fw.nativePlanChanged.emit();pause()
            opt=find('compatibleSICheck');assert opt.isVisible() and not opt.property('checked')
            before=fetch.call_count
            if f.version=='3.6.0.5':assert fw.nativePlan['stages'][0]['status']=='matched'
            assert QMetaObject.invokeMethod(opt,'click');pause()
            end=time.monotonic()+3
            while fw._compatible_loading and time.monotonic()<end:app.processEvents();time.sleep(.02)
            pause()
            assert fw.nativePlan['compatibleEnabled'] and fw.nativePlan['compatibleReady']
            assert fw._compatible_source.sha256==native.FACTORY_SI3605_HASH and fw.nativePlan['nextChip']=='si'
            assert fetch.call_count-before==(0 if f.version=='3.6.0.5' else 1)
            assert not fw.nativePlan['canFlash'] # fresh explicit dry-run and native confirm still required
            for lang in ('ru','en'):
                bridge.setLanguage(lang);pause();assert win.grabWindow().save(str(out/f'{f.version}-{lang}.png'))
            assert QMetaObject.invokeMethod(opt,'click');pause();assert not fw.nativePlan['compatibleEnabled']
        win.close();bridge.shutdown();shiboken6.delete(engine)
    print('PASS: SI3605 and SI3518 contextual opt-in, exact factory source, RU/EN, disabled by default, no dry-run/write/physical commands.')
if __name__=='__main__':main(*sys.argv[1:])
