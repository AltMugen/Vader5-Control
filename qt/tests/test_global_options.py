"""Synthetic global A0 operations only, no real HID or controller settings."""
from dataclasses import replace
from pathlib import Path
import struct
import tempfile
import time
import unittest
from unittest.mock import patch
from test_gpa6_vibration import FeedbackTransport
from vader5qt import global_options as options, access_service, service, compat
import synthetic


def global_fixture(slot=0):
    raw=bytearray(range(82))
    raw[0]=1; raw[1]=slot
    for entry in options.OPTIONS.values():
        if entry.boolean: raw[entry.offset]=0
    raw[5]=0; raw[45]=10; raw[41]=1; raw[54]=1; raw[49]=1
    return bytes(raw)


class GlobalTransport(FeedbackTransport):
    def __init__(self):
        super().__init__()
        self.blocks[1]=global_fixture()
        self.global_commands=[]
        self.claimed=False
        self.fail_at=0
        self.failure=''
        self.mapping_delta=0

    def _handle(self, command, payload):
        if command==0x10:
            self._push(synthetic.normal_reply(command,bytes((self.claimed,0,0,0,int(bool(self.blocks.get(1,global_fixture())[49]))))))
        elif command==0xa1:
            checksums=[111,222,333,444,access_service._global_crc(self.blocks.get(1,global_fixture()))]
            checksums[self.slot]=struct.unpack_from('<H',self.blocks[5],2)[0] ^ self.mapping_delta
            self._push(synthetic.normal_reply(command,bytes((self.slot,))+struct.pack('<5H',*checksums)))
        elif command==0xa0:
            self.global_commands.append(payload)
            opt=next(v for v in options.OPTIONS.values() if v.key==payload[0])
            fail=len(self.global_commands)==self.fail_at
            raw=bytearray(self.blocks[1])
            if not (fail and self.failure=='ignored'):
                raw[opt.offset]=payload[1]
            if fail and self.failure=='other': raw[22]^=1
            self.blocks[1]=bytes(raw)
            if fail and self.failure=='mapping': self.mapping_delta=1
            if fail and self.failure=='claim': self.claimed=True
            if fail and self.failure=='slot': self.slot=1
            if not (fail and self.failure=='timeout'):
                self._push(synthetic.normal_reply(command,bytes((0,0x26 if fail and self.failure=='ack' else payload[0]))))
        else:
            super()._handle(command,payload)


def setup(transport=None):
    t=transport or GlobalTransport()
    factory=synthetic.session_factory(t)
    snap=service.read_device_snapshot(receiver_factory=factory)
    t.commands.clear()
    return t,factory,snap


