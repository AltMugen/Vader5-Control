"""Offline native firmware page: fake plan, no CLI launch, no device access.

This is the UI contract test; actual classifier/transition/dry-run validation
is covered by the native planner/controller unit tests. Every click below is
intercepted by the fake controller, including the terminal confirmation.
"""
from pathlib import Path
import sys
import tempfile
import time
from PySide6.QtCore import Property, Signal, Slot, QObject, QMetaObject, Q_ARG, QUrl, QPointF, QPoint, QMimeData, QCoreApplication, Qt
from PySide6.QtGui import QGuiApplication, QDragEnterEvent, QDragMoveEvent, QDropEvent
from PySide6.QtQuick import QQuickItem
from PySide6.QtQml import QQmlApplicationEngine
import shiboken6
from ux_smoke import Bridge, I18n, OfflineReader, OfflineFirmware

FILES = [
    ('main','F5-Main-7.2.2.8.bin','7.2.2.8'),('rf','F5-RF-1.0.4.8.bin','1.0.4.8'),
    ('si-target','SI_3.6.0.5.ufw','3.6.0.5'),
    ('loader','SI-loader.bin','—'),('dongle','F5-Dongle.bin','0.4.8.5'),
]


def row(role,name,version):
    return {'role':role,'path':'/offline/'+name,'name':name,'version':version,'verified':True,'error':'','size':65536,'sha256':'9a'*32}


class FakeNative(OfflineFirmware):
    nativePlanChanged=Signal()
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self._binary={'path':'/offline/flydigi-vader-5-pro-flasher','name':'flydigi-vader-5-pro-flasher','size':100,'sha256':'4a'*32}
        self.chosen=[];self.calls=[];self.mode='empty';self.checked=False;self.rf_done=False

    @Property('QVariantMap',notify=nativePlanChanged)
    def nativePlan(self):
        files=[row(*f) for f in FILES if f[1] in self.chosen]
        if len(files)==1 and files[0]['role']=='dongle':
            inspected=self.mode=='inspected'
            stages=[{'chip':'dongle','current':'0.4.8.4','target':'0.4.8.5','status':'ready' if inspected else 'pending','required':True,'path':files[0]['path'],'reason':''}]
            return {'files':files,'stages':stages,'ready':inspected,'inspected':inspected,'binaryPinned':True,'busy':False,
                    'nextChip':'dongle' if inspected else '', 'dryRunReady':inspected and self.checked,'message':'','warnings':[],'missing':[],
                    'platformSupported':True,'platformWarning':'','canInspect':True,'canDryRun':inspected,'canFlash':inspected and self.checked,
                    'device':{'kind':'dongle','location':'fake','main':'7.2.2.8','si':'3.6.0.5','version':'0.4.8.4','crc':'abc12345'} if inspected else {}}
        required=['rf','si-target','loader']
        missing=[kind for kind in required if not any(f['role']==kind for f in files)] if self.mode!='empty' else []
        inspected=self.mode=='inspected';valid=inspected and not missing and any(f['role']=='main' for f in files)
        stages=[{'chip':'rf','current':'1.0.4.8' if self.rf_done else '1.0.3.2','target':'1.0.4.8','status':'matched' if self.rf_done else 'ready' if valid else 'missing','required':True,'path':'/offline/F5-RF-1.0.4.8.bin' if valid else '', 'reason':'Требуется перед SI и Main.'},
                {'chip':'si','current':'3.5.1.8','target':'3.6.0.5','status':'ready' if valid and self.rf_done else 'pending' if valid else 'missing','required':True,'path':'/offline/SI_3.6.0.5.ufw' if valid else '', 'reason':'Нужна новая прошивка SI и подготовка служебного компонента.'},
                {'chip':'main','current':'7.1.5.4','target':'7.2.2.8','status':'blocked','required':True,'path':'/offline/F5-Main-7.2.2.8.bin','reason':'Сначала совместимые RF и SI.'},
                {'chip':'dongle','current':'—','target':'4.6.7','status':'reconnect','required':False,'path':'','reason':'Подключение отдельного приёмника.'}] if inspected else []
        return {'files':files,'stages':stages,'ready':valid,'inspected':inspected,'binaryPinned':True,'busy':False,'nextChip':('si' if self.rf_done else 'rf') if valid else '',
                'dryRunReady':valid and self.checked,'message':('Проверки SI пройдены; следующий компонент не запускается автоматически.' if self.rf_done else 'Проверки RF пройдены; следующий компонент не запускается автоматически.') if self.checked else 'Добавьте образы и выполните inspect.',
                'warnings':['SI 3.5.1.8 и RF 1.0.3.2 несовместимы с Main 7.2.2.8.'] if missing else [],'missing':missing,'platformSupported':True,
                'platformWarning':'','canInspect':True,'canDryRun':valid,'canFlash':valid and self.checked,
                'device':{'kind':'rf','location':'USB/fake-port','main':'7.1.5.4','si':'3.5.1.8','version':'1.0.4.8' if self.rf_done else '1.0.3.2','crc':'abc12345'} if inspected else {}}

    @Slot('QVariantList')
    def addFirmwareFiles(self,paths):
        self.calls.append(('files',tuple(paths)))
        for path in paths:
            name=Path(str(path)).name
            if name in [x[1] for x in FILES] and name not in self.chosen:self.chosen.append(name)
        self.checked=False;self.nativePlanChanged.emit()

    @Slot()
    def prepareSILoader(self):
        self.calls.append(("prepare-service-only",))
        if "SI-loader.bin" not in self.chosen:self.chosen.append("SI-loader.bin")
        self.nativePlanChanged.emit()

    @Slot(str)
    def removeFirmwareFile(self,path):
        self.chosen.remove(Path(path).name);self.checked=False;self.nativePlanChanged.emit()

    @Slot()
    def clearFirmwareFiles(self):
        self.chosen=[];self.checked=False;self.mode='empty';self.rf_done=False;self.nativePlanChanged.emit()

    @Slot()
    def inspectFirmwarePlan(self):
        self.calls.append(('inspect',));self.mode='inspected';self.checked=False;self.nativePlanChanged.emit()

    @Slot()
    def dryRunFirmwarePlan(self):
        assert self.nativePlan['canDryRun'];self.calls.append(('dry-run',));self.checked=True;self.nativePlanChanged.emit()

    @Slot(str)
    def flashFirmwareComponent(self,chip):
        assert self.nativePlan['canFlash'] and chip==self.nativePlan['nextChip'];self.calls.append(('terminal-only-fake',chip));self.checked=False;self.mode='needs-inspect';self.rf_done=self.rf_done or chip=='rf';self.nativePlanChanged.emit()


