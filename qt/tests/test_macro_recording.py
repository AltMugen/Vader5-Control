"""Offline recording tests. Every vendor packet goes to synthetic transport."""
from dataclasses import replace
from threading import Event
import unittest

import synthetic
from test_gpa6_vibration import FeedbackTransport
from vader5qt import compat, macro_recording as rec, service

DeviceError = compat.protocol.DeviceError


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


def notice(text):
    return synthetic.normal_reply(rec.CMD_NOTICE, text.encode('ascii'))


def altered(frame, offset, value, correct_checksum=True):
    changed = bytearray(frame)
    changed[offset] = value
    if correct_checksum:
        changed[31] = sum(changed[2:31]) & 255
    return bytes(changed)


class RecordingTransport(FeedbackTransport):
    def __init__(self, frames=(), **options):
        super().__init__()
        self.clock = Clock()
        self.frames = tuple(frames)
        self.options = options
        self.event_commands = []
        self.recording = False
        self.disconnect_pending = False
        self.stop_event = Event()

    def _handle(self, command, payload):
        if command != rec.CMD_EVENTS:
            if command == 0x10 and self.options.get('claim'):
                self._push(synthetic.normal_reply(0x10, bytes((1, 0, 0, 0, 1))))
                return
            return super()._handle(command, payload)
        self.event_commands.append(payload)
        ack = synthetic.normal_reply(command, b'')
        if payload == rec.DISABLE:
            self.recording = False
            if len(self.event_commands) == 1 and self.options.get('stale'):
                self._push(notice('KEY_DOWN GP_X'))
            if len(self.event_commands) == 3 and self.options.get('stop_timeout'):
                return
            self._push(ack)
            if len(self.event_commands) == 1 and self.options.get('stale'):
                self._push(notice('KEY_UP GP_X'))
            if len(self.event_commands) == 3 and self.options.get('slot_after'):
                self.slot = 1
        elif payload == rec.ENABLE:
            self.recording = True
            if self.options.get('early') and self.frames:
                self._push(self.frames[0])
            if not self.options.get('enable_timeout'):
                if self.options.get('enable_error'):
                    ack = altered(ack, 3, 0)
                self._push(ack)
            for frame in self.frames[1 if self.options.get('early') else 0:]:
                self._push(frame)
            if self.options.get('disconnect'):
                self.disconnect_pending = True
        else:
            raise AssertionError('unexpected key command')

    def receive(self, timeout):
        self.clock.sleep(0.005)
        if self.disconnect_pending and self.recording and not self.queue:
            self.disconnect_pending = False
            raise DeviceError('rgb_missing')
        if self.recording and not self.queue and self.options.get('stop_when_empty'):
            self.stop_event.set()
        return super().receive(timeout)


def prepare(frames=(), **options):
    tr = RecordingTransport(frames, **options)
    factory = synthetic.session_factory(tr)
    snapshot = service.read_device_snapshot(receiver_factory=factory)
    tr.commands.clear()
    tr.sent.clear()
    return tr, factory, snapshot


def run(tr, factory, snapshot, **kwargs):
    return rec.record(snapshot, duration=kwargs.pop('duration', .3), receiver_factory=factory,
                      monotonic=tr.clock, sleep=tr.clock.sleep, **kwargs)


