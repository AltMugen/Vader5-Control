"""Synthetic axis editor: no real transport or private profile fixtures."""
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from test_gpa6_input import envelope
from test_gpa6_vibration import FeedbackTransport, feedback_fixture
import synthetic
from vader5qt import gpa6_vibration as writer, service, input_service, compat
from vader5qt.gpa6_input import parse_xmul, edit_axes


def axis_fixture():
    curve = bytes([0, 0, 255, 255, 0, 0x11, 0x22, 0x33, 0x44, 0x55, 0x66])
    return envelope(feedback_fixture()[4:-2] + bytes([2, 12]) + curve + bytes([0xa4]) +
                    bytes([4, 11]) + curve + bytes([255, 0]))


def setup():
    transport = FeedbackTransport()
    transport.blocks[5] = axis_fixture()
    factory = synthetic.session_factory(transport)
    snapshot = service.read_device_snapshot(receiver_factory=factory)
    before = input_service.read_gpa6_input(snapshot, factory)
    transport.commands.clear()
    return transport, factory, snapshot, before


class AxisBytes(unittest.TestCase):
    def test_native_endpoints_and_intermediates_flags_only(self):
        before = parse_xmul(axis_fixture())
        second = before.curves[1]
        off = second.offset
        result = edit_axes(before, {2: {'nodes': [(12, 0), (55, 90), (200, 201), (254, 250)],
                                       'invertY': True, 'clamp': False}})
        self.assertEqual(result.curves[1].nodes, ((12,0),(55,90),(200,201),(254,250)))
        self.assertEqual(result.curves[1].flags, 0xa2)
        self.assertEqual(result.raw[off+9:off+11], before.raw[off+9:off+11])
        self.assertTrue(all(i in {2,3,*range(off,off+9),off+11} for i,(a,b) in enumerate(zip(before.raw,result.raw)) if a!=b))
        self.assertEqual(result.motors, before.motors)
        self.assertEqual(result.curves[0], before.curves[0])
        self.assertEqual(result.curves[2:], before.curves[2:])
        removed = edit_axes(result, {2: {'nodes': [(12,0),(254,250)]}})
        self.assertEqual(removed.raw[off+5:off+11], result.raw[off+5:off+11])
        self.assertEqual(removed.curves[1].nodes, ((12,0),(254,250)))

    def test_invalid_missing_fields_and_nodes(self):
        before = parse_xmul(axis_fixture())
        cases = ({1: {'nodes': [(0,0),(0,255)]}}, {2: {'nodes': [(0,0),(200,0),(100,0)]}},
                 {2: {'nodes': [(0,0),(1,1),(2,2),(3,3),(4,4)]}},
                 {2: {'nodes': [(0,0),(255,256)]}}, {3: {'clamp': True}},
                 {1: {'clamp': 1}}, {2: {'nodes': [(False,0),(255,255)]}},
                 {6: {'nodes': [(0,0),(255,255)]}}, {1: {'unsupported': False}})
        for change in cases:
            with self.subTest(change=change), self.assertRaises(compat.protocol.DeviceError):
                edit_axes(before, change)
        missing = parse_xmul(feedback_fixture())
        with self.assertRaises(compat.protocol.DeviceError):
            edit_axes(missing,{2:{'clamp':True}})


class AxisWrites(unittest.TestCase):
    def test_write_full_blob_backup_and_crc(self):
        transport, factory, snapshot, before=setup()
        changes={4:{'nodes': [(0,0),(110,120),(255,250)]}}
        expected = edit_axes(before,changes)
        with tempfile.TemporaryDirectory() as root:
            result=writer.apply_axes(snapshot,before,changes,root,factory,sleep=lambda _:None)
            self.assertEqual(result.result,expected)
            self.assertEqual(transport.blocks[5],expected.raw)
            self.assertTrue(result.save_requested)
            self.assertEqual(json.loads(result.backup.read_text())['raw'],before.raw.hex())
            self.assertIn('mapping-before-axis-',result.backup.name)
            self.assertEqual(len(transport.saves),1)

    def test_fail_closed_before_commit_and_detect_residual_race(self):
        changes={2:{'clamp':False}}
        for case in ('slot','map','access','dirty','switch_before_commit','switch_at_commit','bad_readback','bad_save'):
            transport,factory,snapshot,before=setup()
            if case=='slot': transport.slot=1
            elif case=='map': transport.blocks[5]=edit_axes(before,{1:{'invertX':False}}).raw
            elif case=='access': transport.deny_access=True
            elif case=='dirty': snapshot=replace(snapshot,lsta=replace(snapshot.lsta,dirty=True))
            else: setattr(transport,case,True)
            with tempfile.TemporaryDirectory() as root, self.subTest(case=case), self.assertRaises(compat.protocol.DeviceError):
                writer.apply_axes(snapshot,before,changes,root,factory,sleep=lambda _:None)
            if case!='bad_save': self.assertFalse(transport.saves)
            if case in ('slot','map','access','dirty','switch_before_commit'): self.assertFalse(transport.writes)
            elif case=='switch_at_commit': self.assertLessEqual(len(transport.writes),1)

    def test_bridge_draft_scope_and_explicit_arm(self):
        from PySide6.QtCore import QCoreApplication
        from test_tester_settings import FakeReader
        from vader5qt.bridge import Bridge
        app=QCoreApplication.instance() or QCoreApplication([])
        transport,factory,snapshot,before=setup()
        with tempfile.TemporaryDirectory() as root:
            bridge=Bridge(prefs_path=Path(root)/'prefs.json',backup_dir=Path(root)/'backup',reader=FakeReader())
            self.addCleanup(bridge.shutdown)
            bridge._on_read_finished({'ok':True,'snapshot':snapshot})
            bridge._gpa6_input=(snapshot,before)
            self.assertTrue(bridge.gpa6AxisState['writable'])
            bridge.addGpa6AxisPoint(2)
            bridge.setGpa6AxisPoint(2,1,'y',200)
            bridge.setGpa6AxisFlag(2,'clamp',False)
            bridge.setGpa6AxisFlag(1,'invertX',False)
            bridge.addGpa6AxisPoint(4) # cannot change second page while first is dirty
            self.assertEqual(len(bridge.gpa6InputData['triggers'][1]['nodes']),2)
            actual=writer.apply_axes
            with patch.object(writer,'apply_axes',side_effect=lambda s,b,e,d:actual(s,b,e,d,factory,sleep=lambda _:None)) as apply:
                bridge.applyGpa6Axes('sticks')
                bridge.armGpa6Axes('triggers',True)
                bridge.applyGpa6Axes('triggers')
                apply.assert_not_called()
                bridge.armGpa6Axes('sticks',True)
                bridge.applyGpa6Axes('sticks')
                deadline=time.monotonic()+5
                while bridge.busy and time.monotonic()<deadline:
                    app.processEvents();time.sleep(.005)
                self.assertFalse(bridge.busy)
                apply.assert_called_once()
                self.assertEqual(bridge.gpa6AxisState['armed'],'')
                self.assertEqual(bridge.gpa6AxisState['section'],'')
                self.assertEqual(len(bridge.gpa6InputData['sticks'][1]['nodes']),3)
                bridge.setGpa6AxisFlag(2,'clamp',True)
                bridge.armGpa6Axes('sticks',True)
                bridge.invalidate_snapshot()
                bridge.applyGpa6Axes('sticks')
                apply.assert_called_once()
                self.assertEqual(bridge.gpa6InputData,{})
                self.assertFalse(bridge.gpa6AxisState['writable'])
