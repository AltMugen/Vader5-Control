"""Convenient GPA6 stick controls and legacy protocol separation; synthetic only."""
from dataclasses import replace
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from test_gpa6_axes import setup
from test_tester_settings import FakeReader, stick_profile
from vader5qt import gpa6_stick_basic as basic, gpa6_vibration as writer, input_service
from vader5qt.gpa6_input import edit_axes


class PercentAndPresets(unittest.TestCase):
    def test_rounding_read_or_reselect_keeps_every_raw_byte(self):
        for raw in range(256):
            nodes=((0,raw),(255,raw))
            self.assertEqual(basic.edit_percent(nodes,'compensation',basic.percent(raw)),nodes)
            self.assertEqual(basic.edit_percent(nodes,'maxOutput',basic.percent(raw)),nodes)
        self.assertEqual(basic.raw_percent(50),128)
        self.assertEqual(basic.percent(128),50)

    def test_only_selected_coordinate_changes_and_edges_clamp(self):
        nodes=((0,13),(60,110),(200,210),(255,244))
        self.assertEqual(basic.edit_percent(nodes,'deadzone',24),((60,13),*nodes[1:]))
        self.assertEqual(basic.edit_percent(nodes,'maxStart',78),(*nodes[:-1],(200,244)))
        self.assertEqual(basic.edit_percent(nodes,'compensation',50),((0,128),*nodes[1:]))
        self.assertEqual(basic.edit_percent(nodes,'maxOutput',90),(*nodes[:-1],(255,230)))
        for field,value in [('deadzone',25),('maxStart',77),('maxOutput',101),('bad',0),('compensation',True)]:
            with self.assertRaises(ValueError): basic.edit_percent(nodes,field,value)
        two=((0,0),(255,255))
        self.assertEqual(basic.edit_percent(two,'deadzone',100),((254,0),(255,255)))
        self.assertEqual(basic.edit_percent(two,'maxStart',0),((0,0),(1,255)))

    def test_official_presets_retain_deadzone_and_unknown_bytes(self):
        transport,factory,snapshot,mapping=setup()
        old=mapping.curves[1]
        mapping=edit_axes(mapping,{2:{'nodes': [(31,7),(255,237)]}})
        old=mapping.curves[1]
        expected={'standard':((85,85),(170,170)), 'smooth':((85,50),(170,200)),
                  'fast':((60,160),(160,235)), 'dynamic':((80,50),(175,210)),
                  'gentle':((85,70),(170,185))}
        self.assertEqual(basic.PRESETS,expected)
        for name,points in expected.items():
            nodes=basic.preset_nodes(old.nodes,name)
            self.assertEqual(nodes,((31,0),*points,(255,255)))
            result=edit_axes(mapping,{2:{'nodes':nodes}})
            self.assertEqual(result.curves[1].flags,old.flags)
            self.assertEqual(result.motors,mapping.motors)
            self.assertEqual(result.curves[0],mapping.curves[0])
            self.assertEqual(result.curves[2:],mapping.curves[2:])
            self.assertEqual(basic.view(result.curves[1])['preset'],name)
            self.assertTrue(all(i in {2,3,*range(old.offset,old.offset+9)} for i,(a,b) in enumerate(zip(mapping.raw,result.raw)) if a!=b))
        with self.assertRaises(ValueError): basic.preset_nodes(((61,0),(255,255)),'fast')
        self.assertNotIn('fast',basic.view(edit_axes(mapping,{2:{'nodes':[(61,0),(255,255)]}}).curves[1])['allowedPresets'])
        self.assertEqual(basic.view(old)['preset'],'')

    def test_round_bit_preserves_other_flags(self):
        _,_,_,mapping=setup()
        curve=mapping.curves[1]
        self.assertTrue(basic.view(curve)['round'])
        result=edit_axes(mapping,{2:{'clamp':False}})
        self.assertFalse(basic.view(result.curves[1])['round'])
        self.assertEqual(result.curves[1].flags,curve.flags & ~4)
        self.assertTrue(all(i in {2,3,curve.offset+11} for i,(a,b) in enumerate(zip(mapping.raw,result.raw)) if a!=b))


