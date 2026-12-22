"""Run as a standalone offline GUI smoke test (not unittest discovery).

Usage: QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software python3 -B qt/tests/ux_smoke.py /tmp/screenshots
No physical input or firmware subprocess is opened. Preferences, fixture and
terminal lock are isolated under a temporary directory.
"""
import os
from pathlib import Path
import sys
import tempfile
import time

os.environ.setdefault('QT_QUICK_CONTROLS_STYLE', 'Basic')
if '--interactive' not in sys.argv:
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('QT_QUICK_BACKEND', 'software')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QMetaObject, Q_ARG, QUrl, QPointF
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickWindow, QQuickItem  # register concrete wrappers
from PySide6.QtQml import QQmlApplicationEngine
import shiboken6
from vader5qt.bridge import Bridge
from vader5qt.firmware import FirmwareController
from vader5qt.i18n import I18n
from vader5qt import service, input_service, compat, model
import synthetic


class OfflineReader:
    pad = None
    waiting = False
    def start(self, **kwargs):
        raise model.UserError('Offline preview: no physical controller I/O.')
    def close(self):
        pass


class OfflineFirmware(FirmwareController):
    def _start_action(self, action):
        self._set_status('Offline preview: command execution disabled.')
    def _launch_external(self, *args):
        from vader5qt.firmware import FirmwareError
        raise FirmwareError('Offline preview: terminal launch disabled.')


def main(output=None, interactive=False):
    if not interactive:
        output = Path(output)
        output.mkdir(parents=True, exist_ok=True)
    app = QGuiApplication([])
    with tempfile.TemporaryDirectory() as directory:
        prefs = Path(directory) / 'prefs.json'
        bridge = Bridge(prefs_path=prefs, reader=OfflineReader())
        firmware = OfflineFirmware(terminal_state_dir=Path(directory) / 'active')
        firmware.bind_bridge(bridge)
        i18n = I18n(app)
        engine = QQmlApplicationEngine()
        for name, value in (('bridge', bridge), ('firmwareController', firmware), ('i18n', i18n)):
            engine.rootContext().setContextProperty(name, value)
        engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1] / 'qml' / 'Main.qml')))
        window = engine.rootObjects()[0]
        assert isinstance(window, QQuickWindow)
        window.setWidth(1000)
        window.setHeight(660)
        window.show()

        def wait():
            for _ in range(12):
                app.processEvents()
                time.sleep(.025)

        def right(item):
            return item.mapToScene(QPointF(item.width(), 0)).x()

        transport = synthetic.FakeGpa6Transport(blocks=synthetic.make_blocks(
            lsta=synthetic.lsta_bytes(owner=1, flags=2)))
        snap = service.read_device_snapshot(receiver_factory=synthetic.session_factory(transport))
        bridge._on_read_finished({'ok': True, 'snapshot': snap})
        bridge.setExperimental(True)
        if interactive:
            # Even deliberate clicks can only use the synthetic transport or
            # receive an explicit disabled message. No device handle, SDL
            # reader, driver command, local flasher process or writes.
            def disabled(*args, **kwargs):
                raise model.UserError('Offline preview: operation disabled.')
            service.read_device_snapshot = lambda probe_custom=True, **kwargs: service.collect_snapshot(
                synthetic.make_session(transport), probe_custom=probe_custom)
            service.apply_target = service.apply_preset = disabled
            for name in ('read_input', 'apply_input', 'read_hardware', 'apply_hardware',
                         'read_motors', 'apply_motors', 'rumble', 'test_motors'):
                setattr(input_service, name, disabled)
            compat.device.Session.__init__ = disabled
            input_service.backend.run = disabled
            input_service.backend.mode = lambda: "off"
            input_service.backend.steam_running = lambda: False
            window.setTitle('Vader5 Control · OFFLINE PREVIEW')
            bridge._set_status('Offline preview: synthetic controller, writes and terminal commands disabled.')
            result = app.exec()
            shiboken6.delete(engine)
            assert not transport.writes
            return result
        for language in ('ru', 'en'):
            bridge.setLanguage(language)
            for page in (0, 1, 2, 4, 5, 6, 7):
                assert QMetaObject.invokeMethod(window, 'navigate', Q_ARG('QVariant', page))
                wait()
                assert window.grabWindow().save(str(output / f'{language}-{page}.png'))
                if page == 1:
                    label = window.findChild(QQuickItem, 'quickBrightnessLabel')
                    slider = window.findChild(QQuickItem, 'quickBrightnessSlider')
                    assert label and slider
                    assert right(label) <= slider.mapToScene(QPointF(0, 0)).x() + 1, 'brightness overlap'
                elif page in (4, 5, 6, 7):
                    content = window.findChild(QQuickItem, {4:'TesterPage',5:'SticksPage',6:'TriggersPage',7:'VibrationPage'}[page] + 'Content')
                    assert content and right(content) <= window.width() - 12, 'page content clipped'
                    if page == 4:
                        sticks = window.findChild(QQuickItem, 'testerStickPanel')
                        motion = window.findChild(QQuickItem, 'testerMotionPanel')
                        assert sticks and motion
                        assert abs(sticks.mapToScene(QPointF()).y() - motion.mapToScene(QPointF()).y()) < 2, 'compact tester stacked'
                        assert right(sticks) <= motion.mapToScene(QPointF()).x() + 1 and right(motion) <= window.width() - 12
        window.setWidth(1240)
        window.setHeight(840)
        for language in ('ru', 'en'):
            bridge.setLanguage(language)
            assert QMetaObject.invokeMethod(window, 'navigate', Q_ARG('QVariant', 4))
            wait()
            sticks = window.findChild(QQuickItem, 'testerStickPanel')
            motion = window.findChild(QQuickItem, 'testerMotionPanel')
            assert sticks.width() >= 446 and right(motion) <= window.width() - 12
            assert window.grabWindow().save(str(output / f'wide-{language}-4.png'))
        assert not transport.writes, 'synthetic write leaked into UI preview'
        window.close()
        # Destroy QML before its referenced context objects (no null bindings).
        shiboken6.delete(engine)
    print('14 RU/EN min-size + 2 wide tester screenshots; bounds, spacing and side-by-side panels passed; no writes.')
    return 0


if __name__ == '__main__':
    sys.exit(main(interactive=True) if '--interactive' in sys.argv else main(sys.argv[1]))
