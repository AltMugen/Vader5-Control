"""Synthetic XMUL/haptic profile fixtures. No hardware access or private profile."""
from dataclasses import replace
from pathlib import Path
import json
import time
from contextlib import nullcontext
import struct
import tempfile
import unittest
from unittest import mock
import synthetic
from test_gpa6_input import fixture, envelope
from vader5qt import gpa6_vibration as vibration, service, compat
from vader5qt.gpa6_input import parse_xmul, edit_feedback


def feedback_fixture():
    # Four invented 12-byte curves: flags, start/end X/Y, count, 2 points,
    # reserved bytes. Unknown records, even high flag bits, stay unchanged.
    values = bytes([0xA0, 0, 16, 255, 200, 2, 60, 90, 180, 160, 0xD5, 0xB6])
    empty = bytes([0, 0, 0, 255, 0, 0, 11, 12, 13, 14, 15, 16])
    return fixture(bytes([6, 12]) + values + bytes([7, 12]) + empty +
                   bytes([8, 12]) + bytes([0x81]) + values[1:] +
                   bytes([9, 12]) + bytes([0x81]) + values[1:])


def haptic_fixture():
    result = bytearray(64)
    result[0] = result[32] = 2
    result[1] = result[12] = 2
    result[23] = result[25] = 1
    return bytes(result)


class FeedbackTransport(synthetic.FakeGpa6Transport):
    """A1 uses the active v10 mapping envelope CRC, like firmware cache_header."""
    def __init__(self):
        blocks = synthetic.make_blocks(lsta=synthetic.lsta_bytes(owner=1, flags=2))
        blocks[5] = feedback_fixture()
        blocks[6] = haptic_fixture()
        super().__init__(blocks)
        self.pulses = []
        self.deny_access = False
        self.bad_readback = False
        self.bad_save = False
        self.switch_before_commit = False
        self.switch_at_commit = False

    def _handle(self, command, payload):
        if self.switch_at_commit and command == 0xa4 and payload[:1] == b'\x02':
            self.slot = 1
        if command == 0xa1:
            if self.switch_before_commit and self.stage is not None:
                self.slot = 1
            checksums = [111, 222, 333, 444, 555]
            checksums[self.slot] = struct.unpack_from('<H', self.blocks[5], 2)[0]
            self._push(synthetic.normal_reply(0xa1, bytes((self.slot,)) + struct.pack('<5H', *checksums)))
        elif command == 0x12:
            self.pulses.append(payload[:4])
        elif command == 0x10 and self.deny_access:
            self._push(synthetic.normal_reply(0x10, bytes(5)))
        elif command == 0xa7 and self.bad_save:
            self.saves.append(payload)
            self._push(synthetic.normal_reply(0xa7, b'\x01'))
        else:
            super()._handle(command, payload)
        if self.bad_readback and command == 0xa4 and payload[:1] == b'\x02':
            value = bytearray(self.blocks[5]); value[-5] ^= 1; self.blocks[5] = bytes(value)


def setup():
    transport = FeedbackTransport()
    factory = synthetic.session_factory(transport)
    snapshot = service.read_device_snapshot(receiver_factory=factory)
    before = vibration.read_motors(snapshot, factory)
    transport.commands.clear()
    return transport, factory, snapshot, before


