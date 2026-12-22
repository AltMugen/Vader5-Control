"""Offline Details click, navigation, draft invariance and screenshot smoke."""
import sys
from pathlib import Path
import tempfile
import time
from dataclasses import replace
from ux_smoke import (QGuiApplication, QQuickWindow, QQuickItem, QQmlApplicationEngine, QMetaObject,
                      Q_ARG, QUrl, QPointF, Bridge, I18n, OfflineReader, OfflineFirmware,
                      synthetic, shiboken6, service, compat)
from PySide6.QtCore import Qt, QPoint
from PySide6.QtTest import QTest

def main(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    app = QGuiApplication([])
    def wait():
        for _ in range(10):
            app.processEvents()
            time.sleep(.025)
    with tempfile.TemporaryDirectory() as directory:
        bridge = Bridge(prefs_path=Path(directory)/'prefs.json', reader=OfflineReader())
        firmware = OfflineFirmware(terminal_state_dir=Path(directory)/'active')
        firmware.bind_bridge(bridge)
        i18n = I18n(app)
        engine = QQmlApplicationEngine()
        for k, v in [('bridge', bridge), ('firmwareController', firmware), ('i18n', i18n)]:
            engine.rootContext().setContextProperty(k, v)
        engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1]/'qml'/'Main.qml')))
        window = engine.rootObjects()[0]
        window.show()
        blocks = synthetic.make_blocks(lsta=synthetic.lsta_bytes(owner=1, flags=2))
        codec = compat.dynamic_lighting
        blocks[9] = codec.LightingReactionsConfig(slots=(codec.ReactionSlot(),)*3 + (
            codec.ReactionSlot(codec.REACTION_SWITCH, 1, (0, 240, 240), 100, 1000),
        ) + (codec.ReactionSlot(),)*4).validate().encode()
        transport = synthetic.FakeTransport(blocks) if hasattr(synthetic,'FakeTransport') else None
        if transport is None:
            from test_global_options import GlobalTransport
            transport = GlobalTransport()
            transport.blocks = blocks
        snap = service.read_device_snapshot(receiver_factory=synthetic.session_factory(transport))
        bridge._on_read_finished({'ok': True, 'snapshot': snap})
        bridge.setExperimental(True)
        assert QMetaObject.invokeMethod(window, 'navigate', Q_ARG('QVariant', 1))
        wait()
        bridge.setEffect('solid')
        wait()
        button = window.findChild(QQuickItem, 'lightingDetailsButton')
        center = button.mapToScene(QPointF(button.width()/2, button.height()/2))
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, QPoint(round(center.x()), round(center.y())))
        wait()
        assert bridge.advancedStep == 1
        advanced = window.findChild(QQuickItem, 'lightingAdvancedPage')
        assert advanced and not advanced.property('standardFrameEditor')
        # Return to presets using the same top-level tab.
        button = window.findChild(QQuickItem, 'lightingPresetsTab')
        center = button.mapToScene(QPointF(button.width()/2, button.height()/2))
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, QPoint(round(center.x()), round(center.y())))
        wait()
        bridge.setEffect('frames')
        bridge.state.set_ltc_background(0, '#123456')
        bridge._after_draft_change()
        before = (bridge.state.draft, bridge.state.ltc_draft, bridge.state.animation_draft,
                  bridge.state.draft_dirty, bridge.state.ltc_dirty, bridge.state.animation_dirty)
        wait()
        button = window.findChild(QQuickItem, 'lightingDetailsButton')
        assert button and button.isVisible()
        center = button.mapToScene(QPointF(button.width()/2, button.height()/2))
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, QPoint(round(center.x()), round(center.y())))
        wait()
        assert bridge.advancedStep == 6, bridge.advancedStep
        assert before == (bridge.state.draft, bridge.state.ltc_draft, bridge.state.animation_draft,
                          bridge.state.draft_dirty, bridge.state.ltc_dirty, bridge.state.animation_dirty)
        assert bridge.reactionPreviewSlot == 3
        for w,h in [(1000,660),(1240,840)]:
            window.resize(w,h)
            for lang in ('ru','en'):
                bridge.setLanguage(lang)
                for section in (6,1,2,3,4,5,0):
                    bridge.setAdvancedStep(section)
                    wait()
                    assert window.grabWindow().save(str(output/f'{w}-{lang}-{section}.png'))
        assert before == (bridge.state.draft, bridge.state.ltc_draft, bridge.state.animation_draft,
                          bridge.state.draft_dirty, bridge.state.ltc_dirty, bridge.state.animation_dirty)
        assert not transport.writes
        window.close()
        shiboken6.delete(engine)
    print('28 Details screenshots, real button click, no draft writes or synthetic transport writes')
if __name__ == '__main__':
    main(sys.argv[1])
