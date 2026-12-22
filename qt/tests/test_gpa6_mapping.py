"""Lossless mapping core (constructed records only, no device access)."""
from dataclasses import replace
import json
import os
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

import synthetic
from test_gpa6_input import envelope
from test_gpa6_vibration import FeedbackTransport
from vader5qt import gpa6_mapping as mapping, mapping_service as transport, service, compat


def action(t=0,c=0,v=0,e=0):
    return {'type':t,'code':c,'value':v,'extra':e}


def fixture():
    # Deliberately nonzero opaque bytes in header/layer/activator/inactive zones.
    header=bytearray(b'XMUL'+struct.pack('<I',10)+bytes([1])+bytes(range(1,16))+bytes([1,0x9a,0x8b,0x7c]))
    assert len(header)==28
    struct.pack_into('<HH',header,12,300,220)
    layer=struct.pack('<BBHH2s',0,0,1,1,b'\xa1\xa2')
    activator=bytes([14,2,0xb1,0xb2,0,30,17,0xab,0xcd,1,0,2,0xaf,0xce])
    macro=struct.pack('<BBHBB',17,2,40,2,0x91)+bytes([0,1,4,2,0x88,0,0,1,1,4,2,0x88,30,0])
    trigger=bytes([1,1,0,255,10,0,8,0])+b'\0'
    zone=bytes([3,200,0,0,1,0x18,0x29])
    inactive=bytes(range(1,50))
    stick=bytes([1,1,1])+zone+inactive+b'\0'
    # Known curve TLV with opaque bytes and unknown tail; preserve exact order.
    tags=bytes([1,12,0,0,255,255,0,1,2,3,4,5,6,7,32,2,0,0,200,3,0xfa,0xfb,0xfc,255,0])
    return envelope(header+layer+activator+macro+trigger+stick+tags)


def edit(doc,kind,**kwargs):
    return mapping.edit_mapping(doc,{'op':kind,**kwargs})


