"""Synthetic HCFG exact record/guard and explicit four-channel test, no HID."""
from dataclasses import replace
from pathlib import Path
import json, tempfile, time, unittest
from unittest import mock
import synthetic
from test_gpa6_vibration import FeedbackTransport
from vader5qt import gpa6_vibration as vibration, service, compat


def record(policy=0):
    return b'HCFG\x01' + bytes((policy, 0, 0))


class HcfgTransport(FeedbackTransport):
    def __init__(self, raw=record()):
        super().__init__()
        if raw is not None:
            self.blocks[12] = raw
        self.reject_commit = False
        self.bad_hcfg_readback = False
        self.fail_pulse = False
        self.fail_stop = False
        self.stop_attempts = 0

    def _handle(self, command, payload):
        if command == 0xa4 and payload[:1] == b'\x02' and self.stage and self.stage['id'] == 12:
            if self.reject_commit or self.switch_at_commit:
                self.commits += 1
                self.stage = None
                if self.switch_at_commit:
                    self.slot = 1
                self._push(synthetic.v21_reply(0xa4, bytes((2, 4, 12, self.slot)) + bytes(6)))
                return
            super()._handle(command, payload)
            if self.bad_hcfg_readback:
                self.blocks[12] = record((self.blocks[12][5] + 1) % 4)
            return
        if command == 0x12:
            self.pulses.append(payload)
            if payload == bytes(4):
                self.stop_attempts += 1
                if self.fail_stop:
                    raise OSError('synthetic stop failure')
            elif self.fail_pulse:
                raise OSError('synthetic pulse failure')
            return
        super()._handle(command, payload)


def setup(raw=record()):
    transport = HcfgTransport(raw)
    factory = synthetic.session_factory(transport)
    snap = service.read_device_snapshot(receiver_factory=factory)
    before = vibration.read_motors(snap, factory)
    transport.commands.clear()
    return transport, factory, snap, before


