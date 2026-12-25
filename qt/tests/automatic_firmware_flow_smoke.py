"""Real QML first-tab auto flow, synthetic writes, explicit confirm at every step.
No physical controller, terminal, native flash operation or network.
"""
import hashlib,sys,tempfile,time
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import QMetaObject,Q_ARG,QUrl,Slot,Property,QObject
from PySide6.QtQuick import QQuickItem
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from vader5qt.firmware_catalog_qt import CatalogController
from vader5qt import firmware_catalog as c
from native_firmware_ui_smoke import FakeNative,Bridge,I18n,OfflineReader,FILES,row

class FullAuto(FakeNative):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs);self.done=[];self.attached='rf';self.pending=None;self.postflight=False;self.inspected=False
    @Slot('QVariantList')
    def addFirmwareFiles(self,paths):
        self.calls.append(('files',tuple(paths)));self.chosen=[next(f[1] for f in FILES if f[0]==c.native.classify_file(x).role) for x in paths];self.nativePlanChanged.emit()
    @Property('QVariantMap',notify=FakeNative.nativePlanChanged)
    def nativePlan(self):
        files=[row(*f) for f in FILES if f[1] in self.chosen];chips=['rf','si','main','dongle'];stages=[]
        for chip in chips if files else []:
            f=next((x for x in files if x['role']==('si-target' if chip=='si' else chip)),None)
            if not f:continue
            if chip in self.done:status='done'
            elif not self.inspected:status='pending'
            elif chip=='dongle' and self.attached!='dongle':status='reconnect'
            elif all(x in self.done for x in chips[:chips.index(chip)]):status='ready'
            else:status='pending'
            stages.append({'chip':chip,'current':'old','target':f['version'],'status':status,'required':True,'path':f['path'],'reason':''})
        missing=['loader'] if files and self.inspected and 'si' not in self.done and not any(x['role']=='loader' for x in files) else []
        nextchip=next((x['chip'] for x in stages if x['status']=='ready'),'')
        can=bool(nextchip and not missing and not self._busy and not self.postflight)
        return {'files':files,'stages':stages,'missing':missing,'warnings':[],'binaryPinned':True,'platformSupported':True,'platformWarning':'','inspected':self.inspected,'nextChip':nextchip,'busy':self._busy,'selectionLocked':self.postflight,'canInspect':not self._busy,'canDryRun':can,'canFlash':can and self.checked,'dryRunReady':can and self.checked,'message':'','device':{'kind':self.attached,'main':'7.2.2.8' if 'main' in self.done else '7.1.5.4','si':'3.6.0.5' if 'si' in self.done else '3.5.1.8','version':'1.0.4.8','crc':'test'} if self.inspected else {}}
    @Slot()
    def inspectFirmwarePlan(self):
        self.calls.append(('inspect',self.attached));self.inspected=True;self.postflight=False;self.checked=False;self.nativePlanChanged.emit()
    @Slot()
    def dryRunFirmwarePlan(self):
        assert self.nativePlan['canDryRun'];self.calls.append(('dry-run',self.nativePlan['nextChip']));self.checked=True;self.nativePlanChanged.emit()
    @Slot(str)
    def flashFirmwareComponent(self,chip):
        assert self.nativePlan['canFlash'] and chip==self.nativePlan['nextChip'];self.calls.append(('terminal-only-fake',chip));self.checked=False;self.pending=chip;self._busy=True;self._external=True;self.nativePlanChanged.emit();self.stateChanged.emit()
    def finish(self,code):
        chip=self.pending;self.pending=None;self._busy=False;self._external=False;self.inspected=False;self.checked=False
        if code==0:self.done.append(chip);self.postflight=True
        else:self._error='fixture failure'
        self.nativePlanChanged.emit();self.stateChanged.emit();self.nativeTerminalFinished.emit(chip,code)
    @Slot()
    def clearFirmwareFiles(self):
        self.chosen=[];self.done=[];self.inspected=False;self.checked=False;self.postflight=False;self._error='';self.nativePlanChanged.emit()

