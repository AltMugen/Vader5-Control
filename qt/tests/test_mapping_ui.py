"""Bridge mapping UI state and recordings, all transports synthetic."""
from dataclasses import replace
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from test_gpa6_input import envelope
from test_gpa6_mapping import fixture, edit, action
from test_global_options import GlobalTransport
from test_tester_settings import FakeReader
from vader5qt import gpa6_mapping as codec,mapping_service,macro_recording,mapping_ui,service
import synthetic


def clean_document():
    # Known fixture's intentionally malformed metadata removed before setting names.
    raw=fixture(); doc=codec.parse_xmul(envelope(raw[4:-2].replace(bytes([32,3,0xfa,0xfb,0xfc]),b'',1)+bytes([255,0])))
    doc=edit(doc,'set_profile_name',name='Synthetic profile')
    doc=edit(doc,'set_macro',layer=0,macro=0,name='Synthetic macro')
    return doc


class MappingUiTests(unittest.TestCase):
    def setUp(self):
        from PySide6.QtCore import QCoreApplication
        from vader5qt.bridge import Bridge
        self.app=QCoreApplication.instance() or QCoreApplication([])
        self.t=GlobalTransport(); self.doc=clean_document(); self.t.blocks[5]=self.doc.raw
        self.factory=synthetic.session_factory(self.t)
        self.snapshot=service.read_device_snapshot(receiver_factory=self.factory)
        self.root=tempfile.TemporaryDirectory();self.addCleanup(self.root.cleanup)
        self.bridge=Bridge(prefs_path=Path(self.root.name)/'prefs',backup_dir=Path(self.root.name)/'backup',reader=FakeReader());self.addCleanup(self.bridge.shutdown)
        self.bridge._on_read_finished({'ok':True,'snapshot':self.snapshot})
        read=mapping_service.read_mapping
        with patch.object(mapping_service,'read_mapping',side_effect=lambda s:read(s,self.factory)):
            self.bridge.readMapping();self.wait()
        self.assertTrue(self.bridge.mappingState['writable'])
        self.assertFalse(self.t.writes)

    def wait(self):
        until=time.monotonic()+5
        while self.bridge.busy and time.monotonic()<until:self.app.processEvents();time.sleep(.005)
        self.assertFalse(self.bridge.busy)

    def test_explicit_draft_apply_backup_and_no_stale_on_version_switch(self):
        b=self.bridge
        self.assertEqual(len(b.mappingCatalog['sources']),24)
        self.assertEqual(len(b.mappingCatalog['buttons']),14)
        self.assertEqual(b.mappingData['profileName'],'Synthetic profile')
        b.editMapping({'op':'set_binding','layer':0,'activator':0,'binding':1,'when':1,'action':action(0,3)})
        self.assertTrue(b.mappingState['pending']);self.assertFalse(b.mappingState['armed']);self.assertFalse(self.t.writes)
        actual=mapping_service.apply_mapping
        with patch.object(mapping_service,'apply_mapping',side_effect=lambda s,o,n,d,**kw:actual(s,o,n,d,self.factory,sleep=lambda _:None,**kw)) as apply:
            b.applyMapping();apply.assert_not_called()
            b.armMapping(True);b.applyMapping();self.wait()
            apply.assert_called_once();self.assertTrue(apply.call_args.kwargs['allow_unpatched'])
            self.assertFalse(b.mappingState['pending']);self.assertFalse(b.mappingState['armed']);self.assertEqual(len(self.t.writes),1)
            b.editMapping({'op':'set_profile_name','name':'New draft'});b.armMapping(True)
            legacy=replace(self.snapshot,dialect='legacy',info={**self.snapshot.info,'dialect':'legacy','firmware_value':0x7154},probes={},capabilities=None,lsta=None,state_token=None,global_raw=None)
            b._on_read_finished({'ok':True,'snapshot':legacy});self.assertTrue(b.betaReadAvailable)
            self.assertFalse(b.mappingState['visible']);self.assertEqual(b.mappingData,{})
            b.applyMapping();apply.assert_called_once()
            b._on_read_finished({'ok':True,'snapshot':self.snapshot});self.assertFalse(b.mappingState['ready']);self.assertFalse(b.mappingState['armed'])

    def test_duplicate_gesture_and_invalid_targets_fail_without_mutation(self):
        b=self.bridge
        raw=b._mapping_draft.raw
        for op in ({'op':'add_binding','layer':0,'activator':0,'when':1,'action':action(0,1)},
                   {'op':'add_activator','layer':0,'source':14,'when':0,'action':action(0,1)},
                   {'op':'add_binding','layer':0,'activator':0,'when':4,'action':action(10,0,1)},
                   {'op':'add_step','layer':0,'macro':0,'event':0,'time':100,'action':action(30,17)},
                   {'op':'add_binding','layer':0,'activator':0,'when':0,'action':action(0,255)}):
            b.editMapping(op);self.assertEqual(b._mapping_draft.raw,raw)
        b.editMapping({'op':'add_binding','layer':0,'activator':0,'when':6,'action':action(0,1)})
        current=b._mapping_draft.raw
        b.editMapping({'op':'add_binding','layer':0,'activator':0,'when':6,'action':action(0,2)})
        self.assertEqual(current,b._mapping_draft.raw);self.assertFalse(self.t.writes)

    def test_named_macro_copy_and_recording_appends_complete_draft(self):
        b=self.bridge
        b.duplicateMappingMacro(0,0,0)
        macros=b.mappingData['layers'][0]['macros']
        self.assertEqual(len(macros),2);self.assertNotEqual(macros[0]['id'],macros[1]['id']);self.assertEqual(macros[1]['name'],macros[0]['name'])
        self.assertFalse(macros[0]['timelineWarning'])
        steps=({'event':0,'time':0,'action':action(0,0)},{'event':1,'time':50,'action':action(0,0)})
        with patch.object(macro_recording,'record',return_value=steps) as recorder:
            b.startMacroRecording(0,0);self.wait()
            recorder.assert_called_once(); self.assertEqual(recorder.call_args.kwargs['duration'],20.0)
        result=b.mappingData['layers'][0]['macros'][0]['steps']
        self.assertEqual([x['time'] for x in result],[0,30,30,80]);self.assertTrue(b.mappingState['pending']);self.assertFalse(b.mappingState['armed']);self.assertFalse(self.t.writes)
        self.assertFalse(b.mappingState['recording'])
        b.resetMappingDraft();self.assertFalse(b.mappingState['pending'])

    def test_preview_catalog_constraints_and_warning(self):
        self.assertEqual(mapping_ui.normalize_qml({"layer":0.0,"action":{"type":1.0,"enabled":True}}),{"layer":0,"action":{"type":1,"enabled":True}})
        with self.assertRaises(ValueError):mapping_ui.normalize_qml({"layer":0.5})
        self.assertTrue(mapping_ui.timeline_issues([{'event':0,'time':0,'action':action()}]))
        self.assertFalse(mapping_ui.timeline_issues([{'event':0,'time':0,'action':action()}],True))
        self.assertFalse(mapping_ui.action_allowed(action(20,1),'zone',0,0,{}))
        self.assertTrue(mapping_ui.action_allowed(action(30,2),'binding',1,0,{2:0}))
        self.assertFalse(mapping_ui.action_allowed(action(30,2),'binding',1,0,{2:1}))
        self.assertFalse(mapping_ui.action_allowed(action(2,7),'binding',0,0,{}))


    def test_hold_conversion_preview_confirmation_and_stale_token(self):
        b=self.bridge
        original=b._mapping_draft.raw
        b.editMapping({'op':'set_macro','layer':0,'macro':0,'mode':3})
        self.assertEqual(b._mapping_draft.raw,original)
        plan=b.previewMacroMode(0,0,3,50)
        self.assertTrue(plan['valid']);self.assertEqual(len(plan['before']),2);self.assertEqual(len(plan['after']),1)
        self.assertEqual(b._mapping_draft.raw,original)
        b.applyMacroModeConversion(0,0,3,51,plan['token']);self.assertEqual(b._mapping_draft.raw,original)
        b.applyMacroModeConversion(0,0,3,50,plan['token'])
        macro=b.mappingData['layers'][0]['macros'][0]
        self.assertEqual(macro['mode'],3);self.assertEqual(macro['name'],'Synthetic macro');self.assertEqual(len(macro['steps']),1)
        self.assertEqual(macro['steps'][0]['event'],0);self.assertFalse(b.mappingState['armed']);self.assertFalse(self.t.writes)
        rejected=b._mapping_draft.raw
        b.editMapping({'op':'add_step','layer':0,'macro':0,'event':1,'time':50,'action':action(0,1)})
        self.assertEqual(rejected,b._mapping_draft.raw)
        back=b.previewMacroMode(0,0,0,80)
        self.assertEqual([x['time'] for x in back['after']],[0,80]);self.assertEqual([x['event'] for x in back['after']],[0,1])
        b.editMapping({'op':'set_profile_name','name':'Changed elsewhere'})
        changed=b._mapping_draft.raw
        b.applyMacroModeConversion(0,0,0,80,back['token']);self.assertEqual(changed,b._mapping_draft.raw)
        back=b.previewMacroMode(0,0,0,80);b.applyMacroModeConversion(0,0,0,80,back['token'])
        self.assertEqual([x['time'] for x in b.mappingData['layers'][0]['macros'][0]['steps']],[0,80]);self.assertFalse(self.t.writes)

    def test_hold_conversion_semantic_dedup_and_limits(self):
        buttons=[{'event':0,'time':1,'action':action(0,0,0x33,0x44)},{'event':1,'time':2,'action':action(0,0)},
                 {'event':0,'time':3,'action':action(0,0,0x55,0x66)},{'event':0,'time':4,'action':action(0,1)}]
        out=mapping_ui.convert_hold_steps(buttons,True)
        self.assertEqual([x['time'] for x in out],[0,50]);self.assertEqual(out[0]['action'],buttons[0]['action'])
        self.assertEqual([x['event'] for x in mapping_ui.convert_hold_steps(out,False)],[0,1,0,1])
        for steps,to_hold,interval in [([{'event':0,'time':0,'action':action(42,1)}],True,50),
                                        ([{'event':0,'time':i,'action':action(0,i%14)} for i in range(17)],False,50),
                                        (out,False,65535),(out,True,0)]:
            with self.assertRaises(ValueError):mapping_ui.convert_hold_steps(steps,to_hold,interval)

    def test_listen_only_selects_source_and_never_arms(self):
        b=self.bridge;raw=b._mapping_draft.raw;selected=[]
        b.mappingSourceSelected.connect(selected.append)
        with patch.object(macro_recording,'listen',return_value=21) as listen:
            b.startMappingListen();self.wait();listen.assert_called_once()
            self.assertEqual(listen.call_args.kwargs['duration'],10.0)
        self.assertEqual(selected,[21]);self.assertEqual(b._mapping_draft.raw,raw);self.assertFalse(b.mappingState['pending']);self.assertFalse(b.mappingState['armed']);self.assertFalse(self.t.writes)
        self.assertFalse(b.mappingState['listening'])

    def test_hold_recording_retains_unique_presses_draft_only(self):
        b=self.bridge;preview=b.previewMacroMode(0,0,3,50);b.applyMacroModeConversion(0,0,3,50,preview['token'])
        recorded=({'event':0,'time':0,'action':action(0,0)},{'event':1,'time':50,'action':action(0,0)},
                  {'event':0,'time':100,'action':action(0,0)},{'event':1,'time':150,'action':action(0,0)})
        with patch.object(macro_recording,'record',return_value=recorded):b.startMacroRecording(0,0);self.wait()
        rows=b.mappingData['layers'][0]['macros'][0]['steps'];self.assertEqual(len(rows),2);self.assertTrue(all(x['event']==0 for x in rows));self.assertFalse(self.t.writes)
