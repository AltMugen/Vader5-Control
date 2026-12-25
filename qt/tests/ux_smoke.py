"""Run as a standalone offline GUI smoke test (not unittest discovery).

Usage: QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software python3 -B qt/tests/ux_smoke.py /tmp/screenshots
No physical input or firmware subprocess is opened. Preferences, fixture and
terminal lock are isolated under a temporary directory.
"""
import os
from dataclasses import replace
from pathlib import Path
import sys
import tempfile
import time

os.environ.setdefault('QT_QUICK_CONTROLS_STYLE', 'Basic')
if '--interactive' not in sys.argv:
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('QT_QUICK_BACKEND', 'software')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QMetaObject, Q_ARG, QUrl, QPointF, QObject
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickWindow, QQuickItem  # register concrete wrappers
from PySide6.QtQml import QQmlApplicationEngine
import shiboken6
from vader5qt.bridge import Bridge
from vader5qt.firmware import FirmwareController
from vader5qt.i18n import I18n
from vader5qt import service, input_service, compat, model, access_service, gpa6_vibration, global_options, gpa6_mapping, mapping_service, macro_recording
import synthetic
from test_gpa6_input import envelope
from test_gpa6_vibration import FeedbackTransport, feedback_fixture, haptic_fixture
from test_tester_settings import stick_profile, hardware_state
from test_global_options import GlobalTransport, global_fixture
from test_gpa6_mapping import action, edit


class OfflineReader:
    pad = None
    waiting = False
    def start(self, **kwargs):
        raise model.UserError('Offline preview: no physical controller I/O.')
    def close(self):
        pass


class OfflineFirmware(FirmwareController):
    def _native_process(self, *args, **kwargs):
        from vader5qt.firmware import FirmwareError
        raise FirmwareError('Offline preview: native command execution disabled.')
    def _native_launch_flash(self, *args, **kwargs):
        from vader5qt.firmware import FirmwareError
        raise FirmwareError('Offline preview: native terminal launch disabled.')
    def _start_action(self, action):
        self._set_status('Offline preview: command execution disabled.')
    def _launch_external(self, *args):
        from vader5qt.firmware import FirmwareError
        raise FirmwareError('Offline preview: terminal launch disabled.')


