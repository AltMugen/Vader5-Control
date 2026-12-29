"""Offline three-tab catalog flow; only mock HTTP and fake native planner actions."""
import hashlib,json,sys,tempfile,time
from pathlib import Path
from PySide6.QtCore import QMetaObject,Q_ARG,QUrl,Slot,Property
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from vader5qt.firmware_catalog_qt import CatalogController
from vader5qt import firmware_catalog as c
from native_firmware_ui_smoke import FakeNative,Bridge,I18n,OfflineReader,FILES

class KitFake(FakeNative):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs);self.digests={}
    @Property('QVariantMap',notify=FakeNative.nativePlanChanged)
    def nativePlan(self):
        plan=FakeNative.nativePlan.fget(self)
        for f in plan['files']:
            if f['role'] in self.digests:f['sha256']=self.digests[f['role']]
        return plan
    @Slot('QVariantList')
    def addFirmwareFiles(self,paths):
        self.calls.append(('files',tuple(paths)))
        for path in paths:
            file=c.native.classify_file(str(path));name=next(f[1] for f in FILES if f[0]==file.role)
            self.digests[file.role]=file.sha256
            if name not in self.chosen:self.chosen.append(name)
        self.checked=False;self.nativePlanChanged.emit()

def main(output):
    out=Path(output);out.mkdir(parents=True,exist_ok=True)
    app=QGuiApplication([])
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        from unittest.mock import patch
        data_by_url={};rows=[]
        for role,name,version in FILES:
            if role in ('loader','si-target'):continue
            data=(role+' fixture').encode();sha=hashlib.sha256(data).hexdigest();url=c.STOCK_BASE+name
            c.native.KNOWN[sha]=(role,version,len(data),'fake','current');data_by_url[url]=data
            rows.append(c.Asset('stock','7.2.2.8 kit',role,version,name,url,c.STOCK_DOC,len(data),sha))
        # Stock listing deliberately lacks SI. Exact mirror uses a synthetic
        # factory fixture of production size, with a temporary test-only pin.
        mirror_data=b'SI fixture'+b'\0'*(355104-len(b'SI fixture'));mirror_sha=hashlib.sha256(mirror_data).hexdigest()
        c.native.KNOWN[mirror_sha]=('si-target','3.6.0.5',len(mirror_data),'fake','current')
        with patch.object(c,'stock_assets',lambda:rows),patch.object(c,'FACTORY_SI_HASH',mirror_sha):
            def read(url,*args):
                if url.startswith('https://api.github.com/repos/'):
                    if c.REPOS['upstream'] in url:
                        releases=[]
                        for tag,(_,pins) in reversed(c.UPSTREAM_RELEASES.items()):
                            assets=[{'name':name,'state':'uploaded','size':size,'digest':'sha256:'+digest,'browser_download_url':'https://github.com/'+c.REPOS['upstream']+'/releases/download/'+tag+'/'+name} for name,(digest,size,_,_) in pins.items()]
                            releases.append({'tag_name':tag,'prerelease':False,'assets':assets})
                        return json.dumps(releases).encode()
                    tag='altmugen-0.1.0-lighting.3'
                    assets=[{'name':name,'state':'uploaded','size':100,
                             'digest':'sha256:'+digest,
                             'browser_download_url':'https://github.com/'+c.REPOS['fork']+'/releases/download/'+tag+'/'+name}
                            for name,digest in [('F5-Main.bin',c.FORK_PREVIEWS[tag][2]['main']),('F5-RF.bin',c.FORK_PREVIEWS[tag][2]['rf']),('F5-Dongle.bin',c.FORK_PREVIEWS[tag][2]['dongle']),('SI-3.6.0.5.ufw',c.FACTORY_SI_HASH)]]
                    return json.dumps([{'tag_name':tag,'prerelease':True,'assets':assets}]).encode()
                if url==c.FACTORY_SI_MIRROR_URL:return mirror_data
                return data_by_url[url]
            for enabled in (False,True):
                catalog=CatalogController(app,read=read,cache=d)
                bridge=Bridge(prefs_path=d/'prefs.json',reader=OfflineReader());fw=KitFake(terminal_state_dir=d/'terminal');fw.bind_bridge(bridge);i18n=I18n(app)
                engine=QQmlApplicationEngine()
                for k,v in [('bridge',bridge),('firmwareController',fw),('i18n',i18n),('firmwareCatalogController',catalog if enabled else None)]:engine.rootContext().setContextProperty(k,v)
                engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1]/'qml'/'Main.qml')))
                window=engine.rootObjects()[0];window.resize(1160,860);window.show()
                def wait(seconds=.6):
                    until=time.monotonic()+seconds
                    while time.monotonic()<until:app.processEvents();time.sleep(.02)
                def find(name):return window.findChild(type(window.contentItem()),name)
                def tab(index):find('firmwareTabs').setProperty('currentIndex',index);wait()
                def click(name):
                    item=find(name);assert item is not None and item.property('enabled'),name
                    assert QMetaObject.invokeMethod(item,'clicked');wait()
                QMetaObject.invokeMethod(window,'navigate',Q_ARG('QVariant',2));wait()
                assert find('firmwareTabs').property('currentIndex')==(0 if enabled else 1)
                if enabled:
                    # No files added or inspected until direct user preparation action.
                    assert not fw.calls
                    bridge.setLanguage("ru");wait()
                    assert find('catalogProvenanceTitle').property('text')=='Заводская Flydigi'
                    assert find('catalogPrepareKit').property('enabled')
                    for lang in ('ru','en'):
                        bridge.setLanguage(lang);wait();assert window.grabWindow().save(str(out/f'automatic-{lang}.png'))
                    mirror=find('catalogFactorySIMirror');assert mirror.isVisible() and not mirror.property('checked');mirror.setProperty('checked',True);assert QMetaObject.invokeMethod(mirror,'toggled');wait();assert window.grabWindow().save(str(out/'automatic-factory-mirror-en.png'))
                    click('catalogPrepareKit');wait(1.5)
                    assert catalog.status=='kit-ready',catalog.error
                    assert find('catalogProvenanceTitle').property('text')=='Factory Flydigi'
                    assert catalog.result['factoryMirror'] and not catalog.result['missing']
                    assert [x[0] for x in fw.calls]==['files','inspect','prepare-service-only','dry-run'],fw.calls
                    assert fw.nativePlan['canFlash'] and not any(x[0]=='terminal-only-fake' for x in fw.calls)
                    assert window.grabWindow().save(str(out/'automatic-prepared-en.png'))
                    assert not find('catalogPrepareKit').property('enabled')
                    # Changed bytes after preparation must not inherit the previous label.
                    fw.digests['main']='0'*64;fw.nativePlanChanged.emit();wait()
                    assert find('catalogProvenanceTitle').property('text')=='Kit changed manually'
                    fw.clearFirmwareFiles();wait()
                    source=find('catalogSource');source.setProperty('currentIndex',2)
                    assert QMetaObject.invokeMethod(source,'activated',Q_ARG(int,2));wait()
                    assert find('catalogProvenanceTitle').property('text')=='savely-krasovsky · Custom firmware'
                    note=find('upstreamFeatureNote')
                    select=find('catalogKitVersion')
                    assert select.property('currentText')=='v0.2.0'
                    assert note.isVisible() and 'v0.2.0' in note.property('text') and '7.2.2.8' in note.property('text')
                    assert find('catalogPrepareKit').property('enabled')
                    assert find('catalogFactorySIMirror').isVisible() and not find('catalogFactorySIMirror').property('checked')
                    assert window.grabWindow().save(str(out/'upstream-v020-en.png'))
                    select.setProperty('currentIndex',1);wait()
                    assert note.isVisible() and 'HCFG' in note.property('text')
                    assert 'savely-krasovsky' in note.property('text')
                    assert window.grabWindow().save(str(out/'upstream-note-en.png'))
                    bridge.setLanguage('ru');wait();assert 'HCFG' in note.property('text')
                    assert source.property('displayText')=='savely-krasovsky — кастом' and source.property('currentIndex')==2
                    assert window.grabWindow().save(str(out/'upstream-note-ru.png'))
                    bridge.setLanguage('en');wait()
                    source=find('catalogSource');source.setProperty('currentIndex',1)
                    assert QMetaObject.invokeMethod(source,'activated',Q_ARG(int,1));wait()
                    select=find('catalogKitVersion');select.setProperty('currentIndex',0);wait()
                    assert find('catalogProvenanceTitle').property('text')=='AltMugen · Custom firmware'
                    details=find('catalogForkDetails');assert details.isVisible();details.setProperty('checked',True);wait()
                    matrix=find('catalogForkMatrix');assert matrix.isVisible() and 'four independent V2' in matrix.property('text')
                    assert 'stock Xbox channel' in matrix.property('text')
                    bridge.setLanguage('ru');wait();assert 'штатного Xbox-канала' in matrix.property('text')
                    assert source.property('displayText')=='AltMugen — кастом' and source.property('currentIndex')==1
                    assert window.grabWindow().save(str(out/'automatic-fork-details-ru.png'))
                else:
                    assert not find('automaticFirmwareTab').property('enabled')
                    assert find('catalogPrepareKit') is None
                for lang in ('ru','en'):
                    bridge.setLanguage(lang);tab(1);assert find('firmwareDropZone').isVisible()
                    assert window.grabWindow().save(str(out/f'manual-{lang}.png'))
                    tab(2);assert find('legacyBinarySection').isVisible() and not find('nativeFirmwarePlan').isVisible()
                    assert window.grabWindow().save(str(out/f'legacy-{lang}.png'))
                    assert not any(x[0]=='terminal-only-fake' for x in fw.calls)
                window.close();wait()
                import shiboken6
                shiboken6.delete(engine)
    print('Three tabs, kit batching, inspect/loader/dry-run, RU/EN screenshots, legacy/no catalog, no writes: PASS')

if __name__=='__main__':main(sys.argv[1])
