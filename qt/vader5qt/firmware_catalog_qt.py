"""Optional presentation bridge, deliberately separate from FirmwareController."""
from pathlib import Path
import threading
from PySide6.QtCore import QObject, Property, Signal, Slot, QStandardPaths
from . import firmware_catalog as catalog


class CatalogController(QObject):
    changed = Signal()
    finished = Signal(object)

    def __init__(self,parent=None,*,read=catalog.fetch,cache=None):
        super().__init__(parent)
        self._read = read
        self._cache = Path(cache or QStandardPaths.writableLocation(QStandardPaths.CacheLocation)) / 'firmware-downloads'
        self._assets = {a.url:a for a in catalog.stock_assets()}
        self._result = {}
        self._busy = False
        self._source = 'stock'
        self._error = ''
        self._status = 'ready'
        self.finished.connect(self._finish)

    @Property('QVariantList',notify=changed)
    def entries(self):
        return [a.view() for a in self._assets.values() if a.source == self._source]

    @Property('QVariantList',notify=changed)
    def kits(self):
        return catalog.kit_groups([a for a in self._assets.values() if a.source==self._source])

    @Property('QVariantMap',notify=changed)
    def result(self):
        return self._result

    @Property(bool,notify=changed)
    def busy(self):
        return self._busy

    @Property(str,notify=changed)
    def error(self):
        return self._error

    @Property(str,notify=changed)
    def status(self):
        return self._status

    @Slot(str)
    def selectSource(self, source):
        if self._busy or source not in ('stock',*catalog.REPOS):
            return
        self._source = source
        self._result = {}
        self._error = ''
        self._status = 'ready'
        self.changed.emit()

    def _run(self, kind, work):
        if self._busy:
            return
        self._busy = True
        self._error = ''
        self._result = {}
        self._status = kind
        self.changed.emit()
        def worker():
            try:
                self.finished.emit((kind,work(),''))
            except Exception as error:
                self.finished.emit((kind,None,str(error)))
        threading.Thread(target=worker,daemon=True).start()

    @Slot()
    def refresh(self):
        source = self._source
        if source in catalog.REPOS:
            self._run('refresh',lambda:catalog.github_assets(source,self._read))

    @Slot(str,'QVariantList')
    def prepareKit(self,release,keys):
        source=self._source
        assets=list(self._assets.values())
        self._run('kit',lambda:catalog.download_kit(assets,source,release,keys,self._cache,self._read))

    @Slot(str)
    def downloadFile(self,key):
        asset = self._assets.get(key)
        if asset is not None and asset.source == self._source:
            self._run('download',lambda:catalog.download(asset,self._cache,self._read))

    @Slot(object)
    def _finish(self,response):
        kind,result,error = response
        self._busy = False
        self._error = error
        self._status = 'error' if error else 'ready'
        if not error and kind == 'refresh':
            self._assets = {k:a for k,a in self._assets.items() if a.source != self._source}
            self._assets.update({a.url:a for a in result})
            self._status = 'listed'
        elif not error and kind in ('download','kit'):
            self._result = result
            self._status = 'kit-ready' if kind=='kit' else 'downloaded'
        self.changed.emit()
