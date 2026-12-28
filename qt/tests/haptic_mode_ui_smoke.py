"""Offline RU/EN narrow/wide HCFG UI preview and real QML signal checks."""
from pathlib import Path
from dataclasses import replace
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
from vader5qt import gpa6_vibration as vibration,service,input_service
from ux_smoke import OfflineReader,OfflineFirmware
from test_haptic_mode import setup


def main(output):
    out=Path(output);out.mkdir(parents=True,exist_ok=True)
    app=QGuiApplication([])
    with tempfile.TemporaryDirectory() as directory:
        d=Path(directory);bridge=Bridge(prefs_path=d/'prefs.json',backup_dir=d/'backup',reader=OfflineReader());fw=OfflineFirmware(terminal_state_dir=d/'active');fw.bind_bridge(bridge);i18n=I18n(app);eng=QQmlApplicationEngine()
        for name,val in [('bridge',bridge),('firmwareController',fw),('i18n',i18n)]:eng.rootContext().setContextProperty(name,val)
        eng.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1]/'qml'/'Main.qml')));assert eng.rootObjects();window=eng.rootObjects()[0];assert isinstance(window,QQuickWindow);window.show()
        t,f,s,b=setup();bridge._on_read_finished({'ok':True,'snapshot':s});bridge.setExperimental(True)
        bridge.setReducedMotion(True)
        actual_read=vibration.read_motors;actual_apply=vibration.apply_haptic_mode
        def wait():
            end=time.monotonic()+5
            while bridge.busy and time.monotonic()<end:app.processEvents();time.sleep(.005)
            assert not bridge.busy
            for _ in range(10):app.processEvents();time.sleep(.02)
        def find(name):return window.findChild(QQuickItem,name)
        def visual_find(item,name):
            if item.objectName()==name:return item
            for child in item.childItems():
                got=visual_find(child,name)
                if got:return got
            return None
        def scroll_to(card):
            scroll=find('vibrationScroll');flick=scroll.property('contentItem');y=card.mapToScene(QPointF()).y()-85+flick.property('contentY')
            flick.setProperty('contentY',min(max(0,y),max(0,flick.property('contentHeight')-flick.height())));wait()
        with mock.patch.object(vibration,'read_motors',side_effect=lambda s:actual_read(s,f)),mock.patch.object(vibration,'apply_haptic_mode',side_effect=lambda s,b,i,m,d:actual_apply(s,b,i,m,d,f)):
            bridge.readMotors();wait();assert bridge.gpa6SourceAvailable
            assert QMetaObject.invokeMethod(window,'navigate',Q_ARG('QVariant',7));wait()
            for w,h in [(1000,660),(1240,840)]:
                window.resize(w,h)
                for lang in ('ru','en'):
                    bridge.setLanguage(lang);wait()
                    combo=visual_find(window.contentItem(),'hapticModeSelector0')
                    right=visual_find(window.contentItem(),'hapticModeSelector1')
                    label=visual_find(window.contentItem(),'hapticModeLabel0')
                    assert combo and combo.isVisible() and combo.property('currentIndex')==1 and right.isVisible()
                    assert 'Wave' in label.property('text')
                    scroll_to(combo);assert window.grabWindow().save(str(out/f'{w}-{lang}-wave.png'))
                    combo.setProperty('currentIndex',0)
                    assert QMetaObject.invokeMethod(combo,'activated',Q_ARG('int',0));wait()
                    dialog=window.findChild(QObject,'hapticConfirmDialog')
                    assert dialog.property('visible') and bridge.gpa6HapticPending and not t.mode_writes
                    assert QMetaObject.invokeMethod(dialog,'reject');wait()
                    assert not bridge.gpa6HapticPending and combo.property('currentIndex')==1 and not t.mode_writes
            combo=visual_find(window.contentItem(),'hapticModeSelector0')
            combo.setProperty('currentIndex',0);assert QMetaObject.invokeMethod(combo,'activated',Q_ARG('int',0));wait()
            dialog=window.findChild(QObject,'hapticConfirmDialog');assert QMetaObject.invokeMethod(dialog,'accept');wait()
            assert t.mode_writes==[bytes((0,0,0))]
            assert 'Off' in visual_find(window.contentItem(),'hapticModeLabel0').property('text')
            assert 'Wave' in visual_find(window.contentItem(),'hapticModeLabel1').property('text')
            assert bridge.gpa6SourceStoredPolicy==0
            right=visual_find(window.contentItem(),'hapticModeSelector1')
            right.setProperty('currentIndex',0);assert QMetaObject.invokeMethod(right,'activated',Q_ARG('int',0));wait()
            assert QMetaObject.invokeMethod(dialog,'accept');wait()
            assert t.mode_writes==[bytes((0,0,0)),bytes((0,1,0))]
            assert 'Off' in visual_find(window.contentItem(),'hapticModeLabel1').property('text')
            raw=bytearray(t.blocks[6]);raw[27]=1;raw[12]=1;t.blocks[6]=bytes(raw)
            bridge._on_read_finished({'ok':True,'snapshot':service.read_device_snapshot(receiver_factory=f)});bridge.readMotors();wait()
            assert not visual_find(window.contentItem(),'hapticModeSelector0').isVisible()
            assert not visual_find(window.contentItem(),'hapticModeSelector1').isVisible()
            assert 'Wave' in visual_find(window.contentItem(),'hapticModeLabel0').property('text')
            assert 'Program' in visual_find(window.contentItem(),'hapticModeLabel1').property('text')
            assert len(t.mode_writes)==2 and not t.writes and not t.saves
        window.close();bridge.shutdown();shiboken6.delete(eng)
    print('HAPT named modes, separate Wave/Off selectors, explicit modal, fake single-side write, preset/Program gates, RU/EN widths and reduced motion passed.')
if __name__=='__main__':main(sys.argv[1])
