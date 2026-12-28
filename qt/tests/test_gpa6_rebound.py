"""Synthetic RBCF capability, queued persistence, guard and explicit UI draft."""
from dataclasses import replace
from pathlib import Path
import json
import tempfile
import time
import unittest
from unittest import mock
import synthetic
from test_gpa6_debounce import DbcfTransport, record as dbcf_record
from test_gpa6_vibration import FeedbackTransport
from vader5qt import gpa6_rebound as rebound, service, compat


def record(enabled=True, status=0):
    return b'RBCF\x01' + bytes((enabled, status, 0))


class RbcfTransport(DbcfTransport):
    def __init__(self, raw=record()):
        super().__init__()
        if raw is not None:
            self.blocks[14] = raw
        self.held = None
        self.failure = False
        self.wrong = False
        self.finish_reads = 0

    def _handle(self, command, payload):
        if command == 0xa4 and payload[:1] == b'\x02' and self.stage and self.stage['id'] == 14:
            old = self.blocks[14]
            FeedbackTransport._handle(self, command, payload)
            self.held = self.blocks[14]
            self.blocks[14] = record(bool(old[5]), 1)  # old effective state, pending write
            return
        super()._handle(command, payload)

    def finish(self, _delay):
        self.finish_reads += 1
        if self.held is not None:
            kind, encode = (14, record) if self.held.startswith(b'RBCF') else (13, dbcf_record)
            prior = bool(self.blocks[kind][5])
            self.blocks[kind] = (encode(prior, 2) if self.failure else
                                 encode(prior) if self.wrong else self.held)
            self.held = None


def setup(raw=record()):
    transport = RbcfTransport(raw)
    factory = synthetic.session_factory(transport)
    snapshot = service.read_device_snapshot(receiver_factory=factory)
    transport.commands.clear()
    return transport, factory, snapshot


