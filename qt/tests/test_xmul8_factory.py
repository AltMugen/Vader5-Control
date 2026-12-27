"""Factory XMUL v8 is qualified by exact layout, not merely version."""
import struct
import tempfile
import json
from pathlib import Path
import unittest

import synthetic
from test_gpa6_input import envelope
from test_gpa6_vibration import FeedbackTransport
from vader5qt import gpa6_input as codec, gpa6_vibration as vibration, gpa6_mapping, compat, service


def factory_v8():
    # Literal factory mapping from main/profile/defaults.c. Envelope CRC must
    # match the compiled 0x2510 default. No user profile bytes.
    linear=lambda x: bytes([x,0,255,255,0,0,0,0,0,0,0])
    data=(b'XMUL'+struct.pack('<IB3xHH8xI',8,1,300,400,1)+bytes(12))
    records=[(1,linear(13)+b'\0'),(2,linear(13)+b'\0'),
             (3,linear(0)),(4,linear(0)),
             (5,linear(0)+bytes([0,0,0,4,0,255,0,255,0,255,1,2,32])),
             (6,b'\0'+linear(0)),(7,b'\0'+linear(0)),
             (8,bytes([1,0,76,255,153,2,55,98,132,126,0,0])),
             (9,bytes([1,0,97,255,194,2,85,142,175,172,0,0])),(255,b'')]
    raw=envelope(data+b''.join(bytes([tag,len(v)])+v for tag,v in records))
    assert len(raw)==182 and raw[:4]==bytes.fromhex('b6001025')
    return raw


class FactoryV8Tests(unittest.TestCase):
    def test_exact_defaults_and_independent_motor_curve_preservation(self):
        raw=factory_v8()
        mapping=codec.parse_xmul(raw)
        self.assertEqual(mapping.version,8)
        self.assertEqual(mapping.raw,raw)
        self.assertEqual([m.offset for m in mapping.motors],[126,140,154,168])
        self.assertTrue(mapping.motors[0].can_saturate)
        self.assertFalse(mapping.motors[2].can_saturate) # nonzero intercept
        after=codec.edit_feedback(mapping,{6:{'saturation':25},9:{'strength':40,'enabled':False}})
        self.assertEqual(after.version,8)
        self.assertEqual(after.curves,mapping.curves)
        self.assertEqual(after.motors[1],mapping.motors[1])
        self.assertEqual(after.motors[2],mapping.motors[2])
        self.assertEqual(after.motors[0].peak,mapping.motors[0].peak)
        self.assertEqual(after.motors[0].saturation,25)
        self.assertEqual(after.motors[3].strength,40)
        self.assertFalse(after.motors[3].flags&1)
        allowed={2,3,129,168,170,172,175,177}
        self.assertTrue(all(i in allowed for i,(a,b) in enumerate(zip(raw,after.raw)) if a!=b))
        # Restore trigger threshold to exact original bytes (linear two-node).
        self.assertEqual(codec.edit_feedback(codec.edit_feedback(mapping,{6:{'saturation':25}}),
                                             {6:{'saturation':100}}).raw,raw)
        with self.assertRaises(compat.protocol.DeviceError):
            codec.edit_feedback(mapping,{8:{'saturation':25}})

    def test_other_v8_shapes_never_reinterpreted_as_v10(self):
        raw=factory_v8()
        # Extra motion or unknown record, mutated legacy gyro, layer count,
        # unknown global option and malformed envelope should not qualify.
        for modified in (raw[4:-2]+b'\x21\x02\0\0\xff\0',
                         raw[4:-2]+b'\x55\x02\x01\x02\xff\0'):
            with self.assertRaises(compat.protocol.DeviceError) as err:
                codec.parse_xmul(envelope(modified))
            self.assertEqual(err.exception.key,'input_xmul8_layout')
        for idx in (9,28,101):
            data=bytearray(raw[4:]);data[idx]^=1
            with self.assertRaises(compat.protocol.DeviceError):
                codec.parse_xmul(envelope(data))
        with self.assertRaises(compat.protocol.DeviceError):
            codec.parse_xmul(raw[:-1]+b'\x01')
        with self.assertRaises(gpa6_mapping.MappingError):
            gpa6_mapping.parse_xmul(raw) # not qualified for action/macro editing

    def test_opaque_curve_field_bytes_preserved_and_localized_rejection(self):
        raw=factory_v8()
        baseline=codec.parse_xmul(raw)
        data=bytearray(raw[4:])
        motor=baseline.motors[0]
        data[motor.offset-4] = 0xA0 # reserved flag bits
        data[motor.offset-4+10:motor.offset-4+12] = b'\xA5\x5A'
        before=codec.parse_xmul(envelope(data))
        edited=codec.edit_feedback(before,{6:{'strength':35}})
        self.assertEqual(edited.motors[0].flags,0xA0)
        self.assertEqual(edited.raw[motor.offset+10:motor.offset+12],b'\xA5\x5A')
        # Recomputed CRC, changed motor X/Y only; other records unchanged.
        allowed={2,3,motor.offset+2,motor.offset+4}
        self.assertTrue(all(i in allowed for i,(a,b) in enumerate(zip(before.raw,edited.raw)) if a!=b))
        from vader5qt import model, i18n
        err=compat.protocol.DeviceError('input_xmul8_layout')
        message=model.describe_error(err)
        self.assertIn('XMUL v8',message)
        self.assertIn('does not support',i18n.translate(message,'en'))

    def test_v8_curve_write_remains_v8_and_backup_provenance(self):
        tr=FeedbackTransport()
        tr.blocks[5]=factory_v8()
        fac=synthetic.session_factory(tr)
        snap=service.read_device_snapshot(receiver_factory=fac)
        before=vibration.read_motors(snap,fac)
        with tempfile.TemporaryDirectory() as root:
            after=vibration.apply_motors(snap,before,{6:{'strength':40,'saturation':25}},root,fac,sleep=lambda _:None)
            saved=json.loads(after.backup.read_text())
            self.assertEqual(saved['format'],'gpa6-xmul-v8')
            self.assertEqual(bytes.fromhex(saved['raw']),before.mapping.raw)
            self.assertEqual(after.result.mapping.version,8)
            self.assertEqual(tr.writes,[(5,after.result.mapping.raw)])
            self.assertEqual(tr.saves,[b'\1\0'])
            self.assertEqual(after.result.mapping.motors[0].strength,40)
            self.assertEqual(after.result.mapping.motors[0].saturation,25)
            self.assertEqual(after.result.mapping.motors[1:],before.mapping.motors[1:])
