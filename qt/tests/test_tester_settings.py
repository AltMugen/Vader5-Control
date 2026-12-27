"""Offline tests for the SDL tester and analog/hardware/motor settings bridge."""
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest import mock

QT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QT_DIR))

try:
    from PySide6.QtCore import QCoreApplication
except ImportError:  # pragma: no cover
    try:
        from PyQt6.QtCore import QCoreApplication
    except ImportError:
        QCoreApplication = None

from vader5qt import bridge as bridge_module, compat, input_service, model

input_settings = compat.input_settings
hardware_settings = compat.hardware_settings
motors = compat.motors
protocol = compat.protocol


def stick_profile():
    raw = bytearray(840)
    raw[:2] = b'\x02\x03'
    raw[109:123] = bytes([0, 5, 63, 63, 127, 127, 127] * 2)
    raw[123:137] = bytes([0, 0, 0, 0, 255, 255, 255] * 2)
    raw[790:814] = bytes([0, 45, 58, 71, 84, 97, 110, 123, 137, 150, 0, 0] * 2)
    raw[145:183] = bytes(range(38))
    return input_settings.Profile('receiver', 1, bytes(raw))


def hardware_state(flags=0x79, sleep=15):
    raw = bytearray(32)
    raw[:3] = b'\x5a\xa5\x03'
    raw[5] = 0x79
    raw[6] = flags
    raw[9] = sleep
    return hardware_settings.State('receiver', bytes(raw))


def motor_profile():
    raw = bytearray(840)
    raw[:2] = b'\x02\x03'
    raw[145] = 0
    raw[154] = 1
    raw[149] = 60
    raw[153] = 50
    raw[160] = 20
    raw[174] = 30
    raw[155:160] = bytes((1, 0, 255, 1, 1))
    raw[169:174] = bytes((2, 0, 255, 1, 1))
    return motors.Settings('receiver', 1, bytes(raw))


class FakeReader:
    def __init__(self):
        self.samples = []
        self.started = 0
        self.closed = 0
        self.waiting = False
        self.pad = None

    def start(self, bluetooth=None, wait=True):
        self.started += 1
        self.waiting = True
        self.pad = object()

    def poll(self):
        if self.samples:
            return self.samples.pop(0)
        return None

    def close(self):
        self.closed += 1
        self.waiting = False
        self.pad = None


