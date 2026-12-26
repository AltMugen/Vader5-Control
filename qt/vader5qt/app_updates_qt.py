"""Asynchronous update notification, isolated from the hardware and flasher."""
import json
from pathlib import Path
import threading
from PySide6.QtCore import QObject, Property, Signal, Slot, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from . import app_updates as updates


class UpdateController(QObject):
    changed = Signal()
    notificationRequested = Signal()
    finished = Signal(object)
    # A UI-side deadline also handles slow DNS/transport while the worker is daemonized.
    DEADLINE_MS = 8500

    def __init__(self,parent=None,*,prefs_path,version=None,read=updates.fetch_latest,open_url=None):
        super().__init__(parent)
        self._prefs_path = Path(prefs_path)
        self._version = updates.current_version() if version is None else version
        self._display_version = updates.current_version(display=True) if version is None else version
        self._read = read
        self._open_url = open_url or (lambda url: QDesktopServices.openUrl(QUrl(url)))
        self._auto = True
        self._ignored = None
        self._startup_checked = False
        self._token = 0
        self._busy = False
        self._status = 'idle'
        self._release = None
        try:
            prefs = json.loads(self._prefs_path.read_text(encoding='utf-8'))
            if isinstance(prefs,dict):
                self._auto = prefs.get('automatic') is not False
                self._ignored = updates.version_key(prefs.get('ignored'))
        except (OSError, ValueError):
            pass
        self.finished.connect(self._finish)

    @Property(str,constant=True)
    def currentVersion(self):
        return self._display_version

    @Property(bool,notify=changed)
    def automatic(self):
        return self._auto

    @Property(bool,notify=changed)
    def busy(self):
        return self._busy

    @Property(str,notify=changed)
    def status(self):
        return self._status

    @Property(bool,notify=changed)
    def hasUpdate(self):
        return self._release is not None and self._status == 'available'

    @Property(str,notify=changed)
    def latestVersion(self):
        return self._release.version if self._release else ''

    @Property(str,notify=changed)
    def releaseUrl(self):
        return self._release.url if self.hasUpdate else ''

    @Property(bool,notify=changed)
    def ignored(self):
        key = updates.version_key(self.latestVersion)
        return bool(key is not None and self._ignored is not None and key <= self._ignored)

    def _save(self):
        try:
            self._prefs_path.parent.mkdir(parents=True,exist_ok=True)
            temp = self._prefs_path.with_name(self._prefs_path.name+'.tmp')
            temp.write_text(json.dumps({'automatic':self._auto,
                                        'ignored':'.'.join(map(str,self._ignored)) if self._ignored else ''},
                                       indent=2),encoding='utf-8')
            temp.replace(self._prefs_path)
        except OSError:
            # Behave correctly for the current session on a read-only config.
            pass

    @Slot(bool)
    def setAutomatic(self, enabled):
        self._auto = bool(enabled)
        self._save()
        self.changed.emit()

    @Slot()
    def checkAtStartup(self):
        if self._startup_checked:
            return
        self._startup_checked = True
        if self._auto:
            self._check(True)

    @Slot()
    def checkNow(self):
        self._check(False)

    def _check(self, automatic):
        if self._busy:
            return
        if updates.version_key(self._version) is None:
            self._status = 'unknown'
            self.changed.emit()
            return
        self._token += 1
        token = self._token
        self._busy = True
        self._release = None
        self._status = 'checking'
        self.changed.emit()

        def run():
            try:
                release = updates.parse_release(self._read())
                payload = token, automatic, release, False
            except Exception:
                payload = token, automatic, None, True
            try:
                self.finished.emit(payload)
            except RuntimeError:
                # The window/application may already have exited.
                pass
        QTimer.singleShot(self.DEADLINE_MS, lambda: self._timeout(token))
        threading.Thread(target=run, daemon=True, name='vader5-app-update').start()

    def _timeout(self, token):
        if token == self._token and self._busy:
            self._token += 1  # late responses cannot overwrite a subsequent check
            self._busy = False
            self._status = 'error'
            self.changed.emit()

    @Slot(object)
    def _finish(self, payload):
        token, automatic, release, failed = payload
        if token != self._token or not self._busy:
            return
        self._busy = False
        if failed:
            self._status = 'error'
        elif release and updates.version_key(release.version) > updates.version_key(self._version):
            self._release = release
            self._status = 'available'
        else:
            self._status = 'current'
        self.changed.emit()
        # Errors, equal/older releases and pre-releases never interrupt startup.
        if automatic and self._auto and self.hasUpdate and not self.ignored:
            self.notificationRequested.emit()

    @Slot()
    def ignoreCurrent(self):
        if self.hasUpdate:
            self._ignored = updates.version_key(self.latestVersion)
            self._save()
            self.changed.emit()

    @Slot(result=bool)
    def openRelease(self):
        # No URL input accepted from QML or from release JSON.
        if not self.hasUpdate or self._release is None:
            return False
        tag = self._release.tag
        if updates.version_key(tag) is None or self._release.url != updates.RELEASE_PREFIX + tag:
            return False
        return bool(self._open_url(self._release.url))