class MappingCodecTests(unittest.TestCase):
    def setUp(self):
        self.raw=fixture();self.doc=mapping.parse_xmul(self.raw)

    def test_roundtrip_reserved_and_view_isolation(self):
        self.assertEqual(self.doc.raw,self.raw)
        view=self.doc.view()
        self.assertEqual(view['layers'][0]['macros'][0]['id'],17)
        self.assertEqual(view['layers'][0]['activators'][0]['bindings'][0]['action'],action(30,17,0xab,0xcd))
        view['layers'][0]['activators'].clear()
        self.assertEqual(len(self.doc.view()['layers'][0]['activators']),1)
        unchanged=edit(self.doc,'set_binding',layer=0,activator=0,binding=1,when=1,action=action(0,2,0xaf,0xce))
        self.assertEqual(unchanged.raw,self.raw)

    def test_edit_preserves_unrelated_header_layer_tail(self):
        result=edit(self.doc,'set_binding',layer=0,activator=0,binding=1,when=1,action=action(0,3,0xaf,0xce))
        changed=[i for i,(a,b) in enumerate(zip(self.raw,result.raw)) if a!=b]
        self.assertEqual(len(result.raw),len(self.raw))
        self.assertEqual(set(changed)-{2,3},{4+28+8+4+5+2})
        self.assertEqual(result._tail,self.doc._tail)
        self.assertEqual(result._header,self.doc._header)
        self.assertEqual(result._origin,self.raw)

    def test_macro_reference_rename_repeat_and_remove(self):
        draft=edit(self.doc,'set_macro',layer=0,macro=0,id=200,mode=1,interval=125)
        row=draft.view()['layers'][0]
        self.assertEqual(row['activators'][0]['bindings'][0]['action']['code'],200)
        self.assertEqual(row['macros'][0]['id'],200)
        self.assertEqual(row['macros'][0]['flags'],0x91)
        with self.assertRaises(mapping.MappingError):
            edit(draft,'remove_macro',layer=0,macro=0)
        draft=edit(draft,'remove_binding',layer=0,activator=0,binding=0)
        draft=edit(draft,'remove_macro',layer=0,macro=0)
        self.assertEqual(draft.view()['layers'][0]['macros'],[])
        self.assertEqual(draft._tail,self.doc._tail)

    def test_all_supported_actions_and_events(self):
        draft=self.doc
        actions=[action(0,13),action(1,255,1),action(2,4),action(3,105),action(10,4,0x99,0x19),
                 action(20,1),action(21,1),action(30,17),action(40,0xff,127),action(41,255),
                 action(42,128,127),action(43,127,128),action(44,255),action(45,0),action(46,1,2)]
        draft=edit(draft,'add_layer',mode=1)
        for i,a in enumerate(actions):
            draft=edit(draft,'add_activator',layer=0,source=i,when=i%7,action=a)
        view=draft.view()
        self.assertEqual([x['bindings'][0]['action'] for x in view['layers'][0]['activators'][1:]],actions)
        with self.assertRaises(mapping.MappingError):
            edit(draft,'remove_layer',layer=1)
        self.assertEqual(mapping.parse_xmul(draft.raw).raw,draft.raw)

    def test_macro_modes_and_step_order_capacity(self):
        draft=self.doc
        for mode in range(4):
            draft=edit(draft,'add_macro',layer=0,id=mode,mode=mode,interval=65535,
                       steps=[{'event':0,'time':0,'action':action(42,128,127)},
                              {'event':1,'time':65535,'action':action(42,128,127)}])
        for bad in (action(10,1,1),action(30,17),action(20,0),action(21,0)):
            with self.assertRaises(mapping.MappingError):
                edit(draft,'add_step',layer=0,macro=0,event=0,time=40,action=bad)
        with self.assertRaises(mapping.MappingError):
            edit(draft,'add_step',layer=0,macro=0,event=0,time=0,action=action())
        with self.assertRaises(mapping.MappingError):
            edit(draft,'add_macro',layer=0,id=250,steps=[{'event':0,'time':i,'action':action()} for i in range(33)])

    def test_zone_edit_preserves_exact_unused_physical_slots(self):
        old=self.doc._layers[0]['sticks'][0]
        zone={'low':5,'high':250,'sector':2,'action':action(3,0)}
        first=self.doc.view()['layers'][0]['sticks'][0]['zones'][0]
        draft=edit(self.doc,'set_stick',layer=0,side=0,enabled=True,mode=1,zones=[first,zone])
        self.assertEqual(draft._layers[0]['sticks'][0]['_unused'],old['_unused'][7:])
        back=edit(draft,'set_stick',layer=0,side=0,enabled=True,mode=1,zones=[first])
        self.assertEqual(back._layers[0]['sticks'][0]['_unused'][-42:],old['_unused'][-42:])
        with self.assertRaises(mapping.MappingError):
            edit(draft,'set_trigger',layer=0,side=1,enabled=True,
                 zones=[{'low':0,'high':250,'action':action(20,0)}])

    def test_motion_records_and_layer_mask_roundtrip(self):
        curve=[0,0,255,255,0,7,8,9,10]
        d=edit(self.doc,'set_layer_mask',layer=0,known=15,suppressed=5)
        d=edit(d,'set_mouse',mouse={'stick':1,'exclusive':True,'curve':curve})
        d=edit(d,'set_tilt',tilt={'axisX':1,'axisY':2,'stick':0,'invert':3,'curve':curve,
                                  'gates':[{'mode':1,'key':14},{'mode':0,'key':15}]})
        self.assertEqual(d.view()['layerMasks'],[{'layer':0,'known':15,'suppressed':5}])
        self.assertTrue(d.view()['mouse']['exclusive'])
        self.assertEqual(d.view()['tilt']['gates'][1]['key'],15)
        self.assertEqual(d._tail[:len(self.doc._tail)],self.doc._tail)
        d=edit(d,'set_tilt',tilt={**d.view()['tilt'],'gates':[{'mode':0,'key':2}]})
        self.assertEqual(d._tail[-1][1][-2:],bytes([0,15]))
        d=edit(d,'set_mouse',mouse=None)
        self.assertIsNone(d.view()['mouse'])
        d=edit(d,'set_layer_mask',layer=0,known=0,suppressed=0)
        self.assertEqual(d.view()['layerMasks'],[])
        with self.assertRaises(mapping.MappingError):
            edit(d,'set_layer_mask',layer=0,known=1,suppressed=4)

    def test_invalid_inputs_fail_closed(self):
        bad=[self.raw[:-1],self.raw[:2]+b'\0\0'+self.raw[4:],
             envelope(self.raw[4:-2]),envelope(self.raw[4:]+b'\0')]
        for raw in bad:
            with self.assertRaises(mapping.MappingError):
                mapping.parse_xmul(raw)
        for a in (action(99),action(0,14),action(1,255),action(2,8),action(10,0,0),
                  action(10,0,255,255),action(21,2),action(30,99)):
            with self.subTest(a=a),self.assertRaises(mapping.MappingError):
                edit(self.doc,'set_binding',layer=0,activator=0,binding=1,when=1,action=a)
        with self.assertRaises(mapping.MappingError):
            edit(self.doc,'set_timings',holdMs=301,doubleMs=220)
        self.assertEqual(edit(self.doc,'set_timings',doubleMs=200).view()['doubleMs'],200)


