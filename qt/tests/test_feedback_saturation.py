"""Experimental saturation host draft; only fake GPA6 transport."""
from pathlib import Path
import json
import tempfile, time, unittest, struct
from unittest import mock
from test_gpa6_input import fixture
from test_gpa6_vibration import FeedbackTransport, synthetic
from vader5qt import gpa6_vibration as vibration, service, compat
from vader5qt.gpa6_input import parse_xmul, edit_feedback

def saturation_fixture():
    # 6/7 local, 8/9 grips: only authored synthetic values, nonzero filler
    # bytes in inactive points and reserved bytes intentionally preserved.
    linear=bytes([0xa1,0,0,255,255,0,22,33,44,55,66,77])
    shaped=bytes([0xa1,0,0,255,160,2,60,55,180,120,0xd5,0xb6])
    dead=bytes([0xa1,20,0,255,180,2,55,32,214,140,11,22])
    flat=bytes([0xa1,0,0,255,0,0,22,33,44,55,66,77])
    return fixture(b''.join(bytes([tag,12])+v for tag,v in zip(range(6,10),[linear,shaped,dead,flat])))

def setup():
    transport=FeedbackTransport()
    transport.blocks[5]=saturation_fixture()
    factory=synthetic.session_factory(transport)
    snapshot=service.read_device_snapshot(receiver_factory=factory)
    before=vibration.read_motors(snapshot,factory)
    transport.commands.clear()
    return transport,factory,snapshot,before

