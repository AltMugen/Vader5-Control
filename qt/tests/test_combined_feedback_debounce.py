"""Combined local candidate: independent XMUL, DBCF, HCFG and ordinary GPA6.

All protocol calls use the existing synthetic receiver. No hardware writes.
"""
from pathlib import Path
import json
import tempfile
import time
import unittest
from unittest import mock

from test_feedback_saturation import saturation_fixture
from test_gpa6_debounce import DbcfTransport, record as dbcf_record
from test_global_options import GlobalTransport
from test_hcfg_vibration import record as hcfg_record
from vader5qt import gpa6_debounce, gpa6_vibration, global_options, service, compat
from vader5qt.gpa6_input import edit_feedback
import synthetic


class CombinedTransport(DbcfTransport, GlobalTransport):
    """Existing fixtures chained, retaining A1 global/mapping CRC checks."""

    def __init__(self):
        super().__init__()
        self.blocks[5] = saturation_fixture()
        self.blocks[12] = hcfg_record(3)


def setup():
    transport = CombinedTransport()
    factory = synthetic.session_factory(transport)
    snapshot = service.read_device_snapshot(receiver_factory=factory)
    transport.commands.clear()
    return transport, factory, snapshot


class CombinedConfigurationTests(unittest.TestCase):
    def test_dbcf_xmul_hcfg_and_ordinary_autocenter_stay_independent(self):
        t, f, before = setup()
        originals = dict(t.blocks)
        self.assertTrue(before.dbcf.enabled)
        self.assertEqual(before.global_raw, originals[1])
        with tempfile.TemporaryDirectory() as root:
            # Queued global DBCF; no A7 and no direct change to XMUL/HAPT/HCFG.
            disabled = gpa6_debounce.apply(before, False, root, f, sleep=t.finish)
            self.assertEqual(disabled.dbcf.raw, dbcf_record(False))
            self.assertEqual(disabled.global_raw, before.global_raw)
            self.assertEqual(disabled.state_token, before.state_token)
            self.assertEqual(t.writes, [(13, dbcf_record(False))])
            self.assertFalse(t.saves)
            self.assertEqual({k:v for k,v in t.blocks.items() if k != 13},
                             {k:v for k,v in originals.items() if k != 13})

            motor = gpa6_vibration.read_motors(disabled, f)
            self.assertEqual(motor.source.raw, hcfg_record(3))
            edit = {6: {'saturation': 60}, 9: {'strength': 75}}
            expected = edit_feedback(motor.mapping, edit)
            written = gpa6_vibration.apply_motors(disabled, motor, edit, root, f, sleep=lambda _:None)
            self.assertEqual(written.result.mapping, expected)
            self.assertEqual(written.snapshot.dbcf, disabled.dbcf)
            self.assertEqual(written.snapshot.global_raw, before.global_raw)
            self.assertEqual(written.result.source, motor.source)
            self.assertEqual(t.blocks[6], originals[6])
            self.assertEqual(t.writes[-1], (5, expected.raw))
            self.assertEqual(t.saves, [b'\x01\x00'])
            mapping_backup = json.loads(written.backup.read_text())
            self.assertEqual(bytes.fromhex(mapping_backup['raw']), originals[5])

            # SS5-compatible ordinary global auto-center is a *separate* A0
            # field, not a surrogate for the custom debounce setting.
            changed = global_options.apply(written.snapshot, {'autoCenter': False}, root, f)
            self.assertEqual(t.global_commands, [bytes((0x19, 0))])
            self.assertEqual(changed.snapshot.dbcf, disabled.dbcf)
            self.assertEqual(t.blocks[5], expected.raw)
            self.assertEqual(t.blocks[12], originals[12])
            self.assertEqual(t.saves, [b'\x01\x00'])
            self.assertFalse(global_options.view(changed.snapshot.global_raw)['autoCenter']['value'])

            # Restore custom global first with fresh snapshot, then standard
            # field and chosen linear curves; no cross-over to another slot.
            restored_db = gpa6_debounce.apply(changed.snapshot, True, root, f, sleep=t.finish)
            restored_gl = global_options.apply(restored_db, {'autoCenter': True}, root, f).snapshot
            current = gpa6_vibration.read_motors(restored_gl, f)
            restored = gpa6_vibration.apply_motors(restored_gl, current,
                         {6: {'saturation': 100}, 9: {'strength': 0}}, root, f, sleep=lambda _:None)
            self.assertEqual(t.blocks, originals)
            self.assertEqual(restored.snapshot.dbcf.raw, dbcf_record())
            self.assertEqual(t.writes[0][0], 13)
            self.assertEqual([kind for kind,_ in t.writes], [13,5,13,5])
            self.assertEqual(t.saves,[b'\x01\x00']*2)

    def test_dbcf_update_preserves_scoped_motor_draft_without_a4_cross_write(self):
        from PySide6.QtCore import QCoreApplication
        from test_tester_settings import FakeReader
        from vader5qt.bridge import Bridge
        app = QCoreApplication.instance() or QCoreApplication([])
        t, f, s = setup()
        real_debounce = gpa6_debounce.apply
        real_read = gpa6_vibration.read_motors
        with tempfile.TemporaryDirectory() as root:
            b = Bridge(prefs_path=Path(root)/'prefs.json', backup_dir=Path(root)/'backup', reader=FakeReader())
            self.addCleanup(b.shutdown)
            b._on_read_finished({'ok': True, 'snapshot': s})
            def wait():
                deadline = time.monotonic() + 5
                while b.busy and time.monotonic() < deadline:
                    app.processEvents();time.sleep(.005)
                self.assertFalse(b.busy)
            with mock.patch.object(gpa6_vibration,'read_motors',side_effect=lambda s: real_read(s,f)), \
                 mock.patch.object(gpa6_debounce,'apply',side_effect=lambda s,v,d: real_debounce(s,v,d,f,sleep=t.finish)):
                b.readMotors();wait()
                b.setGpa6MotorSaturation(8,50)
                b.setGpa6Debounce(False)
                self.assertTrue(b.gpa6MotorPending)
                self.assertTrue(b.gpa6Debounce['changed'])
                b.applyGpa6Debounce();wait()
                self.assertEqual(t.writes,[(13,dbcf_record(False))])
                self.assertFalse(t.saves)
                self.assertTrue(b.gpa6MotorPending)
                self.assertEqual(b.gpa6MotorRows[2]['saturation'],50)
                self.assertFalse(b.gpa6Debounce['changed'])
                b.resetGpa6MotorDraft()
                self.assertEqual(b.gpa6MotorRows[2]['saturation'],100)
                self.assertFalse(b.gpa6MotorPending)
                b.invalidate_snapshot()
                self.assertFalse(b.gpa6Debounce['available'])
                self.assertEqual(b.gpa6MotorRows,[])


if __name__ == '__main__':
    unittest.main()