class ReboundTests(unittest.TestCase):
    def test_exact_capability_and_queue_result(self):
        t, f, s = setup()
        self.assertTrue(s.rbcf.enabled)
        self.assertTrue(s.dbcf.enabled)
        self.assertFalse(t.writes)
        original = dict(t.blocks)
        with tempfile.TemporaryDirectory() as root:
            fresh = rebound.apply(s, False, root, f, sleep=t.finish)
            self.assertFalse(fresh.rbcf.enabled)
            self.assertEqual(fresh.rbcf.status, 0)
            self.assertEqual(t.finish_reads, 1)
            self.assertEqual(fresh.state_token, s.state_token)
            self.assertEqual(t.writes, [(14, record(False))])
            self.assertFalse(t.saves)
            backup = json.loads(next(Path(root).glob('rbcf-before-*.json')).read_text())
            self.assertEqual(backup['scope'], 'global')
            self.assertEqual(bytes.fromhex(backup['raw']), record())
            restored = rebound.apply(fresh, True, root, f, sleep=t.finish)
            self.assertTrue(restored.rbcf.enabled)
        self.assertEqual(t.blocks, original)
        self.assertEqual(t.commits, 2)
        self.assertEqual(t.blocks[13], dbcf_record())

    def test_unknown_capability_hidden_and_never_writes(self):
        for raw in (None, b'?', b'RBCF\x02\x00\x00\x00', record()[:-1] + b'\x01', record()[:5] + b'\x02\x00\x00'):
            t, f, s = setup(raw)
            self.assertIsNone(s.rbcf)
            with self.assertRaises(compat.protocol.DeviceError):
                rebound.apply(s, False, None, f)
            self.assertFalse(t.commands)
        t, f, s = setup()
        disabled = service.read_device_snapshot(probe_custom=False, receiver_factory=f)
        self.assertIsNone(disabled.rbcf)

    def test_stale_access_refused_before_a4(self):
        for case in ('slot', 'access', 'stale', 'pending'):
            t, f, s = setup(record(True, 1) if case == 'pending' else record())
            if case == 'slot': t.slot = 1
            if case == 'access': t.deny_access = True
            if case == 'stale': t.blocks[14] = record(False)
            with tempfile.TemporaryDirectory() as root, self.assertRaises(compat.protocol.DeviceError):
                rebound.apply(s, False, root, f, sleep=t.finish)
            self.assertFalse(any(c == 0xa4 for c, p in t.commands))
            self.assertFalse(t.writes)

    def test_save_failed_stale_or_timeout_never_repeats_a4(self):
        for case in ('failure', 'wrong', 'timeout'):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as root:
                t, f, s = setup()
                t.failure = case == 'failure'
                t.wrong = case == 'wrong'
                with self.assertRaises(compat.protocol.DeviceError):
                    rebound.apply(s, False, root, f, sleep=(lambda _: None) if case == 'timeout' else t.finish)
                self.assertEqual(t.commits, 1)
                self.assertEqual(t.writes, [(14, record(False))])
                self.assertFalse(t.saves)
                self.assertEqual(len(list(Path(root).glob('rbcf-before-*.json'))), 1)

    def test_raw_write_guard_fails_before_transport(self):
        t, f, s = setup()
        with f(s.config.device) as receiver:
            for raw, before, guard in ((record(False), None, None), (record(False, 1), s.rbcf.fingerprint, lambda: None), (b'bad', s.rbcf.fingerprint, lambda: None)):
                with self.assertRaises(ValueError):
                    receiver.write_ram_gpa6(14, raw, 0, expected_before=before, before_commit=guard)
        self.assertFalse(t.writes)

    def test_bridge_draft_explicit_apply(self):
        from PySide6.QtCore import QCoreApplication
        from test_tester_settings import FakeReader
        from vader5qt.bridge import Bridge
        app = QCoreApplication.instance() or QCoreApplication([])
        t, f, s = setup()
        actual = rebound.apply
        from vader5qt import gpa6_debounce as debounce
        actual_db = debounce.apply
        with tempfile.TemporaryDirectory() as root:
            b = Bridge(prefs_path=Path(root)/'prefs.json', backup_dir=Path(root)/'backup', reader=FakeReader())
            self.addCleanup(b.shutdown)
            b._on_read_finished({'ok': True, 'snapshot': s})
            self.assertTrue(b.gpa6Rebound['available'])
            self.assertTrue(b.gpa6Rebound['checked'])
            b.setGpa6Debounce(False)
            b.setGpa6Rebound(False)
            self.assertTrue(b.gpa6Debounce['changed'])
            self.assertTrue(b.gpa6Rebound['changed'])
            self.assertFalse(t.writes)
            b.resetGpa6ReboundDraft()
            self.assertFalse(b.gpa6Rebound['changed'])
            b.setGpa6Rebound(False)
            with mock.patch.object(rebound, 'apply', side_effect=lambda s, v, d: actual(s, v, d, f, sleep=t.finish)):
                b.applyGpa6Rebound()
                deadline = time.monotonic() + 5
                while b.busy and time.monotonic() < deadline:
                    app.processEvents();time.sleep(.005)
                self.assertFalse(b.busy)
                self.assertFalse(b.gpa6Rebound['checked'])
                self.assertFalse(b.gpa6Rebound['changed'])
            self.assertTrue(b.gpa6Debounce['changed'])
            self.assertTrue(b.state.snapshot.dbcf.enabled)
            with mock.patch.object(debounce, 'apply', side_effect=lambda s, v, d: actual_db(s, v, d, f, sleep=t.finish)):
                b.applyGpa6Debounce()
                deadline = time.monotonic() + 5
                while b.busy and time.monotonic() < deadline:
                    app.processEvents();time.sleep(.005)
                self.assertFalse(b.busy)
                self.assertFalse(b.gpa6Debounce['changed'])
                self.assertFalse(b.gpa6Debounce['checked'])
            self.assertEqual(t.writes, [(14, record(False)), (13, dbcf_record(False))])
            b.invalidate_snapshot()
            self.assertFalse(b.gpa6Rebound['available'])

    def test_failed_or_replaced_snapshot_never_reuses_draft(self):
        from PySide6.QtCore import QCoreApplication
        from vader5qt.bridge import Bridge
        from test_tester_settings import FakeReader
        app = QCoreApplication.instance() or QCoreApplication([])
        t, f, s = setup(record(False))
        actual = rebound.apply
        with tempfile.TemporaryDirectory() as root:
            b = Bridge(prefs_path=Path(root)/'prefs.json', backup_dir=Path(root)/'backup', reader=FakeReader())
            self.addCleanup(b.shutdown)
            b._on_read_finished({'ok': True, 'snapshot': s})
            self.assertFalse(b.gpa6Rebound['checked'])
            b.setGpa6Rebound(True)
            t.slot = 1
            b._on_read_finished({'ok': True, 'snapshot': service.read_device_snapshot(receiver_factory=f)})
            self.assertFalse(b.gpa6Rebound['changed'])
            b.applyGpa6Rebound()
            self.assertFalse(t.writes)
            b.setGpa6Rebound(True)
            t.failure = True
            with mock.patch.object(rebound, 'apply', side_effect=lambda s, v, d: actual(s, v, d, f, sleep=t.finish)):
                b.applyGpa6Rebound()
                deadline = time.monotonic() + 5
                while b.busy and time.monotonic() < deadline:
                    app.processEvents();time.sleep(.005)
                self.assertFalse(b.busy)
                self.assertFalse(b.gpa6Rebound['available'])
            b.applyGpa6Rebound()
            self.assertEqual(t.commits, 1)
            b._on_read_finished({'ok': True, 'snapshot': service.read_device_snapshot(receiver_factory=f)})
            self.assertEqual(b.gpa6Rebound['status'], 2)
            self.assertFalse(b.gpa6Rebound['checked'])
            self.assertFalse(b.gpa6Rebound['changed'])