def main(output):
    out=Path(output);out.mkdir(parents=True,exist_ok=True)
    app=QGuiApplication([])
    with tempfile.TemporaryDirectory() as root:
        d=Path(root);bridge=Bridge(prefs_path=d/'prefs.json',reader=OfflineReader());firmware=FakeNative(terminal_state_dir=d/'terminal');firmware.bind_bridge(bridge);i18n=I18n(app)
        engine=QQmlApplicationEngine()
        for k,v in [('bridge',bridge),('firmwareController',firmware),('i18n',i18n)]:engine.rootContext().setContextProperty(k,v)
        engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1]/'qml'/'Main.qml')))
        window=engine.rootObjects()[0];window.show()
        def wait():
            for i in range(10):app.processEvents();time.sleep(.02)
        def find(name,typ=QQuickItem):
            child=window.findChild(typ,name);assert child,name;return child
        def click(name):
            item=find(name);assert item.property('enabled'),name;assert QMetaObject.invokeMethod(item,'clicked');wait()
        def select(names):
            plan=find('nativeFirmwarePlan');urls=['file:///offline/'+name for name in names]
            # Both DropArea and FileDialog dispatch this exact QML handler.
            assert QMetaObject.invokeMethod(plan,'addUrls',Q_ARG('QVariant',urls));wait()
        def scroll_to(name):
            card=find(name);scroll=find('firmwareScroll');flick=scroll.property('contentItem');assert flick
            y=card.mapToScene(QPointF()).y()-88+flick.property('contentY')
            assert flick.setProperty('contentY',min(max(0,y),max(0,flick.property('contentHeight')-flick.height())));wait()
        # Deliver an actual Qt drag/drop with synthetic local URL to the
        # drop target. The controller intercepts classification, not a CLI.
        QMetaObject.invokeMethod(window,'navigate',Q_ARG('QVariant',2));wait()
        drop_zone=find('firmwareDropZone');pos=drop_zone.mapToScene(QPointF(30,25));point=QPoint(round(pos.x()),round(pos.y()))
        mime=QMimeData();mime.setUrls([QUrl.fromLocalFile('/offline/'+FILES[0][1])])
        enter=QDragEnterEvent(point,Qt.CopyAction,mime,Qt.LeftButton,Qt.NoModifier)
        QCoreApplication.sendEvent(window,enter)
        move=QDragMoveEvent(point,Qt.CopyAction,mime,Qt.LeftButton,Qt.NoModifier)
        QCoreApplication.sendEvent(window,move)
        drop=QDropEvent(QPointF(point),Qt.CopyAction,mime,Qt.LeftButton,Qt.NoModifier)
        QCoreApplication.sendEvent(window,drop);wait()
        assert firmware.chosen==[FILES[0][1]],('Qt drop did not reach classifier',enter.isAccepted(),move.isAccepted(),drop.isAccepted())
        assert not firmware.nativePlan['canFlash']
        for w,h in [(1000,660),(1240,840)]:
            window.resize(w,h)
            for lang in ('ru','en'):
                bridge.setLanguage(lang);firmware.clearFirmwareFiles();wait()
                QMetaObject.invokeMethod(window,'navigate',Q_ARG('QVariant',2));wait()
                p=f'{w}-{lang}'
                assert not find('nativeFlashButton').property('enabled')
                assert window.grabWindow().save(str(out/f'{p}-drop.png'))
                select([FILES[0][1]]);click('nativeInspectButton')
                assert not find('firmwareTechnicalDevice').isVisible()
                click('firmwarePlanDetailsButton')
                assert find('firmwareTechnicalDevice').isVisible()
                click('firmwarePlanDetailsButton')
                assert not find('firmwareTechnicalDevice').isVisible()
                assert firmware.nativePlan['missing'] and not find('nativeDryRunButton').property('enabled') and not find('nativeFlashButton').property('enabled')
                assert window.grabWindow().save(str(out/f'{p}-missing.png'))
                select([x[1] for x in FILES[1:] if x[0]!='loader'])
                assert firmware.nativePlan['missing']==['loader']
                assert not find('nativeFlashButton').property('enabled')
                click('prepareSILoaderButton')
                assert firmware.calls[-1]==('prepare-service-only',)
                assert firmware.nativePlan['ready'] and find('nativeDryRunButton').property('enabled') and not find('nativeFlashButton').property('enabled')
                click('nativeDryRunButton');assert find('nativeFlashButton').property('enabled')
                assert window.grabWindow().save(str(out/f'{p}-ready.png'))
                click('nativeFlashButton');dialog=find('nativeFlashDialog',QObject);assert dialog.property('visible')
                confirm=find('confirmNativeFlashButton');assert not confirm.property('enabled')
                ack=find('nativeFlashAcknowledgement');ack.setProperty('checked',True);wait();assert confirm.property('enabled')
                assert window.grabWindow().save(str(out/f'{p}-confirmation.png'))
                click('confirmNativeFlashButton');assert firmware.calls[-1]==('terminal-only-fake','rf')
                assert not find('nativeFlashButton').property('enabled') and not find('nativeDryRunButton').property('enabled')
                assert firmware.nativePlan['nextChip']==''
                # Explicit new inspect, then SI verify/dry-run and separate
                # confirmation mentioning only target SI.
                click('nativeInspectButton');assert firmware.nativePlan['nextChip']=='si'
                click('nativeDryRunButton');click('nativeFlashButton')
                dialog=find('nativeFlashDialog',QObject);assert dialog.property('visible')
                assert not find('confirmNativeFlashButton').property('enabled')
                requested=dialog.property('requestedFiles')
                if hasattr(requested,'toVariant'):requested=requested.toVariant()
                assert len(requested)==1 and requested[0]["role"]=="si-target",requested
                ack=find('nativeFlashAcknowledgement');ack.setProperty('checked',True);wait()
                assert window.grabWindow().save(str(out/f'{p}-si-confirmation.png'))
                click('confirmNativeFlashButton');assert firmware.calls[-1]==('terminal-only-fake','si')
                assert not find('nativeFlashButton').property('enabled')
        assert len([c for c in firmware.calls if c[0]=='terminal-only-fake'])==8
        # The receiver has its own modal and component controls, inaccessible
        # from the controller's main buttons even when the shared plan is ready.
        firmware.clearFirmwareFiles();window.resize(1000,660);bridge.setLanguage('ru');wait()
        click('openDongleFirmwareButton')
        receiver_dialog=find('dongleFirmwareDialog',QObject)
        assert receiver_dialog.property('visible')
        select([FILES[-1][1]])
        assert not find('dongleCheckButton').property('enabled')
        click('dongleInspectButton')
        assert find('dongleCheckButton').property('enabled')
        assert not find('nativeDryRunButton').property('enabled')
        click('dongleCheckButton')
        assert find('dongleFlashButton').property('enabled')
        assert not find('nativeFlashButton').property('enabled')
        assert window.grabWindow().save(str(out/'1000-ru-receiver-ready.png'))
        click('dongleFlashButton')
        dialog=find('nativeFlashDialog',QObject);assert dialog.property('visible')
        assert dialog.property('requestedChip')=='dongle'
        assert not find('confirmNativeFlashButton').property('enabled')
        find('nativeFlashAcknowledgement').setProperty('checked',True);wait()
        click('confirmNativeFlashButton')
        assert firmware.calls[-1]==('terminal-only-fake','dongle')
        assert not find('dongleFlashButton').property('enabled')
        assert QMetaObject.invokeMethod(receiver_dialog,'close');wait()
        window.close();shiboken6.delete(engine)
    print('21 firmware UI screenshots: grouped files, blocked transition, separate receiver, checks, explicit confirmation; only fake terminal requests, no CLI or hardware.')
    return 0

if __name__=='__main__':sys.exit(main(sys.argv[1]))
