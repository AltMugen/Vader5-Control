"""Actual RU/EN update UI and Qt controller with explicit offline transport."""
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import shiboken6

os.environ.setdefault('QT_QUICK_CONTROLS_STYLE','Basic')
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
os.environ.setdefault('QT_QUICK_BACKEND','software')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QMetaObject,Q_ARG,QObject,QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickWindow,QQuickItem
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
from vader5qt.bridge import Bridge
from vader5qt.i18n import I18n
from vader5qt.app_updates_qt import UpdateController
from vader5qt import app_updates
from ux_smoke import OfflineReader,OfflineFirmware

def raw(tag='v2.10.0',**kwargs):
    return json.dumps({'tag_name':tag,'draft':False,'prerelease':False,
        'html_url':'https://never-open.invalid/execute.exe',**kwargs}).encode()

def main(output):
    out=Path(output);out.mkdir(parents=True,exist_ok=True)
    app=QGuiApplication([])
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'update-prefs.json'
        read_calls=[];opened=[];notice=[];current=[raw()];gate=threading.Event()
        def read():
            read_calls.append(True)
            if not gate.wait(5):raise TimeoutError()
            value=current[0]
            if isinstance(value,Exception):raise value
            return value
        def wait(predicate,seconds=3):
            end=time.monotonic()+seconds
            while not predicate() and time.monotonic()<end:QTest.qWait(20)
            assert predicate()
            QTest.qWait(200)
        updater=UpdateController(app,prefs_path=path,version='2.2.1',read=read,open_url=lambda url:opened.append(url) or True)
        updater.notificationRequested.connect(lambda:notice.append(True))
        bridge=Bridge(prefs_path=Path(d)/'prefs.json',reader=OfflineReader())
        firmware=OfflineFirmware(terminal_state_dir=Path(d)/'active')
        firmware.bind_bridge(bridge)
        engine=QQmlApplicationEngine()
        i18n=I18n(app)
        for name,value in [('bridge',bridge),('firmwareController',firmware),('i18n',i18n),('applicationUpdater',updater)]:
            engine.rootContext().setContextProperty(name,value)
        engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1]/'qml'/'Main.qml')))
        w=engine.rootObjects()[0];assert isinstance(w,QQuickWindow);w.show();QTest.qWait(150)
        popup=w.findChild(QObject,'applicationUpdateNotice');assert popup
        def click(name):
            item=w.findChild(QQuickItem,name);assert item and item.property('enabled'),name
            assert QMetaObject.invokeMethod(item,'clicked')
        assert not read_calls and not popup.property('visible')
        updater.checkAtStartup()
        wait(lambda:updater.busy and len(read_calls)==1)
        updater.checkAtStartup();updater.checkNow()
        assert len(read_calls)==1 and updater.busy  # ongoing network does not block QML
        gate.set();wait(lambda:updater.hasUpdate and popup.property('visible'))
        assert updater.latestVersion=='2.10.0' and len(notice)==1
        assert w.grabWindow().save(str(out/'update-popup-ru.png'))
        bridge.setLanguage('en');QTest.qWait(230)
        assert w.grabWindow().save(str(out/'update-popup-en.png'))
        click('applicationUpdateIgnore');wait(lambda:updater.ignored and not popup.property('visible'))
        assert json.loads(path.read_text())['ignored']=='2.10.0'
        assert QMetaObject.invokeMethod(w,'navigate',Q_ARG('QVariant',3));QTest.qWait(280)
        assert not w.findChild(QQuickItem,'applicationUpdateStatus') or not w.findChild(QQuickItem,'applicationUpdateStatus').property('visible')
        assert QMetaObject.invokeMethod(w,'navigate',Q_ARG('QVariant',9));QTest.qWait(280)
        status=w.findChild(QQuickItem,'applicationUpdateStatus')
        assert status and '2.10.0' in status.property('text')
        click('applicationCheckUpdates');wait(lambda:updater.hasUpdate and not updater.busy)
        assert not popup.property('visible') and updater.ignored
        click('applicationSettingsOpenRelease')
        assert opened==[app_updates.RELEASE_PREFIX+'v2.10.0']
        for lang in ('ru','en'):
            bridge.setLanguage(lang);QTest.qWait(150)
            assert w.grabWindow().save(str(out/f'settings-updates-{lang}.png'))
        current[0]=raw('v2.2.0');click('applicationCheckUpdates');wait(lambda:updater.status=='current')
        assert not updater.hasUpdate and not popup.property('visible') and 'No newer stable' in status.property('text')
        current[0]=raw('v9.0.0',prerelease=True);click('applicationCheckUpdates');wait(lambda:updater.status=='current')
        current[0]=TimeoutError('offline');click('applicationCheckUpdates');wait(lambda:updater.status=='error')
        assert not popup.property('visible') and 'Could not check' in status.property('text')
        bridge.setLanguage('ru');QTest.qWait(120)
        assert 'Не удалось проверить' in status.property('text')
        # Toggle the persistent opt-out through the real switch, then restart.
        switch=w.findChild(QQuickItem,'applicationAutoUpdateSwitch')
        assert switch and switch.property('checked')
        assert QMetaObject.invokeMethod(switch,'click');wait(lambda:not updater.automatic)
        before=len(read_calls)
        opted=UpdateController(app,prefs_path=path,version='2.2.1',read=read)
        opted.checkAtStartup();QTest.qWait(150);assert len(read_calls)==before
        current[0]=raw();opted.checkNow();wait(lambda:opted.hasUpdate)
        assert opted.ignored
        opted.setAutomatic(True)
        ignored=UpdateController(app,prefs_path=path,version='2.2.1',read=read)
        ignored_notice=[];ignored.notificationRequested.connect(lambda:ignored_notice.append(True))
        ignored.checkAtStartup();wait(lambda:ignored.hasUpdate);assert ignored.ignored and not ignored_notice
        current[0]=raw('v2.10.1')
        newer=UpdateController(app,prefs_path=path,version='2.2.1',read=read)
        new_notice=[];newer.notificationRequested.connect(lambda:new_notice.append(True))
        newer.checkAtStartup();wait(lambda:len(new_notice)==1);assert not newer.ignored
        # A true UI-side deadline rejects a later response from a stuck transport.
        gate.clear()
        slow=UpdateController(app,prefs_path=path,version='2.2.1',read=read)
        slow.DEADLINE_MS=50
        slow.checkNow();wait(lambda:slow.status=='error')
        gate.set();QTest.qWait(200);assert slow.status=='error' and not slow.hasUpdate
        w.close();shiboken6.delete(engine)
    print('PASS: startup, nonblocking check, numeric release, RU/EN popup, ignore persistence, manual check, safe link, no-update, prerelease, offline, timeout, opt-out.')
if __name__=='__main__':main(sys.argv[1])
