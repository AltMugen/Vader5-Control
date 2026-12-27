"""Asynchronous, read-only release news controller, separate from updater."""
from pathlib import Path
import threading
import time
from PySide6.QtCore import QObject, Property, Signal, Slot, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from . import release_news as news


class NewsController(QObject):
    changed = Signal()
    finished = Signal(object)
    DEADLINE_MS = 8500

    def __init__(self, parent=None, *, cache_path, read=news.fetch_releases, clock=time.time, open_url=None):
        super().__init__(parent)
        self._path = Path(cache_path)
        self._read = read
        self._clock = clock
        self._open_url = open_url or (lambda url: QDesktopServices.openUrl(QUrl(url)))
        self._states = news.load_cache(self._path)
        self._failed = set()
        self._pending = {}
        self._generation = 0
        self._startup_checked = False
        self.finished.connect(self._finish)

    def _fresh(self, source):
        return source not in self._failed and self._states[source].fresh(self._clock())

    @Property(bool, notify=changed)
    def busy(self):
        return bool(self._pending)

    @Property(int, notify=changed)
    def unreadCount(self):
        # A stale cache may still be useful, but never invent a fresh badge.
        return sum(len(state.unread) for source,state in self._states.items() if self._fresh(source))

    @Property(bool, notify=changed)
    def hasUnread(self):
        return any(state.unread for state in self._states.values())

    @Property('QVariantMap', notify=changed)
    def sourceStates(self):
        return {source: {'status': 'checking' if source in self._pending else
                         'fresh' if self._fresh(source) else 'cached' if state.initialized else 'unavailable',
                         'checked': time.strftime('%Y-%m-%d %H:%M', time.localtime(state.fetched)) if state.initialized else ''}
                for source,state in self._states.items()}

    @Property('QVariantList', notify=changed)
    def entries(self):
        all_entries = sorted((entry for state in self._states.values() for entry in state.entries),
                             key=lambda e:(e.published,e.id,e.source), reverse=True)
        rows = []
        for entry in all_entries:
            rows.append({'key':entry.key, 'source':entry.source, 'title':entry.title,
                         'tag':entry.tag, 'date':entry.published[:10], 'preview':entry.preview,
                         'truncated':entry.truncated,
                         'unread':self._fresh(entry.source) and entry.id in self._states[entry.source].unread})
        return rows

    @Slot(str,str,result='QVariantMap')
    def details(self,key,language):
        # Only the explicitly opened card crosses the UI boundary with body
        # text. No parsing or heavy QVariantList bodies during startup/feed refresh.
        for state in self._states.values():
            for entry in state.entries:
                if entry.key==key:
                    body,lang = news.localized_body(entry.body,'en' if language=='en' else 'ru')
                    return {'body':body,'language':lang}
        return {'body':'','language':'original'}

    def _save(self):
        try:
            news.save_cache(self._path,self._states)
        except (OSError,ValueError):
            pass  # session still behaves correctly if config is read-only

    @Slot(bool)
    def checkAtStartup(self, enabled):
        if self._startup_checked:
            return
        self._startup_checked = True
        if enabled:
            self._check([source for source in news.REPOS if not self._fresh(source)])

    @Slot()
    def refresh(self):
        self._check(news.REPOS)

    def _check(self, sources):
        if self.busy or not sources:
            return
        self._generation += 1
        token = self._generation
        for source in sources:
            self._pending[source] = token
        self.changed.emit()
        for source in sources:
            # Independently complete each repository: one outage doesn't erase
            # the other source or block its data/notification.
            def run(source=source):
                try:
                    result = news.parse_releases(source, self._read(source))
                except Exception:
                    result = None
                try:
                    self.finished.emit((source,token,result))
                except RuntimeError:
                    pass  # application exited
            QTimer.singleShot(self.DEADLINE_MS, lambda source=source: self._timeout(source,token))
            threading.Thread(target=run, daemon=True, name='vader5-release-news').start()

    def _timeout(self,source,token):
        if self._pending.get(source)==token:
            self._pending.pop(source)
            self._failed.add(source)
            self.changed.emit()

    @Slot(object)
    def _finish(self,payload):
        source,token,result=payload
        if self._pending.get(source)!=token:
            return
        self._pending.pop(source)
        if result is None:
            self._failed.add(source)
        else:
            self._failed.discard(source)
            self._states[source].merge(result,self._clock())
            self._save()
        self.changed.emit()

    @Slot(str)
    def markRead(self,key):
        for source,state in self._states.items():
            for entry in state.entries:
                if entry.key==key and entry.id in state.unread:
                    state.unread.discard(entry.id)
                    self._save()
                    self.changed.emit()
                    return

    @Slot()
    def markAllRead(self):
        if any(state.unread for state in self._states.values()):
            for state in self._states.values():
                state.unread.clear()
            self._save()
            self.changed.emit()

    @Slot(str,result=bool)
    def openRelease(self,key):
        # QML supplies an identifier, not a URL; cached/remote html_url is ignored.
        for state in self._states.values():
            for entry in state.entries:
                if entry.key==key:
                    return bool(self._open_url(entry.url))
        return False