class ModeCompatibility(unittest.TestCase):
    def test_draft_only_and_7154_7228_switch(self):
        from PySide6.QtCore import QCoreApplication
        from vader5qt.bridge import Bridge
        app=QCoreApplication.instance() or QCoreApplication([])
        transport,factory,snapshot,mapping=setup()
        # Same synthetic endpoint, modeled legacy 7.1.5.4 snapshot. No flash.
        legacy=replace(snapshot,dialect='legacy',info={**snapshot.info,'dialect':'legacy','firmware_value':0x7154},
                       probes={},capabilities=None,lsta=None,state_token=None)
        legacy_profile=input_service.input_settings.Profile(legacy.config.device,legacy.config.profile,stick_profile().raw)
        def wait(bridge):
            deadline=time.monotonic()+5
            while bridge.busy and time.monotonic()<deadline:
                app.processEvents();time.sleep(.005)
            self.assertFalse(bridge.busy)
        with tempfile.TemporaryDirectory() as root:
            bridge=Bridge(prefs_path=Path(root)/'prefs.json',backup_dir=Path(root)/'backup',reader=FakeReader())
            self.addCleanup(bridge.shutdown)
            bridge._on_read_finished({'ok':True,'snapshot':snapshot})
            bridge._gpa6_input=(snapshot,mapping)
            self.assertTrue(bridge.gpa6AxisState['writable'])
            value=bridge.gpa6InputData['sticks'][0]['basic']['fields']['compensation']['value']
            bridge.setGpa6StickPercent(1,'compensation',value)
            self.assertEqual(bridge.gpa6AxisState['section'],'')
            bridge.setGpa6StickPercent(1,'compensation',20)
            bridge.selectGpa6StickPreset(2,'gentle')
            bridge.setGpa6AxisFlag(2,'clamp',False)
            bridge.setGpa6StickPercent(3,'compensation',50)  # triggers untouched by Basic
            self.assertEqual(bridge._axis_mapping().curves[2:],mapping.curves[2:])
            self.assertEqual(bridge.gpa6InputData['sticks'][1]['basic']['preset'],'gentle')
            self.assertFalse(bridge.gpa6InputData['sticks'][1]['basic']['round'])
            with patch.object(writer,'apply_axes') as gp_write:
                bridge.applyGpa6Axes('sticks');gp_write.assert_not_called()
                bridge.armGpa6Axes('sticks',True)
                bridge._on_read_finished({'ok':True,'snapshot':legacy})
                self.assertFalse(bridge.gpa6Input)
                self.assertTrue(bridge.betaReadAvailable)
                self.assertFalse(bridge.gpa6AxisState['writable'])
                self.assertEqual(bridge.gpa6AxisState['armed'],'')
                bridge.selectGpa6StickPreset(1,'fast')
                bridge.applyGpa6Axes('sticks');gp_write.assert_not_called()
                with patch.object(input_service,'read_input',return_value=legacy_profile) as legacy_read, \
                     patch.object(input_service,'backup_input'), \
                     patch.object(input_service,'apply_input',side_effect=lambda b,a,d,allow:a) as legacy_write, \
                     patch.object(input_service.backend,'WINDOWS',True):
                    bridge.readSticks();wait(bridge)
                    legacy_read.assert_called_once()
                    self.assertTrue(bridge.sticksReady); self.assertTrue(bridge.sticksEditable)
                    bridge.setStickField(0,'center',10)
                    bridge.applySticks();wait(bridge)
                    legacy_write.assert_called_once()
                    self.assertEqual(legacy_write.call_args.args[3],input_service.input_settings.STICK_OFFSETS)
                    bridge._on_read_finished({'ok':True,'snapshot':snapshot})
                    self.assertTrue(bridge.gpa6Input); self.assertFalse(bridge.sticksReady)
                    self.assertFalse(bridge.gpa6AxisState['writable']); self.assertEqual(bridge.gpa6InputData,{})
                    bridge.applySticks();legacy_write.assert_called_once()
                    gp_write.assert_not_called()
            self.assertFalse(transport.writes)
            self.assertFalse(transport.saves)
