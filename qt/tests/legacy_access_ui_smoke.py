"""Actual Overview checkbox on legacy and GPA6 routes, synthetic endpoints."""
import sys,tempfile,time
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import QMetaObject,QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem
from vader5qt import service,access_service as access
from ux_smoke import Bridge,I18n,OfflineReader,OfflineFirmware
from test_access_legacy import LegacyReceiver
from test_access_gpa6 import OptionTransport
from test_global_options import GlobalTransport
import synthetic
import shiboken6

def main(output):
    out=Path(output);out.mkdir(parents=True,exist_ok=True)
    app=QGuiApplication([])
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);r=LegacyReceiver();factory=lambda *_:r
        snapshot=service.read_device_snapshot(probe_custom=False,receiver_factory=factory)
        bridge=Bridge(prefs_path=root/'prefs.json',reader=OfflineReader())
        fw=OfflineFirmware(terminal_state_dir=root/'external');fw.bind_bridge(bridge)
        engine=QQmlApplicationEngine()
        for k,v in [('bridge',bridge),('firmwareController',fw),('i18n',I18n(app))]:engine.rootContext().setContextProperty(k,v)
        engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1]/'qml'/'Main.qml')))
        win=engine.rootObjects()[0];win.resize(1280,920);win.show()
        def pause(seconds=.4):
            end=time.monotonic()+seconds
            while time.monotonic()<end:app.processEvents();time.sleep(.02)
        def find(name):
            item=win.findChild(QQuickItem,name);assert item is not None,name;return item
        bridge._on_read_finished({'ok':True,'snapshot':snapshot});pause()
        check=find('allowThirdPartyCheckbox');apply=find('applyThirdPartyButton')
        assert check.isVisible() and check.property('enabled') and not check.property('checked')
        assert not apply.property('enabled') and not r.writes
        for lang in ('ru','en'):
            bridge.setLanguage(lang);pause();assert win.grabWindow().save(str(out/f'legacy-disabled-{lang}.png'))
        assert QMetaObject.invokeMethod(check,'click');pause()
        assert check.property('checked') and apply.property('enabled') and not r.writes
        original=access.apply
        with patch.object(access,'apply',side_effect=lambda s,e,b:original(s,e,b,factory)):
            assert QMetaObject.invokeMethod(apply,'clicked')
            end=time.monotonic()+3
            while bridge.busy and time.monotonic()<end:app.processEvents();time.sleep(.02)
            pause()
        assert bridge.thirdParty['enabled'] and r.writes==[(0x11,b'\xff\xff\xff\xff\x01')]
        assert not apply.property('enabled')
        bridge.invalidate_snapshot();pause();assert not check.property('enabled')
        transport=OptionTransport();gpa=service.read_device_snapshot(probe_custom=False,receiver_factory=synthetic.session_factory(transport))
        bridge._on_read_finished({'ok':True,'snapshot':gpa});pause()
        assert bridge.thirdParty['supported'] and not bridge.thirdParty['legacy']
        assert check.isVisible() and not find('globalOptionsCard').isVisible()
        assert not transport.options
        global_transport=GlobalTransport();gpa=service.read_device_snapshot(receiver_factory=synthetic.session_factory(global_transport))
        bridge._on_read_finished({'ok':True,'snapshot':gpa});pause()
        assert bridge.globalOptions['visible'] and find('globalOptionsCard').isVisible() and not check.isVisible()
        assert not global_transport.global_commands
        win.close();bridge.shutdown();shiboken6.delete(engine)
    print('PASS: visible disabled legacy checkbox, draft not write, explicit 0x11 apply, stale lockout, GPA6 global UI unchanged, RU/EN.')
if __name__=='__main__':main(sys.argv[1])