@unittest.skipIf(QCoreApplication is None, 'Qt binding unavailable')
class TesterSettingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.prefs = Path(self.temp.name) / 'preferences.json'
        self.backups = Path(self.temp.name) / 'backups'
        self.reader = FakeReader()
        self.bridge = bridge_module.Bridge(
            prefs_path=self.prefs, backup_dir=self.backups, reader=self.reader)
        self.addCleanup(self.bridge.shutdown)

    def wait_idle(self, timeout=5.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.app.processEvents()
            if not self.bridge.busy:
                return True
            time.sleep(0.01)
        self.app.processEvents()
        return not self.bridge.busy

    def test_tester_is_explicit_polled_and_stops_on_leave_or_pad_job(self):
        self.assertEqual(self.reader.started, 0)
        self.assertFalse(self.bridge.testerRunning)
        self.bridge.setPage(4)
        self.bridge.toggleTester()
        self.assertEqual(self.reader.started, 1)
        self.assertTrue(self.bridge.testerRunning)
        self.reader.samples.append({
            'motion': {'gyro': (0.1, -0.2, 0.3), 'accel': (1.0, 2.0, 3.0)},
            'pressed': {'a', 'lt', 'fn'},
            'axes': (0.5, -0.25, 0.0, 0.75, 1.0, 0.2),
            'battery': 80,
            'firmware': '7.1.5.4',
        })
        self.bridge.pollTester()
        self.assertEqual(self.bridge.testerButtons, ['a', 'fn', 'lt'])
        self.assertEqual(self.bridge.testerAxes, [0.5, -0.25, 0.0, 0.75, 1.0, 0.2])
        self.assertEqual(self.bridge.testerTriggers, [100.0, 20.0])
        self.assertEqual(self.bridge.testerGyro, [0.1, -0.2, 0.3])
        self.assertEqual(self.bridge.testerAccel, [1.0, 2.0, 3.0])
        self.assertEqual(self.bridge.testerBattery, '80%')
        self.assertEqual(self.bridge.testerFirmware, '7.1.5.4')
        self.assertIn('LT 100%', self.bridge.testerAxisSummary)

        # Leaving the tester page stops SDL immediately.
        self.bridge.setPage(0)
        self.assertFalse(self.bridge.testerRunning)
        self.assertEqual(self.reader.closed, 1)
        self.assertEqual(self.bridge.testerAxes, [0.0] * 6)

        # A device read also stops an active tester before touching the pad.
        self.bridge.setPage(4)
        self.bridge.startTester()
        profile = stick_profile()
        with mock.patch.object(input_service, 'read_input', return_value=profile):
            self.bridge.readInput('trigger_curves')
            self.assertEqual(self.reader.closed, 2)
            self.assertTrue(self.wait_idle())
        self.assertFalse(self.bridge.testerRunning)
        self.assertTrue(self.bridge.triggersReady)

    def test_tester_only_notifies_changed_groups_without_filtering_input(self):
        events = []
        for name in ('Buttons', 'Axes', 'Motion', 'Meta'):
            getattr(self.bridge, f'tester{name}Changed').connect(lambda n=name: events.append(n))
        self.bridge.setPage(4)
        self.bridge.startTester()
        self.assertEqual(self.bridge._tester_timer.interval(), 20)
        events.clear()
        neutral = {'axes': [0.0] * 6, 'pressed': [], 'motion': {}, 'battery': 80, 'firmware': '7.2.2.8'}
        def sample(value):
            self.reader.samples.append(value)
            self.bridge.pollTester()
        sample(neutral)
        self.assertCountEqual(events, ('Axes', 'Buttons', 'Meta'))
        self.assertIn('LT 0%', self.bridge.testerAxisSummary)
        events.clear()
        sample(neutral)
        self.assertEqual(events, [])
        # Preserve tiny raw analog changes; no new rounding/deadband.
        axes = [0.00001, 0, 0, 0, 0, 0]
        sample({**neutral, 'axes': axes})
        self.assertEqual(events, ['Axes'])
        self.assertEqual(self.bridge.testerAxes[0], axes[0])
        events.clear()
        sample({**neutral, 'axes': axes, 'pressed': {'fn', 'a'}})
        self.assertEqual(events, ['Buttons'])
        self.assertEqual(self.bridge.testerButtons, ['a', 'fn'])
        events.clear()
        sample({**neutral, 'axes': axes, 'pressed': {'fn', 'a'}, 'motion': {'gyro': (0.00001, 2, 3)}})
        self.assertEqual(events, ['Motion'])
        self.assertEqual(self.bridge.testerGyro, [0.00001, 2, 3])
        self.assertFalse(self.bridge.testerHasAccel)
        events.clear()
        self.bridge.setLanguage('en')
        self.assertCountEqual(events, ('Buttons', 'Axes', 'Motion', 'Meta'))
        events.clear()
        self.bridge.stopTester()
        self.assertCountEqual(events, ('Buttons', 'Axes', 'Motion', 'Meta'))
        self.assertEqual(self.bridge.testerButtons, [])
        self.assertFalse(self.bridge.testerRunning)

    def test_tester_copies_mutable_sample_containers_between_polls(self):
        self.bridge.setPage(4)
        self.bridge.startTester()
        sample = {'axes': [0.0] * 6, 'pressed': {'a'},
                  'motion': {'gyro': [1.0, 2.0, 3.0], 'accel': [4.0, 5.0, 6.0]},
                  'battery': 80, 'firmware': '7.2.2.8'}
        self.reader.samples.append(sample)
        self.bridge.pollTester()
        events = []
        for name in ('Buttons', 'Axes', 'Motion', 'Meta'):
            getattr(self.bridge, f'tester{name}Changed').connect(lambda n=name: events.append(n))
        # The reader may reuse and mutate its own containers. The bridge's
        # previous snapshot must remain independent until next poll.
        sample['axes'][0] = 0.00001
        sample['pressed'].clear()
        sample['motion']['gyro'][1] = 0.00001
        sample['motion']['accel'][2] = 0.00001
        self.assertEqual(self.bridge.testerAxes[0], 0.0)
        self.assertEqual(self.bridge.testerButtons, ['a'])
        self.assertEqual(self.bridge.testerGyro, [1.0, 2.0, 3.0])
        self.assertEqual(self.bridge.testerAccel, [4.0, 5.0, 6.0])
        self.reader.samples.append(sample)
        self.bridge.pollTester()
        self.assertCountEqual(events, ('Buttons', 'Axes', 'Motion'))
        self.assertEqual(self.bridge.testerAxes[0], 0.00001)
        self.assertEqual(self.bridge.testerButtons, [])
        self.assertEqual(self.bridge.testerGyro[1], 0.00001)
        self.assertEqual(self.bridge.testerAccel[2], 0.00001)

    def test_tester_disconnect_and_restart_clear_last_sample(self):
        events = []
        for name in ('Buttons', 'Axes', 'Motion', 'Meta'):
            getattr(self.bridge, f'tester{name}Changed').connect(lambda n=name: events.append(n))
        self.bridge.setPage(4)
        self.bridge.startTester()
        sample = {'axes': [.4, .5, .6, .7, .8, .9], 'pressed': {'a', 'fn'},
                  'motion': {'gyro': (1, 2, 3), 'accel': (4, 5, 6)}, 'battery': 80, 'firmware': '7.2.2.8'}
        with mock.patch.object(self.reader, 'poll', return_value=sample) as poll:
            self.bridge.pollTester()
            self.bridge.pollTester()
            self.assertEqual(poll.call_count, 2)
        self.assertTrue(self.bridge.testerHasGyro and self.bridge.testerHasAccel)
        events.clear()
        with mock.patch.object(self.reader, 'poll', return_value={**sample, 'battery': 79}):
            self.bridge.pollTester()
        self.assertEqual(events, ['Meta'])
        self.assertEqual(self.bridge.testerBattery, '79%')
        events.clear()
        with mock.patch.object(self.reader, 'poll', return_value={**sample, 'battery': 79, 'pressed': set()}):
            self.bridge.pollTester()
        self.assertEqual(events, ['Buttons'])
        self.assertEqual(self.bridge.testerButtons, [])
        self.reader.pad = None
        self.reader.waiting = False
        events.clear()
        self.bridge.pollTester()
        self.assertCountEqual(events, ('Buttons', 'Axes', 'Motion', 'Meta'))
        self.assertFalse(self.bridge.testerRunning)
        self.assertEqual(self.bridge.testerAxes, [0.0] * 6)
        self.assertFalse(self.bridge.testerHasGyro or self.bridge.testerHasAccel)
        self.assertEqual(self.bridge.testerBattery, '')
        self.assertEqual(self.bridge.testerFirmware, '')
        self.bridge.startTester()
        self.assertTrue(self.bridge.testerConnecting)
        self.assertEqual(self.bridge.testerAxes, [0.0] * 6)
        events.clear()
        self.reader.samples.append({'axes': [0.0] * 6, 'pressed': [], 'motion': {}})
        self.bridge.pollTester()
        self.assertCountEqual(events, ('Buttons', 'Axes', 'Meta'))
        self.assertFalse(self.bridge.testerConnecting)
        self.assertIn('LT 0%', self.bridge.testerAxisSummary)

    def test_hidden_lighting_preview_pauses_timer_and_resumes(self):
        self.bridge.setPage(1)
        self.bridge.togglePreview()
        self.assertTrue(self.bridge.previewPlaying)
        self.assertTrue(self.bridge._preview_timer.isActive())
        self.assertEqual(self.bridge._preview_timer.interval(), 50)
        start = self.bridge._preview_start
        self.bridge.setPage(4)
        self.assertFalse(self.bridge._preview_timer.isActive())
        self.assertTrue(self.bridge.previewPlaying)
        with mock.patch.object(self.bridge, '_refresh_preview') as refresh:
            self.bridge._on_preview_tick()
            refresh.assert_not_called()
            self.bridge.setPage(1)
            refresh.assert_called_once()
        self.assertEqual(self.bridge._preview_start, start)
        self.assertTrue(self.bridge._preview_timer.isActive())
        self.bridge.togglePreview()
        self.assertFalse(self.bridge._preview_timer.isActive())

    def test_experimental_preference_preserves_other_keys(self):
        self.prefs.write_text(json.dumps({'lang': 'ru', 'custom': 7}), encoding='utf-8')
        bridge = bridge_module.Bridge(prefs_path=self.prefs, reader=FakeReader())
        self.assertFalse(bridge.experimental)
        bridge.setExperimental(True)
        data = json.loads(self.prefs.read_text(encoding='utf-8'))
        self.assertEqual(data, {'lang': 'ru', 'custom': 7, 'experimental': True})
        reloaded = bridge_module.Bridge(prefs_path=self.prefs, reader=FakeReader())
        self.assertTrue(reloaded.experimental)
        reloaded.setExperimental(False)
        data = json.loads(self.prefs.read_text(encoding='utf-8'))
        self.assertEqual(data['lang'], 'ru')

    @mock.patch.object(input_service.backend,'WINDOWS',True)
    def test_windows_legacy_stick_edit_applies_only_stick_offsets(self):
        profile=stick_profile()
        with mock.patch.object(input_service,'read_input',return_value=profile):
            self.bridge.readInput('sticks');self.assertTrue(self.wait_idle())
        self.assertTrue(self.bridge.sticksEditable)
        self.assertTrue(self.bridge.setStickTemplate(0,25,75,1.0))
        with mock.patch.object(input_service,'apply_input',side_effect=lambda before,after,directory,allowed:after) as apply:
            self.bridge.applySticks();self.assertTrue(self.wait_idle())
        apply.assert_called_once();before,after,_,allowed=apply.call_args.args
        self.assertEqual(allowed,input_settings.STICK_OFFSETS)
        self.assertTrue(all(a==b or i in allowed for i,(a,b) in enumerate(zip(before.raw,after.raw))))

    @mock.patch.object(input_service.backend,'WINDOWS',False)
    def test_sticks_are_read_only_on_linux_and_triggers_apply_and_restore(self):
        profile = stick_profile()
        with mock.patch.object(input_service, 'read_input', return_value=profile):
            self.bridge.readInput('sticks')
            self.assertTrue(self.wait_idle())
        self.assertTrue(self.bridge.sticksReady)
        self.assertFalse(self.bridge.sticksEditable)
        self.assertEqual(self.bridge.sticksDraft['left']['points'][0], -5)
        self.assertEqual(self.bridge.sticksDraft['right']['center'], 5)
        self.assertTrue(self.bridge.setStickTemplate(0, 25, 75, 1.0))
        self.assertEqual(self.bridge.sticksDraft['left']['points'][4], 50)
        # Read-only on Linux: apply is ignored.
        with mock.patch.object(input_service, 'apply_input') as apply_input:
            self.bridge.applySticks()
            apply_input.assert_not_called()
            self.assertFalse(self.bridge.busy)

        with mock.patch.object(input_service, 'read_input', return_value=profile):
            self.bridge.readInput('trigger_curves')
            self.assertTrue(self.wait_idle())
        self.assertTrue(self.bridge.triggersEditable)
        self.assertEqual(self.bridge.triggersDraft['left']['fields'],
                         [0, 0, 0, 255, 255, 255])
        self.assertTrue(self.bridge.setTriggerTemplate(0, 20, 80))
        self.assertEqual(self.bridge.triggersDraft['left']['fields'],
                         [0, 51, 0, 204, 255, 255])
        self.bridge.setTriggerField(0, 0, 7)
        self.assertEqual(self.bridge.triggersDraft['left']['fields'][0], 7)

        captured = {}

        def fake_apply(before, after, directory, allowed):
            captured['before'] = before
            captured['after'] = after
            captured['allowed'] = allowed
            return after

        with mock.patch.object(input_service, 'apply_input', side_effect=fake_apply):
            self.bridge.applyTriggers()
            self.assertTrue(self.wait_idle())
        after = captured['after']
        self.assertEqual(captured['allowed'], input_settings.TRIGGER_OFFSETS)
        self.assertEqual(after.raw[123], 3)
        self.assertEqual(tuple(after.raw[124:130]), (7, 51, 0, 204, 255, 255))
        self.assertTrue(all(
            a == b or i in input_settings.TRIGGER_OFFSETS
            for i, (a, b) in enumerate(zip(profile.raw, after.raw))))

        # Restore reads the current profile and returns only trigger bytes.
        current = input_settings.Profile(
            'receiver', 1, bytes(after.raw[:123]) + bytes(range(14)) + bytes(after.raw[137:]))
        captured.clear()

        def fake_restore(before, target, directory, allowed):
            captured['target'] = target
            captured['allowed'] = allowed
            return target

        with mock.patch.object(input_service, 'read_input', return_value=current), \
                mock.patch.object(input_service, 'apply_input', side_effect=fake_restore):
            self.bridge.restoreTriggers()
            self.assertTrue(self.wait_idle())
        target = captured['target']
        self.assertEqual(captured['allowed'], input_settings.TRIGGER_OFFSETS)
        self.assertEqual(target.raw[123:137], profile.raw[123:137])
        self.assertEqual(target.raw[137:], current.raw[137:])
        self.assertEqual(self.bridge.triggersStatus,
                         'Исходные настройки возвращены и проверены обратным чтением.')

    def test_hardware_flags_sleep_and_apply(self):
        state = hardware_state()
        with mock.patch.object(input_service, 'read_hardware', return_value=state):
            self.bridge.readHardware()
            self.assertTrue(self.wait_idle())
        self.assertTrue(self.bridge.hardwareAvailable)
        self.assertEqual(self.bridge.hardwareSleep, 15)
        flags = {row['key']: row for row in self.bridge.hardwareFlags}
        self.assertTrue(flags['debounce']['supported'])
        self.assertTrue(flags['debounce']['checked'])
        self.bridge.setHardwareFlag('debounce', False)
        self.bridge.setHardwareSleep(0)
        self.bridge.setHardwareSleepEdit(True)
        captured = {}

        def fake_apply(before, applied_flags, sleep, directory):
            captured.update(before=before, flags=applied_flags, sleep=sleep)
            return state

        with mock.patch.object(input_service, 'apply_hardware', side_effect=fake_apply):
            self.bridge.applyHardware()
            self.assertTrue(self.wait_idle())
        self.assertEqual(captured['flags']['debounce'], False)
        self.assertEqual(captured['sleep'], 0)
        self.assertEqual(self.bridge.hardwareStatus,
                         'Применено и проверено обратным чтением.')

    def test_motor_settings_link_apply_and_test_pulses(self):
        settings = motor_profile()
        with mock.patch.object(input_service, 'read_motors', return_value=settings):
            self.bridge.readMotors()
            self.assertTrue(self.wait_idle())
        self.assertTrue(self.bridge.motorReady)
        self.assertEqual(self.bridge.motorGains, [60, 50, 20, 30])
        self.assertEqual(self.bridge.motorTriggers[0]['source'], 1)
        self.bridge.setMotorGain(0, 42)
        self.bridge.linkTriggerEffects()
        self.assertEqual(self.bridge.motorEnabled, [True, True])
        self.assertEqual(self.bridge.motorTriggers[0]['source'], 1)
        self.assertEqual(self.bridge.motorTriggers[1]['source'], 2)
        self.assertEqual(self.bridge.motorTriggers[0]['fields'], [0, 255, 1, 1])
        captured = {}

        def fake_apply(before, after, directory):
            captured['after'] = after
            return after

        with mock.patch.object(input_service, 'apply_motors', side_effect=fake_apply):
            self.bridge.applyMotors()
            self.assertTrue(self.wait_idle())
        after = captured['after']
        self.assertEqual(after.gains, (42, 50, 20, 30))
        self.assertEqual(after.enabled, (True, True))
        self.assertEqual(after.trigger_settings[0][:5], (1, 0, 255, 1, 1))

        self.bridge.setRumbleLevel(0, 100)
        self.bridge.setRumbleLevel(1, 50)
        self.bridge.setRumbleLevel(2, 20)
        self.bridge.setRumbleLevel(3, 10)
        with mock.patch.object(input_service, 'rumble') as rumble:
            self.bridge.testGripMotors()
            self.assertTrue(self.wait_idle())
            rumble.assert_called_once_with(255, 127)
        with mock.patch.object(input_service, 'test_motors') as test_motors, \
                mock.patch.object(input_service.backend, 'active', return_value=False), \
                mock.patch.object(input_service.backend, 'steam_running', return_value=False):
            self.bridge.testAllMotors()
            self.assertTrue(self.wait_idle())
            test_motors.assert_called_once_with(255, 127, 51, 26)
        with mock.patch.object(input_service.backend, 'active', return_value=True), \
                mock.patch.object(input_service.backend, 'steam_running', return_value=False):
            self.bridge.testAllMotors()
        self.assertIn('донгл', self.bridge.error)


class NewQmlContractTests(unittest.TestCase):
    def test_main_keeps_old_tab_indices_and_adds_new_tabs_and_pages(self):
        text = (QT_DIR / 'qml' / 'Main.qml').read_text(encoding='utf-8')
        for needle in (
            'OverviewPage { theme: root }',
            'LightingPage { theme: root; onOpenOverview: stack.currentIndex = 0 }',
            'FirmwarePage { firmware: firmwareController; theme: root }',
            'AboutPage {',
            'SettingsPage {',
            '"page": 9',
            'onExperimentalToggled',
            'TesterPage { theme: root }',
            'SticksPage { theme: root }',
            'TriggersPage { theme: root }',
            'VibrationPage { theme: root }',
            '"page": 2', '"page": 3', '"page": 4', '"page": 5', '"page": 6', '"page": 7',
            'onCurrentIndexChanged: bridge.setPage(currentIndex)',
            'bridge.setExperimental(checked)',
            'bridge.requestClose(firmwareController.externalPending)',
        ):
            self.assertIn(needle, text)
        stack = text[text.index('StackLayout {'):]
        self.assertLess(stack.index('FirmwarePage'), stack.index('AboutPage'))
        self.assertLess(stack.index('AboutPage'), stack.index('TesterPage'))

    def test_new_pages_use_explicit_bridge_actions_and_no_qml_timers(self):
        tester = (QT_DIR / 'qml' / 'TesterPage.qml').read_text(encoding='utf-8')
        sticks = (QT_DIR / 'qml' / 'SticksPage.qml').read_text(encoding='utf-8')
        triggers = (QT_DIR / 'qml' / 'TriggersPage.qml').read_text(encoding='utf-8')
        vibration = (QT_DIR / 'qml' / 'VibrationPage.qml').read_text(encoding='utf-8')
        self.assertIn('bridge.toggleTester()', tester)
        self.assertIn('bridge.reconnectTester()', tester)
        self.assertIn('bridge.testerGyro', tester)
        self.assertIn('bridge.testerAccel', tester)
        self.assertIn('bridge.testerTriggers', tester)
        self.assertIn('bridge.readSticks()', sticks)
        self.assertIn('bridge.readHardware()', sticks)
        self.assertIn('bridge.applyHardware()', sticks)
        self.assertIn('bridge.readTriggers()', triggers)
        self.assertIn('bridge.setTriggerTemplate(', triggers)
        self.assertIn('bridge.applyTriggers()', triggers)
        self.assertIn('bridge.readMotors()', vibration)
        self.assertIn('bridge.linkTriggerEffects()', vibration)
        self.assertIn('bridge.testAllMotors()', vibration)
        for text in (tester, sticks, triggers, vibration):
            self.assertNotIn('Component.onCompleted', text)
            self.assertNotIn('Timer {', text)


if __name__ == '__main__':
    unittest.main()
