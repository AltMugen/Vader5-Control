import binascii
import struct
import unittest
from dataclasses import replace
import synthetic
from vader5qt import service, input_service, compat
from vader5qt.gpa6_input import parse_xmul

def envelope(data):
    return struct.pack('<HH', len(data) + 4, binascii.crc_hqx(data, 0xffff)) + data

def fixture(extra=b''):
    header = b'XMUL' + struct.pack('<I', 10) + bytes([1]) + bytes(15) + bytes([1]) + bytes(3)
    layer = bytes(8 + 4)
    curve = bytes([0, 7, 255, 249, 2, 45, 70, 190, 160, 0, 0])
    records = bytes([1, 12]) + curve + bytes([0xa7]) + bytes([3, 11]) + curve
    return envelope(header + layer + records + bytes([32, 2, 0xaa, 0x55]) + extra + bytes([255, 0]))

class Gpa6InputTests(unittest.TestCase):
    def setUp(self):
        blocks = synthetic.make_blocks()
        blocks[5] = fixture()
        self.transport = synthetic.FakeGpa6Transport(blocks)
        self.factory = synthetic.session_factory(self.transport)
        self.snapshot = service.read_device_snapshot(probe_custom=False, receiver_factory=self.factory)
        self.transport.commands.clear()

    def test_native_curve_and_opaque_bytes(self):
        raw = fixture()
        result = parse_xmul(raw)
        self.assertEqual(result.raw, raw)
        self.assertEqual(result.curves[0].nodes, ((0, 7), (45, 70), (190, 160), (255, 249)))
        self.assertEqual(result.curves[0].flags, 0xa7)
        self.assertEqual(result.curves[1].nodes, ())
        self.assertEqual(result.curves[2].flags, None)

    def test_reject_corruption(self):
        raw = fixture()
        for bad in (raw[:-1], raw[:2] + b'\0\0' + raw[4:],
                    envelope(raw[4:-2]), fixture(bytes([1, 12]) + bytes(12)),
                    fixture(bytes([4, 1, 0])), envelope(raw[4:] + b'\0')):
            with self.subTest(length=len(bad)), self.assertRaises(compat.protocol.DeviceError):
                parse_xmul(bad)

    def test_read_only(self):
        result = input_service.read_gpa6_input(self.snapshot, self.factory)
        self.assertEqual(result.raw, fixture())
        self.assertEqual(set(command for command, _ in self.transport.commands),
                         {1, 7, 0x10, 0xa1, 0xa3})
        self.assertFalse(self.transport.writes)
        self.assertFalse(self.transport.saves)

    def test_stale_slot_mapping_and_identity(self):
        for attr, value in [('slot', 1), ('versions', (22, 110, 9)), ('features', 0x20),
                            ('blocks', {**self.transport.blocks, 5: fixture(bytes([33, 1, 3]))})]:
            before = getattr(self.transport, attr)
            setattr(self.transport, attr, value)
            with self.subTest(attr=attr), self.assertRaises(compat.protocol.DeviceError):
                input_service.read_gpa6_input(self.snapshot, self.factory)
            setattr(self.transport, attr, before)
        self.assertFalse(self.transport.writes)
        self.assertFalse(self.transport.saves)

    def test_unqualified_snapshot_refused_before_transport(self):
        for bad in (replace(self.snapshot, state_token=None),
                    replace(self.snapshot, probes={}),
                    replace(self.snapshot, info={**self.snapshot.info, 'firmware_value': 0x7229})):
            self.assertFalse(input_service.gpa6_input_available(bad))
            with self.assertRaises(compat.protocol.DeviceError):
                input_service.read_gpa6_input(bad, self.factory)
        self.assertFalse(self.transport.commands)

class Gpa6BridgeTests(unittest.TestCase):
    def test_read_only_bridge_and_invalidation(self):
        import tempfile
        import time
        from pathlib import Path
        from unittest.mock import patch
        from PySide6.QtCore import QCoreApplication
        from vader5qt.bridge import Bridge
        from test_tester_settings import FakeReader

        app = QCoreApplication.instance() or QCoreApplication([])
        blocks = synthetic.make_blocks()
        blocks[5] = fixture()
        transport = synthetic.FakeGpa6Transport(blocks)
        factory = synthetic.session_factory(transport)
        snap = service.read_device_snapshot(probe_custom=False, receiver_factory=factory)
        with tempfile.TemporaryDirectory() as root:
            bridge = Bridge(prefs_path=Path(root)/'prefs.json',
                            backup_dir=Path(root)/'backups', reader=FakeReader())
            self.addCleanup(bridge.shutdown)
            bridge._on_read_finished({'ok': True, 'snapshot': snap})
            self.assertTrue(bridge.gpa6Input)
            self.assertTrue(bridge.inputReadAvailable)
            self.assertFalse(bridge.betaReadAvailable)
            self.assertFalse(bridge.triggersEditable)
            self.assertFalse(bridge.sticksEditable)
            actual = input_service.read_gpa6_input
            with patch.object(input_service, 'read_gpa6_input', side_effect=lambda s: actual(s, factory)), \
                 patch.object(input_service, 'backup_input') as backup, \
                 patch.object(input_service, 'apply_input') as apply:
                bridge.readSticks()
                deadline = time.monotonic() + 5
                while bridge.busy and time.monotonic() < deadline:
                    app.processEvents()
                    time.sleep(.005)
                self.assertFalse(bridge.busy)
                self.assertEqual(len(bridge.gpa6InputData['sticks']), 2)
                self.assertEqual(len(bridge.gpa6InputData['triggers']), 2)
                self.assertFalse(bridge.sticksReady)
                self.assertFalse(bridge.triggersReady)
                for kind in ('sticks', 'trigger_curves'):
                    bridge.applyInput(kind)
                    bridge.restoreInput(kind)
                backup.assert_not_called()
                apply.assert_not_called()
            self.assertFalse(transport.writes)
            self.assertFalse(transport.saves)
            bridge.invalidate_snapshot()
            self.assertEqual(bridge.gpa6InputData, {})
            self.assertFalse(bridge.inputReadAvailable)