class EditorTests(unittest.TestCase):
    def test_edit_preserves_every_opaque_byte(self):
        mapping = parse_xmul(feedback_fixture())
        result = edit_feedback(mapping, {6: {'strength': 30}, 8: {'enabled': False}})
        six, eight = mapping.motors[0], mapping.motors[2]
        permitted = {2, 3, six.offset + 2, six.offset + 4, six.offset + 7, six.offset + 9, eight.offset}
        self.assertTrue(all(i in permitted for i, (a, b) in enumerate(zip(mapping.raw, result.raw)) if a != b))
        self.assertEqual(len(result.raw), len(mapping.raw))
        self.assertEqual(result.curves, mapping.curves)
        self.assertEqual(result.motors[0].strength, 30)
        self.assertEqual(result.motors[2].flags, 0x80)
        self.assertEqual(result.motors[1], mapping.motors[1])
        self.assertEqual(result.motors[3], mapping.motors[3])

    def test_zero_to_nonzero_and_display_roundtrip(self):
        mapping = parse_xmul(feedback_fixture())
        result = edit_feedback(mapping, {7: {'strength': 60}})
        self.assertEqual(result.motors[1].nodes, ((0, 0), (255, 153)))
        self.assertEqual(edit_feedback(mapping, {6: {'strength': mapping.motors[0].strength}}), mapping)

    def test_reject_invalid_duplicate_missing_unused_and_flag(self):
        mapping = parse_xmul(feedback_fixture())
        missing = parse_xmul(fixture())
        cases = ((mapping, {6: {'enabled': False}}), (mapping, {6: {'strength': 101}}),
                 (mapping, {6: {'strength': True}}), (missing, {8: {'strength': 20}}),
                 (mapping, {9: {'garbage': 7}}))
        for profile, changes in cases:
            with self.assertRaises(compat.protocol.DeviceError):
                edit_feedback(profile, changes)
        raw = feedback_fixture()
        duplicate = envelope(raw[4:-2] + bytes([6, 12]) + bytes(12) + bytes([255, 0]))
        with self.assertRaises(compat.protocol.DeviceError):
            parse_xmul(duplicate)
        broken = bytearray(raw[4:]); broken[mapping.motors[0].offset - 4 + 5] = 3
        with self.assertRaises(compat.protocol.DeviceError):
            parse_xmul(envelope(broken))


class TransportTests(unittest.TestCase):
    def test_exact_verified_write_and_backup(self):
        transport, factory, snapshot, before = setup()
        self.assertTrue(vibration.editable(snapshot))
        self.assertEqual(before.haptics[0], (2, 0, 0))
        self.assertFalse(transport.writes)
        expected = edit_feedback(before.mapping, {6: {'strength': 44}, 9: {'enabled': False}})
        with tempfile.TemporaryDirectory() as root:
            result = vibration.apply_motors(snapshot, before, {6: {'strength': 44}, 9: {'enabled': False}}, root, factory, sleep=lambda _: None)
            backup = json.loads(result.backup.read_text())
            self.assertEqual(bytes.fromhex(backup['raw']), before.mapping.raw)
            self.assertEqual(backup['profile'], snapshot.config.profile)
        self.assertEqual(transport.writes, [(5, expected.raw)])
        self.assertEqual(transport.saves, [b'\x01\x00'])
        self.assertEqual(result.result.mapping, expected)
        self.assertTrue(result.save_requested)
        self.assertEqual(result.snapshot.state_token[1], struct.unpack_from('<H', expected.raw, 2)[0])

    def test_refuse_stale_slot_mapping_access_lsta_and_backup_failure(self):
        for case in ('slot', 'mapping', 'access', 'dirty', 'backup'):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as root:
                transport, factory, snapshot, before = setup()
                if case == 'slot': transport.slot = 1
                elif case == 'mapping':
                    transport.blocks[5] = edit_feedback(before.mapping, {6: {'strength': 22}}).raw
                elif case == 'access': transport.deny_access = True
                elif case == 'dirty': snapshot = replace(snapshot, lsta=replace(snapshot.lsta, dirty=True))
                error = OSError('synthetic backup error') if case == 'backup' else None
                manager = mock.patch.object(vibration, '_verified_backup', side_effect=error) if error else nullcontext()
                with manager, self.assertRaises((compat.protocol.DeviceError, OSError)):
                    vibration.apply_motors(snapshot, before, {6: {'strength': 44}}, root, factory, sleep=lambda _: None)
                self.assertFalse(transport.writes)
                self.assertFalse(transport.saves)

    def test_bad_readback_and_a7_do_not_claim_success(self):
        for case in ('bad_readback', 'bad_save'):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as root:
                transport, factory, snapshot, before = setup()
                setattr(transport, case, True)
                with self.assertRaises(compat.protocol.DeviceError):
                    vibration.apply_motors(snapshot, before, {6: {'strength': 44}}, root, factory, sleep=lambda _: None)
                self.assertEqual(len(transport.writes), 1)
                if case == 'bad_readback': self.assertFalse(transport.saves)

    def test_native_pulse_is_bounded_l_r_and_zero_finally(self):
        transport, factory, snapshot, _ = setup()
        times = []
        vibration.pulse(snapshot, 30, 60, factory, sleep=times.append)
        self.assertEqual(transport.pulses, [bytes([77, 153, 0, 0])] * 5 + [bytes(4)])
        self.assertEqual(times, [.05] * 5)
        self.assertFalse(transport.writes)
        self.assertFalse(transport.saves)
        transport.pulses.clear()
        with self.assertRaises(RuntimeError):
            vibration.pulse(snapshot, 30, 60, factory, sleep=lambda _: (_ for _ in ()).throw(RuntimeError('halt')))
        self.assertEqual(transport.pulses, [bytes([77, 153, 0, 0]), bytes(4)])

    def test_profile_switch_before_commit_aborts_and_does_not_save(self):
        transport, factory, snapshot, before = setup()
        transport.switch_before_commit = True
        with tempfile.TemporaryDirectory() as root, self.assertRaises(compat.protocol.DeviceError):
            vibration.apply_motors(snapshot, before, {6: {'strength': 30}}, root, factory, sleep=lambda _: None)
        self.assertFalse(transport.writes)
        self.assertFalse(transport.saves)
        self.assertEqual(transport.aborts, 1)

    def test_firmware_commit_race_is_uncertain_not_retried_or_saved(self):
        transport, factory, snapshot, before = setup()
        # Represent the firmware race: the slot changes precisely after the
        # last host check. The host can detect it but cannot make A4 atomic.
        transport.switch_at_commit = True
        with tempfile.TemporaryDirectory() as root, self.assertRaises(compat.protocol.DeviceError):
            vibration.apply_motors(snapshot, before, {6: {'strength': 30}}, root, factory, sleep=lambda _: None)
            self.assertEqual(len(list(Path(root).glob('mapping-before-vibration-*'))), 1)
        self.assertEqual(len(transport.writes), 1)
        self.assertFalse(transport.saves)
        self.assertEqual(transport.aborts, 0)


