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
from test_hcfg_vibration import setup,record


def main(output):
    out=Path(output);out.mkdir(parents=True,exist_ok=True)
    app=QGuiApplication([])
    with tempfile.TemporaryDirectory() as directory:
        d=Path(directory);bridge=Bridge(prefs_path=d/'prefs.json',backup_dir=d/'backup',reader=OfflineReader());fw=OfflineFirmware(terminal_state_dir=d/'active');fw.bind_bridge(bridge);i18n=I18n(app);eng=QQmlApplicationEngine()
        for name,val in [('bridge',bridge),('firmwareController',fw),('i18n',i18n)]:eng.rootContext().setContextProperty(name,val)
        eng.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1]/'qml'/'Main.qml')));assert eng.rootObjects();window=eng.rootObjects()[0];assert isinstance(window,QQuickWindow);window.show()
        t,f,s,b=setup();bridge._on_read_finished({'ok':True,'snapshot':s});bridge.setExperimental(True)
        actual_read=vibration.read_motors;actual_apply=vibration.apply_source;actual_pulse=vibration.pulse_four
        def wait():
            end=time.monotonic()+3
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
        with mock.patch.object(vibration,'read_motors',side_effect=lambda s:actual_read(s,f)),mock.patch.object(vibration,'apply_source',side_effect=lambda s,b,p,d:actual_apply(s,b,p,d,f)),mock.patch.object(vibration,'pulse_four',side_effect=lambda s,b,*v:actual_pulse(s,b,*v,f,sleep=lambda _:None)),mock.patch.object(input_service.backend,'active',return_value=False),mock.patch.object(input_service.backend,'steam_running',return_value=False):
            bridge.readMotors();wait();assert bridge.gpa6SourceAvailable and bridge.gpa6FourTestAvailable
            assert QMetaObject.invokeMethod(window,'navigate',Q_ARG('QVariant',7));wait()
            for w,h in [(1000,660),(1240,840)]:
                window.setWidth(w);window.setHeight(h)
                for lang in ('ru','en'):
                    bridge.setLanguage(lang);wait();card=find('hcfgSourceCard');combo=find('hcfgSourceSelector');button=find('hcfgApplyButton');pulse=find('gpa6PulseCard')
                    assert card and card.isVisible() and combo and combo.property('currentIndex')==0 and button and not button.property('enabled')
                    assert card.mapToScene(QPointF(card.width(),0)).x()<=w-12
                    scroll_to(card);assert window.grabWindow().save(str(out/f'{w}-{lang}-source.png'))
                    # Selecting creates only a local draft; real Apply button opens modal.
                    combo.setProperty('currentIndex',2);assert QMetaObject.invokeMethod(combo,'activated',Q_ARG('int',2));wait();assert bridge.gpa6SourcePending and button.property('enabled') and not t.writes
                    assert QMetaObject.invokeMethod(button,'clicked');wait();dlg=window.findChild(QObject,'hcfgConfirmDialog');assert dlg and dlg.property('visible') and not t.writes
                    assert window.grabWindow().save(str(out/f'{w}-{lang}-confirm.png'));assert QMetaObject.invokeMethod(dlg,'reject');bridge.resetGpa6SourceDraft();wait();assert combo.property('currentIndex')==0 and not button.property('enabled')
                    scroll_to(pulse);assert all(visual_find(pulse,f'gpa6PulseSlider{i}') for i in range(4));assert window.grabWindow().save(str(out/f'{w}-{lang}-four.png'))
            # Accept explicit modal now and exercise fake transport. No physical I/O.
            combo=find('hcfgSourceSelector');combo.setProperty('currentIndex',3);assert QMetaObject.invokeMethod(combo,'activated',Q_ARG('int',3));wait();assert QMetaObject.invokeMethod(find('hcfgApplyButton'),'clicked');wait();dlg=window.findChild(QObject,'hcfgConfirmDialog');assert dlg.property('visible') and not t.writes;assert QMetaObject.invokeMethod(dlg,'accept');wait();assert t.writes==[(12,record(3))] and bridge.gpa6SourceStoredPolicy==3 and not t.saves
            scroll_to(find('gpa6PulseCard'));assert window.grabWindow().save(str(out/'source-off-four.png'))
            bridge.setRumbleLevel(2,42);bridge.setRumbleLevel(3,77);assert QMetaObject.invokeMethod(find('gpa6PulseButton'),'clicked');wait();assert len(t.pulses)==8 and t.pulses[-3:]==[bytes(4)]*3
            # Same version without HCFG retains prior two-channel GPA6 UI.
            del t.blocks[12];old=service.read_device_snapshot(receiver_factory=f);bridge._on_read_finished({'ok':True,'snapshot':old});bridge.readMotors();wait();assert not bridge.gpa6SourceAvailable and not bridge.gpa6FourTestAvailable
            assert not find('hcfgSourceCard').isVisible();pulse=find('gpa6PulseCard');assert visual_find(pulse,'gpa6PulseSlider1') and not visual_find(pulse,'gpa6PulseSlider2');scroll_to(pulse);assert window.grabWindow().save(str(out/'legacy-gpa6-two.png'))
            legacy=replace(old,dialect='legacy',info={**old.info,'dialect':'legacy','firmware_value':0x7154,'firmware':'7.1.5.4'},probes={},capabilities=None,lsta=None,state_token=None,global_raw=None)
            bridge._on_read_finished({'ok':True,'snapshot':legacy});wait();assert not bridge.gpa6SourceAvailable and not bridge.gpa6FourTestAvailable and not find('hcfgSourceCard').isVisible()
            assert window.grabWindow().save(str(out/'legacy-7154.png'))
        window.close();bridge.shutdown();shiboken6.delete(eng)
    print('15 HCFG UI screenshots; explicit modal, fake write only, 4-channel pulse/zero and legacy gates checked.')
if __name__=='__main__':main(sys.argv[1])
