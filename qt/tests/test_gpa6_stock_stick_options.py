"""Exact standard 03/13 frames, private readback, native-only and no unsafe retry."""
from pathlib import Path
import tempfile
import unittest
import synthetic
from test_gpa6_rebound import RbcfTransport, record as rbcf_record
from test_gpa6_debounce import record as dbcf_record
from vader5qt import gpa6_debounce, gpa6_rebound, gpa6_sticks, gpa6_stick_options, service, compat, input_service


class NativeTransport(RbcfTransport):
    def __init__(self, *, private=True):
        super().__init__()
        self.private = private
        self.capabilities = 0x70
        self.live = 0x70
        self.report_suffix = bytes((0, 0, 15, 0, 0, 0))
        self.ack = None
        self.drop_ack = False
        self.other_change = False
        self.mismatch = False
        self.native_writes = []
        if not private:
            self.blocks.pop(13)
            self.blocks.pop(14)

    def _handle(self, command, payload):
        if command == 0x03:
            assert payload == b''
            value = self.live
            if self.private:
                value = ((0x10 if self.blocks[13][5] else 0) | 0x20 |
                         (0x40 if self.blocks[14][5] else 0))
            if self.mismatch:
                value ^= 0x10
            self._push(synthetic.normal_reply(command, bytes((self.capabilities, value)) + self.report_suffix))
        elif command == 0x13:
            selector, value = payload
            assert selector in (5, 7) and value in (0, 1)
            self.native_writes.append(payload)
            if self.private:
                kind, encode = (13, dbcf_record) if selector == 5 else (14, rbcf_record)
                self.held = encode(bool(value))
                self.blocks[kind] = encode(bool(self.blocks[kind][5]), 1)
            else:
                bit = 0x10 if selector == 5 else 0x40
                self.live = self.live | bit if value else self.live & ~bit
                if self.other_change:
                    self.live ^= 0x40 if selector == 5 else 0x10
            if not self.drop_ack:
                self._push(synthetic.normal_reply(command, bytes((value if self.ack is None else self.ack,))))
        else:
            super()._handle(command, payload)


def setup(**kw):
    t = NativeTransport(**kw)
    f = synthetic.session_factory(t)
    s = service.read_device_snapshot(receiver_factory=f)
    return t, f, s


