"""Both real stock listings and pinned transport; no hardware commands.

Optional --live performs real mirror downloads, otherwise reads exact audited
images from an explicitly provided directory. The planner uses actual
classification and synthetic F5 identity, never an actual controller.
"""
import json, sys, tempfile, time
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import QMetaObject,Q_ARG,QUrl,QObject,Slot,Property
from PySide6.QtQuick import QQuickItem
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from vader5qt.firmware_catalog_qt import CatalogController
from vader5qt import firmware_catalog as cat, native_flasher as native
from native_firmware_ui_smoke import FakeNative,Bridge,I18n,OfflineReader

class StockFake(FakeNative):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.files={};self.identity=None;self.done={};self.checked=False;self.loader_ready=False
    @Slot('QVariantList')
    def addFirmwareFiles(self,paths):
        self.files=native.group_files({},paths)
        self.calls.append(('files',tuple(self.files)))
        self.checked=False;self.nativePlanChanged.emit()
    @Property('QVariantMap',notify=FakeNative.nativePlanChanged)
    def nativePlan(self):
        actual=dict(self.files)
        if self.loader_ready:
            actual['loader']=native.FirmwareFile('loader','/fixture/loader','loader','fixture',11264,'BR23','','loader')
        stages,missing,warnings=native.make_plan(actual,self.identity,self.done)
        next_stage=native.next_stage(stages)
        ready=bool(next_stage and not missing)
        files=[f.view() for f in self.files.values()]
        return {'files':files,'stages':stages,'missing':missing,'warnings':warnings,'binaryPinned':True,
                'platformSupported':True,'platformWarning':'','inspected':self.identity is not None,'canInspect':True,'canDryRun':ready,
                'canFlash':ready and self.checked,'nextChip':next_stage['chip'] if next_stage else '', 'busy':False,
                'selectionLocked':False,'dryRunReady':ready and self.checked,'message':'','device':{}}
    @Slot()
    def inspectFirmwarePlan(self):
        self.calls.append(('inspect',));self.identity=native.Identity('fixture','rf','7.2.2.8','3.6.0.5','1.0.4.8','24040e04')
        self.checked=False;self.nativePlanChanged.emit()
    @Slot()
    def prepareSILoader(self):
        self.calls.append(('prepare-service-only',));self.loader_ready=True;self.nativePlanChanged.emit()
    @Slot()
    def dryRunFirmwarePlan(self):
        assert self.nativePlan['canDryRun'];self.calls.append(('dry-run',self.nativePlan['nextChip']));self.checked=True;self.nativePlanChanged.emit()
    @Slot()
    def clearFirmwareFiles(self):
        self.files={};self.identity=None;self.checked=False;self.loader_ready=False;self.done={};self.nativePlanChanged.emit()

def main(out, source):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    app=QGuiApplication([])
    assets=cat.stock_assets()
    if source=='--live':read=cat.fetch
    else:
        root=Path(source)
        paths={a.url:root/a.release.split()[0]/a.name for a in assets}
        read=lambda url,*_:paths[url].read_bytes()
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp);ctl=CatalogController(app,read=read,cache=d)
        bridge=Bridge(prefs_path=d/'prefs.json',reader=OfflineReader());fw=StockFake(terminal_state_dir=d/'terminal');fw.bind_bridge(bridge)
        engine=QQmlApplicationEngine()
        for name,value in [('bridge',bridge),('firmwareController',fw),('i18n',I18n(app)),('firmwareCatalogController',ctl)]:engine.rootContext().setContextProperty(name,value)
        engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1]/'qml'/'Main.qml')))
        win=engine.rootObjects()[0];win.resize(1280,920);win.show()
        def wait(predicate,seconds=4):
            end=time.monotonic()+seconds
            while not predicate() and time.monotonic()<end:app.processEvents();time.sleep(.025)
            assert predicate(),(ctl.status,ctl.error,fw.calls)
        def pause(seconds=.4):
            end=time.monotonic()+seconds
            while time.monotonic()<end:app.processEvents();time.sleep(.025)
        def find(name):
            item=win.findChild(QQuickItem,name);assert item is not None,name;return item
        def click(name):
            item=find(name);assert item.property('enabled'),name;assert QMetaObject.invokeMethod(item,'clicked')
        QMetaObject.invokeMethod(win,'navigate',Q_ARG('QVariant',2));pause()
        version=find('catalogKitVersion');assert version.property('count')==2
        for index,target in ((0,'7.2.2.8'),(1,'7.1.5.4')):
            version.setProperty('currentIndex',index);pause()
            assert target in version.property('currentText')
            assert find('catalogRollbackWarning').isVisible()==(index==1)
            assert not find('catalogFactorySIMirror').isVisible()
            for lang in ('ru','en'):
                bridge.setLanguage(lang);pause();assert win.grabWindow().save(str(out/f'{target}-{lang}.png'))
            click('catalogPrepareKit')
            wait(lambda:ctl.status in ('kit-ready','error'),160)
            assert ctl.status=='kit-ready',ctl.error
            wait(lambda:fw.nativePlan['canFlash'])
            assert find('firmwareTabs').property('currentIndex')==0
            assert set(fw.files)==({'main','rf','si-target','dongle'} if index==0 else {'main','si-target'})
            assert fw.files['main'].version==target
            assert fw.nativePlan['nextChip']=='main'
            if index==1:
                assert fw.files['si-target'].version=='3.5.1.8'
                assert [x['chip'] for x in fw.nativePlan['stages']]==['main','si']
                assert [x['status'] for x in fw.nativePlan['stages']]==['ready','pending']
                fw.identity=native.Identity('fixture','rf','7.1.5.4','3.6.0.5','1.0.4.8','24040e04')
                fw.done={'main':(fw.files['main'].sha256,'fixture','done')};fw.checked=False;fw.nativePlanChanged.emit()
                assert fw.nativePlan['nextChip']=='si'
                assert not fw.nativePlan['canFlash']
            assert win.grabWindow().save(str(out/f'{target}-prepared.png'))
            wait(lambda:find('catalogResetKit').property('enabled'));click('catalogResetKit');pause()
            assert not fw.files
        assert not any(call[0]=='terminal-only-fake' for call in fw.calls)
        win.close();bridge.shutdown();pause()
        import shiboken6
        shiboken6.delete(engine)
    print('PASS: both factory versions, actual pinned bytes/classifier, first-tab Main-before-SI rollback, no RF/USB downgrade, RU/EN, zero hardware commands.')
if __name__=='__main__':main(*sys.argv[1:])
