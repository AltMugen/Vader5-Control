"""Regression tests: synthetic HID only, no physical controllers or flashers."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vader5qt import model, service, firmware, terminal_worker
import synthetic


def snapshot(transport, endpoint='receiver'):
    def factory(device=None):
        session = synthetic.make_session(transport)
        session.device = endpoint
        return session
    return service.read_device_snapshot(receiver_factory=factory)


class ProfileScopeTests(unittest.TestCase):
    def test_dirty_draft_does_not_transfer_to_different_profile(self):
        transport = synthetic.FakeGpa6Transport(slot=0)
        state = model.AppState()
        state.apply_snapshot(snapshot(transport))
        state.set_color(0, '#112233')
        transport.slot = 1
        state.apply_snapshot(snapshot(transport))
        self.assertEqual(state.draft.colors, ('#123456',))
        self.assertFalse(state.can_apply_for('standard'))
        self.assertEqual(state.previous_draft_label(), '1')
        with self.assertRaises(model.UserError):
            state.restore_original_preset1()
        state.copy_previous_profile_draft()
        self.assertEqual(state.draft.colors, ('#112233',))
        self.assertEqual(state.build_target().profile, 1)
        transport.slot = 0
        state.apply_snapshot(snapshot(transport))
        self.assertEqual(state.draft.colors, ('#112233',))
        self.assertEqual(state.build_target().profile, 0)
        self.assertEqual(transport.writes, [])

    def test_dirty_draft_and_original_are_device_scoped(self):
        transport = synthetic.FakeGpa6Transport()
        state = model.AppState()
        state.apply_snapshot(snapshot(transport, 'first-device'))
        state.set_color(0, '#abcdef')
        state.apply_snapshot(snapshot(transport, 'second-device'))
        self.assertFalse(state.can_apply_for('standard'))
        self.assertEqual(state.previous_draft_label(), '')
        self.assertEqual(state.original_preset1_snapshot().config.device, 'second-device')
        with self.assertRaises(model.UserError):
            state.copy_previous_profile_draft()
        state.apply_snapshot(snapshot(transport, 'first-device'))
        self.assertEqual(state.draft.colors, ('#abcdef',))

    def test_invalidated_snapshot_cannot_build_or_apply(self):
        state = model.AppState()
        state.apply_snapshot(snapshot(synthetic.FakeGpa6Transport()))
        state.set_brightness(44)
        state.invalidate_snapshot()
        self.assertFalse(state.can_apply_selected())
        with self.assertRaises(model.UserError):
            state.build_target()
        self.assertIsNotNone(state.snapshot)
        self.assertTrue(state.draft_dirty)

    def test_preflight_refuses_stale_active_slot_before_any_write(self):
        transport = synthetic.FakeGpa6Transport(slot=0)
        state = model.AppState()
        state.apply_snapshot(snapshot(transport))
        state.set_brightness(33)
        target = state.build_target()
        transport.slot = 1
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(service.lighting.LightingError):
                service.apply_target(state.snapshot, target, root,
                                     synthetic.session_factory(transport), with_snapshot=True)
        self.assertEqual(transport.writes, [])
        self.assertEqual(transport.saves, [])

    def test_snapshot_rejects_profile_switch_between_reads(self):
        transport = synthetic.FakeGpa6Transport(slot=0)
        receiver = synthetic.make_session(transport)
        read = receiver.read
        def switched():
            result = read()
            transport.slot = 1
            return result
        receiver.read = switched
        with self.assertRaises(service.lighting.LightingError):
            service.collect_snapshot(receiver)
        self.assertEqual(transport.writes, [])


class _SavingTransport(synthetic.FakeGpa6Transport):
    def __init__(self, *, error=False):
        super().__init__(blocks=synthetic.make_blocks(lsta=synthetic.lsta_bytes(owner=0, flags=2)))
        self.save_error = error

    def _handle(self, command, payload):
        super()._handle(command, payload)
        if command == 0xa7:
            self.blocks[11] = synthetic.lsta_bytes(owner=1, dirty=int(self.save_error),
                                                   flags=3 if self.save_error else 2)


class PersistenceTests(unittest.TestCase):
    def test_lsta_is_reread_and_owner_verified(self):
        transport = _SavingTransport()
        snap = snapshot(transport)
        state = model.AppState()
        state.apply_snapshot(snap)
        state.select_mode('ours_tilt_neon')
        target = state.build_target_for('ltc')
        with tempfile.TemporaryDirectory() as root:
            result = service.apply_target(snap, target, root,
                synthetic.session_factory(transport), with_snapshot=True)
        self.assertTrue(result.persistence_verified)
        self.assertEqual(result.snapshot.lsta.owner, 1)
        self.assertEqual(result.records, target)
        self.assertEqual(len(transport.saves), 1)

    def test_dirty_or_save_error_is_not_success(self):
        transport = _SavingTransport(error=True)
        snap = snapshot(transport)
        state = model.AppState()
        state.apply_snapshot(snap)
        state.select_mode('ours_tilt_neon')
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(service.lighting.LightingError):
                service.apply_target(snap, state.build_target_for('ltc'), root,
                                     synthetic.session_factory(transport), with_snapshot=True)
        self.assertEqual(len(transport.saves), 1)

    def test_old_firmware_ram_verification_is_not_persistence_claim(self):
        transport = synthetic.FakeGpa6Transport()
        snap = snapshot(transport)
        state = model.AppState()
        state.apply_snapshot(snap)
        state.set_brightness(44)
        with tempfile.TemporaryDirectory() as root:
            result = service.apply_target(snap, state.build_target(), root,
                                          synthetic.session_factory(transport), with_snapshot=True)
        self.assertFalse(result.persistence_verified)


class TerminalSafetyTests(unittest.TestCase):
    def setUp(self):
        try:
            from PySide6.QtCore import QCoreApplication
            from vader5qt.bridge import Bridge
        except ImportError:
            self.skipTest('PySide6 unavailable')
        self.app = QCoreApplication.instance() or QCoreApplication([])
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        self.bridge = Bridge(prefs_path=self.path / 'prefs.json')
        self.controller = firmware.FirmwareController(terminal_state_dir=self.path / 'active')
        self.addCleanup(self.controller._external_timer.stop)
        self.controller.bind_bridge(self.bridge)

    def test_busy_rejects_concurrent_and_close_during_write(self):
        self.bridge._busy = True
        self.bridge.statusChanged.emit()
        self.assertTrue(self.controller.busy)
        with self.assertRaises(firmware.FirmwareError):
            self.controller._launch_external(('not-executed',), True, 0)
        self.assertFalse(self.bridge.requestClose(False))
        self.bridge._busy = False
        self.bridge._on_read_finished({'ok': True, 'snapshot': snapshot(synthetic.FakeGpa6Transport())})
        self.bridge.state.set_brightness(33)
        with mock.patch.object(firmware, '_spawn_detached') as spawn:
            self.controller._launch_external((sys.executable, '-c', 'print("safe progress output")'), True, 0)
        self.assertTrue(self.controller.externalPending)
        self.assertTrue(self.bridge.busy)
        self.assertFalse(self.bridge.snapshotFresh)
        self.assertFalse(self.bridge.canApplyStandard)
        with mock.patch.object(self.bridge.reader, 'start') as start:
            self.bridge.startTester()
            start.assert_not_called()
        # Emulator return alone and wrong token do not unblock operations.
        self.controller._poll_external()
        self.assertTrue(self.bridge.busy)
        marker = self.path / 'active' / 'done.json'
        marker.write_text(json.dumps({'token': 'wrong', 'exit_code': 0}))
        self.controller._poll_external()
        self.assertTrue(self.bridge.busy)
        marker.unlink()
        # Real worker execution of a harmless subprocess demonstrates the marker.
        argv, _ = spawn.call_args.args
        self.assertEqual(terminal_worker.main(list(argv[3:])), 0)
        self.controller._poll_external()
        self.assertIn('safe progress output',self.controller.lastOutput)
        self.assertFalse(self.bridge.busy)
        self.assertFalse(self.bridge.snapshotFresh)

    def test_native_terminal_signal_requires_matching_completion_marker(self):
        from vader5qt import native_flasher as native
        event=[];self.controller.nativeTerminalFinished.connect(lambda chip,code:event.append((chip,code)))
        identity=native.Identity('port','rf','7.2.2.8','3.6.0.5','1.0.4.8','crc')
        self.controller._native_files['main']=native.FirmwareFile('main','file','file','digest',20,identity.main,'12345678','current')
        self.controller._native_pending_flash=('main','digest',identity)

        with mock.patch.object(firmware,'_spawn_detached'):
            self.controller._launch_external(('not-executed',), True, 0)
        self.controller._poll_external();self.assertEqual(event,[])
        marker=self.controller._active_marker();done=self.path/'active'/'done.json'
        done.write_text(json.dumps({'token':'wrong','exit_code':0}));self.controller._poll_external();self.assertEqual(event,[])
        (done.parent/'output.log').write_text('Main image written and verified in the spare slot. Waiting for the restart...\nController returned with Main 7.2.2.8 (was 7.2.2.8).')
        done.write_text(json.dumps({'token':marker['token'],'exit_code':0}));self.controller._poll_external()
        self.assertEqual(event,[('main',0)]);self.assertEqual(self.controller._native_postflight,('main','digest',identity))
        self.assertFalse(self.controller.nativePlan['canFlash'])

    def test_launch_failure_clears_only_its_own_lock(self):
        with mock.patch.object(firmware, '_spawn_detached', side_effect=OSError('fake failure')):
            with self.assertRaises(OSError):
                self.controller._launch_external(('not-executed',), True, 0)
        self.assertFalse(self.controller.externalPending)
        self.assertFalse(self.bridge.busy)
        self.assertFalse((self.path / 'active').exists())

    def test_missing_completion_requires_proven_restart(self):
        with mock.patch.object(self.controller, '_boot_id', return_value='boot-a'), mock.patch.object(firmware, '_spawn_detached'):
            self.controller._launch_external(('not-executed',), True, 0)
            self.assertFalse(self.controller.recoveryAvailable)
            self.controller.recoverAfterRestart()
            self.assertTrue(self.bridge.busy)
        with mock.patch.object(self.controller, '_boot_id', return_value='boot-b'):
            self.assertTrue(self.controller.recoveryAvailable)
            self.controller.recoverAfterRestart()
        self.assertFalse(self.bridge.busy)
        self.assertFalse(self.bridge.snapshotFresh)
        self.assertFalse(self.controller.preflightValid)

    def test_failed_read_keeps_historical_but_disables_apply(self):
        self.bridge._on_read_finished({'ok': True, 'snapshot': snapshot(synthetic.FakeGpa6Transport())})
        self.bridge.state.set_brightness(33)
        self.assertTrue(self.bridge.canApplyStandard)
        self.bridge._on_read_finished({'ok': False, 'error': 'synthetic failure'})
        self.assertTrue(self.bridge.hasSnapshot)
        self.assertFalse(self.bridge.snapshotFresh)
        self.assertFalse(self.bridge.canApplySelected)
        self.assertFalse(self.bridge.betaReadAvailable)