class RecorderTests(unittest.TestCase):
    def assert_no_configuration_writes(self, tr):
        self.assertFalse(tr.writes)
        self.assertFalse(tr.saves)
        self.assertNotIn(0xa4, [command for command, _ in tr.commands])
        self.assertNotIn(0xa7, [command for command, _ in tr.commands])

    def test_record_early_notice_and_numbered_reports(self):
        frames = [notice('KEY_DOWN GP_A'), b'\x00' + notice('KEY_DOWN GP_THL'),
                  notice('PAIR_CLEARED'), notice('KEY_UP GP_A'), notice('KEY_UP GP_THL')]
        tr, factory, snapshot = prepare(frames, early=True, stale=True)
        result = run(tr, factory, snapshot)
        self.assertEqual([(x['event'], x['action']['code']) for x in result],
                         [(0, 0), (0, 8), (1, 0), (1, 8)])
        self.assertTrue(all(x['action']['type'] == 0 for x in result))
        self.assertEqual(result[0]['time'], 0)
        self.assertEqual(sorted(x['time'] for x in result), [x['time'] for x in result])
        self.assertEqual(tr.event_commands, [rec.DISABLE, rec.ENABLE, rec.DISABLE])
        self.assertFalse(tr.recording)
        self.assert_no_configuration_writes(tr)

    def test_triggers_full_scale_and_directions(self):
        frames = [notice(x) for x in ('KEY_DOWN GP_LT', 'KEY_UP GP_LT',
                                    'KEY_DOWN GP_RT', 'KEY_UP GP_RT',
                                    'KEY_DOWN GP_DPAD_RIGHT', 'KEY_UP GP_DPAD_RIGHT')]
        tr, factory, snapshot = prepare(frames)
        result = run(tr, factory, snapshot)
        self.assertEqual([(x['action']['type'], x['action']['code']) for x in result],
                         [(44, 255), (44, 255), (45, 255), (45, 255), (0, 13), (0, 13)])
        self.assert_no_configuration_writes(tr)

    def test_cancellation_and_empty(self):
        tr, factory, snapshot = prepare([notice('KEY_DOWN GP_B'), notice('KEY_UP GP_B')],
                                        stop_when_empty=True)
        result = run(tr, factory, snapshot, cancel=tr.stop_event, duration=10)
        self.assertEqual(len(result), 2)
        self.assertTrue(tr.stop_event.is_set())
        self.assertLess(tr.clock(), 1)
        self.assertEqual(tr.event_commands[-1], rec.DISABLE)
        tr, factory, snapshot = prepare()
        self.assertEqual(run(tr, factory, snapshot), ())
        cancel = Event(); cancel.set()
        tr.event_commands.clear()
        self.assertEqual(run(tr, factory, snapshot, cancel=cancel), ())
        self.assertFalse(tr.event_commands)

    def test_limit_balanced(self):
        frames = [notice(x) for _ in range(17) for x in ('KEY_DOWN GP_A', 'KEY_UP GP_A')]
        tr, factory, snapshot = prepare(frames)
        result = run(tr, factory, snapshot)
        self.assertEqual(len(result), 32)
        self.assertFalse(tr.recording)

    def test_malformed_or_unbalanced_no_partial(self):
        good = notice('KEY_DOWN GP_A')
        for frames in (
            [notice('KEY_UP GP_A')],
            [good, good],
            [good],
            [notice('KEY_DOWN GP_M1')],
            [notice('KEY_DOWN  GP_A')],
            [altered(good, 7, 0)],
            [altered(good, 4, 1)],
            [altered(good, 31, good[31] ^ 1, False)],
            [good[:-1]],
            [b'\x01' + good],
        ):
            with self.subTest(frames=frames):
                tr, factory, snapshot = prepare(frames)
                with self.assertRaises(DeviceError):
                    run(tr, factory, snapshot)
                self.assertEqual(tr.event_commands[-1], rec.DISABLE)
                self.assertFalse(tr.recording)
                self.assert_no_configuration_writes(tr)

    def test_limit_unbalanced(self):
        frames = [notice(x) for _ in range(15) for x in ('KEY_DOWN GP_A', 'KEY_UP GP_A')]
        frames += [notice('KEY_DOWN GP_A'), notice('KEY_DOWN GP_B')]
        tr, factory, snapshot = prepare(frames)
        with self.assertRaisesRegex(DeviceError, 'held buttons'):
            run(tr, factory, snapshot)
        self.assertFalse(tr.recording)

    def test_ack_timeout_rejected_and_disconnect(self):
        for option in ('enable_timeout', 'enable_error', 'disconnect', 'stop_timeout'):
            with self.subTest(option=option):
                tr, factory, snapshot = prepare(**{option: True})
                with self.assertRaises(DeviceError):
                    run(tr, factory, snapshot)
                self.assertEqual(tr.event_commands, [rec.DISABLE, rec.ENABLE, rec.DISABLE])
                self.assert_no_configuration_writes(tr)

    def test_scope_and_protocol_gate(self):
        tr, factory, snapshot = prepare()
        with self.assertRaises(DeviceError):
            run(tr, factory, replace(snapshot, dialect='legacy'))
        self.assertEqual(tr.event_commands, [])
        tr.slot = 1
        with self.assertRaises(DeviceError):
            run(tr, factory, snapshot)
        self.assertEqual(tr.event_commands, [])
        tr, factory, snapshot = prepare(slot_after=True)
        with self.assertRaises(DeviceError):
            run(tr, factory, snapshot)
        self.assertEqual(tr.event_commands, [rec.DISABLE, rec.ENABLE, rec.DISABLE])
        tr, factory, snapshot = prepare(claim=True)
        with self.assertRaises(DeviceError):
            run(tr, factory, snapshot)
        self.assertEqual(tr.event_commands, [])

    def test_wrong_endpoint_before_open_event_stream(self):
        tr, factory, snapshot = prepare()
        def wrong_endpoint(device=None):
            session = factory(device)
            session.device = 'different-receiver'
            return session
        with self.assertRaises(DeviceError):
            run(tr, wrong_endpoint, snapshot)
        self.assertEqual(tr.event_commands, [])

    def test_cancel_during_enable_ack_or_duration_cutoff_returns_no_late_events(self):
        # The first queued notice arrives at 5ms. The deadline is earlier;
        # ACK is still awaited/checked and the stream is disabled.
        frames = [notice('KEY_DOWN GP_A'), notice('KEY_UP GP_A')]
        tr, factory, snapshot = prepare(frames, early=True)
        self.assertEqual(run(tr, factory, snapshot, duration=.001), ())
        self.assertEqual(tr.event_commands, [rec.DISABLE, rec.ENABLE, rec.DISABLE])
        self.assertFalse(tr.recording)
        self.assert_no_configuration_writes(tr)

    def test_duration_validation(self):
        tr, factory, snapshot = prepare()
        for duration in (0, -1, 31, float('nan'), float('inf'), True):
            with self.subTest(duration=duration), self.assertRaises(ValueError):
                run(tr, factory, snapshot, duration=duration)
        self.assertFalse(tr.event_commands)


if __name__ == '__main__':
    unittest.main()
