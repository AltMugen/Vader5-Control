"""Synthetic DBCF capability, queued persistence, guard and explicit UI draft."""
from dataclasses import replace
from pathlib import Path
import json
import tempfile
import time
import unittest
from unittest import mock
import synthetic
from test_gpa6_vibration import FeedbackTransport
from vader5qt import gpa6_debounce as debounce, service, compat


def record(enabled=True, status=0):
    return b'DBCF\x01' + bytes((enabled, status, 0))


class DbcfTransport(FeedbackTransport):
    def __init__(self, raw=record()):
        super().__init__()
        if raw is not None:
            self.blocks[13] = raw
        self.held = None
        self.failure = False
        self.wrong = False
        self.finish_reads = 0

    def _handle(self, command, payload):
        if command == 0xa4 and payload[:1] == b'\x02' and self.stage and self.stage['id'] == 13:
            old = self.blocks[13]
            super()._handle(command, payload)
            self.held = self.blocks[13]
            self.blocks[13] = record(bool(old[5]), 1)  # old effective state, pending write
            return
        super()._handle(command, payload)

    def finish(self, _delay):
        self.finish_reads += 1
        if self.held is not None:
            prior = bool(self.blocks[13][5])
            self.blocks[13] = (record(prior, 2) if self.failure else
                               record(prior) if self.wrong else self.held)
            self.held = None


def setup(raw=record()):
    transport = DbcfTransport(raw)
    factory = synthetic.session_factory(transport)
    snapshot = service.read_device_snapshot(receiver_factory=factory)
    transport.commands.clear()
    return transport, factory, snapshot


class DebounceTests(unittest.TestCase):
    def test_exact_capability_and_queue_result(self):
        t, f, s = setup()
        self.assertTrue(s.dbcf.enabled)
        self.assertFalse(t.writes)
        original = dict(t.blocks)
        with tempfile.TemporaryDirectory() as root:
            fresh = debounce.apply(s, False, root, f, sleep=t.finish)
            self.assertFalse(fresh.dbcf.enabled)
            self.assertEqual(fresh.dbcf.status, 0)
            self.assertEqual(t.finish_reads, 1)
            self.assertEqual(fresh.state_token, s.state_token)
            self.assertEqual(t.writes, [(13, record(False))])
            self.assertFalse(t.saves)
            backup = json.loads(next(Path(root).glob('dbcf-before-*.json')).read_text())
            self.assertEqual(backup['scope'], 'global')
            self.assertEqual(bytes.fromhex(backup['raw']), record())
            restored = debounce.apply(fresh, True, root, f, sleep=t.finish)
            self.assertTrue(restored.dbcf.enabled)
        self.assertEqual(t.blocks, original)
        self.assertEqual(t.commits, 2)

    def test_unknown_capability_hidden_and_never_writes(self):
        for raw in (None, b'?', b'DBCF\x02\x00\x00\x00', record()[:-1] + b'\x01', record()[:5] + b'\x02\x00\x00'):
            t, f, s = setup(raw)
            self.assertIsNone(s.dbcf)
            with self.assertRaises(compat.protocol.DeviceError):
                debounce.apply(s, False, None, f)
            self.assertFalse(t.commands)
        t, f, s = setup()
        disabled = service.read_device_snapshot(probe_custom=False, receiver_factory=f)
        self.assertIsNone(disabled.dbcf)

    def test_stale_access_refused_before_a4(self):
        for case in ('slot', 'access', 'stale', 'pending'):
            t, f, s = setup(record(True, 1) if case == 'pending' else record())
            if case == 'slot': t.slot = 1
            if case == 'access': t.deny_access = True
            if case == 'stale': t.blocks[13] = record(False)
            with tempfile.TemporaryDirectory() as root, self.assertRaises(compat.protocol.DeviceError):
                debounce.apply(s, False, root, f, sleep=t.finish)
            self.assertFalse(any(c == 0xa4 for c, p in t.commands))
            self.assertFalse(t.writes)

    def test_save_failed_stale_or_timeout_never_repeats_a4(self):
        for case in ('failure', 'wrong', 'timeout'):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as root:
                t, f, s = setup()
                t.failure = case == 'failure'
                t.wrong = case == 'wrong'
                with self.assertRaises(compat.protocol.DeviceError):
                    debounce.apply(s, False, root, f, sleep=(lambda _: None) if case == 'timeout' else t.finish)
                self.assertEqual(t.commits, 1)
                self.assertEqual(t.writes, [(13, record(False))])
                self.assertFalse(t.saves)
                self.assertEqual(len(list(Path(root).glob('dbcf-before-*.json'))), 1)

    def test_raw_write_guard_fails_before_transport(self):
        t, f, s = setup()
        with f(s.config.device) as receiver:
            for raw, before, guard in ((record(False), None, None), (record(False, 1), s.dbcf.fingerprint, lambda: None), (b'bad', s.dbcf.fingerprint, lambda: None)):
                with self.assertRaises(ValueError):
                    receiver.write_ram_gpa6(13, raw, 0, expected_before=before, before_commit=guard)
        self.assertFalse(t.writes)

    def test_bridge_draft_explicit_apply(self):
        from PySide6.QtCore import QCoreApplication
        from test_tester_settings import FakeReader
        from vader5qt.bridge import Bridge
        app = QCoreApplication.instance() or QCoreApplication([])
        t, f, s = setup()
        actual = debounce.apply
        with tempfile.TemporaryDirectory() as root:
            b = Bridge(prefs_path=Path(root)/'prefs.json', backup_dir=Path(root)/'backup', reader=FakeReader())
            self.addCleanup(b.shutdown)
            b._on_read_finished({'ok': True, 'snapshot': s})
            self.assertTrue(b.gpa6Debounce['available'])
            self.assertTrue(b.gpa6Debounce['checked'])
            b.setGpa6Debounce(False)
            self.assertTrue(b.gpa6Debounce['changed'])
            self.assertFalse(t.writes)
            b.resetGpa6DebounceDraft()
            self.assertFalse(b.gpa6Debounce['changed'])
            b.setGpa6Debounce(False)
            with mock.patch.object(debounce, 'apply', side_effect=lambda s, v, d: actual(s, v, d, f, sleep=t.finish)):
                b.applyGpa6Debounce()
                deadline = time.monotonic() + 5
                while b.busy and time.monotonic() < deadline:
                    app.processEvents();time.sleep(.005)
                self.assertFalse(b.busy)
                self.assertFalse(b.gpa6Debounce['checked'])
                self.assertFalse(b.gpa6Debounce['changed'])
            self.assertEqual(t.writes, [(13, record(False))])
            b.invalidate_snapshot()
            self.assertFalse(b.gpa6Debounce['available'])