def main(output=None, interactive=False):
    if not interactive:
        output = Path(output)
        output.mkdir(parents=True, exist_ok=True)
    app = QGuiApplication([])
    with tempfile.TemporaryDirectory() as directory:
        prefs = Path(directory) / 'prefs.json'
        bridge = Bridge(prefs_path=prefs, reader=OfflineReader())
        firmware = OfflineFirmware(terminal_state_dir=Path(directory) / 'active')
        firmware.bind_bridge(bridge)
        i18n = I18n(app)
        engine = QQmlApplicationEngine()
        for name, value in (('bridge', bridge), ('firmwareController', firmware), ('i18n', i18n)):
            engine.rootContext().setContextProperty(name, value)
        engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1] / 'qml' / 'Main.qml')))
        window = engine.rootObjects()[0]
        assert isinstance(window, QQuickWindow)
        window.setWidth(1000)
        window.setHeight(660)
        window.show()

        def wait():
            for _ in range(12):
                app.processEvents()
                time.sleep(.025)

        def visual_child(item, name):
            # Repeater delegates belong to the visual, not QObject, tree.
            if item.objectName() == name:
                return item
            for child in item.childItems():
                result = visual_child(child, name)
                if result:
                    return result
            return None

        def right(item):
            return item.mapToScene(QPointF(item.width(), 0)).x()

        # Invented calibration nodes and colors for the demo. No real profile
        # or controller information is read or bundled in these fixtures.
        blocks = synthetic.make_blocks(lsta=synthetic.lsta_bytes(owner=1, flags=2))
        right_curve = bytes([0, 0, 255, 255, 2, 60, 38, 196, 209, 0, 0])
        blocks[5] = envelope(feedback_fixture()[4:-2] + bytes([2, 12]) + right_curve + bytes([4, 4, 11]) + right_curve + bytes([255, 0]))
        # Invented mappings, macros and analog zones; remove intentionally
        # malformed metadata from the unrelated read-only fixture first.
        doc = gpa6_mapping.parse_xmul(envelope(blocks[5][4:-2].replace(bytes([32,2,0xaa,0x55]),b'',1)+bytes([255,0])))
        doc = edit(doc,'add_layer',mode=1)
        doc = edit(doc,'set_profile_name',name='Synthetic profile')
        doc = edit(doc,'add_macro',layer=0,id=7,name='Jump combo',mode=0,interval=180,steps=[
            {'event':0,'time':0,'action':action(0,0)}, {'event':1,'time':60,'action':action(0,0)},
            {'event':0,'time':120,'action':action(0,1)}, {'event':1,'time':200,'action':action(0,1)}])
        doc = edit(doc,'add_activator',layer=0,source=16,when=0,action=action(30,7))
        doc = edit(doc,'add_binding',layer=0,activator=0,when=4,action=action(1,4,0))
        doc = edit(doc,'add_activator',layer=0,source=17,when=0,action=action(10,2,12))
        doc = edit(doc,'add_activator',layer=0,source=18,when=0,action=action(20,1))
        doc = edit(doc,'add_activator',layer=1,source=16,when=0,action=action(0,3))
        doc = edit(doc,'set_trigger',layer=0,side=0,enabled=True,zones=[{'low':160,'high':255,'action':action(0,4)}])
        doc = edit(doc,'set_stick',layer=0,side=0,enabled=True,mode=1,zones=[{'low':100,'high':255,'sector':0,'action':action(1,26)}])
        doc = edit(doc,'set_layer_mask',layer=0,known=4,suppressed=4)
        blocks[5] = doc.raw
        blocks[6] = haptic_fixture()
        codec = compat.dynamic_lighting
        base = codec.default_config()
        charge = replace(base.charge, mode=codec.CHARGE_OFF, layout=codec.CHARGE_ALL,
                         brightness=100, band_count=1, band_mv=(0, 0, 0, 0),
                         band_colors=((255, 190, 0),) + ((0, 0, 0),) * 3)
        blocks[8] = replace(base, background=((0, 0, 180),) * 10,
                            dot_color=(0, 240, 240), dot_brightness=100,
                            mask=(128,) * 10, charge=charge).validate().encode()
        blocks[9] = codec.LightingReactionsConfig(slots=(
            codec.ReactionSlot(codec.REACTION_BATTERY_OVERLAY, 1 << 25,
                               (0, 0, 0), 100, 1000),
        ) + (codec.ReactionSlot(),) * 7).validate().encode()
        blocks[1] = global_fixture()
        transport = GlobalTransport()
        transport.blocks = blocks
        factory = synthetic.session_factory(transport)
        snap = service.read_device_snapshot(receiver_factory=factory)
        bridge._on_read_finished({'ok': True, 'snapshot': snap})
        actual_gpa6_read = input_service.read_gpa6_input
        input_service.read_gpa6_input = lambda snap: actual_gpa6_read(snap, receiver_factory=factory)
        bridge.readSticks()
        deadline = time.monotonic() + 5
        while bridge.busy and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(.005)
        assert not bridge.busy
        assert all(row['available'] for key in ('sticks', 'triggers') for row in bridge.gpa6InputData[key])
        assert not bridge.sticksEditable and not bridge.triggersEditable
        actual_motor_read = gpa6_vibration.read_motors
        gpa6_vibration.read_motors = lambda snap: actual_motor_read(snap, receiver_factory=factory)
        bridge.readMotors()
        deadline = time.monotonic() + 5
        while bridge.busy and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(.005)
        assert len(bridge.gpa6MotorRows) == 4 and all(row['available'] for row in bridge.gpa6MotorRows)
        assert not bridge.gpa6MotorWriteEnabled
        actual_mapping_read = mapping_service.read_mapping
        mapping_service.read_mapping = lambda snap: actual_mapping_read(snap, receiver_factory=factory)
        bridge.readMapping()
        deadline=time.monotonic()+5
        while bridge.busy and time.monotonic()<deadline:
            app.processEvents();time.sleep(.005)
        assert bridge.mappingState['ready'] and not bridge.mappingState['armed']
        bridge.setExperimental(True)
        if interactive:
            # Even deliberate clicks can only use the synthetic transport or
            # receive an explicit disabled message. No device handle, SDL
            # reader, driver command, local flasher process or writes.
            def disabled(*args, **kwargs):
                raise model.UserError('Offline preview: operation disabled.')
            service.read_device_snapshot = lambda probe_custom=True, **kwargs: service.collect_snapshot(
                synthetic.make_session(transport), probe_custom=probe_custom)
            service.apply_target = service.apply_preset = access_service.apply = global_options.apply = disabled
            gpa6_vibration.apply_motors = gpa6_vibration.pulse = gpa6_vibration.apply_axes = disabled
            gpa6_vibration.apply_source = gpa6_vibration.pulse_four = disabled
            mapping_service.apply_mapping = macro_recording.record = macro_recording.listen = disabled
            for name in ('read_input', 'apply_input', 'read_hardware', 'apply_hardware',
                         'read_motors', 'apply_motors', 'rumble', 'test_motors'):
                setattr(input_service, name, disabled)
            compat.device.Session.__init__ = disabled
            input_service.backend.run = disabled
            input_service.backend.mode = lambda: "off"
            input_service.backend.steam_running = lambda: False
            window.setTitle('Vader5 Control · OFFLINE PREVIEW')
            bridge._set_status('Offline preview: synthetic controller, writes and terminal commands disabled.')
            result = app.exec()
            shiboken6.delete(engine)
            assert not transport.writes and not transport.global_commands
            return result
        def capture_global(name):
            card = window.findChild(QQuickItem, 'globalOptionsCard')
            scroll = window.findChild(QQuickItem, 'overviewScroll')
            assert card and card.isVisible() and scroll
            apply = window.findChild(QQuickItem, 'applyGlobalOptionsButton')
            assert apply and not apply.property('enabled')
            bridge.setGlobalBool('quickSwitch', True)
            wait()
            assert apply.property('enabled') and not transport.global_commands
            bridge.resetGlobalOptions()
            wait()
            assert not apply.property('enabled')
            assert right(card) <= window.width() - 12
            flick = scroll.property('contentItem')
            assert flick
            y = card.mapToScene(QPointF()).y() - 88 + flick.property('contentY')
            assert flick.setProperty('contentY', max(0,y))
            wait()
            assert window.grabWindow().save(str(output / name))
            assert flick.setProperty('contentY', 0)
            wait()

        for language in ('ru', 'en'):
            bridge.setLanguage(language)
            for page in (0, 1, 2, 4, 5, 6, 7, 8, 9):
                assert QMetaObject.invokeMethod(window, 'navigate', Q_ARG('QVariant', page))
                wait()
                assert window.grabWindow().save(str(output / f'{language}-{page}.png'))
                if page == 8:
                    mapping_page=window.findChild(QQuickItem,'mappingPage')
                    assert mapping_page and mapping_page.isVisible()
                    # No real event subscription: explicit fake source selection.
                    macro_recording.listen=lambda *args,**kwargs:19
                    listen_button=window.findChild(QQuickItem,'mappingListenButton')
                    assert listen_button and listen_button.property('enabled') and QMetaObject.invokeMethod(listen_button,'clicked')
                    wait();assert mapping_page.property('sourceIndex')==19 and not bridge.mappingState['pending']
                    # Shared vector schematic must select the exact GPA6 source
                    # from the matching physical position without editing data.
                    diagram = window.findChild(QQuickItem, 'mappingControllerDiagram')
                    assert diagram and diagram.isVisible()
                    for name, source in [('a',0),('right',13),('rm',21),('m1',16)]:
                        key = visual_child(diagram,'diagramKey_'+name)
                        assert key and key.property('enabled')
                        assert QMetaObject.invokeMethod(key,'clicked')
                        wait()
                        assert mapping_page.property('sourceIndex')==source
                        assert key.property('selected') and not bridge.mappingState['pending']
                    assert mapping_page.setProperty('sourceIndex',16);wait()
                    for tab in (1,2,3):
                        assert mapping_page.setProperty('tabIndex',tab);wait()
                        assert window.grabWindow().save(str(output/f'mapping-{language}-{tab}.png'))
                        if tab==1:
                            add=window.findChild(QQuickItem,'addMappingBindingButton')
                            assert add and add.property('enabled') and QMetaObject.invokeMethod(add,'clicked')
                            wait()
                            dialog=window.findChild(QObject,'mappingActionDialog')
                            assert dialog and dialog.property('visible')
                            assert dialog.setProperty('selectedWhen',5)
                            assert window.grabWindow().save(str(output/f'mapping-target-{language}.png'))
                            assert QMetaObject.invokeMethod(dialog,'accept');wait()
                            assert bridge.mappingState['pending'] and not transport.writes, (bridge.status, bridge.error, bridge.mappingState)
                            assert len(bridge.mappingData['layers'][0]['activators'][0]['bindings'])==3
                            bridge.resetMappingDraft();wait()
                        if tab==2:
                            selector=window.findChild(QQuickItem,'macroModeSelector')
                            assert selector and selector.setProperty('currentIndex',3)
                            assert QMetaObject.invokeMethod(selector,'activated',Q_ARG('int',3));wait()
                            dialog=window.findChild(QObject,'macroModeConversionDialog')
                            assert dialog and dialog.property('visible')
                            assert not bridge.mappingState['pending']
                            assert window.grabWindow().save(str(output/f'mapping-hold-{language}.png'))
                            assert QMetaObject.invokeMethod(dialog,'accept');wait()
                            assert bridge.mappingData['layers'][0]['macros'][0]['mode']==3,bridge.status
                            assert len(bridge.mappingData['layers'][0]['macros'][0]['steps'])==2 and bridge.mappingState['pending']
                            bridge.resetMappingDraft();wait()

                    assert mapping_page.setProperty('tabIndex',0);wait()
                if page == 0:
                    assert bridge.globalOptions['visible'] and not bridge.globalOptions['pending']
                    capture_global(f'global-{language}.png')
                if page == 5:
                    mode = window.findChild(QQuickItem, 'gpa6StickMode')
                    assert mode and not mode.property('advanced')
                    assert mode.setProperty('advanced', True)
                    wait()
                    assert window.grabWindow().save(str(output / f'advanced-{language}-5.png'))
                    assert mode.setProperty('advanced', False)
                    wait()
                if page == 1:
                    label = window.findChild(QQuickItem, 'quickBrightnessLabel')
                    slider = window.findChild(QQuickItem, 'quickBrightnessSlider')
                    assert label and slider
                    assert right(label) <= slider.mapToScene(QPointF(0, 0)).x() + 1, 'brightness overlap'
                elif page in (4, 5, 6, 7):
                    content = window.findChild(QQuickItem, {4:'TesterPage',5:'SticksPage',6:'TriggersPage',7:'VibrationPage'}[page] + 'Content')
                    assert content and right(content) <= window.width() - 12, 'page content clipped'
                    if page == 4:
                        sticks = window.findChild(QQuickItem, 'testerStickPanel')
                        motion = window.findChild(QQuickItem, 'testerMotionPanel')
                        diagram = window.findChild(QQuickItem, 'testerDiagramPanel')
                        assert sticks and motion and diagram
                        assert sticks.mapToScene(QPointF()).y() >= diagram.mapToScene(QPointF(0,diagram.height())).y() - 1
                        assert (motion.mapToScene(QPointF()).y() >= sticks.mapToScene(QPointF(0,sticks.height())).y() - 1 or right(sticks) <= motion.mapToScene(QPointF()).x()+1)
                        assert right(sticks) <= window.width() - 12 and right(motion) <= window.width() - 12
                        assert right(diagram) <= window.width() - 12
                        # Input is synthetic. No SDL open or controller I/O.
                        vector=window.findChild(QQuickItem,'testerControllerDiagram')
                        bridge._tester_buttons=['a','fn','m3','lt','rm']
                        bridge._tester_axes=[.8,-.4,0,.7,1,.25]
                        bridge.testerChanged.emit()
                        wait()
                        for name in ['a','fn','m3','lt','rm']:
                            key=visual_child(vector,'diagramKey_'+name)
                            assert key.property('downNow') and not key.property('enabled')
                        assert not visual_child(vector,'diagramKey_b').property('downNow')
                        assert visual_child(vector,'diagramKey_lt').property('travel') == 1
                        assert visual_child(vector,'diagramKey_ls').property('analogMoved')
                        assert window.grabWindow().save(str(output / f'active-schematic-{language}.png'))
                        raw=window.findChild(QQuickItem,'testerRawButtons')
                        toggle=window.findChild(QQuickItem,'testerRawButtonsToggle')
                        assert raw and not raw.isVisible() and toggle
                        assert QMetaObject.invokeMethod(toggle,'click')
                        wait();assert raw.isVisible()
                        assert QMetaObject.invokeMethod(toggle,'click')
                        wait();assert not raw.isVisible()
                        bridge._tester_buttons=[]
                        bridge._tester_axes=[0.0]*6
                        bridge.testerChanged.emit()
                        wait()
                        assert not visual_child(vector,'diagramKey_a').property('downNow')
                        assert not visual_child(vector,'diagramKey_ls').property('analogMoved')
        # Show explicit demo and idle for the same synthetic blue/cyan scene.
        bridge.setLanguage('ru')
        bridge.state.selected_kind = bridge.state.preview_kind = 'ltrx'
        bridge.draftChanged.emit()
        bridge._refresh_preview()
        assert QMetaObject.invokeMethod(window, 'navigate', Q_ARG('QVariant', 1))
        wait()
        assert all(int(color[1:3], 16) == 0 for color in bridge.previewColors)
        assert window.grabWindow().save(str(output / 'lighting-idle.png'))
        bridge.togglePreview()
        wait()
        assert bridge.previewPlaying and bridge.previewColors == ['#805f00'] * 10
        assert window.grabWindow().save(str(output / 'lighting-demo.png'))
        bridge.togglePreview()
        assert all(int(color[1:3], 16) == 0 for color in bridge.previewColors)
        window.setWidth(1280)
        window.setHeight(840)
        for language in ('ru', 'en'):
            bridge.setLanguage(language)
            assert QMetaObject.invokeMethod(window, 'navigate', Q_ARG('QVariant', 0))
            wait()
            capture_global(f'wide-global-{language}.png')
            assert QMetaObject.invokeMethod(window, 'navigate', Q_ARG('QVariant', 4))
            wait()
            sticks = window.findChild(QQuickItem, 'testerStickPanel')
            motion = window.findChild(QQuickItem, 'testerMotionPanel')
            diagram = window.findChild(QQuickItem,'testerDiagramPanel')
            assert 275 <= sticks.width() <= 380 and right(motion) <= window.width() - 12
            assert right(diagram) <= sticks.mapToScene(QPointF()).x()+2
            assert abs(sticks.mapToScene(QPointF()).y()-diagram.mapToScene(QPointF()).y())<2
            assert motion.mapToScene(QPointF()).y() >= sticks.mapToScene(QPointF(0,sticks.height())).y()-1
            assert diagram.width()<=760 and diagram.mapToScene(QPointF(0,diagram.height())).y() <= window.height()-24, 'wide diagram cut off'
            assert window.grabWindow().save(str(output / f'wide-{language}-4.png'))
            assert QMetaObject.invokeMethod(window, 'navigate', Q_ARG('QVariant', 7))
            wait()
            assert window.grabWindow().save(str(output / f'wide-{language}-7.png'))
            for page in (5, 6, 8):
                assert QMetaObject.invokeMethod(window, 'navigate', Q_ARG('QVariant', page))
                wait()
                assert window.grabWindow().save(str(output / f'wide-{language}-{page}.png'))
                if page == 8:
                    mapping_page=window.findChild(QQuickItem,'mappingPage')
                    assert mapping_page and mapping_page.isVisible()
                    for tab in (1,2,3):
                        assert mapping_page.setProperty('tabIndex',tab);wait()
                        assert window.grabWindow().save(str(output/f'wide-mapping-{language}-{tab}.png'))
                        if tab==2:
                            timeline=window.findChild(QQuickItem,'mappingTimelineCard')
                            flick=mapping_page.property('contentItem')
                            y=timeline.mapToScene(QPointF()).y()-88+flick.property('contentY')
                            assert flick.setProperty('contentY',min(max(0,y),max(0,flick.property('contentHeight')-flick.height())));wait()
                            assert window.grabWindow().save(str(output/f'wide-timeline-{language}.png'))
                            assert flick.setProperty('contentY',0);wait()

                    assert mapping_page.setProperty('tabIndex',0);wait()
                if page == 5:
                    mode = window.findChild(QQuickItem, 'gpa6StickMode')
                    assert mode and mode.setProperty('advanced', True)
                    wait()
                    assert window.grabWindow().save(str(output / f'wide-advanced-{language}-5.png'))
                    assert mode.setProperty('advanced', False)
                    wait()
        # Same synthetic endpoint, modeled legacy 7.1.5.4 UI only. No flash.
        # Inspect large desktop layout with the full real GPA6 fixture.
        window.setWidth(1920);window.setHeight(1080)
        for language in ('ru','en'):
            bridge.setLanguage(language)
            for view_page in (1,4,5,6,8):
                assert QMetaObject.invokeMethod(window,'navigate',Q_ARG('QVariant',view_page))
                wait()
                assert window.grabWindow().save(str(output/f'desktop-{language}-{view_page}.png'))
        window.setWidth(1280);window.setHeight(840)
        legacy = replace(snap, dialect='legacy', info={**snap.info, 'dialect':'legacy', 'firmware_value':0x7154,
                         'firmware':'7.1.5.4'}, probes={}, capabilities=None, lsta=None, state_token=None,global_raw=None)
        bridge._on_read_finished({'ok':True, 'snapshot':legacy})
        assert bridge.betaReadAvailable and not bridge.gpa6Input and not bridge.gpa6AxisState['writable']
        record = input_service.input_settings.Profile(legacy.config.device, legacy.config.profile, stick_profile().raw)
        bridge._input_profiles['sticks'] = record
        bridge._populate_input('sticks', record)
        bridge._populate_hardware(hardware_state())
        assert not bridge.globalOptions['visible'] and not bridge.mappingState['visible']
        for language in ('ru','en'):
            bridge.setLanguage(language)
            assert QMetaObject.invokeMethod(window, 'navigate', Q_ARG('QVariant', 5))
            wait()
            mode = window.findChild(QQuickItem, 'gpa6StickMode')
            assert mode and not mode.isVisible()
            assert window.grabWindow().save(str(output / f'legacy-{language}-5.png'))
            hardware = window.findChild(QQuickItem, 'legacyHardwareControls')
            scroll = window.findChild(QQuickItem, 'sticksScroll')
            assert hardware and hardware.isVisible() and scroll
            flick = scroll.property('contentItem')
            y = hardware.mapToScene(QPointF()).y() - 88 + flick.property('contentY')
            assert flick.setProperty('contentY', min(max(0,y), max(0,flick.property('contentHeight')-flick.height())))
            wait()
            assert window.grabWindow().save(str(output / f'legacy-hardware-{language}.png'))
        assert not transport.writes and not transport.saves and not transport.pulses and not transport.global_commands, 'synthetic write leaked into UI preview'
        window.close()
        # Destroy QML before its referenced context objects (no null bindings).
        shiboken6.delete(engine)
    print('GUI screenshots: RU/EN GPA6 mappings/macros/zones, globals and legacy hardware, sticks/triggers, testers/motors + explicit idle/demo; zero writes.')
    return 0


if __name__ == '__main__':
    sys.exit(main(interactive=True) if '--interactive' in sys.argv else main(sys.argv[1]))
