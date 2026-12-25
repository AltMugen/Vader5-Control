#!/usr/bin/env python3
"""Launch the cross-platform Vader5 Control Qt Quick/QML application.

Run from the project root:  python3 qt/app.py
Requires PySide6 (Qt 6).  The existing GTK application is not imported or
modified; only the GTK-free protocol/device/lighting modules from gui/ are
reused.  No device I/O happens at start-up.
"""
import os
from pathlib import Path
import sys


def main():
    os.environ.setdefault('QT_QUICK_CONTROLS_STYLE', 'Basic')
    try:
        from PySide6.QtCore import QUrl, QLockFile
        from PySide6.QtGui import QGuiApplication, QIcon
        from PySide6.QtQml import QQmlApplicationEngine
    except ImportError:
        print('Vader5 Control Qt требует PySide6 (Qt 6).\n'
              'Установите пакет Python PySide6 в отдельное окружение, например:\n'
              '  python3 -m venv /tmp/vader5-qt-env\n'
              '  /tmp/vader5-qt-env/bin/pip install PySide6\n'
              '  /tmp/vader5-qt-env/bin/python qt/app.py', file=sys.stderr)
        return 2

    from vader5qt.bridge import Bridge
    from vader5qt.firmware import FirmwareController
    from vader5qt.i18n import I18n
    from vader5qt.app_updates_qt import UpdateController

    app = QGuiApplication(sys.argv)
    app.setApplicationName('Vader5 Control')
    app.setOrganizationName('AltMugen')
    self_test = '--self-test' in sys.argv
    icon_path = Path(__file__).resolve().parent / 'assets' / 'vader5-icon.png'
    if icon_path.is_file():
        app.setWindowIcon(QIcon(str(icon_path)))

    # A second instance must not compete for settings or the flasher.
    lock_dir = Bridge._default_prefs_path().parent
    try:
        lock_dir.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        print(f'Vader5 Control: {error}', file=sys.stderr)
        return 2
    app_lock = QLockFile(str(lock_dir / 'application.lock'))
    app_lock.setStaleLockTime(0)
    if not app_lock.tryLock(0):
        print('Vader5 Control is already running.', file=sys.stderr)
        return 2

    engine = QQmlApplicationEngine()
    i18n = I18n(app)
    engine.rootContext().setContextProperty('i18n', i18n)
    firmware = FirmwareController(app)
    engine.rootContext().setContextProperty('firmwareController', firmware)
    # Optional independent module. Legacy local-file flasher remains available.
    catalog = None
    if os.environ.get('VADER5_FIRMWARE_CATALOG', '1') != '0':
        try:
            from vader5qt.firmware_catalog_qt import CatalogController
            catalog = CatalogController(app)
        except ImportError:
            pass  # Old releases may omit the optional module entirely.
    engine.rootContext().setContextProperty('firmwareCatalogController', catalog)
    updater = UpdateController(app,prefs_path=lock_dir / 'update-preferences.json')
    app.setApplicationVersion(updater.currentVersion)
    engine.rootContext().setContextProperty('applicationUpdater', updater)
    bridge = Bridge()
    firmware.bind_bridge(bridge)
    config = (os.environ.get('APPDATA') if sys.platform == 'win32'
              else os.environ.get('XDG_CONFIG_HOME'))
    fallback = 'AppData/Roaming' if sys.platform == 'win32' else '.config'
    presets = Path(config or Path.home() / fallback) / 'vader5-control' / 'lighting-presets.json'
    if presets.is_file():
        bridge.loadPresetFile(str(presets))
    engine.rootContext().setContextProperty('bridge', bridge)
    qml = Path(__file__).resolve().parent / 'qml' / 'Main.qml'
    engine.load(QUrl.fromLocalFile(str(qml)))
    if not engine.rootObjects():
        print('Не удалось загрузить интерфейс QML: %s' % qml, file=sys.stderr)
        return 1
    if self_test:
        import ctypes
        from PySide6.QtCore import QTimer
        library = 'SDL3.dll' if os.name == 'nt' else 'libSDL3.so.0'
        sdl = ctypes.CDLL(str(qml.parents[2] / 'gui' / library))
        if sdl.SDL_GetVersion() // 1000000 != 3:
            return 3
        QTimer.singleShot(200, app.quit)
    else:
        from PySide6.QtCore import QTimer
        QTimer.singleShot(800, updater.checkAtStartup)
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
