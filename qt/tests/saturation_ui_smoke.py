"""Offscreen actual QML slider -> Bridge -> guarded Apply fake transport."""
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
from vader5qt import gpa6_vibration as vibration,input_service
from ux_smoke import OfflineReader,OfflineFirmware
from test_feedback_saturation import setup

def main(output):
    out=Path(output);out.mkdir(parents=True,exist_ok=True)
    app=QGuiApplication([])
    with tempfile.TemporaryDirectory() as directory:
        d=Path(directory);bridge=Bridge(prefs_path=d/'prefs.json',backup_dir=d/'backup',reader=OfflineReader())
        fw=OfflineFirmware(terminal_state_dir=d/'active');fw.bind_bridge(bridge)
        i18n=I18n(app);eng=QQmlApplicationEngine()
        for name,val in [('bridge',bridge),('firmwareController',fw),('i18n',i18n)]:eng.rootContext().setContextProperty(name,val)
        eng.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1]/'qml'/'Main.qml')))
        assert eng.rootObjects();window=eng.rootObjects()[0];assert isinstance(window,QQuickWindow);window.show()
        t,f,s,b=setup();bridge._on_read_finished({'ok':True,'snapshot':s});bridge.setExperimental(True)
        actual_read=vibration.read_motors;actual_apply=vibration.apply_motors
        def wait():
            until=time.monotonic()+3
            while bridge.busy and time.monotonic()<until:app.processEvents();time.sleep(.005)
            assert not bridge.busy
            for _ in range(10):app.processEvents();time.sleep(.02)
        def visual_find(item,name):
            if item.objectName()==name:return item
            for child in item.childItems():
                got=visual_find(child,name)
                if got:return got
        def scroll_to(card):
            scroll=window.findChild(QQuickItem,'vibrationScroll');flick=scroll.property('contentItem')
            y=card.mapToScene(QPointF()).y()-85+flick.property('contentY')
            flick.setProperty('contentY',min(max(0,y),max(0,flick.property('contentHeight')-flick.height())));wait()
        with mock.patch.object(vibration,'read_motors',side_effect=lambda s:actual_read(s,f)), \
             mock.patch.object(vibration,'apply_motors',side_effect=lambda s,b,e,d:actual_apply(s,b,e,d,f,sleep=lambda _:None)), \
             mock.patch.object(input_service.backend,'active',return_value=False),mock.patch.object(input_service.backend,'steam_running',return_value=False):
            bridge.readMotors();wait()
            assert QMetaObject.invokeMethod(window,'navigate',Q_ARG('QVariant',7));wait()
            for w,h in [(1000,690),(1240,840)]:
                window.setWidth(w);window.setHeight(h)
                for lang in ('ru','en'):
                    bridge.setLanguage(lang);wait()
                    slider=visual_find(window.contentItem(),'gpa6MotorSaturationSlider2')
                    assert slider and slider.isVisible() and slider.property('value')==100
                    scroll_to(slider);assert window.grabWindow().save(str(out/f'{w}-{lang}-baseline.png'))
                    slider.setProperty('value',50);assert QMetaObject.invokeMethod(slider,'moved');wait()
                    assert bridge.gpa6MotorRows[2]['saturation']==50 and bridge.gpa6MotorRows[2]['strength']==71
                    assert bridge.gpa6MotorPending and not t.writes
                    assert slider.property('value')==50
                    assert window.grabWindow().save(str(out/f'{w}-{lang}-draft.png'))
                    bridge.resetGpa6MotorDraft();wait();assert slider.property('value')==100
            # Exercise each independent QML strength/threshold and an exact
            # draft reversal before any Apply. The rows must not cross-talk.
            before=b.mapping
            def move(kind,index,value):
                control=visual_find(window.contentItem(),f'gpa6Motor{kind}Slider{index}')
                assert control and control.isVisible()
                control.setProperty('value',value)
                assert QMetaObject.invokeMethod(control,'moved');wait()
            move('Saturation',2,50);move('Strength',3,75);move('Saturation',0,60)
            rows=bridge.gpa6MotorRows
            assert [r['strength'] for r in rows]==[100,63,71,75]
            assert [r['saturation'] for r in rows]==[60,100,50,100]
            move('Saturation',0,100);move('Strength',3,0);move('Saturation',2,100)
            assert not bridge.gpa6MotorPending and not t.writes
            move('Saturation',2,50);move('Strength',3,75)
            button=visual_find(window.contentItem(),'gpa6MotorApplyButton')
            assert button and not button.property('enabled')
            bridge.applyGpa6Motors();assert not t.writes
            bridge.setGpa6MotorWriteEnabled(True);wait();assert button.property('enabled')
            assert QMetaObject.invokeMethod(button,'clicked');wait()
            dialog=window.findChild(QObject,'gpa6MotorApplyDialog')
            assert dialog.property('visible') and not t.writes
            assert QMetaObject.invokeMethod(dialog,'reject');wait();assert not t.writes
            assert QMetaObject.invokeMethod(button,'clicked');wait()
            assert QMetaObject.invokeMethod(dialog,'accept');wait()
            assert len(t.writes)==1 and t.writes[0][0]==5 and len(t.saves)==1
            from vader5qt.gpa6_input import edit_feedback
            expected=edit_feedback(before,{8:{'saturation':50},9:{'strength':75}})
            assert t.writes[0][1]==expected.raw
            assert bridge.gpa6MotorRows[2]['saturation']==50 and not bridge.gpa6MotorPending
            assert bridge.gpa6MotorRows[3]['strength']==75
        window.close();bridge.shutdown();shiboken6.delete(eng)
    print('8 offscreen screenshots; independent slider moves, exact draft reversal, modal cancel/accept and guarded fake Apply passed.')
if __name__=='__main__':main(sys.argv[1])
