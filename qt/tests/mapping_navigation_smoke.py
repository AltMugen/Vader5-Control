"""Offline user-facing mapping discovery across unknown/GPA6/legacy snapshots."""
import sys
import tempfile
import time
from pathlib import Path
from dataclasses import replace
from unittest.mock import patch
from PySide6.QtCore import Qt, QPoint, QPointF
from PySide6.QtTest import QTest
from ux_smoke import (QGuiApplication, QQuickItem, QQmlApplicationEngine, QUrl,
                      Bridge, I18n, OfflineReader, OfflineFirmware,
                      synthetic, shiboken6, service)
from test_mapping_ui import clean_document
from test_global_options import GlobalTransport
from vader5qt import mapping_service

def main(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    app = QGuiApplication([])
    def wait():
        for _ in range(10):
            app.processEvents()
            time.sleep(.025)
    def click(item):
        assert item and item.isVisible() and item.isEnabled()
        pos = item.mapToScene(QPointF(item.width()/2, item.height()/2))
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, QPoint(round(pos.x()),round(pos.y())))
        wait()
    with tempfile.TemporaryDirectory() as folder:
        bridge = Bridge(prefs_path=Path(folder)/'prefs',reader=OfflineReader())
        firmware = OfflineFirmware(terminal_state_dir=Path(folder)/'active')
        firmware.bind_bridge(bridge)
        i18n = I18n(app)
        engine = QQmlApplicationEngine()
        for k,v in [('bridge',bridge),('firmwareController',firmware),('i18n',i18n)]:
            engine.rootContext().setContextProperty(k,v)
        engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1]/'qml'/'Main.qml')))
        window = engine.rootObjects()[0]
        window.resize(1000,660)
        window.show()
        assert not bridge.experimental
        transport = GlobalTransport()
        transport.blocks[5] = clean_document().raw
        factory = synthetic.session_factory(transport)
        snap = service.read_device_snapshot(receiver_factory=factory)
        legacy = replace(snap, dialect='legacy',info={**snap.info,'dialect':'legacy','firmware_value':0x7154},
                         probes={},capabilities=None,lsta=None,state_token=None,global_raw=None)
        wait()
        def find_item(item, name):
            if item.objectName() == name:
                return item
            for child in item.childItems():
                found = find_item(child, name)
                if found is not None:
                    return found
            return None
        page = window.findChild(QQuickItem,'mappingPage')
        for language in ('ru','en'):
            bridge.setLanguage(language)
            bridge.state.snapshot = None
            bridge.state.snapshot_fresh = False
            bridge.snapshotChanged.emit()
            wait()
            assert bridge.mappingState['visible'] and not bridge.mappingState['detected']
            nav = find_item(window.contentItem(), 'mappingNavButton')
            assert nav is not None and not nav.isVisible() and not bridge.mappingState['writable']
            bridge.setExperimental(True)
            wait()
            assert nav.isVisible()
            click(nav)
            assert page.isVisible()
            assert window.findChild(QQuickItem,'mappingReadButton').isEnabled()
            label = window.findChild(QQuickItem,'mappingAvailabilityLabel')
            assert 'GPA6' not in label.property('text')
            assert window.grabWindow().save(str(output/f'unknown-{language}.png'))
            bridge._on_read_finished({'ok':True,'snapshot':snap})
            wait()
            nav = find_item(window.contentItem(), 'mappingNavButton')
            assert nav is not None and nav.isVisible() and page.isVisible() and bridge.mappingState['supported']
            assert not bridge.mappingState['armed'] and bridge.experimental
            actual = mapping_service.read_mapping
            with patch.object(mapping_service,'read_mapping',side_effect=lambda s:actual(s,factory)):
                click(window.findChild(QQuickItem,'mappingReadButton'))
                limit = time.monotonic()+5
                while bridge.busy and time.monotonic()<limit:
                    app.processEvents()
                    time.sleep(.005)
            wait()
            assert bridge.mappingState['ready'] and not bridge.mappingState['armed']
            # Real pointer clicks at each physical button centre (front, rear, upper edge).
            if language == 'ru':
                window.resize(1600,1080)
                assert page.setProperty('tabIndex',0)
                wait()
                drawing=find_item(window.contentItem(),'mappingControllerDiagram')
                assert drawing and drawing.isVisible()
                sources=['a','b','x','y','lb','rb','select','start','ls','rs',
                         'up','down','left','right','c','z','m1','m2','m3','m4','lm','rm','lt','rt']
                for index,key in enumerate(sources):
                    control=find_item(drawing,'diagramKey_'+key)
                    click(control)
                    assert page.property('sourceIndex')==index,(key,index,page.property('sourceIndex'))
                    assert control.property('selected') and not bridge.mappingState['pending']
                for key in ('home','fn','turbo'):
                    assert not find_item(drawing,'diagramKey_'+key).isEnabled()
                assert window.grabWindow().save(str(output/'all-mapping-controls.png'))
                window.resize(1000,660)
                wait()
            assert page.setProperty('tabIndex',2)
            wait()
            assert window.grabWindow().save(str(output/f'macros-{language}.png'))
            assert not window.findChild(QQuickItem,'applyMappingButton').isEnabled()
            bridge.editMapping({'op':'set_profile_name','name':'No arm draft'})
            wait();assert window.findChild(QQuickItem,'applyMappingButton').isEnabled()
            bridge.resetMappingDraft();wait();assert not window.findChild(QQuickItem,'applyMappingButton').isEnabled()
            bridge.setExperimental(False)
            wait()
            assert not nav.isVisible() and not page.isVisible()
            assert not bridge.mappingState['armed'] and bridge.mappingState['ready']
            bridge.setExperimental(True)
            wait()
            assert nav.isVisible()
            click(nav)
            bridge._on_read_finished({'ok':True,'snapshot':legacy})
            wait()
            assert not nav.isVisible() and not page.isVisible()
            assert not bridge.mappingState['writable']
            assert window.findChild(QQuickItem,'legacyMappingNotice').isVisible()
            assert window.grabWindow().save(str(output/f'legacy-{language}.png'))
            bridge.setExperimental(False)
            wait()
        assert not transport.writes and not transport.saves
        window.close()
        shiboken6.delete(engine)
    print('6 narrow RU/EN screenshots; unknown/GPA6/legacy clicks; beta gate and toggle; zero writes')

if __name__ == '__main__':
    main(sys.argv[1])
