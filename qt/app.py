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
    from vader5qt.release_news_qt import NewsController
    from vader5qt import elevation, native_flasher as native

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
    resume = None
    if '--elevated-restart' in sys.argv:
        try:
            if sys.platform != 'win32' or not FirmwareController._windows_si_admin():
                raise ValueError('Restart requires Windows administrator privileges')
            old_pid, token = elevation.parse_args(sys.argv[1:])
            resume = elevation.read_ticket(lock_dir,old_pid,token)
            if not elevation.wait_for_pid(old_pid):
                raise ValueError('Previous instance did not exit')
        except (ValueError,OSError) as error:
            print(f'Vader5 Control: {error}',file=sys.stderr)
            return 2
    app_lock = QLockFile(str(lock_dir / 'application.lock'))
    app_lock.setStaleLockTime(0)
    if not app_lock.tryLock(1500 if resume else 0):
        print('Vader5 Control is already running.', file=sys.stderr)
        return 2

    if resume:
        try:
            elevation.ticket_path(lock_dir,token).unlink()
        except OSError:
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
    news = NewsController(app, cache_path=lock_dir / 'release-news.json')
    engine.rootContext().setContextProperty('releaseNews', news)
    bridge = Bridge()
    firmware.bind_bridge(bridge)
    config = (os.environ.get('APPDATA') if sys.platform == 'win32'
              else os.environ.get('XDG_CONFIG_HOME'))
    fallback = 'AppData/Roaming' if sys.platform == 'win32' else '.config'
    presets = Path(config or Path.home() / fallback) / 'vader5-control' / 'lighting-presets.json'
    if presets.is_file():
        bridge.loadPresetFile(str(presets))
    launcher=elevation.trusted_launcher()
    if launcher:
        def restart_admin(mode):
            if catalog is not None and catalog.busy:
                raise RuntimeError('Wait for the catalog download to finish.')
            # Keep only reclassifiable local selections. Do not retain identity,
            # verified flags, completed state or the old dry-run token.
            native.verify_files(firmware._native_files)
            paths=[f.path for role,f in firmware._native_files.items()
                   if not (role in ('main','rf','dongle','si-target') and
                           (firmware._native_completed.get('si' if role=='si-target' else role) or (None,None,None))[2]=='done')]
            loader=firmware._backup_loader.path if mode=='backup' and firmware._backup_loader else ''
            if not elevation.request_restart(lock_dir,launcher,mode,paths,loader):
                return False
            bridge.shutdown()
            # New elevated app waits for this Python PID; QLockFile remains held
            # until this instance exits. Never close before UAC success.
            app.quit()
            return True
        firmware._admin_restart_callback=restart_admin
    if resume:
        # Exact classification and pin verification again; no automatic inspect
        # or write and no restoration of a previous device or preflight result.
        if resume['files']:firmware.addFirmwareFiles(resume['files'])
        if resume['backupLoader']:firmware.importBackupLoader(resume['backupLoader'])
    engine.rootContext().setContextProperty('startupFirmwareMode',resume['mode'] if resume else '')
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
        def check_public_releases():
            updater.checkAtStartup()
            news.checkAtStartup(updater.automatic)
            bridge.startupSteamFix(updater.automatic)
        QTimer.singleShot(800, check_public_releases)
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
