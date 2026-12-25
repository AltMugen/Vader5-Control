"""Real QML cancel/retry UI with scripted HTTP failure; no device operations."""
import hashlib,json,sys,tempfile,time,threading
from pathlib import Path
from urllib.error import URLError
from unittest.mock import patch
from PySide6.QtCore import QMetaObject,Q_ARG,QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from vader5qt.firmware_catalog_qt import CatalogController
from vader5qt import firmware_catalog as c
from native_firmware_ui_smoke import FakeNative,Bridge,I18n,OfflineReader,FILES

def main(output):
    out=Path(output);out.mkdir(parents=True,exist_ok=True);app=QGuiApplication([])
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp);data_by_url={};rows=[];attempts=[];entered=threading.Event();release=threading.Event()
        for role,name,version in FILES:
            if role=='loader':continue
            data=(role+' fixture').encode();sha=hashlib.sha256(data).hexdigest();url=c.STOCK_BASE+name
            c.native.KNOWN[sha]=(role,version,len(data),'fake','current');data_by_url[url]=data
            rows.append(c.Asset('stock','7.2.2.8 kit',role,version,name,url,c.STOCK_DOC,len(data),sha))
        def read(url,*args):
            attempts.append(url)
            if len(attempts)==1:raise URLError(TimeoutError('temporary TLS timeout'))
            if len(attempts)==2:entered.set();release.wait(8)
            return data_by_url[url]
        with patch.object(c,'stock_assets',lambda:rows),patch.object(c,'RETRY_DELAYS',(1.5,1.6)):
            catalog=CatalogController(app,read=read,cache=d)
            bridge=Bridge(prefs_path=d/'prefs.json',reader=OfflineReader());fw=FakeNative(terminal_state_dir=d/'terminal');fw.bind_bridge(bridge)
            eng=QQmlApplicationEngine()
            for k,v in [('bridge',bridge),('firmwareController',fw),('i18n',I18n(app)),('firmwareCatalogController',catalog)]:eng.rootContext().setContextProperty(k,v)
            eng.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1]/'qml'/'Main.qml')))
            win=eng.rootObjects()[0];win.resize(1280,920);win.show()
            def wait(seconds=.4):
                until=time.monotonic()+seconds
                while time.monotonic()<until:app.processEvents();time.sleep(.02)
            def find(name):return win.findChild(type(win.contentItem()),name)
            def click(name):
                item=find(name);assert item is not None and item.property('enabled'),name
                assert QMetaObject.invokeMethod(item,'clicked');wait(.1)
            QMetaObject.invokeMethod(win,'navigate',Q_ARG('QVariant',2));wait()
            click('catalogPrepareKit');wait(.25);assert catalog.retryAttempt==2;assert find('catalogRetryStatus').isVisible();assert find('catalogCancel').property('enabled');assert win.grabWindow().save(str(out/'retry-ru.png'))
            bridge.setLanguage('en');wait(.1);assert 'Retrying request' in find('catalogRetryStatus').property('text');assert win.grabWindow().save(str(out/'retry-en.png'))
            until=time.monotonic()+3
            while not entered.is_set() and time.monotonic()<until:wait(.05)
            assert entered.is_set();click('catalogCancel');assert catalog.status=='cancelling';assert not find('catalogCancel').property('enabled');assert win.grabWindow().save(str(out/'cancelling-en.png'));release.set()
            until=time.monotonic()+3
            while catalog.busy and time.monotonic()<until:wait(.05)
            assert catalog.status=='cancelled';assert not fw.calls and not fw.chosen;assert catalog.result=={};assert find('catalogPrepareKit').property('enabled');assert win.grabWindow().save(str(out/'cancelled-en.png'));win.close();bridge.shutdown();wait()
            import shiboken6;shiboken6.delete(eng)
    print('Real QML retry/cancel/download abort, no kit or hardware: PASS')
if __name__=='__main__':main(sys.argv[1])