class BridgeTests(unittest.TestCase):
    def test_write_opt_in_default_off_and_reset_after_apply(self):
        from PySide6.QtCore import QCoreApplication
        from vader5qt.bridge import Bridge
        from test_tester_settings import FakeReader
        app = QCoreApplication.instance() or QCoreApplication([])
        transport, factory, snap, _ = setup()
        actual_read = vibration.read_motors
        actual_apply = vibration.apply_motors
        with tempfile.TemporaryDirectory() as root:
            bridge = Bridge(prefs_path=Path(root)/'prefs.json', backup_dir=Path(root)/'backup', reader=FakeReader())
            bridge._on_read_finished({'ok': True, 'snapshot': snap})
            def wait():
                deadline = time.monotonic() + 5
                while bridge.busy and time.monotonic() < deadline:
                    app.processEvents()
                    time.sleep(.005)
                self.assertFalse(bridge.busy)
            with mock.patch.object(vibration, 'read_motors', side_effect=lambda s: actual_read(s, factory)), \
                 mock.patch.object(vibration, 'apply_motors', side_effect=lambda s, b, e, d: actual_apply(s,b,e,d,factory,sleep=lambda _: None)) as apply:
                bridge.readMotors(); wait()
                self.assertTrue(bridge.gpa6MotorWritable)
                self.assertEqual(len(bridge.gpa6MotorRows), 4)
                bridge.setGpa6MotorStrength(6, 40)
                self.assertTrue(bridge.gpa6MotorPending)
                self.assertFalse(bridge.gpa6MotorWriteEnabled)
                bridge.applyGpa6Motors()
                apply.assert_not_called()
                bridge.setGpa6MotorWriteEnabled(True)
                bridge.applyGpa6Motors(); wait()
                apply.assert_called_once()
                self.assertFalse(bridge.gpa6MotorWriteEnabled)
                self.assertFalse(bridge.gpa6MotorPending)
                self.assertEqual(bridge.gpa6MotorRows[0]['strength'], 40)
                self.assertIn('Flash не проверена', bridge.status)
            bridge.invalidate_snapshot()
            self.assertFalse(bridge.gpa6MotorWriteEnabled)
            self.assertFalse(bridge.gpa6MotorWritable)
            bridge.shutdown()