class MappingTransportTests(unittest.TestCase):
    def setup(self):
        fake=FeedbackTransport()
        fake.blocks[5]=fixture()
        factory=synthetic.session_factory(fake)
        snapshot=service.read_device_snapshot(receiver_factory=factory)
        before=transport.read_mapping(snapshot,factory)
        after=edit(before,'add_activator',layer=0,source=20,when=0,action=action(0,2))
        fake.commands.clear()
        return fake,factory,snapshot,before,after

    def test_read_only_default_refuses_without_opt_in(self):
        fake,factory,snap,before,after=self.setup()
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(compat.protocol.DeviceError):
                transport.apply_mapping(snap,before,after,root,factory)
            self.assertFalse(list(Path(root).iterdir()))
        self.assertFalse(fake.commands)

    def test_apply_save_readback_and_origin(self):
        fake,factory,snap,before,after=self.setup()
        with tempfile.TemporaryDirectory() as root:
            result=transport.apply_mapping(snap,before,after,root,factory,allow_unpatched=True,sleep=lambda _:None)
            self.assertFalse(result.persistence_verified)
            self.assertTrue(result.save_requested)
            self.assertEqual(result.document.raw,after.raw)
            self.assertEqual(result.document._origin,after.raw)
            self.assertEqual(json.loads(result.backup.read_text())['raw'],before.raw.hex())
            if os.name == "posix":
                self.assertEqual(result.backup.stat().st_mode & 0o777,0o600)
        self.assertEqual(fake.blocks[5],after.raw)
        self.assertEqual(len(fake.writes),1)
        self.assertEqual(len(fake.saves),1)

    def test_reject_stale_identity_access_dirty_backup_and_races(self):
        for case in ('slot','map','identity','access','dirty','switch_before_commit','switch_at_commit','bad_readback','bad_save','backup'):
            fake,factory,snap,before,after=self.setup()
            if case=='slot':fake.slot=1
            elif case=='map':fake.blocks[5]=after.raw
            elif case=='identity':fake.versions=(22,110,9)
            elif case=='access':fake.deny_access=True
            elif case=='dirty':snap=replace(snap,lsta=replace(snap.lsta,dirty=True))
            elif case!='backup':setattr(fake,case,True)
            with tempfile.TemporaryDirectory() as root,self.subTest(case=case):
                if case=='backup':
                    with patch.object(transport,'_verified_backup',side_effect=OSError('full')),self.assertRaises(OSError):
                        transport.apply_mapping(snap,before,after,root,factory,allow_unpatched=True,sleep=lambda _:None)
                else:
                    with self.assertRaises((compat.protocol.DeviceError,mapping.MappingError)):
                        transport.apply_mapping(snap,before,after,root,factory,allow_unpatched=True,sleep=lambda _:None)
            if case not in ('switch_at_commit','bad_readback','bad_save'):
                self.assertFalse(fake.writes)
            if case!='bad_save':
                self.assertFalse(fake.saves)

    def test_unrelated_raw_after_refused_before_hardware(self):
        fake,factory,snap,before,after=self.setup()
        unrelated=mapping.parse_xmul(after.raw)
        with tempfile.TemporaryDirectory() as root,self.assertRaises(mapping.MappingError):
            transport.apply_mapping(snap,before,unrelated,root,factory,allow_unpatched=True,sleep=lambda _:None)
        self.assertFalse(fake.commands)