class HcfgTests(unittest.TestCase):
    def test_exact_record_and_explicit_restore_no_a7(self):
        t,f,s,b=setup()
        self.assertEqual(b.source.policy,0)
        mapping=t.blocks[5];hapt=t.blocks[6]
        with tempfile.TemporaryDirectory() as root:
            written=vibration.apply_source(s,b,2,root,f)
            self.assertEqual(written.result.source.raw, record(2))
            self.assertEqual(written.snapshot.state_token,s.state_token)
            self.assertFalse(written.save_requested)
            backup=json.loads(written.backup.read_text())
            self.assertEqual(bytes.fromhex(backup['raw']),record(0))
            self.assertEqual(backup['profile'],s.config.profile)
            self.assertEqual(t.writes,[(12,record(2))]);self.assertFalse(t.saves)
            # Restore only with the fresh same-scope readback, not an automatic retry.
            restored=vibration.apply_source(written.snapshot,written.result,0,root,f)
            self.assertEqual(restored.result.source.raw,record())
        self.assertEqual(t.blocks[5],mapping);self.assertEqual(t.blocks[6],hapt)
        self.assertEqual(t.writes,[(12,record(2)),(12,record())]);self.assertFalse(t.saves)

    def test_unknown_capability_does_not_enable_write_or_four(self):
        for raw in (None,b'bad',b'HCFG\x02\x00\x00\x00',b'HCFG\x01\x04\x00\x00',b'HCFG\x01\x00\x00\x01'):
            with self.subTest(raw=raw):
                t,f,s,b=setup(raw);self.assertIsNone(b.source)
                with self.assertRaises(compat.protocol.DeviceError):vibration.apply_source(s,b,1,None,f)
                with self.assertRaises(compat.protocol.DeviceError):vibration.pulse_four(s,b,1,2,3,4,f,sleep=lambda _:None)
                self.assertFalse(t.writes);self.assertFalse(t.pulses)
        t,f,s,b=setup()
        for bad in (replace(s,dialect='legacy'),replace(s,lsta=replace(s.lsta,flags=0)),replace(s,info={**s.info,'firmware_value':0x7154})):
            self.assertFalse(vibration.hcfg_qualifies(bad))
            with self.assertRaises(compat.protocol.DeviceError):vibration.pulse_four(bad,b,1,2,3,4,f,sleep=lambda _:None)

    def test_legacy_read_and_unknown_qualification_never_open_hcfg_session(self):
        t,f,s,b=setup()
        for bad in (replace(s,dialect='legacy'),replace(s,info={**s.info,'firmware_value':0x7154})):
            with mock.patch.object(vibration.compat.lighting,'Receiver',side_effect=AssertionError('unexpected transport')) as factory:
                with self.assertRaises(compat.protocol.DeviceError):vibration.read_motors(bad)
                with self.assertRaises(compat.protocol.DeviceError):vibration.apply_source(bad,b,1)
                with self.assertRaises(compat.protocol.DeviceError):vibration.pulse_four(bad,b,1,2,3,4)
                factory.assert_not_called()
        # Stock-like GPA6 lacks validated LSTA; existing XMUL read remains but kind12 is not queried.
        t,f,s,b=setup();t.blocks[11]=synthetic.lsta_bytes(owner=1,flags=0);stock=service.read_device_snapshot(receiver_factory=f);t.commands.clear()
        self.assertIsNone(vibration.read_motors(stock,f).source)
        self.assertFalse(any(c==0xa3 and p[1:2]==b'\x0c' for c,p in t.commands))

    def test_refuse_stale_slot_access_dirty_backup_invalid_policy(self):
        for case in ('slot','stale','denied','dirty','backup','policy'):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as root:
                t,f,s,b=setup();policy=1
                if case=='slot':t.slot=1
                elif case=='stale':t.blocks[12]=record(3)
                elif case=='denied':t.deny_access=True
                elif case=='dirty':s=replace(s,lsta=replace(s.lsta,dirty=True))
                elif case=='policy':policy=True
                manager=mock.patch.object(vibration,'_hcfg_backup',side_effect=OSError('synthetic backup error')) if case=='backup' else mock.patch.object(vibration,'time',vibration.time)
                with manager,self.assertRaises((compat.protocol.DeviceError,OSError)):
                    vibration.apply_source(s,b,policy,root,f)
                self.assertFalse(t.writes);self.assertFalse(t.saves)
                self.assertFalse([x for x in t.commands if x[0]==0xa4])

    def test_precommit_abort_vs_generation_reject_and_corrupt_readback(self):
        for case in ('switch_before_commit','switch_at_commit','reject_commit','bad_hcfg_readback'):
            with self.subTest(case=case),tempfile.TemporaryDirectory() as root:
                t,f,s,b=setup();setattr(t,case,True)
                with self.assertRaises(compat.protocol.DeviceError):vibration.apply_source(s,b,2,root,f)
                self.assertFalse(t.saves);self.assertEqual(len(list(Path(root).glob('hcfg-before-*'))),1)
                self.assertEqual(t.aborts,1 if case=='switch_before_commit' else 0)
                self.assertEqual(len(t.writes),1 if case=='bad_hcfg_readback' else 0)
                self.assertLessEqual(t.commits,1)

    def test_four_pulse_payload_and_stop_even_on_failures(self):
        t,f,s,b=setup();times=[]
        vibration.pulse_four(s,b,30,60,100,1,f,sleep=times.append)
        payload=bytes((77,153,255,3));self.assertEqual(t.pulses,[payload]*5+[bytes(4)]*3);self.assertEqual(times,[.05]*5)
        wire=[p for p in t.sent if p[3]==0x12]
        self.assertEqual(wire[0][1:9],bytes((0x5a,0xa5,0x12,6))+payload)
        self.assertEqual(wire[0][-1],sum(wire[0][3:32])&255)
        for fail in ('fail_pulse','fail_stop'):
            t,f,s,b=setup();setattr(t,fail,True)
            with self.assertRaises((compat.protocol.DeviceError,OSError)):
                vibration.pulse_four(s,b,1,2,3,4,f,sleep=lambda _:None)
            self.assertEqual(t.stop_attempts,3);self.assertEqual(t.pulses[-3:],[bytes(4)]*3)
        for stale in ('denied','record','slot'):
            t,f,s,b=setup()
            if stale=='denied':t.deny_access=True
            elif stale=='record':t.blocks[12]=record(2)
            else:t.slot=1
            with self.assertRaises(compat.protocol.DeviceError):vibration.pulse_four(s,b,1,2,3,4,f,sleep=lambda _:None)
            self.assertFalse(t.pulses)

    def test_raw_write_guard_requires_record_and_precommit(self):
        t,f,s,b=setup()
        with f(s.config.device) as receiver:
            for raw,before,guard in [(record(),None,None),(record(3),b.source.fingerprint,None),(b'bad',b.source.fingerprint,lambda:None)]:
                with self.assertRaises(ValueError):receiver.write_ram_gpa6(12,raw,0,expected_before=before,before_commit=guard)
        self.assertFalse(t.writes)