class StockStickOptions(unittest.TestCase):
    def test_exact_native_write_verifies_pending_private_record_and_other_bit(self):
        t, f, s = setup()
        self.assertEqual(s.stock_stick_options, b'\x70\x70\0\0\x0f\0\0\0')
        self.assertEqual(s.dbcf.route, 'native-verified')
        with tempfile.TemporaryDirectory() as root:
            fresh = gpa6_debounce.apply(s, False, root, f, sleep=t.finish)
            self.assertEqual(fresh.dbcf.raw, dbcf_record(False))
            self.assertEqual(fresh.rbcf, s.rbcf)
            self.assertEqual(fresh.stock_stick_options[1], 0x60)
            final = gpa6_rebound.apply(fresh, False, root, f, sleep=t.finish)
            self.assertEqual(final.stock_stick_options[1], 0x20)
            self.assertEqual(len(list(Path(root).glob('*-before-*.json'))), 2)
        self.assertEqual(t.native_writes, [b'\x05\0', b'\x07\0'])
        self.assertFalse(t.writes)
        self.assertEqual(t.commits, 0)
        self.assertFalse(t.saves)
        frames = [frame for frame in t.sent if frame[3] in (0x03, 0x13)]
        self.assertIn(b'\0\x5a\xa5\x03\x02' + bytes(27) + b'\x05', frames)
        self.assertIn(b'\0\x5a\xa5\x13\x04\x05\x00' + bytes(25) + b'\x1c', frames)
        self.assertIn(b'\0\x5a\xa5\x13\x04\x07\x00' + bytes(25) + b'\x1e', frames)

    def test_identical_radio_reports_are_separated_by_read_only_barrier(self):
        class DedupTransport(NativeTransport):
            previous = None
            def send(self, data):
                frame = bytes(data)
                if frame == self.previous:
                    return  # radio silently suppresses identical report
                self.previous = frame
                super().send(data)
        t = DedupTransport()
        f = synthetic.session_factory(t)
        s = service.read_device_snapshot(receiver_factory=f)
        with f(s.config.device) as receiver:
            first = gpa6_stick_options._read_report(receiver)
            second = gpa6_stick_options._read_report(receiver)
            self.assertEqual(first, second)
            self.assertEqual([cmd for cmd,_ in t.commands][-3:], [0x03,0x07,0x03])
        with tempfile.TemporaryDirectory() as root:
            fresh = gpa6_debounce.apply(s,False,root,f,sleep=t.finish)
        self.assertFalse(fresh.dbcf.enabled)
        self.assertEqual(t.native_writes,[b'\x05\0'])
        self.assertFalse(t.writes)

    def test_native_only_has_no_private_persistence_claim(self):
        t, f, s = setup(private=False)
        self.assertEqual(s.dbcf.route, 'native-live')
        self.assertIsNone(s.dbcf.fingerprint)
        with tempfile.TemporaryDirectory() as root:
            result = gpa6_sticks.apply(s, None, {}, False, False, root, f, sleep=lambda _:None)
        self.assertFalse(result.failed)
        self.assertEqual(result.completed, ('jitter', 'rebound'))
        self.assertEqual(result.snapshot.stock_stick_options[1], 0x20)
        self.assertEqual(result.snapshot.dbcf.route, 'native-live')
        self.assertEqual(t.native_writes, [b'\x05\0', b'\x07\0'])
        self.assertFalse(t.writes)
        self.assertFalse(t.saves)

    def test_native_combined_axes_then_filters(self):
        t, f, s = setup()
        m = input_service.read_gpa6_input(s, f)
        changes = {1:{'invertX':not m.curves[0].view()['invertX']}}
        with tempfile.TemporaryDirectory() as root:
            result = gpa6_sticks.apply(s,m,changes,False,False,root,f,sleep=t.finish)
        self.assertFalse(result.failed)
        self.assertEqual(result.completed, ('axes','jitter','rebound'))
        self.assertEqual([kind for kind,_ in t.writes], [5])
        self.assertEqual(t.native_writes, [b'\x05\0',b'\x07\0'])

    def test_malformed_native_capability_and_disagreement_do_not_fall_back(self):
        for case in ('capability','padding','mismatch'):
            t = NativeTransport()
            if case == 'capability': t.capabilities = 0x30
            if case == 'padding': t.report_suffix = b'\x01\x00\x0f\x00\x00\x00'
            if case == 'mismatch': t.mismatch = True
            f = synthetic.session_factory(t)
            s = service.read_device_snapshot(receiver_factory=f)
            self.assertIsNone(s.dbcf)
            with tempfile.TemporaryDirectory() as root, self.assertRaises(compat.protocol.DeviceError):
                gpa6_debounce.apply(s,False,root,f)
            self.assertFalse(t.native_writes)
            self.assertFalse(t.writes)

    def test_failed_or_ambiguous_write_never_retries_or_uses_private_write(self):
        for case in ('wrong_ack','lost_ack','save_failed','not_settled','other_bit'):
            t, f, s = setup(private=case != 'other_bit')
            if case == 'wrong_ack': t.ack = 1
            if case == 'lost_ack': t.drop_ack = True
            if case == 'save_failed': t.failure = True
            if case == 'other_bit': t.other_change = True
            with tempfile.TemporaryDirectory() as root, self.assertRaises(compat.protocol.DeviceError):
                gpa6_debounce.apply(s,False,root,f,sleep=(lambda _:None) if case == 'not_settled' else t.finish)
            self.assertEqual(t.native_writes,[b'\x05\0'])
            self.assertFalse(t.writes)
            self.assertFalse(t.saves)

    def test_stale_native_snapshot_and_access_fail_before_write(self):
        for case in ('slot','owner','other_bit','capability_lost'):
            t, f, s = setup(private=False)
            if case == 'slot': t.slot=1
            if case == 'owner': t.deny_access=True
            if case == 'other_bit': t.live ^= 0x40
            if case == 'capability_lost': t.capabilities=0
            with tempfile.TemporaryDirectory() as root,self.assertRaises(compat.protocol.DeviceError):
                gpa6_debounce.apply(s,False,root,f)
            self.assertFalse(t.native_writes)
            self.assertFalse(t.writes)