class MetadataTests(unittest.TestCase):
    def setUp(self):
        self.doc=mapping.parse_xmul(fixture())

    def test_utf8_name_id_rename_delete_and_copy(self):
        draft=edit(self.doc,'set_profile_name',name='Профиль')
        draft=edit(draft,'set_macro',layer=0,macro=0,name='Комбо')
        draft=edit(draft,'add_macro',layer=0,id=18,name='Другой',steps=[])
        self.assertEqual(draft.view()['profileName'],'Профиль')
        self.assertEqual([m['name'] for m in draft.view()['layers'][0]['macros']],['Комбо','Другой'])
        old_tail=draft._tail
        draft=edit(draft,'set_macro',layer=0,macro=0,id=20)
        self.assertEqual(draft.view()['layers'][0]['activators'][0]['bindings'][0]['action']['code'],20)
        self.assertEqual(draft.view()['layers'][0]['macros'][0]['name'],'Комбо')
        self.assertEqual(tuple(x for x in old_tail if x[0]!=32),tuple(x for x in draft._tail if x[0]!=32))
        draft=edit(draft,'remove_macro',layer=0,macro=1)
        draft=edit(draft,'add_macro',layer=0,id=18,steps=[])
        self.assertEqual(draft.view()['layers'][0]['macros'][1]['name'],'')
        draft=edit(draft,'set_macro',layer=0,macro=0,name='')
        self.assertEqual(draft.view()['layers'][0]['macros'][0]['name'],'')

    def test_remove_layer_removes_names_only_in_that_layer(self):
        draft=edit(self.doc,'set_macro',layer=0,macro=0,name='Keep')
        draft=edit(draft,'add_layer')
        draft=edit(draft,'add_macro',layer=1,id=17,name='Delete')
        draft=edit(draft,'remove_layer',layer=1)
        self.assertEqual(draft.view()['layers'][0]['macros'][0]['name'],'Keep')
        draft=edit(draft,'add_layer')
        draft=edit(draft,'add_macro',layer=1,id=17)
        self.assertEqual(draft.view()['layers'][1]['macros'][0]['name'],'')

    def test_invalid_metadata_remains_opaque_and_identity_mutations_refused(self):
        def with_metadata(data,duplicate=False):
            tail=[(tag,data if tag==32 else value) for tag,value in self.doc._tail]
            if duplicate:
                tail.append((32,b'\0\0'))
            return mapping.parse_xmul(mapping.encode(self.doc._header,self.doc._layers,tail))
        variants=[with_metadata(b'\xff'),with_metadata(b'\x01\xff\0'),
                  with_metadata(b'\0\x01\0\xff\x01x'), # orphan macro ID
                  with_metadata(b'\0\x02\0\x11\x01x\0\x11\x01y'), # duplicate ID
                  with_metadata(b'\0\0suffix'),with_metadata(b'\0\0',True)]
        for doc in variants:
            self.assertFalse(doc.view()['metadataEditable'])
            self.assertIsNone(doc.view()['profileName'])
            self.assertIsNone(doc.view()['layers'][0]['macros'][0]['name'])
            changed=edit(doc,'set_binding',layer=0,activator=0,binding=1,when=1,action=action(0,3))
            self.assertEqual(changed._tail,doc._tail)
            for op in ({'op':'set_macro','layer':0,'macro':0,'id':20},
                       {'op':'add_macro','layer':0,'id':18},
                       {'op':'add_layer'}, {'op':'set_profile_name','name':'x'}):
                with self.assertRaises(mapping.MappingError):
                    mapping.edit_mapping(doc,op)

    def test_metadata_size_and_absent_metadata(self):
        with self.assertRaises(mapping.MappingError):
            edit(self.doc,'set_profile_name',name='я'*128)
        draft=edit(self.doc,'set_profile_name',name='x'*253) # name length byte + count
        self.assertEqual(len(next(value for tag,value in draft._tail if tag==32)),255)
        with self.assertRaises(mapping.MappingError):
            edit(draft,'set_macro',layer=0,macro=0,name='a')
        absent=mapping.parse_xmul(mapping.encode(self.doc._header,self.doc._layers,
                                                 [(t,v) for t,v in self.doc._tail if t!=32]))
        self.assertTrue(absent.view()['metadataEditable'])
        unchanged=edit(absent,'set_binding',layer=0,activator=0,binding=1,when=1,action=action(0,3))
        self.assertNotIn(32,unchanged.view()['tailTags'])
        changed=edit(unchanged,'set_macro',layer=0,macro=0,name='New')
        self.assertIn(32,changed.view()['tailTags'])

    def test_metadata_apply_allows_name_only_and_preserves_every_other_tlv(self):
        fake,factory,snap,before,_=MappingTransportTests().setup()
        draft=edit(before,'set_macro',layer=0,macro=0,name='New')
        with tempfile.TemporaryDirectory() as root:
            result=transport.apply_mapping(snap,before,draft,root,factory,allow_unpatched=True,sleep=lambda _:None)
        self.assertEqual(result.document.view()['layers'][0]['macros'][0]['name'],'New')
        self.assertEqual(tuple(x for x in before._tail if x[0]!=32),tuple(x for x in result.document._tail if x[0]!=32))