class BridgeTests(unittest.TestCase):
    def test_source_draft_scope_and_explicit_apply(self):
        from PySide6.QtCore import QCoreApplication
        from test_tester_settings import FakeReader
        from vader5qt.bridge import Bridge
        app=QCoreApplication.instance() or QCoreApplication([])
        actual_read=vibration.read_motors;actual_apply=vibration.apply_source
        t,f,s,b=setup()
        with tempfile.TemporaryDirectory() as root:
            bridge=Bridge(prefs_path=Path(root)/'prefs.json',backup_dir=Path(root)/'backup',reader=FakeReader())
            bridge._on_read_finished({'ok':True,'snapshot':s})
            def wait():
                deadline=time.monotonic()+5
                while bridge.busy and time.monotonic()<deadline:app.processEvents();time.sleep(.005)
                self.assertFalse(bridge.busy)
            self.assertFalse(bridge.gpa6SourceAvailable)
            with mock.patch.object(vibration,'read_motors',side_effect=lambda s:actual_read(s,f)),mock.patch.object(vibration,'apply_source',side_effect=lambda s,b,p,d:actual_apply(s,b,p,d,f)) as apply:
                bridge.readMotors();wait();self.assertTrue(bridge.gpa6SourceAvailable);self.assertEqual(bridge.gpa6SourcePolicy,0)
                self.assertTrue(bridge.gpa6FourTestAvailable)
                bridge.applyGpa6Source();apply.assert_not_called()
                bridge.setGpa6MotorStrength(6,43);self.assertFalse(bridge.gpa6SourceWritable)
                bridge.setGpa6SourcePolicy(2);self.assertFalse(bridge.gpa6SourcePending)
                bridge.resetGpa6MotorDraft();bridge.setGpa6SourcePolicy(3);self.assertTrue(bridge.gpa6SourcePending)
                self.assertEqual(bridge.gpa6SourceStoredPolicy,0);self.assertFalse(t.writes)
                bridge.setGpa6MotorStrength(6,33);self.assertFalse(bridge.gpa6MotorPending)
                bridge.applyGpa6Source();wait();apply.assert_called_once();self.assertEqual(bridge.gpa6SourcePolicy,3);self.assertFalse(bridge.gpa6SourcePending)
                bridge.setGpa6SourcePolicy(1);bridge.invalidate_snapshot();self.assertFalse(bridge.gpa6SourceAvailable);self.assertFalse(bridge.gpa6FourTestAvailable)
                bridge.applyGpa6Source();apply.assert_called_once();self.assertEqual(t.writes,[(12,record(3))])
            bridge.shutdown()
