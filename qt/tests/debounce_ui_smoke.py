"""Offline QML Debounce card, draft and asynchronous synthetic write."""
from pathlib import Path
from dataclasses import replace
import os, sys, tempfile, time
from unittest import mock
os.environ.setdefault('QT_QUICK_CONTROLS_STYLE', 'Basic')
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('QT_QUICK_BACKEND', 'software')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QMetaObject, Q_ARG, QUrl, QPointF
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickWindow, QQuickItem
from PySide6.QtQml import QQmlApplicationEngine
import shiboken6
from vader5qt.bridge import Bridge
from vader5qt.i18n import I18n
from vader5qt import gpa6_debounce as debounce, gpa6_sticks, service, input_service
from ux_smoke import OfflineReader, OfflineFirmware
from test_gpa6_debounce import setup, record


def main(output):
    out = Path(output); out.mkdir(parents=True, exist_ok=True)
    app = QGuiApplication([])
    with tempfile.TemporaryDirectory() as directory:
        d = Path(directory)
        bridge = Bridge(prefs_path=d/'prefs.json', backup_dir=d/'backup', reader=OfflineReader())
        fw = OfflineFirmware(terminal_state_dir=d/'active'); fw.bind_bridge(bridge)
        i18n = I18n(app); eng = QQmlApplicationEngine()
        for name, value in [('bridge', bridge), ('firmwareController', fw), ('i18n', i18n)]:
            eng.rootContext().setContextProperty(name, value)
        eng.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1]/'qml'/'Main.qml')))
        assert eng.rootObjects()
        window = eng.rootObjects()[0]; assert isinstance(window, QQuickWindow); window.show()
        t, f, s = setup(); bridge._on_read_finished({'ok': True, 'snapshot': s}); bridge.setExperimental(True)
        actual = gpa6_sticks.apply
        original_read = input_service.read_gpa6_input
        with mock.patch.object(input_service, 'read_gpa6_input', side_effect=lambda s: original_read(s, f)):
            bridge.readSticks()
            deadline = time.monotonic() + 5
            while bridge.busy and time.monotonic() < deadline:
                app.processEvents();time.sleep(.005)
            assert not bridge.busy and bridge.gpa6InputData.get('sticks')

        def wait():
            end = time.monotonic() + 5
            while bridge.busy and time.monotonic() < end:
                app.processEvents();time.sleep(.005)
            assert not bridge.busy
            for _ in range(10): app.processEvents();time.sleep(.02)

        def find(name): return window.findChild(QQuickItem, name)

        with mock.patch.object(gpa6_sticks, 'apply', side_effect=lambda s,m,c,j,r,d: actual(s,m,c,j,r,d,f,sleep=t.finish)):
            assert QMetaObject.invokeMethod(window, 'navigate', Q_ARG('QVariant', 5)); wait()
            for w, h in [(1000, 660), (1280, 840), (1920, 1080)]:
                window.setWidth(w);window.setHeight(h)
                for lang in ('ru', 'en'):
                    bridge.setLanguage(lang);wait()
                    card = find('stickDebounceCard'); switch = find('stickDebounceToggle'); button = find('stickSettingsApply')
                    assert card and card.isVisible() and switch and button
                    assert switch.property('checked') and not button.property('enabled')
                    assert card.mapToScene(QPointF(card.width(),0)).x() <= w - 12
                    scroll = find('sticksScroll').property('contentItem')
                    y = card.mapToScene(QPointF()).y() - 85 + scroll.property('contentY')
                    scroll.setProperty('contentY', min(max(0,y), max(0,scroll.property('contentHeight')-scroll.height())))
                    wait(); assert window.grabWindow().save(str(out/f'{w}-{lang}.png'))
                    switch.setProperty('checked', False);assert QMetaObject.invokeMethod(switch,'toggled');wait()
                    assert bridge.gpa6Debounce['changed'] and button.property('enabled') and not t.writes
                    bridge.resetGpa6DebounceDraft();wait();assert switch.property('checked') and not button.property('enabled')
            switch = find('stickDebounceToggle'); switch.setProperty('checked', False)
            assert QMetaObject.invokeMethod(switch,'toggled');wait()
            assert QMetaObject.invokeMethod(find('stickSettingsApply'),'clicked');wait()
            assert t.writes == [(13, record(False))] and not t.saves
            assert not bridge.gpa6Debounce['checked'] and not find('stickSettingsApply').property('enabled')
            del t.blocks[13]
            old = service.read_device_snapshot(receiver_factory=f)
            bridge._on_read_finished({'ok': True, 'snapshot': old});wait()
            assert not find('stickDebounceCard').isVisible()
            legacy = replace(old, dialect='legacy', info={**old.info, 'dialect':'legacy', 'firmware_value':0x7154}, probes={}, capabilities=None, lsta=None, state_token=None, global_raw=None)
            bridge._on_read_finished({'ok': True, 'snapshot': legacy});wait()
            assert not find('stickDebounceCard').isVisible() and find('legacyHardwareControls').isVisible()
            assert t.commits == 1
        window.close();bridge.shutdown();shiboken6.delete(eng)
    print('DBCF UI RU/EN widths, draft only, one fake write, stock/legacy gating passed.')

if __name__ == '__main__': main(sys.argv[1])
