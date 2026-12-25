"""Restored selection page only; no automatic reads, writes or UAC."""
from pathlib import Path
import tempfile,sys,time
from PySide6.QtCore import QUrl,QObject
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem
from vader5qt.firmware_catalog_qt import CatalogController
from ux_smoke import Bridge,I18n,OfflineReader,OfflineFirmware
import shiboken6

def main(output):
    out=Path(output);out.mkdir(parents=True,exist_ok=True)
    app=QGuiApplication([])
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        for mode,tab in (('automatic',0),('manual',1),('backup',0)):
            bridge=Bridge(prefs_path=root/'prefs.json',reader=OfflineReader())
            fw=OfflineFirmware(terminal_state_dir=root/'external');fw.bind_bridge(bridge)
            ctl=CatalogController(app,read=lambda *_:(_ for _ in ()).throw(AssertionError('unexpected network')),cache=root)
            engine=QQmlApplicationEngine()
            for k,v in [('bridge',bridge),('firmwareController',fw),('i18n',I18n(app)),('firmwareCatalogController',ctl),('startupFirmwareMode',mode)]:engine.rootContext().setContextProperty(k,v)
            engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1]/'qml'/'Main.qml')))
            window=engine.rootObjects()[0];window.resize(1280,920);window.show()
            end=time.monotonic()+.7
            while time.monotonic()<end:app.processEvents();time.sleep(.02)
            tabs=window.findChild(QQuickItem,'firmwareTabs')
            assert tabs and tabs.isVisible() and tabs.property('currentIndex')==tab,(mode,tabs.property('currentIndex'),tabs.isVisible())
            backup=window.findChild(QQuickItem,'siBackupInspect')
            assert backup.isVisible()==(mode=='backup')
            assert not fw.nativePlan['inspected'] and not fw.nativePlan['canFlash'] and not fw.externalPending
            assert window.grabWindow().save(str(out/f'{mode}.png'))
            window.close();bridge.shutdown();shiboken6.delete(engine)
    print('PASS: startup resumes automatic/manual/backup view, no inspect, no write, no UAC.')
if __name__=='__main__':main(sys.argv[1])
