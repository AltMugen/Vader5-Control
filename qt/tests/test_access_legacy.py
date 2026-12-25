"""Legacy F5 access toggle through actual Session setter; no hardware."""
from dataclasses import replace
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from PySide6.QtCore import QCoreApplication
from vader5qt import access_service as access,compat,service
import synthetic


class LegacyReceiver(compat.lighting.Receiver):
    def __init__(self):
        # Deliberately no Session.__init__: synthetic endpoint only.
        self.device='fixture-legacy-f5';self.dialect='legacy';self.slot=0
        self.firmware=0x7154;self.dtype=130;self.connection=2
        self.flags=[1,0,0,0,0];self.owner='';self.writes=[]
        self.access_reads=0;self.mutate_access_at=None;self.fail=''
        self.fd=self.lock=self.transport=None
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def request(self,command,*args,**kwargs):
        if command==0x10:
            self.access_reads+=1
            if self.access_reads==self.mutate_access_at:self.owner='EXTERNAL'
            return synthetic.normal_reply(0x10,bytes(self.flags)+self.owner.encode('ascii').ljust(20,b'\0'))
        if command==0x01:
            payload=bytearray(synthetic.gpa6_info_payload(main=self.firmware,connection=self.connection,si=0x3518))
            payload[0]=self.dtype
            return synthetic.normal_reply(0x01,bytes(payload))
        raise AssertionError('unexpected command '+hex(command))
    def send(self,command,payload=b''):
        assert command==0x11 and payload[:4]==b'\xff'*4 and len(payload)==5
        self.writes.append((command,payload))
        if self.fail=='ignored':return
        self.flags[4]=payload[4]
        if self.fail=='flags':self.flags[0]^=1
        if self.fail=='identity':self.connection=1
    def current_profile(self):return self.slot
    def read(self):
        raw=bytearray(320);raw[:2]=b'\x00\x03';raw[3]=0;raw[4]=9;raw[6]=60;raw[7]=10;raw[8]=5
        return compat.lighting.Config(self.device,self.slot,bytes(raw))


class LegacyAccessTests(unittest.TestCase):
    def setUp(self):
        self.r=LegacyReceiver();self.factory=lambda endpoint=None:(self.assertEqual(endpoint,self.r.device) if endpoint else None) or self.r
        self.snapshot=service.read_device_snapshot(probe_custom=False,receiver_factory=self.factory)
        self.root=tempfile.TemporaryDirectory();self.addCleanup(self.root.cleanup)
        self.r.access_reads=0
    def test_enable_disable_exact_nullable_command_and_readback(self):
        self.assertTrue(access.legacy_available(self.snapshot));self.assertTrue(access.available(self.snapshot))
        self.assertFalse(access.gpa6_available(self.snapshot))
        with patch.object(compat.device.time,'sleep'):
            result=access.apply(self.snapshot,True,self.root.name,self.factory)
            self.assertTrue(result.info['access'].enabled)
            self.assertEqual(result.info['access'].flags,(1,0,0,0,1))
            self.assertEqual(self.r.writes,[(0x11,b'\xff\xff\xff\xff\x01')])
            result=access.apply(result,False,self.root.name,self.factory)
        self.assertEqual(result.info['access'].flags,(1,0,0,0,0))
        self.assertEqual(self.r.writes[-1],(0x11,b'\xff\xff\xff\xff\x00'))
    def test_noop_owner_stale_and_unknown_scope(self):
        self.assertIs(access.apply(self.snapshot,False,self.root.name,self.factory),self.snapshot)
        self.assertFalse(self.r.writes)
        self.r.owner='EXTERNAL'
        with self.assertRaises(compat.protocol.DeviceError):access.apply(self.snapshot,True,self.root.name,self.factory)
        self.r.owner='';self.r.slot=1
        with self.assertRaises(compat.protocol.DeviceError):access.apply(self.snapshot,True,self.root.name,self.factory)
        self.r.slot=0;self.r.dtype=144
        with self.assertRaises(compat.protocol.DeviceError):access.apply(self.snapshot,True,self.root.name,self.factory)
        for changes in ({'device_type':144},{'firmware_value':0x7140},{'firmware_value':0x7200},{'access_writable':False},{'device':'other'}):
            snapshot=replace(self.snapshot,info={**self.snapshot.info,**changes})
            self.assertFalse(access.legacy_available(snapshot))
            with self.assertRaises(compat.protocol.DeviceError):access.apply(snapshot,True,self.root.name,self.factory)
        self.assertFalse(self.r.writes)
    def test_owner_race_detected_in_setter_final_info_read(self):
        self.r.mutate_access_at=2  # after outer preflight, before setter's write
        with self.assertRaises(compat.protocol.DeviceError):access.apply(self.snapshot,True,self.root.name,self.factory)
        self.assertFalse(self.r.writes)
    def test_failed_or_changed_readback_no_retry(self):
        for fail in ('ignored','flags','identity'):
            with self.subTest(fail=fail):
                r=LegacyReceiver();factory=lambda *_:r
                snap=service.read_device_snapshot(probe_custom=False,receiver_factory=factory)
                r.fail=fail
                with patch.object(compat.device.time,'sleep'),self.assertRaises(compat.protocol.DeviceError):access.apply(snap,True,self.root.name,factory)
                self.assertEqual(r.writes,[(0x11,b'\xff\xff\xff\xff\x01')])
    def test_bridge_checkbox_only_fresh_explicit_legacy(self):
        from vader5qt.bridge import Bridge
        from test_tester_settings import FakeReader
        app=QCoreApplication.instance() or QCoreApplication([])
        bridge=Bridge(prefs_path=Path(self.root.name)/'prefs',backup_dir=Path(self.root.name)/'backup',reader=FakeReader())
        self.addCleanup(bridge.shutdown)
        bridge._on_read_finished({'ok':True,'snapshot':self.snapshot})
        self.assertTrue(bridge.thirdParty['visible']);self.assertTrue(bridge.thirdParty['legacy'])
        self.assertTrue(bridge.thirdParty['writable']);self.assertFalse(bridge.thirdParty['enabled'])
        self.assertFalse(self.r.writes)
        original=access.apply
        with patch.object(access,'apply',side_effect=lambda s,e,b:original(s,e,b,self.factory)),patch.object(compat.device.time,'sleep'):
            bridge.applyThirdParty(True)
            deadline=time.monotonic()+3
            while bridge.busy and time.monotonic()<deadline:app.processEvents();time.sleep(.005)
            self.assertFalse(bridge.busy)
        self.assertTrue(bridge.thirdParty['enabled']);self.assertEqual(len(self.r.writes),1)
        bridge.invalidate_snapshot();self.assertFalse(bridge.thirdParty['writable'])
        with patch.object(access,'apply') as apply:
            bridge.applyThirdParty(False);apply.assert_not_called()