class SaturationTests(unittest.TestCase):
    def test_linear_preserves_peak_and_every_unselected_byte(self):
        before=parse_xmul(saturation_fixture())
        after=edit_feedback(before,{6:{'saturation':50}})
        self.assertEqual(after.motors[0].nodes,((0,0),(128,255)))
        self.assertEqual(after.motors[0].strength,100)
        self.assertEqual(after.motors[1:],before.motors[1:])
        self.assertTrue(all(i in {2,3,before.motors[0].offset+3}
               for i,(a,b) in enumerate(zip(before.raw,after.raw)) if a!=b))
        self.assertEqual(edit_feedback(after,{6:{'saturation':50}}),after)
        self.assertEqual(edit_feedback(after,{6:{'saturation':100}}),before)
    def test_shape_and_strength_independent(self):
        before=parse_xmul(saturation_fixture())
        after=edit_feedback(before,{7:{'saturation':50}})
        self.assertEqual(after.motors[1].nodes,((0,0),(30,55),(90,120),(128,160)))
        self.assertEqual(after.motors[1].strength,before.motors[1].strength)
        combo=edit_feedback(before,{7:{'saturation':50,'strength':100}})
        self.assertEqual(combo.motors[1].nodes,((0,0),(30,88),(90,191),(128,255)))
        unchanged=edit_feedback(before,{7:{'saturation':50,'strength':before.motors[1].strength}})
        self.assertEqual(unchanged,after)
    def test_deadzone_preserved_and_monotonic(self):
        before=parse_xmul(saturation_fixture())
        for s in range(before.motors[2].saturation_min,101):
            after=edit_feedback(before,{8:{'saturation':s}})
            n=after.motors[2].nodes
            self.assertEqual(n[0],(20,0));self.assertEqual(n[-1][1],180)
            self.assertTrue(all(a[0]<b[0] and a[1]<=b[1] for a,b in zip(n,n[1:])))
        zero=edit_feedback(before,{9:{'saturation':25,'strength':100}})
        self.assertEqual(zero.motors[3].nodes,((0,0),(64,255)))
    def test_unmute_combined_edit_uses_final_input_coordinates(self):
        # Two active interior points mean quantization of X matters at 25%.
        muted=bytes([0xa1,0,0,255,0,2,17,0,80,0,0xd5,0xb6])
        before=parse_xmul(fixture(bytes([6,12])+muted))
        together=edit_feedback(before,{6:{'saturation':25,'strength':100}})
        saturated=edit_feedback(before,{6:{'saturation':25}})
        separately=edit_feedback(saturated,{6:{'strength':100}})
        self.assertEqual(together,separately)
        self.assertEqual(together.motors[0].nodes,((0,0),(4,16),(20,80),(64,255)))
        self.assertEqual(saturated.motors[0].peak,0)
        self.assertEqual(edit_feedback(together,{6:{'strength':0}}),saturated)

    def test_each_side_linear_strength_and_saturation_roundtrip(self):
        # 100%/100% factory-like synthetic response for all four independent
        # channels, including reserved bytes that must never be regenerated.
        full=bytes([0xa1,0,0,255,255,0,22,33,44,55,66,77])
        before=parse_xmul(fixture(b''.join(bytes([tag,12])+full for tag in range(6,10))))
        for tag in range(6,10):
            for strength in (0,10,37,75,99):
                for saturation in (25,50,60,75,99):
                    after=edit_feedback(before,{tag:{'strength':strength,'saturation':saturation}})
                    for i,(src,dst) in enumerate(zip(before.motors,after.motors)):
                        if src.tag != tag:
                            self.assertEqual(src,dst)
                        else:
                            self.assertEqual(dst.strength,strength)
                            self.assertEqual(dst.saturation,saturation)
                            self.assertEqual(dst.flags,src.flags)
                            self.assertLessEqual(dst.peak,src.peak)
                    self.assertEqual(edit_feedback(after,{tag:{'strength':100,'saturation':100}}),before)

    def test_complex_curve_quantization_keeps_raw_backup_contract(self):
        # Resaving a low-resolution multi-point curve can quantize its shape;
        # don't promise byte-exact inverse after two physical saves.
        shaped=bytes([1,0,0,255,200,2,19,7,179,128,0xd5,0xb6])
        before=parse_xmul(fixture(bytes([6,12])+shaped))
        after=edit_feedback(before,{6:{'saturation':25}})
        returned=edit_feedback(after,{6:{'saturation':100}})
        self.assertEqual(returned.motors[0].nodes[0],before.motors[0].nodes[0])
        self.assertEqual(returned.motors[0].nodes[-1],before.motors[0].nodes[-1])
        self.assertEqual(tuple(y for _,y in returned.motors[0].nodes),tuple(y for _,y in before.motors[0].nodes))
        self.assertNotEqual(returned.raw,before.raw)

    def test_unsupported_values_fail_closed(self):
        before=parse_xmul(saturation_fixture())
        for bad in (-1,0,24,101,True,50.0):
            with self.assertRaises(compat.protocol.DeviceError):
                edit_feedback(before,{6:{'saturation':bad}})
        for values in (bytes([1,0,1,255,255,0,0,0,0,0,0,0]), # nonzero origin
                       bytes([1,0,0,255,200,1,128,255,0,0,0,0]), # nonmonotone
                       bytes([1,0,0,255,200,1,128,200,0,0,0,0]), # early peak
                       bytes([1,0,0,255,200,1,0,100,0,0,0,0])): # repeated x
            other=parse_xmul(fixture(bytes([6,12])+values))
            self.assertFalse(other.motors[0].can_saturate)
            with self.assertRaises(compat.protocol.DeviceError):
                edit_feedback(other,{6:{'saturation':50}})
    def test_fake_transport_existing_apply_path_guarded(self):
        transport,factory,snapshot,before=setup()
        hapt=transport.blocks[6]
        with tempfile.TemporaryDirectory() as root:
            result=vibration.apply_motors(snapshot,before,{8:{'saturation':50}},root,factory,sleep=lambda _:None)
            self.assertTrue(result.backup.exists())
            self.assertEqual(result.result.mapping.motors[2].strength,before.mapping.motors[2].strength)
            self.assertEqual(result.result.mapping.motors[2].saturation,50)
            self.assertEqual(transport.writes,[(5,result.result.mapping.raw)])
            self.assertEqual(transport.saves,[b'\x01\x00'])
            self.assertEqual(transport.blocks[6],hapt) # no HAPT write
    def test_hcfg_and_stale_fail_closed(self):
        from test_hcfg_vibration import HcfgTransport, record
        transport=HcfgTransport(record(3));transport.blocks[5]=saturation_fixture()
        factory=synthetic.session_factory(transport)
        snap=service.read_device_snapshot(receiver_factory=factory)
        before=vibration.read_motors(snap,factory)
        hapt=transport.blocks[6]
        with tempfile.TemporaryDirectory() as root:
            result=vibration.apply_motors(snap,before,{8:{'saturation':50}},root,factory,sleep=lambda _:None)
            self.assertEqual(transport.blocks[12],record(3))
            self.assertEqual(transport.blocks[6],hapt)
            self.assertEqual(result.result.source.policy,3)
            self.assertEqual([w[0] for w in transport.writes],[5])
        transport,factory,snap,before=setup()
        transport.switch_before_commit=True
        with tempfile.TemporaryDirectory() as root,self.assertRaises(compat.protocol.DeviceError):
            vibration.apply_motors(snap,before,{8:{'saturation':50}},root,factory,sleep=lambda _:None)
        self.assertFalse(transport.writes);self.assertFalse(transport.saves)

    def test_separate_profiles_real_protocol_read_apply_restore(self):
        from test_hcfg_vibration import HcfgTransport, record
        class Profiles(HcfgTransport):
            def __init__(self):
                super().__init__(record(0))
                full=bytes([0xa1,0,0,255,255,0,22,33,44,55,66,77])
                self.raws=[fixture(b''.join(bytes([tag,12])+full for tag in range(6,10))+
                                  bytes([42,1,slot])) for slot in range(4)]
                self.modes=[0,1,2,3]
                self.haptics=[]
                for slot in range(4):
                    data=bytearray(self.blocks[6]);data[1]=slot % 3;data[12]=(slot+1)%3
                    self.haptics.append(bytes(data))
                self.switch_to(0)
            def switch_to(self,slot):
                self.slot=slot
                self.blocks[5]=self.raws[slot]
                self.blocks[6]=self.haptics[slot]
                self.blocks[12]=record(self.modes[slot])
            def _handle(self, command, payload):
                if command == 0xa1:
                    crcs=[struct.unpack_from('<H',raw,2)[0] for raw in self.raws]+[555]
                    self._push(synthetic.normal_reply(0xa1,bytes([self.slot])+struct.pack('<5H',*crcs)))
                    return
                super()._handle(command,payload)
                if command==0xa4 and payload[:1]==b'\x02':
                    self.raws[self.slot]=self.blocks[5]
        t=Profiles();f=synthetic.session_factory(t);original=list(t.raws);haptics=list(t.haptics)
        def read():
            snap=service.read_device_snapshot(receiver_factory=f)
            return snap,vibration.read_motors(snap,f)
        with tempfile.TemporaryDirectory() as root:
            for slot in range(4):
                t.switch_to(slot);snap,before=read();self.assertEqual(snap.config.profile,slot)
                self.assertEqual(before.source.policy,slot)
                self.assertEqual(before.mapping.raw,original[slot])
                # Trigger + opposite grip changed independently; program/off
                # and the other channels are not enabled or reconfigured.
                edits={6:{'strength':0,'saturation':50},9:{'strength':75,'saturation':60,'enabled':False}}
                result=vibration.apply_motors(snap,before,edits,root,f,sleep=lambda _:None)
                self.assertEqual(result.result.mapping,edit_feedback(before.mapping,edits))
                self.assertEqual(result.result.haptics,before.haptics)
                self.assertEqual(result.result.source,before.source)
                backup=json.loads(result.backup.read_text())
                self.assertEqual(backup['profile'],slot);self.assertEqual(bytes.fromhex(backup['raw']),original[slot])
                self.assertEqual(t.raws[:slot]+t.raws[slot+1:],original[:slot]+original[slot+1:])
                # Re-enter the profile after a different active slot. Fresh
                # A3/A1 acquisition is required; no stale snapshot reuse.
                t.switch_to((slot+1)%4);other,other_read=read()
                self.assertEqual(other_read.mapping.raw,original[(slot+1)%4])
                with self.assertRaises(compat.protocol.DeviceError):
                    vibration.apply_motors(result.snapshot,result.result,{6:{'saturation':100}},root,f,sleep=lambda _:None)
                t.switch_to(slot);fresh,current=read()
                restored=vibration.apply_motors(fresh,current,{6:{'strength':100,'saturation':100},9:{'strength':100,'saturation':100,'enabled':True}},root,f,sleep=lambda _:None)
                self.assertEqual(restored.result.mapping.raw,original[slot])
                self.assertEqual(t.raws,original)
                self.assertEqual(t.blocks[6],haptics[slot]);self.assertEqual(t.blocks[12],record(slot))
            self.assertEqual(len(t.writes),8)
            self.assertTrue(all(kind==5 for kind,_ in t.writes))
            self.assertEqual(t.saves,[bytes((1,slot)) for slot in range(4) for _ in range(2)])

    def test_bridge_entry_explicit_opt_in(self):
        from PySide6.QtCore import QCoreApplication
        from vader5qt.bridge import Bridge
        from test_tester_settings import FakeReader
        app=QCoreApplication.instance() or QCoreApplication([])
        transport,factory,snapshot,before=setup()
        actual_read=vibration.read_motors;actual_apply=vibration.apply_motors
        with tempfile.TemporaryDirectory() as root:
            bridge=Bridge(prefs_path=Path(root)/'prefs.json',backup_dir=Path(root)/'backup',reader=FakeReader())
            bridge._on_read_finished({'ok':True,'snapshot':snapshot})
            def wait():
                deadline=time.monotonic()+5
                while bridge.busy and time.monotonic()<deadline:
                    app.processEvents();time.sleep(.005)
                self.assertFalse(bridge.busy)
            with mock.patch.object(vibration,'read_motors',side_effect=lambda s:actual_read(s,factory)), \
                 mock.patch.object(vibration,'apply_motors',side_effect=lambda s,b,e,d:actual_apply(s,b,e,d,factory,sleep=lambda _:None)) as apply:
                bridge.readMotors();wait()
                bridge.setGpa6MotorSaturation(8,50)
                self.assertTrue(bridge.gpa6MotorPending)
                self.assertEqual(bridge.gpa6MotorRows[2]['saturation'],50)
                self.assertFalse(transport.writes)
                bridge.applyGpa6Motors();apply.assert_not_called()
                bridge.setGpa6MotorWriteEnabled(True);bridge.applyGpa6Motors();wait()
                apply.assert_called_once()
                self.assertEqual(transport.writes[0][0],5)
                self.assertFalse(bridge.gpa6MotorPending)
                self.assertEqual(bridge.gpa6MotorRows[2]['saturation'],50)
            bridge.shutdown()

if __name__=='__main__':unittest.main()
