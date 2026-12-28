"""0x53 HAPT profile-mode editing on synthetic native transport."""
from dataclasses import replace
from pathlib import Path
import tempfile, json, unittest, time
from unittest import mock
import synthetic
from test_hcfg_vibration import HcfgTransport
from vader5qt import gpa6_vibration as vibration, service, compat

class HapticTransport(HcfgTransport):
    def __init__(self):
        super().__init__()
        raw = bytearray(self.blocks[6])
        raw[2:5] = bytes((0,64,1))
        raw[13:16] = bytes((4,42,3))
        self.blocks[6] = bytes(raw)
        self.mode_writes = []
        self.failure = None

    def _handle(self, command, payload):
        if command != 0x53:
            return super()._handle(command,payload)
        self.mode_writes.append(payload)
        if self.failure == 'timeout':
            return
        assert payload[0] == 0 and payload[1] in (0,1) and payload[2] in (0,2)
        assert len(payload) == (6 if payload[2] == 2 else 3)
        if self.failure == 'reply':
            self._push(synthetic.normal_reply(0x53,b'\x01')); return
        raw = bytearray(self.blocks[6])
        start = 1 + 11 * payload[1]
        raw[start:start+11] = payload[2:].ljust(11,b'\0')
        if self.failure == 'neighbor':
            raw[12 if start == 1 else 1] ^= 1
        if self.failure == 'slot':
            self.slot = 1
        self.blocks[6] = bytes(raw)
        self._push(synthetic.normal_reply(0x53,b''))

def setup(mutate=None):
    t = HapticTransport()
    if mutate:
        raw = bytearray(t.blocks[6]);mutate(raw);t.blocks[6]=bytes(raw)
    f = synthetic.session_factory(t)
    s = service.read_device_snapshot(receiver_factory=f)
    b = vibration.read_motors(s,f)
    t.commands.clear()
    return t,f,s,b

class HapticModeTests(unittest.TestCase):
    def test_wave_off_independent_and_backup(self):
        t,f,s,b=setup()
        original=dict(t.blocks)
        self.assertEqual(b.haptic_record.effective(0),2)
        with tempfile.TemporaryDirectory() as root:
            a=vibration.apply_haptic_mode(s,b,0,0,root,f)
            self.assertTrue(a.save_requested)
            self.assertEqual(bytes.fromhex(json.loads(a.backup.read_text())['raw']),original[6])
            self.assertEqual(a.result.haptic_record.raw[1:12],bytes(11))
            self.assertEqual(a.result.haptic_record.raw[12:],original[6][12:])
            c=vibration.apply_haptic_mode(a.snapshot,a.result,0,2,root,f)
            self.assertEqual(c.result.haptic_record.raw,original[6])
            d=vibration.apply_haptic_mode(c.snapshot,c.result,1,0,root,f)
            self.assertEqual(d.result.haptic_record.raw[:12],original[6][:12])
            self.assertEqual(d.result.haptic_record.raw[23:],original[6][23:])
        self.assertEqual(t.mode_writes,[bytes((0,0,0)),bytes((0,0,2,0,64,1)),bytes((0,1,0))])
        self.assertFalse(t.writes);self.assertFalse(t.saves)
        self.assertEqual({k:v for k,v in t.blocks.items() if k!=6},{k:v for k,v in original.items() if k!=6})

    def test_unsupported_program_override_and_preset_no_write(self):
        for index,value in ((1,1),(1,9),(27,1),(27,5),(33,3),(36,1),(31,1),(8,9)):
            t,f,s,b=setup(lambda raw:raw.__setitem__(index,value))
            self.assertFalse(vibration.haptic_mode_editable(s,b,0))
            with self.assertRaises(compat.protocol.DeviceError):
                vibration.apply_haptic_mode(s,b,0,0,None,f)
            self.assertFalse(t.mode_writes)
        t,f,s,b=setup()
        for bad in (replace(s,lsta=replace(s.lsta,flags=0)),replace(s,dialect='legacy')):
            self.assertFalse(vibration.haptic_mode_editable(bad,b,0))
        self.assertFalse(vibration.haptic_mode_editable(s,replace(b,source=None),0))
        with self.assertRaises(compat.protocol.DeviceError):
            vibration.apply_haptic_mode(s,b,0,2,None,f)
        self.assertFalse(t.mode_writes) # existing Wave parameters not overwritten

    def test_stale_before_write_and_single_attempt_after_write(self):
        for case in ('slot','hapt','source','access','neighbor','timeout','reply'):
            t,f,s,b=setup()
            if case=='slot':t.slot=1
            if case=='hapt':t.blocks[6]=bytes([2,0])+t.blocks[6][2:]
            if case=='source':t.blocks[12]=b'HCFG\x01\x02\0\0'
            if case=='access':t.deny_access=True
            if case in ('neighbor','timeout','reply'):t.failure=case
            with tempfile.TemporaryDirectory() as root,self.assertRaises(compat.protocol.DeviceError):
                vibration.apply_haptic_mode(s,b,0,0,root,f)
            self.assertEqual(len(t.mode_writes),int(case in ('neighbor','timeout','reply')))
            self.assertFalse(t.writes);self.assertFalse(t.saves)

    def test_effective_preset_and_override_names(self):
        t,f,s,b=setup(lambda raw:raw.__setitem__(27,2))
        self.assertEqual(b.haptic_record.effective(0),4)
        t,f,s,b=setup(lambda raw:raw.__setitem__(33,3))
        self.assertEqual(b.haptic_record.effective(0),3)

    def test_bridge_confirmation_scope(self):
        from PySide6.QtCore import QCoreApplication
        from vader5qt.bridge import Bridge
        from test_tester_settings import FakeReader
        app=QCoreApplication.instance() or QCoreApplication([])
        t,f,s,b=setup()
        with tempfile.TemporaryDirectory() as root:
            bridge=Bridge(prefs_path=Path(root)/'prefs.json',backup_dir=Path(root)/'backups',reader=FakeReader())
            self.addCleanup(bridge.shutdown)
            bridge._on_read_finished({'ok':True,'snapshot':s})
            bridge._gpa6_motor=(s,b)
            self.assertEqual(bridge.gpa6MotorRows[0]['storedModeName'],'Wave')
            self.assertTrue(bridge.selectGpa6HapticMode(0,0))
            self.assertTrue(bridge.gpa6HapticPending)
            self.assertFalse(t.mode_writes)
            bridge.cancelGpa6HapticMode()
            bridge.applyGpa6HapticMode()
            self.assertFalse(t.mode_writes)
            self.assertTrue(bridge.selectGpa6HapticMode(0,0))
            actual=vibration.apply_haptic_mode
            with mock.patch.object(vibration,'apply_haptic_mode',side_effect=lambda s,b,i,m,d:actual(s,b,i,m,d,f)):
                bridge.applyGpa6HapticMode()
                end=time.monotonic()+5
                while bridge.busy and time.monotonic()<end:
                    app.processEvents();time.sleep(.005)
            self.assertFalse(bridge.busy)
            self.assertEqual(bridge.gpa6MotorRows[0]['storedModeName'],'Off')
            self.assertEqual(bridge.gpa6MotorRows[1]['storedModeName'],'Wave')
            self.assertTrue(bridge.selectGpa6HapticMode(0,2))
            bridge.invalidate_snapshot();bridge.applyGpa6HapticMode()
            self.assertEqual(t.mode_writes,[bytes((0,0,0))])
