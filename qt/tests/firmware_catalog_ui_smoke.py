"""Offline Qt flow: actual catalog module, mocked HTTP, fake local-selected flasher."""
import hashlib,json,sys,tempfile,time
from pathlib import Path
from PySide6.QtCore import QMetaObject,Q_ARG,QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from vader5qt.firmware_catalog_qt import CatalogController
from vader5qt import firmware_catalog as c
from native_firmware_ui_smoke import FakeNative,Bridge,I18n,OfflineReader


def main():
    app=QGuiApplication([])
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp); data=b'firmware'; sha=hashlib.sha256(data).hexdigest()
        stock=c.stock_assets()[0]
        # Inject a recognized synthetic fixture; real downloader still checks hash and classifies.
        from unittest.mock import patch
        c.native.KNOWN[sha]=('main','7.2.2.8',len(data),'fake','current')
        from dataclasses import replace
        row=replace(stock,sha256=sha,size=len(data))
        old=c.stock_assets
        with patch.object(c,'stock_assets',lambda:[row]):
            def read(url,*args):
                assert url==row.url,url
                return data
            catalog=CatalogController(app,read=read,cache=d)
            for enabled in (False,True):
                bridge=Bridge(prefs_path=d/'prefs.json',reader=OfflineReader());fw=FakeNative(terminal_state_dir=d/'terminal');fw.bind_bridge(bridge);i18n=I18n(app)
                engine=QQmlApplicationEngine()
                for k,v in [('bridge',bridge),('firmwareController',fw),('i18n',i18n),('firmwareCatalogController',catalog if enabled else None)]:engine.rootContext().setContextProperty(k,v)
                engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1]/'qml'/'Main.qml')))
                window=engine.rootObjects()[0];window.show()
                def wait():
                    for i in range(25):app.processEvents();time.sleep(.02)
                def find(name):return window.findChild(type(window.contentItem()),name)
                QMetaObject.invokeMethod(window,'navigate',Q_ARG('QVariant',2));wait()
                if enabled:
                    assert find('catalogAsset').setProperty('currentIndex',0);wait()
                    download=find('catalogDownload');assert download is not None and download.property('enabled')
                    assert QMetaObject.invokeMethod(download,'clicked');wait()
                    assert catalog.result['ready'] and not fw.calls
                    use=find('catalogUse');assert use.property('visible') and use.property('enabled')
                    assert QMetaObject.invokeMethod(use,'clicked');wait()
                    assert fw.calls[-1][0]=='files' and not fw.nativePlan['canFlash']
                    bridge.setLanguage('en');wait()
                    assert download.property('text')=='Download selected file',download.property('text')
                    window.grabWindow().save(str(d/'catalog-en.png'))
                else:
                    assert find('catalogDownload') is None
                    assert find('nativeFlashButton') is not None and not find('nativeFlashButton').property('enabled')
                window.close();wait()
                import shiboken6
                shiboken6.delete(engine)
    print('Optional module enabled/disabled flow passed; mocked download, manual plan selection, English; no hardware.')

if __name__=='__main__':main()
