"""Offline v5 production UI interaction: real QML / Bridge, fake read only."""
import os
from pathlib import Path
import sys
import tempfile
import threading
import shiboken6
from unittest.mock import patch

os.environ.setdefault('QT_QUICK_CONTROLS_STYLE','Basic')
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
os.environ.setdefault('QT_QUICK_BACKEND','software')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QMetaObject,Q_ARG,QPoint,QUrl,Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickWindow,QQuickItem
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
from vader5qt.bridge import Bridge
from vader5qt.firmware import FirmwareController
from vader5qt.i18n import I18n
from vader5qt import service, model
from ux_smoke import OfflineReader, OfflineFirmware

def main(output):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    app=QGuiApplication([])
    with tempfile.TemporaryDirectory() as d:
        prefs=Path(d)/'prefs.json'
        bridge=Bridge(prefs_path=prefs,reader=OfflineReader())
        firmware=OfflineFirmware(terminal_state_dir=Path(d)/'active')
        firmware.bind_bridge(bridge)
        engine=QQmlApplicationEngine()
        for name,value in [('bridge',bridge),('firmwareController',firmware),('i18n',I18n(app))]:
            engine.rootContext().setContextProperty(name,value)
        engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1]/'qml'/'Main.qml')))
        assert engine.rootObjects()
        w=engine.rootObjects()[0];assert isinstance(w,QQuickWindow)
        w.setWidth(1280);w.setHeight(840);w.show();QTest.qWait(260)
        b=w.findChild(QQuickItem,'readDeviceButton');assert b
        bg=b.property('background');ct=b.property('contentItem')
        geometry=(b.x(),b.y(),b.width(),b.height())
        at=b.mapToScene(b.boundingRect().center())
        point=QPoint(round(at.x()),round(at.y()))
        gate=threading.Event();calls=[]
        def read(**kwargs):
            calls.append(kwargs)
            assert gate.wait(5)
            raise model.UserError('Offline test: no device I/O performed.')
        with patch.object(service,'read_device_snapshot',read):
            QTest.mouseMove(w,point);QTest.qWait(210)
            assert abs(bg.scale()-1.013)<0.012, bg.scale()
            QTest.mousePress(w,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier,point);QTest.qWait(140)
            assert abs(bg.scale()-.94)<.015 and b.property('down')
            assert (b.x(),b.y(),b.width(),b.height())==geometry
            QTest.mouseRelease(w,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier,point);QTest.qWait(210)
            assert bridge.reading and bridge.busy and not b.property('enabled')
            assert (b.x(),b.y(),b.width(),b.height())==geometry
            for _ in range(5): QTest.mouseClick(w,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier,point);QTest.qWait(35)
            assert len(calls)==1, calls
            gate.set()
            for _ in range(20):
                QTest.qWait(40)
                if not bridge.busy:break
            assert not bridge.busy and not bridge.reading and b.property('enabled')
            assert (b.x(),b.y(),b.width(),b.height())==geometry and not b.property('down')
            QTest.mouseMove(w,QPoint(500,75));QTest.qWait(240)
            assert abs(bg.scale()-1)<.01 and abs(ct.scale()-1)<.01
        # Settings stays visible even if experimental controls are disabled.
        assert QMetaObject.invokeMethod(w,'navigate',Q_ARG('QVariant',9));QTest.qWait(280)
        motion=w.findChild(QQuickItem,'reducedMotionSwitch');experimental=w.findChild(QQuickItem,'experimentalCheck')
        assert motion and motion.isVisible() and experimental and experimental.isVisible()
        assert QMetaObject.invokeMethod(motion,'click');QTest.qWait(80)
        assert bridge.reducedMotion
        bridge.setExperimental(True);bridge.setExperimental(False);QTest.qWait(80)
        assert motion.isVisible()
        bridge2=Bridge(prefs_path=prefs,reader=OfflineReader())
        assert bridge2.reducedMotion and not bridge2.experimental
        for lang in ('ru','en'):
            bridge.setLanguage(lang);QTest.qWait(100)
            assert w.grabWindow().save(str(output/f'settings-{lang}.png'))
            assert QMetaObject.invokeMethod(w,'navigate',Q_ARG('QVariant',0));QTest.qWait(100)
            assert b.isVisible() and b.property('reduceMotion')
            assert w.grabWindow().save(str(output/f'overview-{lang}.png'))
            assert QMetaObject.invokeMethod(w,'navigate',Q_ARG('QVariant',9));QTest.qWait(100)
        w.close();shiboken6.delete(engine);app.processEvents()
    print('PASS: real read handler + busy protection (1 call for 6 clicks), unchanged hitbox, hover/release, persistent reduce motion, safe Settings navigation, RU/EN.')
if __name__=='__main__':main(sys.argv[1])