def main(output):
    out=Path(output);out.mkdir(parents=True,exist_ok=True);app=QGuiApplication([])
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp);data_by_url={};rows=[]
        for role,name,version in FILES:
            if role=='loader':continue
            data=(role+' fixture').encode();sha=hashlib.sha256(data).hexdigest();url=c.STOCK_BASE+name;c.native.KNOWN[sha]=(role,version,len(data),'fake','current');data_by_url[url]=data
            rows.append(c.Asset('stock','7.2.2.8 kit',role,version,name,url,c.STOCK_DOC,len(data),sha))
        with patch.object(c,'stock_assets',lambda:rows):
            ctl=CatalogController(app,read=lambda url,*_:data_by_url[url],cache=d);bridge=Bridge(prefs_path=d/'prefs.json',reader=OfflineReader());fw=FullAuto(terminal_state_dir=d/'terminal');fw.bind_bridge(bridge);eng=QQmlApplicationEngine()
            for k,v in [('bridge',bridge),('firmwareController',fw),('i18n',I18n(app)),('firmwareCatalogController',ctl)]:eng.rootContext().setContextProperty(k,v)
            eng.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1]/'qml'/'Main.qml')));win=eng.rootObjects()[0];win.resize(1280,920);win.show()
            def wait(seconds=.5):
                until=time.monotonic()+seconds
                while time.monotonic()<until:app.processEvents();time.sleep(.02)
            def find(name):
                typ=QObject if 'Dialog' in name else QQuickItem
                item=win.findChild(typ,name)
                if item is None:
                    dialog=win.findChild(QObject,'nativeFlashDialog')
                    if dialog:item=dialog.findChild(typ,name)
                assert item is not None,name
                return item
            def click(name):
                item=find(name);assert item is not None and item.property('enabled'),name
                assert QMetaObject.invokeMethod(item,'clicked');wait(.2)
            def check_tab():assert find('firmwareTabs').property('currentIndex')==0
            def flash(chip):
                check_tab();assert fw.nativePlan['nextChip']==chip and fw.nativePlan['canFlash'];before=len(fw.calls)
                click('nativeFlashButton');dialog=find('nativeFlashDialog');assert dialog.property('visible');assert not find('confirmNativeFlashButton').property('enabled');assert len(fw.calls)==before
                find('nativeFlashAcknowledgement').setProperty('checked',True);wait(.1);click('confirmNativeFlashButton');assert fw.pending==chip and fw._external;assert fw.calls[-1]==('terminal-only-fake',chip);check_tab()
            QMetaObject.invokeMethod(win,'navigate',Q_ARG('QVariant',2));wait();click('catalogPrepareKit');wait(1.6);check_tab();assert fw.nativePlan['nextChip']=='rf' and fw.nativePlan['canFlash'];assert win.grabWindow().save(str(out/'rf-ready-ru.png'))
            # Cancel confirmation; no terminal. Then explicitly confirm each stage.
            click('nativeFlashButton');dialog=find('nativeFlashDialog');assert QMetaObject.invokeMethod(dialog,'close');wait(.8);assert not fw.pending
            for chip,nxt in [('rf','si'),('si','main'),('main','')]:
                flash(chip);n=len(fw.calls);fw.finish(0);wait(1.3);check_tab();assert fw.calls[n]==('inspect','rf');assert not fw.pending
                assert not any(x[0]=='terminal-only-fake' for x in fw.calls[n:]);assert fw.nativePlan['nextChip']==nxt
                if nxt:assert fw.nativePlan['canFlash']
            assert find('catalogAutoCheck').property('visible') and 'Приёмник подключён' in find('catalogAutoCheck').property('text');assert not fw.nativePlan['canFlash'];assert win.grabWindow().save(str(out/'receiver-reconnect-ru.png'));n=len(fw.calls);wait(1);assert len(fw.calls)==n
            bridge.setLanguage('en');wait();fw.attached='dongle';click('catalogAutoCheck');wait(1.0);assert fw.nativePlan['canFlash'];assert win.grabWindow().save(str(out/'receiver-ready-en.png'));flash('dongle');fw.finish(0);wait(1.2);check_tab();assert find('catalogComplete').isVisible();assert not fw.pending;assert win.grabWindow().save(str(out/'complete-en.png'));assert [x[1] for x in fw.calls if x[0]=='terminal-only-fake']==['rf','si','main','dongle']
            click('catalogResetKit');fw.attached='rf';click('catalogPrepareKit');wait(1.4);flash('rf');n=len(fw.calls);fw.finish(1);wait(1.1);check_tab();assert len(fw.calls)==n and not fw.pending;assert win.grabWindow().save(str(out/'failed-en.png'))
            win.close();bridge.shutdown();wait();import shiboken6;shiboken6.delete(eng)
    print('Automatic first tab RF/SI/Main/receiver, postflight inspect, explicit reconnect, confirm/cancel/failure, no physical operations: PASS')
if __name__=='__main__':main(sys.argv[1])
