"""One real GPA6 Sticks page action for curves and both independent filters."""
from pathlib import Path
import os,sys,tempfile,time
from unittest import mock
os.environ.setdefault('QT_QUICK_CONTROLS_STYLE','Basic')
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
os.environ.setdefault('QT_QUICK_BACKEND','software')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QMetaObject,Q_ARG,QObject,QUrl,QPointF
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickWindow,QQuickItem
from PySide6.QtQml import QQmlApplicationEngine
import shiboken6
from vader5qt.bridge import Bridge
from vader5qt.i18n import I18n
from vader5qt import gpa6_sticks,input_service
from test_gpa6_rebound import setup,record
from test_gpa6_debounce import record as dbcf_record
from ux_smoke import OfflineReader,OfflineFirmware

def main(output, route="private"):
    out=Path(output);out.mkdir(parents=True,exist_ok=True)
    app=QGuiApplication([])
    with tempfile.TemporaryDirectory() as root:
        if route == 'private':
            t,f,s=setup()
        else:
            from test_gpa6_stock_stick_options import setup as native_setup
            t,f,s=native_setup(private=route == 'native-verified')
        b=Bridge(prefs_path=Path(root)/'prefs.json',backup_dir=Path(root)/'backup',reader=OfflineReader())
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
        def find(name):return w.findChild(QQuickItem,name)
        read=input_service.read_gpa6_input
        with mock.patch.object(input_service,'read_gpa6_input',side_effect=lambda s:read(s,f)):
            b.readSticks();wait()
        assert QMetaObject.invokeMethod(w,'navigate',Q_ARG('QVariant',5));wait()
        a=find('stickSettingsApply');assert a and a.isVisible() and not a.property('enabled')
        assert not find('gpa6AxisApplyButton_sticks').isVisible()
        assert find('stickDebounceApply') is None and find('stickReboundApply') is None
        card=find('stickFiltersCard')
        assert a.mapToScene(QPointF()).y()>card.mapToScene(QPointF()).y()
        row=b.gpa6InputData['sticks'][0]
        b.setGpa6AxisFlag(1,'invertX',not row['invertX'])
        for name in ('stickDebounceToggle','stickReboundToggle'):
            toggle=find(name);toggle.setProperty('checked',False)
            assert QMetaObject.invokeMethod(toggle,'toggled');wait()
        assert b.gpa6StickSettings['axesChanged'] and b.gpa6Debounce['changed'] and b.gpa6Rebound['changed']
        assert a.property('enabled') and not t.writes
        for width,height,language in ((1000,660,'ru'),(1920,1080,'en')):
            w.resize(width,height);b.setLanguage(language);wait()
            flick=find('sticksScroll').property('contentItem')
            flick.setProperty('contentY',max(0,flick.property('contentHeight')-flick.height()));wait()
            assert w.grabWindow().save(str(out/f'{width}-{language}.png'))
        assert QMetaObject.invokeMethod(a,'clicked');wait()
        dialog=w.findChild(QObject,'stickSettingsConfirm')
        assert dialog.property('visible') and not t.writes
        assert QMetaObject.invokeMethod(dialog,'reject');wait();assert not t.writes and a.property('enabled')
        assert QMetaObject.invokeMethod(a,'clicked');wait()
        actual=gpa6_sticks.apply
        with mock.patch.object(gpa6_sticks,'apply',side_effect=lambda s,m,c,j,r,d:actual(s,m,c,j,r,d,f,sleep=t.finish)):
            assert QMetaObject.invokeMethod(dialog,'accept');wait()
        if route == 'private':
            assert [x[0] for x in t.writes]==[5,13,14]
            assert t.writes[1:]==[(13,dbcf_record(False)),(14,record(False))]
        else:
            assert [x[0] for x in t.writes]==[5]
            assert t.native_writes==[b'\x05\0',b'\x07\0']
            if route == 'native-live':
                assert 'flash persistence is unconfirmed' in b.status.lower()
        assert len(t.saves)==1
        assert not b.gpa6StickSettings['changed'] and not a.property('enabled')
        w.close();b.shutdown();shiboken6.delete(eng)
    print('PASS one bottom Apply: axis + both filters, explicit modal cancel/accept, three scoped verified writes, no extra Apply.')
if __name__=='__main__':main(sys.argv[1], sys.argv[2] if len(sys.argv)>2 else 'private')
