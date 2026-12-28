"""Actual QML tester→sticks transition, no physical USB."""
from pathlib import Path
import os,sys,tempfile,time
from unittest import mock
os.environ.setdefault('QT_QUICK_CONTROLS_STYLE','Basic')
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
os.environ.setdefault('QT_QUICK_BACKEND','software')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QMetaObject,Q_ARG,QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickWindow,QQuickItem
from PySide6.QtQml import QQmlApplicationEngine
import shiboken6
from vader5qt.bridge import Bridge
from vader5qt.i18n import I18n
from vader5qt import gpa6_rebound,gpa6_sticks,service
from ux_smoke import OfflineFirmware
from test_tester_settings import FakeReader
from test_tester_access_refresh import setup
from test_gpa6_rebound import record

def main(output):
    out=Path(output);out.mkdir(parents=True,exist_ok=True)
    app=QGuiApplication([])
    with tempfile.TemporaryDirectory() as root:
        t,f,s=setup(True)
        reader=FakeReader()
        b=Bridge(prefs_path=Path(root)/'prefs.json',backup_dir=Path(root)/'backup',reader=reader)
        fw=OfflineFirmware(terminal_state_dir=Path(root)/'active');fw.bind_bridge(b)
        i18n=I18n(app);eng=QQmlApplicationEngine()
        for name,value in [('bridge',b),('firmwareController',fw),('i18n',i18n)]:
            eng.rootContext().setContextProperty(name,value)
        eng.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1]/'qml'/'Main.qml')))
        w=eng.rootObjects()[0];assert isinstance(w,QQuickWindow);w.show();w.resize(1000,660)
        b._on_read_finished({'ok':True,'snapshot':s});b.setExperimental(True);b.setReducedMotion(True)
        def wait():
            end=time.monotonic()+5
            while b.busy and time.monotonic()<end:app.processEvents();time.sleep(.005)
            assert not b.busy
            for _ in range(10):app.processEvents();time.sleep(.02)
        def nav(page):
            assert QMetaObject.invokeMethod(w,'navigate',Q_ARG('QVariant',page));wait()
        def find(name):return w.findChild(QQuickItem,name)
        nav(5);assert not find('stickReboundToggle').property('enabled')
        nav(4);b.toggleTester();wait();assert b.testerRunning
        actual=service.refresh_volatile_access
        with mock.patch.object(service,'refresh_volatile_access',side_effect=lambda s:actual(s,f,sleep=lambda _:setattr(t,'claimed',False))):
            nav(5)
        assert not b.testerRunning and reader.closed==1
        assert find('stickDebounceToggle').property('enabled')
        switch=find('stickReboundToggle');assert switch.property('enabled')
        assert w.grabWindow().save(str(out/'after-release.png'))
        switch.setProperty('checked',False);assert QMetaObject.invokeMethod(switch,'toggled');wait()
        button=find('stickSettingsApply');assert button.property('enabled') and not t.writes
        actual=gpa6_sticks.apply
        with mock.patch.object(gpa6_sticks,'apply',side_effect=lambda s,m,c,j,r,d:actual(s,m,c,j,r,d,f,sleep=t.finish)):
            assert QMetaObject.invokeMethod(button,'clicked');wait()
        assert t.writes==[(14,record(False))] and not t.saves
        assert not switch.property('checked')
        w.close();b.shutdown();shiboken6.delete(eng)
    print('PASS actual tester→sticks page exit auto-refresh enables DBCF/RBCF and explicit Apply without manual reread.')
if __name__=='__main__':main(sys.argv[1])
