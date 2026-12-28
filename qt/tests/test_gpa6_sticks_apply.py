"""One page Apply over independent native records; no physical HID."""
from pathlib import Path
import tempfile,time,unittest
from unittest import mock
from test_gpa6_rebound import setup,record
from test_gpa6_debounce import record as dbcf_record
from vader5qt import gpa6_sticks,gpa6_vibration,gpa6_rebound,gpa6_debounce,compat,input_service
from vader5qt.gpa6_input import edit_axes

def axis_change(mapping):
    return {1:{'invertX':not mapping.curves[0].view()['invertX']}}

class SticksApplyTests(unittest.TestCase):
    def test_all_three_steps_and_independent_backups(self):
        t,f,s=setup();m=input_service.read_gpa6_input(s,f);changes=axis_change(m)
        expected=edit_axes(m,changes)
        with tempfile.TemporaryDirectory() as root:
            a=gpa6_sticks.apply(s,m,changes,False,False,root,f,sleep=t.finish)
            self.assertEqual(a.completed,('axes','jitter','rebound'))
            self.assertFalse(a.failed)
            self.assertEqual(a.mapping,expected)
            self.assertEqual(a.snapshot.dbcf.raw,dbcf_record(False))
            self.assertEqual(a.snapshot.rbcf.raw,record(False))
            self.assertEqual(len(list(Path(root).glob('mapping-before-*.json'))),1)
            self.assertEqual(len(list(Path(root).glob('dbcf-before-*.json'))),1)
            self.assertEqual(len(list(Path(root).glob('rbcf-before-*.json'))),1)
        self.assertEqual(t.writes,[(5,expected.raw),(13,dbcf_record(False)),(14,record(False))])
        self.assertEqual(t.saves,[b'\x01\x00'])

    def test_only_changed_record_no_axis_or_save(self):
        for jitter,rebound,expected in ((False,None,[(13,dbcf_record(False))]),(None,False,[(14,record(False))])):
            t,f,s=setup()
            with tempfile.TemporaryDirectory() as root:
                a=gpa6_sticks.apply(s,None,{},jitter,rebound,root,f,sleep=t.finish)
                self.assertFalse(a.failed)
            self.assertEqual(t.writes,expected)
            self.assertFalse(t.saves)

    def test_all_preflight_before_first_write(self):
        t,f,s=setup();m=input_service.read_gpa6_input(s,f)
        t.blocks[14]=record(False) # second global source already stale
        with tempfile.TemporaryDirectory() as root:
            a=gpa6_sticks.apply(s,m,axis_change(m),False,False,root,f,sleep=t.finish)
        self.assertEqual(a.failed,'preflight')
        self.assertEqual(a.remaining,('axes','jitter','rebound'))
        self.assertFalse(a.completed)
        self.assertIsNone(a.snapshot)
        self.assertFalse(t.writes)

    def test_partial_unchanged_failure_preserves_fresh_scope_and_no_replay(self):
        t,f,s=setup()
        with tempfile.TemporaryDirectory() as root, mock.patch.object(gpa6_rebound,'apply',side_effect=compat.protocol.DeviceError('rgb_busy')) as fail:
            a=gpa6_sticks.apply(s,None,{},False,False,root,f,sleep=t.finish)
        self.assertEqual(a.completed,('jitter',))
        self.assertEqual(a.failed,'rebound')
        self.assertEqual(a.snapshot.dbcf.raw,dbcf_record(False))
        self.assertEqual(a.snapshot.rbcf.raw,record())
        self.assertEqual(t.writes,[(13,dbcf_record(False))])
        fail.assert_called_once()

    def test_unconfirmed_write_invalidates_and_stops_before_other_filter(self):
        t,f,s=setup();t.failure=True
        with tempfile.TemporaryDirectory() as root:
            a=gpa6_sticks.apply(s,None,{},False,False,root,f,sleep=t.finish)
        self.assertEqual(a.failed,'jitter')
        self.assertEqual(a.remaining,('rebound',))
        self.assertFalse(a.completed)
        self.assertIsNone(a.snapshot)
        self.assertEqual(t.writes,[(13,dbcf_record(False))])

    def test_bridge_partial_preserves_failed_draft_without_repeat(self):
        from PySide6.QtCore import QCoreApplication
        from vader5qt.bridge import Bridge
        from test_tester_settings import FakeReader
        app=QCoreApplication.instance() or QCoreApplication([])
        t,f,s=setup()
        with tempfile.TemporaryDirectory() as root:
            b=Bridge(prefs_path=Path(root)/'prefs.json',backup_dir=Path(root)/'backup',reader=FakeReader())
            self.addCleanup(b.shutdown);b._on_read_finished({'ok':True,'snapshot':s})
            b.setGpa6Debounce(False);b.setGpa6Rebound(False)
            self.assertTrue(b.gpa6StickSettings['writable'])
            actual=gpa6_sticks.apply
            with mock.patch.object(gpa6_sticks,'apply',side_effect=lambda s,m,c,j,r,d:actual(s,m,c,j,r,d,f,sleep=t.finish)), mock.patch.object(gpa6_rebound,'apply',side_effect=compat.protocol.DeviceError('rgb_busy')):
                b.applyGpa6StickSettings()
                end=time.monotonic()+5
                while b.busy and time.monotonic()<end:
                    app.processEvents();time.sleep(.005)
            self.assertFalse(b.busy)
            self.assertTrue(b.snapshotFresh)
            self.assertFalse(b.gpa6Debounce['changed'])
            self.assertTrue(b.gpa6Rebound['changed'])
            self.assertFalse(b.gpa6Debounce['checked'])
            self.assertEqual(t.writes,[(13,dbcf_record(False))])
            self.assertIn('Фильтр отскока',b.status)
            b.resetGpa6StickSettings()
            self.assertFalse(b.gpa6StickSettings['changed'])