class GlobalTests(unittest.TestCase):
    def test_exact_record_read_and_all_writes_only_selected_bytes(self):
        t,f,s=setup()
        self.assertEqual(s.global_raw,t.blocks[1]); self.assertTrue(options.editable(s))
        self.assertEqual(options.view(s.global_raw)['sleepMinutes']['value'],0)
        self.assertEqual(options.view(s.global_raw)['stickBits']['value'],10)
        original=t.blocks[1]
        changes={'quickSwitch':True,'localMapping':True,'autoCenter':False,'sleepMinutes':255,
                 'stickBits':12,'xinputHome':False,'thirdParty':False}
        with tempfile.TemporaryDirectory() as root:
            result=options.apply(s,changes,root,f)
            self.assertEqual(result.backup.read_bytes(),original)
            self.assertEqual(result.confirmed,tuple(options.OPTIONS))
            expected=bytearray(original)
            for k,v in changes.items(): expected[options.OPTIONS[k].offset]=int(v)
            self.assertEqual(t.blocks[1],bytes(expected))
            self.assertEqual(result.snapshot.global_raw,bytes(expected))
            self.assertEqual(result.snapshot.state_token[:-1],s.state_token[:-1])
            self.assertEqual(result.snapshot.state_token[-1],access_service._global_crc(expected))
            self.assertFalse(result.snapshot.info['access'].enabled)
            self.assertEqual(t.global_commands,[b'\x14\x01',b'\x17\x01',b'\x19\x00',b'\x20\xff',b'\x22\x0c',b'\x26\x00',b'\x25\x00'])
            self.assertFalse(t.saves); self.assertFalse(t.writes)
            self.assertNotIn(0xa7,[cmd for cmd,_ in t.commands]); self.assertNotIn(0x11,[cmd for cmd,_ in t.commands])

    def test_noop_invalid_unknown_and_custom_sleep_preserved(self):
        t=GlobalTransport(); raw=bytearray(t.blocks[1]); raw[6]=3; raw[5]=42; raw[45]=77; raw[49]=2; t.blocks[1]=bytes(raw)
        t,f,s=setup(t)
        data=options.view(s.global_raw)
        self.assertFalse(data['quickSwitch']['supported']); self.assertFalse(data['stickBits']['supported']); self.assertFalse(data['thirdParty']['supported'])
        self.assertEqual(data['sleepMinutes']['value'],42)
        with tempfile.TemporaryDirectory() as root:
            for change in ({'quickSwitch':True},{'stickBits':10},{'thirdParty':False},{'autoCenter':1},{'sleepMinutes':42},
                           {'sleepMinutes':256},{'stickBits':7},{'reportRate':1000}):
                with self.subTest(change=change),self.assertRaises(compat.protocol.DeviceError):options.apply(s,change,root,f)
            self.assertFalse(t.global_commands)
            self.assertIsNone(options.apply(s,{'localMapping':False},root,f).backup)
            result=options.apply(s,{'localMapping':True},root,f)
            self.assertEqual(result.snapshot.global_raw[5],42);self.assertEqual(result.snapshot.global_raw[6],3)
            self.assertEqual(result.snapshot.global_raw[45],77); self.assertEqual(result.snapshot.global_raw[49],2)

    def test_qualified_current_sleep_default_and_choices(self):
        t,f,s=setup()
        for value in options.SLEEP_CHOICES:
            with tempfile.TemporaryDirectory() as root:
                out=options.apply(s,{'sleepMinutes':value},root,f)
                self.assertEqual(out.snapshot.global_raw[5],value)
                s=out.snapshot
        self.assertEqual(options.SLEEP_CHOICES,(0,1,5,15,60,180,255))
        self.assertFalse(t.saves)

    def test_stale_claim_invalid_scope_backup_fail_closed(self):
        for failure in ('slot','identity','global','owner','backup','backup_race','unknown'):
            t,f,s=setup()
            if failure=='slot': t.slot=1
            if failure=='identity': t.versions=(22,111,10)
            if failure=='global': q=bytearray(t.blocks[1]);q[32]^=1;t.blocks[1]=bytes(q)
            if failure=='owner': t.claimed=True
            if failure=='unknown': s=replace(s,lsta=None)
            original=options._backup
            def raced(*args):
                result=original(*args);t.claimed=True;return result
            from contextlib import nullcontext
            guard=patch.object(options,'_backup',side_effect=OSError('full')) if failure=='backup' else patch.object(options,'_backup',side_effect=raced) if failure=='backup_race' else nullcontext()
            with tempfile.TemporaryDirectory() as root,guard,self.subTest(failure=failure),self.assertRaises((compat.protocol.DeviceError,OSError)):
                options.apply(s,{'quickSwitch':True},root,f)
            self.assertFalse(t.global_commands)

    def test_partial_error_all_remaining_changes_stopped_no_retry(self):
        for failure in ('ignored','ack','other','mapping','slot','claim','timeout'):
            t,f,s=setup();t.fail_at=2;t.failure=failure
            with tempfile.TemporaryDirectory() as root,self.subTest(failure=failure),self.assertRaises(options.GlobalApplyError) as error:
                options.apply(s,{'quickSwitch':True,'localMapping':True,'stickBits':12},root,f)
            self.assertEqual(error.exception.confirmed,('quickSwitch',)); self.assertEqual(error.exception.total,3)
            self.assertTrue(error.exception.uncertain)
            self.assertEqual(t.global_commands,[b'\x14\x01',b'\x17\x01'])
            self.assertFalse(t.saves);self.assertFalse(t.writes)

    def test_missing_unknown_capability_and_old_snapshot(self):
        t=GlobalTransport();t.blocks.pop(1)
        t,f,s=setup(t)
        self.assertFalse(options.record_supported(s));self.assertIsNone(s.global_raw)
        self.assertFalse(t.global_commands)
        t=GlobalTransport();t.blocks[11]=synthetic.lsta_bytes(flags=0)
        t,f,s=setup(t)
        self.assertFalse(options.qualifies(s));self.assertIsNone(s.global_raw)
        self.assertNotIn(1,s.probes)

    def test_bridge_dynamic_legacy_then_gpa6_and_no_auto_writes(self):
        from PySide6.QtCore import QCoreApplication
        from test_tester_settings import FakeReader,hardware_state
        from vader5qt.bridge import Bridge
        from vader5qt import input_service
        app=QCoreApplication.instance() or QCoreApplication([])
        t,f,s=setup()
        legacy=replace(s,dialect='legacy',info={**s.info,'dialect':'legacy','firmware_value':0x7154},
                       probes={},capabilities=None,lsta=None,state_token=None,global_raw=None)
        with tempfile.TemporaryDirectory() as root:
            bridge=Bridge(prefs_path=Path(root)/'prefs',backup_dir=Path(root)/'backup',reader=FakeReader())
            self.addCleanup(bridge.shutdown)
            bridge._on_read_finished({'ok':True,'snapshot':s})
            self.assertTrue(bridge.globalOptions['visible']);self.assertTrue(bridge.globalOptions['writable'])
            bridge.setGlobalBool('quickSwitch',True);bridge.setGlobalValue('stickBits',12)
            self.assertTrue(bridge.globalOptions['pending']);self.assertFalse(t.global_commands)
            with patch.object(options,'apply') as denied:
                bridge._on_read_finished({'ok':True,'snapshot':legacy})
                self.assertFalse(bridge.globalOptions['visible']);self.assertTrue(bridge.betaReadAvailable)
                bridge.applyGlobalOptions();denied.assert_not_called()
                with patch.object(input_service,'read_hardware',return_value=hardware_state()) as old_reader:
                    bridge.readHardware();deadline=time.monotonic()+5
                    while bridge.busy and time.monotonic()<deadline:app.processEvents();time.sleep(.005)
                    old_reader.assert_called_once();self.assertTrue(bridge.hardwareAvailable)
                bridge._on_read_finished({'ok':True,'snapshot':s})
                self.assertTrue(bridge.globalOptions['visible']);self.assertFalse(bridge.globalOptions['pending'])
                self.assertFalse(bridge.hardwareAvailable);bridge.applyGlobalOptions();denied.assert_not_called()
            original=options.apply
            with patch.object(options,'apply',side_effect=lambda snap,change,dir:original(snap,change,dir,f)) as apply:
                bridge.setGlobalBool('quickSwitch',True);bridge.applyGlobalOptions()
                deadline=time.monotonic()+5
                while bridge.busy and time.monotonic()<deadline:app.processEvents();time.sleep(.005)
                self.assertFalse(bridge.busy);apply.assert_called_once()
                self.assertFalse(bridge.globalOptions['pending']);self.assertTrue(bridge.globalOptions['values']['quickSwitch']['value'])
                bridge.setGlobalValue('stickBits',11);bridge.invalidate_snapshot();bridge.applyGlobalOptions();apply.assert_called_once()
                self.assertFalse(bridge.globalOptions['writable'])
            self.assertEqual(t.global_commands,[b'\x14\x01'])
