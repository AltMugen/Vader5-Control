import os
from pathlib import Path
import struct
import tempfile
import time
import unittest
from unittest.mock import patch
import synthetic
from vader5qt import access_service as access, compat, service

class OptionTransport(synthetic.FakeGpa6Transport):
    def __init__(self, enabled=True, claimed=False):
        super().__init__()
        raw = bytearray(range(82))
        raw[1] = self.slot
        raw[49] = int(enabled)
        self.blocks[1] = bytes(raw)
        self.claimed = claimed
        self.options = []
        self.failure = None

    def _handle(self, command, payload):
        if command == 0x10:
            self._push(synthetic.normal_reply(command, bytes((self.claimed, 0, 0, 0, self.blocks[1][49]))))
        elif command == 0xa1:
            raw = bytes((self.slot,)) + struct.pack('<5H', 1, 2, 3, 4, access._global_crc(self.blocks[1]))
            self._push(synthetic.normal_reply(command, raw))
        elif command == 0xa0:
            self.options.append(payload)
            assert payload in (bytes((0x25, 0)), bytes((0x25, 1)))
            if self.failure != 'ignored':
                changed = bytearray(self.blocks[1]); changed[49] = payload[1]
                if self.failure == 'other':
                    changed[22] ^= 1
                self.blocks[1] = bytes(changed)
            if self.failure == 'timeout':
                return
            self._push(synthetic.normal_reply(command, bytes((0, 0x26 if self.failure == 'bad_ack' else 0x25))))
        else:
            super()._handle(command, payload)

class AccessTests(unittest.TestCase):
    def setUp(self):
        self.transport = OptionTransport()
        self.factory = synthetic.session_factory(self.transport)
        self.snapshot = service.read_device_snapshot(probe_custom=False, receiver_factory=self.factory)
        self.root = tempfile.TemporaryDirectory()
        self.addCleanup(self.root.cleanup)

    def test_enable_disable_preserves_all_other_bytes_and_backup(self):
        raw = self.transport.blocks[1]
        updated = access.apply(self.snapshot, False, self.root.name, self.factory)
        self.assertFalse(updated.info['access'].enabled)
        self.assertEqual(self.transport.blocks[1], raw[:49] + b'\x00' + raw[50:])
        backups = list(Path(self.root.name).glob('*.bin'))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_bytes(), raw)
        if os.name == 'posix':
            self.assertEqual(backups[0].stat().st_mode & 0o777, 0o600)
        restored = access.apply(updated, True, self.root.name, self.factory)
        self.assertTrue(restored.info['access'].enabled)
        self.assertEqual(self.transport.blocks[1], raw)
        self.assertEqual(self.transport.options, [b'\x25\x00', b'\x25\x01'])
        self.assertFalse(self.transport.writes)
        self.assertFalse(self.transport.saves)
        self.assertNotIn(0x11, [cmd for cmd, _ in self.transport.commands])
        self.assertNotIn(0xa7, [cmd for cmd, _ in self.transport.commands])

    def test_noop_no_write_no_backup(self):
        access.apply(self.snapshot, True, self.root.name, self.factory)
        self.assertFalse(self.transport.options)
        self.assertFalse(list(Path(self.root.name).glob('*.bin')))

    def test_claim_already_present_or_newly_started(self):
        self.transport.claimed = True
        fresh = service.read_device_snapshot(probe_custom=False, receiver_factory=self.factory)
        self.assertTrue(fresh.info['access'].owner)
        for snapshot in (self.snapshot, fresh):
            with self.assertRaises(compat.protocol.DeviceError):
                access.apply(snapshot, False, self.root.name, self.factory)
        self.assertFalse(self.transport.options)

    def test_stale_slot_identity_and_global(self):
        for attr, value in [('slot', 1), ('versions', (22, 111, 10)), ('features', 0x20),
                            ('blocks', {**self.transport.blocks, 1: bytes(82)})]:
            before = getattr(self.transport, attr)
            setattr(self.transport, attr, value)
            with self.subTest(attr=attr), self.assertRaises(compat.protocol.DeviceError):
                access.apply(self.snapshot, False, self.root.name, self.factory)
            setattr(self.transport, attr, before)
        self.assertFalse(self.transport.options)

    def test_backup_failure_prevents_write(self):
        with patch.object(access, '_backup', side_effect=OSError('full')):
            with self.assertRaises(OSError):
                access.apply(self.snapshot, False, self.root.name, self.factory)
        self.assertFalse(self.transport.options)

    def test_backup_race_refuses_write(self):
        original = access._backup
        def backup(*args):
            result = original(*args)
            self.transport.claimed = True
            return result
        with patch.object(access, '_backup', side_effect=backup):
            with self.assertRaises(compat.protocol.DeviceError):
                access.apply(self.snapshot, False, self.root.name, self.factory)
        self.assertFalse(self.transport.options)

    def test_bad_ack_or_other_field_or_no_change_fails_without_retry(self):
        for kind in ('ignored', 'other', 'bad_ack', 'timeout'):
            with self.subTest(kind=kind):
                transport = OptionTransport()
                transport.failure = kind
                factory = synthetic.session_factory(transport)
                snap = service.read_device_snapshot(probe_custom=False, receiver_factory=factory)
                with self.assertRaises(compat.protocol.DeviceError):
                    access.apply(snap, False, self.root.name, factory)
                self.assertEqual(transport.options, [b'\x25\x00'])
                self.assertFalse(transport.saves)

    def test_bridge_explicit_apply_and_claimed_lockout(self):
        from PySide6.QtCore import QCoreApplication
        from vader5qt.bridge import Bridge
        from test_tester_settings import FakeReader
        app = QCoreApplication.instance() or QCoreApplication([])
        bridge = Bridge(prefs_path=Path(self.root.name)/'prefs',
                        backup_dir=Path(self.root.name)/'backups', reader=FakeReader())
        self.addCleanup(bridge.shutdown)
        bridge._on_read_finished({'ok': True, 'snapshot': self.snapshot})
        self.assertTrue(bridge.thirdParty['enabled'])
        self.assertTrue(bridge.thirdParty['writable'])
        self.assertFalse(self.transport.options)
        original = access.apply
        with patch.object(access, 'apply', side_effect=lambda snap, enabled, directory:
                          original(snap, enabled, directory, self.factory)):
            bridge.applyThirdParty(False)
            deadline = time.monotonic() + 5
            while bridge.busy and time.monotonic() < deadline:
                app.processEvents()
                time.sleep(.005)
            self.assertFalse(bridge.busy)
        self.assertFalse(bridge.thirdParty['enabled'])
        self.assertTrue(bridge.thirdParty['writable'])
        self.assertEqual(self.transport.options, [b'\x25\x00'])
        changed = bytearray(self.transport.blocks[1]); changed[49] = 1
        self.transport.blocks[1] = bytes(changed); self.transport.claimed = True
        fresh = service.read_device_snapshot(probe_custom=False, receiver_factory=self.factory)
        bridge._on_read_finished({'ok': True, 'snapshot': fresh})
        self.assertTrue(bridge.thirdParty['claimed'])
        self.assertFalse(bridge.thirdParty['writable'])
        with patch.object(access, 'apply') as apply:
            bridge.applyThirdParty(False)
            apply.assert_not_called()
        bridge.invalidate_snapshot()
        self.assertFalse(bridge.thirdParty['writable'])

    def test_legacy_access_parse_untouched(self):
        reply = bytearray(32)
        reply[2] = 0x10
        reply[5:10] = b'\x01\x01\x00\x00\x01'
        reply[10:13] = b'APP'
        status = compat.protocol.AccessStatus.parse(reply)
        self.assertTrue(status.enabled)
        self.assertEqual(status.owner, 'APP')
        with self.assertRaises(compat.protocol.DeviceError):
            compat.protocol.AccessStatus.parse_gpa6(reply)
